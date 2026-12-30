"""
"""


from flask import request, jsonify, current_app

from .common import api_bp, rate_limit, client_key, visible_posts_query
import stats  # 顶层 stats 模块（myblog/stats.py）：record_visit / record_search / record_read / compute_summary / compute_trend / client_ip
import datetime
import urllib.parse
from sqlalchemy import func
from models import db, VisitLog, Setting
from _time import utcnow
import contextlib

# ---------- 访问统计（埋点 + 汇总）----------
@api_bp.route("/stats/online")
def stats_online():
    """**当前在线访客数**（公开端点，供前台展示）。

    v4.7.5：数据本来就存在（`stats.compute_online()` —— 近 10 分钟内的独立 IP 数），
    只是前台一直没露出来。这里开一个**独立**的轻量端点，而不是把它塞进
    `/api/stats/dashboard`：
      · dashboard 成本高（referrers / trend / N+1 聚合），不该被首页高频轮询；
      · dashboard 需要登录，而「当前在线」是**要公开给访客看**的。

    ⚠️ **它是近似值，不是精确在线人数**：本项目没有会话表，只能按 VisitLog 的
    独立 IP 推算 —— NAT / 换网络会重复计数，短时无请求会被漏掉。
    前台展示时应当如实标注（例：「近 10 分钟访客」），不要写成「在线人数」。

    限流：公开端点必须限流，否则会被脚本刷（每次都算一次 count）。
    """
    if not rate_limit(client_key("stats_online"), limit=30, window=60):
        # 超限不报错，**回一个保守值**（0）—— 前台只是展示，超限时显示 0 比报错更友好
        return jsonify({"online": 0, "approx": True})
    try:
        n = stats.compute_online()
    except Exception as e:  # noqa: BLE001 （统计失败不该拖垮前台）
        current_app.logger.warning("[stats/online] 在线数计算失败：%s", str(e)[:120])
        n = 0
    return jsonify({"online": int(n or 0), "approx": True})


@api_bp.route("/stats/visit", methods=["POST"])
def stats_visit():
    """前端每次路由变化时上报一次访问（fire-and-forget）。
    全量审计加固：加限流防脚本刷库；超限静默丢弃，不影响正常访客。"""
    if not rate_limit(client_key("api_stats_visit"), limit=60, window=60):
        return jsonify({"ok": True, "skipped": True})
    data = request.get_json(silent=True) or {}
    path = (data.get("path") or "")[:255]
    if path.startswith("/admin"):
        return jsonify({"ok": True, "skipped": True})
    # v3.17.3：来源上报（前端传 document.referrer，后端只保留 origin 存库）
    referrer = (data.get("referrer") or "")[:500]
    post_id = data.get("post_id")
    if post_id is not None:
        try:
            post_id = int(post_id)
        except (TypeError, ValueError):
            post_id = None
    stats.record_visit(path, post_id, referrer)
    # v3.21.0 gamification：每日访问加积分（按天去重；新读者写入 cookie）
    from gamify import award_interaction, READER_COOKIE, READER_COOKIE_MAXAGE
    _reader_cookie = award_interaction("visit")
    resp = jsonify({"ok": True})
    if _reader_cookie:
        resp.set_cookie(READER_COOKIE, _reader_cookie, max_age=READER_COOKIE_MAXAGE,
                        httponly=True, samesite="Lax", path="/")
    return resp


@api_bp.route("/stats/search", methods=["POST"])
def stats_search():
    """记录搜索词。全量审计加固：120 次/小时 限流防刷库。"""
    if not rate_limit(client_key("api_stats_search"), limit=120, window=3600):
        return jsonify({"ok": True, "skipped": True})
    data = request.get_json(silent=True) or {}
    stats.record_search(data.get("keyword") or "")
    return jsonify({"ok": True})


@api_bp.route("/stats/read", methods=["POST"])
def stats_read():
    """记录一次文章阅读（同一访客重复读会累加）。全量审计加固：60 次/分钟 限流防刷库。

    v4.5.0：可选带 `duration`（秒，本次停留时长）。前端在页面隐藏/离开时补报，
    与首次进入时的无参调用**是两次不同的上报** —— 前者只加 read_count，
    后者才带时长；`record_read` 内部会把两者累加进同一行。
    时长由服务端 `_clamp_read_seconds` 钳制，客户端伪造无效。
    """
    if not rate_limit(client_key("api_stats_read"), limit=60, window=60):
        return jsonify({"ok": True, "skipped": True})
    data = request.get_json(silent=True) or {}
    slug = (data.get("slug") or "").strip()
    # R114 审计：可见性只能由 visible_posts_query() 判定。
    # 此前裸 `Post.query.filter_by(slug=...)` → 匿名可给私密/未发布/回收站文章
    # 累加阅读量（借 slug 探测文章是否存在）。
    p = visible_posts_query().filter_by(slug=slug).first() if slug else None
    if p:
        ip = stats.client_ip()
        if data.get("only_duration") is True:
            # 补报停留时长：不累加 read_count，否则切一次后台就多算一次阅读。
            stats.add_read_duration(p.id, ip, data.get("duration"))
        else:
            stats.record_read(p.id, ip, data.get("duration"))
    return jsonify({"ok": True})


