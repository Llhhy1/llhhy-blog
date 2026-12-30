"""v3.1.6 安全辅助模块：安全响应头 + 图形验证码 + SMTP 密码环境变量优先。

- security_headers(resp)：注入 X-Frame-Options / X-Content-Type-Options / Referrer-Policy / CSP。
- captcha 生成与校验：注册（及可选评论/留言）前端提交时先获取验证码图片，
  后端生成 4 位字符图（纯标准库 PIL，失败降级为纯文本 code），答案存会话（CAPTCHA_KEY），
  前端提交时把验证码文本随请求提交，/api/captcha/verify 校验并换一次性票据（会话标记）。
- load_mail_config 的密码优先级：环境变量 SMTP_PASSWORD 优先（若 SMTP_PASSWORD_ENV_FIRST=true），
  库中 mail_password 仅当环境变量未配置时才回退使用（避免敏感信息落库）。
"""
import io
import os
import random
import secrets
import string

from flask import session, current_app, g, has_app_context, request

_CAPTCHA_SESSION_KEY = "captcha_answer"
_CAPTCHA_PASS_KEY = "captcha_passed"   # noqa: S105 —— 这是 session 键名，不是密码


# ---------- 验证码配置（存 Setting 表，后台可单独设置；环境变量为默认值回退）----------
def _cfg_get(key):
    """读取 Setting 表的字符串值（延迟导入避免循环依赖）；缺省返回 None。"""
    try:
        from models import Setting
        row = Setting.query.filter_by(key=key).first()
        return row.value if row else None
    except Exception:
        return None


def _cfg_bool(key, default=True):
    v = _cfg_get(key)
    if v is None:
        return default
    return str(v).strip().lower() == "true"


def _cfg_int(key, default, lo, hi):
    v = _cfg_get(key)
    if v is None or str(v).strip() == "":
        return default
    try:
        return max(lo, min(hi, int(str(v).strip())))
    except ValueError:
        return default


def _cfg_str(key, default):
    v = _cfg_get(key)
    if v is None or str(v).strip() == "":
        return default
    return str(v).strip()


# ---------- 安全响应头 ----------
def security_headers(resp):
    """为响应注入安全头（app.after_request 调用）。
    CSP 采用同源受限策略：允许内联样式/脚本（本站后台模板与 Vue 均为内联），
    放宽 img/connect（天气/头像/外部图片），阻止 frame 嵌套与其他站点资源。
    """
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    # v7.7.0（S-8）：显式关闭不需要的敏感能力（定位/麦克风/摄像头）
    resp.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    # CSP：default-src 'self'；script-src **不再含 unsafe-inline**（v7.8.0 · S-2 落地）：
    #   后台全部内联脚本/内联 on* 处理器已迁到 static/*.js 与 data-* 委托；
    #   仅超管「自定义页脚代码」里的内联 <script> 通过每请求随机 nonce 放行
    #   （templates/base.html 走 csp_nonce_scripts 过滤器给 footer_html 的 <script> 补 nonce）。
    #   style-src 仍保留 unsafe-inline（模板内联 style 属性与 Vue 动态样式依赖）。
    #   v6.0.0 起已去掉 unsafe-eval（Vue runtime-only 无 eval/new Function）。
    nonce = _csp_nonce()
    resp.headers.setdefault("Content-Security-Policy", _csp_policy(script_src="'self' 'nonce-" + nonce + "'"))
    # v7.7.2 观察期开关：仅当 CSP_REPORT_ONLY=true 时追加 Report-Only 头（只报告不拦截），
    # 策略为 script-src 'self'（无 nonce，用于验证零内联脚本）。默认关闭，线上不下发。
    if has_app_context() and current_app.config.get("CSP_REPORT_ONLY"):
        ro = _csp_policy(script_src="'self'")
        uri = (current_app.config.get("CSP_REPORT_URI") or "").strip()
        if uri:
            ro += "; report-uri " + uri
        resp.headers.setdefault("Content-Security-Policy-Report-Only", ro)
    return resp


def _csp_nonce():
    """取本请求的 CSP nonce（由 app.before_request 预先生成，模板过滤器也读它）；缺失时现场补一个。"""
    if has_app_context():
        n = getattr(g, "csp_nonce", None)
        if not n:
            n = secrets.token_urlsafe(16)
            g.csp_nonce = n
        return n
    return secrets.token_urlsafe(16)


