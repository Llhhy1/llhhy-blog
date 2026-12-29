# -*- coding: utf-8 -*-
"""v7.3.0 正文图片尺寸占位（防 CLS）守卫。

背景：`clean_html` 给正文图片加了 `loading="lazy"` 但**没有宽高** —— 懒加载图
在加载前高度为 0，加载完把正文整体顶下去（CLS）。v7.3.0 在 bleach 之后按
`MediaAsset.width/height` 补 `width/height` 属性（与 loading 同一注入思路，
不放宽白名单；渲染输出变了，`_RENDER_VERSION` 5→6 让旧缓存失效重渲染）。

守卫四件事：
  1. 站内图能查到媒体库记录 → 补 width/height，且与 loading="lazy" 并存；
  2. 外链图不补（不查库、不猜尺寸）；
  3. 站内但查不到 / 没有宽高记录 → 原样（不写 0、不写假值）；
  4. AVIF `<picture>` 包裹不被破坏，且 img 仍带尺寸。
外加：无 app 上下文时不抛异常（渲染函数被脚本/测试直接调用也不能炸）。
"""
import pytest

from models import MediaAsset, db
from utils import render
from utils.render import render_markdown


@pytest.fixture(autouse=True)
def _clean_assets(app):
    with app.app_context():
        MediaAsset.query.delete()
        db.session.commit()
    yield
    with app.app_context():
        MediaAsset.query.delete()
        db.session.commit()


def _add_asset(app, url, w, h, kind="image"):
    with app.app_context():
        db.session.add(MediaAsset(kind=kind, url=url, width=w, height=h, title="t"))
        db.session.commit()


def test_站内图按媒体库宽高补尺寸(app):
    _add_asset(app, "/static/uploads/a.jpg", 1200, 800)
    with app.app_context():
        html = render_markdown("![x](/static/uploads/a.jpg)")
    assert 'width="1200"' in html and 'height="800"' in html
    assert 'loading="lazy"' in html


def test_外链图不补尺寸(app):
    _add_asset(app, "https://cdn.example.com/a.jpg", 1200, 800)
    with app.app_context():
        html = render_markdown("![x](https://cdn.example.com/a.jpg)")
    assert "<img" in html
    assert "width=" not in html and "height=" not in html


def test_站内图查不到记录保持原样(app):
    with app.app_context():
        html = render_markdown("![x](/static/uploads/unknown.jpg)")
    assert "<img" in html and 'loading="lazy"' in html
    assert "width=" not in html and "height=" not in html


def test_无宽高记录不补(app):
    _add_asset(app, "/static/uploads/b.jpg", None, None)
    with app.app_context():
        html = render_markdown("![x](/static/uploads/b.jpg)")
    assert "width=" not in html and "height=" not in html


def test_avif包裹仍保留尺寸(app, tmp_path, monkeypatch):
    """`<picture><source>` 包裹不能把尺寸注入吞掉，也不能被尺寸注入破坏。"""
    up = tmp_path / "uploads"
    up.mkdir()
    (up / "c.webp").write_bytes(b"x")
    (up / "c.avif").write_bytes(b"x")
    monkeypatch.setattr(app, "static_folder", str(tmp_path))
    _add_asset(app, "/static/uploads/c.webp", 640, 480)
    with app.app_context():
        html = render_markdown("![x](/static/uploads/c.webp)")
    assert "<picture>" in html and "image/avif" in html
    assert 'width="640"' in html and 'height="480"' in html


def test_无app上下文不抛异常():
    html = render_markdown("![x](/static/uploads/d.jpg)")
    assert "<img" in html and 'loading="lazy"' in html


def test_白名单没有放宽图片属性():
    """尺寸靠 bleach 之后注入，**不能**靠把 width/height 塞进白名单。"""
    assert render._ALLOWED_ATTRS["img"] == ["src", "alt", "title"]
