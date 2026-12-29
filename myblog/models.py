"""数据库模型定义。
使用 SQLAlchemy ORM，所有表结构都在这里描述，运行时会自动建表。
"""
from flask_sqlalchemy import SQLAlchemy
from _time import utcnow

db = SQLAlchemy()


class Post(db.Model):
    """文章表"""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(220), unique=True, nullable=False)  # 网址用的短名
    summary = db.Column(db.String(400))                            # 摘要
    content = db.Column(db.Text)                                   # 正文（Markdown）
    cover = db.Column(db.String(500))                             # 封面图 URL（可选）
    category_id = db.Column(db.Integer, db.ForeignKey("category.id"))
    author_id = db.Column(db.Integer, default=None)  # 作者 id（普通用户发表的文章记录；管理员/旧文章为 None）
    # 作者关系：author_id 并非真正的外键（旧数据/管理员的文章为 None），用 primaryjoin 显式关联
    author = db.relationship("User", primaryjoin="Post.author_id == User.id",
                             foreign_keys=[author_id], viewonly=True)
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    published = db.Column(db.Boolean, default=True)                # 是否发布
    # 定时发布时间：为空=立即发布/已发布；不为空且未来时间=定时待发布（到点后由后台线程翻 published）
    scheduled_at = db.Column(db.DateTime, nullable=True)
    is_pinned = db.Column(db.Boolean, default=False)               # 是否置顶（首页/列表优先展示）
    # 置顶申请（v2.8.1）：普通用户无直接置顶权，需向超管申请；超管批准后才 is_pinned=True
    pin_requested = db.Column(db.Boolean, default=False)           # 是否已提交置顶申请（待审批）
    # SEO 单独字段（v2.8.0）：独立的页面描述与关键词，缺省回退到 summary/标签
    seo_description = db.Column(db.Text)                            # 页面 meta description（搜索引擎摘要）
    seo_keywords = db.Column(db.String(300))                        # 页面 meta keywords（逗号分隔）
    # ===== v3.0.0 新增字段 =====
    # 字数统计 + 预计阅读时长（由正文自动计算，存储以便排序/展示）
    word_count = db.Column(db.Integer, default=0)                   # 正文中文字数（粗略：中文字+英文词）
    reading_minutes = db.Column(db.Integer, default=0)             # 预计阅读时长（分钟，按 300 字/分估算）
    # 文章打赏（仅超级管理员可在每篇结尾开关，v3.0.0 功能14）
    reward_enabled = db.Column(db.Boolean, default=False)         # 该篇是否开启打赏
    reward_qr = db.Column(db.String(500), default="")               # 打赏二维码图片 URL（留空用全局默认）
    # 超级管理员隐私空间（v3.0.0 功能13）：is_private=True 的文章仅超管可见
    is_private = db.Column(db.Boolean, default=False)              # 是否隐私文章（仅超管可见）
    # 回收站（v3.0.0 功能5）：deleted=True 表示进入回收站（软删除），不出现在前台/列表
    in_trash = db.Column(db.Boolean, default=False)                 # 是否已在回收站（软删除）
    deleted_at = db.Column(db.DateTime, nullable=True)             # 进入回收站时间（用于排序/保留期）
    views = db.Column(db.Integer, default=0)                       # 阅读量
    likes = db.Column(db.Integer, default=0)                       # 点赞数
    comments = db.relationship("Comment", backref="post", cascade="all, delete-orphan", lazy="dynamic")
    tags = db.relationship("Tag", secondary="post_tag", backref="posts")
    series_id = db.Column(db.Integer, db.ForeignKey("series.id"), nullable=True)  # 所属专栏/系列
    series = db.relationship("Series", backref=db.backref("posts", lazy="dynamic"),
                             foreign_keys=[series_id],
                             primaryjoin="Series.id == Post.series_id")
    # ===== v3.9.1 正文渲染缓存 =====
    # content_html：Markdown 渲染 + XSS 清洗后的 HTML 结果（缓存，可为空）。
    # content_hash：渲染时的正文指纹（版本号 + 正文 sha256），正文一变指纹即变、缓存自动失效。
    # 二者仅作缓存，永远不对外直接展示——出口仍是 render_post_html()（渲染失败也只是变慢）。
    content_html = db.Column(db.Text)
    content_hash = db.Column(db.String(64))
    # ===== 内容多语言（M1 翻译配对，v3.21.0）=====
    # lang：本篇文章的语言代码（zh / en / ja ...），默认 zh。
    # translation_group：同组译文共享标识；为空 = 独立文章（无译文）。
    # 译文 = 独立 Post，各自独立 URL；渲染/OG/SEO 全复用现有机制。
    lang = db.Column(db.String(10), default="zh", nullable=False)
    translation_group = db.Column(db.String(64), index=True, default="")
    # v3.24.0：AI 摘要与 AI 标签建议。**原先存在 Setting KV 的 `ai_summary_<id>` /
    # `ai_tags_<id>` 里** —— 与 `react_<id>` 同为「UGC 当设置存」的反模式。
    # 它们是**每篇文章一份**的内容，就该挂在文章自己的行上（区别于手填的 `summary`）。
    ai_summary = db.Column(db.Text, nullable=True)
    ai_tags = db.Column(db.Text, nullable=True)

    # 列表/搜索的热路径：visible_posts_query() 按三态过滤后按 created_at 排序。
    # 等值列在前、排序列在后，SQLite 才能用同一个索引完成过滤 + 排序。
    __table_args__ = (
        db.Index("ix_post_visibility_created",
                 "published", "in_trash", "is_private", "created_at"),
    )

    @classmethod
    def in_group(cls, group, base_query=None):
        """返回同 translation_group 的全部文章（含各语言），用于 hreflang / 译文入口。

        v5.3.3 审计：默认必须走 ``visible_posts_query()`` —— 原实现直接
        ``cls.query.filter_by(...)``，把私密/草稿/回收站译文的标题与 slug
        通过 `/api/post/<slug>`、sitemap、RSS、OG 壳页吐给匿名访客。
        需要更高可见范围（如超管查看自己的隐私文章）时由调用方显式传 base_query。
        """
        if not group:
            return []
        q = base_query if base_query is not None else visible_posts_query()
        return q.filter_by(translation_group=group).all()

    def counterpart(self, lang, base_query=None):
        """返回同组指定语言的文章（经 base_query 控制可见性）；无则 None。"""
        if not self.translation_group or not lang:
            return None
        q = base_query if base_query is not None else self.__class__.query
        return q.filter_by(translation_group=self.translation_group, lang=lang).first()


