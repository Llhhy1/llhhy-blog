# -*- coding: utf-8 -*-
"""v7.1.0 · 梦屿（dream）主题守卫。

梦屿是「参考 halo-theme-dream（MIT, © 2021 Nineya）的气质、独立重写」的
二次元清新主题：宽幅动漫横幅 + 天蓝白卡三栏 + 圆角文章流。

本文件钉住六条边界：
1. 版权边界：主题包来源声明、未复用第三方素材（图片/字体/光标/Live2D）；
   横幅是站内原创 WebP，不拉外链；
2. 主题包契约：id / layout.mode=dream / css 为空 / 亮暗 token 对比度达标；
3. 布局接入：LAYOUT_MODES、后台主题工坊下拉、list_bundles 都认识 dream；
4. 首页结构与数据：isDream 分支 + 三栏；只用 /api/site 与当前分页，不发额外请求；
5. 无封面兜底：PostCard 纯 CSS 梦境封面，装饰性重复链接不占 Tab 顺序；
6. 样式纪律：每条规则带 dream 前缀、无新 @media / !important、暗色与动效兜底。

变异验证（改任一处对应断言必须变红）：
- 删掉 source 的独立重写声明；把 accent 改回 #50bfff；
- 去掉 PostCard 的 tabindex="-1"；把 CSS 前缀删掉；
- 把 dream-cover 的 min-height 写死成 font-size 字面量（由全局排版守卫兜）。
"""
import json
import re
from pathlib import Path

import theme_bundles as bundles

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "myblog" / "theme_packs" / "mengyu.json"
CSS = ROOT / "vue-frontend" / "src" / "styles" / "global.css"
HOME = ROOT / "vue-frontend" / "src" / "views" / "HomeView.vue"
POSTCARD = ROOT / "vue-frontend" / "src" / "components" / "PostCard.vue"
ADMIN_TC = ROOT / "myblog" / "templates" / "admin" / "theme_center.html"
BANNER = ROOT / "vue-frontend" / "src" / "assets" / "mengyu-banner.webp"
SEG_MARK = "v7.1.0 · 梦屿（dream）主题"
SEG_END = "v7.1.0 DREAM THEME END"
PREFIX = ':root[data-layout="dream"]'


def _pack():
    return json.loads(PACK.read_text(encoding="utf-8"))


def _seg():
    t = CSS.read_text(encoding="utf-8")
    assert SEG_MARK in t, "找不到梦屿样式段起始标记"
    assert SEG_END in t, "找不到梦屿样式段结束标记"
    seg = t.split(SEG_MARK, 1)[-1].split(SEG_END, 1)[0]
    return seg.split("*/", 1)[-1]


def _code(seg=None):
    return re.sub(r"/\*.*?\*/", "", seg if seg is not None else _seg(), flags=re.S)


def _rule(seg, selector):
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", seg, re.S)
    assert m, f"找不到规则：{selector}"
    return m.group(1)