@api_bp.route("/stats/referrers")
def stats_referrers():
    """v3.17.3：访客来源 TOP（referrer origin 聚合；排除 bot 与本站自引用）。公开只读。"""
    days = request.args.get("days", type=int) or 30
    days = max(1, min(365, days))
    since = (utcnow() - datetime.timedelta(days=days)).strftime("%Y-%m-%d")

    # 本站 origin 集合（site_url 设置 + 当前请求 host），来源命中即视为自引用，不进榜
    hosts = set()
    try:
        su = Setting.query.filter_by(key="site_url").first()
        if su and su.value:
            hosts.add(urllib.parse.urlsplit(su.value).netloc.lower())
    except Exception:  # noqa: S110  旁路/兜底路径，失败按降级处理，不影响主流程
        pass
    with contextlib.suppress(Exception):
        hosts.add((request.host or "").lower())
    hosts.discard("")

    rows = (db.session.query(VisitLog.referrer, func.count(VisitLog.id))
            .filter(VisitLog.date >= since, VisitLog.is_bot.is_(False), VisitLog.referrer != "")
            .group_by(VisitLog.referrer)
            .order_by(func.count(VisitLog.id).desc()).limit(200).all())
    # v7.9.0 脱敏：只回 origin（协议 + 域名），路径 / query / userinfo 一律不返回；
    # 同一 origin 的不同写法合并计数后再取 TOP 10。
    merged = {}
    for ref, n in rows:
        origin = stats.public_referrer_origin(ref)
        if not origin:
            continue
        netloc = urllib.parse.urlsplit(origin).netloc.lower()
        if not netloc or netloc in hosts:
            continue
        merged[origin] = merged.get(origin, 0) + int(n)
    items = [{"source": src, "count": cnt}
             for src, cnt in sorted(merged.items(), key=lambda kv: (-kv[1], kv[0]))[:10]]
    try:
        direct = (db.session.query(func.count(VisitLog.id))
                  .filter(VisitLog.date >= since, VisitLog.is_bot.is_(False), VisitLog.referrer == "")
                  .scalar() or 0)
    except Exception:
        direct = 0
    return jsonify({"days": days, "direct": direct, "items": items})


@api_bp.route("/stats/summary")
def stats_summary():
    """统计汇总（累计访问 / 区域排行 / 热读文章 / 常搜词 / 时段分布 / 访客趋势）。

    未鉴权接口，必须限流：v3.20.0 起 `compute_summary()` 内含十余个聚合查询
    （referrers / online / period_compare），单请求成本比 sibling 更高，
    不限流等于给小 VPS（4 worker × 2 线程 = 8 槽）一个放大倍数很高的入口。
    """
    if not rate_limit(client_key("api_stats_summary"), limit=30, window=60):
        return jsonify({"error": "too_many_requests"}), 429
    try:
        # v7.9.0 公开出口脱敏：白名单字段 + 属地省级 + 热搜词脱敏
        return jsonify(stats.desensitize_summary(stats.compute_summary()))
    except Exception:
        # 与 /stats/dashboard 同一处理：异常详情只进日志，对外给不透明错误码
        # （str(e) 可能带库结构 / 文件路径）。
        current_app.logger.exception("stats summary 聚合失败")
        return jsonify({"error": "internal_error"}), 500


@api_bp.route("/stats/dashboard")
def stats_dashboard():
    """运营驾驶舱聚合（UI清单 B · P0）：核心指标 + 环比 + 区间趋势。只读、限流、降级。

    支持 ?range= 查询参数（7 / 30 / 90 天，默认 30），仅改变趋势序列区间，
    不影响卡片指标（卡片恒为「今日」快照 + vs 昨日 / vs 上周同期环比）。
    """
    if not rate_limit(client_key("api_stats_dashboard"), limit=30, window=60):
        return jsonify({"error": "too_many_requests"}), 429
    try:
        range_days = request.args.get("range", 30, type=int)
        if range_days not in (7, 30, 90):
            range_days = 30
        # v7.9.0 公开出口脱敏：去掉订阅/待审评论等内部指标 + 属地省级 + 热搜词脱敏
        return jsonify(stats.desensitize_dashboard(stats.compute_dashboard(range_days=range_days)))
    except Exception:
        # v3.18.5：本接口未鉴权，原实现把 str(e) 回给调用方属信息泄露
        # （可暴露库结构/文件路径）。异常详情只写日志，对外给不透明错误码。
        with contextlib.suppress(Exception):
            current_app.logger.exception("stats dashboard 聚合失败")
        return jsonify({"error": "dashboard_failed"}), 500


@api_bp.route("/stats/trend")
def stats_trend():
    """访客趋势（v3.0.0 功能9）：最近 N 天 PV/UV，供访客趋势图使用。"""
    days = request.args.get("days", 30, type=int)
    if days <= 0 or days > 90:
        days = 30
    return jsonify({"trend": stats.compute_trend(days)})