def _csp_policy(script_src):
    """拼 CSP 策略字符串；强制策略用 nonce，观察策略与它只差 script-src。"""
    return (
        "default-src 'self'; "
        "script-src " + script_src + "; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "connect-src 'self' https:; "
        "media-src 'self' https:; "
        "font-src 'self' data:; "
        "frame-ancestors 'self'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )


# ---------- 图形验证码 ----------
def _gen_captcha_text():
    """生成验证码文本：长度与是否排除易混淆字符均可后台配置。"""
    length = _cfg_int("captcha_length", 4, 3, 8)
    exclude = _cfg_bool("captcha_exclude_ambiguous", True)
    chars = "23456789abcdefghjkmnpqrstuvwxyzABCDEFGHJKMNPQRSTUVWXYZ" if exclude else (string.ascii_letters + string.digits)
    return "".join(random.SystemRandom().choice(chars) for _ in range(length))


def _render_captcha_image(text):
    """用 PIL 画验证码图；PIL 不可用时返回 None（调用方降级为纯文本验证码）。"""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    try:
        w, h = 120, 44
        img = Image.new("RGB", (w, h), (245, 246, 250))
        draw = ImageDraw.Draw(img)
        # 干扰线 + 噪点（强度由 captcha_difficulty 配置：low/normal/high）
        diff = _cfg_str("captcha_difficulty", "normal")
        lines, dots = {"low": (2, 20), "high": (6, 80)}.get(diff, (4, 40))
        rnd = random.SystemRandom()
        for _ in range(lines):
            draw.line(
                [rnd.randint(0, w), rnd.randint(0, h), rnd.randint(0, w), rnd.randint(0, h)],
                fill=(rnd.randint(150, 210), rnd.randint(150, 210), rnd.randint(150, 210)),
                width=1,
            )
        for _ in range(dots):
            draw.point((rnd.randint(0, w), rnd.randint(0, h)),
                       fill=(rnd.randint(120, 220), rnd.randint(120, 220), rnd.randint(120, 220)))
        # 尝试用系统字体，找不到用默认
        font = None
        for fp in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                   "C:/Windows/Fonts/arialbd.ttf",
                   "/System/Library/Fonts/Supplemental/Arial Bold.ttf"):
            if os.path.exists(fp):
                try:
                    font = ImageFont.truetype(fp, 24)
                    break
                except Exception:
                    font = None
        if font is None:
            font = ImageFont.load_default()
        # 每个字符稍微错位、用不同颜色
        x = 12
        colors = [(30, 90, 200), (190, 60, 60), (40, 150, 90), (150, 100, 30)]
        for i, ch in enumerate(text):
            draw.text((x, 8 + rnd.randint(-3, 3)), ch,
                      font=font, fill=colors[i % len(colors)])
            x += 26
        buf = io.BytesIO()
        img.save(buf, "PNG")
        buf.seek(0)
        return buf
    except Exception:
        return None


def generate_captcha():
    """生成验证码：答案存会话，返回 (png_bytes 或 None, 纯文本降级用 code 或空)。"""
    text = _gen_captcha_text()
    session[_CAPTCHA_SESSION_KEY] = text
    img = _render_captcha_image(text)
    return img, text


def verify_captcha(user_input):
    """校验验证码答案（恒定时间比较，一次性）。返回 True/False，成功即清除。"""
    ans = session.get(_CAPTCHA_SESSION_KEY)
    if not ans or not user_input:
        return False
    import hmac
    ok = hmac.compare_digest(str(ans).lower(), str(user_input).strip().lower())
    if ok:
        session.pop(_CAPTCHA_SESSION_KEY, None)
        session[_CAPTCHA_PASS_KEY] = True  # 标记本会话已通过验证码（一次性票据）
    else:
        # 错误保留答案允许重试；连续 5 次错误强制重新生成
        cnt = session.get("captcha_fail_count", 0) + 1
        if cnt >= 5:
            session.pop(_CAPTCHA_SESSION_KEY, None)
            session["captcha_fail_count"] = 0
        else:
            session["captcha_fail_count"] = cnt
    return ok


def _infer_captcha_scope():
    """根据当前请求路径推断验证码场景（注册 / 评论 / 留言）。"""
    try:
        p = (request.path or "").lower().rstrip("/")
    except Exception:
        return None
    if p.endswith("/register"):
        return "register"
    if "/comment" in p:
        return "comment"
    if "guestbook" in p:
        return "guestbook"
    return None


def captcha_required(scope=None):
    """判断当前请求是否要求验证码。

    scope 可显式传入（如图片接口按 from 参数）；未传则按请求路径自动推断。
    全局开关 captcha_enabled 关闭、或对应场景开关关闭时返回 False。
    """
    if scope is None:
        scope = _infer_captcha_scope()
    enabled = _cfg_bool("captcha_enabled", current_app.config.get("CAPTCHA_ENABLED", True))
    if not enabled:
        return False
    return not (scope in ("register", "comment", "guestbook")
                and not _cfg_bool("captcha_on_" + scope, True))


def get_captcha_config():
    """返回验证码配置快照，供前端 /api/captcha/config 分场景显隐。"""
    enabled = _cfg_bool("captcha_enabled", current_app.config.get("CAPTCHA_ENABLED", True))
    # PIL 是否可用（决定能否出图）
    available = True
    try:
        from PIL import Image  # noqa: F401
    except Exception:
        available = False
    scenes = {}
    for s in ("register", "comment", "guestbook"):
        scenes[s] = bool(enabled and _cfg_bool("captcha_on_" + s, True))
    return {"enabled": bool(enabled), "available": available, "scenes": scenes}


def captcha_passed():
    """当前会话是否已通过验证码（一次性）。"""
    return bool(session.get(_CAPTCHA_PASS_KEY))


def consume_captcha_pass():
    """消费一次性验证码票据（校验通过后清除，防止复用）。"""
    passed = session.pop(_CAPTCHA_PASS_KEY, False)
    return bool(passed)


# ---------- SMTP 密码环境变量优先 ----------
def mail_password_precedence():
    """返回 SMTP 密码的读取优先级：env 优先 或 库值优先（由 SMTP_PASSWORD_ENV_FIRST 控制）。"""
    return current_app.config.get("SMTP_PASSWORD_ENV_FIRST", True)