# -*- coding: utf-8 -*-
# 自动切片自 admin.py（v3.11.0）：原样搬运，路由/行为不变。
from ._helpers import _current_user_or_none, admin_required, log_audit, admin_bp     # 同一蓝图对象
from flask import flash, redirect, render_template, request, url_for
from models import Comment, Post, db


def _notify_reply_after_approve(c):
    """v7.4.0：待审核评论通过后再补发「被回复」通知（提交时评论不可见，不能先推）。"""
    from utils import notify_reply
    if not c.parent_id:
        return
    parent = db.session.get(Comment, c.parent_id)
    post = db.session.get(Post, c.post_id)
    if not parent or not post:
        return
    notify_reply(parent.author, c.author, c.content, f"/post/{post.slug}#comments")


@admin_bp.route("/comments", methods=["GET"])
@admin_required
def comments():
    # 审核流：支持 ?status=pending 只看待审核
    status = request.args.get("status", "")
    q = Comment.query
    if status == "pending":
        q = q.filter_by(approved=False)
    elif status == "approved":
        q = q.filter_by(approved=True)
    rows = q.order_by(Comment.created_at.desc()).all()
    pending_count = Comment.query.filter_by(approved=False).count()
    return render_template("admin/comments.html", comments=rows, status=status, pending_count=pending_count)

@admin_bp.route("/comment/<int:cid>/approve", methods=["POST"])
@admin_required
def approve_comment(cid):
    """审核通过评论。"""
    c = Comment.query.get_or_404(cid)
    was_pending = not c.approved
    c.approved = True
    db.session.commit()
    if was_pending:
        _notify_reply_after_approve(c)   # v7.4.0：只对首次通过的补发，重复点不双发
    flash("评论已通过审核")
    return redirect(url_for("admin.comments", status="pending"))

@admin_bp.route("/comment/<int:cid>/reject", methods=["POST"])
@admin_required
def reject_comment(cid):
    """驳回评论（删除，相当于拒绝显示）。"""
    c = Comment.query.get_or_404(cid)
    db.session.delete(c)
    db.session.commit()
    flash("评论已驳回并删除")
    return redirect(url_for("admin.comments", status="pending"))

@admin_bp.route("/comment/<int:cid>/read", methods=["POST"])
@admin_required
def mark_comment_read(cid):
    """单条评论标记为已读。"""
    c = Comment.query.get_or_404(cid)
    c.is_read = True
    db.session.commit()
    return redirect(url_for("admin.comments"))

@admin_bp.route("/comments/read-all", methods=["POST"])
@admin_required
def mark_all_comments_read():
    """全部评论标记为已读。"""
    Comment.query.filter_by(is_read=False).update({"is_read": True})
    db.session.commit()
    flash("全部评论已标记为已读")
    return redirect(url_for("admin.comments"))

@admin_bp.route("/comment/<int:cid>/delete", methods=["POST"])
@admin_required
def delete_comment(cid):
    c = Comment.query.get_or_404(cid)
    db.session.delete(c)
    db.session.commit()
    flash("评论已删除")
    return redirect(url_for("admin.comments"))

@admin_bp.route("/comments/batch-approve", methods=["POST"])
@admin_required
def batch_approve_comments():
    """批量通过评论：表单传入待审 comment id 列表（name=ids，多选）。"""
    ids = [int(x) for x in request.form.getlist("ids") if x.isdigit()]
    if not ids:
        flash("请先勾选要通过的评论")
        return redirect(url_for("admin.comments"))
    approved = 0
    newly = []
    for cid in ids:
        c = Comment.query.get(cid)
        if c and not c.approved:
            c.approved = True
            newly.append(c)
            approved += 1
    db.session.commit()
    for c in newly:
        _notify_reply_after_approve(c)   # v7.4.0：批量通过同样补发被回复通知
    log_audit("batch_approve", "comment", None, f"批量通过 {approved} 条评论", user=_current_user_or_none())
    flash(f"已批量通过 {approved} 条评论")
    return redirect(url_for("admin.comments"))

@admin_bp.route("/comments/batch-delete", methods=["POST"])
@admin_required
def batch_delete_comments():
    """批量删除评论：表单传入 comment id 列表（name=ids，多选）。"""
    ids = [int(x) for x in request.form.getlist("ids") if x.isdigit()]
    if not ids:
        flash("请先勾选要删除的评论")
        return redirect(url_for("admin.comments"))
    deleted = 0
    for cid in ids:
        c = Comment.query.get(cid)
        if c:
            db.session.delete(c)
            deleted += 1
    db.session.commit()
    log_audit("batch_delete", "comment", None, f"批量删除 {deleted} 条评论", user=_current_user_or_none())
    flash(f"已批量删除 {deleted} 条评论")
    return redirect(url_for("admin.comments"))