class Category(db.Model):
    """分类表"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    slug = db.Column(db.String(90), unique=True, nullable=False)
    posts = db.relationship("Post", backref="category", lazy="dynamic")


class Tag(db.Model):
    """标签表"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    slug = db.Column(db.String(90), unique=True, nullable=False)


class PostTag(db.Model):
    """文章与标签的关联表（多对多）"""
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), primary_key=True)
    tag_id = db.Column(db.Integer, db.ForeignKey("tag.id"), primary_key=True)


class Comment(db.Model):
    """评论表"""
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)
    author = db.Column(db.String(80), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    approved = db.Column(db.Boolean, default=True)  # True=显示，False=待审核
    ip = db.Column(db.String(64), default="")       # 评论者 IP（用于回填归属地）
    region = db.Column(db.String(64), default="")   # 归属地（如 广东·广州），异步解析回填
    device = db.Column(db.String(120), default="")  # 设备信息（如 手机 · Android · Chrome）
    parent_id = db.Column(db.Integer, db.ForeignKey("comment.id"), nullable=True)  # 回复的父评论 id（嵌套回复）
    reply_to = db.Column(db.String(80), default="")  # 被回复者昵称（前端 @ 显示用）
    likes = db.Column(db.Integer, default=0)         # 评论点赞数
    is_read = db.Column(db.Boolean, default=False)   # 管理员是否已读（新消息提醒）
    email_hash = db.Column(db.String(32), default="")  # v3.15.3 功能1：邮箱 MD5（仅存哈希，明文不落库）
    # v3.24.0：评论表情回应计数，JSON `{"👍": 3}`。**原先存在 Setting KV 的
    # `react_<comment_id>` 里** —— 那是把 UGC 当设置存，会随评论数无限增长，
    # 且被 6 处 `Setting.query.all()` 全表加载一起拖出来。评论本来就有一行，
    # UGC 归到自己的行上即可，无需新表。
    reactions = db.Column(db.Text, nullable=True)

    # 评论列表 / 计数 / 审核都按 post_id（+ approved）过滤；没有索引会全表扫。
    __table_args__ = (
        db.Index("ix_comment_post_approved", "post_id", "approved"),
    )


class FriendLink(db.Model):
    """友情链接表"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    url = db.Column(db.String(300), nullable=False)
    description = db.Column(db.String(200))
    sort = db.Column(db.Integer, default=0)  # 排序，越小越靠前
    rss_url = db.Column(db.String(300), default="")  # 该友链站点的 RSS 地址（留空则不参与「博客圈」聚合）


class Setting(db.Model):
    """站点设置（键值对存储，如站点标题、关于内容、天气坐标等）"""
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), unique=True, nullable=False)
    value = db.Column(db.Text)


class VisitLog(db.Model):
    """访客访问日志（统计累计访问、区域排行榜、时段分布用）"""
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.String(10), index=True)    # 本地日期 YYYY-MM-DD
    hour = db.Column(db.Integer, default=0)        # 访问时段 0-23
    ip = db.Column(db.String(64), index=True)
    region = db.Column(db.String(64), default="")  # 属地（如 浙江·杭州），后台线程异步解析回填
    path = db.Column(db.String(255), default="")
    post_id = db.Column(db.Integer, default=None)  # 若访问的是文章页，记录文章 id
    created_at = db.Column(db.DateTime, default=utcnow)
    is_bot = db.Column(db.Boolean, default=False, index=True)   # 是否爬虫/Bot（v3.7.1）
    bot_name = db.Column(db.String(60), default="")             # 具体爬虫名（Googlebot 等，v3.7.1）
    bot_category = db.Column(db.String(20), default="")         # search/ai/tool/unknown（v3.7.1）
    referrer = db.Column(db.String(300), default="")            # v3.17.3：访问来源（仅存 origin，防 query 泄漏隐私）
    # v4.9.0：设备类型（手机 / 平板 / 电脑 / 爬虫）与浏览器（Chrome / Safari / 微信…）。
    # 只存 parse_device() 解析后的粗分类，**不落原始 UA**——原始 UA 含型号与插件指纹，
    # 可指纹化，个人博客无留存必要（与 referrer 只存 origin 同一条隐私收口原则）。
    device = db.Column(db.String(40), default="")
    browser = db.Column(db.String(40), default="")


class ReadLog(db.Model):
    """文章阅读记录（同一访客同一篇累加 read_count，用于"反复阅读"统计）"""
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)
    ip = db.Column(db.String(64), index=True)
    read_count = db.Column(db.Integer, default=1)
    # v4.5.0：累计停留秒数。平均阅读时间由 SUM(duration)/SUM(read_count) 得出。
    # 之所以加在 ReadLog 而不是 VisitLog：ReadLog 已经按 (post_id, ip) 唯一，
    # 累加语义天然成立；而 VisitLog 是「每次访问一行」的流水，
    # 拿它算时长必须先配对相邻记录，离开页面后无后续记录会严重低估。
    duration = db.Column(db.Integer, default=0, server_default="0")
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    __table_args__ = (db.UniqueConstraint("post_id", "ip", name="uq_read_post_ip"),)


class SearchLog(db.Model):
    """搜索词记录（统计常搜词汇）"""
    id = db.Column(db.Integer, primary_key=True)
    keyword = db.Column(db.String(120), index=True)
    date = db.Column(db.String(10), index=True)
    created_at = db.Column(db.DateTime, default=utcnow)


class IpRegion(db.Model):
    """IP 属地缓存（避免每个访客都请求在线查询接口）"""
    id = db.Column(db.Integer, primary_key=True)
    ip = db.Column(db.String(64), unique=True, index=True)
    region = db.Column(db.String(64), default="")
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)


class BotBlock(db.Model):
    """反爬限流封禁记录（v3.8.0）。记录被限流 / 封禁的 IP 与对应 Bot。"""
    id = db.Column(db.Integer, primary_key=True)
    ip = db.Column(db.String(64), index=True)
    bot_name = db.Column(db.String(60), default="")          # 命中 Bot 名称（空=真人高频）
    bot_category = db.Column(db.String(20), default="")      # search/ai/tool/unknown/空
    hit_count = db.Column(db.Integer, default=1)             # 触发限流的累计次数
    reason = db.Column(db.String(40), default="")            # rate_human/rate_tool/rate_ai
    blocked_until = db.Column(db.DateTime, default=None)     # 封禁截止（None=仅记录未封禁）
    active = db.Column(db.Boolean, default=True, index=True) # 是否仍在封禁 / 监控中
    first_seen = db.Column(db.DateTime, default=utcnow)
    last_seen = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)


# 用户角色（权限等级从高到低）
ROLE_SUPER = "super"   # 超级管理员：拥有全部权限，可管理其他用户，不可被删除/降级
ROLE_ADMIN = "admin"   # 管理员：可进入后台管理内容（文章/分类/标签/评论/设置）
ROLE_USER = "user"     # 普通用户：可注册、登录、发表评论


class User(db.Model):
    """用户表：注册用户 + 后台管理员。
    角色说明见 ROLE_* 常量。
    """
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False)
    email = db.Column(db.String(120))
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(16), default=ROLE_USER, nullable=False)
    must_change_password = db.Column(db.Boolean, default=True)  # True=首次进入后台需先设置账号密码
    created_at = db.Column(db.DateTime, default=utcnow)
    # v3.1.6 中优：会话版本号（改密码 / 超管踢下线时 +1，旧会话全部失效）
    session_version = db.Column(db.Integer, default=0)

    def set_password(self, raw):
        from werkzeug.security import generate_password_hash
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        from werkzeug.security import check_password_hash
        return check_password_hash(self.password_hash, raw)

    @property
    def is_super(self):
        return self.role == ROLE_SUPER

    @property
    def is_admin_role(self):
        """能否进入后台（超级管理员 + 管理员）。"""
        return self.role in (ROLE_SUPER, ROLE_ADMIN)

    def bump_session_version(self):
        """v3.1.6：会话版本号 +1（改密码 / 超管踢下线时调用），使该用户所有旧会话立即失效。"""
        self.session_version = (self.session_version or 0) + 1
        db.session.commit()
        return self.session_version

    @property
    def role_label(self):
        return {"super": "超级管理员", "admin": "管理员", "user": "普通用户"}.get(self.role, self.role)


class Moment(db.Model):
    """微动态（微博客）：作者发的短内容，可点赞、可评论。"""
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    author = db.relationship("User", foreign_keys=[author_id], viewonly=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    likes = db.Column(db.Integer, default=0)
    comments = db.relationship("MomentComment", backref="moment",
                               cascade="all, delete-orphan", lazy="dynamic")


class MomentComment(db.Model):
    """微动态评论。"""
    id = db.Column(db.Integer, primary_key=True)
    moment_id = db.Column(db.Integer, db.ForeignKey("moment.id"), nullable=False)
    author = db.Column(db.String(80), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    ip = db.Column(db.String(64), default="")       # 评论者 IP（异步回填归属地）
    region = db.Column(db.String(64), default="")   # 归属地
    device = db.Column(db.String(120), default="")  # 设备信息


class SocialAccount(db.Model):
    """作者的社交账号（广场页「我的社交账号」墙）。"""
    id = db.Column(db.Integer, primary_key=True)
    platform = db.Column(db.String(40), nullable=False)   # 如 GitHub / Bilibili / 知乎 / 微博
    handle = db.Column(db.String(120), default="")         # 展示名 / @账号
    url = db.Column(db.String(300), nullable=False)
    sort = db.Column(db.Integer, default=0)                # 排序，越小越靠前


class Series(db.Model):
    """文章系列 / 专栏：多篇成系列，带上下篇导航。"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(110), unique=True, nullable=False)
    description = db.Column(db.String(400))
    cover = db.Column(db.String(500))
    sort = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=utcnow)


