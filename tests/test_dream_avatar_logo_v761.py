# -*- coding: utf-8 -*-
"""v7.6.1 梦屿首页名片头像跟随站点头像 守卫。

站主反馈：上传站点头像后顶栏已显示头像，但梦屿首页正中站点名片里的圆形头像
仍显示站名首字（「小」），没有入口可改。根因是 HomeView 的 .dream-avatar 只
渲染 dreamAvatar（站名首字），没接 /api/site 的 site_logo。
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = ROOT / "vue-frontend" / "src" / "views" / "HomeView.vue"
CSS = ROOT / "vue-frontend" / "src" / "styles" / "global.css"


def test_名片头像配置后渲染图片():
    src = HOME.read_text(encoding="utf-8")
    # 取出 .dream-avatar 这段模板（块内只应有一处 img + 首字回退）
    start = src.index('<div class="dream-avatar"')
    end = src.index("</div>", start)
    seg = src[start:end]
    assert 'class="dream-avatar-img"' in seg, "名片头像缺图片节点"
    assert ":src=\"state.site.site_logo\"" in seg, "名片头像应读 /api/site 的 site_logo"
    assert 'v-if="state.site.site_logo"' in seg, "未配置头像时不应渲染空 img"


def test_未配置头像仍回退首字():
    src = HOME.read_text(encoding="utf-8")
    start = src.index('<div class="dream-avatar"')
    end = src.index("</div>", start)
    seg = src[start:end]
    assert "<template v-else>{{ dreamAvatar }}</template>" in seg, "无头像时必须保留首字回退"
    assert "const dreamAvatar = computed" in src, "首字计算不应被删除"


def test_名片头像样式段存在且受约束():
    css = CSS.read_text(encoding="utf-8")
    start = css.index("v7.6.1 梦屿名片头像")
    end = css.index("v7.6.1 DREAM AVATAR END")
    seg = css[start:end]
    assert '.dream-avatar .dream-avatar-img' in seg, "缺名片头像图片规则"
    assert ':root[data-layout="dream"]' in seg, "梦屿样式必须带 dream 前缀"
    assert "@media" not in seg, "本段不得新增断点（断点棘轮）"
    assert "!important" not in seg
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", seg), "样式段不得写死 hex 颜色"
    assert "font-size" not in seg, "样式段不需要字号"


def test_头像图片为装饰性且不引入v_html():
    src = HOME.read_text(encoding="utf-8")
    start = src.index('<div class="dream-avatar"')
    end = src.index("</div>", start)
    seg = src[start:end]
    assert 'alt=""' in seg, "容器已 aria-hidden，img 应 alt 空（装饰性）"
    assert "v-html" not in seg, "不得用 v-html 渲染头像"
    assert "http" not in seg, "头像只用同源相对路径，不得拼外链"
