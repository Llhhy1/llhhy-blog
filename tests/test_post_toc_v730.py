# -*- coding: utf-8 -*-
"""v7.3.0 文章页 TOC 滚动联动（A1）+ 灯箱注释纠偏（A2）守卫。

A1：`PostView.vue` 的目录此前只有点击跳转、**没有当前章节高亮**。
v7.3.0 用 scroll + rAF 计算「最后一个上沿越过 120px 的标题」，命中项加
`li.toc-active` 与 `a[aria-current="location"]`；点击后锁定 600ms 防抖；
滚到文末强制高亮末节；卸载时清理监听与 rAF。

A2：灯箱注释曾写「未做完整焦点陷阱」，而 `lbKey` 的 Tab 分支早已实现，
注释与实现不符 —— 已改成事实描述。

样式纪律：v7.3.0 段无 `@media`（断点棘轮）/ 无 `!important` / 无裸 hex，
高亮不只靠颜色（另有字重 + 左侧色条）；正文标题补 scroll-margin-top 防吸顶头遮挡。
"""
import io
import os
import re

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POST = os.path.join(ROOT, "vue-frontend", "src", "views", "PostView.vue")
CSS = os.path.join(ROOT, "vue-frontend", "src", "styles", "global.css")


def _read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


@pytest.fixture(scope="module")
def post_src():
    return _read(POST)


@pytest.fixture(scope="module")
def v730_seg():
    text = _read(CSS)
    m = re.search(
        r"/\* ==== v7\.3\.0 · 文章页 TOC 联动高亮.*?/\* ==== v7\.3\.0 TOC ACTIVE END",
        text, re.S,
    )
    assert m, "global.css 里找不到 v7.3.0 样式段"
    return m.group(0)


def test_目录项带当前章节标记(post_src):
    assert "tocActive === t.id ? 'toc-active' : ''" in post_src
    assert "tocActive === t.id ? 'location' : null" in post_src
    assert "aria-current" in post_src
    assert "@click=\"onTocClick(t.id)\"" in post_src


def test_滚动计算函数与清理齐全(post_src):
    assert "function computeTocActive" in post_src
    assert "getBoundingClientRect().top <= 120" in post_src
    assert "scrollHeight - 4" in post_src  # 滚到文末强制末节
    assert "function onTocScroll" in post_src
    assert 'window.addEventListener("scroll", onTocScroll' in post_src
    assert 'window.removeEventListener("scroll", onTocScroll)' in post_src
    assert "cancelAnimationFrame(_tocRaf)" in post_src


def test_点击跳转有锁定防抖(post_src):
    assert "function onTocClick" in post_src
    assert "_tocLockUntil = Date.now() + 600" in post_src
    assert "Date.now() < _tocLockUntil" in post_src


def test_换篇时重置高亮状态(post_src):
    toc_fn = post_src.split("function buildToc()")[1].split("\n}")[0]
    assert 'tocActive.value = ""' in toc_fn
    assert "computeTocActive()" in toc_fn


def test_灯箱旧注释已纠正且焦点陷阱实现仍在(post_src):
    assert "未做完整焦点陷阱" not in post_src, "过期注释应已改正"
    assert 'if (e.key === "Tab")' in post_src, "焦点陷阱实现不能被误删"
    assert "焦点陷阱" in post_src


def test_样式段遵守令牌与断点纪律(v730_seg):
    assert "@media" not in v730_seg, "v7.3.0 段不得新增 @media（断点棘轮）"
    assert "!important" not in v730_seg, "v7.3.0 段不得使用 !important"
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", v730_seg), "v7.3.0 段不得写死 hex"


def test_高亮不只靠颜色(v730_seg):
    assert ".toc li.toc-active" in v730_seg
    assert "font-weight: 600" in v730_seg, "需有非颜色通道（字重）"
    assert "var(--accent)" in v730_seg
    assert "::before" in v730_seg, "左侧色条（第二非颜色通道）"


def test_正文标题锚点避让吸顶头(v730_seg):
    assert "scroll-margin-top: 86px" in v730_seg
    assert ".post-body h2[id]" in v730_seg