class Announcement(db.Model):
    """站点公告 / 置顶动态（首页顶部公告条）。"""
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)          # 公告内容（Markdown，渲染时清洗）
    level = db.Column(db.String(20), default="info")      # info / warning / success
    active = db.Column(db.Boolean, default=True)          # 是否启用
    dismissible = db.Column(db.Boolean, default=True)     # 访客能否关闭
    created_at = db.Column(db.DateTime, default=utcnow)


class Guestbook(db.Model):
    """留言墙：独立于文章评论的短留言。"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    author = db.Column(db.String(80), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    likes = db.Column(db.Integer, default=0)
    ip = db.Column(db.String(64), default="")
    region = db.Column(db.String(64), default="")
    device = db.Column(db.String(120), default="")
    is_read = db.Column(db.Boolean, default=False)   # 管理员是否已读（新消息提醒）


class Subscriber(db.Model):
    """邮件订阅者（Newsletter）。"""
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(160), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    active = db.Column(db.Boolean, default=True)
    unsub_token = db.Column(db.String(64), default="")  # 退订令牌（邮件退订链接用，一次性校验）


class Notification(db.Model):
    """站内通知：评论/动态 @ 某人时给对方生成的提醒。"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)  # 接收者
    content = db.Column(db.String(300), nullable=False)   # 通知文案（纯文本）
    link = db.Column(db.String(300), default="")          # 点击跳转地址（如 /post/xxx）
    is_read = db.Column(db.Boolean, default=False)        # 是否已读
    created_at = db.Column(db.DateTime, default=utcnow)


