# -*- coding: utf-8 -*-
"""v7.9.0 统计与年报合并 + 公开统计脱敏 守卫。

两部分：
A. 前端合并：`/annual` 独立页删除（路由重定向到 `/stats`），年度回顾全部区块
   （月度发文 / 最热文章 / 高频标签 / 访客地图 / 地域榜 / 成就徽章）并入 StatsView；
   导航与后台入口不再指向 `/annual`。
B. 公开接口脱敏（/api/stats/dashboard、/api/stats/summary、/api/stats/referrers、
   /api/review/annual、/api/geo/visitors）：
   - 内部运营指标（订阅数 / 待审评论 / 爬虫与设备分布 / 环比订阅）不再下发；
   - 属地收敛到「省级 / 国家」粒度并合并计数；
   - 热搜词过滤手机号 / 邮箱 / URL / 长串等敏感形态；
   - 来源只回 origin（协议 + 域名）；
   - geo 省聚合修复（旧实现按 "·" 切分，匹配不到 short_region 产出的「广东潮州」）。
"""
import contextlib
import datetime
import os
import secrets

import pytest

from models import db, VisitLog, SearchLog
import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(autouse=True)
def _no_rate():
    with contextlib.suppress(Exception):
        from utils.net import _RATE
        _RATE.clear()
    yield
    with contextlib.suppress(Exception):
        from utils.net import _RATE
        _RATE.clear()


def _r():
    return secrets.token_hex(4)


def _mk_visit(region, *, referrer="", ip_prefix="10.79", on_date=None, is_bot=False):
    vl = VisitLog(
        region=region, is_bot=is_bot, path="/post/x",
        referrer=referrer,
        ip="%s.%d.%d" % (ip_prefix, secrets.randbelow(250), secrets.randbelow(250) + 1),
        hour=datetime.datetime.now().hour,
        date=(on_date or datetime.date.today()).isoformat())
    db.session.add(vl)
    db.session.commit()
    return vl


@pytest.fixture()
def _cleanup(app):
    kw_prefix = "v790kw"
    yield
    with app.app_context():
        VisitLog.query.filter(VisitLog.ip.like("10.79.%")).delete(synchronize_session=False)
        SearchLog.query.filter(SearchLog.keyword.like(kw_prefix + "%")).delete(
            synchronize_session=False)
        db.session.commit()


# ================= A. 纯函数 =================

def test_public_region_collapses_to_province_or_country():
    cases = {
        "广东潮州": "广东", "广东广州": "广东", "北京北京": "北京",
        "内蒙古呼和浩特": "内蒙古", "黑龙江哈尔滨": "黑龙江",
        "美国加利福尼亚": "美国", "美国NewJersey": "美国",
        "新加坡Central新加坡": "新加坡", "日本东京": "日本", "英国伦敦": "英国",
        "中国香港": "中国香港", "香港": "中国香港", "台湾台北": "中国台湾",
        "印度尼西亚雅加达": "印度尼西亚", "印度孟买": "印度",
        "": "", "测试省·测试市": "其他",
    }
    for raw, want in cases.items():
        assert stats.public_region(raw) == want, (raw, want)


def test_public_regions_merges_and_sorts():
    rows = [
        {"region": "广东潮州", "count": 5},
        {"region": "广东广州", "count": 3},
        {"region": "北京北京", "count": 4},
        {"region": "美国加利福尼亚", "count": 2},
    ]
    out = stats.public_regions(rows)
    assert out[0] == {"region": "广东", "count": 8}
    assert {"region": "北京", "count": 4} in out
    assert {"region": "美国", "count": 2} in out
    assert all("潮州" not in x["region"] and "广州" not in x["region"] for x in out)


def test_public_keyword_filters_sensitive():
    assert stats.public_keyword("博客") == "博客"
    for bad in ("13800138000", "v790kw-a@b.com", "https://x.com/a", "www.evil.cn",
                "abc1234567890defghijkl", "@someone"):
        assert stats.public_keyword(bad) == "", bad
    long_kw = "超" * 30
    out = stats.public_keyword(long_kw)
    assert len(out) == 21 and out.endswith("…")


def test_public_referrer_origin_only():
    assert stats.public_referrer_origin("https://Example.com/a/b?token=1") == "https://example.com"
    assert stats.public_referrer_origin("javascript:alert(1)") == ""
    assert stats.public_referrer_origin("") == ""


def test_desensitize_summary_whitelist(app):
    with app.app_context():
        raw = stats.compute_summary()
        out = stats.desensitize_summary(raw)
    for k in ("bot_breakdown", "bot_visits", "bot_today", "human_visits",
              "devices", "browsers", "compare", "referrers"):
        assert k not in out, f"公开 summary 不应再下发 {k}"
    for k in ("total_visits", "today_visits", "hot_posts", "hot_searches",
              "regions_today", "regions_all", "hourly", "trend", "online", "updated_at"):
        assert k in out


# ================= B. 公开接口 =================

def test_dashboard_drops_internal_metrics(app, client, _cleanup):
    r = client.get("/api/stats/dashboard?range=7")
    assert r.status_code == 200
    d = r.get_json()
    for k in ("subs_total", "comments_unread", "new_subs_today", "new_subs_week"):
        assert k not in d["metrics"], f"公开驾驶舱不应下发内部指标 {k}"
    for k in ("subs_dod", "subs_wow"):
        assert k not in d["deltas"]
    for k in ("pv_today", "uv_today", "new_comments_today", "new_posts_today",
              "comments_total", "posts_total"):
        assert k in d["metrics"]


