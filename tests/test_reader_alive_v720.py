# -*- coding: utf-8 -*-
"""v7.2.0 · 读者在场感（Reader Alive）守卫。

设计文档：docs/reader-alive-design.md。第一层三件套（停留提示 / 继续阅读 / 读完回执）
共同的前提是「**本地判断、不打断、可关闭**」，本文件把这些前提钉死：

1. 阈值常量集中且与设计文档一致（可见 60% / 活跃 20s / 首屏后 8s / 会话上限 2 次…）；
2. reader-alive.js **不做任何服务端上报**（无 fetch / apiGet / apiPost / sendBeacon / SSE）；
3. 开关：`reader_alive`（off | hint | full，默认 hint），`/api/site` 下发、后台可改；
4. 停留提示：卡片原位、`role="status"` + `aria-live="polite"`、关闭是原生 button、
   不是 dialog / 不 fixed 浮层；三处入口都受开关控制；
5. 继续阅读：ResumeBar 是链接、列表页都接入、文章页只响应 `?resume=1` 或点击才滚动；
6. 读完回执：内联在文末、不复制第二个点赞按钮、只做 `/like` 的既有入口引导；
7. 样式纪律：`v7.2.0` 段内无 hex、无 `!important`、无新 `@media`、`data-motion="off"` 兜底；
8. 词典中英文齐全；调度只有一个全局 tick 与一个 IntersectionObserver。

变异验证（改任一处必须变红）：
- 调 `DWELL_ACTIVE_MS` 回 5000；reader-alive.js 里加一句 `fetch("/api/stats/read")`；
- PostCard 去掉 `aria-live` 或把关闭按钮换成 span；PostView 复制第二个 LikeButton；
- 样式段里写死 `#fff`、加 `!important` 或 `@media`；`/api/site` 默认值改成 off。
"""
import re
from pathlib import Path

import pytest

from models import Setting, db

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "vue-frontend" / "src"
RA_JS = SRC / "lib" / "reader-alive.js"
POSTCARD = SRC / "components" / "PostCard.vue"
RESUMEBAR = SRC / "components" / "ResumeBar.vue"
POSTVIEW = SRC / "views" / "PostView.vue"
STORE = SRC / "store.js"
CSS = SRC / "styles" / "global.css"
SETTINGS_PY = ROOT / "myblog" / "admin" / "settings.py"
SETTINGS_HTML = ROOT / "myblog" / "templates" / "admin" / "settings.html"
SITE_PY = ROOT / "myblog" / "api" / "site.py"
VIEWS = ["HomeView.vue", "CategoryView.vue", "TagView.vue", "SeriesDetailView.vue"]

SEG_MARK = "v7.2.0 · 读者在场感（Reader Alive）"
SEG_END = "v7.2.0 READER ALIVE END"

I18N_KEYS = (
    "ra_dwell_cta", "ra_dwell_cta_min", "ra_dwell_never",
    "ra_resume_label", "ra_resume_pct", "ra_resume_continue", "ra_resume_last",
    "ra_finish_title", "ra_finish_title_min", "ra_finish_tip", "ra_finish_tip_liked",
    "ra_finish_points", "ra_finish_go", "ra_finish_close",
)


def _read(p):
    return Path(p).read_text(encoding="utf-8")


def _strip_comments(src):
    """剥 JS 块注释与行注释（保留 https:// 里的 //），避免注释里的反面示例误判。"""
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?<!:)//[^\n]*", "", src)


def _css_seg():
    t = _read(CSS)
    assert SEG_MARK in t, "找不到读者在场感样式段起始标记"
    assert SEG_END in t, "找不到读者在场感样式段结束标记"
    seg = t.split(SEG_MARK, 1)[-1].split(SEG_END, 1)[0]
    return seg.split("*/", 1)[-1]


def _css_code(seg):
    return re.sub(r"/\*.*?\*/", "", seg, flags=re.S)


def _rule(seg, selector):
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", seg, re.S)
    assert m, "找不到规则：%s" % selector
    return m.group(1)


# ---------------- 1. 常量与本地性 ----------------


def test_阈值常量集中在配置对象且与设计一致():
    assert RA_JS.exists(), "缺少 vue-frontend/src/lib/reader-alive.js"
    src = _strip_comments(_read(RA_JS))
    expected = {
        "DWELL_VISIBLE_RATIO": "0.6",
        "DWELL_ACTIVE_MS": "20000",
        "DWELL_IDLE_MS": "30000",
        "DWELL_GRACE_MS": "8000",
        "DWELL_SHOW_MS": "8000",
        "SESSION_MAX_HINTS": "2",
        "RESUME_MAX_ENTRIES": "20",
        "RESUME_MAX_AGE_DAYS": "30",
        "RESUME_MIN_RATIO": "0.05",
        "FINISH_RATIO": "0.95",
        "FINISH_MAX_MIN_MS": "180000",
    }
    for name, val in expected.items():
        assert re.search(r"\b%s\s*:\s*%s\b" % (name, re.escape(val)), src), (
            "阈值 %s 应为 %s（与设计文档 §4 一致）" % (name, val))
    assert "Object.freeze" in src, "阈值配置应被冻结，防运行时被改"