class AuditLog(db.Model):
    """后台操作日志（审计 trail，v3.0.0 功能4）。

    记录后台关键写操作（增删改文章/评论/用户/设置等），含操作人、动作、对象、
    来源 IP，便于事后追溯与责任定位。仅超管可见、可导出、可清空（保留 90 天以上）。
    """
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    username = db.Column(db.String(40), default="")     # 冗余存用户名，账号删除后仍可读
    action = db.Column(db.String(40), nullable=False)   # 动作类别：create/post/login/delete/...
    target = db.Column(db.String(60), default="")        # 操作对象类型：post/comment/user/setting/...
    target_id = db.Column(db.Integer, nullable=True)     # 操作对象 id
    detail = db.Column(db.String(300), default="")       # 简述，如文章标题/动作结果
    ip = db.Column(db.String(64), default="")
    success = db.Column(db.Boolean, default=True)        # 是否成功（登录失败/操作失败时为 False）
    # v3.25.2：结构化载荷（JSON 字符串），目前只用于「配置变更前的值快照」。
    # **为什么必须另起一列而不是塞 detail**：detail 是 String(300)，配置快照
    # 动辄几 KB，硬塞会被数据库截断/报错，而**截断的快照回滚回去就是错值** ——
    # 比没有快照更危险。
    # **为什么放审计表而不是新建快照表**：项目纪律「能走 log_audit 优先走审计表」。
    # 快照与「谁在何时改的」同处一行，天然对齐；新建表则两者可能不同步。
    payload = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=utcnow)


class RecycleBin(db.Model):
    """回收站：被删除文章的软删除存档（v3.0.0 功能5）。

    删除文章时不真正从 post 表移除，而是把快照存入回收站，并标记原 post.in_trash=True。
    支持从回收站还原（恢复 in_trash=False）或彻底删除（真正从 post 表移除 + 删 FTS）。
    """
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, nullable=True)      # 原 post.id（彻底删除后失效）
    title = db.Column(db.String(200), default="")
    slug = db.Column(db.String(220), default="")
    summary = db.Column(db.String(400))
    content = db.Column(db.Text)
    cover = db.Column(db.String(500))
    category_id = db.Column(db.Integer, nullable=True)
    author_id = db.Column(db.Integer, nullable=True)
    series_id = db.Column(db.Integer, nullable=True)
    deleted_by = db.Column(db.String(40), default="")   # 删除操作执行者用户名
    created_at = db.Column(db.DateTime, default=utcnow)  # 入站时间
    restored = db.Column(db.Boolean, default=False)     # 是否已还原（避免重复还原）


class LinkApplication(db.Model):
    """友情链接自助申请（v3.0.0 功能6）。

    访客在前台提交友链申请，后台审核通过后才正式加入 FriendLink 列表；
    审核中/被拒均可查看状态。避免开放前台直接写 FriendLink 表带来的 spam 风险。
    """
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    url = db.Column(db.String(300), nullable=False)
    description = db.Column(db.String(200), default="")
    email = db.Column(db.String(160), default="")       # 申请人联系邮箱（可选）
    status = db.Column(db.String(16), default="pending") # pending（待审）/ approved（通过）/ rejected（拒绝）
    applicant_ip = db.Column(db.String(64), default="")
    reviewer = db.Column(db.String(40), default="")      # 审核人用户名
    review_note = db.Column(db.String(200), default="") # 审核备注
    created_at = db.Column(db.DateTime, default=utcnow)
    reviewed_at = db.Column(db.DateTime, nullable=True)


class PostHistory(db.Model):
    """文章版本历史（v3.0.0 功能5）。

    每次保存/发布文章时，若正文或标题有变化，自动存一份快照（标题/正文/摘要/作者）。
    保留最近若干版本，支持对比与回滚（把某历史版本写回当前 post）。
    """
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)
    title = db.Column(db.String(200), default="")
    summary = db.Column(db.String(400))
    content = db.Column(db.Text)
    author = db.Column(db.String(40), default="")        # 编辑者用户名（冗余存，便于追溯）
    created_at = db.Column(db.DateTime, default=utcnow)
    __table_args__ = (db.Index("ix_post_history_post", "post_id"),)


