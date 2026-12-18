"""
"""

import os
from flask import request, jsonify, current_app, session

from .common import (api_bp, db, User, _UPDATE_LOCK, _VER_CHECK_CACHE, rate_limit, client_key)


# ---------- 完整接口文档（结构化，前台 /docs 的数据源）----------

# 解析 + 渲染整份 API.md 是 CPU 密集操作（markdown + bleach，实测数百毫秒），
# 绝不能每次请求都算。缓存键 = 文件 mtime_ns + 大小 + 运行时路由签名 ——
# 文档一改缓存自动失效；运行时新增/删除路由同样立即反映到文档目录。
_API_DOC_CACHE = {"key": None, "spec": None}


def _api_doc_path():
    """定位 myblog/API.md（与 app.py 同级目录下的文档）。"""
    here = os.path.dirname(os.path.abspath(__file__))          # myblog/api/
    pkg = os.path.dirname(here)                                 # myblog/
    return os.path.join(pkg, "API.md")


def _route_signature(routes):
    return "|".join("%s %s" % (r["method"], r["path"]) for r in routes)


def _docs_response(payload):
    """结构化文档响应：显式禁用 HTTP 缓存，保证刷新页面即拿到最新文档。"""
    resp = jsonify(payload)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@api_bp.route("/docs")
def api_docs():
    """完整接口文档（前台 `/docs` 页的数据源，结构化 JSON）。

    ## 为什么要有这个接口

    `myblog/API.md` 是唯一权威的接口清单，但前台页面不能只靠「整篇 HTML 铺出来」：
    190 多条接口平铺在一页里既难找也难读。本接口把同一份 API.md 解析成
    「指南 / 模块 / 接口 / 字段」结构，前端据此做分页式文档（侧栏目录、单接口页、
    搜索、深链），内容仍然只在 API.md 维护一份。

    ## 实时同步

    - API.md 变更（mtime/size 变化）→ 缓存自动失效，页面立刻读到新内容；
    - 每次构建还会比对当前 Flask `url_map`：运行时已有、API.md 尚未收录的接口
      会自动进目录（`auto: true`，说明取视图 docstring），改了路由忘了写文档时
      页面不会滞后；正式条目仍由同步守卫（CI）要求补齐。
    - 响应里的 `version` 取运行时 APP_VERSION，不写死。

    ## 安全

    - 所有 md → HTML 都走 `utils.render_markdown`（bleach 白名单清洗）；
    - 源文件是仓库内的 `API.md`（不是用户输入）；
    - 文件缺失 / 读取失败 → `available: false`（HTTP 200，不让文档缺失变成 500）；
    - 公开接口，不回显服务器路径等内部细节。
    """
    from config import APP_VERSION
    from docs_spec import build_docs_spec, collect_live_routes

    base = {
        "available": False,
        "version": APP_VERSION,
        "title": "API 文档",
        "doc_version": "",
        "updated_at": "",
        "note": "",
        "guides": [],
        "modules": [],
        "counts": {"endpoints": 0, "documented": 0, "auto_added": 0,
                   "modules": 0, "guides": 0},
    }
    path = _api_doc_path()
    try:
        st = os.stat(path)
    except OSError:
        return _docs_response({**base, "reason": "文档文件不可用"})

    routes = collect_live_routes(current_app._get_current_object())
    key = (st.st_mtime_ns, st.st_size, _route_signature(routes))
    if _API_DOC_CACHE["key"] != key:
        try:
            with open(path, encoding="utf-8") as f:
                raw = f.read()
        except OSError:
            return _docs_response({**base, "reason": "文档读取失败"})
        try:
            spec = build_docs_spec(raw, routes)
        except Exception:
            return _docs_response({**base, "reason": "文档渲染失败"})
        _API_DOC_CACHE["key"] = key
        _API_DOC_CACHE["spec"] = spec

    payload = dict(_API_DOC_CACHE["spec"])
    payload["version"] = APP_VERSION
    return _docs_response(payload)


# ---------- 存活探针（v3.20.0 新增）----------

@api_bp.route("/health")
def health():
    """存活探针：给外部监控 / 负载均衡做**机器判定**用。

    为什么需要它：此前项目**没有**任何探活端点 —— `diagnostics.py` 是
    **人工触发**的拉取式体检，也就是说「站点挂了」只能靠人先发现。
    配合 `UPTIME_MONITOR.md` 里的监控，打这个地址即可自动判定。

    设计约束（三条都很重要）：
      1. **无需登录**（监控打不进来就没意义）→ 因此**绝不返回任何敏感信息**：
         只回 `ok` / `version` / `db` 三项，不回显配置、路径、密钥、异常细节。
      2. **便宜且不可放大**：只做一次 `SELECT 1`，不查业务表、**不出网**。
         故刻意**不加限流** —— 探活本身要能被高频调用，而它的成本已是最低。
      3. 依赖不可用时返回 **503**（而不是 200 + `ok:false`）：
         这样通用 HTTP 探活（不解析 body 的那种）也能直接判定失败。
    """
    from config import APP_VERSION

    db_ok = True
    try:
        from models import db as _db
        _db.session.execute(_db.text("SELECT 1"))
    except Exception:
        db_ok = False
        # 用 contextlib.suppress 而不是再套一层 try/except-pass：
        # 记日志本身失败也不能影响探活返回值（且这样满足 SIM105）
        import contextlib
        with contextlib.suppress(Exception):
            current_app.logger.warning("health: 数据库探活失败", exc_info=True)

    return jsonify(ok=db_ok, version=APP_VERSION,
                   db="up" if db_ok else "down"), (200 if db_ok else 503)