def test_停留与进度判定全部本地不上报():
    src = _strip_comments(_read(RA_JS))
    for token in ("fetch(", "apiGet(", "apiPost(", "sendBeacon",
                  "XMLHttpRequest", "EventSource"):
        assert token not in src, "reader-alive.js 不应出现网络调用：%s" % token
    for key in ("llhhy:ra:session", "llhhy:ra:resume", "llhhy:ra:never"):
        assert key in _read(RA_JS), "本地存储键缺失：%s" % key
    assert "catch" in src, "存储读写必须 try/catch 兜底（隐私模式不白屏）"
    # 评审回归：setItem 抛错时 _writeJSON 只写进了 _mem，_readJSON 若只读 storage
    # 就永远拿不到内存副本 —— 「降级内存」变成空话（进度/频控在同一页里立刻丢）
    assert re.search(r"if\s*\(!raw\)\s*raw\s*=\s*_mem\[key\]", src), (
        "_readJSON 读不到 storage 时必须回落到内存副本 _mem[key]")


def test_调度只有一个定时器与一个观察器():
    src = _strip_comments(_read(RA_JS))
    assert src.count("new IntersectionObserver") == 1, "只允许一个全局 IntersectionObserver"
    assert src.count("setInterval(") == 1, "只允许一个全局 tick"
    assert src.count("passive: true") >= 2, "滚动 / 滚轮监听必须 passive"
    assert "document.hidden" in src, "后台标签页必须暂停计时"
    # 开关关闭 / 无观察对象时不得常驻定时器
    assert "clearInterval" in src


# ---------------- 2. 开关（后台 + /api/site） ----------------


@pytest.fixture
def _clean_ra(app):
    yield
    with app.app_context():
        Setting.query.filter_by(key="reader_alive").delete()
        db.session.commit()


def test_开关默认hint且非法值回落(app, _clean_ra):
    with app.app_context():
        Setting.query.filter_by(key="reader_alive").delete()
        db.session.commit()
    with app.test_client() as c:
        r = c.get("/api/site")
        assert r.status_code == 200
        assert r.get_json()["reader_alive"] == {"mode": "hint"}, "未配置时应默认 hint"

    with app.app_context():
        db.session.add(Setting(key="reader_alive", value="off"))
        db.session.commit()
    with app.test_client() as c:
        assert c.get("/api/site").get_json()["reader_alive"] == {"mode": "off"}

    with app.app_context():
        row = Setting.query.filter_by(key="reader_alive").first()
        row.value = "乱写的值"
        db.session.commit()
    with app.test_client() as c:
        assert c.get("/api/site").get_json()["reader_alive"] == {"mode": "hint"}, (
            "非法值必须回落 hint，不能把脏值传给前端")


def test_后台设置只接受三种模式并渲染下拉():
    py = _read(SETTINGS_PY)
    assert '"reader_alive"' in py, "settings.py 的保存字段里缺少 reader_alive"
    assert re.search(r'\("off",\s*"hint",\s*"full"\)', py), "缺少模式白名单校验"
    html = _read(SETTINGS_HTML)
    assert 'name="reader_alive"' in html, "后台设置页缺少 reader_alive 下拉"
    for v in ("off", "hint", "full"):
        assert re.search(r'name="reader_alive"[\s\S]{0,600}value="%s"' % v, html), (
            "下拉里缺少 %s 选项" % v)
    assert '"reader_alive"' in _read(SITE_PY), "/api/site 未下发 reader_alive"


# ---------------- 3. 停留提示（PostCard） ----------------


def test_卡片停留提示原位可访问且可关闭():
    pc = _read(POSTCARD)
    code = _strip_comments(pc)
    for token in ("ra-dwell", "role=\"status\"", "aria-live=\"polite\"",
                  "is-ra-dwell", "observeDwellCard", "dismissDwell",
                  "readerAliveMode", "showHint"):
        assert token in code, "PostCard 缺少停留提示要素：%s" % token
    assert "role=\"dialog\"" not in code and "aria-modal" not in code, (
        "停留提示不能做成对话框 / 弹层")
    buttons = re.findall(r"<button\b[^>]*>", code, re.S)
    assert any("ra-dwell-close" in b for b in buttons), "关闭必须是原生 <button>"
    assert 'aria-label' in code, "关闭按钮必须有可读名称"
    assert re.search(r'v-if="[^"]*showHint', code), "提示必须由状态条件渲染"


# ---------------- 4. 继续阅读（ResumeBar + 列表页 + 恢复） ----------------