def visible_posts_query(user=None):
    """返回「对访客可见」的文章查询（已发布 且 未到定时发布时间 且 未入回收站 且 非隐私）。

    定时发布：scheduled_at 为空或 <= 当前 UTC 时间，才对外可见；未来的定时文章
    暂不对外露出（列表/详情/搜索/归档/分类/标签/系列/热门/相关都走此条件）。
    回收站：in_trash=True 的文章（v3.0.0 软删除）前台永不出现。
    隐私空间：is_private=True 的文章仅超级管理员可见（v3.0.0 功能13）。
    后台管理（dashboard/my_posts）仍用裸 Post.query，方便查看/编辑定时草稿与隐私/回收站。

    参数 user：传入当前登录用户对象时，超级管理员可见隐私文章；普通访客/未登录一律过滤隐私。
    注意：本函数只负责「可见性过滤」，排序由各调用方自行 order_by。
    置顶优先：调用方应在 order_by 最前面加 Post.is_pinned.desc()。
    """
    now = utcnow()
    q = Post.query.filter(
        Post.published == True,
        Post.in_trash == False,
        db.or_(Post.scheduled_at.is_(None), Post.scheduled_at <= now),
    )
    # 隐私文章：非超管不可见（传入 user 且为 super 才放行）
    if not (user and getattr(user, "is_super", False)):
        q = q.filter(Post.is_private == False)
    return q


def hreflang_alternates(post, base, base_query=None):
    """生成 [(hreflang, url)] 列表（含 x-default），供 sitemap / OG / feed 互链防重复内容。

    - 独立文章（无 translation_group）：仅 x-default 指向自身。
    - 同组译文：列出每个语言版本 URL，并追加 x-default（优先 zh，否则首个成员）。
    调用方需传入站点 base（如 https://www.llhhy.cn，不含末尾斜杠）。

    v5.3.3 审计：成员列表默认经 ``visible_posts_query()`` 过滤；否则同组的
    私密/草稿译文的 slug 会随 sitemap / RSS / OG 壳页公开。传 base_query 可
    放宽到调用方自己的可见范围（例如超管会话）。
    """
    if post is None:
        return []
    if not post.translation_group:
        return [("x-default", f"{base}/post/{post.slug}")]
    members = Post.in_group(post.translation_group, base_query)
    if not members:
        # 当前文章本身不可见（如超管预览隐私稿）且同组无公开成员：
        # 只回自身，避免 members[0] 抛 IndexError。
        return [("x-default", f"{base}/post/{post.slug}")]
    out = []
    seen = set()
    for m in members:
        if m.lang in seen:
            continue
        seen.add(m.lang)
        out.append((m.lang, f"{base}/post/{m.slug}"))
    default = next((m for m in members if m.lang == "zh"), members[0])
    out.append(("x-default", f"{base}/post/{default.slug}"))
    return out


class SeoSubmission(db.Model):
    """主动推送收录记录（v3.19.0）——每篇 × 每引擎一行。

    为什么单独建表而不是 Setting KV：Setting 全表 query.all() 在 6 处被调用
    （含 app.py inject_globals 每次模板渲染），按文章写 <引擎>_push_<post_id>
    长 KV 会把它变成 O(n) 负担。这里改为「一行一提交结果」的关系表。

    迁移策略（明确记录，避免两边各写一半）：
        本表**暂由 app.py 的 db.create_all() 自愈创建**（随 _migrate_new_tables_v3
        一并生效），不走 Alembic。理由：当前 migrations/versions/* 的基线本身就是
        假迁移（stamp 出来的 db.create_all()），此时单为一张新表引入真实迁移脚本会
        造成两套体系并行。若日后启用真实 Alembic 迁移，本表需补一条 baseline 迁移。

    字段语义：
        engine  baidu / indexnow
        status  pending 待推送（未发送或已在队列）| ok 成功 | fail 失败 | quota 配额耗尽
    """
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False, index=True)
    engine = db.Column(db.String(16), nullable=False)          # "baidu" | "indexnow"
    status = db.Column(db.String(16), default="pending")       # pending|ok|fail|quota
    submitted_at = db.Column(db.DateTime, default=utcnow)
    response = db.Column(db.Text, default="")                  # 截断存，含返回码
    __table_args__ = (db.Index("ix_seo_sub_post_engine", "post_id", "engine", unique=True),)

    def __repr__(self):
        return f"<SeoSubmission post={self.post_id} {self.engine}={self.status}>"


# ======================================================================
# 读者积分勋章（v3.21.0 gamification）
# 设计：匿名访客用 reader_token（httpOnly cookie）标识；登录读者绑定 user_id。
# 积分由 gamify.py 的 award() 统一发放（带每日去重）；勋章按累计积分阈值自动授予。
# 新表由 app.py 的 _migrate_new_tables_v3 + db.create_all() 自愈创建（不走 Alembic），
# 与 SeoSubmission 同策略——理由见 models.SeoSubmission docstring。
# ======================================================================

class Reader(db.Model):
    """读者积分档案：匿名读者靠 token、登录读者靠 user_id 标识。"""
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True, index=True)
    display_name = db.Column(db.String(60), default="")      # 展示名（登录用户取 username，匿名留空）
    # 排行榜按 points 排序，加索引避免全表排序（reader 表随匿名访客长期增长）
    points = db.Column(db.Integer, default=0, index=True)
    created_at = db.Column(db.DateTime, default=utcnow)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)
    badges = db.relationship("ReaderBadge", backref="reader",
                             cascade="all, delete-orphan", lazy="dynamic")

    @property
    def name(self):
        if self.display_name:
            return self.display_name
        if self.user_id:
            u = db.session.get(User, self.user_id)
            if u:
                return u.username
        return "读者%d" % self.id


