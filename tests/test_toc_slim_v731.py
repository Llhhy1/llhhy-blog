# -*- coding: utf-8 -*-
"""v7.3.1 目录瘦身守卫：只列 h2 + 限高内部滚动。

背景（线上实测 post-16，2026-12-29）：
  h2 + h3 全列时目录 **34 项 / 高 1246px**（占 1.5 屏），把正文整体推到下面；
  且目录是 static、随页面滚走 —— v7.3.0 的滚动高亮在 DOM 里正确，但滚到中段
  目录已在视口外（top=-9152px），用户看不到；手机端 `.toc` 更是 `display:none`。

v7.3.1 只做形态收敛（不动布局）：
  1. `buildToc()` 只查 `h2`（h3 不分配 id、不进目录）；
  2. `_tocHeadings()` 只认 `h2[id]`（高亮计算与目录项同一集合）；
  3. `.toc` 限高 260px + `overflow-y: auto` 内部滚动；
  4. 模板不再产出 `toc-sub`（三级目录类已无来源）。

守卫：只查 h2 / 模板无 toc-sub / 样式段有高度与滚动且无 @media、!important、裸 hex /
本轮不加粘性定位（避免默默改变视觉，滚动跟随另议）。
"""
import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POST = os.path.join(ROOT, "vue-frontend", "src", "views", "PostView.vue")
CSS = os.path.join(ROOT, "vue-frontend", "src", "styles", "global.css")


def _read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def _strip_js_comments(s):
    """断言只针对代码，不针对注释（注释里说明「不再涉及 h3」是正常的）。"""
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"//[^\n]*", "", s)


def test_buildToc只列h2():
    src = _read(POST)
    toc_fn = _strip_js_comments(src.split("function buildToc()")[1].split("\n}")[0])
    assert 'querySelectorAll("h2")' in toc_fn, "buildToc 应只查 h2"
    assert "h3" not in toc_fn, "buildToc 不应再涉及 h3"
    assert "level" not in toc_fn, "目录项不再带 level 字段"


def test_高亮计算只认h2():
    src = _read(POST)
    fn = _strip_js_comments(src.split("function _tocHeadings()")[1].split("\n}")[0])
    assert 'querySelectorAll("h2[id]")' in fn
    assert "h3" not in fn


def test_模板不再有三级目录类():
    src = _read(POST)
    assert "toc-sub" not in src, "模板不应再产出 toc-sub（h3 已不进目录）"
    # 仍保留 v7.3.0 的高亮类与 aria-current
    assert "tocActive === t.id ? 'toc-active' : ''" in src
    assert "aria-current" in src


def test_样式段限高内部滚动且遵守纪律():
    text = _read(CSS)
    m = re.search(
        r"/\* ==== v7\.3\.1 · 目录瘦身.*?/\* ==== v7\.3\.1 TOC SLIM END", text, re.S)
    assert m, "global.css 找不到 v7.3.1 样式段"
    seg = m.group(0)
    mh = re.search(r"max-height:\s*(\d+)px", seg)
    assert mh, "v7.3.1 段必须有具体像素限高（不能是 none）"
    assert 120 <= int(mh.group(1)) <= 320, "限高应在 120~320px（约 4~10 项可见）"
    assert "overflow-y: auto" in seg
    assert "position: sticky" not in seg, "本轮不做滚动跟随（另议）"
    assert "@media" not in seg, "v7.3.1 段不得新增 @media（断点棘轮）"
    assert "!important" not in seg
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", seg), "v7.3.1 段不得写死 hex"