def test_dashboard_and_summary_regions_are_province_level(app, client, _cleanup):
    with app.app_context():
        _mk_visit("广东潮州")
        _mk_visit("广东广州")
        _mk_visit("北京北京")
    d = client.get("/api/stats/dashboard").get_json()
    names = [x["region"] for x in d["active_regions"]]
    assert "广东" in names and "北京" in names
    assert all("潮州" not in n and "广州" not in n for n in names)
    gd = {x["region"]: x["count"] for x in d["active_regions"]}
    assert gd["广东"] >= 2, "同省不同市必须合并计数"

    s = client.get("/api/stats/summary").get_json()
    all_names = [x["region"] for x in s["regions_all"]]
    assert "广东" in all_names
    assert all("潮州" not in n and "广州" not in n for n in all_names)


def test_summary_hot_searches_masked(app, client, _cleanup):
    # 正常词后缀用纯字母随机：token_hex 偶发出现 7 位以上连续数字，会被
    # public_keyword 的「长数字串」规则过滤（CI 曾随机命中 v790kwf8982434）
    kw_ok = "v790kw" + "".join(secrets.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(8))
    phone = "13912345678"
    email = "v790kw" + _r() + "@example.com"
    with app.app_context():
        for _ in range(40):
            db.session.add(SearchLog(keyword=phone, date=stats.today_str()))
            db.session.add(SearchLog(keyword=email, date=stats.today_str()))
        for _ in range(3):
            db.session.add(SearchLog(keyword=kw_ok, date=stats.today_str()))
        db.session.commit()
    d = client.get("/api/stats/summary").get_json()
    kws = [x["keyword"] for x in d["hot_searches"]]
    assert kw_ok in kws, "正常词应保留"
    assert phone not in kws, "手机号形态的搜索词不得展示"
    assert email not in kws, "邮箱形态的搜索词不得展示"


def test_referrers_only_return_origin(app, client, _cleanup):
    with app.app_context():
        _mk_visit("广东广州", referrer="https://Example.com/path?token=secret")
        _mk_visit("广东广州", referrer="https://example.com/other")
    d = client.get("/api/stats/referrers?days=30").get_json()
    items = {x["source"]: x["count"] for x in d["items"]}
    assert "https://example.com" in items
    assert items["https://example.com"] >= 2, "同 origin 不同路径要合并"
    assert all("token" not in s and "/path" not in s and "/other" not in s for s in items)


def test_annual_regions_province_level(app, client, _cleanup):
    with app.app_context():
        _mk_visit("广东潮州")
        _mk_visit("广东广州")
        _mk_visit("美国加利福尼亚")
    d = client.get("/api/review/annual").get_json()
    names = [x["region"] for x in d["regions"]]
    assert "广东" in names and "美国" in names
    assert all("潮州" not in n and "加利福尼亚" not in n for n in names)


def test_geo_visitors_matches_short_region_format(app, client, _cleanup):
    """VisitLog.region 存的是 short_region 的「广东潮州」（无 · 分隔），geo 聚合必须命中。"""
    with app.app_context():
        _mk_visit("广东潮州")
    d = client.get("/api/geo/visitors?days=365").get_json()
    prov = {x["name"]: x["count"] for x in d["provinces"]}
    assert prov.get("广东省", 0) >= 1, f"geo 省聚合未命中：{prov}"


# ================= C. 前端合并守卫 =================

def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def test_annual_view_removed_and_route_redirects():
    assert not os.path.exists(os.path.join(ROOT, "vue-frontend", "src", "views",
                                           "AnnualView.vue")), "AnnualView.vue 应已删除"
    router = _read("vue-frontend/src/router.js")
    assert "AnnualView" not in router
    assert 'path: "/annual", redirect: "/stats"' in router
    app_vue = _read("vue-frontend/src/App.vue")
    assert 'to="/annual"' not in app_vue, "抽屉导航不应再单列 /annual"
    admin_base = _read("myblog/templates/admin/base.html")
    assert 'href="/annual"' not in admin_base
    assert 'href="/stats"' in admin_base


def test_stats_view_contains_merged_annual_blocks():
    st = _read("vue-frontend/src/views/StatsView.vue")
    for token in ("geo-svg", "ar-badges", "/api/milestones", "/api/geo/visitors",
                  "访客地图", "访客地域 TOP 8", "成就徽章", "年度回顾"):
        assert token in st, f"StatsView 缺合并后的年度区块标记：{token}"
    assert "查看完整年度回顾" not in st
    assert "/tags/${t.slug}" not in st, "标签链接应指向 /tag/:slug（/tags/:slug 是死链）"
    assert "/tag/${t.slug}" in st


def test_stats_view_has_no_private_metric_cards():
    st = _read("vue-frontend/src/views/StatsView.vue")
    for token in ("今日新增订阅", "订阅总数", "未读评论", "subs_total", "new_subs_today",
                  "comments_unread", "subs_dod", "subs_wow"):
        assert token not in st, f"公开统计页不应再展示内部指标：{token}"