class PointLog(db.Model):
    """积分流水（v3.21.0）。同一读者 + 同一 reason + 同一 post + 同一天只计一次。

    去重有两层：**应用层**（`gamify.award()` 先查后插）+ **数据库层**（本表的唯一索引）。
    应用层有 TOCTOU 竞态——多 worker 并发时两个请求都能通过「先查」，所以必须有 DB 层兜底。
    """
    id = db.Column(db.Integer, primary_key=True)
    reader_id = db.Column(db.Integer, db.ForeignKey("reader.id"), nullable=False, index=True)
    reason = db.Column(db.String(20), nullable=False)   # read / comment / visit / share
    post_id = db.Column(db.Integer, nullable=True)
    delta = db.Column(db.Integer, default=0)
    day = db.Column(db.String(10), index=True)          # YYYY-MM-DD（去重键一部分）
    created_at = db.Column(db.DateTime, default=utcnow)

    # DB 级去重键。用 COALESCE 而非裸 post_id 的原因：post_id 可空，而 SQLite 与
    # Postgres 的 UNIQUE 都把 NULL 视作「互不相同」，朴素四列唯一键对 post_id IS NULL
    # 的行（visit / share 这类无文章的积分）根本不生效。哨兵取 -1：post_id 实际取值
    # ≥ 1，不可能与之冲突。
    __table_args__ = (
        db.Index("uq_pointlog_dedup", "reader_id", "reason",
                 db.text("COALESCE(post_id, -1)"), "day", unique=True),
    )


class Badge(db.Model):
    """勋章定义（v3.21.0）：累计积分达到 threshold 即自动授予。"""
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(60), nullable=False)
    description = db.Column(db.String(200), default="")
    icon = db.Column(db.String(20), default="🏅")        # emoji 图标（零静态资源）
    threshold = db.Column(db.Integer, default=0)


class ReaderBadge(db.Model):
    """读者已得勋章关联（v3.21.0）。"""
    id = db.Column(db.Integer, primary_key=True)
    reader_id = db.Column(db.Integer, db.ForeignKey("reader.id"), nullable=False, index=True)
    badge_id = db.Column(db.Integer, db.ForeignKey("badge.id"), nullable=False)
    badge = db.relationship("Badge")  # 经 badge_id 直接取勋章定义（key/name/icon…）
    earned_at = db.Column(db.DateTime, default=utcnow)
    __table_args__ = (db.UniqueConstraint("reader_id", "badge_id", name="uq_reader_badge"),)


class ReaderAction(db.Model):
    """读者动作台账（v7.4.0）：收藏 / 文章点赞 / 评论表情回应的服务端去重与跨设备记录。

    为什么新增表：这三类动作此前只靠浏览器 localStorage（或全无去重）——
    换设备就丢、清缓存可无限重复刷计数。用 `Reader` 身份（匿名靠 reader_token，
    登录按 user_id 归并全部读者档案）+ 唯一键 `(reader_id, kind, target_id, extra)`
    做服务端幂等，所有动作复用同一张表。
    - kind: `like`（target=文章 id）/ `fav`（target=文章 id）/ `react`（target=评论 id，extra=emoji）
    - 与 `PointLog`（积分流水）分开：动作是长期状态、不带分值，也不参与 2 年保留清理。
    """
    id = db.Column(db.Integer, primary_key=True)
    reader_id = db.Column(db.Integer, db.ForeignKey("reader.id"), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)
    target_id = db.Column(db.Integer, nullable=False)
    extra = db.Column(db.String(40), default="", nullable=False, server_default="")
    created_at = db.Column(db.DateTime, default=utcnow)
    __table_args__ = (
        db.Index("uq_reader_action", "reader_id", "kind", "target_id", "extra", unique=True),
        db.Index("ix_reader_action_kind_target", "kind", "target_id"),
    )


class OAuthAccount(db.Model):
    """OAuth 第三方账号绑定（v3.21.0，config-gated：未配 provider 凭据则整体休眠）。

    provider + sub 唯一；一个本地 User 可绑多个 provider。登录时按
    (provider, sub) 命中或按邮箱匹配已存在用户，否则新建本地账号（仅 OAuth 登录）。
    """
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    provider = db.Column(db.String(20), nullable=False)       # github / google
    sub = db.Column(db.String(120), nullable=False)           # provider 侧用户唯一标识
    email = db.Column(db.String(160), default="")
    created_at = db.Column(db.DateTime, default=utcnow)
    __table_args__ = (db.UniqueConstraint("provider", "sub", name="uq_oauth_provider_sub"),)


class UserTwoFactor(db.Model):
    """用户双因素认证（v3.21.0 2FA，config-gated：TWOFA_ENABLED=false 时整体休眠）。

    设计要点：
    - 用**新表**而非给 user 表加列：SQLite 的 create_all() 只建缺失的新表，不会
      ALTER 已有表（生产旧库升级时加列不会自动生效），新表可随 _migrate_new_tables_v3 自愈。
    - secret 落库前经 Fernet 加密（复用 backup_settings.encrypt_secret），绝不存明文。
    - 恢复码只存 SHA-256 摘要（码本身高熵随机，无需慢哈希），一次性消费。
    """
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False,
                        unique=True, index=True)
    secret_enc = db.Column(db.Text, nullable=False)          # Fernet 密文（bkenc$ 前缀）
    enabled = db.Column(db.Boolean, default=False, nullable=False)
    recovery_codes = db.Column(db.Text, default="")          # JSON 数组：SHA-256 摘要
    last_counter = db.Column(db.Integer, default=0, nullable=False)  # 防重放：已消费的最后一个时间窗
    created_at = db.Column(db.DateTime, default=utcnow)
    confirmed_at = db.Column(db.DateTime, nullable=True)


