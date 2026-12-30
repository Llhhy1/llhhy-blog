# -*- coding: utf-8 -*-
"""v7.7.0 去框线 / 响应式修正 / 安全加固守卫。

对应《博客改造方案》的 P-1 / P-2 / B-3 / B-4 / B-6 / S-1 / S-3 / S-4 / S-6 / S-7 / S-8 / D-3。
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
STYLES = ROOT / "vue-frontend" / "src" / "styles"
STATIC = ROOT / "myblog" / "static"
CSS_FILES = [STYLES / "global.css", STYLES / "look.css", STYLES / "responsive.css", STYLES / "tokens.css",
             STATIC / "admin.css", STATIC / "style.css", STATIC / "admin-pages.css", STATIC / "tokens.css"]


def _read(p):
    return p.read_text(encoding="utf-8")


def test_两份tokens都有语义边缘与阴影令牌():
    for f in (STYLES / "tokens.css", STATIC / "tokens.css"):
        css = _read(f)
        for tok in ("--edge-card:", "--edge-field:", "--edge-field-on:", "--edge-hairline:",
                    "--edge-strong:", "--edge-warn:", "--edge-info:", "--edge-danger:",
                    "--edge-success:", "--shadow-card:", "--shadow-pop:"):
            assert tok in css, "%s 缺 token %s" % (f.name, tok)


def test_css中不再有裸hex边框色():
    """border 声明里不允许出现硬编码 hex（var() 兜底值豁免）。"""
    bad = []
    for f in CSS_FILES:
        for ln, line in enumerate(_read(f).splitlines(), 1):
            for seg in line.split(";"):
                if not re.match(r"\s*border", seg):
                    continue
                stripped = re.sub(r"var\([^()]*(?:\([^()]*\)[^()]*)*\)", "var()", seg)
                if re.search(r"#[0-9a-fA-F]{3,8}\b", stripped):
                    bad.append("%s:%d %s" % (f.name, ln, seg.strip()[:80]))
    assert not bad, "仍有裸 hex 边框：%s" % bad[:5]


def test_去框线样式段存在且不带禁止项():
    css = _read(STYLES / "global.css")
    start = css.index("v7.7.0 去框线")
    end = css.index("v7.7.0 DE-FRAME END")
    seg = css[start:end]
    assert "border-color: var(--edge-card)" in seg
    assert "box-shadow: var(--shadow-card)" in seg
    assert "border-bottom: 1px solid var(--edge-hairline)" in seg
    assert "background: var(--surface-2)" in seg
    assert ':root[data-layout="dream"] .dream-card' in seg, "梦屿卡片需带前缀回写去框线"
    assert "@media" not in seg and "!important" not in seg
    admin = _read(STATIC / "admin.css")
    assert "v7.7.0 后台去框线" in admin and "v7.7.0 ADMIN DE-FRAME END" in admin
    aseg = admin[admin.index("v7.7.0 后台去框线"):admin.index("v7.7.0 ADMIN DE-FRAME END")]
    assert "@media" not in aseg and "!important" not in aseg


def test_梦屿三栏不再写死px列宽与侧栏宽():
    css = _read(STYLES / "global.css")
    assert "grid-template-columns: minmax(200px, 236px) minmax(0, 1fr) minmax(240px, 292px);" in css
    assert ":root[data-layout=\"dream\"] .sidebar { width: 292px; }" not in css, "梦屿侧栏不得写死 292px"
    assert ":root[data-layout=\"dream\"] .sidebar { width: 100%; min-width: 0; }" in css


def test_vh残留为0():
    for rel in ("vue-frontend/src/views/DocsView.vue", "vue-frontend/src/views/AlbumView.vue",
                "vue-frontend/src/views/PostView.vue", "myblog/templates/_error_base.html"):
        s = _read(ROOT / rel)
        assert not re.search(r"\d+(?:\.\d+)?vh\b", s), "%s 仍有 vh 单位" % rel
    assert "100svh" in _read(ROOT / "myblog/templates/_error_base.html")


def test_后台表格自动补data_label脚本():
    # v7.8.0 起脚本迁到 static/admin-base.js，模板只引用外部文件
    s = _read(ROOT / "myblog/static/admin-base.js")
    assert "data-label" in s and "stamp()" in s, "后台基座缺 data-label 自动补齐脚本"
    assert "setAttribute('data-label'" in s
    assert "admin-base.js" in _read(ROOT / "myblog/templates/admin/base.html")


def test_上传路由全部升为admin_required():
    s = _read(ROOT / "myblog/admin/media.py")
    for fn in ("def upload(", "def upload_chunk_init(", "def upload_chunk_part(",
               "def upload_chunk_complete(", "def upload_chunk_abort("):
        idx = s.index(fn)
        prev = s[:idx].rstrip().rsplit("\n", 1)[-1]
        assert prev.strip() == "@admin_required", "%s 的装饰器不是 @admin_required：%s" % (fn, prev)


def test_友链申请与审核走outbound出站校验():
    api = _read(ROOT / "myblog/api/site.py")
    assert "from outbound import check_public_url" in api
    seg = api[api.index("def link_apply"):api.index("def link_apply") + 2500]
    assert "check_public_url(url)" in seg
    fr = _read(ROOT / "myblog/admin/friends.py")
    seg2 = fr[fr.index("def approve_link_application"):fr.index("def approve_link_application") + 1500]
    assert "check_public_url" in seg2


def test_安全头含权限策略且自定义css拒绝危险构造():
    sec = _read(ROOT / "myblog/security.py")
    assert '"Permissions-Policy", "geolocation=(), microphone=(), camera=()"' in sec
    st = _read(ROOT / "myblog/admin/settings.py")
    assert "@import|expression" in st and "javascript" in st


def test_限流体检与生产告警():
    diag = _read(ROOT / "myblog/diagnostics.py")
    assert "def check_ratelimit" in diag and '"ratelimit": check_ratelimit' in diag
    app_src = _read(ROOT / "myblog/app.py")
    assert "REDIS_URL 为空" in app_src and "限流未启用 Redis" in app_src


def test_迁移脚本DDL白名单():
    for f in ("myblog/migrate_visit_log_bot.py", "myblog/migrate_visit_log_referrer.py"):
        s = _read(ROOT / f)
        assert "_ALLOWED_DDL = frozenset({" in s
        assert "assert (col, ddl) in _ALLOWED_DDL" in s


def test_字体移出静态目录且og_image指向新路径():
    assert (ROOT / "myblog/assets/fonts/wqy-microhei.ttc").is_file()
    assert not (STATIC / "fonts/wqy-microhei.ttc").exists()
    og = _read(ROOT / "myblog/og_image.py")
    assert '"assets", "fonts"' in og and "assets/fonts/ 已随包部署" in og
