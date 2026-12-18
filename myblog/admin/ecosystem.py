# -*- coding: utf-8 -*-
"""v6.5.0 后台「生态管理」：管理前台 `/ecosystem` 的站点注册表。

站主反馈：
- 生态页只等 24 小时才清理离线站点、数字长期虚高（「总觉得很多人在用，其实没有」）；
- 需要后台能**单独验证**某个站点是否真的存在，并且能手动删除/隐藏假站点或离线站点。

本模块提供页面与 4 个动作（全部 `@super_required` + 全局 CSRF）：
- `GET  /admin/ecosystem`                  列表：在线/离线、首次/最近心跳、上次核验结果
- `POST /admin/ecosystem/site/<id>/verify` 服务端探测 `{url}/api/health`（走 outbound SSRF 防线）
- `POST /admin/ecosystem/site/<id>/delete` 删除单条记录（假站点/僵尸站点）
- `POST /admin/ecosystem/site/<id>/hidden` 从公开展示与公开统计中隐藏/恢复
- `POST /admin/ecosystem/prune`            立即清理离线站点（超过 `ONLINE_HOURS` 无心跳）

⚠️ **不改表结构**：隐藏列表与核验结果写入 `Setting` 两个 JSON 键
（`ecosystem_hidden_sites` / `ecosystem_verify_results`），站点数据仍是既有 `ecosystem_site` 表。
"""
from flask import flash, redirect, render_template, request, url_for

from ._helpers import (admin_bp, super_required, log_audit,
                       _current_user_or_none)
from models import db, EcosystemSite
import ecosystem


def _back():
    return redirect(url_for("admin.ecosystem_admin"))


@admin_bp.route("/ecosystem")
@super_required
def ecosystem_admin():
    """生态站点管理页（仅超管）：实时状态 + 核验/隐藏/删除操作。"""
    snap = ecosystem.admin_snapshot()
    return render_template("admin/ecosystem.html", **snap)


@admin_bp.route("/ecosystem/site/<int:site_id>/verify", methods=["POST"])
@super_required
def ecosystem_site_verify(site_id):
    """单独核验一个站点是否真实存在（服务端出站探测 /api/health）。"""
    row = db.session.get(EcosystemSite, site_id)
    if not row:
        flash("站点记录不存在（可能已被删除或清理）")
        return _back()
    res = ecosystem.verify_site(row)
    label = row.url or ("匿名站点 " + (row.site_key or "")[:10])
    msg = ("核验成功：" if res["ok"] else "核验失败：") + (res.get("message") or "")
    flash("%s — %s" % (label, msg))
    log_audit("ecosystem_verify", "ecosystem_site", row.id, msg[:200],
              user=_current_user_or_none())
    return _back()


@admin_bp.route("/ecosystem/site/<int:site_id>/delete", methods=["POST"])
@super_required
def ecosystem_site_delete(site_id):
    """删除一条站点记录（并清掉它的隐藏标记与核验记录）。"""
    row = db.session.get(EcosystemSite, site_id)
    if not row:
        flash("站点记录不存在（可能已被删除或清理）")
        return _back()
    label = row.url or ("匿名站点 " + (row.site_key or "")[:10])
    ok = ecosystem.delete_site(site_id)
    if ok:
        flash("已删除站点：%s" % label)
        log_audit("ecosystem_delete", "ecosystem_site", site_id, label[:200],
                  user=_current_user_or_none())
    else:
        flash("删除失败，请稍后重试")
    return _back()


@admin_bp.route("/ecosystem/site/<int:site_id>/hidden", methods=["POST"])
@super_required
def ecosystem_site_hidden(site_id):
    """从公开展示与公开统计中隐藏 / 恢复某个站点（不删除数据）。"""
    row = db.session.get(EcosystemSite, site_id)
    if not row:
        flash("站点记录不存在（可能已被删除或清理）")
        return _back()
    hide = (request.form.get("hide") or "1").strip() not in ("0", "false", "no", "off")
    if not ecosystem.set_site_hidden(row.site_key, hide):
        flash("保存隐藏状态失败，请稍后重试")
        return _back()
    label = row.url or ("匿名站点 " + (row.site_key or "")[:10])
    if hide:
        flash("已从生态页隐藏：%s（仍保留在后台列表，可随时恢复）" % label)
        log_audit("ecosystem_hide", "ecosystem_site", row.id, label[:200],
                  user=_current_user_or_none())
    else:
        flash("已恢复公开展示：%s" % label)
        log_audit("ecosystem_unhide", "ecosystem_site", row.id, label[:200],
                  user=_current_user_or_none())
    return _back()


@admin_bp.route("/ecosystem/prune", methods=["POST"])
@super_required
def ecosystem_prune():
    """手动立即清理当前离线站点（超过在线窗口无心跳；不必等每小时调度）。"""
    removed = ecosystem.prune_stale_sites(stale_hours=ecosystem.ONLINE_HOURS)
    if removed:
        flash("已清理 %d 个超过 %d 小时无心跳的离线站点" % (removed, ecosystem.ONLINE_HOURS))
        log_audit("ecosystem_prune", "ecosystem_site", None,
                  "removed=%d hours=%d" % (removed, ecosystem.ONLINE_HOURS),
                  user=_current_user_or_none())
    else:
        flash("没有超过 %d 小时无心跳的离线站点需要清理" % ecosystem.ONLINE_HOURS)
    return _back()
