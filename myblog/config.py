"""博客基础配置。
部署到服务器后，请通过环境变量修改管理员密码等敏感信息，不要写死在代码里。
"""
import os

# 项目根目录（本文件所在目录）
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
# 数据库存放目录
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)


# 应用版本号：与 GitHub Release 标签保持一致（vX.Y.Z）。
# 后台侧边栏左下角会显示该版本，用于确认服务器安装的代码是否为最新。
APP_VERSION = "7.10.0"


class Config:
    # 会话签名密钥：必须来自环境变量，缺失则拒绝启动（禁止使用任何弱默认值）。
    # 生成：python -c "import secrets;print(secrets.token_hex(32))"
    SECRET_KEY = os.environ.get("SECRET_KEY")

    # SQLite 数据库文件路径。
    # 可通过环境变量 DATABASE_URL 覆盖（例如切换到 Postgres/MySQL，或本地隔离测试）：
    #   export DATABASE_URL="sqlite:///path/to/other.db"
    #   export DATABASE_URL="postgresql+psycopg://user:pass@host:5432/blog"
    # 注意：使用非 SQLite 数据库时，FTS5 全文搜索会自动降级为 LIKE 模糊匹配。
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or (
        "sqlite:///" + os.path.join(DATA_DIR, "blog.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # 后台管理员初始密码：必须来自环境变量，缺失则拒绝启动。
    # 首次启动后会强制在后台修改账号密码（must_change_password）。
    # 注意：不要在这里写死密码，开源后会被任何人看到。
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")

    # 站点默认标题
    SITE_TITLE = "我的博客"

    # 首页每页显示的文章数量
    POSTS_PER_PAGE = 8

    # ===== 上传文件配置（写文章插图 / 图床 / 视频，v4.14.0 扩容）=====
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    # 上传图片允许的类型。注意：不包含 svg —— svg 可内嵌脚本，被直接访问时可能执行，存在 XSS 风险。
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
    # 视频只收**浏览器能原生播放**的容器：mp4/m4v/mov（H.264）与 webm（VP8/VP9/AV1）。
    # 刻意不收 avi/wmv/flv/rmvb —— 浏览器放不了，收进来只会变成一个「下载链接」，
    # 既占磁盘又骗点击。要支持它们必须引入 ffmpeg 转码，那是另一件事（且很吃 CPU）。
    ALLOWED_VIDEO_EXTENSIONS = {"mp4", "m4v", "mov", "webm"}

    # 分级上限：图片 50MB、视频 500MB。可用环境变量按机器规格调低（小盘服务器建议调）
    IMAGE_MAX_BYTES = int(float(os.environ.get("MEDIA_IMAGE_MAX_MB", "50")) * 1024 * 1024)
    VIDEO_MAX_BYTES = int(float(os.environ.get("MEDIA_VIDEO_MAX_MB", "500")) * 1024 * 1024)

    # ⚠️ **MAX_CONTENT_LENGTH 是「单请求」上限，不是「单文件」上限。**
    # 500MB 视频**必须**分块传：国内家宽上行常见 2~6 MB/s，500MB 要 80~250 秒，
    # 而 gunicorn 默认 timeout=30s 会直接把 worker 杀掉（表现为「传到一半 502」）。
    # 分块后每块 8MB，最慢也能在 30s 内完成；同时天然支持断点续传。
    UPLOAD_CHUNK_SIZE = 8 * 1024 * 1024          # 每块 8MB
    UPLOAD_SINGLE_SHOT_MAX = 16 * 1024 * 1024    # 超过此值前端自动改走分块
    MAX_CONTENT_LENGTH = 32 * 1024 * 1024        # 32MB：覆盖单块/单发，留足 multipart 开销

    # 分块临时目录放 data/ 下：升级脚本会跳过 data/（不被覆盖），也不会被静态目录清理波及
    UPLOAD_TMP_DIR = os.path.join(BASE_DIR, "data", "upload_tmp")
    # 磁盘闸门：剩余空间低于「本次文件大小 + 该值」直接拒传。
    # 没有这道闸，几个 500MB 视频就能把 2 核 2G 小盘服务器打满，
    # 而磁盘满了 SQLite 写入会全面失败 —— 那比「传不上去」严重得多。
    MEDIA_DISK_RESERVE_BYTES = int(
        float(os.environ.get("MEDIA_DISK_RESERVE_GB", "2")) * 1024 * 1024 * 1024)

    # 站点对外地址（RSS/sitemap 生成绝对链接用，留空则自动用请求域名）
    SITE_URL = os.environ.get("SITE_URL", "")

    # ===== v3.10.4 新增：博客圈 RSS 抓取超时（秒）=====
    # 防止不可达/超慢的 RSS 源（如被墙的外站）卡死整个聚合、甚至拖垮 gunicorn worker。
    # 0 = 不限制（不推荐）。
    FEED_FETCH_TIMEOUT = int(os.environ.get("FEED_FETCH_TIMEOUT", "8"))

    # ===== v3.23.0 新增：日志级别 =====
    # 影响 root logger 与 app.logger。默认 INFO：迁移/启动/定时发布等诊断信息可见；
    # 线上排障可临时调 DEBUG（会带出第三方库日志，排完请调回）。
    # 有效值：DEBUG / INFO / WARNING / ERROR / CRITICAL（大小写不敏感）。
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")

    # ===== v3.10.5 新增：展示时区（北京时间）=====
    # 数据库所有时间按 UTC（naive）存储；展示 / 导出 / RSS / JSON-LD / 后台模板
    # 一律转「北京时间（UTC+8）」显示，不依赖服务器 OS 时区（部署在 UTC 或任意 OS
    # 时区都一致）。实际偏移在 myblog/utils.py 的 BEIJING_TZ 固定实现；此常量仅作文档
    # 与未来可配置化预留（默认固定 Asia/Shanghai，暂不接受环境变量覆盖以避免 UI 错位）。
    TIME_ZONE = os.environ.get("TIME_ZONE", "Asia/Shanghai")

    # 允许跨域访问的前端来源（前后端分离时，外部站点从这里调接口）。
    # 安全默认值：空字符串 = 不开启任何跨域（同源部署无需 CORS）。
    # 仅当你的前端确实部署在与后端不同的域名时，才显式填逗号分隔的来源列表，
    # 例如 "https://blog.example.com,https://www.example.com"。
    # 严禁使用 "*"（通配会允许任意网站读取接口响应、并对登录/注册做跨站调用）。
    CORS_ORIGIN = os.environ.get("CORS_ORIGIN", "")

    # ===== 会话 Cookie 安全策略 =====
    # 生产经 HTTPS 访问时应置 true；本地纯 HTTP 开发可设 COOKIE_SECURE=false 覆盖。
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "true").lower() != "false"
    SESSION_COOKIE_HTTPONLY = True          # JS 不可读取会话 cookie
    SESSION_COOKIE_SAMESITE = "Lax"         # 限制跨站请求携带 cookie，缓解 CSRF

    # ===== CSP 观察期（v7.7.2 · S-2 前置）=====
    # 设为 true 时额外下发 Content-Security-Policy-Report-Only（仅报告不拦截）：
    # 强制策略不变，观察策略把 script-src 收紧为 'self'（去掉 unsafe-inline），
    # 用来盘点「去掉内联脚本豁免后会拦掉哪些内联脚本 / 内联事件处理器」。
    # CSP_REPORT_URI 可选：填了会在观察策略末尾追加 report-uri（浏览器把违例 POST 过去）。
    CSP_REPORT_ONLY = os.environ.get("CSP_REPORT_ONLY", "false").lower() == "true"
    CSP_REPORT_URI = os.environ.get("CSP_REPORT_URI", "")

    # 是否开放公开注册（普通用户可自助注册）。设为 false 则关闭注册入口。
    BLOG_OPEN_REGISTER = os.environ.get("BLOG_OPEN_REGISTER", "true").lower() != "false"

    # ===== Webhook 自动部署（D3 · 运维）=====
    # 仅当设置了 WH_DEPLOY_SECRET 时，/api/webhook/deploy 才接受部署触发。
    # 调用方需在 Header 带 X-Deploy-Token 或在 URL 带 ?token=，与本地配置的值做
    # 恒定时间比较（hmac.compare_digest），避免时序侧信道。未配置则接口返回 403。
    WH_DEPLOY_SECRET = os.environ.get("WH_DEPLOY_SECRET")

    # ===== EdgeOne 真实客户端 IP 还原（v4.8.5）=====
    # 背景：站点套了腾讯 EdgeOne 后，源站 TCP 对端变成 EO 回源节点，且 Nginx 的
    #   $proxy_add_x_forwarded_for 会把节点 IP 追加到 XFF 末尾 —— 现有
    #   get_client_ip() 取「XFF 最右端」拿到的仍是节点 IP。实测线上 visit_log
    #   TOP IP 全是 223.74.x.x / 116.16.x.x（腾讯回源段），单 IP 426 次访问，
    #   访客记录/在线统计/限流全部按节点合并计数，统计失真。
    # 解法：EdgeOne 回源时带两个自定义头，密钥只有站主与 EdgeOne 知道：
    #   X-EO-Client-IP  客户端真实 IP
    #   X-EO-Auth       共享密钥（防伪造：公网攻击者猜不到）
    # 只有 X-EO-Auth 与本地配置**完全一致**时才采纳 X-EO-Client-IP。
    #
    # ⚠️ EO_AUTH_KEY 是部署侧机密：**不要写进仓库/前端代码/任何公开位置**，
    #    只在宝塔「项目环境变量」里配（与 SECRET_KEY 同一处）。
    # 留空 = 不启用 EO 还原的**限流信任**（client_key 走 strict 档，不采信该头）；
    # 统计/属地仍会读取内置头以保准确度（见 utils/net.py，失真优于丢失）。
    EO_AUTH_KEY = os.environ.get("EO_AUTH_KEY", "")

    # 可选加固：拒绝绕过 CDN 直连源站（无正确 X-EO-Auth 的请求 → 403）。
    # ⚠️ **默认关闭**，且这是有故障面的开关：一旦 EdgeOne 侧漏配规则、头被 strip、
    #    或某类回源没带头，全站会 403。确认 EO 配置无误后再显式设 true。
    #    配了 EO_AUTH_KEY 才会拦；同时放行 ACME（/.well-known/）与 /api/health。
    EO_BLOCK_DIRECT = os.environ.get("EO_BLOCK_DIRECT", "false").lower() == "true"

    # ===== 新文章推送通知（D2 · 运营分发）=====
    # 以下均为可选；不配置则对应渠道自动跳过，且所有异常静默处理，不影响发文章主流程。
    # notify.py 会直接读取同名环境变量，这里在 Config 中集中声明便于部署时一处查看。
    TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
    WECOM_WEBHOOK_URL = os.environ.get("WECOM_WEBHOOK_URL")

    # ===== 邮件群发（C3 · 新文章通知订阅者）=====
    # 使用标准库 smtplib，无需新依赖。配置 SMTP 后，新文章发布时异步群发给所有 active 订阅者（密送）。
    # 未配置 SMTP_HOST 则邮件群发自动跳过（订阅者仅收集邮箱，不发信）。
    # 退订链接用 Subscriber.unsub_token 校验，无需登录即可退订。
    SMTP_HOST = os.environ.get("SMTP_HOST", "")
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "465"))
    SMTP_USERNAME = os.environ.get("SMTP_USERNAME", "")
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")  # 多数邮箱用「授权码」而非登录密码
    SMTP_FROM = os.environ.get("SMTP_FROM", "")          # 发件人地址（一般等于 SMTP_USERNAME）
    SMTP_USE_SSL = os.environ.get("SMTP_USE_SSL", "true").lower() != "false"  # 465 用 SSL，587 一般关 SSL 用 TLS

    # ===== 评论审核流 =====
    # 默认 false：评论提交后直接显示。设为 true 则评论提交后先标记 approved=False，管理员审核通过才显示。
    # 也可在后台「站点设置」里动态覆盖（setting 表 key=comment_require_approval）。
    COMMENT_REQUIRE_APPROVAL = os.environ.get("COMMENT_REQUIRE_APPROVAL", "false").lower() == "true"

    # ===== Webhook 自动部署（D3 · 真正拉取）=====
    # webhook 校验通过后，若设置了 DEPLOY_SCRIPT 路径，会异步执行该脚本（如 git pull / 解压 zip / 重启）。
    # 脚本需有执行权限；未设置则 webhook 仅返回 {"ok":true}（保持旧行为）。
    DEPLOY_SCRIPT = os.environ.get("DEPLOY_SCRIPT", "")

    # ===== v3.1.6 新增安全配置 =====
    # Webhook timestamp 防重放（可选）：设置 WH_REPLAY_WINDOW（秒）后，
    # /api/webhook/deploy 要求请求头携带 X-Deploy-Time（Unix 秒），与服务器时间偏差超过窗口即拒绝。
    # 默认 300 秒；设 0 表示关闭 timestamp 校验（仅密钥鉴权，旧行为）。
    WH_REPLAY_WINDOW = int(os.environ.get("WH_REPLAY_WINDOW", "300"))

    # SMTP 密码优先读环境变量（高优）：SMTP_PASSWORD 优先于后台库中 mail_password。
    # 后台「邮件设置」页仍可填密码，但仅当环境变量未配置时才回退使用（避免敏感信息落库）。
    SMTP_PASSWORD_ENV_FIRST = os.environ.get("SMTP_PASSWORD_ENV_FIRST", "true").lower() != "false"

    # 弱密码黑名单 + 复杂度强制开关（中优）：
    #   STRONG_PASSWORD=true（默认）开启：密码至少 8 位 + 含字母 + 数字（可选含大小写混合，见下）；
    #   STRONG_PASSWORD_MIXED_CASE=true（默认）再要求同时含大小写字母。
    # 弱密码黑名单内置常见弱口令（123456/password/qq123456 等），前后端校验共用。
    STRONG_PASSWORD = os.environ.get("STRONG_PASSWORD", "true").lower() != "false"
    STRONG_PASSWORD_MIXED_CASE = os.environ.get("STRONG_PASSWORD_MIXED_CASE", "false").lower() != "false"

    # 登录防枚举 + 会话管理（中优）：
    #   LOGIN_DELAY_SECONDS：登录失败统一延迟（默认 1 秒），配合统一错误文案消除用户名枚举；
    #   SESSION_IDLE_MINUTES：闲置会话超时（默认 60 分钟，0=关闭），改用永久会话需注意安全。
    LOGIN_DELAY_SECONDS = float(os.environ.get("LOGIN_DELAY_SECONDS", "1"))
    SESSION_IDLE_MINUTES = int(os.environ.get("SESSION_IDLE_MINUTES", "60"))

    # 审计日志保留周期（中优）：AUDIT_LOG_DAYS 默认 90 天，后台「操作日志」页可查看/清空/导出；
    # 清理函数与导出均按此周期执行（原写死 30 天改为可配置）。
    AUDIT_LOG_DAYS = int(os.environ.get("AUDIT_LOG_DAYS", "90"))

    # 验证码开关（可选）：CAPTCHA_ENABLED 默认 true。
    # 开启时注册走图形验证码（后端生成 CAPTCHA_KEY 会话存答案，前端提交 /api/captcha/verify 换取一次性票据）。
    CAPTCHA_ENABLED = os.environ.get("CAPTCHA_ENABLED", "true").lower() != "false"

    # 安全响应头（可选）：SECURITY_HEADERS=true（默认）注入 X-Frame-Options / X-Content-Type-Options /
    # Referrer-Policy / CSP（同源受限，允许内联样式/脚本，放宽 img 与 connect）。
    SECURITY_HEADERS = os.environ.get("SECURITY_HEADERS", "true").lower() != "false"

    # ===== 插件系统（v3.9.0 起；v3.10.0 起不再内置任何插件）=====
    # 启用清单：逗号分隔的插件 slug；置空 = 不加载任何插件（v3.10.0 起的默认值）。
    # 紧急关停：DISABLED_PLUGINS 内的 slug 即使出现在 ENABLED_PLUGINS 也会被跳过（重启生效）。
    # 插件目录默认 myblog/plugins/（随代码一起发版，不做运行时热加载）。
    # 自带插件请把目录放进 myblog/plugins/<slug>/ 并把 slug 填到这里（逗号分隔）。
    ENABLED_PLUGINS = os.environ.get("ENABLED_PLUGINS", "")
    DISABLED_PLUGINS = os.environ.get("DISABLED_PLUGINS", "")
    PLUGINS_DIR = os.path.join(BASE_DIR, "plugins")

    # Redis 全局限流（高优）：REDIS_URL 配置后（如 redis://127.0.0.1:6379/0），
    # rate_limit 改用 Redis 计数（多 worker 全局一致）；未配置自动回退内存计数（单进程）。
    REDIS_URL = os.environ.get("REDIS_URL", "")

    # ===== SSE 实时推送（v5.14.0）=====
    # 为什么需要「每进程连接上限」：gunicorn gthread 下，一条 SSE 连接会**独占一个线程**
    # 直到断开。workers=4 × threads=8 = 32 线程，若不设限，32 个开着的标签页就能把
    # 整站线程吃干净 —— 表现为「网站打不开」，比没有实时推送严重得多。
    # 超限时 /api/realtime/stream 立即返回 503 + Retry-After，前端据此**降级为轮询**，
    # 不是报错、不是白屏。
    SSE_ENABLED = os.environ.get("SSE_ENABLED", "true").lower() != "false"
    # 每进程上限 4：与 gunicorn_conf.py 的 threads=8 配对（一半给长连接、一半给普通请求）。
    # 4 workers × 4 = 16 条 SSE 总容量，4 workers × 8 = 32 个线程槽。
    # ⚠️ 改这个值必须同步改 gunicorn 的 threads —— 二者是同一份线程预算。
    SSE_MAX_CONNECTIONS = int(os.environ.get("SSE_MAX_CONNECTIONS", "4"))
    # 每连接的库游标轮询间隔（秒）。事件源就是数据库行本身，`id > 游标` 即新事件，
    # 所以「实时性」= 这个间隔，代价是每连接每轮一次轻量 SELECT。2 秒是延迟与开销的折中。
    SSE_TICK_SECONDS = float(os.environ.get("SSE_TICK_SECONDS", "2"))
    # 在线人数重算间隔（秒）。compute_online() 是近 10 分钟独立 IP 的聚合查询，
    # 不该每 2 秒算一次 —— 与前端原来的 60 秒轮询相比已是 3 倍提升。
    SSE_ONLINE_INTERVAL = float(os.environ.get("SSE_ONLINE_INTERVAL", "20"))

    # ===== 只读诊断 MCP（v3.10.0）=====
    # 端点 /mcp：把「应用层健康状态」暴露给 AI 助手做远程诊断（全站体检/日志/数据库/统计）。
    # 全部工具**只读**，不开放任何写操作。
    #   MCP_AUTH_TOKEN      ：认证令牌，缺失则 /mcp 整体关闭（fail-closed，绝不裸奔）。
    #                         生成：python -c "import secrets;print(secrets.token_urlsafe(32))"
    #   MCP_LOG_FILES       ：允许被 recent_errors 读取的日志文件绝对路径，逗号分隔；
    #                         留空则该工具不可用（不猜路径、不遍历目录）。
    #   MCP_ALLOWED_ORIGINS ：除本站外的合法 Origin 白名单（防 DNS 重绑定），逗号分隔，可留空。
    MCP_AUTH_TOKEN = os.environ.get("MCP_AUTH_TOKEN", "")
    MCP_LOG_FILES = os.environ.get("MCP_LOG_FILES", "")
    MCP_ALLOWED_ORIGINS = os.environ.get("MCP_ALLOWED_ORIGINS", "")

    # ===== 写能力 MCP（/mcp-write，v3.12.2 新增）=====
    # 与只读 /mcp 完全隔离：独立 token、独立开关、独立配置。设计原则见 myblog/mcp_write.py 顶部注释。
    #   MCP_WRITE_TOKEN            ：写令牌，缺失则 /mcp-write 整体 404（fail-closed，绝不暴露端点存在）。
    #                                必须与 MCP_AUTH_TOKEN 取不同值，缩小泄露影响面。
    #   MCP_WRITE_DEFAULT_PUBLISH  ："1" 才允许「不显式传 publish 时默认发布」。默认 "0" = 默认存草稿。
    #   MCP_WRITE_ALLOW_NOTIFY     ："1" 才允许触发订阅者邮件群发。默认 "0" = 永不群发（防 AI 循环失控反复骚扰）。
    #   MCP_WRITE_ALLOW_SUPER_FIELDS："1" 才接受 is_pinned/is_private/reward_* 。默认 "0" = 一律忽略（防提权）。
    MCP_WRITE_TOKEN = os.environ.get("MCP_WRITE_TOKEN", "")
    MCP_WRITE_DEFAULT_PUBLISH = os.environ.get("MCP_WRITE_DEFAULT_PUBLISH", "0")
    MCP_WRITE_ALLOW_NOTIFY = os.environ.get("MCP_WRITE_ALLOW_NOTIFY", "0")
    MCP_WRITE_ALLOW_SUPER_FIELDS = os.environ.get("MCP_WRITE_ALLOW_SUPER_FIELDS", "0")

    # ===== 可信代理（X-Forwarded-For 收口，安全相关）=====
    # 仅在请求确实由「可信代理」转发（TCP 直连地址 remote_addr 命中此处，或默认的内部地址）
    # 时，才采纳 X-Forwarded-For 以获取真实客户端 IP；否则一律以不可伪造的 remote_addr
    # 为准，杜绝伪造 XFF 轮换 IP 绕过限流（注册/登录/评论/点赞/埋点）。
    # 留空采用安全默认：仅内部地址（私网/回环/链路本地/保留等不可公网直达）视为可信代理，
    # 因此本机 Nginx 反代（remote_addr=127.0.0.1）天然可信，公网直连则忽略 XFF。
    # 若部署在「remote_addr 本身为公网 IP」的前置代理/CDN（如 Cloudflare、云 LB）之后，
    # 必须把对应代理 IP / CIDR 填到这里（逗号分隔，例如 "203.0.113.0/24,198.51.100.7"），
    # 否则会误把代理的公网 IP 当作客户端、且拿不到真实访客 IP。
    TRUSTED_PROXIES = os.environ.get("TRUSTED_PROXIES", "")

    # ===== v3.3.0 数据备份与异地容灾（D3 · 运维）=====
    # backup.py 通过环境变量独立开关各远程后端；未配置则自动跳过，远程失败不阻断本地。
    # 本地：BACKUP_DIR（默认项目上级 backups/）、BACKUP_RETENTION_DAYS（默认 14 天滚动保留）
    # 对象存储（阿里云 OSS / 腾讯云 COS / S3 兼容，需服务端 pip install boto3）：
    #   BACKUP_OSS_BUCKET / REGION / ENDPOINT / KEY / SECRET / PREFIX
    # SCP 到备用机（需 SSH 互信或 BACKUP_SCP_KEY）：BACKUP_SCP_HOST(user@host) / DIR / PORT / KEY
    # 网盘/云盘 WebDAV（坚果云 / Nextcloud / 群晖 Drive 等，需系统 curl）：
    #   BACKUP_WEBDAV_URL / USER / PASS
    # 密钥只走环境变量，绝不落库、不在任何接口回显。
    BACKUP_DIR = os.environ.get("BACKUP_DIR", "")
    BACKUP_RETENTION_DAYS = int(os.environ.get("BACKUP_RETENTION_DAYS", "14"))
    BACKUP_OSS_BUCKET = os.environ.get("BACKUP_OSS_BUCKET", "")
    BACKUP_OSS_REGION = os.environ.get("BACKUP_OSS_REGION", "")
    BACKUP_OSS_ENDPOINT = os.environ.get("BACKUP_OSS_ENDPOINT", "")
    BACKUP_OSS_KEY = os.environ.get("BACKUP_OSS_KEY", "")
    BACKUP_OSS_SECRET = os.environ.get("BACKUP_OSS_SECRET", "")
    BACKUP_OSS_PREFIX = os.environ.get("BACKUP_OSS_PREFIX", "backups")
    BACKUP_SCP_HOST = os.environ.get("BACKUP_SCP_HOST", "")
    BACKUP_SCP_DIR = os.environ.get("BACKUP_SCP_DIR", "~/blog_backups")
    BACKUP_SCP_PORT = os.environ.get("BACKUP_SCP_PORT", "22")
    BACKUP_SCP_KEY = os.environ.get("BACKUP_SCP_KEY", "")
    BACKUP_WEBDAV_URL = os.environ.get("BACKUP_WEBDAV_URL", "")
    BACKUP_WEBDAV_USER = os.environ.get("BACKUP_WEBDAV_USER", "")
    BACKUP_WEBDAV_PASS = os.environ.get("BACKUP_WEBDAV_PASS", "")

    # ===== v3.21.0 OAuth 第三方登录（可选，config-gated）=====
    # 不配置则对应 provider 完全休眠（/api/auth/oauth/<p>/start 返回 503，登录页不显示该按钮）。
    # 配置后启用对应登录按钮；回调地址需在 provider 后台登记为本站：
    #   GitHub  : https://<本站>/api/auth/oauth/github/callback
    #   Google  : https://<本站>/api/auth/oauth/google/callback
    # GitHub 与 Google 之外的 provider 如需扩展，在 myblog/oauth.py 的 PROVIDERS 注册即可。
    OAUTH_GITHUB_CLIENT_ID = os.environ.get("OAUTH_GITHUB_CLIENT_ID")
    OAUTH_GITHUB_CLIENT_SECRET = os.environ.get("OAUTH_GITHUB_CLIENT_SECRET")
    OAUTH_GOOGLE_CLIENT_ID = os.environ.get("OAUTH_GOOGLE_CLIENT_ID")
    OAUTH_GOOGLE_CLIENT_SECRET = os.environ.get("OAUTH_GOOGLE_CLIENT_SECRET")

    # ===== v3.21.0 双因素认证 2FA / TOTP（可选，config-gated）=====
    # 默认关闭：设 BLOG_TWOFA_ENABLED=true 后，用户才能在「后台 → 两步验证」自行绑定
    # 验证器 App；未启用时所有 2FA 入口短路（代码路径存在但不激活），登录流程完全不变。
    # 依赖：加密存密钥需 cryptography（备份密钥同款，requirements 已含）。
    TWOFA_ENABLED = os.environ.get("BLOG_TWOFA_ENABLED", "false").lower() == "true"


# 确保上传目录存在（图片保存在 static/uploads，随项目一起）
os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
# v4.14.0：分块上传的临时目录（data/upload_tmp/<uuid>/<序号>.part），失败/中断的残留由服务层清理
os.makedirs(Config.UPLOAD_TMP_DIR, exist_ok=True)
