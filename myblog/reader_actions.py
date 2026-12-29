"""读者动作台账：收藏 / 文章点赞去重 / 评论表情回应去重（v7.4.0）

一张表 `reader_action`（模型 `ReaderAction`）+ 唯一键
`(reader_id, kind, target_id, extra)` 承载三类动作，全部服务端幂等。

身份口径（与 gamify.Reader 一致）：
- 登录用户：按 `Reader.user_id` 归并**全部**读者档案（跨设备登录后动作跟随账号）；
- 匿名访客：按 `reader_token` Cookie 识别（同浏览器持久）；
- 隐私边界：登出后，浏览器残留的已绑定 Cookie 不再代表该账号，
  匿名读写用一份新的匿名档案，避免共享设备上泄露上一个登录者的收藏/点赞。

为什么不做在 `PointLog`：那张表是积分流水（有分值、按 2 年清理、唯一键按「天」
去重），塞 0 分动作会污染语义；`ReaderAction` 是长期状态，不参与保留清理。
"""

import secrets

from flask import request, session

from models import db, Reader, ReaderAction, User
from gamify import READER_COOKIE, READER_COOKIE_MAXAGE

KIND_LIKE = "like"
KIND_REACT = "react"
KIND_FAV = "fav"


def _session_uid():
    uid = session.get("user_id")
    return uid if uid else None


def _cookie_reader():
    tok = request.cookies.get(READER_COOKIE)
    if not tok:
        return None
    return Reader.query.filter_by(token=tok).first()


def identity_reader_ids():
    """当前身份关联的全部 reader id（**只读**，不创建任何行）。

    - 登录用户：user_id 等于当前账号的全部 Reader；若浏览器还挂着一份未绑定
      的匿名档案（登录前访问留下的），也一并算进来（与 /api/reader/me 的绑定口径一致）。
    - 匿名访客：仅「未绑定账号」的当前 Cookie 档案；没有则返回空列表。
    """
    uid = _session_uid()
    r = _cookie_reader()
    if uid:
        ids = [rid for (rid,) in db.session.query(Reader.id).filter_by(user_id=uid).all()]
        if r is not None and r.user_id is None and r.id not in ids:
            ids.append(r.id)
        return ids
    if r is not None and r.user_id is None:
        return [r.id]
    return []


def acting_reader():
    """当前请求的写入身份 → (reader, is_new)。

    登录用户优先复用已绑定的 Cookie 档案；若 Cookie 属于别的账号（共享浏览器），
    新建一份绑定当前账号的档案并下发新 Cookie，绝不把动作记到别人头上。
    """
    uid = _session_uid()
    r = _cookie_reader()
    if uid:
        if r is not None and r.user_id == uid:
            return r, False
        if r is not None and r.user_id is None:
            r.user_id = uid
            if not r.display_name:
                u = db.session.get(User, uid)
                if u:
                    r.display_name = u.username
            db.session.commit()
            return r, False
        nr = Reader(token=secrets.token_hex(24), user_id=uid)
        db.session.add(nr)
        db.session.commit()
        return nr, True
    if r is not None and r.user_id is None:
        return r, False
    nr = Reader(token=secrets.token_hex(24))
    db.session.add(nr)
    db.session.commit()
    return nr, True


def has(kind, target_id, extra=""):
    """当前身份是否已记录该动作（只读，不创建读者档案）。"""
    ids = identity_reader_ids()
    if not ids:
        return False
    return db.session.query(ReaderAction.id).filter(
        ReaderAction.reader_id.in_(ids),
        ReaderAction.kind == kind,
        ReaderAction.target_id == target_id,
        ReaderAction.extra == (extra or ""),
    ).first() is not None


def record(kind, target_id, extra=""):
    """记录动作（幂等）→ (created, reader, is_new)。

    并发下依靠 `uq_reader_action` 兜底：撞键回滚并返回 created=False。
    只有 created=True 时调用方才应改计数（赞/表情计数）。
    """
    from sqlalchemy.exc import IntegrityError

    extra = extra or ""
    if has(kind, target_id, extra):
        return False, None, False
    r, is_new = acting_reader()
    # 绑定/新建后身份集合可能变化（跨设备同账号）：再查一次，避免重复计分计数
    if has(kind, target_id, extra):
        return False, r, is_new
    try:
        db.session.add(ReaderAction(reader_id=r.id, kind=kind, target_id=target_id, extra=extra))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return False, r, is_new
    return True, r, is_new


def remove(kind, target_id, extra=""):
    """删除当前身份（全部关联 reader）的该动作 → 删除行数。"""
    extra = extra or ""
    ids = identity_reader_ids()
    if not ids:
        return 0
    n = ReaderAction.query.filter(
        ReaderAction.reader_id.in_(ids),
        ReaderAction.kind == kind,
        ReaderAction.target_id == target_id,
        ReaderAction.extra == extra,
    ).delete(synchronize_session=False)
    if n:
        db.session.commit()
    return int(n or 0)


def mine_for(kind, target_ids):
    """批量取当前身份在某些目标上的动作 → {target_id: [extra, ...]}。"""
    ids = identity_reader_ids()
    tids = [int(x) for x in target_ids if x is not None]
    if not ids or not tids:
        return {}
    rows = ReaderAction.query.filter(
        ReaderAction.reader_id.in_(ids),
        ReaderAction.kind == kind,
        ReaderAction.target_id.in_(tids),
    ).all()
    out = {}
    for a in rows:
        out.setdefault(a.target_id, [])
        if a.extra not in out[a.target_id]:
            out[a.target_id].append(a.extra)
    return out


def attach_cookie(resp, reader, is_new):
    """新读者档案首次写入时下发 reader_token Cookie（与 gamify 同参数）。"""
    if resp is not None and reader is not None and is_new and getattr(reader, "token", ""):
        resp.set_cookie(READER_COOKIE, reader.token, max_age=READER_COOKIE_MAXAGE,
                        httponly=True, samesite="Lax", path="/")
    return resp