class EcosystemSite(db.Model):
    """v4.7.5「生态统计」：使用本系统部署的站点注册表（**中心端**才有数据）。

    ⚠️ **为什么要有这张表**：想知道「有多少人在用我的系统部署上线」，只有一条路 ——
    **由部署实例主动上报**。GitHub 侧只能看到 fork 派生关系，而绝大多数使用者
    是 `git clone` 完自己改的，GitHub 完全看不见。

    ⚠️ **上报内容严格受限**：只有「站点 URL + 版本号 + 随机安装 ID + 时间戳」。
    **绝不包含任何访客数据、文章内容、账号信息** —— 这是这个功能能成立的前提。

    ⚠️ **谁会往这张表里写**：只有「收到别人心跳」的实例 —— 也就是被指定为
    中心端的那台（通常是作者自己的站点）。别的部署实例收不到心跳，表是空的。

    - `site_key`：客户端首次安装时生成的随机 ID（**不绑 IP、不绑账号**），
      中心端用它去重 —— 同一站点多次心跳只更新一行，不重复计数。
    - `listed`：该站点是否**愿意公开展示**。作者可拒绝被列出来（只计数不展示）。
    - `last_seen`：最后一次心跳时间 —— 「24 小时活跃站点数」由此得出。
    """
    __tablename__ = "ecosystem_site"

    id = db.Column(db.Integer, primary_key=True)
    site_key = db.Column(db.String(64), unique=True, nullable=False, index=True)
    url = db.Column(db.String(300), nullable=False, default="")
    version = db.Column(db.String(32), default="")
    listed = db.Column(db.Boolean, default=True, nullable=False)
    first_seen = db.Column(db.DateTime, default=utcnow)
    last_seen = db.Column(db.DateTime, default=utcnow, index=True)


class MediaAsset(db.Model):
    """v4.14.0 媒体资源登记表：图床 / 视频归档的唯一元数据来源。

    ## 为什么这次必须建表（此前媒体库刻意不建表）

    v3.14.0 的媒体库是**纯文件系统扫描**（`admin/media.py:collect_media()`）：
    列目录 → 从文件名前缀解析上传时间 → 逐个文件、逐篇文章做字符串包含判断。
    当时够用，因为只有图片、也没有「归档」概念。要支撑「图床 + 视频 + 分类归档」，
    这个方案有三处硬伤：

    1. **没有地方存元数据**：标题、归档分类、视频时长、封面图、是否公开 ——
       这些都不是文件名能表达的。塞进文件名会让 URL 变丑且不可改（改名 = 裂图）。
    2. **复杂度是 O(文件数 × 文章数)**：`media_refs_for()` 对每个文件扫全部文章正文。
       几百个视频进来后，媒体库首屏会变成秒级卡顿。
    3. **无法分页/筛选**：目录扫描只能全量读进内存再排序，配合上面那条就是雪崩。

    所以这里加**一张新表**，不改任何既有表 —— 符合「能不改表就不改表」：
    变的是「新增一个实体」，不是「给老实体加字段」。

    ## 字段口径

    - `filename`：磁盘文件名（含 `<unix_ts>-` 前缀），**仅本地资源**有值；
      外链嵌入的资源为空串。唯一索引同时充当「同一文件不重复登记」的闸门。
    - `source`：`local`（本站磁盘）/ `embed`（外链播放器）。图床只服务前者。
    - `url`：本地资源存站内相对路径 `/static/uploads/xxx`，外链存绝对地址。
      两者都**只存校验后的值**（本地必须是 uploads 单层文件名，外链必须 http/https）。
    - `kind`：`image` / `video`。用它分栏，而不是靠后缀每次现算。
    - `folder`：归档分类（自由字符串，不做外键）—— 分类是给人看的标签，
      不是需要引用完整性的实体，做成表只会多一次 JOIN 和一套增删改查界面。
    - `duration` / `width` / `height`：尽力而为。图片尺寸用 Pillow 读；视频时长
      需要 ffmpeg，**没有就留空**，绝不为了这个字段给服务器装重依赖。
    - `is_public`：前台图库是否展示。默认 True（自建博客的图床本来就对外），
      但私密附件可以一键关掉。
    - `uploaded_by`：上传者 id，不设外键（用户可能被删，资源不该跟着消失）。
    """
    __tablename__ = "media_asset"

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), default="", index=True)   # 磁盘文件名；外链为 ""
    kind = db.Column(db.String(16), default="image", nullable=False, index=True)
    source = db.Column(db.String(16), default="local", nullable=False)
    # v4.14.0 `storage` 与 `source` 的区别（两个概念，别合并）：
    #   source  = 这个资源**怎么来的**：local(上传) / embed(外链播放器)
    #   storage = 这个资源**存在哪**：local(本站磁盘) / oss(对象存储) / webdav(网盘)
    # 上传到 OSS 的视频是 source=local + storage=oss —— 用 source 表达就错了。
    storage = db.Column(db.String(16), default="local", nullable=False)
    url = db.Column(db.String(800), default="", nullable=False)
    title = db.Column(db.String(200), default="")
    folder = db.Column(db.String(60), default="", index=True)      # 归档分类（空=未分类）
    mime = db.Column(db.String(80), default="")
    size = db.Column(db.Integer, default=0)                        # 字节；外链为 0
    width = db.Column(db.Integer, nullable=True)
    height = db.Column(db.Integer, nullable=True)
    duration = db.Column(db.Float, nullable=True)                  # 秒；无 ffmpeg 时为 None
    poster = db.Column(db.String(800), default="")                 # 视频封面（站内相对路径）
    is_public = db.Column(db.Boolean, default=True, nullable=False, index=True)
    uploaded_by = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    def __repr__(self):
        return "<MediaAsset %s %s>" % (self.kind, self.filename or self.url)