# ---------- 版本自检与在线更新（后台一键更新，v2.5.0）----------


@api_bp.route("/version/check")
def version_check():
    """后台登录后检测是否有新版本：对比 GitHub latest tag 与本地 APP_VERSION。
    仅查询 GitHub（10 分钟缓存），不做任何写操作；未配置 WH_DEPLOY_SECRET 也能查。
    """
    import json as _json
    import urllib.request
    import time as _time
    from config import APP_VERSION as _VER

    latest = ""
    now = _time.time()
    # 命中缓存直接返回（避免每次登录都请求 GitHub）
    if _VER_CHECK_CACHE["latest"] and (now - _VER_CHECK_CACHE["ts"]) < 600:
        latest = _VER_CHECK_CACHE["latest"]
    else:
        try:
            req = urllib.request.Request(
                "https://api.github.com/repos/Llhhy1/llhhy-blog/releases/latest",
                headers={"Accept": "application/vnd.github+json", "User-Agent": "llhhy-blog"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = _json.loads(resp.read().decode("utf-8"))
            latest = (data.get("tag_name") or "").strip()
            _VER_CHECK_CACHE["latest"] = latest
            _VER_CHECK_CACHE["ts"] = now
        except Exception:
            latest = _VER_CHECK_CACHE.get("latest", "")  # 网络失败回退缓存
    current = _VER or ""
    # 规范化版本号：去 v/V 前缀，拆成 tuple 数字比较（修复字符串比较 'v2.5.0' > '2.5.0' 恒 True 的 bug）
    def _v_tuple(s):
        s = (s or "").strip()
        if s and s[0] in "vV":
            s = s[1:]
        try:
            return tuple(int(x) for x in s.split(".") if x.isdigit())
        except (ValueError, TypeError):
            return None
    c_t, l_t = _v_tuple(current), _v_tuple(latest)
    update_available = bool(c_t and l_t and l_t > c_t)
    return jsonify({
        "current": current,
        "latest": latest,
        "update_available": update_available,
        "check_ok": True,
    })


def _do_version_update():
    """在 _UPDATE_LOCK 保护下执行更新触发：校验脚本存在 → 状态文件防重入 → Popen。

    与 version_update 分离以缩小锁内临界区（只包「检查+启动」原子段）。
    """
    import config as _cfg_mod
    script = _cfg_mod.Config.DEPLOY_SCRIPT or os.path.join(_cfg_mod.BASE_DIR, "update.sh")
    script = os.path.normpath(script)
    if not os.path.exists(script):
        return jsonify({"error": f"未找到更新脚本 {script}，请先上传 update.sh 到服务器"}), 400
    try:
        import json as _json
        import time as _time
        status_file = os.path.join(_cfg_mod.DATA_DIR, "update_status.json")
        if os.path.exists(status_file):
            with open(status_file, "r", encoding="utf-8") as f:
                st = _json.load(f).get("status", "")
            if st in ("started", "downloading", "backing_up", "deploying", "restarting"):
                # 陈旧解锁（v3.16.0 一键更新卡死修复）：状态文件若超过 10 分钟无更新，
                # 视为上次更新的残留（脚本/依赖安装被强杀、EXIT trap 未触发），
                # 允许重新触发，避免 status 永远停在 deploying 造成的「防重入死锁」。
                try:
                    stale = (_time.time() - os.path.getmtime(status_file)) > 600
                except OSError:
                    stale = False
                if not stale:
                    return jsonify({"error": "更新正在进行中，请稍候"}), 409
    except Exception:  # noqa: S110  旁路/兜底路径，失败按降级处理，不影响主流程
        pass
    # 异步执行（nohup 风格：脱离父进程，输出重定向到日志，不阻塞请求）
    try:
        import subprocess
        log_path = os.path.join(_cfg_mod.DATA_DIR, "update_log.txt")
        with open(log_path, "ab") as logf:
            subprocess.Popen(["bash", script], stdout=logf, stderr=logf,
                             start_new_session=True, close_fds=True)
    except Exception as e:
        return jsonify({"error": f"更新脚本启动失败: {e}"}), 500
    return jsonify({"ok": True, "message": "已开始后台更新，完成后会提示刷新"})


@api_bp.route("/version/update", methods=["POST"])
def version_update():
    """触发在线更新：异步执行 update.sh（下载→备份→覆盖→自动重启）。
    仅超管可触发（全量审计修复：原为 is_admin_role，普通管理员也能触发服务器
    脚本执行——运维级 RCE 被暴露给非超管，收窄为 is_super）；正在更新时拒绝
    重复触发（防重入锁，含进程内锁消除 TOCTOU）。
    """
    uid = session.get("user_id")
    if not uid:
        return jsonify({"error": "请先登录"}), 401
    u = db.session.get(User, uid) if uid else None
    if not u or not u.is_super:
        return jsonify({"error": "没有权限执行更新（仅超级管理员）"}), 403
    if not rate_limit(client_key("api_version_update"), limit=3, window=3600):
        return jsonify({"error": "更新触发过于频繁，请稍后再试"}), 429
    # 防重入：进程内锁（消除 TOCTOU）+ 状态文件双保险
    if not _UPDATE_LOCK.acquire(blocking=False):
        return jsonify({"error": "更新正在进行中，请稍候"}), 409
    try:
        return _do_version_update()
    finally:
        _UPDATE_LOCK.release()


# ---------- 在线更新状态查询 ----------


@api_bp.route("/version/status")
def version_status():
    """读取在线更新状态（后台轮询用）。仅超管可读（全量审计修复：原无鉴权，任何人可读 \n    更新进度，且可配合 update 的防重入锁制造 409 DoS；收窄为 is_super）。"""
    uid = session.get("user_id")
    u = db.session.get(User, uid) if uid else None
    if not u or not u.is_super:
        return jsonify({"error": "没有权限"}), 403
    import config as _cfg_mod
    status_file = os.path.join(_cfg_mod.DATA_DIR, "update_status.json")
    default = {"status": "idle", "version": "", "ts": "", "message": ""}
    try:
        import json as _json
        if os.path.exists(status_file):
            with open(status_file, "r", encoding="utf-8") as f:
                return jsonify(_json.load(f))
    except Exception:  # noqa: S110  读缓存/状态文件失败则当没有缓存
        pass
    return jsonify(default)

# ---------- Webhook 自动部署（GitHub push → 服务器自动更新，D3）----------
@api_bp.route("/webhook/deploy", methods=["POST"])
def webhook_deploy():
    """密钥鉴权 + 触发服务器部署脚本。
    配置环境变量 WH_DEPLOY_SECRET（鉴权）与 DEPLOY_SCRIPT（部署脚本路径）。
    GitHub Webhook 仅在请求头带 X-Deploy-Token（禁止 URL ?token=，避免部署密钥写入
    Nginx/反代/GitHub webhook 投递/访问日志导致凭据泄露）。校验通过后，若配置了
    DEPLOY_SCRIPT 则异步执行该脚本（如 git pull / 解压 zip / 重启）。"""
    secret = current_app.config.get("WH_DEPLOY_SECRET")
    if not secret:
        return jsonify({"error": "服务器未配置部署密钥 WH_DEPLOY_SECRET"}), 403
    # M3 修复①：仅接受 X-Deploy-Token 请求头，禁止 URL ?token=，避免部署密钥写入
    # Nginx/反代/GitHub webhook 投递/访问日志导致凭据泄露。
    token = request.headers.get("X-Deploy-Token") or ""
    import hmac
    if not hmac.compare_digest(token, secret):
        return jsonify({"error": "密钥错误"}), 403
    # v3.1.6 可选增强：timestamp 防重放（WH_REPLAY_WINDOW，默认 300 秒）。
    # 要求请求头携带 X-Deploy-Time（Unix 秒），与服务器时间偏差超过窗口即拒绝，
    # 防止攻击者截获合法 webhook 请求后在窗口外重放触发部署。
    # M3 修复③：强制防重放下限（≥30s），禁止 WH_REPLAY_WINDOW=0 完全关闭重放保护。
    raw_window = current_app.config.get("WH_REPLAY_WINDOW", 300)
    try:
        window = int(raw_window)
    except (TypeError, ValueError):
        window = 300
    if window < 30:
        window = 30
    # 始终启用时间戳重放校验（window 恒 ≥30s，无法被关闭）
    try:
        import time as _t
        ts = int(request.headers.get("X-Deploy-Time") or "")
        if abs(_t.time() - ts) > window:
            return jsonify({"error": "部署请求时间戳过期或缺失，已拒绝（防重放）"}), 403
    except (TypeError, ValueError):
        return jsonify({"error": "缺少有效的 X-Deploy-Time 时间戳，已拒绝（防重放）"}), 403
    script = current_app.config.get("DEPLOY_SCRIPT", "")
    triggered = False
    if script:
        try:
            import subprocess
            # 异步触发部署脚本（不等待、不阻塞请求）；DEVNULL 重定向输出避免 hang，无 fd 泄漏
            subprocess.Popen(["bash", script], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, close_fds=True)
            triggered = True
        except Exception as e:
            return jsonify({"ok": True, "triggered": False, "error": f"部署脚本启动失败: {e}"}), 500
    return jsonify({"ok": True, "triggered": triggered,
                    "message": "部署已触发" if triggered else "授权通过但未配置 DEPLOY_SCRIPT，请手动部署"})

