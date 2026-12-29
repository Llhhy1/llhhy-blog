"""社交聚合：博客圈（友链 RSS 聚合）与作者社交账号墙。

v7.5.0：微动态兼容层（/api/moments、/api/moment* 4 条）已随两张空表一并移除。
"""
from flask import request, jsonify

from .common import (api_bp, SocialAccount, _current_user, rate_limit, client_key)
import logging

# v3.23.0：print → logger（格式/级别见 logging_setup）
logger = logging.getLogger(__name__)

# ---------- 博客圈（友链 RSS 聚合）与社交账号墙 ----------
@api_bp.route("/feed/circle")
def feed_circle():
    """博客圈：抓取友链站点 RSS，按时间混排（带缓存 + SSRF 防护）。

    v3.8.6：响应附 `debug` 诊断块，无需登服务器即可看到「聚合为何为空」：
    - total_links / links_with_rss：友链总数 / 已填 RSS 数
    - feedparser_ok：feedparser 是否安装
    - fetched / skipped：成功抓取 / 跳过的源数
    - notes：每条友链的具体原因（安全校验未过 / 抓取失败 / 解析 0 条等）

    v5.3.3 审计：`?refresh=1` 此前对匿名完全开放，可反复绕过 15 分钟缓存、
    同步抓全部友链（单源最长 12 秒），既占 gunicorn worker，又替站主去压友链。
    现改为：管理员可随时强制刷新；匿名每 5 分钟最多 1 次，超出则静默回落到
    缓存（不返回 429，避免前台「刷新聚合」按钮把页面清空）。
    """
    try:
        import feed_agg
        force = request.args.get("refresh") == "1"
        throttled = False
        if force:
            user = _current_user()
            is_admin = bool(user and getattr(user, "is_admin_role", False))
            if not is_admin and not rate_limit(
                    client_key("feed_circle_refresh"), limit=1, window=300):
                force = False
                throttled = True
        items = feed_agg.get_circle_feed(force=force)
        debug = feed_agg.get_last_diag()
        if throttled:
            debug["refresh_throttled"] = True
    except Exception as e:
        # v3.8.4：不再静默——异常栈落日志（gunicorn.log 可查）
        import traceback
        logger.warning("[FEED AGG] 博客圈聚合异常: %s", repr(e))
        traceback.print_exc()
        items = []
        debug = {"error": repr(e)}
    return jsonify({"items": items, "debug": debug})


@api_bp.route("/social-accounts")
def social_accounts():
    """作者的社交账号墙（广场页「关注」标签用）。"""
    accs = SocialAccount.query.order_by(SocialAccount.sort).all()
    return jsonify([
        {"id": a.id, "platform": a.platform, "handle": a.handle, "url": a.url}
        for a in accs
    ])