class Album(db.Model):
    """v5.1.0 相册：**媒体素材的编排层**（一个相册 = 一个可发布的图文集合）。

    ## 为什么要单独建「相册」，而不是继续扩展 media_asset

    `media_asset` 记的是**素材本身**（文件在哪、多大、什么格式、公不公开），
    它回答「我有什么」。相册要回答的是另一件事：**「这些素材怎么讲一个故事」**。

    两者是不同层次，硬塞进一张表会立刻出问题：

    1. **同一张图要能进多个相册** —— 一张梯田照片既属于「云和自驾」，
       也可能属于「2026 年度精选」。若把 album_id 写进 media_asset，
       就只能归一处（或者再加一张关系表，绕一圈还是回到这里）。
    2. **说明文字是「相册语境」相关的** —— 同一张照片在两个相册里配文不同。
       说明该属于「照片 × 相册」这条关系，而不是属于文件。
    3. **顺序是相册的属性，不是文件的** —— 排序、分组只在这个相册内有意义。

    所以相册**只引用** media_asset（存 media_id），不复制文件、不复制 URL。
    媒体删了相册项会变成空引用（前端跳过），相册本身不会跟着消失 ——
    误删一张图不该让整篇游记崩掉。

    ## 三张表的分工

    - `Album`：相册本身（slug / 标题 / 摘要 / 封面 / 日期 / 地点 / 公开）。
    - `AlbumSection`：相册内的**可选分组**（如「D1 畲乡之窗」「D2 云和梯田」）。
      不建分组就是扁平照片墙 —— 分组是可选能力，不是强制结构。
    - `AlbumItem`：一条「照片/视频 + 说明文字 + 归属 + 顺序」。

    ## 字段口径

    - `slug`：URL 片段（`/gallery/<slug>`），唯一索引。中文 slug 允许
      （读者分享时更可读），由后台生成时做 ASCII 化 + 冲突去重。
    - `trip_days` / `intro` / `tips`：**游记页专属**（v5.1.0 追加）。加了这三个，
      相册就不只是「一面照片墙」，而是能独立成文的游记页 —— 与参考站
      （travel.victor42.work/trip/...）同构：顶部写交通/住宿/路线概览，
      底部列门票、索道、停车这类「去了才知道」的小提示。
      全部为空时页面自动省略对应区块，不影响「纯照片相册」这种轻用法。
    - `cover_media_id`：封面。存 id 而非 URL —— 媒体改名/换存储后端时
      封面不会裂（URL 是媒体行算出来的，相册不该再存一份）。
    - `event_date`：相册记录的**事件日期**（哪天去的），与 `created_at`
      （什么时候整理的）是两回事，必须分开，否则补建旧相册时日期全乱。
    - `is_public`：默认 True。私密相册（如家人照片）可关掉，列表与详情
      都在 SQL 层过滤，不靠取回再筛。
    """
    __tablename__ = "album"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(120), unique=True, index=True, nullable=False)
    title = db.Column(db.String(200), default="", nullable=False)
    summary = db.Column(db.Text, default="")
    # 游记页三块（见类注释「trip_days / intro / tips」）：留空即不渲染对应区块
    trip_days = db.Column(db.String(40), default="")     # 「4天4晚」这类节奏说明
    intro = db.Column(db.Text, default="")               # 行程概览：交通 / 住宿 / 路线
    tips = db.Column(db.Text, default="")                # 小提示：门票 / 索道 / 停车
    cover_media_id = db.Column(db.Integer, index=True)   # 不设外键：媒体删了相册仍在
    event_date = db.Column(db.Date)
    location = db.Column(db.String(120), default="")
    is_public = db.Column(db.Boolean, default=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    def __repr__(self):
        return "<Album %s>" % self.slug


class AlbumSection(db.Model):
    """v5.1.0 相册内的分组（可选）：给长相册分出节奏。

    为什么单独一张表而不是在 AlbumItem 上加个 `section` 字符串：
    分组自己也有**标题和说明**（「D2 云和梯田 —— 自驾上梯田，玩九曲云环」），
    字符串字段表达不了；而且分组需要排序、需要独立增删改而不影响其下的照片。
    """
    __tablename__ = "album_section"

    id = db.Column(db.Integer, primary_key=True)
    album_id = db.Column(db.Integer, index=True, nullable=False)
    title = db.Column(db.String(200), default="")
    summary = db.Column(db.Text, default="")
    sort = db.Column(db.Integer, default=0, index=True)

    def __repr__(self):
        return "<AlbumSection %s>" % (self.title or self.id)


class AlbumItem(db.Model):
    """v5.1.0 相册条目：一张照片 / 一段视频在某个相册中的呈现方式。

    `caption` 是这个类存在的**主要理由** —— 参考站的每张照片都带
    `<figcaption>` 说明，那才是「相册」和「文件列表」的分界线。

    - `section_id` 为空 = 该条目直接挂在相册下（扁平照片墙）。
      分组是可选的，不该为了「支持分组」强迫每个相册都建分组。
    - `media_id` 不设外键：媒体行被删后，本条会变成空引用，
      接口渲染时跳过，相册其余部分照常显示。
    - `sort` 只对同一 (album_id, section_id) 内有效。
    """
    __tablename__ = "album_item"

    id = db.Column(db.Integer, primary_key=True)
    album_id = db.Column(db.Integer, index=True, nullable=False)
    section_id = db.Column(db.Integer, index=True)   # 可空：空 = 不分组
    media_id = db.Column(db.Integer, nullable=False)
    # v5.2.1 起**不再写入**：名字只有一份，存在 MediaAsset.title。
    # 保留列是为了不回滚表结构（ALTER TABLE 在 SQLite 上代价高于留一个空列），
    # 历史值已由迁移 b7c2e91a4d63 合并进素材标题后清空。
    caption = db.Column(db.Text, default="")
    sort = db.Column(db.Integer, default=0, index=True)

    def __repr__(self):
        return "<AlbumItem album=%s media=%s>" % (self.album_id, self.media_id)