def _lum(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _ratio(a, b):
    x, y = _lum(a), _lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


# ---------- 1. 版权边界 ----------

def test_梦屿来源声明了MIT参考与独立重写():
    raw = _pack()
    src = raw.get("source", "")
    assert "halo-theme-dream" in src, "主题包 source 必须写明灵感来源"
    assert "MIT" in src, "必须写明参考项目的许可证（MIT）"
    assert "独立重写" in src and "未复用" in src, "必须声明独立重写、未复用其代码与素材"
    assert raw["id"] != "dream", "id 不要直接占用参考主题的名字"
    assert raw["name"] == "梦屿", "主题名应为自拟的「梦屿」"


def test_没有搬运第三方主题素材():
    """项目源码/静态资源里不得出现参考主题的字体、光标、表情、Live2D 或预览图。"""
    forbidden_names = ("AlimamaDaoLiTi", "WenCang", "dshare", "music_cat",
                       "preview.png", "screenshot.png", "halo-theme-dream")
    bad = []
    for base in (ROOT / "vue-frontend" / "src", ROOT / "myblog" / "static"):
        for p in base.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            if any(n in p.name for n in forbidden_names):
                bad.append(rel)
            if p.suffix.lower() in (".cur", ".ani", ".live2d", ".moc", ".moc3"):
                bad.append(rel)
    assert not bad, "发现疑似搬运的第三方素材：%s" % bad
    # 站点源码（不含注释/文档）里也不得引用参考仓库的远程资源
    for p in (HOME, POSTCARD):
        t = p.read_text(encoding="utf-8")
        assert "https://github.com/nineya" not in t and "raw.githubusercontent" not in t


def test_横幅是站内原创本地资源():
    assert BANNER.is_file(), "缺少原创横幅插画资源"
    assert 20_000 < BANNER.stat().st_size < 400_000, "横幅体积异常（过大拖慢首屏 / 过小疑似占位）"
    home = HOME.read_text(encoding="utf-8")
    assert 'import dreamBannerImg from "../assets/mengyu-banner.webp"' in home
    assert "dreamBannerImg" in home and "JSON.stringify(dreamBannerImg)" in home
    seg = _code()
    assert "url(http" not in seg and "@font-face" not in seg, "样式段不得引外链图片或外链字体"


# ---------- 2. 主题包契约 ----------

def test_主题包合法且不注入主题包CSS():
    clean, errors = bundles.validate_bundle(_pack())
    assert not errors, errors
    assert clean["id"] == "mengyu"
    assert clean["layout"]["mode"] == "dream"
    assert clean["css"] == "", "内置包 css 必须为空（首屏视觉走 global.css，防 FOUC）"
    assert clean["design"]["signature"], "缺少 design.signature"


def test_亮暗token都达到可读对比度():
    clean, errors = bundles.validate_bundle(_pack())
    assert not errors, errors
    for mode in ("light", "dark"):
        tk = clean["tokens"][mode]
        surfs = [tk[k] for k in ("bg", "surface", "surface_2", "nav_bg")]
        for key, minimum in (("text", 4.5), ("text_muted", 4.5), ("text_faint", 4.5),
                             ("accent", 4.5), ("nav_fg", 4.5)):
            against = surfs
            if key == "nav_fg":
                against = [tk["nav_bg"]]
            worst = min(_ratio(tk[key], s) for s in against)
            assert worst >= minimum, "%s.%s 最低对比度 %.2f:1 < %.1f" % (mode, key, worst, minimum)
        assert _ratio(tk["on_accent"], tk["accent"]) >= 4.5, "%s on_accent 压主色不足 4.5:1" % mode
        # 文本三层不能塌成一层（防「全部挤到 4.5:1 附近」）：亮色由深到浅，
        # 暗色相反（正文最亮、faint 最弱）
        a, b, c = _lum(tk["text"]), _lum(tk["text_muted"]), _lum(tk["text_faint"])
        ordered = (a < b < c) if mode == "light" else (a > b > c)
        assert ordered, "%s 文本层级明度顺序被打破（%.3f / %.3f / %.3f）" % (mode, a, b, c)


# ---------- 3. 布局接入 ----------

def test_布局枚举与后台主题工坊都认识dream():
    assert "dream" in bundles.LAYOUT_MODES
    admin = ADMIN_TC.read_text(encoding="utf-8")
    admin += (ROOT / "myblog" / "static" / "admin-theme-center.js").read_text(encoding="utf-8")
    assert "['dream', '梦屿']" in admin, "后台主题工坊的布局下拉缺少梦屿"
    ids = [b["id"] for b in bundles.list_bundles()]
    assert "mengyu" in ids and "zhanghui" in ids, "内置包列表应同时包含章回与梦屿"
    pub = bundles.public_bundle(bundles.get_bundle("mengyu"))
    assert pub["layout"]["mode"] == "dream"
    assert pub["labels"]["hero_badge"] == "DREAM ISLE"


# ---------- 4. 首页结构与数据 ----------

def test_首页dream分支与经典章回隔离():
    home = HOME.read_text(encoding="utf-8")
    assert '<template v-if="isDream">' in home
    assert '<template v-else>' in home, "经典/章回必须收在 v-else 里，DOM 不被梦屿改动"
    assert 'const isDream = computed' in home and '=== "dream"' in home
    for cls in ("dream-banner", "dream-banner-title", "dream-banner-sub",
                "dream-shell", "dream-col-left", "dream-col-main", "dream-col-right",
                "dream-profile", "dream-card", "dream-cat-list", "dream-feed-head"):
        assert cls in home, f"HomeView 缺少结构钩子 {cls}"
    # 经典钩子仍在（未被梦屿分支改坏）
    for cls in ("home-cover-title", "home-cover-sub", "zh-chapter-light"):
        assert cls in home
    # 横幅图源两套：无壁纸用本地原创图，有壁纸则壁纸优先
    assert '"--dream-banner-light": fallback' in home
    assert '"--dream-banner-dark": dark' in home
    assert "wp.enabled" in home


def test_首屏只复用已有数据_不发额外请求不调AI():
    home = HOME.read_text(encoding="utf-8")
    block = home.split("// ---------- v7.1.0 梦屿：横幅", 1)[-1]
    block = block.split("const pages = computed", 1)[0]
    for bad in ("apiGet(", "fetch(", "apiPost(", "_llm_chat", "XMLHttpRequest"):
        assert bad not in block, f"梦屿首屏逻辑不应出现 {bad}"
    for good in ("state.site.categories", "state.site.tags", "state.site.stats", "socials"):
        assert good in home, f"首页未复用已有数据源：{good}"


# ---------- 5. 无封面兜底 ----------

def test_无封面文章用纯CSS梦境封面且不占Tab顺序():
    pc = POSTCARD.read_text(encoding="utf-8")
    assert 'v-if="post.cover"' in pc, "有封面仍走原图分支"
    assert 'v-else-if="isDream"' in pc, "梦屿下无封面文章缺少兜底封面分支"
    assert 'class="cover-wrap dream-cover"' in pc
    # ⚠️ 必须锚在真实标签上（注释里也写到了这两个属性名，裸 in 会假绿）
    assert re.search(r'class="cover-wrap dream-cover"[\s\S]{0,200}?tabindex="-1"', pc), (
        "兜底封面是装饰性重复链接，必须 aria-hidden + tabindex=-1")
    assert re.search(r'class="cover-wrap dream-cover"[\s\S]{0,200}?aria-hidden="true"', pc)
    assert "dream-cover--" in pc and "dreamTone" in pc, "封面色调未按 slug 哈希稳定取色"
    seg = _code()
    tones = re.findall(r"\.dream-cover--(\d)\s*\{", seg)
    assert sorted(tones) == ["2", "3", "4", "5"], "应有 4 个附加色调（+默认共 5 套）"
    assert ".dream-cover--1" not in seg, "色调 1 走默认规则，不重复定义"
    assert re.search(r"\.dream-cover-glyph\s*\{[^}]*line-height:\s*var\(--leading-flat,\s*1\)", seg)


# ---------- 6. 样式纪律 ----------

def test_每条样式规则都带dream前缀():
    code = _code()
    heads = re.findall(r"([^{}]+)\{", code)
    offenders = []
    for head in heads:
        for sel in head.split(","):
            sel = sel.strip()
            if not sel:
                continue
            if not (sel.startswith(PREFIX) or sel.startswith("html:root[data-layout=\"dream\"]")
                    or sel in ("from", "to")):
                offenders.append(sel)
    assert not offenders, "以下规则泄漏到其他主题：%s" % offenders


def test_样式段无新断点与important():
    seg = _code()
    assert "@media" not in seg, "梦屿段禁止自带 @media（断点棘轮 27 已满，折叠挂既有块内）"
    assert "!important" not in seg, "禁止用 !important 硬压"


def test_三栏折叠挂在既有断点且选择器特异性更高():
    css = CSS.read_text(encoding="utf-8")
    assert 'html:root[data-layout="dream"] .dream-shell { grid-template-columns: minmax(0, 1fr) 280px; }' in css
    assert 'html:root[data-layout="dream"] .dream-col-left { display: none; }' in css
    assert 'html:root[data-layout="dream"] .dream-shell { grid-template-columns: minmax(0, 1fr); }' in css
    assert 'html:root[data-layout="dream"] .dream-col-left { display: block; }' in css
    # 三条基础外观必须落在最后一个 820 块之后（文件尾部新增段）
    seg = _code()
    assert "grid-template-columns: minmax(200px, 236px) minmax(0, 1fr) minmax(240px, 292px)" in seg


def test_非首页保留外框留白不被全局清零():
    """评审回归：曾把 .site-frame-inner padding 全局清零 → 归档/统计/标签页贴边。"""
    css = CSS.read_text(encoding="utf-8")
    seg = _code()
    assert ':root[data-layout="dream"] .site-frame-inner { padding: 0; }' not in seg, (
        "不得对全部页面清零内边距（普通页面会贴视口边缘）")
    assert ':root[data-layout="dream"]:has(.home-page) .site-frame-inner { padding: 0; }' in css, (
        "只允许首页（.home-page）通栏清零")


def test_暗色变量与动效关闭兜底齐全():
    seg = _code()
    dark = _rule(seg, ':root[data-layout="dream"][data-theme="dark"]')
    for key in ("--dream-page-top", "--dream-glass", "--dream-shadow", "--dream-banner-tint", "--dream-ink"):
        assert key in dark, f"暗色变量缺 {key}"
    assert ':root[data-layout="dream"][data-theme="dark"] .dream-banner' in seg
    assert "--dream-banner-dark" in seg
    off = _rule(seg, ':root[data-layout="dream"][data-motion="off"] .dream-card,\n'
                     ':root[data-layout="dream"][data-motion="off"] .post-card,\n'
                     ':root[data-layout="dream"][data-motion="off"] .widget')
    assert "transition: none" in off
    assert 'transform: none' in seg
    # 右栏标签收口到 18 个
    assert ".tag:nth-child(n+19) { display: none; }" in seg