def test_继续阅读入口是链接且列表页都已接入():
    assert RESUMEBAR.exists(), "缺少 vue-frontend/src/components/ResumeBar.vue"
    rb = _read(RESUMEBAR)
    for token in ("ra-resume", "router-link", "resume", "readerResume",
                  "readerAliveMode", "t(\"ra_resume_label\""):
        assert token in rb, "ResumeBar 缺少：%s" % token
    for v in VIEWS:
        src = _read(SRC / "views" / v)
        assert "<ResumeBar" in src, "%s 未接入 ResumeBar" % v
        assert 'import ResumeBar from "../components/ResumeBar.vue"' in src, (
            "%s 未导入 ResumeBar" % v)
    assert _read(SRC / "views" / "HomeView.vue").count("<ResumeBar") >= 2, (
        "首页 dream 与经典/章回两个分支都要有继续阅读入口")


def test_文章页记录进度且只在要求时恢复滚动():
    pv = _strip_comments(_read(POSTVIEW))
    for token in ("recordProgress", "getProgress", "ra-resume",
                  "readerAliveMode", "route.query.resume", "scrollTo"):
        assert token in pv, "PostView 缺少继续阅读要素：%s" % token
    # 恢复只发生在 ?resume=1（或点击胶囊），不得在每次进入都自动跳
    assert re.search(r'route\.query\.resume', pv)
    assert re.search(r"(?:resume\s*===\s*[\"']1[\"']|query\.resume|resume\s*===)", pv), (
        "缺少 resume 参数判断")


# ---------------- 5. 读完回执（PostView） ----------------


def test_读完回执内联且不重复造点赞按钮():
    pv = _read(POSTVIEW)
    code = _strip_comments(pv)
    for token in ("ra-finish", "canShowFinish", "markFinishShown",
                  "FINISH", "getElementById(\"comments\")"):
        assert token in code, "PostView 缺少读完回执要素：%s" % token
    assert code.count("ra-finish") >= 2, "读完回执应有结构与文案/样式钩子"
    # 全页只有一个 LikeButton：回执只引导，不复制点赞 API/组件
    assert len(re.findall(r"<LikeButton\b", pv)) == 1, (
        "读完回执不得复制第二个 LikeButton")
    assert "/like" not in _strip_comments(_read(RA_JS)), (
        "读完回执的点赞只能复用页面已有按钮，reader-alive.js 不应直连点赞接口")


# ---------------- 6. 开关关闭三处入口都受控 ----------------


def test_开关关闭时三处入口都受控():
    for p, name in ((POSTCARD, "PostCard"), (RESUMEBAR, "ResumeBar"), (POSTVIEW, "PostView")):
        assert "readerAliveMode" in _strip_comments(_read(p)), (
            "%s 未读取 readerAliveMode 开关" % name)
    lib = _strip_comments(_read(RA_JS))
    assert re.search(r'export function readerAliveMode\b', lib)
    for m in ('"off"', '"hint"', '"full"'):
        assert m in lib, "readerAliveMode 缺少模式 %s" % m


# ---------------- 7. 样式纪律 ----------------


def test_样式段无hex无important无新断点():
    seg = _css_code(_css_seg())
    assert "@media" not in seg, "v7.2.0 段不得新增 @media（断点棘轮）"
    assert "!important" not in seg, "v7.2.0 段不得使用 !important"
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", seg), "v7.2.0 段不得写死 hex 颜色"
    for sel in (".ra-dwell", ".ra-resume", ".ra-finish", ".post-card.is-ra-dwell"):
        assert sel in seg, "缺少样式规则：%s" % sel
    dwell = _rule(seg, ".ra-dwell")
    assert "position: absolute" in dwell, "停留提示必须相对卡片原位定位"
    assert "position: fixed" not in dwell, "停留提示不是浮层"
    finish = _rule(seg, ".ra-finish")
    assert "position: fixed" not in finish, "读完回执必须内联，不能固定浮层"
    assert ':root[data-motion="off"] .ra-dwell' in seg, "缺少 data-motion=off 动效兜底"
    # 全局 reduced-motion 兜底规则仍在（所有动画被压到 0.01ms）
    assert "animation-duration: .01ms" in _read(CSS), "全局 reduced-motion 兜底被破坏"


def test_词典中英文都补齐():
    store = _read(STORE)
    for key in I18N_KEYS:
        cnt = store.count('"%s":' % key)
        assert cnt >= 2, "i18n 键 %s 缺失（zh/en 都要有，当前 %d 处）" % (key, cnt)


def test_设计文档标记段存在():
    doc = ROOT / "docs" / "reader-alive-design.md"
    assert doc.exists(), "设计文档缺失"
    text = _read(doc)
    for needle in ("Dwell Hint", "继续阅读", "读完回执", "全在本地"):
        assert needle in text, "设计文档缺少关键约定：%s" % needle
