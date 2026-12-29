# -*- coding: utf-8 -*-
# 主题中心后台页（v3.16.0）：仅超管可进入；实际「应用」走 /api/theme（AJAX + CSRF）。
import contextlib

from ._helpers import super_required, log_audit, admin_bp     # admin_bp = 同一蓝图对象
from flask import flash, redirect, render_template, request, url_for
from models import Setting, db
from themes import THEME_PRESETS, current_theme, safe_logo_url
from utils import get_setting
import theme_bundles as bundles


@admin_bp.route("/theme-center")
@super_required
def theme_center():
    # v4.7.4：把媒体库清单一并传进模板 —— 壁纸可以直接「从媒体库选」，
    # 不用每次重新上传同一张图。清单由 `collect_media()` 统一产出
    # （与媒体库页、移动端媒体 API 同一实现，不会出现两套口径）。
    # v7.6.0：头像也从同一份清单里选。
    from .media import collect_media
    active_id = (get_setting(bundles.ACTIVE_KEY) or "").strip()
    # 当前生效主题的展示名：激活了主题包用包名，否则用预设中文名 / 「自定义」
    cur = current_theme()
    active_name = ""
    if active_id:
        for b in bundles.list_bundles():
            if b["id"] == active_id:
                active_name = b["name"]
                break
    if not active_name:
        pid = cur["pack_id"] or ""
        if pid == "custom":
            active_name = "自定义配色"
        elif pid.startswith("bundle:"):
            active_name = pid.split(":", 1)[1]
        else:
            active_name = next((p["name"] for p in THEME_PRESETS if p["id"] == pid),
                               "经典蓝" if pid in ("", "default") else pid)
    return render_template("admin/theme_center.html",
                           presets=THEME_PRESETS, current=cur,
                           active_name=active_name,
                           bundles=[bundles.summary(b) for b in bundles.list_bundles()],
                           active_bundle_id=active_id,
                           logo_url=safe_logo_url(get_setting("site_logo")),
                           media=collect_media())


@admin_bp.route("/theme-center/profile", methods=["POST"])
@super_required
def theme_center_profile():
    """保存「站点形象」（v7.6.0）：头像 / 站点昵称 / 一句话简介。

    为什么不复用 /admin/settings：那是一张 6 组、几十个字段的大表单（SEO、页脚 HTML、
    反爬、生态统计…），改个头像和站名要在一堆技术项里翻。这里只收 3 个最常用的
    个性化字段，写的仍是同一批 Setting 键（site_name / site_description / site_logo），
    两处口径完全一致 —— 站点设置改了这里能看到，反之亦然。
    """
    name = (request.form.get("site_name") or "").strip()[:80]
    desc = (request.form.get("site_description") or "").strip()[:300]
    logo_raw = (request.form.get("site_logo") or "").strip()
    logo = safe_logo_url(logo_raw)

    # 改动前拍快照（与站点设置同一机制，可从「配置变更历史」回滚）
    with contextlib.suppress(Exception):
        import config_rollback as _cr
        _cr.snapshot_settings(["site_name", "site_description", "site_logo"],
                              reason="主题中心保存站点形象")

    if logo_raw and not logo:
        flash("头像地址无效（只接受本站媒体库 /static/uploads/ 下的图片），已保留原头像；其余字段照常保存。", "error")

    values = {"site_name": name, "site_description": desc}
    if logo or not logo_raw:
        values["site_logo"] = logo      # 非法地址不覆盖旧值；留空 = 主动清除
    for key, val in values.items():
        row = Setting.query.filter_by(key=key).first()
        if row:
            row.value = val
        else:
            db.session.add(Setting(key=key, value=val))
    db.session.commit()
    with contextlib.suppress(Exception):
        log_audit("theme", target="更新站点形象",
                  detail="头像：" + ("已更新" if logo else "已清除") + " / 站名：" + (name or "（空）"))
    flash("站点形象已保存")
    return redirect(url_for("admin.theme_center") + "#tc-brand")
