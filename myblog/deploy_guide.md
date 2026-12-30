# 博客部署与更新手册（宝塔面板 · Debian 13 示例）

> **本手册以宝塔面板 + Debian 13 为例**，各版本菜单名称、按钮位置大同小异，照着点即可。
> 全程**不需要 SSH、不需要装 Node**（唯一例外是"升级"那条命令要在宝塔终端敲一次）。

## 30 秒先看这里：我该读哪一段？

| 你的情况 | 去这里 | 要多久 |
|---|---|---|
| **博客已经跑起来，只是升新版** | [`第一部分：一条命令升级`](#第一部分一条命令升级) ← **99% 的人走这条** | **1 分钟**，一条命令 |
| 第一次在新机器上装 | [`第二部分：全新机器安装`](#第二部分全新机器安装) | 约 20 分钟 |
| 日常运维（备份 / 看日志 / 定时更新） | [`第三部分：日常维护`](#第三部分日常维护) | — |
| 跨多个版本的逐步升级说明 | [`第四部分：版本升级（通用流程）`](#第四部分版本升级通用流程) | — |
| **可选功能**（MCP / 邮件 / 友链 RSS / 自动部署 Webhook / 统计） | [可选功能总索引](#第五部分可选功能总索引) | — |
| 出问题了 | [排错必备](../docs/deploy/troubleshooting.md) | — |

> ⚠️ **别被本手册的长度吓到。** 部署的前置步骤大多只需做一次；
> 日常真正要做的只有第一部分那一条命令。**如果你confused 只因为目录很长，
> 直接看第一部分就够了 —— 其余都是在你需要时才来看的参考。**

---


## 第一部分：一条命令升级（已有站点 → 最新版）

> 这一节是**绝大多数人唯一需要读的部分**。你的博客只要在跑，升新版就只需要下面这一条命令。

## 一键更新脚本（懒人版 · 推荐，连重启都自动）

> 仓库根目录的 **`update.sh`**：一条命令自动完成「下载最新 Release → 备份数据 → 覆盖代码 → **自动重启后端**」，全程无需手动操作。
> ⚠️ 服务器上的 `update.sh` 务必与最新 Release 同版：脚本经历过「假成功不覆盖 / 校验误报 / 无法自动重启」多轮加固，老脚本先覆盖再跑。

**首次配置（只需一次，约 3 分钟）：**

1. 在仓库下载 `update.sh`（[GitHub 仓库根目录](https://github.com/Llhhy1/llhhy-blog) → 点 `update.sh` → 右上角「Download raw file」）。
2. 宝塔「文件」→ 上传到 `/www/wwwroot/myblog/update.sh`。
3. （推荐）确认宝塔环境支持自动重启，见下方「宝塔环境配置（自动重启的前提）」。
4. 宝塔「终端」执行一行：
   ```bash
   bash /www/wwwroot/myblog/update.sh
   ```
5. 脚本跑完即更新完成。以后每次更新**只需要再跑这一条命令**；也可以配置宝塔「计划任务」每周自动跑一次（shell 脚本任务，命令同上），连跑都不用跑。

> **脚本做了什么**：查最新版本号 → 下载后端/前端 zip → 备份 `data/blog.db` 和 `static/uploads/` 到 `data/backup/` → 覆盖代码（跳过 `data/`，数据库永远保留）→ **自动重启后端**（见下）。
>
> **自动重启原理（懒人的关键）**：脚本依次尝试——
> ① 若脚本顶部填了 `RESTART_CMD`，直接执行它（supervisor `restart` 本身是停+起，安全）；
> ② 探测 `supervisorctl`（宝塔 Python 项目底层就是 supervisor 管理），自动找到指向你项目目录的 supervisor 项目名并 `restart`；
> ③ 若没装 supervisor，则**真杀 gunicorn master（`kill -TERM`）→ 等待退出 → 用记录的启动命令重新拉起**（见下方 `start_cmd.txt`）；
> ④ 以上都失败才提示手动去宝塔点「停止→启动」。
>
> ⚠️ **严禁 HUP 热重载**：早期脚本用 `pkill -HUP` 优雅重载，但 HUP 只让 gunicorn master fork 新 worker、**master 不退出**。当版本改动涉及 import / 表结构（如新增多张表 + 模型 import）时，老 worker 仍在服务旧代码，表现为「更新完不重启 / 还是旧版」。已改为「真杀 + 真启动」。
>
> 脚本顶部可填：`PROJECT_NAME="myblog"`（宝塔 Python 项目名，填了重启最稳）、或 `RESTART_CMD="supervisorctl restart myblog"`（手动指定重启命令，优先级最高）。

### 宝塔环境配置（自动重启的前提）

要让脚本能"一键重启"，服务器需要满足以下任一条件（**都不需要也行**，脚本会退化为提示你手动点）：

| 方式 | 需要做什么 | 效果 |
|---|---|---|
| **A. supervisor（推荐，最稳）** | 宝塔「软件商店」搜索安装 **Supervisor 管理器**（宝塔自带插件）；装好后**重启一次 Python 项目**让 supervisor 接管 | 脚本自动 `supervisorctl restart`，完全自动 |
| **B. 记录启动命令（无 supervisor 时推荐）** | 把宝塔 Python 项目的「启动命令」写入 `data/start_cmd.txt`（见下） | 脚本真杀 gunicorn 后用该命令重新拉起，全自动 |
| C. 手动 | 无 | 脚本最后提示你去宝塔点「停止→启动」 |

**方式 B 配置（只需一次）**：在宝塔「Python 项目 → 设置 → 启动命令」复制那行命令，在服务器终端执行（把 gunicorn 启动那行原样写进文件，注意用 `nohup ... &` 后台化）：

```bash
# 示例（按你宝塔实际启动命令改）：
echo 'nohup /www/wwwroot/myblog/venv/bin/gunicorn -w 3 -b 127.0.0.1:8000 app:app >/www/wwwroot/myblog/gunicorn.log 2>&1 &' > /www/wwwroot/myblog/data/start_cmd.txt
```

> 此后 `update.sh` 在第 ③ 步会自动 `kill -TERM` 旧进程并用 `start_cmd.txt` 重新拉起，实现真正的「停止→启动」。

**确认 supervisor 是否接管了你的项目**（宝塔终端执行）：

```bash
supervisorctl status
# 若输出里有你的项目名（如 myblog RUNNING）→ 方式 A 生效，脚本可全自动重启
# 若提示 command not found → 未装 supervisor，走方式 B/C
```

> 装好 supervisor 后记得：宝塔「网站 → Python项目」→ 你的项目 → 重新「停止→启动」一次（让 supervisor 注册接管），再跑 `supervisorctl status` 确认。

## 后台一键在线更新（最懒人）

> 连终端都不用进：**登录后台 → 自动检测到新版本 → 点「立即更新」→ 后台静默完成 → 提示刷新**。全程无需 SSH、无需传文件。

**「检查更新」入口**：点击后台左下角版本号旁的「检查更新」，**在后台直接判断**是否有新版本（不再跳转 GitHub）——有新版本弹出推荐更新条（含「立即更新」按钮）；已是新版提示「✅ 当前已是最新版本」；网络不通提示稍后再试。

**前置条件（只需一次）**：按上一节把 `update.sh` 上传到 `/www/wwwroot/myblog/update.sh`（并建议装好 supervisor 让重启自动）。之后一切在后台操作。

**使用流程：**

1. 超管登录后台，页面底部自动弹出提示条：
   > 「发现新版本 vX.Y.Z（当前 vA.B.C），是否立即在线更新？（将自动备份数据库并重启）」
2. 点 **「立即更新」** → 提示条变为「🔄 后台正在更新…（自动备份→覆盖→重启，请勿关闭本页）」
3. 后台自动完成：下载最新包 → **备份数据库和图片**（`data/backup/`）→ 覆盖代码 → 自动重启
4. 完成 → 提示条显示「✅ 更新完成，请刷新页面」→ 约 2.5 秒后自动刷新，后台左下角即为新版本号

**要点与安全：**

- 只有**超管/管理员**能看到和触发（普通用户触发返回 403）；
- 更新是**异步后台进程**，不阻塞后台其他操作；正在更新时再次触发会被拒绝（防重入）；
- 每次更新前自动备份 `data/blog.db` 和 `static/uploads/` 到 `data/backup/`，数据库永远不会被覆盖；
- 若更新中途失败（网络/包损坏），提示条会显示失败原因，数据保持原样（备份仍在）；
- 页面刷新或重新登录时，如果更新还在进行中，会自动进入轮询继续显示进度。



---

## 第二部分：全新机器安装

> 只有第一次装才需要。已有站点请直接跳回第一部分。

> ### 🚀 先看：仓库根目录有 `install.sh`（半自动装机）
>
> 首次安装最烦的是「解压 → 装依赖 → 迁移 → 写 Nginx」这一段，`install.sh` 把它接管了：
>
> ```bash
> bash install.sh            # 体检模式：只读，不改任何文件，随时可跑
> bash install.sh --apply    # 确认输出无误后真正执行
> ```
>
> **它做不了**（宝塔面板 GUI，脚本不该暗中代劳）：创建虚拟环境 / 创建 Python 项目 / 创建网站 / 申请证书 ——
> 脚本会把这四步明确列给你点。其余步骤（下载发布包、解压、依赖、Alembic 迁移、Nginx 模板生成）全部自动。
>
> ⚠️ **安全设计**：默认 dry-run；且一旦检测到 `data/blog.db` 就立即退出
> （装机绝不是升级，升级请跑第一部分那条 `update.sh`）—— 防止误覆盖已有站点的数据。
>
> 下面第 0~7 步是**手工口径**，用于理解每一步在做什么、或在脚本跑不动时逐条照做。

## 0. 部署前准备

| 需要文件 | 在你自己电脑上 | 说明 |
|---|---|---|
| `myblog-backend.zip` | ✅ 已有 | 后端 + 管理后台，约 69KB |
| `vue-frontend-dist.zip` | ✅ 已有 | 前端构建产物，上传解压即网站根目录（由 `package.py` 自动识别最新构建目录打包） |

**另外确认**：域名已在域名商后台做好 A 记录解析（主机记录 `@` 和 `www`，记录值填服务器公网 IP）。解析通常几分钟生效。

**部署前置条件**（以宝塔面板为例，若已具备可跳过）：
- ✅ **机器规格**见 [README「服务器最低配置」](../README.md#服务器最低配置)：**最低 1 核 1 GB**（须开 2 GB swap 并把 worker 降到 2），**推荐 2 核 2 GB**（默认 4 worker）；磁盘 ≥10 GB，Python ≥3.10。
- ✅ Nginx 1.30.4 已安装
- ✅ Python 3.13.5 系统级环境已就绪（但**不能直接作为项目环境**，需先基于它创建虚拟环境，见第 2 步）；**注意 v3.17.14 起 `requirements.txt` 要求 Python ≥3.10**（bleach 6.4.0 / cryptography 50.0.1 的 `requires_python` 下限），低于 3.10 会 `pip install` 失败。本机 3.13.5 满足。
- ✅ 宝塔 v13 的 Python 项目入口在：左侧「网站」→ 顶部「Python项目」

> ⚠️ **v3.17.14 部署前置**：运行环境最低 **Python 3.10+**。若服务器 Python < 3.10，`pip install -r requirements.txt` 会因 bleach / cryptography / Flask / markdown 的 `requires_python` 下限报错、升级失败。上线前先 `python --version` 确认。

---

## 第 1 步：上传后端代码

1. 宝塔左侧菜单点 **「文件」**。
2. 地址栏/面包屑导航到 `/www/wwwroot/`（左侧目录树点 `www` → `wwwroot`）。
3. 点右上角 **「上传」** → 选择本地电脑的 `myblog-backend.zip` → 上传完成后点 **「上传完成」** 关闭。
4. 在文件列表里**右键 `myblog-backend.zip`** → 点 **「解压」**。
5. 解压后确认出现文件夹 `/www/wwwroot/myblog/`（里面有 `app.py`、`config.py`、`templates/` 等）。
6. 进入 `myblog/`，确认有 `data/` 文件夹（**没有就点「新建文件夹」创建**），数据库会自动生成在这里。

## 第 2 步：创建 Python 项目（启动后端）

1. 左侧菜单点 **「网站」** → 顶部切到 **「Python项目」** 标签。
2. **先创建虚拟环境**（宝塔 v13 不允许直接用系统 Python 跑项目，必须基于它建虚拟环境）：
   - 在「Python项目」页面顶部找到 **「Python 版本管理」**（或「Python 环境管理」）按钮，点进去。
   - 找到 **Python 3.13.5** 那一行，点它右侧的 **「创建虚拟环境」**（有的版本是个「+」或「虚拟环境」图标）。
   - 填一个名称，如 `blog_env` → 确定，等它创建完成（约几秒到 1 分钟）。
   - 如果面板里实在找不到「创建虚拟环境」入口，就用宝塔「终端」执行：
     ```bash
     cd /www/wwwroot/myblog
     python3 -m venv venv
     ```
     然后在「添加项目」的 Python 版本处，通过「自定义/手动指定」选 `/www/wwwroot/myblog/venv/bin/python`。
3. 点 **「添加项目」**，按下表填写：

   | 表单项 | 填写内容 |
   |---|---|
   | 项目名称 | `myblog` |
   | 项目路径 | `/www/wwwroot/myblog` |
   | Python 版本 | 选刚创建的 **`blog_env`**（虚拟环境，不要选"系统Python"） |
   | 启动方式 | 选 **gunicorn**（Flask） |
   | 启动文件 | `app.py` |
   | 启动对象/入口 | `app` |
   | 监听端口 | `8686`（示例值；面板填多少，第 4 步 Nginx 反代就写多少，保持一致即可） |
   | 依赖安装 | ✅ 勾选（自动 pip install） |
   | 开机启动 | ✅ 勾选 |

   > **必须在「环境变量」栏填写的两项（缺失程序会拒绝启动）**：
   > - `SECRET_KEY`：随机会话密钥。可在服务器终端执行 `python3 -c "import secrets;print(secrets.token_hex(32))"` 生成一串粘贴进来。
   > - `ADMIN_PASSWORD`：初始管理员密码（首次登录后台会强制你修改），例如 `Kx9mP2vL8qW7c4`。
   >
   > 建议同时填：
   > - `SITE_URL`：你的域名，如 `https://blog.example.com`（RSS/sitemap 生成绝对链接用）。
   >
   > 可选：
   > - `COOKIE_SECURE=true`（HTTPS 部署推荐）、`BLOG_OPEN_REGISTER=false`（关闭公开注册）、`CORS_ORIGIN`（前后端分离时的前端域名列表，一般留空即可）。
   > - `WH_DEPLOY_SECRET`（开启 Webhook 自动部署接口）、`TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` / `WECOM_WEBHOOK_URL`（新文章推送）、`DATABASE_URL`（默认 SQLite，一般不用填）。
   > - **邮件群发不需要在环境变量配**：登录后台 → 「📧 邮件设置」直接填 SMTP 即可（见下方「邮件设置」章节）。若你更想用环境变量，也可配 `SMTP_HOST` / `SMTP_PORT` / `SMTP_USERNAME` / `SMTP_PASSWORD` / `SMTP_FROM` / `SMTP_USE_SSL`（后台设置优先于环境变量）。
   >
   > **安全加固可选配置**（不配用默认值即可）：
   > - `REDIS_URL`：多 worker 部署时启用 Redis 全局限流计数（如 `redis://127.0.0.1:6379/0`）。**不配则自动回退进程内内存滑动窗口**，单 worker 无影响，多 worker 限流各自独立（略弱但可用）。
   > - `SMTP_PASSWORD_ENV_FIRST`：默认 `true`——SMTP 密码优先读环境变量 `SMTP_PASSWORD`，库值仅兜底（避免数据库泄露时密码直接暴露）。
   > - `STRONG_PASSWORD`：默认 `true`——启用弱密码黑名单 + 字母/数字复杂度校验；`false` 关闭。
   > - `STRONG_PASSWORD_MIXED_CASE`：默认 `false`——`true` 时额外要求大小写混合。
   > - `LOGIN_DELAY_SECONDS`：默认 `1`——登录失败统一延迟秒数（消除用户名枚举时序侧信道）。
   > - `SESSION_IDLE_MINUTES`：默认 `60`——登录会话闲置多少分钟后强制重新登录；`0` 关闭。
   > - `AUDIT_LOG_DAYS`：默认 `90`——审计日志保留天数，超期自动清理。
   > - `CAPTCHA_ENABLED`：默认 `true`——注册/评论/留言启用图形验证码（服务器未装 Pillow 时自动降级关闭）。
   > - `SECURITY_HEADERS`：默认 `true`——追加 X-Frame-Options / CSP / X-Content-Type-Options / Referrer-Policy 安全响应头。
   > - `UPDATE_HMAC_KEY`：可选——为发布包生成 HMAC 签名并在 `update.sh` 校验（增强更新包完整性，见「一键更新」章节）。
   > - `FEED_FETCH_TIMEOUT`：默认 `8`——友链 RSS 聚合抓取 socket 超时（秒）；不可达/超慢源超时只跳过、不卡死 worker。
   > - `TIME_ZONE`：固定 `Asia/Shanghai`（北京时间，UTC+8）；全站时间按此展示，**暂不可经环境变量改**（避免 UI 内部错位）。展示层统一转北京时间，数据库存储仍为 UTC。
   > - `ENABLED_PLUGINS` / `DISABLED_PLUGINS`：插件启用 / 紧急关停列表（内置插件当前默认全部下线，默认留空；`DISABLED_PLUGINS` 优先级更高，紧急关停单个插件用，重启生效）。
   > - **v3.21.0 新增（全部可选，不配则对应功能整体休眠、行为与旧版一致）**：
   >   - `OAUTH_GITHUB_CLIENT_ID` + `OAUTH_GITHUB_CLIENT_SECRET`：配置后登录页出现「用 GitHub 登录」。回调地址需在 GitHub OAuth App 里登记为 `https://<本站>/api/auth/oauth/github/callback`。
   >   - `OAUTH_GOOGLE_CLIENT_ID` + `OAUTH_GOOGLE_CLIENT_SECRET`：配置后登录页出现「用 Google 登录」。回调地址登记为 `https://<本站>/api/auth/oauth/google/callback`。
   >   - `BLOG_TWOFA_ENABLED`：默认 `false`。设为 `true` 后后台侧边栏出现「🔐 两步验证」，登录用户可自行绑定验证器 App。
   >   - ⚠️ 2FA 密钥用 **`SECRET_KEY` 派生的 Fernet 密钥加密后落库**：**启用 2FA 后不要更换 `SECRET_KEY`**，否则已绑定用户的密钥无法解密（表现为动态码始终错误），只能重新绑定。

4. 点 **「提交」**。等待依赖安装完成（首次约 1-3 分钟，面板会显示进度）。
5. 项目状态变为 **运行中（绿色）** 即成功。若报错，点项目右侧 **「日志」** 查看原因。

### 第 2b 步：gunicorn 并发配置（v3.20.0 起仓库内有权威副本）

仓库根目录有 **`gunicorn_conf.py`**（v3.20.0 起入库）。它**不在部署包里**——
`package.py` 只收 `myblog/`，所以 `update.sh` 不会覆盖它 —— 日常升级无需关心它，**但当它在版本间有变更时（如 v5.14.0）必须先手动同步、再跑 `update.sh`**（后者用服务器上的现役配置重启）；
它的作用是**重建站点时有据可依**（此前这份配置由宝塔生成、从未入库，
删站/换机器就会丢，而且丢了以后并发能力静默退化、没人会发现）。

**必须知道的三个事实**（都写在那份文件的注释里，这里再强调一遍）：

1. **v5.14.0 起显式写 `gthread`**：此前配置写的是 `workers = 4, threads = 2,
   worker_class = 'sync'`，靠 gunicorn「`threads > 1` 就自动升级为 `gthread`」的
   隐式规则运行（官方文档原话：*"If you try to use the sync worker type and set
   the threads setting to more than 1, the gthread worker type will be used
   instead."*）；v5.14.0 起显式声明，行为一致。启动日志可见 `[INFO] Using worker: gthread`。
2. **实际并发槽 = `workers × threads`**：v5.14.0 之前是 4 × 2 = 8，**v5.14.0 起是
   4 × 8 = 32**（其中每进程最多 4 条 SSE 长连接，合计 16 条），不是 worker 数。
   排查「慢请求占满 worker」类问题时**请按 gthread 判断**——
   曾有一份第三方审计报告据「2~3 个 sync worker」误判为「两个并发点击即可打挂全站」。
3. **4 个 worker 是刻意的**：机器是 2 核（`nproc` = 2），官方建议 `(2 × nproc) + 1`，
   但本项目用 SQLite，worker 越多写锁竞争越重，故取 4。

**验证线上实际并发模型**：

```bash
# ① 看最近一次启动的 worker 类型（应出现 gthread）
#    必须用 tail -1：grep -m1 取的是日志里最早一条，可能是几个月前的旧启动记录
grep 'Using worker' /www/wwwlogs/python/myblog/gunicorn_error.log | tail -1

# ② 看每个 worker 进程内的 OS 线程数
#    gthread 线程池按需增长：空闲 2~3 属正常，不必等于配置里的 threads=8；
#    判据是「配置 threads=8 + 日志 gthread + 并发请求时线程数上升」，不要按固定数值判故障
for p in $(pgrep -f 'gunicorn.*myblog'); do echo "pid=$p threads=$(ls /proc/$p/task | wc -l)"; done
```

**改并发数怎么改**：编辑服务器上的 `gunicorn_conf.py` → 在宝塔「Python 项目」
点「停止」再「启动」（**不是**「重启」）→ 用上面两条命令确认生效。

## 第 3 步：上传前端静态文件

1. 仍在 **「文件」** 管理，进入 `/www/wwwroot/`。
2. 点 **「新建文件夹」** → 命名 `vue-frontend` → 回车创建，然后进入该文件夹。
3. 点 **「上传」** → 选择本地电脑的 `vue-frontend-dist.zip` → 上传完成后**右键解压**。
4. **重要**：解压后 `vue-frontend/` 里应**直接**有 `index.html` 和 `assets/` 文件夹。
   - 如果出现的是 `dist/index.html`（多套了一层），把 `dist` 里的内容全部**剪切**到 `vue-frontend/` 根目录。

## 第 4 步：添加网站并配置反代

1. 左侧菜单点 **「网站」** → 顶部切到 **「HTML项目」** 标签（前端是纯静态站）。
2. 点 **「添加站点」**：
   - 域名：填你的域名（如 `blog.example.com`；可同时添加 `www.blog.example.com`）
   - 根目录：选 `/www/wwwroot/vue-frontend`
   - 纯静态/HTML 类型，其他默认 → 提交。
3. 添加完成后，在站点列表点该站点的 **「设置」**（或直接点进网站）。
4. 左侧点 **「配置文件」**，在 `server { }` 块里**找到并替换** `location / { ... }` 这段为（整段复制粘贴覆盖）：

```nginx
    # ⚠️ v4.14.0 必加：媒体库允许 50MB 图片 / 500MB 视频（分块每块 8MB）。
    # Nginx 默认 client_max_body_size 是 **1MB** —— 不放开的话，稍大的图
    # 会直接被 413 拦在 Flask 之外，表现为「上传转圈后失败」且后端日志里什么都没有。
    # 这里按「单块 + 表单开销」给 40MB 就够（不是 500MB：视频走分块，每块 8MB）。
    client_max_body_size 40m;
    client_body_timeout 120s;

    # Vue 单页应用：找不到文件就回退到 index.html（刷新/直达文章页不 404）
    location / {
        try_files $uri $uri/ /index.html;
    }

    # ⚠️ 根路径下的 Flask 路由（RSS / sitemap / robots / 评论RSS）必须反代给后端，
    # 绝不能落入上面的 location / 被 SPA 兜底成 index.html，否则 RSS 阅读器
    # 拿到的是 HTML 而非 XML → 表现为「朋友订阅不了 RSS」。这几段必须放在
    # location / 之前（精确匹配优先于前缀匹配）。
    location = /feed.xml {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    # v3.25.12 新增：**两步验证挑战页是 SSR 页**（`routes.twofa_challenge`），
    # 也必须反代。漏了它会被上面的 `location /` 当成 SPA 静态页，
    # 而 SPA 路由表里没有 `/twofa`（命中 `/:pathMatch(.*)*` → redirect `/`）
    # → 「已登录但没过二因素」的会话被闸门重定向后落到首页 → 首页的接口再被判 401
    # → 又跳回挑战页 = 死循环。判据：访问日志里 `/twofa` 零次。
    location = /twofa {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # v3.20.0 新增：Atom 1.0 订阅源。**这条必须加** —— 它是精确匹配，
    # 漏了就会落到 SPA 的 try_files 拿到 index.html（RSS 阅读器解析失败）。
    location = /feed.atom {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    location = /sitemap.xml {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
    location = /robots.txt {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # ⚠️ 评论 RSS 订阅源 /feed/comments：必须反代给后端，
    # 否则会被 location / 兜底成 index.html（拿到 HTML 而非 RSS XML）。
    # 用前缀匹配，同时覆盖「/feed/comments」与「/feed/comments/」两种写法。
    location /feed/comments {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # 后端接口反代
    location /api/ {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # 后台管理反代（宝塔「Python项目」可能已自动加一条，有就不用重复）
    location /admin {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # ⚠️ Flask 静态资源（admin.css / style.css / script.js / 上传的图片）
    # 宝塔不会自动加这条！不加的话 /static/* 会到 vue-frontend 目录里找，返回 404，
    # 表现为「后台能打开但完全没有样式（全文本）」
    location /static/ {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
```

> 端口 `8686` 要与第 2 步 Python 项目里填的「监听端口」一致。`/api/`、`/admin`、`/static/` 三段都要有；`/feed.xml`、`/sitemap.xml`、`/robots.txt`、`/feed/comments` 四段是 RSS/SEO 的根路径路由，**同样必须反代给后端**，否则会落到 `location /` 被 SPA 兜底成 `index.html`（RSS 阅读器收不到 XML、搜索引擎抓不到 sitemap）。缺一不可。

5. 点 **「保存」** → 再点 **「重载配置」**（或重启 Nginx）。
6. 浏览器访问 `http://你的域名`，应能看到博客首页（文章列表 + 右侧边栏 + 天气）。

### 第 4b 步：SEO 爬虫通道（v3.18.9 新增，**不加则文章对搜索引擎是空壳**）

本站前台是 Vue SPA（`<div id="app"></div>`），**不执行 JS 的爬虫拿不到任何文章内容**——
百度、微信、QQ 链接预览看到的都是一张空白壳页。这一段就是给它们开的服务端通道：
把爬虫/社交抓取 UA 的 `/post/<slug>` 请求改写给后端的 `/api/og/post/<slug>`，
由后端渲染带正文、canonical 与 JSON-LD 的服务端 HTML；真人照旧走 SPA。

**① 在 `http { }` 块内、所有 `server { }` 之前**加这段 `map`（已有同名 `map` 就合并，不要声明两次）：

```nginx
# SEO 爬虫通道：判定哪些 UA 走服务端壳页（粗筛，后端有第二层真人否决）
map $http_user_agent $seo_shell {
    default                                0;
    # 搜索引擎 —— 与 utils/seo_shell.py::SEARCH_BOT_UA 对齐
    ~*(Googlebot|Bingbot|Baiduspider|Sogou|360Spider|Bytespider|YisouSpider|Yandex|DuckDuckBot|Applebot|PetalBot|Naver|QwantBot|SeznamBot|Google-InspectionTool|ShenmaSpider|ToutiaoSpider) 1;
    # 社交/IM 链接预览抓取器：UA 里不含 bot 字样，后端 detect_bot() 也识别不出，必须列全
    # —— 与 utils/seo_shell.py::_SOCIAL_PREVIEW_UA 对齐
    ~*(MicroMessenger|weixin|QQ\/|qqtool|Weibo|Twitterbot|facebookexternalhit|Facebot|TelegramBot|LinkedInBot|SlackBot|WhatsApp|SkypeURIPreview|Discordbot|Embedly|Pinterest|Vkshare|W3C_Validator|Outbrain|Nuzzel|BitlyBot|Line-Poker) 1;
}
```

> ⚠️ **这份 map 是「粗筛」，不是唯一真相源**：权威判定在
> `myblog/utils/seo_shell.py`（它有请求头可看，nginx 没有）。两处的 token 列表
> **应保持「nginx ⊆ 后端」**——即 nginx 放行的每个 UA，后端都认得。
> 若 nginx 放行了后端不认识的 UA，后端会判 `not-crawler` 并返回 404
> （v3.19.1 起**不再 302**，所以不会成环，但那个抓取方也拿不到内容）。
> 反过来（后端有、nginx 漏）方向更安全：那个抓取方拿到 SPA 空壳，不致命。
> v3.19.1 补齐了原先漏掉的 `ShenmaSpider`/`ToutiaoSpider`/`QwantBot`/`SeznamBot`/
> `Embedly`/`Pinterest`/`Vkshare`/`W3C_Validator`/`Outbrain`/`Nuzzel`/`BitlyBot`/
> `Line-Poker`/`Facebot` 等（此前这些抓取方只能拿到 SPA 空壳）。

> ⚠️ **绝对不要把 `QQBrowser` / `MQQBrowser` 写进上面的列表** —— 那是 QQ 内置浏览器里的
> **真人**（会执行 JS）。注意即便不写，真人的 UA 里也可能带 `QQ/9.7.x` 命中规则，
> 所以**后端必须有第二层否决**（`Sec-Fetch-Mode: navigate` / `Accept: text/html`），
> nginx 这层只是粗筛。见 `myblog/utils/seo_shell.py`。
> ⚠️ 也**不要**偷懒写成 `bot|spider|crawl` 这类宽泛词——那会把 Ahrefs/Semrush 等第三方
> SEO 蜘蛛一并放进服务端通道，等于给出一个批量抓取全文的入口。

**② 在 `server { }` 块内、`location / { }` 之前**加这段（`$seo_shell` 命中才 rewrite，
`last` 会重新匹配 location 从而命中已有的 `location /api/` 反代；避开在 `if` 里写 `proxy_pass`）：

```nginx
    # 爬虫/社交抓取访问文章页 → 走服务端壳页（真人本 UA 不命中 → 落到下面的 try_files 走 SPA）
    # ?seo=1 是「我是经 Nginx 正式通道进来的」标记，后端据此决定是否允许索引；
    # 同时它让「真人被误判」时后端能 302 回 /post/<slug> 而不会成环。
    location /post/ {
        if ($seo_shell) { rewrite ^/post/([^/?#]+)/?$ /api/og/post/$1?seo=1 last; }
        try_files $uri $uri/ @spa_nocache;
    }

    # v4.10.0：列表类路径也要走服务端壳页。
    # 不加这段的话，/archive、/category/<slug>、/tag/<slug> 对爬虫全是
    # index.html 里那套**站点级默认 meta** —— 所有列表页共用同一个标题、
    # 同一段描述，且没有任何实质内容（重复内容 + 空壳，搜索引擎不会好好收录）。
    # 后端出口 /api/og/page/<path> 会渲染带真实文章列表的壳页；
    # 不认识的路径一律 404 + noindex（绝不兜底成通用页）。
    location ~ ^/(archive|about|links|(category|tag|series)/[^/]+)/?$ {
        if ($seo_shell) { rewrite ^/(.*[^/])/?$ /api/og/page/$1?seo=1 last; }
        try_files $uri $uri/ @spa_nocache;
    }

    # ⚠️ v4.10.1 必须有这个 named location：让「真人版」也不许被缓存。
    # 为什么两边都要 no-store：壳页（爬虫版）在 v4.10.1 已是 no-store，
    # 但若 SPA 版（真人版）仍可缓存，CDN 就会把 SPA 存下来、**爬虫也拿到 SPA**
    # —— 列表页 SEO 直接白做（v4.10.0 线上实测：真人访问一次 /archive 之后，
    #    Baiduspider 拿到的就是 app=1 的空壳）。反向同理：壳页被缓存则真人看到壳页。
    # 根因是「同一个 URL 有两种内容」，而 Vary: User-Agent 只是建议 ——
    # EdgeOne 实测不按它分桶。所以这 6 类路径两个版本一律不缓存，每次回源由
    # nginx 按 UA 分流；代价仅是静态 index.html 回源（1.9KB，不经 gunicorn）。
    location @spa_nocache {
        add_header Cache-Control "no-store" always;
        rewrite ^ /index.html break;
    }
```

> ⚠️ **`location /post/` 也必须用 `@spa_nocache`**（文章页是更早就存在的「同 URL 两态」场景：
> 壳页给爬虫、SPA 给真人）。它此前一直是 `try_files $uri $uri/ /index.html;` —— 靠「真人流量
> 反复刷新缓存」掩盖了窗口期，v4.10.1 起与列表页一起改成不缓存。

> ⚠️ 上面这段是**正则 location**，优先级高于普通前缀 `location /`，所以能抢在 SPA 兜底之前生效；
> 但它**不会**压过已有的 `location ^~ /api/og/`（`^~` 一旦命中即停止正则匹配），
> 因此 rewrite 之后能正常反代到 Flask。二者顺序无所谓，靠的是 `^~` 的优先级规则。

**③ 在 `server { }` 块内、图片正则 `location ~ .*\.(gif|jpg|jpeg|png|bmp|swf)$` 之前**加这段
（**v3.18.9 补充，漏了它分享卡永远是兜底图**）：

```nginx
    # 【必须】/api/og/ 必须比图片正则优先，否则分享卡 .png 永远拿不到后端渲染结果。
    # nginx 优先级：`=` 精确 → `^~` 前缀（命中即停止正则）→ 正则 ~ / ~*（先于普通前缀）。
    # 宝塔默认的 `location ~ .*\.(png|jpg|...)$` 是正则，会压过 `location ^~ /api/`，
    # 把 /api/og/post/<slug>.png 从反代上抢走 → 落到 SPA 静态根里的 og-default.png。
    # 用更长的 ^~ 前缀（^~ 之间按最长前缀取胜）抢回给 Flask。
    location ^~ /api/og/ {
        proxy_pass http://127.0.0.1:8686;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
```

> ⚠️ 常见误区：`location ^~ /api/` **挡不住** 图片正则——`^~` 只在**最长前缀**命中时才跳过正则，
> 而 `/api/og/x.png` 的最长前缀就是 `^~ /api/`（也带 `^~`）……但**宝塔站点配置里图片正则在
> `^~ /api/` 之前出现时**，一旦图片正则先被匹配就轮不到它。显式加一条更长的 `^~ /api/og/`
> 是唯一稳妥的写法。判据：`curl -D- .../post/x.png` 若出现
> `Content-Disposition: inline; filename=og-default.png`，或与站点根目录 `og-default.png`
> **sha256 完全相同**，就是被这层截了。

**④【重要】宝塔 `proxy.conf` 全局开了 `proxy_cache`** —— `nginx.conf` 顶层 `include proxy.conf`，
其中 `proxy_cache cache_one;` 会**缓存所有反代响应**。若某次后端降级（字体缺失、文章当时不可见）
吐出了兜底图，这张图会被**长期缓存**，之后即使代码修好，客户端也一直拿到旧图——
**并且客户端发 `Cache-Control: no-cache` 无法绕过**（需 `proxy_cache_bypass`）。
修完分享卡相关代码后，必须清一次：

```bash
find /www/server/nginx/proxy_cache_dir -type f -delete && nginx -s reload
```

**⑤ 保存 → `nginx -t` 通过 → 重载配置**（不要跳过语法检查，改错会导致全站 502）。

**验证**（把 `<slug>` 换成你站上真实文章的 slug）：

```bash
# 爬虫视角：应有 <title>、og:title、canonical 指向 /post/<slug>、且不含 noindex
curl -sS -A "Mozilla/5.0 (compatible; Baiduspider/2.0)" "https://你的域名/post/<slug>" \
  | grep -oE "<title>[^<]*|og:title' content='[^']*|canonical' href='[^']*"

# 真人视角：应仍是 SPA（首行含 id="app"）
curl -sS -A "Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120" "https://你的域名/post/<slug>" | head -c 200

# 【最容易做错的一条】QQ 内置浏览器里的真人：必须是 302 回 /post/<slug>，不能被留在壳页
curl -sSI -A "Mozilla/5.0 (Linux; U; Android 12) MQQBrowser/13.0 QQ/9.7.10.43400" \
  -H "Accept: text/html" "https://你的域名/api/og/post/<slug>?seo=1" | grep -iE "^HTTP|^location"

# 分享卡（v3.18.9 补充）：必须是 1200×630 真实卡片，不是 966B 兜底图
curl -sS -o /tmp/og.png "https://你的域名/api/og/post/<slug>.png"
ls -l /tmp/og.png            # 正常应 >100KB（约 120KB）；966B = 仍被截胡
# 与站点根目录静态兜底图对比，sha256 必须不同：
sha256sum /tmp/og.png /www/wwwroot/你的站点根/og-default.png
```

> 后台「系统诊断」的 **搜索引擎 SEO** 一节会检查爬虫通道路由是否存在；
> 站内若配了 `site_url` 且通道正常，收录页的「通道自检」会同时给出 4 种身份的实测结果。


## 第 5 步：开启 HTTPS（强烈推荐）

1. 站点 **「设置」** → 左侧 **「SSL」** → 选 **Let's Encrypt** → 勾选你的域名 → 点 **「申请」**（约 30 秒-1 分钟）。
2. 申请成功后打开 **「强制 HTTPS」**。之后都用 `https://你的域名` 访问。

> 若申请失败提示"域名验证不通过"，说明域名还没解析成功，等几分钟再试。

## 第 6 步：首次登录设置管理员（上线安全第一步）

> **登录已统一**：前台 `/login` 和后台是**同一套账号体系、同一个登录入口**。访问 `/admin` 未登录时会自动跳到 `/login?next=/admin`，登录成功后按权限自动回到后台。

1. 浏览器打开 `https://你的域名/login`（或直接访问 `/admin` 也会跳到这里）。
2. 用初始账号登录：用户名 `admin`（或环境变量 `ADMIN_USERNAME` 指定的名字），密码为环境变量 `ADMIN_PASSWORD` 里设置的值（不是 admin123）。
3. 超级管理员首次登录会**强制跳转到「设置管理员账号」页面**：
   - 用户名：填你想要的（可沿用 admin 或改成别的）；
   - 新密码：至少 8 位的强密码；
   - 确认新密码。
4. 点 **「保存并进入后台」** → 进入后台仪表盘，旧密码立即失效。
5. 权限分级（登录即鉴权）：
   - **超级管理员**：全部后台功能 + 用户管理；
   - **管理员**：除用户管理外全部后台功能；
   - **普通注册用户**：只能前台浏览/评论，访问 `/admin` 会被拦截。
6. 建议马上做三件事：
   - 后台 **站点设置**：博客名称、站点标题、浏览器便签、主题色、默认天气城市；
   - **分类管理 / 标签管理**：建分类；
   - **写新文章**：发第一篇正式文章。

## 第 7 步：上线验证清单

| 检查项 | 地址 | 期望结果 |
|---|---|---|
| 首页 | `https://你的域名/` | 文章列表、侧边栏（含「📬 邮件订阅」框）、天气组件 |
| 文章页 | `https://你的域名/post/xxx` | 打开文章，**直接刷新不 404** |
| 登录/注册 | `https://你的域名/login`、`/register` | 页面正常，可注册 |
| 后台 | `https://你的域名/admin` | 用新账号登录进仪表盘；**左下角显示版本号**（如 vX.Y.Z，点它直达 GitHub Releases 比对最新版） |
| 广场 | `https://你的域名/square` | 微动态 + 博客圈 + 社交账号墙可打开 |
| 系列 | `https://你的域名/series` | 系列列表页可打开（空列表正常） |
| 留言墙 | `https://你的域名/guestbook` | 留言页可打开，登录后可留言 |
| 公告 | 后台新建一条公告 | 前台每个页面顶部出现横幅 |
| 订阅 | 前台侧边栏填邮箱提交 | 提示订阅成功；后台「✉️ 订阅者」能看到该邮箱，并支持删除 / 启用停用 |
| 搜索 | 前台搜索关键词 | 返回结果（接口 `engine` 字段为 `fts5` 或 `like`） |
| RSS | `https://你的域名/feed.xml`、`https://你的域名/feed.atom` | 两者都显示 XML，条目一致 |
| RSS 订阅页 | `https://你的域名/feed` | 列出 RSS 2.0 与 Atom 两个地址；页脚 / 侧栏有「📡 RSS 订阅」入口 |
| 分类/标签地址 | `https://你的域名/tag/agent-security` | 纯 ASCII 地址 200；旧中文地址（`/tag/智能体安全`）爬虫拿到 301、真人自动把地址栏换成新地址；后台「标签管理」slug 列无中文（v5.4.0） |
| 部署脚本 | 服务器执行一次更新后看日志 + `sha256sum /www/wwwroot/myblog/update.sh` | 日志出现「脚本已自更新到 v5.4.1（旧版备份：…），重新执行…」，且服务器 `update.sh` 的 sha256 与仓库同 tag 一致；本版起 venv 属 root 时新增依赖会自动以 root 安装（`umask 022`），日志会写「以 root 写入 venv」（v5.4.1） |
| 主题中心 | 后台 → 🎨 主题中心 | 15 套预设可切换、自定义 token 非法值返回 400 并逐条说明；页面上**不再有**「允许访客自选主题」开关（v5.4.3 上线、v5.4.5 下架，前台无主题选择器） |
| 自定义页脚代码 | 后台 → ⚙️ 站点设置 → 「自定义页脚代码」 | 填 `<p>页脚测试</p>` → 前台页脚出现该段文字（登录页也出现）；再填一段内联 `<script>console.log("footer-ok")</script>` → 浏览器控制台输出 `footer-ok`，且站内切路由**不重复打印**；超过 20000 字符被拒并保留原值；「操作日志」留一条改动记录（v5.4.5） |
| 接口文档 | `https://你的域名/docs` | 「完整接口清单」来自 `/api/docs`，内容与 `myblog/API.md` 一致；搜索框输入 `mobile` / `slug` 能命中接口、左侧目录可点、右侧「本节内容」随滚动高亮（v5.3.1 修复搜索/目录失效）；代码块带「语言标签栏 + 复制按钮」且语法高亮生效（v5.3.2 重做，v5.3.3 修好 API.md 围栏；注意高亮在 `/api/docs` 内容到达后才跑，首屏需等文档加载完）；v5.3.4 起默认品牌色为 `#196ddd`、元信息 14px；「如何新增一个 API」步骤编号 1~7 连续、鉴权子项是缩进列表（v5.4.2） |
| API | `https://你的域名/api/site` | 返回 JSON |

---


---

## 第三部分：日常维护

## 日常维护

- **写文章**：`/admin` → 写新文章（Markdown，可插图、设封面、标签、分类）。
- **后台开关类功能**：验证码「🛡️ 验证码设置」（注册/评论/留言独立开关，服务器未装 Pillow 自动降级）；反爬限流「🛡️ 反爬限流保护」（默认关闭，开启后搜索引擎自动豁免）；插件「🧩 插件管理」（运行时启停/重载）。
- **改后端代码**：改 `myblog/` 下文件后，到「网站 → Python项目」对该项目点 **「重启」**。
- **改后台样式（admin.css / script.js）**：后台静态资源已绑定 `APP_VERSION` 版本戳，并对这两个文件加 `no-cache` 响应头——**发版后浏览器/微信自动拉新**，无需手动清缓存；若手动替换文件，重启项目 + 强刷（Ctrl+F5）即可。
- **改前端**：以后修改 `vue-frontend` 源码后**本地重新 `npm run build`**（不构建就上传等于没改），把新的 `index.html` + `assets/` 覆盖上传即可（**无需重启**，记得强刷浏览器）。
- **看后端日志**：「网站 → Python项目」→ 项目右侧 **「日志」**。
- **备份（重要）**：**推荐后台「💾 数据备份」页一键备份 + 宝塔定时任务跑 `backup.sh`**（每天凌晨执行 `bash /www/wwwroot/myblog/backup.sh`），自动打包 `blog.db` + 上传目录；异地容灾在后台「⚙️ 备份配置」页填目的地（OSS / SCP / WebDAV，密钥加密存库、页面只回显掩码；老 `BACKUP_*` 环境变量仍兼容，密钥环境变量优先）。手动兜底（⚠️ 数据库已启用 WAL 模式，**不能直接拷 `blog.db`**，会漏未 checkpoint 数据）：
  - 数据库：`sqlite3 /www/wwwroot/myblog/data/blog.db ".backup /www/backup/myblog/blog_$(date +%F).db"`
  - 上传目录：`/www/wwwroot/myblog/static/uploads/`（全部图片）
  - 恢复：把备份的 `blog.db` 传回 `myblog/data/` 后**务必「停止 → 启动」站点**（后台恢复页恢复前会自动打快照并写审计日志，异常可回退）
  - ⚠️ **WAL 产物别手删**：`data/` 下 `blog.db-wal`、`blog.db-shm` 是正常产物，删 `-wal` 可能丢已提交数据；到「🩺 全站体检 → 数据库健康」确认 `journal_mode=WAL`、`busy_timeout=5000`（显示 `delete` 则检查 `data/` 对运行用户的写权限）
  - 🔌 **WebDAV 云盘必须填「可写的子目录」**（v3.25.13）：不少云盘的**根目录只读** —— 坚果云的
    `https://dav.jianguoyun.com/dav/` 实测 PROPFIND 返回 207（认证是好的）但权限只有 `<d:read/>`，
    PUT 一律 404，于是「配置页显示 ✅ 已配置、备份却每次失败」。**先去云盘里建好一个文件夹**，
    再填到它（如 `https://dav.jianguoyun.com/dav/blogbackup`）；填完点「🔌 保存并测试 WebDAV」，
    页面会直接告诉你「可用 / 认证失败 / **目录只读** / 目录不存在 / 无法连接」。
    ⚠️ 后台保存的配置**立即生效**（备份任务每次执行前会重新读取），无需重启。

> **备份自动化（建议）**：建议在宝塔「计划任务」（或 crontab）加一条**每日凌晨**备份，一条命令搞定：
> ```bash
> # 宝塔「计划任务」→「Shell 脚本」，每天 03:00 执行（数据库走 sqlite3 在线备份，WAL 安全）：
> mkdir -p /www/backup/myblog && sqlite3 /www/wwwroot/myblog/data/blog.db ".backup /www/backup/myblog/blog_$(date +%F).db" && cp -r /www/wwwroot/myblog/static/uploads /www/backup/myblog/uploads_$(date +%F)
> ```
> 保留最近 N 份自动清理（可选，如只留 14 天）：
> ```bash
> find /www/backup/myblog -name '*.db' -mtime +14 -delete
> ```

- **恢复**：把 `blog.db` 传回 `myblog/data/`，重启 Python 项目即可。

> **Nginx 真实 IP 转发（运维要点）**：第 4 步反代配置已含 `X-Real-IP` / `X-Forwarded-For`，后端据此识别访客真实 IP（限流 / 访问统计 / 评论记录都依赖它）。**请确认** `location /api/`、`location /admin`、`location /static/` 三段都带全这两个头（上面配置模板已含，保持原样即可）。若站点再套了 CDN（如腾讯云 CDN / 又拍云），还要在 Nginx 里把 CDN 回源 IP 加入 `real_ip` 信任列表，否则统计/限流看到的是 CDN 节点 IP：
> ```nginx
> # 在 server{} 内（CDN 场景才需要）：
> set_real_ip_from 你的CDN节点IP段;
> real_ip_header X-Forwarded-For;
> ```
> **TRUSTED_PROXIES（限流/统计取真实 IP 的收口）**：默认留空即可——仅私网/回环等内部地址视为可信代理，本机 Nginx 反代（`remote_addr=127.0.0.1`）天然可信。**若站点套在「remote_addr 为公网 IP」的前置代理 / CDN（Cloudflare、云 LB、CDN）之后**，必须在环境变量显式填 `TRUSTED_PROXIES`（逗号分隔 IP/CIDR），否则拿不到真实访客 IP；同时 Nginx 建议改 `proxy_set_header X-Forwarded-For $remote_addr;`（替换而非追加，杜绝客户端自填）。
> **强制 HTTPS（强烈推荐）**：站点「设置 → SSL → 强制 HTTPS」打开后，所有 http 请求自动 301 到 https。配合 `COOKIE_SECURE=true` 环境变量，会话 Cookie 仅走 HTTPS，杜绝中间人窃取登录态。

> ⚠️ **数据库保护说明**：部署包 `myblog-backend.zip` **不包含 `data/` 目录**，解压覆盖不会动你服务器上已有的 `blog.db`（文章/评论/设置都安全保留）。
> 新增的表与列（统计表、评论嵌套字段、系列/公告/留言/订阅者表、is_read 列等）在项目**重启时自动迁移创建**，无需手动建表。

---

---

## 第四部分：版本升级（通用流程）

## 版本升级（通用流程 · 任意旧版 → 最新版）

> 适用：服务器已部署过旧版本，要升级到最新 Release。**只需覆盖代码 + 重启，不要删目录。**
> 各版本的逐版升级说明见仓库根目录 [`CHANGELOG.md`](../CHANGELOG.md)（v3.18.6 起）；
> v3.18.5 及以前见 [`docs/archive/CHANGELOG_v1-v3.18.5.md`](../docs/archive/CHANGELOG_v1-v3.18.5.md)。
> 本手册只保留当前最新版的全量部署与运维口径。

1. **备份（最重要）**：到「文件」下载留底：
   - `/www/wwwroot/myblog/data/blog.db`（全部数据）
   - `/www/wwwroot/myblog/static/uploads/`（上传的图片）
1.1. **升级要点**（其余步骤与通用流程一致；适用于 v4.0.0 → v4.13.1）：
   - **v4.13.1（审计文件去重 · 纯文档补丁）**：
     - **无迁移、无表结构变更**（head 仍为 `d9f1a4c7b2e8`）。**代码零改动**，
       只动了 `myblog/SECURITY_AUDIT.md`：把重复出现的 `## R127 · v4.8.7 …` 标题
       合并成一份（保留带 `127.1`/`127.2` 的完整版，并移回 R128 与 R126 之间的降序位置）。
     - ⚠️ **本版不需要重启后端**，也**不需要**做 v4.13.0 那条「连打 10 次确认
       `engine` 为 `fts5`」的检查 —— 那是 v4.13.0 的收尾动作，与本版无关。
       升级脚本自己会重启一次，那是常规流程，不是因为本版有要求。
     - 前端包与 v4.13.0 **完全相同**；本版未新增审计轮次（纯文档，无攻击面变化）。
   - **v4.13.0（FTS5 探测改只读 · 诊断口径分离 · `health_score` 回传原因）**：
     - **无迁移、无表结构变更**（head 仍为 `d9f1a4c7b2e8`）。改动全在
       `myblog/fts.py` / `myblog/diagnostics.py` / `myblog/mcp_diag.py`，
       走 `myblog-backend.zip` 覆盖即可，**前端包与 v4.12.1 完全相同**。
     - ⚠️ **本版必须重启 gunicorn（停止→启动），且重启后要确认 4 个 worker 都恢复了 FTS**。
       旧版把 FTS5 探测结果按进程永久缓存，升级前那批 worker 里有降级成 LIKE 的；
       重启是让新探测重新跑一遍的**唯一**办法（不重启的话，降级的 worker 会一直降级）。
       判据（连打 8~10 次，看 `engine` 是否稳定为 `fts5`）：
       `for i in $(seq 1 10); do curl -s 'https://<域名>/api/search?q=Flask&per_page=3' | grep -o '"engine":"[a-z0-9]*"'; done`
     - 升级后 `/admin/feed-diag` 的「全文搜索索引」维度若显示**探测失败**（而不是
       「未编译 FTS5」），说明是数据库瞬时忙：60 秒后自动重试，不需要换 SQLite 构建；
       持续出现再看数据库锁与连接池。
     - `MCP health_score` 的返回变了：`status != ok` 的维度会多带 `notes` 与 `items`。
       按旧字段解析的脚本不受影响（只增不改）。
   - **v4.12.1（访问统计表格对齐修复 · 纯模板/CSS，无前端包变化）**：
     - **无迁移、无表结构变更**（head 仍为 `d9f1a4c7b2e8`）。
     - 改动只在 `myblog/templates/admin/stats.html`（`th.num` / `td.num` 右对齐 +
       移动端恢复 `display: table`）与 `SECURITY_AUDIT.md`（R101~R110 归档）。
       走 `myblog-backend.zip` 覆盖即可，**前端包与 v4.12.0 完全相同**。
     - 本版是 v4.12.0 的部署补充：v4.12.0 那次因服务器直连 GitHub 下载超时未上线，
       重试时请确认 `GH_MIRROR` 已生效（本次用 `GH_MIRROR=https://gh-proxy.com/` 成功）。
   - **v4.12.0（前台 /docs 修正与重做）**：
     - **无迁移、无表结构变更**（head 仍为 `d9f1a4c7b2e8`）。
     - ⚠️ **这是纯前端改动**：`vue-frontend/src/views/DocsView.vue` → 必须**重新构建前端**，
       生效靠 `vue-frontend-dist.zip`（`index.html` 里引用的 `DocsView-*.js/css` 哈希会变）。
       后端包里只有一个 `APP_VERSION` 变化。
     - 文档页的版本号现在**运行时**取 `GET /api/health` 的 `version`，所以发版后
       打开 `/docs` 顶栏徽标应立刻显示新版本号；若仍显示旧值，先确认 `/api/health`
       返回的 `version` 是否已是新版本（那是唯一真相源）。
     - 用户侧可能缓存着旧的 `DocsView-*.js`，但 Vite 产出名带内容哈希，不会命中旧缓存；
       遇到样式没变先硬刷新（`Ctrl/Cmd + Shift + R`）。
   - **v4.11.0（后台统一组件层 · 体检 12→19 维 · MCP 新增 3 工具）**：
     - **无迁移、无表结构变更**（head 仍为 `d9f1a4c7b2e8`）。
     - ⚠️ **`admin.css` 有较大改动（+486 行）**，它在后端包里（`myblog/static/admin.css`），
       走 `myblog-backend.zip` 覆盖即可。**前端包无变化**。
     - 升级后**必须硬刷新一次后台**（`Ctrl/Cmd + Shift + R`）——浏览器会缓存旧 CSS，
       不刷新会看到「输入框还是旧样式」，误以为没生效。
     - 「全站体检」维度从 12 增到 19（新增插件 / 搜索索引 / 定时任务 / 出站安全 /
       内容质量 / 磁盘 / MCP 自检）。**顺带修了一个静默 bug**：体检页明细表此前恒不渲染
       （模板读 `sec.rows`，多数 checker 只返回 `items`），升级后应能看到每个维度的检查明细。
       **自检**：打开 `/admin/feed_diag`，每张维度卡片下面应该有明细行，不是只有标题和徽标。
     - MCP 诊断工具从 5 个增到 8 个（新增 `health_score` / `issues` / `run_check`）。
       已在用的 MCP 客户端需**重新拉一次 `tools/list`** 才能看到新工具（客户端通常有刷新按钮，
       或重连服务）。权限面不变：仍只读、仍需 `MCP_AUTH_TOKEN`、仍限流 60/分钟。
     - 「访问统计」页修了两处样式越权：它的页面级 CSS 里 `.tag` / `.card-head` 没有作用域前缀，
       会覆盖全站并污染「公告管理」「留言墙」「邮件设置」「全站体检」「游戏收录」的徽标样式；
       另有 `var(--muted)` 变量不存在导致深色模式文字发灰。升级后这几页的徽标应恢复正常。
   - **v4.10.1（热修：壳页禁止被缓存层缓存）**：
     - **无迁移、无表结构变更**，只改一个响应头（`_shell_headers` 的 `Cache-Control` → `no-store`）。
     - ⚠️ 若你的站点前面有 CDN：升级后 CDN 上**已缓存**的旧壳页要等 `max-age=300` 自然过期，
       或去 CDN 控制台手动刷 `/archive`、`/about` 这类路径。判据是响应头
       `cache-control: no-store` 且 `eo-cache-status`（或对应厂商字段）不是 HIT。
   - **v4.10.0（推送配置后台化 / 列表页 SEO 壳页 / 移动端第二批 / 版本号解析加固 / lint 债务减半）**：
     - **无迁移、无表结构变更**（head 仍为 `d9f1a4c7b2e8`），升级只需覆盖代码 + 重启。
     - 新增后台页 **`/admin/push-settings`**（推送设置，**仅超管**）：`TELEGRAM_BOT_TOKEN` /
       `TELEGRAM_CHAT_ID` / `WECOM_WEBHOOK_URL` 现在后台可改，凭据 Fernet 加密落库、只回显掩码。
       ⚠️ **密钥字段仍是「环境变量优先」** —— 如果服务器 `.env` 里已经配了这几个变量，
       后台改的值**不会生效**（页面会给出橙色提示）。要改用后台管理，先把 `.env` 里对应行删掉再重启。
       「保存并发送测试推送」会真的发一条消息，能验出 token / chat id 写错。
     - ⚠️ **出站加固与本版绑定**：`notify._post_json` 现在只允许 **https** 且**拒绝内网/回环地址**
       （公网解析 + IP pinning + 禁跟随 3xx）。若你此前把 webhook 指向内网自建服务，
       本版起会**推送失败并在日志里报「被出站安全策略拒绝」** —— 这是预期行为，不是 bug。
     - ⚠️ **列表页 SEO 通道需要改 Nginx**（否则不生效，但不影响任何现有功能）：
       见上文第 4b 步 ② 新增的 `location ~ ^/(archive|about|links|(category|tag|series)/[^/]+)/?$` 段。
       不加这段时，这些页面给爬虫的仍是 SPA 空壳（与升级前一致）。
     - 移动端新增 7 组 `/api/mobile/*` 端点（统计报表 / 审计 / 备份 / 设置 / 收录 / 证书 / 用户角色），
       **除统计报表外全部超管专属**。客户端需按 `401/403 + JSON` 处理。
     - **`update.sh` 本次也有改动（不在 zip 里）**：按 v4.8.3 的方式**先单独推脚本再跑更新**，
       否则用旧脚本也能正常升级（它只是版本号解析更宽松，不推不影响功能）。
   - **v4.9.0（升级地图落地：设备分布 / 推送重试 / 留言过滤 / 搜索历史 / 内容日历 / 分享卡模板）**：
     - ⚠️ **本版有迁移**：head 由 `c3d9e2f71a04` 变为 **`d9f1a4c7b2e8`**
       （`visit_log` 表新增 `device` / `browser` 两列，`NOT NULL DEFAULT ''`）。
       部署走 `flask db upgrade`，**绝对不要 `flask db stamp head`**。历史行自动填空串，
       **不影响既有数据**；两列只存解析后的粗分类（如「手机」「Chrome」），**不落原始 UA**。
     - 新增后台页 **`/admin/content-calendar`**（内容日历，月历聚合草稿 / 定时 / 已发布）。
       权限口径与 `admin.my_posts` 对齐：**非管理员只能看到自己 `author_id` 的文章**。
     - 新增站点设置 **`og_template`**（分享卡片模板，4 套，含**微信方图 800×800** 防裁切）。
       ⚠️ 模板已进 OG 图缓存 key —— 换模板会生成新图，**不会命中旧尺寸的缓存**。
       未自定义主色时模板自带色生效；已自定义 `accent_color` 则仍以站点主色为准（线上表现零变化）。
     - 留言墙接上敏感词过滤（与评论共用 `comment_spam_keywords` 词表，经 `find_spam_hit()`）。
     - 新文推送失败改为**指数退避重试 3 次**（1/2/4s），全失败才记 warning（此前失败完全静默）。
     - 前端已改动（`vue-frontend/src`：搜索历史 localStorage），zip 内含重新构建的产物；
       升级后建议**硬刷新**一次。
   - **v4.8.3（`update.sh` 部署前三查加固，应用代码无变更）**：
     - **无迁移、无表结构变更**；应用代码与 v4.8.2 相同，仅部署脚本变更。
     - ⚠️ **本版要特殊对待**：`update.sh` **不在发布 zip 里**，所以「跑一次 update.sh」
       并不会把新脚本带上线。需先把新脚本单独推上去（见下），再跑更新。
     - 新脚本自带「⓪ 部署前三查」：① 自动清理残留更新进程（孤儿+`do_wait` 才自动杀，
       有活父进程判为并发→终止，`wchan` 异常的孤儿→不猜、报清后终止）；
       ② 打印当前线上版本；③ 与同 tag 的 GitHub raw 对账并**自更新**（备份+`bash -n`+重跑）。
     - 🔑 **精确判据**：`pgrep -f "update[.]sh"` 只做粗筛，第二步必须读
       `/proc/<pid>/cmdline`，**argv 里 basename 恰为 `update.sh`** 才算在执行脚本 ——
       否则 MCP 的 `sh -c` 包装层等「只是提到 update.sh」的进程会被误判成并发更新。
     - ⚠️ **自更新依赖 `GH_MIRROR`**：实测该服务器**直连 `raw.githubusercontent.com` 被重置**，
       设 `GH_MIRROR`（gh-proxy）才能自更新；取不到只打日志、不阻断更新。
       可用 `SELF_UPDATE=0` 关闭；`FORCE_CLEAN_STALE=1` 可强制清理异常孤儿。
     - **本版脚本的单独部署方式**（v4.8.3 起脚本会自更新，但首次仍需手工推一次）：
       ```bash
       cd /www/wwwroot/myblog
       curl -fsSL -o /tmp/update_new.sh \
         "https://gh-proxy.com/https://raw.githubusercontent.com/Llhhy1/llhhy-blog/v4.8.3/update.sh"
       sha256sum /tmp/update_new.sh   # 与本地仓库 update.sh 的 sha256 对账
       bash -n /tmp/update_new.sh     # 语法检查
       cp -p update.sh "update.sh.bak_$(date +%Y%m%d_%H%M%S)"   # 先备份
       cat /tmp/update_new.sh > update.sh && chmod +x update.sh
       ```
   - **v4.8.2（文章管理批量操作修复 + 中英文适配）**：
     - **无迁移、无表结构变更**（head 仍为 `c3d9e2f71a04`），无需手动装依赖。
     - 修复文章管理页「批量管理」完全失效：复选框原本在 `<form>` 外（表格里还有每篇的
       内联表单，不能包进来），改用 HTML5 `form="bulk-form"` 属性关联。
     - 修复「移入分区」永远报错：两个下拉同名 `value`，后端只取第一个。现分别命名
       `category_value` / `series_value`。
     - 中英文适配：新增界面语言键 `toolbox`；导航入口新增可选**英文名** `label_en`
       （在后台「导航入口」页填写，英文界面优先显示）。这是既有 Setting JSON 里加键，
       **没有新增表或列**。
     - 前端已改动（`vue-frontend/src`），zip 内含重新构建的产物；升级后建议**硬刷新**一次。
   - **v4.8.1（内容迁移插件支持 Typecho SQLite + 修标识符注入）**：
     - **无迁移、无表结构变更**（head 仍为 `c3d9e2f71a04`），无需手动装依赖。
     - `content_migrate` 插件新增支持 **Typecho 的 SQLite 数据库文件**（`.db`/`.sqlite`）：
       Typecho 用 SQLite 引擎时导出的是库文件本身，此前只能上传 `.sql` 文本备份。
       只读打开、绝不写回原文件；表前缀自动识别。
     - 安全审计 R137：修掉**标识符注入** —— 初版把上传文件里读出的表名直接拼进 SQL，
       恶意表名可让引号突破（会 500）。现 `_safe_ident()` 只放行 `[A-Za-z0-9_]`。
     - 评论仍不迁移（与 v4.8.0 一致）。
   - **v4.8.0（内容迁移插件 + 两个依赖高危修复）**：
     - **无迁移、无表结构变更**。
     - 新增插件 `content_migrate`（WordPress WXR / Typecho SQL → 文章、分类、标签、
       可选下载图片）。**默认不启用**，要用需设 `ENABLED_PLUGINS=content_migrate`
       并重启 gunicorn（装卸 = 发版 + 重启，是项目红线）。
       入口：后台「插件管理 → 内容迁移 → 打开」或 `/admin/migrate/`。
     - ⚠️ 依赖升级由一键更新自动完成（`pip install -r requirements.txt`）：
       `Pillow` 升到 13.0.0、`vite` 升到 ^6.4.5。
       Pillow 13 本地已实测：`Image.LANCZOS` 仍在，resize + WebP 编码 + 绘图均正常。
     - 审查时修掉一个真 bug：导入选项原本全部失效（「下载正文图片」是死的）。
   - **v4.7.8（依赖升级 + 渲染缓存版本号 bump）**：
     - **无迁移**，head 仍为 `c3d9e2f71a04`。
     - 依赖升级：`@vitejs/plugin-vue` 6.0.10、`markdown` 3.11.1、`feedparser` 6.0.14、
       `Flask-Migrate` 4.1.0、`segno` >=1.6.6、`redis` 8.1.0。
       ✅ **无需手动装依赖**：`update.sh` 第 ④b 步会自动跑
       `pip install -r requirements.txt`（阿里云镜像优先，失败回退官方 PyPI，各 300s 超时）。
       实测本次 4 秒完成，站点版本报告里能看到「✅ Python 依赖已安装/已满足」。
     - ⚠️ **`_RENDER_VERSION` 3 → 4**：markdown 升级后全部文章缓存失效，
       **升级后首次访问每篇文章会重新渲染**（一次性开销，长文首访略慢）。
     - 前端 plugin-vue 升到 6 需重新 `npm install` + `vite build` 才生效。
     - 未采纳 `vite` 8.3.4（PR #19）：CI build 失败。
   - **v4.7.7（修 v4.7.6 回归：测试 / CI 会往生产发真实心跳）**：
     - **无迁移**，head 仍为 `c3d9e2f71a04`。
     - ⚠️ v4.7.6 上线后站点注册表被注入 5 条假站点（`total` 从 1 变 6）：
       来源是**跑 pytest 的本机**与 **GitHub Actions CI** —— 因为默认开启 +
       真实默认中心 + 某处 `create_app()` 没关调度器，后台线程真的打了生产。
     - 修法：`ecosystem._is_test_runtime()` 护栏（pytest / TESTING 下零出站）
       + `test_mcp_write.py` 改为 `enable_scheduler=False`。
     - 已清理生产的 5 条假站点，只留官方站点一行。
   - **v4.7.6（生态统计改为默认开启 + 匿名路径）**：
     - **无迁移**（本版不碰表结构），head 仍为 `c3d9e2f71a04`。
     - ⚠️ 生态统计默认值由「关」改为「**开**」：升级后所有站点**默认每小时上报一次心跳**。
       不想参与的需到「设置 → 🌐 生态统计」取消「参与生态统计」勾选。
     - ⚠️ 已部署站点**不受影响** —— Setting 里已有的值不会被默认值覆盖。
     - 中心地址留空现回退内置默认中心（`ecosystem.DEFAULT_CENTER`）。
     - 「公开展示本站」取消后心跳**不带 URL**（匿名，只计数），中心端会清空已存的 URL。
     - 现象：与 v4.7.5 相同（页脚在线数 + 关于页生态区块），仅默认行为变化。
   - **v4.7.5（生态统计 + 公开在线数）**：
     - ⚠️ **本版有迁移**：head 由 `b8e4f1a72c93` 变为 **`c3d9e2f71a04`**
       （新增表 `ecosystem_site`，7 列）。部署走 `flask db upgrade`，
       **绝对不要 `stamp head`**。
     - ⚠️ **本版新增一张表** —— 这是少有的加表决定：需要「每站点一行 + 最后心跳时间
       + 按时间范围查活跃数」，`log_audit` 是追加写的日志表，去重与聚合都做不了。
     - 新增两个**公开**端点：`GET /api/stats/online`（当前在线访客，近 10 分钟独立 IP，
       近似值）、`GET /api/ecosystem/stats`（站点注册表统计）。
       两者都限流，只返回计数，不返回任何访客标识。
     - 新增 `POST /api/ecosystem/heartbeat`（部署实例心跳上报）—— **豁免 CSRF**
       （上报方是后台定时任务，没有会话也就没有 token）；防滥用靠限流 + 随机
       `site_key` + 字段白名单。
     - ⚠️ **生态统计默认关闭**：上线后需到「设置 → 🌐 生态统计」手动开启并填中心地址。
       开启后本机会**每小时**向中心发一次心跳，内容仅含站点 URL / 版本号 /
       随机安装 ID / 时间戳，**不含任何访客数据**。站点可选择不被公开展示。
     - 现象：页脚出现「👥 N 人正在浏览」；「关于」页出现「🌐 生态」区块
       （站点数为 0 时该区块不显示）。
   - **v4.7.3（全量审计代码批次 · PR #24）**：
     - ⚠️ **本版有迁移**：head 由 `a7e3c92d5b18` 变为 **`b8e4f1a72c93`**
       （两个幂等索引：`ix_post_visibility_created` / `ix_comment_post_approved`）。
       部署走 `flask db upgrade`，**绝对不要 `flask db stamp head`** ——
       stamp 会把版本号直接写成 head、跳过待执行的索引变更，形成
       「版本号已升级、表结构没变」的假升级。升级后用 `flask db current` 核对。
     - ⚠️ **`update.sh` 本版有改动**（新增 `BLOG_REBUILD_FTS=1` 可选步骤）：
       **它不在 `myblog-backend.zip` 里**，一键更新送不到。
       必须单独覆盖服务器上的 `update.sh`（拉 tag 的 raw + 与本地 sha256 对账 +
       `bash -n` + `cp` 覆盖）。
     - ⚠️ **前端依赖已变更**（`vue` 3.5.13→3.5.44、`dompurify` 3.2.4→3.4.17）：
       构建产物**必须重新 build**，不能沿用旧产物。
     - 可选：升级后仍建议跑一次 `tools/rebuild_fts.py`（历史库的隐私/回收站正文
       不会因写入闸门收紧而自动消失），或用 `BLOG_REBUILD_FTS=1 bash update.sh`。
       失败只告警、不回滚站点。
     - 现象：黑名单 IP 现在访问 `/api/stats/visit` 等接口也返回 429
       （`/admin/`、`/mcp` 保留豁免，避免管理员把自己锁死）。
   - **v4.7.2（修：壁纸模式下顶栏「更多/工具箱」深色难辨）**：
     - **必须重新构建前端**（只改了 `global.css`）；
     - ⚠️ **本版无 Alembic 迁移、无表结构变更、无后端代码改动**，纯 CSS；
     - 现象：满屏壁纸下顶栏「⋯ 更多」「🧰 工具箱」是深色按钮压在亮色壁纸上看不清
       （v4.7.1 收窄选择器时按元素类型漏改了这两个 `<button>`），现改为白色 + 暗投影。
   - **v4.7.1（修：「⋯ 更多」下拉点开一碰就关）**：
     - **必须重新构建前端**（改了 `App.vue` / `global.css`）；
     - ⚠️ **本版无 Alembic 迁移、无表结构变更、无后端代码改动**，纯前端；
     - 现象：下拉菜单用 `margin-top` 撑出的间隙不属于容器，鼠标穿过即触发
       `mouseleave` 关闭，且 `mouseleave` 不可逆（移回不再触发 `mouseenter`）→
       菜单永久关掉、点不到。现改为 `margin: 0` 让几何连续，开关语义收敛为
       幂等的「确保打开」，并补 `@keydown.esc` 关闭。
   - **v4.7.0（首页瘦身 + 开站时间 + 顶栏瘦身 + 后台表格换行）**：
     - **必须重新构建前端**（改了 `App.vue` / `HomeView.vue` / `StatsView.vue` /
       `store.js` / `global.css`）；
     - ⚠️ **本版无 Alembic 迁移、无表结构变更**；开站时间存 Setting KV `site_since`；
     - 表现①：**首页不再有**「站点概览六卡」与「找到我」社交墙，
       两者内容移入「统计」页顶部的「🏷️ 站点概览」区块；首屏联系方式图标保留；
     - 表现②：统计页新增「📅 年度回顾」区块（带年份切换），
       顶栏**不再单列「回顾」**；`/annual` 路由保留可直达（含访客地图）；
     - 表现③：后台「设置」页新增「开站时间」日期输入框。
       **留空 = 自动取最早一篇公开文章的发布时间**（近似值，建议手工填准确日期）；
     - 表现④：前台顶栏由 13 项收敛为 7 项 + 「⋯ 更多」下拉，**英文模式不再溢出**；
     - 表现⑤：后台「访问统计」「访客日志」的长文本列（URL / 路径 / 爬虫名）
       改为单元格内换行，不再横向溢出；
     - ⚠️ **顶部导航位置变了**：常用入口（系列 / 文档 / 关于 / 社交 / 游戏）
       现在收在「⋯ 更多」里；外站「🧰 工具箱」仍是独立下拉，未合并。
   - **v4.6.1（修：壁纸被整站外框套住）**：
     - **必须重新构建前端**（改了 `global.css` / `HomeView.vue`）；
     - ⚠️ **本版无 Alembic 迁移、无表结构变更、无后端代码改动**，纯前端；
     - 现象（v4.6.0 的问题）：首页壁纸**没有真正铺满**——整站外框 `.site-frame`
       是限宽 1100px + 外边距 + 边框 + 圆角，壁纸被套在里面，顶部还有一条白边；
     - 修法：首页且已配壁纸时（`:root:has(.home-cover.has-wall)`）把外框整体放开，
       首屏下方内容改由 `.home-page > *:not(.home-cover)` 限宽 1066px 居中；
     - 同时修：文字阴影改「近锐+远柔」双层（亮色壁纸上白字不再发糊）、
       顶栏渐变加 0.28 下限（遮罩调淡时导航项不再糊）；
     - ⚠️ **未配置壁纸时行为完全不变**：`:has()` 不命中，外框保持原样。
   - **v4.6.0（首页首屏铺满整屏）**：
     - **必须重新构建前端**（改了 `vue-frontend/src/`：`global.css` / `HomeView.vue`），
       否则首页仍是旧的首屏高度；
     - ⚠️ **本版无 Alembic 迁移、无表结构变更、无后端代码改动**，纯前端；
     - 表现：首页壁纸**真正铺满整个视口**（原为 `calc(100vh - 58px)`，扣掉顶栏不满屏），
       文字压在中线偏上 43%，滚动提示贴视口底部；
     - 表现：**顶栏在首页浮在壁纸上**（透明 + 顶部渐变保证白字可读），
       滚过首屏后自动变回实心固定条；
     - 表现：壁纸背景 `background-attachment: fixed`（**仅桌面 ≥641px**），
       滚动时内容掠过产生纵深；移动端与 iOS 自动回退普通滚动（性能与兼容性考虑）；
     - ⚠️ **未配置壁纸时行为完全不变**：`:root:has(.home-cover.has-wall)` 不命中，
       顶栏保持原来的不透明 `sticky` 样式；
     - 依赖 **CSS `:has()`**（Chrome 105+ / Safari 15.4+ / Firefox 121+）。
       更旧的浏览器只是顶栏不浮起来，壁纸仍然满屏，属优雅降级。
   - **v4.5.0（访客数据 + 主题中心壁纸）**：
     - ⚠️ **本版有 Alembic 迁移**：`read_log` 新增 `duration`（秒），
       head 由 `c7a2f19b4d30` → **`a7e3c92d5b18`**。`update.sh` 会自动执行；
     - **必须重新构建前端**（改了 `vue-frontend/src/`：`HomeView.vue` / `PostView.vue` /
       `global.css`），否则首页首屏与阅读时长埋点都不会生效；
     - 表现①：后台「访问统计」新增「平均单次阅读时长（**全站**）」卡片。
       ⚠️ **是全站口径，不是区间口径** —— `read_log` 没有日期列，做不了区间过滤；
     - ⚠️ **升级后短期内该数字会偏低甚至显示「—」**：升级前的历史阅读
       `duration` 全为 0（不计入均值），需积累新数据才准，属预期；
     - 表现②：后台「访客区域排行榜」与区间「访客属地 TOP」**不再混入爬虫**
       （此前只过滤空属地，爬虫的机房属地会挤占真人省份名次）；
     - 表现③：后台「主题中心」新增「首页壁纸」区块，可上传亮/暗各一张 +
       调遮罩强度；前台首页顶部改为整屏大图，叠加站点标题与联系方式小图标，
       向下滚动进入文章列表；
     - 壁纸 URL 只接受本站 `/static/uploads/` 下的文件（外部 URL 与含 `..` 的路径
       会被丢弃），**无法直接填外链图片**；未启用壁纸时首页观感与旧版一致。
   - **v4.4.2（修后台游戏审计「结论与安全状态脱钩」）**：
     - 只改后端 `admin/games.py` + 两个模板，**无迁移、无环境变量、无 nginx 改动**，前端未动；
     - 表现：游戏审计的**送审代码只送前 3000 字符/文件**（你的游戏平均 1.2 万字符，
       丢 62~75%），且 LLM 返回的 `verdict` **从未被解析** —— 判 `risk` 也能直接上架；
     - 升级后：送审改为两级上限（单文件 4 万 / 总预算 12 万字符）且**截断时显式标注覆盖率**，
       列表页新增审计徽标（LLM 安全 / 有风险 / 无法判定 / 未审计）；
     - ⚠️ **行为变化**：判 `risk` / 未审计 / `无法判定` 的游戏，点「通过上架」会先弹确认页
       （**第一次点击不落库**），确认后才上架并把风险摘要写进 `admin_note` + 操作日志。
       判「LLM 安全」的直接放行，不受影响；
     - ⚠️ **老数据的结论一律按「无法判定」处理**（v4.4.2 之前的结论文本格式未含 verdict），
       所以升级后首次点「通过上架」会弹确认页，属预期；
     - ⚠️ 升级后想对存量游戏**重新取得可信结论**，需手动点一次「LLM 审计」（覆盖旧结论）。
   - ⚠️ **新增内置游戏《贪吃星》需手动收录一次**
     （`update.sh` 有意不自动跑，避免部署覆盖已收录内容）：
     ```bash
     cd /www/wwwroot/myblog && <venv>/bin/python myblog/tools/seed_games.py
     ```
     `builtin_games/` 会被自动打进后端 zip（`add_tree` 递归，无需改打包白名单）。
     该脚本对**已存在**的 slug 会跳过；要强制更新加 `--force`。
   - **v4.4.1（修「全站体检」误报没有备份）**：
   - 本版**无表结构变更、无迁移**（Alembic head 仍为 `c7a2f19b4d30`），不需要手工跑 SQL。
   - **v4.4.1（修「全站体检」误报没有备份）**：
     - 只改后端 `diagnostics.py` 一个文件，**无迁移、无环境变量、无 nginx 改动**，前端未动；
     - 表现：此前「🩺 全站体检 → 数据备份」恒报「未找到备份文件」，**即使备份一直在跑**
       （体检只猜了一条恒不存在的路径，且目录名写成了 `backups` 复数）；
     - 升级后该卡片会列出**全部有效备份目录**与最近备份的**来源**，并对
       「配置了但目录不存在」显式报「目录缺失」—— 那类问题以前是看不见的。
   - **v4.4.0（移动端「内容全套」+ 网页端补三处编辑入口）**：
     - 只动后端 + 两个后台模板（`admin/announcements.html`、`admin/links.html`），**前端未改**，
       不需要重新构建 `vue-frontend-dist.zip`；无 nginx 改动、无新增环境变量、无迁移；
     - 整套覆盖后端即可（同 v4.3.0：`api/mobile.py` 必须与其他文件一起覆盖，别手工挑文件）；
     - ⚠️ **两处后台行为变了**，升级后如果发现「和以前不一样」，是有意的：
       ① 友链**新增开始查重**（同一 URL 第二次会被拒，提示已存在哪条）；
       ② 公告 `level` **开始归一**（非 info/warning/success 的值落 `info`，空内容直接拒）。
     - 网页端新增：公告「✏️ 编辑」行、友链「✏️ 编辑」行、友链 ↑↓ 排序（点一下即保存，
       顺序按当前页面行序整单提交）。原有「设置 RSS」按钮被收进编辑行，旧路由
       `/admin/link/<id>/rss` 仍在（改走同一 core），老书签不会 404。
     - 移动端新增 36 个 `/api/mobile/*` 端点，**App 需要配套升级才能用到**；
       旧版 App 打新版服务端不受影响（只加不改既有字段）。
   - **v4.3.0（移动端管理接口 `/api/mobile/*`）**：
     - 只动后端 + 后台模板，**前端未改**，不需要重新构建 `vue-frontend-dist.zip`；
     - **必须整套覆盖后端**：`api/__init__.py` 现在会导入 `api/mobile.py`，手工只拷部分文件
       （漏了它）会让应用启动即 `ImportError`，表现是「升级后站点完全打不开」；
       走 `update.sh` / `package.py` 的正常流程不会踩到（整目录打包）。
     - 不需要任何 nginx 改动：新接口都在既有 `/api/` 前缀下，反代规则不变。
   - **前端**：v4.1.0 改过 `vue-frontend/src/App.vue`（工具箱下拉），从 v4.0.0 升上来的必须连同
     新版 `vue-frontend-dist.zip` 一起覆盖，否则导航栏入口不出现（`package.py` 打的是构建产物，不是 src）；
     **v4.2.0 未改前端源码**，只覆盖后端也有全部新功能（新功能全在后台页面）。
   - **外部入口（v4.1.0 起支持多条）**：
     - 配置位置已改到后台**独立的「🧰 外部入口」页面**（不再在「站点设置」里），
       支持新增/编辑/删除/排序/启停，上限 12 条；
     - v4.0.0 配过的那个入口会**自动迁移**成列表里的第一条，不需要手工补；
     - 前台统一收进导航栏的「🧰 工具箱 ▾」下拉（不再平铺），地址只接受 http/https。
   - **访客数据与 IP 拉黑（v4.2.0 新增）**：
     - 「📈 访问统计」页顶部新增**九档区间切换**（今天 / 昨天 / 近7天 … 近2年）；
       侧边栏新增「👣 访客日志」页（分页 + 筛选，每次访问的 IP / 属地 / 路径 / 来源）；
     - 访客日志页可按 IP **拉黑 / 解封**（仅超管，写操作日志），被拉黑 IP 访问前台页面返回 429；
     - ⚠️ **手动拉黑独立于「反爬限流」开关**：旧版的封禁检查整体挂在默认关闭的开关后面，
       等于「拉了黑却没生效」，v4.2.0 已修 —— 现在开关关着也照拦，自动限流仍受开关控制。
   - 不想要任何入口：去「🧰 外部入口」逐条停用或删除即可，不用改配置文件。
2. **先确认真实运行目录**（避免解压到错误路径）：
   - 宝塔「网站 → Python项目」→ 点该项目 → 看「项目路径」；
   - 或终端执行 `ls -la /www/wwwroot/*/data/blog.db`，数据库在哪，项目就在哪。
3. **覆盖后端**：上传新版 `myblog-backend.zip` → 解压到上述真实目录。
   - ⚠️ zip 内自带一层 `myblog/`，解压后应合并进运行目录，**避免出现 `myblog/myblog/` 嵌套**；
   - 确认 `data/` 目录和 `blog.db` 还在（没删目录就一定在）。
4. **⚠️ 应用数据库迁移（v3.24.0 起为必做步骤）**：覆盖后端之后、重启之前，在站点目录执行一次：
   ```bash
   cd /www/wwwroot/myblog
   BLOG_MIGRATE_ONLY=1 FLASK_APP=app:create_app /path/to/venv/bin/python -m flask db upgrade
   ```
   - **为什么必须做**：v3.24.0 之前，项目所有表结构变更都靠启动自愈（9 个 `_migrate_*`）完成，Alembic 只被 `stamp` 过、从未真正 upgrade。v3.24.0 起这些自愈函数已退役，改由 Alembic 迁移承担 —— 不跑这一步，迁移脚本里新增的索引/列**不会**落到生产。
   - **为什么用 `BLOG_MIGRATE_ONLY=1`**：让 `create_app()` 跳过建表/超管兜底/设置播种/FTS/插件加载等启动副作用，只保留 app + db + Migrate。**因此不需要 `SECRET_KEY` / `ADMIN_PASSWORD`**，也避免了用假管理员密码误建超管的风险。
   - **必须以站点运行用户执行**（宝塔通常是 `www`）：否则 `blog.db` / `-wal` 会被改成 root 属主，之后 www 写不进去。
   - 用一键更新脚本（`update.sh`）时**无需手动做**——脚本已在「覆盖代码 → 应用迁移 → 重启」中自动包含该步骤；迁移失败会**中止且不重启**（服务继续跑旧代码），按脚本输出修复后重跑即可。
5. **重启后端（关键）**：宝塔「网站 → Python项目」→ 该项目 → **先点「停止」，再点「启动」**。
   - ⚠️ 只点「重启」可能只是重载配置，gunicorn 旧进程没退出，页面还是旧版；
   - 可用 `ps -ef | grep gunicorn` 看进程启动时间，确认是新进程；
   - 若需核对迁移基线：先执行 `flask db current`，再按上方第 4 步的分支处理（空版本 / 旧基线都直接 `flask db upgrade`）。**绝对不要 `flask db stamp head`** —— 它会把版本号直接写成当前 head，跳过待执行的列/索引变更，形成「版本号已升级、表结构没变」的假升级。当前 head 以 `flask db heads` 为准（v7.5.0 起为 **`f3b8d1c6a2e4`**；v7.4.0 为 `e7a4c9d2b8f1`；v5.1.0~v7.3.x 为 `a1c9e4f72b38`；v5.0.0 为 `f3b7d2a91c58`；v4.9.0~v4.13.1 为 `d9f1a4c7b2e8`）。
6. **覆盖前端**：上传新版 `vue-frontend-dist.zip` 到 `/www/wwwroot/vue-frontend/` → 解压覆盖 `index.html` + `assets/`（**无需重启后端**）。
7. **验证**：浏览器**无痕窗口**打开（避免缓存）：
   - 后台左下角显示 `vX.Y.Z`，与 [GitHub Releases](https://github.com/Llhhy1/llhhy-blog/releases) 最新标签一致 → 后端升级成功；
   - 前台侧边栏出现「📬 邮件订阅」→ 前端升级成功。
8. **环境变量**：只覆盖文件 + 重启，环境变量原样保留，无需重填；**若误删 Python 项目重建，必须重填 `SECRET_KEY` / `ADMIN_PASSWORD`**（缺失拒绝启动）。改 `SECRET_KEY` 会让已登录用户需要重新登录，属正常现象。

> ⚠️ **服务器上的 `update.sh` / `deploy.sh` 也务必与最新 Release 同版**：脚本经历过「假成功不覆盖 / 校验误报 / 无法自动重启」多轮加固，升级前先从最新 Release 覆盖一次脚本，再跑一键更新。

> **FTS 索引重建（v4.7.3 起可选自动化）**：升级后仍建议跑一次 `tools/rebuild_fts.py`（隐私/回收站的历史正文不会因为改了写入闸门而自动消失）。一键更新可用显式开关在**迁移成功且服务重启后**执行：
> ```bash
> BLOG_REBUILD_FTS=1 bash update.sh
> ```
> 重建失败只告警、不回滚站点（搜索可能暂时不含新索引），可稍后手动重跑。不设该变量时 `update.sh` 行为与旧版完全一致。

> **v3.25.16（4.0 前全量安全审计修复 · 审计轮 R114+R115）升级要点**（R114~R120 已归档至 `docs/archive/SECURITY_AUDIT_r111-r120.md`）：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增依赖、无新增**必填**环境变量。
>   纯后端改动，**前端产物无变化**。
> - 修的是**当前线上正在生效**的缺陷：友链 RSS 聚合的 **SSRF**（CWE-918，触发入口
>   `/api/feed/circle` 是**匿名**的）与条目 **`javascript:` 存储型 XSS**（CWE-79）；
>   **SMTP 授权码明文落库**（CWE-312）；OG 封面**路径穿越**（CWE-22，可逃逸到文件系统根）；
>   评论**无长度上限导致的通知扇出 DoS**（CWE-400）。
> - ⚠️ **升级后必做一步**：新写入的 SMTP 密码已是密文，**存量明文仍在库里**，用新增的
>   幂等脚本转一次（已是 `bkenc$` 会跳过，可重复跑；加密后立刻回读比对，不一致即放弃写入）：
>   ```bash
>   cd /www/wwwroot/myblog
>   set -a; . /www/server/python_project/vhost/env/myblog.env; set +a
>   FLASK_APP=app:create_app /www/server/pyporject_evn/blog_env/bin/python tools/migrate_mail_password.py
>   ```
>   ⚠️ **v3.25.16 的包里不含该脚本**（当时 `package.py` 只白名单了 `rebuild_fts.py`，
>   已于 `package.py` 修正，**v3.25.17 起随包分发**）。v3.25.16 升级时若要跑迁移，
>   请从仓库 `tools/migrate_mail_password.py` 手动上传到站点 `tools/` 再执行。
>   **另注**：明文曾存在于历史备份文件里，请按需清理过期本地备份或**轮换 SMTP 授权码**。
> - 附带修复：`/mcp-write` 此前**未列入 CSRF 豁免名单** → 持有合法 Bearer 的 MCP 客户端
>   POST 会被全局 CSRF 拦成 **403**，等于该端点不可用；现已豁免（与 `/mcp` 同理：
>   自带 Bearer 鉴权、非会话）。若你的 MCP 客户端此前一直在报 403，升级后即恢复。
> - 全量报告：`docs/audit/2026-10-07-full-audit-report.md`。

> **v7.10.0 升级要点（系列篇号 + 随机漫游 + 后台抽屉菜单排版）**：**前端有改动 → 必须重建前端**（新增 `RandomView.vue` 与 `/random` 路由、抽屉 / 「更多」入口、`PostView` 系列篇号；入口 hash 变为 `index-BSrd9x57.js` / `index-CiKuoJrP.css`，新增 `RandomView` chunk）。① 后端新增 1 条公开只读接口 `GET /api/random`（走 `visible_posts_query()`、限流 60/min、`Cache-Control: no-store`）；`GET /api/post/<slug>` 的 `series` 新增 `index` / `total`；② **无迁移**（head 仍 `a9c4e7b1d2f3`，表数 45）、**无新依赖**、`gunicorn_conf.py` / `update.sh` 未动；③ 后台抽屉：`admin-ui.css` 菜单 15px / `min-height: 44px` / 抽屉宽 300px（`admin_css_v` 随 `APP_VERSION` 7.10.0 失效旧缓存）；④ 核验：`/api/health` 为 7.10.0；`curl -sI https://<域名>/api/random` 含 `Cache-Control: no-store`，GET 返回 `{"slug","title"}`、POST 不是 200（无 CSRF 令牌 403，带令牌 405）；前台抽屉 / 「更多」可见「🎲 随机漫游」，点击落到 `/post/<slug>`；带系列文章的文章页显示「第 N / M 篇」；手机 390px 后台抽屉菜单项高度 ≥44px、字号 15px、亮/暗正常。
>
> **v7.9.0 升级要点（footer_html 白名单清洗 + 文章更新标记 + 统计与年报合并 + 公开统计脱敏）**：**前后端都改了 → 必须重建前端**（删 `AnnualView.vue`、`StatsView.vue` 吸收年度回顾全部区块、`PostView.vue` 增「更新于」、`router.js` 的 `/annual` 改重定向 `/stats`；入口 hash 变为 `index-BoICWa8u.js` / `index-B6RVo3fg.css`，`StatsView`/`PostView` chunk 变化）。① **有迁移**：`post` 表新增 `update_note` 列（String(300)）并把存量 `updated_at` 重置回 `created_at`，Alembic head 变为 `a9c4e7b1d2f3`（表数仍 45；`update.sh` 第 ⑤b 步会自动 `flask db upgrade`，手动核验 `alembic_version` 应为 `a9c4e7b1d2f3`）；② 公开统计脱敏：`/api/stats/dashboard` 不再下发订阅数/待审评论/订阅环比，`/api/stats/summary` 改公开字段白名单，公开属地收敛到省级/国家（dashboard/summary/annual/geo），热搜词过滤手机号/邮箱/URL，来源只回 origin；③ `footer_html` 改为 bleach 白名单清洗（保留 `<script>`，剥离 `on*`/`javascript:`/白名单外标签/危险样式），后台保存、`/api/site`、SSR 三处生效；④ **无新依赖、无新路由、`gunicorn_conf.py` 未动**；⑤ 核验：`/api/health` 7.9.0；前台 `/stats` 出现年度回顾完整区块（访客地图/地域榜/成就徽章）、`/annual` 自动跳到 `/stats`、统计页无「订阅/未读评论」卡片；文章编辑页有「更新说明」输入框，改动正文保存后文章页出现「🔄 更新于 YYYY-MM-DD」；`curl -s https://<域名>/api/stats/dashboard | grep -c subs_` 应为 0。 ⑥ 后台视觉重做：新增 `myblog/static/admin-ui.css`（`base.html` 在 `admin.css`/`admin-pages.css` 之后加载）、仪表盘模板重写；纯 CSS/模板变更，无迁移变化、无新路由；核验后台 `/admin/` 手机 390px 无胶囊按钮、无横向溢出，亮/暗两套正常。

> **v7.8.0 升级要点（严格 CSP：script-src 去 unsafe-inline，改 self+nonce）**：**前后端都改了 → 必须重建前端**（`vue-frontend/index.html` 改引 `/boot-theme.js`，入口 hash 仍 `index-BtxkH4EW.js` / `index-Bvd9DiDF.css`，dist 根新增 `boot-theme.js`）。① 后端新增 17 个静态脚本（`static/admin-*.js` ×16 + `static/boot-theme.js`）与 42 个模板改动；`security.py` / `app.py` 改 CSP 与 nonce；② **⚠️ 严格 CSP 生效后**：任何未带 nonce 的内联脚本都会被浏览器拦截——排查后台白屏/按钮无反应先看控制台 CSP 报错；③ `footer_html` 自定义页脚里的 `<script>` 已由 `csp_nonce_scripts` 过滤器自动补 nonce（SSR 页有效；SPA 页无 CSP 头不受影响）；④ **无迁移（head 仍 `f3b8d1c6a2e4`、45 表）、无新依赖、`gunicorn_conf.py` 未动**；⑤ 核验：`/api/health` 7.8.0；`curl -sI https://<域名>/api/health | grep -i content-security-policy` 应含 `script-src 'self' 'nonce-` 且**无** `unsafe-inline`（仅 style-src 保留）；后台各页无 CSP 报错、删除按钮仍弹确认框、主题中心/文章编辑/相册编辑/媒体库/SEO 页交互正常。\n\n> **v7.7.2 升级要点（后台去框线补漏 + CSP 观察期开关）**：**仅后端模板/静态 CSS 改动，前端构建产物不变**；随 `update.sh` 覆盖即可。① `admin.css` 末尾新增两段收口（`.admin-main table` 等特异性覆盖 + 输入框填充式）；`admin/base.html` 手机端表格行改阴影无描边；`admin/settings.html` slug 预览改 `/admin/api/slug-preview`；② `CSP_REPORT_ONLY`（默认 false）为 S-2 观察期开关，**线上默认不下发 Report-Only 头**；③ **无迁移（head 仍 `f3b8d1c6a2e4`、45 表）、无新依赖、`gunicorn_conf.py` 未动**；④ 核验：`/api/health` 7.7.2；`curl -sI https://<域名>/api/health | grep -i content-security-policy-report-only` 应为空；后台用户/评论页卡片无描边（阴影分层）；设置页 slug 预览请求为 200。\n\n> **v7.7.1 升级要点（梦屿卡片去框线修复）**：**仅前端 `global.css` + 版本号**，重建后端随包（后端无逻辑改动）。上线核验：`/api/health` 7.7.1；真实浏览器梦屿首页 `.post-card` 的 computed `borderTopColor` 为 `rgba(0, 0, 0, 0)`（透明）且保留阴影；无迁移/无新依赖。

> **v7.7.0 升级要点（去框线 + 响应式修正 + 安全加固）**：**前后端都改了 → 必须重建前端**。① 前端：`HomeView/DocsView/AlbumView/PostView/App.vue` 与 `global.css`/`look.css`/`tokens.css` 改动，重建后入口变为 `index-BAKeZvYI.js` / `index-MVXEZO1G.css`；② 后端：`admin/media.py`（5 个上传路由改 `@admin_required`）、`api/site.py` + `admin/friends.py`（友链出站校验）、`admin/settings.py`（自定义 CSS 过滤）、`app.py`/`diagnostics.py`（限流体检+告警）、`security.py`（Permissions-Policy）、`og_image.py`、`assets/fonts/wqy-microhei.ttc` 新路径、`migrate_visit_log_*.py`；③ **⚠️ 字体搬家**：`update.sh` 不删旧文件，线上 `/www/wwwroot/myblog/static/fonts/wqy-microhei.ttc` 仍在（从此不可通过 URL 下载需手工 `rm` 旧文件，或由 Nginx 挡住）；新路径 `assets/fonts/` 随包生效；④ **无迁移（head 仍 `f3b8d1c6a2e4`、表数 45）、无新依赖、`gunicorn_conf.py` 未动**；⑤ 核验：`/api/health` 7.7.0；`curl -I https://<域名>/static/fonts/wqy-microhei.ttc` 404；`curl -sI https://<域名>/ | grep -i permissions-policy`；未登录 `POST /admin/upload` 仍 403/302 且普通作者不行；`/admin/upload` 仅管理员；`/api/health` 等正常；首页/文章页明暗主题无白线、手机端无横向溢出。

> **v7.6.1 升级要点（梦屿首页名片头像跟随站点头像）**：**纯前端改动 → 必须重建前端**（`HomeView.vue` 梦屿名片 `.dream-avatar` 在 `site_logo` 有值时显示头像图片、无值时仍首字；`global.css` 末尾新增 v7.6.1 段；入口 chunk hash 已变为 `index-_0EOrlp1.js` / `index-BGj9UYjf.css`，`HomeView` 为 `HomeView-6_CaohZr.js`）。后端仅 `config.py` 版本号变化，随 `update.sh` 覆盖；**无新依赖、无迁移（head 仍 `f3b8d1c6a2e4`、表数 45）、`gunicorn_conf.py` 未动**。上线核验：`/api/health` 7.6.1；前端入口 hash 为新值；已设头像时首页梦屿名片圆形头像为图片（不再是站名首字）、清除头像后回到首字。

> **v7.6.0 升级要点（主题中心重做：站点形象 + 换主题 + 高级设置折叠）**：**前后端都改了 → 前端必须重建**。① 前端：`cd vue-frontend && npm ci && npm run build` 后重新打包（`App.vue` 顶栏/抽屉在设置头像后渲染 `<img class="logo-img">`、`global.css` 末尾新增 v7.6.0 段；入口 chunk hash 已变 `index-BE6jZSlV.js`）；② 后端：`themes.py`（`safe_logo_url`）、`admin/theme_center.py`（新路由 `/admin/theme-center/profile` + 当前主题中文名）、`api/site.py`（`site_logo`）与重写后的 `templates/admin/theme_center.html`，随 `update.sh` 自动覆盖；③ **无新依赖、无迁移（head 仍 `f3b8d1c6a2e4`、表数 45）、`gunicorn_conf.py` 未动**；④ 上线核验：`/api/health` 7.6.0；`GET /api/site` 带 `site_logo`（默认空串）；`/admin/theme-center` 可见「① 站点形象 / ② 换主题 / ③ 高级设置（折叠）」；上传头像 → 保存 → 前台顶栏出现圆形头像；未登录 `POST /admin/theme-center/profile` 403。

> **v7.5.0 升级要点（移除微动态兼容层：7 条接口 + 后台页 + 两张空表）**：**仅后端改动 + 删 2 张空表 → 前端包无需重建（仍随 Release 分发），必须跑迁移**。① 后端：删 `myblog/admin/moments.py`、`templates/admin/moments.html`、`moment_edit.html`，改 `api/social.py` / `api/mobile.py` / `api/common.py` / `models.py` / `admin/__init__.py` / `config.py`，新增 `myblog/migrations/versions/f3b8d1c6a2e4_drop_moment_tables.py`，随 `update.sh` 自动覆盖；② **数据库**：`update.sh` 自动执行 `flask db upgrade`（head `e7a4c9d2b8f1` → `f3b8d1c6a2e4`：drop 空表 `moment_comment`、`moment`；表数 47 → 45，不改既有表）；③ **⚠️ `update.sh` 用 rsync/cp 覆盖、不删除线上多余文件** —— 本版删掉的 `admin/moments.py`、`templates/admin/moments.html`、`templates/admin/moment_edit.html` 升级后需手工 `rm`（v7.5.0 上线时已执行）；④ **无新依赖、`gunicorn_conf.py` 未动、前端源码未改**；⑤ 上线核验：`/api/health` 7.5.0、`alembic_version=f3b8d1c6a2e4`、`sqlite_master` 无 `moment%` 表、`GET /api/moments` 404、`GET /api/feed/circle` 200（200/正常 JSON）、`/admin/moments` 不再存在。

> **v7.4.0 升级要点（主动互动闭环：回复通知 / 点赞与表情去重 / 收藏稍后读 / 分享积分 / 读者榜 / 留言匿名）**：**前后端都改了 + 新增 1 张表 → 前端必须重建、必须跑迁移**。① 前端：`cd vue-frontend && npm ci && npm run build` 后重新打包（新增 `FavoritesView` / `LeaderboardView` chunk，`PostView` / `PostCard` / `CommentForm` / `SharePanel` / `GuestbookView` / 入口 chunk hash 已变，`global.css` 末尾新增 v7.4.0 段）；② 后端：新增 `myblog/reader_actions.py`、`myblog/migrations/versions/e7a4c9d2b8f1_reader_action.py`，修改 `models.py` / `gamify.py` / `utils/web.py` / `api/posts.py` / `api/reactions.py` / `admin/comments.py` / `config.py`，随 `update.sh` 自动覆盖；③ **数据库**：`update.sh` 会自动执行 `flask db upgrade`（head `b7c2e91a4d63` → `e7a4c9d2b8f1`，新表 `reader_action`，不改既有表；表数 46 → 47）；手工迁移：`BLOG_MIGRATE_ONLY=1 flask db upgrade`；**无新依赖、`gunicorn_conf.py` 未动**；④ 上线核验：`/api/health` 版本 7.4.0、`alembic_version=e7a4c9d2b8f1`、`GET /api/favorites` 200、`/leaderboard`、`/favorites` 页面可开；文章页：点赞第二次不再 +1、收藏按钮点亮并在 `/favorites` 出现、分享后积分 +3（同篇同日只加一次）。

> **v7.3.1 升级要点（目录瘦身：只列 h2 + 限高内部滚动）**：**仅前端改动 → 前端必须重建**。① 前端：`cd vue-frontend && npm ci && npm run build` 后重新打包（`PostView` 与入口 chunk hash 已变，`global.css` 追加 v7.3.1 段）；② 后端：仅 `myblog/config.py` 版本号，随 `update.sh` 自动覆盖；**无新依赖、无迁移、无表结构变化、`gunicorn_conf.py` 未动**；③ 上线核验：文章页目录从 34 项（h2+h3）变为只列 h2（`post-16` 为 16 项），整块高度 ≤ 260px 且内部可滚动；目录仍随滚动高亮当前章（滚动中段目录已滚出页面，这一点本版没改）。

> **v7.3.0 升级要点（打磨版：文章页 TOC 滚动联动 + 正文图片尺寸占位）**：**前后端都改了 → 前端必须重建**。① 前端：`cd vue-frontend && npm ci && npm run build` 后重新打包（`PostView` 与入口 chunk hash 已变，`global.css` 末尾新增 v7.3.0 样式段）；② 后端：`myblog/utils/render.py`（`_fill_img_size` 按 `MediaAsset` 宽高补 `width/height`，`_RENDER_VERSION` 5→6）与 `myblog/config.py` 版本号，随 `update.sh` 自动覆盖；**无新依赖、无迁移、无表结构变化、`gunicorn_conf.py` 未动**；③ 上线核验：文章页滚到中段后当前章节在目录里呈「左侧色条 + 加粗 + 主题强调色」，点击目录跳转后标题不再被 58px 吸顶头像 `/docs` 页那样遮挡；正文站内图片的 `<img>` 带 `width`/`height`（首次访问会触发一次重渲染并写回 `content_html` 缓存，属预期）。

> **v7.2.0 升级要点（读者在场感 + 微动态轻撤）**：**前后端都改了 → 前端必须重建**。① 前端：`cd vue-frontend && npm ci && npm run build` 后重新打包（新增 `ResumeBar` chunk，`PostCard`/`PostView`/`HomeView`/`SquareView`/入口 hash 已变）；② 后端：`myblog/api/site.py`（`/api/site` 增加 `reader_alive`）、`myblog/admin/settings.py`、`myblog/templates/admin/settings.html`（新增「读者在场感」下拉）、`myblog/templates/admin/base.html`（移除微动态菜单），随 `update.sh` 自动覆盖；**无新依赖、无迁移、无表结构变化、`gunicorn_conf.py` 未动**；③ 上线核验：后台「站点设置」出现「读者在场感」下拉（off/hint/full，默认 hint）；首页/分类/标签/系列读过文章后顶部出现「继续读《…》」；首页/列表卡片停留约 20 秒出现「点开读全文」；文章读到底且停留足够后文末出现「读完啦」；`/square` 只剩博客圈 RSS 聚合、导航叫「博客圈」、后台侧栏无「微动态」；把开关设为 off 后三处入口全部消失。

> **v7.1.0 升级要点（新主题「梦屿」：宽幅原创动漫卷首 + 天蓝白卡三栏）**：**前后端都改了 → 前端必须重建**。① 前端：`cd vue-frontend && npm ci && npm run build` 后重新打包（新增 `assets/mengyu-banner-*.webp`，`HomeView`/`PostCard`/入口 chunk hash 已变）；② 后端：新增 `myblog/theme_packs/mengyu.json`，修改 `myblog/theme_bundles.py`（`LAYOUT_MODES` 加 `dream`）与 `myblog/templates/admin/theme_center.html`（布局下拉加「梦屿」），随 `update.sh` 自动覆盖；**无新依赖、无迁移、无表结构变化、`gunicorn_conf.py` 未动**；③ 上线核验：后台「主题中心」可见并应用「梦屿」，首页出现全宽原创插画横幅 + 左名片/中文章流/右搜索·最新·热门·标签三栏；无封面文章显示渐变「梦境封面」；暗色与 ≤1280/≤820 折叠正常；未启用壁纸时使用随包的原创横幅图。

> **v6.5.0 升级要点（生态页实时化 + 后台生态管理）**：**前后端都改了 → 前端必须重建**。① 前端：`cd vue-frontend && npm ci && npm run build` 后重新打包（`EcosystemView` chunk 与入口 hash 已变）；② 后端：`myblog/ecosystem.py`、`myblog/api/ecosystem.py`、新增 `myblog/admin/ecosystem.py` + 模板 `admin/ecosystem.html` + `admin-pages.css` / `base.html` / `settings.html`，随 `update.sh` 自动覆盖；**无新依赖、无迁移、无表结构变化、`gunicorn_conf.py` 未动**；③ 上线核验：`GET /api/ecosystem/stats` 返回含 `online` / `listed` / `online_hours`（2）/ `updated_at`，`total` 只算在线且未隐藏站点；前台 `/ecosystem` 三张卡 + 刷新按钮 + 每 60 秒自动刷新；后台侧栏出现「🌐 生态管理」，可逐条「验证」（请求站点 `/api/health`，仅公网、6 秒超时）、隐藏/恢复、删除，并可「立即清理离线站点（超过 2 小时）」；清理阈值由 24h 改为 3h（调度仍每小时）。

> **v6.4.0 升级要点（文档页重做 + 结构化 `/api/docs`）**：**前后端都改了 → 前端必须重建**。① 前端：`cd vue-frontend && npm ci && npm run build` 后重新打包（主包产物 hash 已变）；② 后端：新增 `myblog/docs_spec.py` 并修改 `myblog/api/system.py`，随 `update.sh` 自动覆盖，无新依赖、无迁移、无表结构变化、`gunicorn_conf.py` 未动；③ 上线核验：打开 `/docs` 看到三栏布局与左侧 25 个模块目录，`Ctrl/⌘+K` 可搜索，接口深链如 `/docs?p=get-api-auth-me` 可直接打开，手机端左上角可拉开目录抽屉；`GET /api/docs` 返回结构化 JSON（含 `guides` / `modules` / `counts`）且响应头 `Cache-Control: no-store`；改一行 `API.md` 后刷新页面内容立即更新。

> **v6.3.0 升级要点（AI 稳定化）**：**纯后端改动（`api/ai.py` + `admin/ai_summary.py` + 2 个后台模板），随 `update.sh` 自动更新；无新依赖、无迁移、无表结构变化、无 Vue 改动 → 前端无需重建**。上线核验：① 后台「AI 摘要」页顶部出现「上次成功 / 上次失败（原因）」；② 点单篇生成或批量生成后立即返回并显示「后台进行中」，不再卡请求；③ 故意填错 Key 时提示可读原因（如 模型鉴权失败 HTTP 401）且旧摘要不被覆盖；④ 超时缩短为 30s、瞬时故障（429/5xx/网络）自动重试 1 次。

> **v6.2.0 升级要点（后台极简写作页 /admin/write）**：**后端有改动（后台模板 + admin.css + admin 新模块），随 `update.sh` 自动更新；无新依赖，前端（Vue）无改动、无需重建**。上线核验：后台侧栏与仪表盘出现「⚡ 随手写」入口 → 只写正文点发布（或 Ctrl/⌘+Enter）→ 自动取首行当标题、生成摘要、默认发布，页面留在 `/admin/write` 并提示继续写；展开「更多设置」确认 17 个字段都在。**无接口 / 迁移 / 表结构 / CSP 变化。**

> **v6.1.0 升级要点（表单语义 + 焦点可见）**：**前端有改动 → 必须重建；后端仅 `myblog/static/admin.css` 与两个 SSR 无关，`update.sh` 自动更新，无 `pip install`**。① 前端：`cd vue-frontend && npm ci && npm run build` → 打包覆盖（主包 178.71 kB，与 v6.0.0 同体积）。② 上线核验：登录/注册页用浏览器密码管理器能自动填充用户名与密码（`autocomplete` 生效）、后台 Markdown 编辑区用 Tab 进入时有明显焦点环。**无接口 / 迁移 / 表结构 / 依赖变化；无表结构、无 CSP 变化。**

> **v6.0.0 升级要点（暗色×主题对比度 + 表单无障碍）**：**前端有改动 → 必须重建；后端只有 SSR 模板改动，随 `update.sh` 自动更新，无需 `pip install`（无新依赖）**。① 前端：`cd vue-frontend && npm ci && npm run build` → 打包覆盖（主包 176.31 → 178.71 kB）。② 后端：同步 `myblog/templates/base.html` 与 `myblog/templates/admin/base.html`（accent 注入改 `html:not([data-theme=dark]):root`，theme_css 拆独立规则），随 `update.sh` 自动完成。③ 上线核验：后台登录页在**暗色模式**下链接/按钮可读（对比度修复）、章回主题 + 暗色顶栏可见、登录/注册/评论页输入框有可访问名（Tab 可聚焦并有标签）、验证码可键盘刷新。**无接口 / 迁移 / 表结构 / 依赖变化，gunicorn_conf.py 未动。** ⚠️ 旧 `_vite_build30` 产物不可复用（chunk hash 全变）；CSP 本版去掉 `unsafe-eval`、保留 `unsafe-inline`（`footer_html` 自定义脚本照常工作）；无需改 Nginx。

> **v5.14.0 升级要点（SSE 实时推送 + v5.13.0 依赖升级；从 v5.12.0 直升的只看这一条）**：**前后端都改了，`gunicorn_conf.py` 也变了 —— ⓪①② 必须按顺序做，③ 随 `update.sh` 自动完成，④⑤ 是上线后核验。**
> ⓪ **先备份**：`tar czf /root/pre-v5140-$(date +%F).tgz -C /www/wwwroot myblog vue-frontend`；另存现役 `/www/wwwroot/myblog/gunicorn_conf.py`（v5.12.0 版 sha256 前缀 `a1dc0b14`），回滚要用。
> ① **先同步 `gunicorn_conf.py`（必须在 update.sh 之前）**：该文件在仓库根目录，**不在 `myblog-backend.zip` 里**（`package.py` 只收 `myblog/`），一键更新送不到线上；而 `update.sh` 会用服务器上的**现役**配置重启 gunicorn —— 顺序反了就还是 `threads = 2`，上线后每进程 2 条 SSE 就能把该进程的线程占满。做法：从 tag `v5.14.0` 取 raw 文件覆盖到 `/www/wwwroot/myblog/gunicorn_conf.py`，核对 `sha256sum` 前缀为 `ab15a290`，并 `python -c "import ast; ast.parse(open('/www/wwwroot/myblog/gunicorn_conf.py').read())"`。
> ② 跑 `update.sh`：它会 `pip install -r requirements.txt`（gunicorn 22.0.0 → 27.0.1、markdown 3.11.2 → 3.11.3）并「停 → 起」gunicorn；新配置为 `workers=4 / threads=8 / gthread / timeout=120 / graceful_timeout=10`。
> ③ 前端随 zip 覆盖（`update.sh` 覆盖前端那一步自动完成；构建机须先 `npm ci && npm run build`，Node ≥ 22.12）。
> ④ 核验：`pip show gunicorn` 为 27.0.1；`grep 'Using worker' gunicorn_error.log | tail -1` 为 gthread（**不要用 `grep -m1`**，它会取到几个月前的历史启动记录）；`gunicorn_conf.py` 中 `threads = 8`；后台左下角 v5.14.0；首页、任一文章页、后台登录正常。**线程数判据**：gthread 线程池按需增长，**空闲时每 worker 只有 2~3 个 OS 线程属正常**（2026-11-29 上线实测），8 条并发 SSE 时会增长（实测 3/3/6/5）；不要按「每 worker ≥ 9」这类固定数值判故障，真正判据是 `threads = 8` 配置 + `Using worker: gthread` + 并发时线程增长 + SSE 首帧 `event: ready`。
> ⑤ **公网 SSE 实测**（本站前置 EdgeOne，`X-Accel-Buffering: no` 只对 Nginx 生效）：`curl -sN -D - --max-time 8 https://你的域名/api/realtime/stream` 应为 `200`、`content-type: text/event-stream`、**无 `content-encoding`**，2 秒内出现 `event: ready`，之后每 15 秒一帧 `event: hb`；浏览器 Network 里有一条 pending 的 `realtime/stream`，且 65 秒内不再出现 `/api/stats/online` 轮询。若 CDN 缓冲或断流，前端会在 3 次失败内退回轮询（在线数与通知仍会更新），不白屏、不报错。
> **无迁移、无表结构变化、`update.sh` 未动、Nginx 无需改动。新增 1 条接口（`GET /api/realtime/stream`，176 → 177）。**
> ⚠️ 停机：gunicorn 27 的 gthread 收到 TERM 后会等在途连接（SSE 算在途）满 `graceful_timeout`（现为 10 秒）才退出；客户端会自动重连。
> ⚠️ 应急开关：在环境文件（`/www/server/python_project/vhost/env/myblog.env`）加 `SSE_ENABLED=false` 后重启；前端在 3 次失败内自动改为全程轮询，**已打开的页面也生效**（合并前评审修复前对已打开页面无效）。
> ⚠️ 回滚（本版无迁移，回滚干净）：① 解包第 ⓪ 步的备份，覆盖 `myblog/` 与 `vue-frontend/`（先把当前的 `data/` 留着）；② `pip install gunicorn==22.0.0 markdown==3.11.2`；③ 放回另存的旧 `gunicorn_conf.py`（核对前缀 `a1dc0b14`）；④ 用与 `update.sh` 相同的命令行重启 gunicorn；⑤ 核验后台版本为 v5.12.0、`/api/realtime/stream` 返回 404。
> 要点：调大 `SSE_MAX_CONNECTIONS` 必须同步调大 `threads`（同一份线程预算的两半）；每进程限 4 条（4 worker = 16 条），超出回 `503 {fallback:"polling"}` 且前端自动降级 —— **不要把这个 503 当故障**。升级后检查：用另一个账号回复某人，被回复者页面约 2 秒内收到通知；后台新来一条留言，侧栏「留言墙」角标无需刷新即变；页脚在线数每 20 秒更新。

> **v5.13.0 升级要点（依赖升级：gunicorn 22→27 / Vite 6→8 / Vue Router 4→5）**：**本版有运行时依赖变化，与以往只改代码的版本不同，两步都要做**。① 后端：`pip install -r myblog/requirements.txt`（gunicorn 22.0.0→27.0.1、markdown 3.11.2→3.11.3）→ **重启 gunicorn**；`gunicorn_conf.py` 用到的键在 gunicorn 27 中全部有效（但 v5.14.0 改了这份文件，见上一条）。② 前端：`cd vue-frontend && npm ci && npm run build`（vue 3.5.46 / vue-router 5.5.1 / dompurify 3.5.0 / vite 8.3.8 / plugin-vue 6.0.11）→ 打包覆盖。**构建机 Node 必须 ≥ 22.12**（Vite 8 硬下限），低版本会直接构建失败。**无接口 / 迁移 / 表结构变化，`update.sh` 未动。** ⚠️ 两个坑：① Rolldown 打包器换了 → chunk 名与 hash 全变，**旧 `_vite_build*` 产物不能再用**；② gunicorn 23+ 解析更严（拒绝空 URI、头部含 CR/LF/NUL 直接 400），若 Nginx 侧有非常规重写产生空 URI，升级后才会暴露。升级后请检查：首页正常出图、`/api/posts` 正常返回、后台可登录、任意文章页代码块高亮正常（markdown 3.11.3）。

> **v5.12.0 升级要点（章回纸墨精修 + 手机端排印 + 导航不迷路）**：**前端改了 → 必须先 `vite build` 再打包，两个包都要覆盖**（后端仅 `myblog/config.py` 版本号与文档）。**无接口 / 迁移 / 依赖 / 表结构变化，`update.sh` 未动。** 升级后请检查：① 首页卷首站名不再发闷（字重 400 而非合成假粗体 800），纸色底 + 墨字 + 1px 朱砂细线；② 其他主题（如 classic）壁纸/白字/粗线不受影响（按 `data-layout` 分流）；③ 手机端朱砂印章为横排独立行，不压标题；④ 归档等页面出现面包屑「首页 / 归档」，当前栏目有可见下划线；⑤ 移动端抽屉打开后焦点在关闭按钮，Esc 可关、焦点回到汉堡按钮。Nginx 无需改动。

> **v5.11.2 升级要点（PWA 整套移除 + 交互可达性）**：**前端改了 → 必须先 `vite build` 再打包，两个包都要覆盖**（本版只动 `vue-frontend/` 与文档，后端仅 `myblog/config.py` 版本号）。**无迁移、无新依赖、无表结构变更、`update.sh` 未动。** 升级后请检查：① 右下角不再有「安装应用」按钮，`index.html` 不再有 `rel="manifest"`；② 老访客首次打开页面时前端入口会注销残留的 Service Worker 并清掉 `llhhy-pwa*` 缓存，此后「发新文章第一次刷新仍是旧列表」的现象消失；③ 键盘 Tab 能聚焦通知铃铛 / 相册大图 / 搜索历史删除键，Enter 可打开通知面板、可删除历史，焦点有实色蓝环。⚠️ **部署脚本用 `rsync -a`（无 `--delete`）覆盖，线上 `/www/wwwroot/vue-frontend/` 里 7 个旧 PWA 文件（`sw.js` / `manifest.webmanifest` / `offline.html` / `icon-192.png` / `icon-512.png` / `icon-maskable-192.png` / `icon-maskable-512.png`）不会被自动删除，需手动 `rm -f` 逐个列名清理**（宝塔安全层会拦带通配的 `rm -rf`）；它们已不被引用，但别留脏文件。Nginx 无需任何改动。

> **v5.11.1 升级要点（列表页调性统一）**：**前端改了 → 必须先 `vite build` 再打包，两个包都要覆盖**。后端只动 `myblog/theme_bundles.py`（`LABEL_KEYS` 扩 5 键）与 `myblog/theme_packs/zhanghui.json`（labels 增 5 项），**无迁移、无新依赖、无表结构变更**，`update.sh` 未动。升级后请检查：① 分类/标签/归档等列表页页首应为**左对齐**（ANNUAL / TAGS / SEARCH 等英文眉标 + 衬线大标题 + **实底朱砂**计数胶囊），不再是居中灰度胶囊；② 纸白列表的文章卡右上角有淡朱砂卷内序号 01/02/03，而**首页暗色横卡区不应出现序号**（`:not(.zh-chapter-dark)` 隔离）；③ 文章页标题仍居中且 44px（本轮没动）。若列表页仍是居中标题，说明拿到的是旧前端包，请确认 `vite build` 与前端 zip 都更新了。

> **v5.11.0 升级要点（设计北极星 + 文章页层级）**：**前端改了 → 必须先 `vite build` 再打包，两个包都要覆盖**。后端动了 `myblog/theme_bundles.py`（新增 `design` 解析）与 `myblog/theme_packs/zhanghui.json`（新增 `design` 块、包版本 1.1.0），**无迁移、无新依赖、无表结构变更**，`update.sh` 未动。升级后请检查：① 首页卷首仍是大字左对齐 + 朱砂印章（v5.10.0 观感应无变化）；② **文章页标题应明显变大**（桌面 44px，对正文 16px 约 2.75×）、长标题在手机上折行均匀；③ 后台「主题 → 主题市场」的章回卡不报错（展示层多了一个 `design` 键，前端不使用）。若升级后文章页标题仍是 22px，说明拿到的是旧前端包，请确认 `vite build` 与前端 zip 都更新了。

> **v5.10.0 升级要点（章回视觉推到极致）**：**前端改了 → 必须先 `vite build` 再打包，两个包都要覆盖**。前端动了 `vue-frontend/src/styles/global.css`（末尾新增独立视觉段 + 卷首既有规则微调）与 `views/HomeView.vue` 的 `coverStyle`；后端只改 `config.py` 版本号与文档，**无迁移、无新依赖、无表结构变更**，`update.sh` 与主题包 schema 未动。升级后请在亮/暗 × 桌面/移动各看一眼首页首屏：主标题应显著变大并左对齐、左侧有朱砂竖排印章、右下角「最近更新」是大字排版、分卷卡顶部是卷号封面；后台「遮罩浓度」滑块仍应能改变首屏明暗；开启 `prefers-reduced-motion` 时所有入场动画应静态可见。分类页「阅读全文」应为清晰朱砂色（此前浅底浅字仅 1.25:1）。
>
> **v5.9.0 升级要点（前台字体换为 OFL 子集 / 后端包瘦身）**：**后端与前端都改了 → 两个包都要覆盖，且必须先 `vite build` 再打包**（`package.py` 打的是 `_vite_build30/`）。前端改了 `index.html`（字体 CSS 链接）；后端改了 `myblog/themes.py`（`font_sans` 首选 → `LLHhy Serif SC`）、
**`myblog/theme_packs/zhanghui.json`**（站主激活的章回包也写死了旧字体栈，
`/api/site` 的 `theme_tokens.font_sans` 来自这里，version `1.0.1→1.0.2`）、
`package.py`（排除旧资产）、新增 `static/fonts/llhhy-serif-sc.woff2` + `.css` + `OFL-NotoSerifSC.txt`。
> - **后端包从约 28 MB 降到约 4 MB**（京华老宋体 503 分片 24.63 MB 不再进包，换成 0.61 MB 子集 woff2）。`update.sh` 未改，但沿用既有纪律**仍建议带 `GH_MIRROR=https://gh-proxy.com/`**。
> - **字体生效的判据**（部署后必查）：`curl -sI https://<域名>/static/fonts/llhhy-serif-sc.css` 与 `/static/fonts/llhhy-serif-sc.woff2` 都应为 **200**（后者 `content-type: font/woff2`）；浏览器控制台 `document.fonts.check('16px "LLHhy Serif SC"')` 应为 `true`，且 Network 里只有一个 woff2 请求、无 404。⚠️ 旧版 `index.html` 若被浏览器缓存，会继续请求 `kinghua.css` → 硬刷新（本项目已给 `index.html` 配 `expires -1`）。
> - **不要在服务器上跑 `tools/build_subset_font.py --check`**：该脚本只在仓库 `tools/` 下、未随包分发，且服务器没有 `fonttools`。服务端自检用上面两条 curl 即可。
> - **观感变化（预期内，站主已确认）**：京华老宋体（60 年代老铅印宋）→ 思源宋体（现代规整宋）。若某几个字看着像系统宋体，是子集外字符按字体栈回落，属设计行为，不是故障；要补齐就按 `FONTS.md` 跑一次 `--refresh` 重新生成字体并重新发版。
> - **线上旧资产**：`/www/wwwroot/myblog/static/fonts/kinghua/` 的 503 个分片**不会自动删除**（`update.sh` 用 `rsync -a`，无 `--delete`），已无人引用、仅占约 25 MB 磁盘。确认前台不再引用 `kinghua.css` 后，可由站主手动回收；Agent 不代劳删生产文件。
> - 下方 **v5.4.4 段关于「~29 MB / 503 分片 / `fetch_kinghua_font.py --check`」的说明已过时**，以本段与 `static/fonts/FONTS.md` 为准（历史段保留仅为追溯）。
> - 无数据库迁移、无新增生产依赖、无环境变量变化、`update.sh` 未动；上线后照常三层核验（磁盘 `APP_VERSION` / 库 `alembic_version` / 公网 `/api/docs`），并用真实浏览器按 1280 / 390 × 亮 / 暗复核正文排版。
>
> **v5.8.0 升级要点（动效层补齐与章回质感）**：**后端逻辑零改动，只有前端改了 → 依然两个包都要覆盖，且必须先 `vite build` 再打包**（`package.py` 打的是 `_vite_build30/`）。前端动了 `src/styles/global.css`（末尾新增独立动效段）、`src/main.js`（`v-reveal` 单例 IO + 错峰）、`src/App.vue`（滚动回调 rAF + `transform:scaleX`）、`src/views/HomeView.vue` / `CategoryView.vue`（`data-enter` 序号、分卷区 IO、`v-reveal="i"`）；新增 `tests/test_motion_layer_v580.py`。后端只有 `config.py` 的 `APP_VERSION` 与文档同步。**主题包三档动效（off / subtle / full）现在真正生效**，站主在「主题中心 → 版面与动效 → 动效档」切换即可看到差别；当前线上激活的是 `subtle`（与升级前观感一致 + 新增错峰与卷首入场）。无迁移、无新依赖、接口契约不变、`update.sh` 不动；`look.css` 的章回语言层与 `tokens.css` 一行未改，旧缓存命中时不会掉色。上线后按三层核验：磁盘 `APP_VERSION`、库 `alembic_version` 与表数、公网 `/api/docs` 版本头；再用真实浏览器按 1280 / 390 两档 × 亮 / 暗看首页三段式（卷首入场 → 暗色分章 → 纸白分卷揭幕）、文章页、分类页，并开启系统「减少动态效果」复核一遍应完全静态。后端包仍约 29 MB → 部署必须带 `GH_MIRROR=https://gh-proxy.com/`。
>
> **v5.7.0 升级要点（设计系统收口二期）**：**后端与前端都改了 → 两个包都要覆盖，且必须先 `vite build` 再打包**（`package.py` 打的是 `_vite_build30/`）。新增 `static/admin-pages.css`（后台共享样式，由 `admin/base.html` 在 `admin.css` 之后引入）；`static/tokens.css` / `static/style.css` / `static/admin.css`、`templates/admin/*.html` 多处、前台 `src/styles/*.css` 与部分 Vue SFC 的 `<style>` 段都有改动。所有新增变量都带 `var(--token, 原值)` 兜底，旧缓存命中时不会掉色。无迁移、无新依赖、接口契约不变、`update.sh` 不动。上线后按三层核验：磁盘 `APP_VERSION`、库 `alembic_version` 与表数、公网 `/api/docs` 版本头；再用真实浏览器看首页 / 文章页 / 分类页 / 登录页的亮暗两套表现。后端包仍约 29 MB → 部署必须带 `GH_MIRROR=https://gh-proxy.com/`。
>
> **v5.6.1 升级要点（章回内页网格回归修复）**：v5.6.0 上线后真实浏览器核验发现，章回 `sidebar=hide` 时 `.layout` 仍保留 `698px 300px` 两条网格轨道，文章页 / 分类页内容偏左、右侧空白。`look.css` 补两条规则收成单轨 + 正文 760px 居中（选择器带 `:not(.zh-chapter-dark)` 保护首页横卡）。**纯 CSS 补丁**：无迁移、无新依赖、接口契约不变、`update.sh` 不动；但**前端改了 `src/styles/look.css` → 必须重新 `vite build` 再打包**。上线后按三层核验，并用真实浏览器看文章页 / 分类页两侧留白是否均衡。
>
> **v5.6.0 升级要点（UI 深度优化四阶段）**：**后端与前端都改了 → 两个包都要覆盖**。前端动了 `src/components/AsyncState.vue`（新增）、`src/lib/chapter.js`（新增）、`App.vue` / `store.js` / `styles/look.css` / `styles/global.css` / `HomeView.vue` / `PostView.vue` / `CategoryView.vue` / `ArchiveView.vue` / `StatsView.vue`，**必须先 `npm run build` 再打包**（`package.py` 打的是 `_vite_build30/`）；后端动了 `static/style.css`、`templates/base.html`、`templates/admin/_components.html`（新增）与 3 个后台模板。
> - **无数据库迁移、无新依赖、无接口契约变化、不需改 `update.sh`**；`alembic_version` 仍 `b7c2e91a4d63`，`API.md` 只 bump 头部版本号。主题包 schema（`theme_bundles.py`）一行未改，已有自建 / 导入主题无需重建。
> - **后端包仍约 29 MB**（v5.4.4 起内嵌 503 个京华老宋体分片）：一键更新**必须带 `GH_MIRROR=https://gh-proxy.com/`**，直连实测 21~28 KB/s 会顶爆 `curl --max-time 180`；用镜像时按惯例补做本地权威 sha256 逐个比对。
> - **章回主题已激活的站点**：升级后首页外观不变，但文章页 / 分类页 / 归档页会一并呈现纸白 / 墨色 / 朱砂的章回语言；分卷区不再砍前 4 类。**经典主题零影响**（新增 CSS 全部以 `:root[data-layout="chapter"]` 开头）。
> - **上线后三层核验**：①磁盘 `config.py` 版本 = 5.6.0、关键文件 sha256 与本地逐一比对；②库 `alembic_version` + 表数不变；③公网 `/api/docs` 头为 v5.6.0、`/api/health` 200。再用真实浏览器按 1440 / 390 两档、亮 / 暗、章回 ON / OFF 各看一遍首页与文章页，确认无白屏与错位。
>
> **v5.5.1 升级要点**：主题说明整理与发布检查修复，主题功能和外观不变。两个包均重新构建并签名；无迁移、无新依赖。升级后按三层核验：磁盘 `config.py` 版本、`alembic_version` 与表数、公网 `/api/health` 与 `/docs` 版本头应均为 v5.5.1。
>
> **v5.5.0（主题包「章回」+ 主题工坊 + 主题市场 + 外观回滚）升级要点**：**后端与前端都改了 → 两个包都要覆盖**。前端动了 `src/store.js` / `src/styles/global.css` / `src/views/HomeView.vue`，**必须先 `npm run build` 再打包**（`package.py` 打的是 `_vite_build30/`）；后端新增 `theme_bundles.py` / `theme_library.py` / `theme_packs/zhanghui.json`。
> - **无数据库迁移、无新依赖、无需改 `update.sh`**：主题库存 `Setting.theme_library_v1`、快照存 `theme_look_prev_v1`，都是按需写入的 KV 行，不动表结构，也不走 Alembic。
> - **后端包仍约 29 MB**（v5.4.4 起内嵌 503 个京华老宋体分片）：一键更新**必须带 `GH_MIRROR=https://gh-proxy.com/`**，直连实测 21~28 KB/s 会顶爆 `curl --max-time 180`。
> - **部署者换主题**：往 `myblog/theme_packs/` 放一份通过 schema 校验的 JSON（照 `zhanghui.json` 写），重启后即出现在后台「🎨 主题中心 → 主题市场」，点「应用」即可；**无需改 Python 源码、无需重建前端包**。
> - **站主自建 / 导入**：「主题工坊」可视化调色与版面、真实前台 iframe 预览、保存并应用；右上一键回滚到上一套外观（可反悔）。**第三方导入包强制禁用自定义 CSS**（市场卡有标注），颜色 / 字体 / 版面照常可用。
> - **上线后只读核验**：`GET /api/theme/library` 未登录应 403、超管应 200；`GET /api/site` 的 `theme_bundle` 未激活时为 `null`；`/api/docs` 实时渲染磁盘 `API.md`，头部应为 v5.5.0。
>
> **v5.4.5（自定义页脚代码 + 访客自选主题下架）升级要点**：**后端与前端都改了 → 两个包都要覆盖**。前端动了 `src/App.vue`、`src/store.js` 并**删除** `src/components/ThemePicker.vue`，**必须先 `npm run build` 再打包**（`package.py` 打的是 `_vite_build30/`）。
> - **无数据库迁移**：新字段 `footer_html` 是 Setting KV，`_ensure_settings()` 首次启动会补一行空值；`API.md` 的接口清单本版同步。
> - 部署后要**亲手验一次页脚代码**（这是「贴上去不生效最难查」的一类功能）：后台 → ⚙️ 站点设置 → 「自定义页脚代码」填
>   `<script>console.log("footer-ok")</script>`，硬刷新前台首页 → 浏览器控制台应出现 `footer-ok`，且**在站内来回切路由不会重复打印**。
>   外链统计脚本（`<script src="https://…">`）在 SPA 前台可正常加载（SPA 首页由 nginx 直出、不带 CSP 头）；
>   但 Flask 渲染的页面（登录/注册/后台/爬虫壳页）受 `script-src 'self' 'unsafe-inline' 'unsafe-eval'` 约束，**站外脚本会被拦** —— 这不是 bug，别把统计代码的验证放到登录页上做。
> - 访客侧的可见变化：顶栏与手机抽屉**不再有**「🎨 选择主题」按钮。若某个访客反馈「按钮还在」，是他浏览器里的旧前端产物，硬刷新即可。
>
> **v5.4.4（主题「青野」+ 京华老宋体自托管）升级要点**〔历史段，字体部分已被 v5.9.0 取代〕：**后端与前端都改了 → 两个包都要覆盖**。前端动了 `src/styles/global.css`、`look.css`、`index.html`、`vite.config.js`，**必须先 `npm run build`**；后端 `themes.py` 多一套 `sage-sand` 预设。
> - **后端包体积从 ~5 MB 涨到 ~29 MB**（+503 个 woff2 分片 / 24.8 MB）。这是「京华老宋体」自托管的代价：本站 CSP 是 `font-src 'self' data:`，hotlink 会被浏览器直接拦掉；分片不进 git（`.gitignore` 两条路径），但**随包分发**。
> - 不想带字体：删掉 `myblog/static/fonts/kinghua/` 与 `kinghua.css` 再 `python package.py`。前台会自动回落 `Noto Serif SC / Songti SC / SimSun / serif`，只是「青野」少了宋体质感，功能与排版都不坏。
> - **字体生效的判据**（部署后必查）：`curl -sI https://<域名>/static/fonts/kinghua.css` 应为 **200 + `content-type: text/css`**；浏览器 Network 里 `kinghua/*.woff2` 有实际请求（不是 0 条）。若是 404，先看包里有没有 —— `unzip -l myblog-backend.zip | grep -c 'fonts/kinghua/'` 应为 504（503 分片 + css）。
> - ⚠️ **404 可能被 nginx 缓存**：宝塔全局开了 `proxy_cache`，若部署前有人访问过这个路径（旧版 `index.html` 不会引用它，但手工试过就会），404 会被缓存下来，覆盖文件后仍是 404。清理：`find /www/server/nginx/proxy_cache_dir -type f -delete && nginx -s reload`。
> - **服务端自检**（在站点目录下）：`python tools/fetch_kinghua_font.py --check` → 应输出 `CSS 引用 503 个分片，本地缺失 0 个`。⚠️ 别在服务器上跑不带 `--check` 的版本，它会去第三方重下 24.8 MB。
> - **无数据库迁移、无新增依赖**（`pypinyin` 是 v5.4.0 引入的，本版未加新包）。
> - 观感变化（预期内）：无壁纸的首页首屏由「饱和主色块 + 白字」改为「主题色淡 wash + 深字」，配了壁纸仍走白字 + 阴影。其余 14 套预设的配色随之统一（此前有 8 处写死蓝色，非蓝主题会露出蓝边）。

> **v5.4.3（批次 D 主题校验加固 + 档 1 访客自选主题）升级要点**：**后端与前端都改了 → 两个包都要覆盖**。本版动了 `vue-frontend/src/App.vue`、`store.js`，并新增 `components/ThemePicker.vue`，**必须先 `npm run build` 再打包**（`package.py` 打的是 `_vite_build30/`，只改源码不 build 会静默留着旧页面）。
> - **无数据库迁移**：`allow_visitor_theme` 是一个 Setting KV，**首次在后台保存开关时**才建行。
> - 上线后该开关**默认关**：前台不渲染选择器。要开放就去 后台 → 🎨 主题中心 → 「允许访客自选主题」→ 保存；关掉即刻失效（含访客浏览器里残留的选择）。
> - ⚠️ **行为变化**：`POST /api/theme` 的 `custom` 变严 —— 未知 token 键 / `url(...)` / 颜色名 `red` / 带分号的值一律 `400` 并回 `details`。有历史主题 JSON 要导入的，先按文案清理。
> - ⚠️ **本档已于 v5.4.5 整体下架**（站主判定「访客自选主题」是多余功能）：开关卡片、`ThemePicker.vue`、`visitor_theme` / `allow_visitor_theme` 接口字段全部删除。老库里那行 `allow_visitor_theme` 已无人读取，不必清理。
>
> **v5.4.2（修 `/docs` 步骤列表编号错乱）升级要点**：**只改文档内容**（`myblog/API.md` 4 行缩进 + 一条守卫测试），无代码改动；按常规覆盖后端包即可（前端包与 v5.4.1 等价）。
> - 核验：`/docs` 的「如何新增一个 API」小节步骤编号应为 **1~7 连续**，第 4 步「鉴权按需选」下是 4 个缩进子项（公开/登录/管理员/超管），不再出现 6~11 的错乱编号。
>
> **v5.4.1（部署脚本热修：venv 属 root 时装不上新依赖）升级要点**：本版**只改部署脚本与守卫测试**，业务代码与前端零改动（两个 zip 与 v5.4.0 等价，仍按常规覆盖即可）。
> - `update.sh` **不在发布 zip 里**：它靠 `self_update_check()` 从**同 tag 的 raw** 自更新，替换后 `exec bash` 重跑。判据是日志里出现「脚本已自更新到 v5.4.1（旧版备份：…），重新执行…」；没出现就拿 `sha256sum /www/wwwroot/myblog/update.sh` 与仓库同 tag 比对。
> - 自更新只替换**规范路径** `$APP_DIR/update.sh`：若手工跑的是 `/tmp` 里的副本，它会明确拒绝替换（这是设计，防止半覆盖）。
> - 本版起，新增 Python 依赖时若 venv 属 root（宝塔默认如此），会自动以 root 安装并 `umask 022`，**不需要再手工补装**；失败时日志会明确写「与网络无关」，别再去查镜像。
>
> **v5.4.0（分类/标签/系列 slug 可读化）升级要点**：**两个包都要覆盖**；后端 `requirements.txt` 新增 `pypinyin`，`update.sh` 会自动 `pip install` 装好，无需手工操作。
> - **顺序不可颠倒**：先部署本版代码（此时 slug 仍是中文，旧地址靠 `name` 反查照常可用）→ **再**执行一次性迁移把 slug 改成 ASCII。反序会让旧代码 404。
> - 迁移脚本属于**一次性运维脚本，不进发布包**；执行前先跑默认 dry-run 看「旧 → 新」清单，确认无误再加 `--apply`。
> - **升级后核验**：①`/tag/agent-security` 返回 200；②`/tag/智能体安全` 在爬虫 UA 下是 301、真人访问时地址栏自动换成新地址；③后台「标签管理」slug 列全为 ASCII。
>
> **v5.3.4（v5.3.3 审计修复：lint / 2FA / 可见性 / 限流 / 设计系统）升级要点**：**后端与前端都改了 → 两个包都要覆盖**（`myblog-backend.zip` + `vue-frontend-dist.zip`；本版动了 `vue-frontend/src/styles/tokens.css`、`global.css`、`look.css`、`App.vue`、`store.js` 等多个前端文件）。
>
> - ⚠️ **改了前端源码就必须重新 `vite build` 再打包** —— `package.py` 打的是 `vue-frontend/_vite_build30`，不是 `src`；只改源码不 build，线上看到的仍是旧产物，且 `package.py` 不会报错。
> - **⚠️ 行为变化（预期内）**：① 登出改为 `session.clear()`，CSRF token 一并清空（前端 `logout()` 已调 `clearCsrfToken()`，下次请求自动重新获取）；② `/admin/login` 新增 **10 次/60 秒**限流与失败延迟，自动化脚本 / 压测可能受影响；③ 未配 `EO_AUTH_KEY` 时限流键不再采信 `EO-Client-IP`，改按 `remote_addr` 聚合（统计/属地行为不变）——若线上依赖「无密钥也按真实客户端 IP 限流」，需先配置该密钥；④ 博客圈匿名强制刷新限为 **1 次/5 分钟**，超出静默回落缓存。
> - **视觉变化（预期内）**：默认蓝色 `#1a73e8 → #196ddd`、代码块改用 `github-dark.css`（`pre` 背景 `#0d1117`）、元信息字号 13→14px（对比度 3.81:1 → 4.9:1）。
> - **升级后核验**：登录后台确认左下角版本号为 **v5.3.4**；`/docs` 代码块有语言标签栏与复制按钮且高亮生效（需等文档加载完）。
> - **安全提示**：本版审计报告 `docs/audit/2026-10-31-v5.3.3-audit-and-theme.md` 含漏洞细节（2FA 绕过条件、可见性泄露路径），仓库公开 —— **升级即完成闭环**，请尽快部署。

> **v3.25.15（让 `GH_MIRROR` 真的用上 · 镜像优先）升级要点**：
>
> - **纯脚本变更**（`update.sh`），无迁移、无新增依赖、前端产物无变化。
> - 🔴 **行为变化（预期内）**：**显式配了 `GH_MIRROR` 时，下载改为镜像优先、直连兜底**。
>   旧行为是直连排第一（重试 2 次 ×180s），导致明明传了镜像也白等 —— v3.25.14 部署实测
>   直连 21 KB/s 跑满 **133 秒**，而同刻镜像 873 KB/s 只要 4 秒。
> - **新增可选环境变量 `GH_MIRROR_FIRST`（默认 `1`）**：设 `0` 可取回旧的「直连优先」顺序。
> - **⚠️ 本轮改的是 `update.sh` 自身，它不在 `myblog-backend.zip` 里** —— 需先从 Release
>   覆盖脚本（保持 **LF 行尾** + `chmod +x`）再跑更新，否则这次仍会走旧的直连优先逻辑。
> - **安全性不变**：产物无论走哪条通道都要过 Ed25519 验签 + zip 注释内嵌哈希双源互证；
>   镜像最坏只能给出旧版本的合法签名（`ALLOW_DOWNGRADE` 兜着），无法伪造内容。
> - 📌 镜像速度排名每次都在翻，**部署前请实测**（`curl -sL -m 15 -o /dev/null -w '%{speed_download}' <url>`）。

> **v3.25.14（修「定时任务跑的备份永远失败」）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增依赖、无新增环境变量。
>   **纯后端 + `backup.sh` 改动，前端产物无变化**。
> - 🔴 **这是「异地容灾从来没成功过」的根因**：后台填的备份密钥是 Fernet 密文，解密要用
>   `SECRET_KEY`；gunicorn 带 env 启动能解，**计划任务不带任何项目环境变量** → 解密返回空串
>   → curl 拿空密码去认证 → 只得到一句 401。现由 `backup.sh` 先加载站点 env 文件解决。
> - ⚠️ **升级后请确认**：`bash /www/wwwroot/myblog/backup.sh` 后
>   `tail -3 /www/wwwroot/myblog/backup.log` 应看到 `远程[webdav]: ✅ ok`；
>   若仍报「库里的 WebDAV 密码解不开」，把环境变量文件路径用 `BACKUP_ENV_FILE` 指定
>   （默认先试 `/www/server/pyporject_evn/myblog.env`，再试
>   `/www/server/python_project/vhost/env/myblog.env`）。
> - 判据：用 `env -u SECRET_KEY python3 backup.py run` 复现旧故障（应报「解不开」而非 401）。
>
> **v3.25.13（修「WebDAV 备份配置好了却异常」+ README 极简化）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增依赖、无新增环境变量。
>   **纯后端 + 模板改动，前端产物无变化**（`vue-frontend/` 未动，可不必覆盖前端包）。
> - 覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」即生效。
> - **上线核验**：① 后台「⚙️ 备份配置 → WebDAV」区块出现「🔌 保存并测试 WebDAV」按钮；
>   ② 填好地址后点它，页面应直接给出「✅ 可用 / ❌ 认证失败 / ⚠️ 目录只读 / ❌ 目录不存在 / ❌ 无法连接」；
>   ③ `/api/health` 返回版本号 `3.25.13`。
> - ⚠️ **若此前填的是云盘根目录**（如 `https://dav.jianguoyun.com/dav/`），升级后测试按钮会报
>   「目录只读」——**这不是新故障，是把它说清楚了**：去云盘建一个子目录再填（见上文备份一节）。
>
> **v3.25.12（修「用绑定的第三方账号登录报 401」）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增依赖、无新增环境变量。
>   **本次前端产物有变化**（登录页 + `api.js`），务必一并把
>   `vue-frontend-dist.zip` 覆盖到 `/www/wwwroot/vue-frontend/`。
> - 🔴 **Nginx 需要加一行**：`location = /twofa { proxy_pass http://127.0.0.1:8686; }`
>   （原文见上文「第 4 步」）。漏了不会报错，只会让 SSR 挑战页被 SPA 兜底成
>   index.html —— 判据：`curl -I https://<域名>/twofa` 返回 200 说明漏了，应为 302。
> - 现象：开了两步验证的账号，用**账号密码**登录能跳验证页，用**已绑定的
>   GitHub 账号**登录却报 401（`?oauth=ok` 之后整页 `/api/*` 全 401）。
> - 根因：两条登录路径契约不一致 —— 密码登录需要二步时只挂起（会话里没有
>   `user_id`），OAuth 回调却照样写下 `user_id` 并置 `twofa_ok=False`，
>   于是会话落在「已登录但没过二因素」，SPA 的每个 `/api/*` 都被闸门判 401。
>   **闸门行为正确，缺的是 OAuth 这条路没接上第二步。**
> - 改动：① `oauth_callback` 改为只挂起、落点 **`/login?twofa=1`**
>   （⚠️ **不是 `/twofa`** —— 本站点 nginx 的 `location / { try_files $uri $uri/ /index.html }`
>   把 `/login`、`/register`、`/twofa` 都当 SPA 静态页，而 SPA 路由表里没有 `/twofa`，
>   跳过去会 redirect 回首页 → 再 401 → **死循环**；访问日志中 `/twofa` **零次**可佐证）
>   ② 登录页 `?twofa=1` 时问服务端 `/api/auth/2fa/status` 的 `pending`，
>   为真才显示动态码输入框 ③ `api.js` 请求层兜底：任何 `401 + twofa_required`
>   跳 `/login?twofa=1` ④ `twofa_verify` 补登录审计。
> - **对现有功能零影响**：没开 2FA、或该账号未绑二步的第三方登录仍走
>   `?oauth=ok` 直接登录（逐条行为不变）；后台「绑定」流程不受影响。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.12`；
>   开了 2FA 的账号用 GitHub 登录 → 回到 `/login?twofa=1` 且**直接显示动态码输入框**，
>   输码后登录成功、前台接口不再 401；
>   后台「登录审计」里能看到这条成功登录（此前开了 2FA 的账号一条都没有）。
> - ⚠️ 若只升级了后端没覆盖前端：用户会停在登录页的账号密码框（不知道要输码）。
>   此时补一步前端覆盖即可，无需回滚后端。
> - ✅ **已在线上应用（2026-10-06）**：给 nginx 加了 `location = /twofa { proxy_pass http://127.0.0.1:8686; }`
>   —— 配置原文已同步进上文「第 4 步」的 nginx 片段（**重装服务器时照抄即可**）。
>   若你的站点是全新部署，**务必确认这条存在**：判据是 `curl -I https://<域名>/twofa`
>   应返回 **302**（Flask 的 SSR 挑战页），而不是 200 的 SPA index.html。
>   影响面：没有它时，「已登录但没过二因素」的**后台**会话被闸门重定向后会落到 SPA 首页。

> **v3.25.11（修「点击绑定不跳转」）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增依赖、
>   无新增环境变量、**前端产物无变化**。
> - 背景：v3.25.10 上线当天即报「第三方账号绑定点击不跳转」。**不是网络、不是凭据、
>   不是代码错误** —— 日志显示服务端两次 302 全部正确，但浏览器**从未到达** GitHub
>   授权页（callback 零次），而**手动输入同一 URL 能正常打开授权页**。
>   真凶：浏览器（Edge 跟踪防护 / Strict Blocking）拦截**页面发起的跨站自动重定向**。
> - 改动：绑定入口不再自动 302，改为渲染**中间确认页**，由用户点击
>   `target="_blank" rel="noreferrer noopener"` 的链接前往授权。
> - **对现有功能零影响**：普通 OAuth 登录（未点绑定入口）走 `start` 的 JSON 分支，
>   行为逐条不变。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.11`；
>   后台「第三方绑定」点「绑定 GitHub」应跳到**站内中间页**（而非直接跳 GitHub），
>   页面上有「前往 GitHub 授权 →」按钮。
> - ⚠️ **能力边界**：本版只解决「你自己能绑自己的 GitHub」。**对国内访客依然无效** ——
>   他们访问不到 GitHub，这是网络现实，代码解决不了。

> **v3.25.10（第三方账号绑定入口）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增依赖、
>   无新增环境变量、**前端产物无变化**。
> - 补齐功能：后台「🔑 第三方绑定」页此前**只能解绑、不能绑定**（机制早在
>   v3.21.0 就通了，只是没有入口），绑定完成也没有任何提示。现在有绑定按钮，
>   结果直接 flash 回本页。
> - 🔴 **一并修掉一个存量缺陷**：`oauth.find_or_create_user` 原先在
>   `(provider, sub)` 命中已有绑定时**无条件返回那个用户** → 用户 X 已登录、
>   授权的第三方账号却已绑给 Y → callback 把 `session["user_id"]` 写成 Y →
>   **X 的浏览器被静默切成 Y 的身份**。现改为：不是当前会话用户就明确拒绝。
> - 新增 `oauth_start` 的 **`?redirect=1` 无 JS 降级**；默认返回 JSON 的行为
>   **完全不变**（前端 `store.js` 依赖它），已有前端不受影响。
> - **对部署零风险**：不改数据、不改登录流程（普通 OAuth 登录行为逐条不变，
>   有守卫钉住）。唯一的行为变化是「绑定冲突时不再静默切换身份」。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.10`；
>   登录后台 → 「第三方绑定」页，已配置渠道应出现「绑定 X」按钮。
>   未配置凭据时不出现按钮（改为按权限分层给指引）。

> **v3.25.9（还清 lint 棘轮 + 接进发版路径）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增依赖、
>   无新增环境变量、**前端产物无变化**、**行为零变化**（全是等价重构）。
> - 内容：34 处 `try/except Exception: pass` → `contextlib.suppress`（行为等价），
>   lint 合计 648 → 490；`check-staged.py` 新增第 5 步（后端源码变更时自动跑
>   lint 棘轮，新增债务**直接拦截**）。
> - **对部署无任何影响**，这版只是还债 + 修机制。
> - **升级后自检**（可选）：`.workbuddy/blog_venv/Scripts/python.exe tools/lint_debt.py`
>   应输出「✅ 无新增 lint 债务（合计 490，基线 490）」。
> - **给维护者的行为变化**：以后改后端代码时，如果引入了新的
>   SIM/BLE001/S110/F401/T20/ARG 命中，**提交会被门禁拦下**（退出码 1），
>   需要先真修（`contextlib.suppress` / 收窄异常类型）或给刻意处加
>   `# noqa` **并写明理由**。刻意兜底别硬改 —— 比如 SIM108 建议改三元，
>   但 ruff 给的长表达式可读性反而更差。

> **v3.25.8（运营开关进后台）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增依赖、
>   无新增环境变量、**前端产物无变化**。
> - 背景：2FA / 开放注册 / 验证码 / 强密码 / 登录延迟 / 审计保留这批开关此前
>   **只能改 env 文件 + 重启**。实测生产 env 里没有 `BLOG_TWOFA_ENABLED`，
>   即 **2FA 从 v3.21.0 上线起一直是关着的**。
> - ✅ **上线后**：后台 → **「⚙️ 系统设置」**（超管区，「第三方登录」下面）→
>   开关改完**立即生效，无需重启**。取值顺序 **数据库 → 环境变量 → 默认**，
>   所以旧的环境变量配置仍然有效（只是优先级低一层）。
> - ⚠️ **打开 2FA 前先给自己绑定**：全局开关打开后，**已绑定的账号**登录需要动态码。
>   顺序应是：先在「两步验证」页绑定并确认 → 再回「系统设置」打开开关。
>   （未绑定的账号不受影响，2FA 是自愿的。）
> - 页面底部写明了**刻意不搬进来的配置**及理由（`SECRET_KEY` 等根信任、
>   每请求判断的参数、启动时读的插件开关），别再让人来问「为什么没有开关」。
> - **不升级也能用**：环境变量方式完全保留，本版只是多了一个入口。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.8`；
>   后台「⚙️ 系统设置」可打开且三个分组（安全/注册/运维）齐全；
>   在页面上改「开放公开注册」为关，保存后立即生效（无需重启）即可验证。

> **v3.25.7（第三方登录配置页）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增依赖、
>   无新增环境变量、**前端产物无变化**（按钮本来就是动态渲染的）。
> - ⚠️ **这个功能此前从未启用过**（只有环境变量一个入口）。升级后：
>   后台 → **「🔑 第三方登录」**（在超管区，「邮件设置」下面）→ 照页面上的分步引导填凭据。
> - 回调地址页面上有**一键复制**，必须一字不差（结尾**不要**加 `/`）。
>   没配 `site_url` 时回调地址生成不出来，页面会红字提示并给跳转链接。
> - 凭据存 Setting 表（**DB 优先于环境变量**），ClientSecret **Fernet 加密**落库。
>   若之前是用环境变量配的，页面会提示「当前生效的来自环境变量」——
>   在库里填的值会**优先于**它。
> - **不配也能升级**：不填凭据时前台行为与之前完全一致（登录页无第三方按钮）。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.7`；
>   后台「🔑 第三方登录」可打开且显示两个渠道；
>   填好 GitHub 凭据后 `curl -s https://www.llhhy.cn/api/auth/oauth/providers`
>   应返回 `{"providers":["github"]}`，且登录页出现 GitHub 按钮（无痕窗口验证）。

> **v3.25.6（上线核验收尾）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增环境变量、
>   **前端产物无变化**。三条都来自 v3.25.5 上线后的**只读生产核验**。
> - ① 修 `sitemap.xml` 的 `<image:loc>`：原先直接输出 `post.cover`（站内相对路径），
>   而 sitemap 规范要求**绝对 URL**；且有一篇 `cover` 存成了字符串 `'None'` →
>   实测输出 `<image:loc>None</image:loc>`。现只放行站内路径并拼成绝对地址；
>   `site_url` 未配置时**不输出**（宁缺不猜域名）。
> - ⚠️ **含一次生产数据修正**：把 `post.cover = 'None'` 改回 `''`（一条）。
>   升级脚本不含此步，需单独执行（见下）。
> - ② 证书状态文件时间统一为北京时间（原先裸 UTC / 带 " UTC" / 北京时间三口径混用）。
> - ③ 保存 `site_url` 且值变化时，后台线程**立刻**重跑一次证书检查
>   （原先要等第二天定时任务）。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.6`；
>   `curl -s https://www.llhhy.cn/sitemap.xml | grep -c 'image:loc>None'` 应为 **0**；
>   正常封面应输出 `https://www.llhhy.cn/uploads/...` 这样的**绝对地址**；
>   诊断页「SSL 证书」的「上次检查」时间应与当前北京时间一致。

> **v3.25.5（补上 `site_url` 配置入口）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、无新增环境变量、
>   **前端产物无变化**（只改后端 + 两个后台模板）。
> - v3.25.4 里那句「强烈建议顺手在站点设置填上 `site_url`」是**空话** ——
>   后台从来没有这个输入框（只能改环境变量 `SITE_URL` 或直接改库），
>   而 SEO 页一直在红字警告并**链接到站点设置页** = 死胡同。本版补上入口。
> - ✅ **上线后必做**：「设置 → 站点设置」→ 填 `https://www.llhhy.cn`
>   （含 `https://`，不带末尾斜杠与路径）→ 保存。
> - 填了之后会同时修好：canonical / og:url / sitemap 绝对链接、微信分享卡片、
>   邮件里的文章链接，以及**证书到期监控**（此前因未配置只能报 `unknown`）。
> - 保存前会校验：非 `http(s)://` 开头、带路径/参数、端口非数字都会被**拒绝并提示**，
>   但**只跳过这一个字段**，其余设置照常保存（不会因一处填错丢掉整张表单）。
> - **验收**：设置页「当前状态」显示 `https://www.llhhy.cn`；诊断页「SSL 证书」
>   分组的「检查目标」从 `未配置` 变成你的域名并显示剩余天数；
>   `grep APP_VERSION config.py` 应为 `3.25.5`。

> **v3.25.4（证书监控修正）升级要点**：
>
> - **无表结构变更、无迁移**（head 仍 `c7a2f19b4d30`）、**前端产物无变化**。
> - 修 v3.25.3 的自身缺陷：`site_url` 未配置时不再回落到本机名，
>   改为明确报「未配置 site_url，无法确定要检查的域名」。
> - ⚠️ **强烈建议顺手在「设置 → 站点设置」填上 `site_url`**：
>   不填则证书监控无法工作（这是设计上的正确行为，不是 bug），
>   且它还会影响 sitemap/feed 绝对链接、分享卡片、canonical —— 诊断页也一直在报这一项。
> - **上线后 checklist**：填好 `site_url` 后，诊断页「SSL 证书」分组的
>   「检查目标」应显示你的对外域名（而非服务器名），剩余天数正常。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.4`。

> **v3.25.3（SSL 证书到期监控）升级要点**：
>
> - **无表结构变更、无 Alembic 迁移**（head 仍 `c7a2f19b4d30`）、无新增环境变量、
>   **前端产物无变化**（只改后端）。
> - 起因：2026-10-02 22:59 证书到期、10-05 才发现，期间全站 HTTPS 不可访问。
> - 新增每日自动检查（挂在已有定时循环，零新表，落 `data/cert_check.json`），
>   诊断页新增「SSL 证书」分组，显示到期时间 / 剩余天数。
> - ⚠️ **证书必须由你在宝塔面板续签**（涉及域名验证 / CA 授权，不是应用层能做的）。
>   本功能只负责**提前告诉你还有多少天**。本站证书为 90 天周期（TrustAsia DV）。
> - **上线后 checklist**：进后台诊断页，确认「SSL 证书」分组显示剩余天数
>   （首次需等每日定时任务跑一轮；`grep 证书监控 <log>` 可确认任务已跑）。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.3`。安全审计 **R101**。

> **v3.25.2（备份自动巡检 + 评论嵌套修复与排序 + 配置回滚）升级要点**：
>
> - ⚠️ **本版含一条表结构变更**：`audit_log` 新增**可空列** `payload`（Text，存配置快照 JSON）。
>   迁移 `c7a2f19b4d30`，`update.sh` 会自动跑 `flask db upgrade`。
>   **已用旧 schema 库真实演练**（造一个无 payload 列的库 → 跑 upgrade → 验证 ALTER 生效
>   且历史审计行完好）。加可空列对 SQLite 安全，不需要重建表。
> - **后端与前端都改了 → 两个包都要覆盖**（`myblog-backend.zip` + `vue-frontend-dist.zip`）。
> - 无新增环境变量、无部署脚本变更。迁移后 head = `c7a2f19b4d30`。
> - **手动升级**同样只需补跑：
>   `BLOG_MIGRATE_ONLY=1 FLASK_APP=app:create_app <venv>/bin/python -m flask db upgrade`
>
> **上线后 checklist（三项，都要肉眼确认）**：
> ① **备份可恢复性**：后台 `/admin/backup` 应出现「可恢复性巡检（每日自动）」卡片。
>    首次部署后状态文件还不存在，会显示「尚未巡检」—— 点「🔍 立即巡检最近 3 个备份」
>    立刻跑一次（走后台任务，页面会轮询）。**若显示「！无备份包」说明本地一个备份都没有**，
>    这不是故障，是「从来没备份过」，请立刻手动备份一次。
> ② **评论嵌套**：打开一篇有「回复的回复」的文章，确认深层评论可见（v3.25.1 前**永久丢失**）；
>    排序切换（正序/倒序/最热）应立即生效。
> ③ **配置回滚**：在设置页改任意配置并保存 → 进 `/admin/config-history` 应看到新快照 →
>    点「查看差异并回滚」应看到逐项差异。
>
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.2`。安全审计 **R100**。

> **v3.25.1（深色模式可读性修复 + 表单可访问名补全）升级要点**：**后端与前端都改了 → 两个包都要覆盖**（`myblog-backend.zip` + `vue-frontend-dist.zip`，本版改了 `vue-frontend/src/styles/global.css` 与 26 个后台模板）。
>
> - **无表结构变更、无 Alembic 迁移**（head 仍 `e5b8c3f17a24`）、无新增环境变量、无部署脚本变更。
> - ⚠️ **本版修的是深色模式的可读性缺陷**（用户报告「天气文字看不清、文章目录颜色太白」）。**升级后必须切到深色模式**过一遍：天气组件、文章目录、系列目录、评论正文、侧边栏标题、排行榜与相关文章链接 —— 这 6 处修复前都是 1.2~1.8:1 的「等于看不见」。
> - 同时补了 **71 处**表单控件的可访问名（placeholder-only），亮色模式下视觉无变化，屏幕阅读器与「点标签聚焦」行为改善。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.1`。
> - 安全审计 **R99**。

> **v3.25.0（WCAG 对比度治理 + 手机端表格字段名 + 包级循环依赖清零 + FTS 会话隔离）升级要点**：**后端与前端都改了 → 两个包都要覆盖**（`myblog-backend.zip` + `vue-frontend-dist.zip` —— 本版改了 `vue-frontend/src/styles/tokens.css` 的主题色）。
>
> - **无表结构变更、无 Alembic 迁移**（head 仍为 `e5b8c3f17a24`）、无新增环境变量、无部署脚本变更。`flask db upgrade` 在 head 处为空操作（`update.sh` 会自动跑）。
> - `tools/rebuild_fts.py` **不需要**重跑 —— 本轮未改 `_indexable()` 判定条件，只改了遍历方式。
> - ⚠️ **本版含可见视觉变更**：14 套 preset 的品牌色被压深以满足 WCAG SC 1.4.3（正文 4.5:1 / 大字 3:1），后台表格在 **≤760px** 下卡片化后会显示字段名抬头。**升级后必须**在这两种条件下各过一遍：① 手机 UA 打开任意后台表格，确认每格都有字段名；② 深色模式下切换全部 14 套 preset。
> - **验收**：`grep APP_VERSION config.py` 应为 `3.25.0`；抽查一篇含 SEO 推送记录的文章，确认「百度 / Bing」两列状态**各自正确**（修复前有个 bug 会把两列都渲染成「百度」）。
> - 安全审计 **R98**。

> **v3.24.1（admin 包显式导入治理）升级要点**：**纯内部重构、零行为变更**——无表结构变更、无迁移、无新增环境变量、无前端改动、无部署脚本变更。升级即覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」（`update.sh` 一键完成，其内置迁移步骤在 head 处为无操作）；升级后 `grep APP_VERSION config.py` 应为 `3.24.1`，后台各页面应正常打开（admin 蓝图路由数与上一版一致）。`rebuild_fts.py` **无需**重跑。

> **v3.24.0（表结构改走 Alembic + 积分去重/保留策略 + 定时发布防重）升级要点**：**纯后端改动，只需覆盖后端包**（`vue-frontend/` 未动）。⚠️ 本版含**部署流程变更**，请先读第 1、2 条。
> 1. **⚠️ 部署新增「应用数据库迁移」步骤（必做）**：本版退役了 9 个 `_migrate_*` 启动自愈函数，表结构变更**改由 Alembic 迁移承担**。升级必须在「覆盖代码后、重启前」执行一次 `flask db upgrade`（做法见上方通用流程第 4 步）。用 `update.sh` 一键更新**无需手工做**（脚本已内置，且迁移失败会中止、不重启）；**手动升级者务必手工补跑** —— 不跑不会报错，但新增索引不生效、功能不落地。
> 2. **⚠️ 升级前先备份 `blog.db`（两条迁移都有删除动作）**：① `b3f6c1d84a72` 会**删除 `point_log` 里的重复行**（同读者 + 同原因 + 同文章 + 同天只留 id 最小的一条）——这是建唯一索引的必要前提，不去重索引建不出来；② `e5b8c3f17a24` 会把 `react_*` / `ai_summary_*` / `ai_tags_*` 这些 **setting 行**搬到评论 / 文章自己的列上，**然后删除原 setting 行**（含目标已删除的孤儿行）。两处都是「先复制、后删除」，内容不丢，但**务必先备份**。
> 3. **功能改动**：① `point_log` 加 DB 级去重唯一索引 `uq_pointlog_dedup`、`reader.points` 加索引 `ix_reader_points`；② 新增保留策略（`gamify.prune_retention()`，调度线程每日一次）：**reader 永久 / point_log 2 年 / reader_badge 随 reader**；③ 定时发布改为**原子认领**（`app.claim_scheduled_post()`），多个 worker 的调度线程不再把同一篇文章重复发布、也不会重复推送/重复发订阅邮件；④ **Setting KV 治理**（见下条）；⑤ `create_app()` 拆分（510 行 → 35 行，纯重构无行为变化）。
> 4. **Setting KV 治理**：评论表情回应改存 `comment.reactions`、AI 摘要/标签改存 `post.ai_summary` / `post.ai_tags`，**不再占用 setting 表**。原因：setting 有 6 处 `Setting.query.all()` 全表加载（后台每次渲染、天气默认坐标等），UGC 混在里面会随评论/文章数无限增长并被每次全表捞出。对外接口与页面行为**完全不变**。
> 4. **新增环境变量 `BLOG_MIGRATE_ONLY`**：仅供迁移命令使用，让 `create_app()` 跳过建表/超管兜底/设置播种等副作用。**无需手工配置**（部署脚本自动带上）。
> 5. **升级后验证**：`flask db current` 应为 `d4a7f08c2e91`（**历史版本**；当前 head 以 `flask db heads` 为准，见上方 v4.5.0 / v4.7.3 段落）；库中应能查到 `uq_pointlog_dedup` 与 `ix_reader_points` 两个索引；启动日志不再出现「已迁移 … 表」字样（`_migrate_*` 已退役），但**仍会有**「默认勋章播种」相关日志（已拆成独立步骤保留）。

> **v3.23.0（可观测性 + 后台任务 + OAuth 自助解绑 + CI 门禁）升级要点**：**纯后端改动，只需覆盖后端包**（`vue-frontend/` 未动）。
> - **新增运行期目录 `data/tasks/`**（后台任务状态 + 同名任务锁文件，`tasks.py` 自动创建，**无需手动迁移**；`update.sh` 不触碰 `data/`）。
> - **新增可选环境变量 `LOG_LEVEL`**（默认 `INFO`，不设则行为与旧版完全一致；线上排障可临时调 `DEBUG`，排完调回）。
> - **行为变更（需知会）**：① 后台新增「🔑 第三方绑定」页（账号安全项，管理员与普通用户均可见）——可查看/解绑自己的 OAuth 绑定；解绑需输入登录密码（OAuth 建号者输不出随机密码，故不会把自己锁在门外）；② **「立即备份」改为后台执行**：点击后立即返回并在页面轮询进度（含 scp/curl 远程同步最长 300s），完成后列表自动刷新；③ **`/api/weather` 增加进程内缓存**：同参数 10 分钟内返回缓存，上游全故障时回吐过期数据（宁旧勿 502）；④ 游戏上传时的 LLM 审计改为后台执行（结果照旧写回游戏行的 `audit_summary` / `audit_score`，刷新列表可见）。
> - **无新增必填环境变量、无新表、无 Nginx 变更、无渲染版本变化**：升级即覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」；升级后 `grep APP_VERSION config.py` 应为 `3.23.0`。`rebuild_fts.py` **无需**重跑。
> - **CI 变更（仓库侧）**：`ci.yml` 新增前端 `npm audit` 门禁、新增 `codeql.yml`（SAST，非阻断）——不影响部署，仅影响 PR 检查。

> **v3.22.0（安全复审 R94：2FA 闸门 / OAuth 接管 / 隐私外泄修复）升级要点**：**纯后端改动，只需覆盖后端包**（`vue-frontend/` 未动）。
> - **⚠️ 必跑一步**：升级并重启后，**必须**在服务器上跑一次 `python tools/rebuild_fts.py`（或 `cd /www/wwwroot/myblog && /www/server/pyporject_evn/blog_env/bin/python tools/rebuild_fts.py`）。原因：R94.3 在 FTS 写入侧加了 `_indexable()` 闸门，但历史库里**已存在的隐私/回收站文章正文行不会因为改了代码而消失**——不重建，那些脏行仍可被 `/api/search` 命中。`rebuild_all()` 会清空 `post_fts` 只重写通过闸门的文章。
>   - **v3.22.0 起该脚本随后端包分发**：`package.py` 已把 `tools/rebuild_fts.py` 封进 `myblog-backend.zip`（落在解压后的 `$APP_DIR/tools/`），不再需要手动 scp/放置——覆盖后端包（或一键更新）后它就在站点目录里了。脚本路径探测也已兼容「站点布局」与「仓库布局」两种位置，原地就能 `python tools/rebuild_fts.py` 跑起来。
> - **行为变更（需知会）**：① 启用 2FA 后，所有登录入口（含前台 SPA / 后台登录框）都会被会话级闸门拦截到 2FA 挑战页——这是预期的安全行为；② 后台「删除用户」改为**停用**（旧文章归属保留，防 rowid 复用）；③ 若此前有人用 OAuth 按邮箱绑定过账号，升级后下次 OAuth 登录会落到新账号，需在其账号内重新点一次绑定（R94.2 必要取舍）。
> - **无新增环境变量、无新表、无 Nginx 变更**：OAuth/2FA 仍为可选休眠（`OAUTH_*` / `BLOG_TWOFA_ENABLED` 不配则不动）。升级即覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」；升级后 `grep APP_VERSION config.py` 应为 `3.22.0`，`grep 播种失败 gunicorn.log` 无新增。
> - 回滚：无破坏性变更；如需回退，覆盖上一版后端包即可（FTS 脏行回归属「搜到隐私」范畴，必要时再跑一次旧版 rebuild）。

> **v3.21.2（修复勋章播种的多 worker 竞态假警报）升级要点**：**纯后端改动，只需覆盖后端包**。
> - **现象**：v3.21.1 重启日志出现 `默认勋章播种失败: UNIQUE constraint failed: badge.key`，但勋章表数据完好 —— 是 4 个 worker 并发启动的**竞态**（都看到空表、都去插入，后提交的撞键），功能无害但属**假警报**，会掩盖真正的播种失败。
> - **修复**：`seed_badges()` 改为按 key 逐枚幂等；撞键回滚放弃。顺带修掉「表里有任意一行就整体跳过 → 缺的勋章补不齐」的坑。
> - **升级后验证**：重启后 `grep 播种失败 gunicorn.log` 应无新增；`badge` 表仍为 5 行。
> - **回滚**：无破坏性变更。

> **v3.21.1（修复默认勋章未播种）升级要点**：**纯后端改动，只需覆盖后端包**（`vue-frontend/` 未动）。
> - **修的是什么**：v3.21.0 的 `seed_badges()` 写在了 `_migrate_new_tables_v3()` 的 `if need:` 分支内，而 `create_app()` 里的 `db.create_all()` **已经先把新表建好了** → `need` 恒为空 → **勋章从未播种**。线上实测 `badge` 表 0 行：读者能攒积分但**永远拿不到勋章**，且全程不报错。
> - **怎么修**：播种移出条件分支，改为无条件调用（幂等，表内有数据则不插入）。
> - **升级后**：重启时自动补齐 5 枚默认勋章，**无需手工 SQL**。可在服务器上验证：`python -c "import sqlite3;print(sqlite3.connect('data/blog.db').execute('select count(*) from badge').fetchone())"` 应 ≥ 5。
> - **回滚**：无破坏性变更；回退到 v3.21.0 仅失去勋章播种修复。

> **v3.21.0（内容多语言 M1 + PWA + 读者积分勋章 + OAuth + 2FA）升级要点**：**后端与前端都改了 → 两个包都要覆盖**（`myblog-backend.zip` + `vue-frontend-dist.zip`）。
> - **新增 6 张表，全部启动自愈**：`Reader` / `PointLog` / `Badge` / `ReaderBadge` / `OAuthAccount` / `UserTwoFactor`。由 `_migrate_new_tables_v3()` + `db.create_all()` 在应用启动时建表并播种 5 枚默认勋章，**无需手工 SQL、无需 `flask db`、无需 `flask db stamp`**。首次启动日志会打印「已迁移：新建数据表（…）」。
> - **无新增依赖**：2FA 的 TOTP 是标准库实现（RFC 6238），**不需要 `pip install pyotp`**。
> - **无新增必填环境变量**：新增 5 个**可选**变量，不配置则对应功能整体休眠、行为与 v3.20.0 完全一致：
>   - `OAUTH_GITHUB_CLIENT_ID` + `OAUTH_GITHUB_CLIENT_SECRET` → 配置后登录页出现「用 GitHub 登录」；回调地址需在 GitHub OAuth App 登记为 `https://<本站>/api/auth/oauth/github/callback`。
>   - `OAUTH_GOOGLE_CLIENT_ID` + `OAUTH_GOOGLE_CLIENT_SECRET` → 同上，回调 `https://<本站>/api/auth/oauth/google/callback`。
>   - `BLOG_TWOFA_ENABLED=true` → 开放后台「🔐 两步验证」绑定入口（默认 `false` 关闭）。
> - **无需改 Nginx**（历史记录；**v5.11.2 起本条已作废**）：v3.21.0 时 PWA 的 `/sw.js` 与 `/manifest.webmanifest` 落在站点根目录，nginx 现有 `location /` 的 `try_files` 已能正确返回，scope 自动为 `/`。**v5.11.2 已整套移除 PWA**（`sw.js` / `manifest.webmanifest` / `offline.html` / 4 个图标），Nginx 仍无需任何改动；老访客浏览器里残留的 Service Worker 由前端入口的一次性注销逻辑清理。
> - **2FA 密钥依赖 `SECRET_KEY`**：密钥用 `SECRET_KEY` 派生的 Fernet 加密后落库。**若更换 `SECRET_KEY`，已绑定的 2FA 密钥将无法解密**（表现为动态码始终错误），需用户重新绑定 —— 请勿在启用 2FA 后随意更换该变量。
> - ⚠️ **公开积分排行榜会显示登录读者的用户名**（匿名读者显示「读者N」）。如不希望对外展示，可先不启用该入口或改 `myblog/gamify.py::leaderboard()`。
> - **回滚**：无破坏性变更；回退到 v3.20.0 仅失去本版新功能（已建的新表会保留，不影响旧版本运行）。

> **v3.20.0（待办清单批次：工程化门禁 + 异步化 + 可观测性 + 前端 a11y）升级要点**：**本版同时改了后端与前端 → 两个包都要覆盖**（`myblog-backend.zip` + `vue-frontend-dist.zip`）。
> - **新增 `GET /api/health`**：无需登录的存活探针，回 `{ok, version, db}`；依赖不可用返回 **503**。此前项目**没有**任何探活端点，`UPTIME_MONITOR.md` 的监控可以直接打这个地址做机器判定（不再依赖人工体检）。
> - **通知改为异步**：保存/发布文章不再同步等待 Telegram / 企业微信推送（原先每渠道 6s、两渠道齐配最坏阻塞 **12s**）。**行为变化**：调用即返回，外发在后台线程；无应用上下文时（脚本调用）自动退化为同步。线上目前两个渠道**都未配置**，所以体感无变化。
> - **`gunicorn_conf.py` 已入库**（仓库根）：**不在部署包里**，`update.sh` 不会覆盖服务器上那份，日常升级无需关心。详见上文新增的「第 2b 步」。
> - **CI 新增 lint 门禁**（ruff + 债务棘轮 + i18n + 发布公钥一致性）与 **dependabot**：仅影响 GitHub 侧，不影响部署。`npm install` → `npm ci`。**Dependabot 会定期开依赖升级 PR，但不会自动合并** —— `requirements.txt` 的上限是带理由刻意选的，合前需人工复核。
> - **无新表、无新依赖、无新增必填环境变量、无表结构变更、无需 `flask db`。** 新增一个**可选**环境变量 `SEO_AUTO_PUSH`（默认 `0` = 关闭）：设为 `1` 后，文章发布即自动入队推送给已配置凭据的搜索引擎（复用收录控制台的 `enqueue` 限流去重）。默认关闭是为了不烧百度当日推送配额；不设则完全无行为变化。
> - **🔴 Nginx 需要加一行**：本版新增 `GET /feed.atom`（Atom 1.0 订阅源）。nginx 对 `/feed.xml` 用的是 `location =`（精确匹配），所以**必须同步加 `location = /feed.atom`**（原文见上文「第 4 步」的 feed 段落）。**漏了不会报错，只会悄悄返回 SPA 的 index.html**，表现为「订阅器说这个 Atom 源无效」。改完 `nginx -t && nginx -s reload`。
> - **新增 `GET /api/health`**：见上一条。
> - **前端 a11y 变化**（可见的很轻微）：键盘「跳到正文」链接（Tab 首个焦点，平时不可见）；toast 改为**常驻 live region**（读屏可播报 —— 原先给每条 toast 现挂 `role="status"`，而 live region 必须先在 DOM 中存在才会被朗读）；`/docs` 目录高亮的 observer 现在离开页面会释放（修掉一处真实泄漏）；图片灯箱补 `role="dialog"` + **完整焦点陷阱**（Tab 循环、关闭后焦点归还）；**修掉「每页 2 个 `<main>`」**（11 个视图的 `<main>` 改 `<div>`，landmark 语义恢复正确）。
> - **回滚**：本版无破坏性变更，回退到 v3.19.2 会失去 `/health` 与 a11y 修复，其余功能不受影响。

> **v3.19.2（修正百度配额字段名 `remain`）升级要点**：**纯后端改动，只需覆盖后端包**（`vue-frontend/` 未动）。**无新表、无新依赖、无新环境变量、无需改 Nginx、无需 `flask db`**——只需覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」。
> - **改了什么**：百度主动推送的剩余配额字段名是 **`remain`**（生产实测 `{"remain":8,"success":1}`），v3.19.0/v3.19.1 读的是 `remaining` → 剩余配额读不到、写不进 `seo_baidu_quota`，后台「🔍 收录」页的配额栏一直空白。修法：两个字段名都认 + 把 `remain` 加入响应字段白名单。
> - **影响范围（说清楚以免误判严重度）**：只是**配额显示缺失**——`quota` 档（配额耗尽）**一直都能被正确识别**，走的是 `data["error"]` 里 `"over quota"` 那条分支。**不是状态误判，推送功能本身正常**（生产 7 篇全部推送成功）。
> - **升级后自检**：后台「🔍 收录」→ 点一次推送；成功后配额栏应显示「剩余 N」。（在此之前该栏为空属预期，因为要靠一次成功推送才会写入。）
> - 回滚：本版只改字段名读取，回滚到 v3.19.1 仅会失去配额显示，无其它影响。

> **v3.19.1（第三轮复审修复：302 环 + 出站 SSRF + 自检放大面）升级要点**：**纯后端改动，只需覆盖后端包**（`vue-frontend/` 未动，前端包无变化、可不必覆盖）。**本版不强制改 Nginx**（见下第 3 条）。
> - **⚠️ 本版修的是一个正在发生的线上事故，上线后必须复验**：v3.19.0 让**带 `Accept: text/html` 的搜索引擎**与**QQ/微信内置浏览器真人**在 `/post/<slug>` 陷入**无限 302 环**（实测 Googlebot / Baiduspider / QQ 真人 12 次重定向后仍是 302）→ 搜索引擎抓不到正文、真人看到 `ERR_TOO_MANY_REDIRECTS`。复验命令（三者都应 `200` 且 `num_redirects=0`）：
>   ```bash
>   curl -s -o /dev/null -L --max-redirs 12 -w '%{http_code} %{num_redirects}\n' \
>     -A "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)" \
>     -H "Accept: text/html,application/xhtml+xml,*/*;q=0.8" https://<你的域名>/post/<真实slug>
>   curl -s -o /dev/null -L --max-redirs 12 -w '%{http_code} %{num_redirects}\n' \
>     -A "Mozilla/5.0 (Linux; U; Android 12) AppleWebKit/537.36 Chrome/100.0 Mobile Safari/537.36 MQQBrowser/13.0 QQ/9.7.10.43400" \
>     -H "Accept: text/html" -H "Sec-Fetch-Mode: navigate" https://<你的域名>/post/<真实slug>
>   ```
>   预期：Googlebot 得 `200`（可索引壳页）；QQ 真人得 `200`（noindex 可读页，能看到正文）。
> - **行为变化（预期内）**：真人经通道时**不再是 302**，而是拿到 **200 + `noindex,nofollow` 的可读页**（微信/QQ 内置浏览器里的正文照常可读，只是没有 SPA 交互）。这是断掉 302 环的唯一办法；**不影响正常浏览器**（Chrome/Safari 的 UA 不命中 nginx 的 `map`，根本不进通道）。
> - **3. Nginx 可选更新**：核心修复在后端，**不改 nginx 也已生效**。若要顺带补齐抓取方覆盖，把 `map` 更新为上文「第 4b 步」的最新版本（新增 `ShenmaSpider`/`ToutiaoSpider`/`QwantBot`/`SeznamBot`/`Embedly`/`Pinterest`/`Vkshare`/`W3C_Validator`/`Outbrain`/`Nuzzel`/`BitlyBot`/`Line-Poker`/`Facebot`），然后 `nginx -t && nginx -s reload`。**必须保持「nginx 的 UA 集合 ⊆ 后端」**：nginx 放行了后端不认识的 UA 时后端判 `not-crawler` 返回 404（不会成环，但那个抓取方拿不到内容）。
> - **新增限流**：后台「🔍 收录」的**推送**最多 3 次 / 5 分钟，且同引擎有排队批次时拒绝新推送（**百度当日配额用完不可逆**）。批量/单篇连点会被拒，属预期。
> - **自检页变化**：`/admin/seo` 的「通道自检」现在需要**超管登录**（原先匿名可调），判定显示**三档**（可索引壳页 / 可读但不索引 / 不给内容），并在出现 3xx 时明确报警。
> - **⚠️ 服务器 worker 类型的既有事实（记录备查，避免后人误判）**〔v5.14.0 起配置已显式写 `gthread`、`threads = 8`，以下为历史记录〕：宝塔面板生成的 `gunicorn_conf.py` 里是 `workers = 4` + `threads = 2` + `worker_class = 'sync'`；**gunicorn 22.0.0 会在 `threads > 1` 时自动把 worker 升级为 `gthread`**（启动日志可见 `Using worker: gthread`，每个 worker 4 个线程）→ 实际并发槽为 **4 × 2 = 8**。排查「自请求/慢请求占满 worker」类问题时，请按 gthread 而非 sync 判断。
> - 无需 `flask db`（无新表）；无新增依赖、无新增环境变量。

> **v3.19.0（后台「🔍 收录」控制台：主动推送 + 通道自检）升级要点**：**纯后端改动，只需覆盖后端包**（`vue-frontend/` 未动，前端包无变化、可不必覆盖）。**无需补 Nginx 配置**——本版不含任何 Nginx 变更，通道配置仍以 v3.18.9 的「第 4b 步」为准。
> - **覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」**；**无新依赖、无新增必填环境变量**。
> - **⚠️ 新表 `seo_submission` 启动时由 `create_all` 自愈创建，无需 `flask db`**（与 `game` 表同一机制，见 `models.SeoSubmission` docstring 记录的迁移策略）。首次启动日志可见「已迁移：新建数据表（seo_submission）」。
> - **新增一个出网站点**：本版起后台可主动向**百度**（`http://data.zz.baidu.com`）与 **IndexNow / Bing**（`https://api.indexnow.org`）推送文章 URL。这是本项目**唯一允许 http 的出站目标**，且**仅当 host 精确等于 `data.zz.baidu.com`** 才放行（精确比对，非后缀匹配）。**若服务器有出站防火墙/安全组白名单，需放行 `data.zz.baidu.com:80` 与 `api.indexnow.org:443`**；未放行时推送会记为 `fail`（响应 `blocked-host` 或超时），**不影响站点本身运行**。
> - **⚠️ 字体已随包入库**：`myblog/assets/fonts/wqy-microhei.ttc`（5.2 MB，文泉驿微米黑，GPL v2 + 字体嵌入例外）。这修复了 v3.16.0 以来「服务器无中文字体 → 分享卡静默降级成兜底图」的隐患。**升级后必须清两处缓存**，否则仍看到旧兜底图：① 后端 `myblog/data/og_cache/` 全删；② Nginx 代理缓存 `find /www/server/nginx/proxy_cache_dir -type f -delete && nginx -s reload`（宝塔全局 `proxy_cache` 会长期缓存兜底结果，客户端 `Cache-Control: no-cache` 绕不过）。
> - **推送凭据需在后台自行配置**（不随包分发）：进「🔍 收录」页 → 填百度推送 token（百度搜索资源平台获取）与/或 IndexNow key。凭据以 Fernet 密文存 `Setting` 表，**不入包、不入库明文、不回显**。
> - **升级后自检**：后台左下角 `v3.19.0`；侧栏出现「🔍 收录」；进页面点「通道自检」应见 4 个身份判定（其中 **QQ 内置浏览器真人** 与 **Chrome** 两盏灯必须是「拿到 SPA」）；`.png` 分享卡应返回真实卡片而非兜底图。

> **v3.18.9（SEO 爬虫通道修复）升级要点**：**纯后端改动 + 一段 Nginx 配置**（`vue-frontend/` 未动，前端包无变化）。
> - **覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」**；**无表结构变更、无新依赖、无新增必填环境变量**。
> - **⚠️ 必须补 Nginx 配置，否则本轮改动等于没做**：见上文 **「第 4b 步：SEO 爬虫通道」**。若你的服务器此前**已**手工配过一条爬虫规则（`if ($http_user_agent ~* "(bot|spider|crawl|…")` → `rewrite … /api/og/post/$1`），**请用「第 4b 步」的版本替换它**——旧规则有两个问题：① 含宽泛的 `bot`/`spider`/`crawl`，会把 Ahrefs/Semrush 等第三方 SEO 蜘蛛一并放进服务端通道；② 不带 `?seo=1`，后端无法区分「经通道」与「直敲」，会对所有访问者（含百度）下发 `noindex` 并输出指向 API 地址的 canonical → **接通通道反而杀死收录**。替换后记得 `nginx -t` 再 reload，原配置先备份。
> - **行为变化（预期内，且是本轮修复的重点）**：爬虫/社交抓取访问 `/post/<slug>` 从「拿到 `noindex` 的 meta 页」变为「拿到 `index,follow` 的完整壳页（含正文 + canonical + JSON-LD）」；微信 UA 首次能拿到服务端 HTML（此前是 SPA 空壳）；第三人 SEO 蜘蛛不再获得壳页；真人（含 QQ/微信内置浏览器）行为完全不变，仍走 SPA。
> - **升级后自检**：后台「系统诊断」→「搜索引擎 SEO」应显示爬虫通道路由存在；或直接按「第 4b 步」末尾的 4 条 `curl` 命令验证。

> **v3.18.8（修复 v3.18.7 的验签顺序缺陷）升级要点**：**仍需先覆盖部署脚本再做更新**（本轮改的依然是 `update.sh`）。
> - **必须用本 Release 的 `deploy_scripts_v3188fix.zip`**，不要用 v3.18.7 的那个——v3.18.7 的脚本有个顺序缺陷：工作目录 `/tmp/llhhy_update` 跨轮复用且不清校验清单，会把上一轮遗留的 `sha256.txt` 跟本轮的 `sha256.txt.sig` 配对比对，**必然验签失败**（实测首次跑就 BAD；站点不会受影响，脚本在覆盖代码前就被拦住）。
> - 若你从未覆盖过 v3.18.7 的脚本（即服务器上一直是旧版 update.sh），直接用本 Release 的 `deploy_scripts_v3188fix.zip` 覆盖即可，一步到位。
> - **本次更新前后的行为差异**：脚本会自动清理工作目录里的旧清单与旧包，无需你手动 `rm -rf /tmp/llhhy_update`（想手动清也无害）。
> - 其余（签名机制、`RELEASE_PUBKEY` / `ALLOW_UNSIGNED` / `ALLOW_DOWNGRADE` / `GH_MIRROR`、自建发布者流程）同 v3.18.7，见上一节。

> **v3.18.7（更新链 fail-closed + Ed25519 发布物签名）升级要点**：**本轮改的是部署脚本自身**，而 `update.sh` / `deploy.sh` **不在** `myblog-backend.zip` 里 —— 必须**先单独覆盖脚本**。
> - **升级顺序**：① 从本 Release 下载 `deploy_scripts_v3187fix.zip`，解压覆盖 `/www/wwwroot/myblog/update.sh` 与 `deploy.sh`（保持 **LF 行尾**，`chmod +x`）；② 再跑 `bash /www/wwwroot/myblog/update.sh`。顺序反了**不会坏**——旧脚本仍能装上 v3.18.7 的后端代码，只是那一刻生效的仍是旧（fail-open）校验；覆盖脚本后下次更新才走新逻辑。
> - **行为变化（预期内）**：更新**默认要求 Release 带 `sha256.txt.sig` 且验签通过**，否则**终止更新**；不再自动兜底第三方公共镜像（ghfast / gh-proxy / ghproxy）——若你的服务器访问不了 GitHub，请**显式**设 `GH_MIRROR="https://你自己的代理/"`；远端版本不高于本地时不再重复覆盖（同版本收工，更低版本需 `ALLOW_DOWNGRADE=1`）。
> - **可用的环境变量（全部可选）**：`RELEASE_PUBKEY`（换成自建发布者的公钥）、`ALLOW_UNSIGNED=1`（仅调试/过渡期，跳过验签并打警告）、`ALLOW_DOWNGRADE=1`（允许降级覆盖）、`GH_MIRROR`（显式镜像前缀）。
> - **验签依赖**：需要 `cryptography`（本就在 `requirements.txt` 里，无需额外安装）。脚本会优先用项目虚拟环境的 python 验签，找不到带 `cryptography` 的解释器时**终止更新**并提示。
> - **无迁移、无新增必填环境变量、前端产物零变化**（前端未动）。验证：后台左下角 = **v3.18.7**；`bash -n update.sh` 无输出（语法 OK）。

### 自己发版（fork / 自建发布链）怎么用签名
```bash
# 1) 生成（或查看）你自己的发布密钥对；公钥会打印出来
python package.py --gen-key
# 2) 把公钥填进 update.sh 的 BUILTIN_RELEASE_PUBKEY（或部署侧设环境变量 RELEASE_PUBKEY）
# 3) 正常打包（会自动签名，产出 sha256.txt.sig）
python package.py
# 4) 本地三链自检（整文件哈希 / zip 注释内容区哈希 / 发布物签名）
python verify_package_checksums.py
```
> 私钥默认在 `~/.workbuddy/llhhy_release_key`（0600）。**请备份**：私钥丢失后无法再为同一公钥补签名，只能换公钥并同步更新部署侧。
> 换密钥路径：设环境变量 `RELEASE_SIGNING_KEY=<私钥文件路径>`；只想本地调试不签名：`python package.py --no-sign`（这样打出的包会被新版 `update.sh` 拒绝，属预期）。

> **v3.18.6（退役公共 SSR：8 个页面路由改 410 + 删 7 个死模板）升级要点**：**纯后端改动，只需覆盖后端包**（`vue-frontend/` 未动，前端包无变化）。覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」；**无表结构变更、无新依赖、无新增环境变量、无新 Nginx 规则**。
> - **⚠️ 必须整体覆盖后端包**（本轮**删除了 7 个文件**）：`myblog/templates/` 下的 `index.html` / `post.html` / `archive.html` / `archive_timeline.html` / `about.html` / `links.html` / `search.html` 已删除。覆盖式部署**不会删服务器上的旧文件** → 升级后建议手动清理这 7 个残留模板（不清理也无功能影响：已无任何路由渲染它们）。
> - **行为变化（预期内）**：直接访问 Flask 端口（`:8686`）上的 `/`、`/post/xxx`、`/archive`、`/category/xxx`、`/tag/xxx`、`/search`、`/about`、`/links` 现在返回 **410 Gone**（此前返回 SSR HTML）。**公网无感**——这些路径在 Nginx 下本来就由 Vue SPA 兜底，升级前后用户看到的都是 SPA 页面。
> - **不受影响**：`/login` `/register` `/logout`（SSR 认证页）、`/post/<slug>/comment` 与 `/post/<slug>/like`（POST 入口）、`/api/*`、`/admin/*`、`/mcp`、`/feed.xml`、`/feed/comments`、`/sitemap.xml`、`/robots.txt`。
> - **验证清单**：后台左下角 = **v3.18.6**；公网首页/文章页/归档页正常（SPA 渲染）；`curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8686/` = **410**（预期）；`/login` 直接访问 Flask 仍 200；`/api/site`、`/feed.xml`、`/sitemap.xml`、`/robots.txt` 均 200。

> **v3.18.5（第三方独立审计 P0 批次：8 项真实缺陷修复）升级要点**：**纯后端改动，只需覆盖后端包**（`vue-frontend/` 一字未动，前端包无变化、可不必覆盖）。覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」即生效；**无表结构变更、无新依赖、无新增环境变量、无新 Nginx 规则**。
> - **新增文件**（务必整体覆盖，勿只增量拷单文件）：`myblog/templates/_error_base.html`、`404.html`、`403.html`、`500.html`、`error.html`（统一错误页）。
> - **⚠️ 正文渲染缓存会整体失效**：`_RENDER_VERSION` 由 `2` 提升到 `3`（Markdown 表格白名单修复的必然结果）——升级后**首次访问每篇文章会重新渲染一次**（属正常，稍后恢复缓存速度；渲染结果会通过独立连接写回 `post.content_html`）。
> - **行为变化（预期内）**：① 会话失效（改密 / 被踢下线 / 闲置超时）访问非 `/api/` 页面现在**跳登录页**，此前是 500；② 前台表单登录现在正确记录会话版本，**改过密码的用户首次需重新登录一次**（属正常）；③ `/api/review/annual`、`/api/ai/summary/<slug>` 不再返回隐私空间与回收站文章的数据；④ 后台「🤖 AI 摘要」页**仅超级管理员可见**（普通管理员访问 403，侧栏入口对普通管理员隐藏）；⑤ 接口 404 等错误现在返回 JSON（`{"error": "…"}`）而不是 HTML 错误页；⑥ 浏览器路径的 404/500 走新的品牌错误页。
> - **验证清单**：后台左下角 = **v3.18.5**；访问一个不存在的 `/api/xxx` 应返回 JSON 且 `Content-Type: application/json`；浏览器访问一个不存在的路径应看到「页面不存在」错误页（非 Werkzeug 默认页）；任一含 Markdown 表格的文章**表格结构正常显示**；后台「访问统计」页正常；`/api/review/annual` 与 `/api/games` 正常 200。
> - **无需操作**：`myblog/data/blog.db` 不受影响（测试库隔离只作用于本地 pytest，生产无影响）。

> **v3.18.1（超长文件拆分，纯重构）升级要点**：后端内部结构重组 —— `utils.py` → `myblog/utils/` 包（timeutil / render / net / slug / text / security / settings / web）、`admin/posts.py` → `post_editor` / `post_manage` / `post_trash` / `post_history` / `taxonomy`。**公共 API、路由 URL、endpoint、环境变量、依赖、表结构全部不变**（已用逐名 AST 等价性 + 26 条路由守恒 + 99 处 `url_for` 全解析 + 113 passed 验证）。**只需覆盖后端包** + gunicorn「停止 → 启动」；前端包无变化（可不必覆盖）。⚠️ 因内部模块被删除（`utils.py` / `admin/posts.py`），升级务必**整体覆盖** `myblog-backend.zip`（勿只增量拷单个文件）。验证：后台左下角 v3.18.1，各后台页与文章页正常。

> **v3.18.4（补齐核心 i18n）升级要点**：**只需覆盖前端包**（`vue-frontend-dist.zip` —— 改的是 `App.vue` / `store.js` / `components/Sidebar.vue`）；后端仅版本号变化（覆盖亦可）。覆盖后**硬刷新（Ctrl+F5）**。**无迁移、无新依赖、无新增环境变量。**验证：点顶栏「EN」后**导航栏 13 项全英文**（含 回顾→Review / 社交→Social / 游戏→Games）；抽屉里 后台 / 写文章 / 退出 / 登录 / 注册 / 主题 均随语言切换；通知面板（通知 / 全部已读 / 暂无通知）与「回到顶部」亦切换；悬停语言按钮 tooltip 显示「切换语言」。

> **v3.18.3（移除内置插件 page_translate + 恢复核心中英切换）升级要点**：**前后端包都要覆盖**——前端 `App.vue` / `store.js` / `global.css` 恢复了语言切换按钮与 i18n 字典（若只覆盖后端包，前台**看不到**语言按钮）；后端删除插件目录（`myblog/plugins/page_translate/`）与前端远程组件（`myblog/static/plugins/page_translate/`），`ENABLED_PLUGINS` 默认值恢复为空。⚠️ 覆盖式部署**不会删服务器上的旧插件文件**，升级后建议手动删除 `myblog/plugins/page_translate/` 与 `myblog/static/plugins/page_translate/`（含 `__pycache__`）保持整洁——因 `ENABLED_PLUGINS` 已为空，残留文件**不会被加载**、无功能影响。**无迁移、无新依赖、无新增环境变量。**验证：前台顶栏恢复「中 / EN」语言按钮（点击切英文，抽屉底部亦有）；前台**不再**出现「翻译整页」浮层；后台「🧩 插件管理」不再列出 `page_translate`；后台左下角 v3.18.3。

> **v3.17.13（后台备份页移动端重构 + 前台导航图标统一）升级要点**：后端包 + **前端包都需覆盖**（`vue-frontend-dist.zip` 更新了 `App.vue` 导航与 `global.css` 的 `.nav-emoji`）；无迁移、无新增依赖。`backup.py` 新增 4 个统计工具（`fmt_size`/`file_size`/`dir_stat`/`backup_stamp`），`admin/settings.py` 装配 `summary` 给备份页模板。

> **v3.17.12（RSS 聚合超时 + gitignore 兜底）升级要点**：`feed_agg.py` 聚合抓取加 12s socket 超时（防友链源挂起拖死 worker）；`.gitignore` 补纪律零黑名单。**只需覆盖后端包**；无迁移、无前端改动。
> **v3.17.11（全项目审查修复）升级要点**：SSR 文章页 highlight.js 由 bootcdn 改为**本地静态资源**（`myblog/static/vendor/hljs/`，新增 3 个文件：`highlight.min.js` + 两个主题 CSS）；`custom_css` 注入前转义；MCP 写端点限流改 fail-closed；`requirements.txt` 可选依赖补上限。**后端包必须覆盖**（含 `static/vendor/`），前端包无变化。**无迁移、无新依赖要求**（依赖上限仅约束版本区间，已装环境无需重装）。验证：访问任一篇文章（SSR 页）查看代码块是否已高亮（亮/暗主题各一次）。
> **v3.17.10（update.sh 清理旧 assets + 文档页代码高亮修复）升级要点**：`update.sh` 前端覆盖步骤新增「先清 `assets/` 再解压」（防止历史 hash chunk 堆积）；文档页 `/docs` 的 highlight.js 由 cdnjs 动态注入改为**本地打包**（原被 CSP 拦截、高亮从未生效）。**只需覆盖前端包**（后端仅版本号）；无迁移、无新依赖。
> **v3.17.9（复制修复 + 后台移动端 + AI 摘要 + 社交墙独立页）升级要点**：**前后端包都要覆盖**（前端新增 `lib/clipboard.js`、`lib/social.js`、`SocialView.vue` 与路由 `/social`；后台模板改造复制调用、`admin.css` 补移动端规则、`social.html` 加平台预设）。**无迁移、无新依赖**。验证：手机端打开后台「备份配置」与「诊断助手」不再挤压/溢出；任一「复制」按钮（后台媒体库/预览链接、前台代码块/分享链接）可复制并给出提示；后台「AI 摘要」页摘要完整可读；前台导航出现「🔗 社交」，主页出现「找到我」区块，`/social` 卡片墙正常。
> **v3.17.3（评论表情回应 + 访客来源分析）升级要点**：**前后端包都要覆盖**（后端新增 `api/reactions.py`、VisitLog 新列 `referrer` 与 `/api/stats/referrers`；前端新增评论表情条与统计页「访客来源 Top 10」）。**VisitLog 的 `referrer` 列由启动自愈自动添加**（`_migrate_visit_log_table` 幂等补列，重启即生效）——**无需手动迁移**；备用脚本 `myblog/migrate_visit_log_referrer.py`（幂等）仅当自愈失效时手动跑。表情回应计数存 Setting KV（`react_<评论id>`），零表结构变更。验证：评论区出现 👍❤️😂🎉🤔👏 表情条（点击 +1，再点取消）；统计页出现「🧭 访客来源 Top 10」卡（需积累几天外部访问数据）；后台左下角 v3.17.3。**v3.17.3 同版补全「🗺️ 访客地图」**（`/annual` 页，阿里 DataV 合规底图由后端缓存 7 天，无需任何 key；仅省级聚合、不含个人位置；底图不可用时前端自动降级为地域榜）。
> **v5.2.6（视频播放按钮点不动）升级要点**：**前后端包都要覆盖**（本版改的是前端 `vue-frontend/src/views/AlbumView.vue` 的元素查找方式；后端包仅版本号变化，但**版本号变了就必须覆盖**）。
> **v5.2.5（API 文档全量重写 + 视频 Range/全屏浮层两修）升级要点**：**前后端包都要覆盖**（前端改 `AlbumView.vue` 视频卡片与 `DocsView.vue` 文案；后端改两个后台模板的 `pointer-events` 与 `API.md`）。另需确认**生产 nginx 配置**：新增 `location ^~ /static/uploads/` 用 root 直出（Range 原生支持）、`/static/` 加 `proxy_cache off`；改前备份 conf，改完 `nginx -t` → `nginx -s reload`（不 restart）。
> **v5.2.2（编辑器圆角裁切 / 选图格子压扁 / 大文件上传 500）升级要点**：**只需覆盖后端包**（`static/admin.css`、`templates/admin/album_edit.html`、`media_service.py`）；前端包无改动，但会重出。
>
> **① 无迁移**：head 仍 **`b7c2e91a4d63`**。**② 无新依赖、无新环境变量。**
>
> **③ ⚠️ `update.sh` 本身有改动** —— 它靠下载 raw.githubusercontent.com 自更新，而该域名在服务器上**直连被重置**，所以本次部署**必须设 `GH_MIRROR`**（例：`GH_MIRROR=https://gh-proxy.com/`），否则脚本自更新会被跳过、改动不生效（不影响本次代码部署）。
>
> **④ 修了什么**：
> - 写文章页的编辑器工具栏两端按钮被 999px 圆角裁掉（`view-split` 被当成按钮类）；
> - 手机端选图弹层的格子被压到 85px、图片被裁成一条条（grid 行高按 min-content 算）；现在还把每张图的**名字**压在缩略图上，一屏七八张也能分清；
> - **>16MB 的文件走分块上传必然 500**（响应是 HTML，前端报 `Unexpected token '<'`）。根因是 `data/upload_tmp` 属主成了 root。
>
> **⑤ 部署后必须做的一步（只需一次）**：确认分块临时目录属主与 worker 一致
> ```bash
> ls -ld /www/wwwroot/myblog/data/upload_tmp     # 应为 www:www
> chown -R www:www /www/wwwroot/myblog/data/upload_tmp   # 不是就改
> ```
> 本版 `update.sh` 已加 `⑤c 校正 data/ 属主`，以后会自动纠；但**当前线上是靠手工 chown 恢复的**，升级时留意日志里 ⑤c 那行是否显示「属主正常」。
>
> **⑥ 验证**：后台 → 写文章 → 编辑器工具栏左右两端的按钮都在（不缺角）；手机打开相册编排页 → 添加照片 → 格子是正方形、有间距、每张底部有名字；在编排页「📤 上传并加入」选一个 **>16MB 的视频 + 几张小图** → 应全部成功入册，失败时提示是中文而不是 `Unexpected token '<'`。

> **v5.2.4（属主探测拼坏用户名）升级要点**：**只改 `update.sh`**（后端包仍要覆盖，版本号变了）。
>
> **① 为什么连续两个版本都在改部署脚本**：v5.2.2 的「探测 worker 属主」本身有 bug ——
> `ps -o user= --ppid` 返回**每个子进程一行**（4 行 `www`），而 `tr -d '[:space:]'`
> 把**换行也删了** → 拼成 `wwwwwwwwwww`（不存在的用户）→ `run_as` 全部静默降级为 root、
> `chown` 全部失败，**但部署日志仍显示「✅ 全部完成」**。
>
> **② 升级后确认属主探测是对的**（部署日志里必须有这两行，且**不能**有「用户 xxx 不存在」）：
> ```
>   ↳ 探测到 worker 属主: www（master 是 root）
>   ↳ 运行属主: www
> ```
> 若仍出现「用户 xxx 不存在」→ 探测结果无效，本版已加 `id` 校验会作废它并继续兜底，
> 但请检查 `ps` 输出格式。
>
> **③ 升级后复查文件属主**（静默降级过一次就可能有残留）：
> ```bash
> find /www/wwwroot/myblog -user root -not -path "*/data/backup/*" \
>      -not -path "*/.git/*" -not -name "gunicorn.pid"
> ```
> 应为空。`data/backup/` 里的 root 属主文件是**正常的**（备份按原属主保留，便于回滚）。
>
> **④ 验证**：在服务器上 `bash /www/wwwroot/myblog/update.sh` 跑一次，日志应出现
> 「↳ 探测到 worker 属主: www」且**没有**「用户 xxx 不存在」。

> **v5.2.3（部署脚本自更新修复）升级要点**：**只改 `update.sh`**（后端包内容与 v5.2.2 相同，但版本号变了，**后端包仍要覆盖**）。
>
> **① `update.sh` 不在发布 zip 里** —— 它靠「自更新」从同 tag 的 raw 文件拉取。
> 本版修的就是自更新本身：用**相对路径**调用（`cd /www/wwwroot/myblog && bash update.sh`）时，
> 脚本在 `cd "$WORK"` 之后才 `readlink -f "$0"`，会把自身误判成 `/tmp/llhhy_update/update.sh`，
> 于是拒绝替换 → 线上 update.sh 永远停在旧版，**所有脚本类改动都送不到服务器**。
>
> **② 升级后确认脚本真的换掉了**（这一步别省）：
> ```bash
> sha256sum /www/wwwroot/myblog/update.sh    # 应与本仓库 update.sh 的哈希一致
> grep -c "SELF_PATH_ABS=" /www/wwwroot/myblog/update.sh   # 应 ≥ 1
> ```
> 部署日志里出现「✅ 脚本已是最新（与 v5.2.3 一致）」即说明自更新正常。
>
> **③ 备份目录不校正属主**：`⑤c 校正 data/ 属主` 现在只改业务目录，**不动 `data/backup/`**。
>
> **④ 验证**：在服务器上 `bash /www/wwwroot/myblog/update.sh`（**绝对路径**）跑一次，
> 日志应出现「↳ 探测到 worker 属主: www」与「↳ data/ 属主正常（www，backup/ 不校正）」。

> **v5.2.1（相册封面 / 名字同步修复）升级要点**：**前后端包都要覆盖**（后端 `admin/album.py`、`templates/admin/album_edit.html`、`static/admin.css` + 新迁移；前端 `AlbumView.vue` 只改注释，但包会重出）。
>
> **① 有数据迁移**：head 由 `a1c9e4f72b38` → **`b7c2e91a4d63`**（仅数据，**不改表结构**）。`update.sh` 会自动 `flask db upgrade`。
> 迁移把 `album_item.caption` 合并进 `media_asset.title` 后清空 caption —— **覆盖规则是 caption 覆盖 title**，媒体库里手打过的旧名会被相册里最后写的那个名字顶掉（生产一例：`潮州1` → `意溪渡口`）。
>
> **② 无新依赖、无新环境变量。**
>
> **③ 修了什么**：
> - 相册列表页永远显示「无封面」—— 取封面时把**相册 id** 当成媒体 id 去查（两套自增序列，几乎永不相等）；
> - 名字只有一份：编排页改名直接写素材标题，媒体库立刻同步；在媒体库改名，编排页与前台也立刻跟着变。
>
> **④ 验证**：后台 → 相册 → 列表页应看到封面缩略图（不再是「无封面」）；进编排页改某张图的名字 → 回媒体库 → 同一张素材的标题应已变；再回编排页 → 名字仍是刚改的那个。
>
> **⑤ 无需清理**：没有删除模块、没有新增表。
>
> **⚠️ 回滚提醒**：这条迁移**不可逆**（`downgrade` 留空）。回滚代码不会把名字拆回 caption；`update.sh` 升级前已自动备份 `data/blog.db`，需要原数据请从备份取。

> **v5.2.0（媒体库与相册双向打通）升级要点**：**前后端包都要覆盖**。
>
> **① 无迁移**：head 仍 **`a1c9e4f72b38`**。**② 无新依赖、无新环境变量、无数据回填。**
>
> **③ 改了什么（用户视角）**：
> - 相册编排页的选择器里多一个「📤 上传并加入」—— 加照片不用先去媒体库；
> - 媒体库每张素材多一个「➕ 相册」按钮，选相册即可加入，**不用填任何字段**；
> - 媒体库每张素材下面显示「📚 相册名」标签（可点进编排页），没有归属的显示
>   「未加入任何相册」；
> - 相册里图注**留空时前台自动显示素材在媒体库的标题**，不必为「别空着」再抄一遍。
>
> **④ 验证**：后台 → 媒体库 → 任意素材点「➕ 相册」→ 选相册 → 确定 → 卡片上应立刻
> 出现「📚 相册名」标签（不刷新页面）；点进相册编排页 → 「📤 上传并加入」选一张图 →
> 应自动出现在「加入章节」选中的位置；前台打开该相册 → 没写图注的照片应显示素材标题
> 而不是空白。
>
> **⑤ 无需清理**：本版没有删除模块，也没有新增表，直接覆盖即可。

> **v5.1.4（保存相册信息后页面变成 JSON）升级要点**：**只需覆盖后端包**（改 `admin/album.py`）。
>
> **① 无迁移**：head 仍 **`a1c9e4f72b38`**。**② 无前端包改动、无 Nginx / 依赖 / 环境变量变更。**
>
> **③ 修的是什么**：编排页「保存相册信息」是传统表单提交，而 `album_update` 无条件返回
> JSON，浏览器把响应体当页面渲染 → 用户看到 `{"ok":true,"slug":"..."}` 且没有返回入口。
> 改为按 `request.is_json` 分支：表单走 flash + 302 回编排页，fetch 仍收 JSON。
>
> **④ 验证**：后台 → 相册 → 编辑 → 改标题 → 点「保存相册信息」→ 应回到编排页并
> 显示「相册信息已保存」；刷新确认标题已变。故意把标题清空再保存 → 应回到编排页
> 并提示「标题不能为空」，而不是出现 `{"ok":false,...}`。
>
> **⑤ 升级前已被卡住的话**：浏览器后退，或把地址栏改回 `/admin/albums`。
> 数据其实已经保存成功（修复前 `db.session.commit()` 在返回 JSON 之前就执行了）。

> **v5.1.3（媒体选择器弹层关不掉）升级要点**：**只需覆盖后端包**（本次只改 `static/admin.css`）。
>
> **① 无迁移**：head 仍 **`a1c9e4f72b38`**。**② 无 Nginx / 依赖 / 环境变量变更。**
>
> **③ 修的是什么**：相册编排页点「从媒体库添加图片」弹出的选择器**关不掉、刷新后仍在**。
> 根因是模板用 HTML `hidden` 属性隐藏，而 CSS 里 `.album-picker-mask { display: flex }`
> 把它盖掉了（UA 样式表优先级最低）。`admin.css` 末尾加了
> `[hidden] { display: none !important; }` 兜底。
>
> **④ 验证**：后台 → 相册 → 编辑 → 点「从媒体库添加图片」→ 弹层应正常弹出；
> 点「关闭」应立刻消失；刷新后**不应**再出现弹层。
>
> **⑤ 若升级前已被卡住**：浏览器后退回 `/admin/albums` 列表页即可绕开（列表页无此弹层）。

> **v5.1.2（移动端抽屉滚动修复）升级要点**：**只需覆盖前端包**（本次只改前端 CSS）。
> 后端无功能改动，两包一起覆盖也无害。
>
> **① 无迁移**：Alembic head 仍是 **`a1c9e4f72b38`**。**② 无 Nginx / 依赖 / 环境变量变更。**
>
> **③ 修的是什么**：手机端汉堡菜单（抽屉）内容比屏幕高时**划不动**。根因是观感层
> 为圆角裁切写了 `overflow: hidden`（简写，把 `global.css` 里原有的 `overflow-y: auto`
> 一起重置成 hidden）。现在改为「外层裁切 + 头部/底部固定 + 菜单区独立滚动」，
> 顺带修掉滚到底部时关闭按钮被一起滚走的问题；站内通知面板同样被锁死，一并修了。
>
> **④ 验证**：窄窗口（<1280px）或手机打开首页 → 点汉堡 → 抽屉能上下滑；
> 滑到底部时标题与关闭按钮仍在顶部、登录/注册/主题/EN 仍在底部；通知铃铛面板也能滚。

> **v5.1.1（相册正文渲染修复）升级要点**：**前后端包都要覆盖**，但改动只在两处。
>
> **① 无迁移**：Alembic head 仍是 **`a1c9e4f72b38`**（与 v5.1.0 相同），`update.sh` 跑
> `flask db upgrade` 会显示「无事可做」，属正常。**② 无 Nginx 变更、无新依赖、无新环境变量。**
>
> **③ 修的是什么**：相册「行程概览 / 小提示」正文里写 `**粗体**` 会原样露出星号，
> 且段内换行被合并成一行。改为按 `**` 分词渲染（`<strong>` 插值，**仍不用 `v-html`**）、
> 段内换行保留 `<br>`。后台两个输入框的占位提示也改成明确列出支持的写法。
>
> **④ 验证**：后台左下角 `v5.1.1`；打开一个相册，行程概览里写 `**路线**：xxx` 应显示为
> 粗体的「路线：xxx」而不是露星号；多行内容应分行显示。

> **v5.1.0（相册：把素材编排成游记页）升级要点**：**前后端包都要覆盖**。
>
> **① 迁移（本版有）**：新增 `album` / `album_section` / `album_item` 三张表，
> Alembic head 由 `f3b7d2a91c58` → **`a1c9e4f72b38`**。`update.sh` 自动执行；
> **只加新表，不改任何既有表**，媒体与文章数据不受影响。
>
> **② 无 Nginx 变更、无新依赖、无新环境变量**：改完覆盖两包 → gunicorn「停止 → 启动」即可。
>
> **③ 语义变化（需知会）**：前台 `/gallery` 从「全站素材平铺」改为**相册卡片墙**，
> 点进去是 `/album/<slug>` 游记页。此前 `/gallery` 是列表页，读者若存了书签仍能用，
> 只是内容形态变了。**媒体库 `/admin/media` 不变**，仍是素材管理入口。
>
> **④ 升级后没有相册是正常的**：相册需要手工创建与编排（后台「📚 相册」→ 新建 →
> 从媒体库挑素材）。存量素材不会自动变成相册 —— 这与「新表上线后数据是空的」同一条规律。
>
> **⑤ 验证**：后台左下角 `v5.1.0`；侧栏出现「📚 相册」；新建相册后能在编排页
> 添加照片、写图注、建章节；前台 `/gallery` 显示相册卡片、点进 `/album/<slug>` 能看灯箱；
> `flask db current` 为 `a1c9e4f72b38`。

> **v5.0.0（媒体库升级为图床 + 游戏下线 + 前后台统一观感）升级要点**：**前后端包都要覆盖**。
>
> **① 迁移（本版有）**：新增 `media_asset` 表，Alembic head 由 `d9f1a4c7b2e8` → **`f3b7d2a91c58`**。
> `update.sh` 会自动跑 `flask db upgrade`；**只加新表，不改任何既有表**。`game` 表**保留但代码不再读写**
> （游戏板块整体下线），需要清空可自行操作。旧图片由 `sync_from_disk()` 幂等补登记，**升级后媒体库不会变空**。
>
> **② 🔴 Nginx 必加（漏了最难排查）**：
> ```nginx
> client_max_body_size 40m;
> client_body_timeout 120s;
> ```
> 不加的后果：Nginx 默认只放行 **1 MB**，超过的上传被 413 拦在 Flask 之外 ——
> 表现为「转圈后失败」，而**后端日志里什么都没有**。40m 是按「分块每块 8 MB + 表单开销」给的，
> 视频总大小不受此限（走分块）。改完 `nginx -s reload`。
>
> **③ 目录权限**：`data/upload_tmp/`（分块临时目录）需可写，超过 24h 的残留会在每次 `chunk_init` 时自动清。
>
> **④ 可选环境变量**（不设则用默认值 50 / 500 / 2）：`MEDIA_IMAGE_MAX_MB`、`MEDIA_VIDEO_MAX_MB`、
> `MEDIA_DISK_RESERVE_GB`（上传前要求剩余空间 ≥ 文件大小 + 该值，保护 SQLite 不被写满）。
> **小盘服务器建议调低 `MEDIA_VIDEO_MAX_MB`**。
>
> **⑤ 可选依赖**：仅当媒体存储选「对象存储」时需要 `boto3`；未安装会在媒体库页面**明确报错**，
> 不静默降级成本地存储（否则用户以为文件在云上，本地盘被悄悄写满）。
>
> **⑥ 渲染缓存失效**：`_RENDER_VERSION` 4 → 5（正文白名单新增 `video`/`source`），
> 升级后**首次访问每篇文章会重渲染一次**（属正常，随后恢复缓存速度）。
>
> **⑦ 路由变化**：新增前台 `/gallery`、`/api/media/*`、`/admin/upload/chunk/*`、LLM 配置页
> `/admin/ai-summary/llm-config`（**从已下线的「游戏收录」搬来**，AI 摘要一直在用同一套配置）；
> 删除 `/games`、`/games/dev`、`/games/:slug` 与 `/api/games*`、`/admin/games*`。
>
> **⑧ 验证**：后台左下角 `v5.0.0`；后台「🖼️ 媒体库」出现云存储后端面板与分栏归档；
> 前台导航出现「🖼️ 图库」；`flask db current` 为 `f3b7d2a91c58`；
> `nginx -T | grep client_max_body_size` 有值；上传一张 >1 MB 的图片能成功（同时验证 ②）。

> **v3.17.2（后台移动端修复 + 打印优化 + 成就徽章）升级要点**：**前后端包都要覆盖**（后端新增 `GET /api/milestones` 与 `admin.css` 移动端规则；前端含打印样式与 `/annual` 徽章区）。覆盖两包 → gunicorn「停止 → 启动」；**无迁移、无新依赖**。验证：手机端打开后台各菜单（设置 / 写文章 / 媒体库 / 统计 / MCP 服务等）无横向溢出、写文章面板变单列；浏览器打印预览正文干净（无导航/评论/分享）；`/annual` 页出现「🏅 成就徽章」区。
> **v3.17.1（导航 CSS 选择器转义修复）升级要点**：**纯后端修复**（`app.py` 选择器去引号 + 新增回归测试；`vue-frontend/` 未动，前端包无变化、可不必覆盖）。覆盖 `myblog-backend.zip` 后「停止 → 启动」gunicorn 即生效；**无迁移、无新依赖**。验证：后台 SSR 页（如 `/admin/login`）源码中应含 **`html:not([data-theme=dark])`（无引号）**——若仍是 `html:not([data-theme=&#34;dark&#34;])` 说明未生效（该写法 CSS 非法、深色下顶部会白条）。
> **v3.17.0（深色修复 + 动效/无障碍 + AVIF + 年度回顾 + AI 摘要）升级要点**：**前后端包都要覆盖**（前端含大量新样式/指令/新页面，务必覆盖 `vue-frontend-dist.zip` 并硬刷新；后端新增 `api/review.py`、`api/ai.py`，`utils.py` 渲染升级）。**无新表、无迁移、无新增依赖**。⚠️ `_RENDER_VERSION` 1→2 会让正文缓存整体失效——升级后**首次访问每篇文章会重新渲染一次**（属正常，随后恢复缓存速度）。AVIF：仅当服务器 Pillow 编译了 AVIF 支持时自动生成旁路文件（本机 Pillow 12.3.0 `features.check('avif')=True`），不支持则自动跳过、行为与旧版一致。AI 摘要：复用「游戏收录 → ⚙️ LLM 审计配置」的 Base/Key/Model，无需新配置；结果存 Setting（`ai_summary_<id>`），零表结构变更。验证：后台左下角 v3.17.0、**深色模式顶部不再整条白**、后台表格手机端成卡片可读全文、首页 Bento 概览卡、`/annual` 年度回顾页、文章编辑页「🤖 生成 AI 摘要」按钮、上传图片后同目录出现 `.avif`。
> **v3.16.0（主题中心 + 分享卡重做 + 动态 OG/二维码）升级要点**：**前后端包都要覆盖**。后端：覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」；**无新表、无新列、无 Alembic 迁移**（`theme_center`/`og_image`/`api/og` 全部复用既有 `Setting` 表与 `db.create_all` 自愈），无需 `flask db`；`requirements.txt` 新增 `segno`（二维码），升级后务必重进虚拟环境 `pip install -r requirements.txt` 否则 `/api/qr` 500。前端：覆盖 `vue-frontend-dist.zip` 并硬刷新（主题中心依赖新 `index.html` + 分享面板组件）。新增依赖与目录：`myblog/themes.py`、`myblog/api/theme.py`、`myblog/admin/theme_center.py` + 模板、`myblog/og_image.py`、`myblog/api/og.py`、`myblog/static/og-default.png`，后台 `base.html` 新增「🎨 主题中心」导航。验证：后台左下角 v3.16.0、侧栏出现「🎨 主题中心」（实时预览网格 + 自定义 JSON 导入/导出）、文章页「📤 分享到…」SVG 面板、`/api/og/post/<slug>.png` 返回 1200×630 分享卡、`/api/qr` 返回站点二维码 SVG。无新增环境变量、无新 Nginx 规则。
> **v3.15.0（标签治理 / 分享卡片 / 游戏平台）升级要点**：**前后端包都要覆盖**。后端：覆盖 `myblog-backend.zip` → gunicorn「停止 → 启动」；**新表 `game` 启动时 `create_all` 自愈创建，无需 `flask db`**；无新增环境变量、无新 Nginx 规则。内置游戏：在站点目录执行 `python tools/seed_games.py` 一键收录《就是按一下》《就是开车》（等同后台上传的安全链路），也可在后台「🎮 游戏收录」手动上传 zip。前端：覆盖 `vue-frontend-dist.zip` 并硬刷新（/games 系列路由依赖新 index.html）。后台 LLM 审计为可选：需在「游戏收录 → ⚙️ LLM 审计配置」填 OpenAI 兼容 Base/Model/Key。验证：后台左下角 v3.15.0、侧栏「🎮 游戏收录」、前台「🎮 游戏」两枚内置游戏卡、`/games/dev` 文档页。
> **v3.14.0（写作后台大升级）升级要点**：**纯后端改动**——本轮全部代码在 `myblog/` 包内（admin 视图 / 后台模板 / `admin.css` / `script.js`），**前端产物无变化**（`vue-frontend/` 未动，无需覆盖 `vue-frontend-dist.zip`）。覆盖 `myblog-backend.zip` 后「停止 → 启动」gunicorn 即生效；**无 DB 迁移**，无需 `flask db`；无新增环境变量、无新 Nginx 配置。验证：后台左下角版本号 = v3.14.0；左侧出现「📄 文章管理」（原「我的文章」升级为全站管理）与「🖼️ 媒体库」；进「写新文章」可见工具栏 / 分屏预览；编辑未发布草稿可「🔗 复制未发布预览链接」（免登录，24h 有效）。后台静态资源已带版本参数自动破缓存，必要时硬刷新一次。


---

## 第五部分：可选功能总索引

以下功能**全部可选**，不配不影响博客上线。它们从主手册拆出，按需查阅：

| 功能 | 文档 | 什么时候需要 |
|---|---|---|
| 邮件通知（新文章通知订阅者） | [可选功能](../docs/deploy/optional-features.md#邮件设置新文章通知订阅者--后台配置) | 想让订阅者收到发文通知 |
| 友链 RSS 聚合到广场 | [可选功能](../docs/deploy/optional-features.md#友链-rss-聚合到广场博客圈--排错失败原因日志可见) | 想在「广场」显示友链动态 |
| 自动部署（GitHub push → 自动更新） | [可选功能](../docs/deploy/optional-features.md#自动部署github-push--服务器自动更新) | 想 push 后服务器自动拉新版 |
| 访问统计 | [可选功能](../docs/deploy/optional-features.md#访问统计功能说明) | 想看访问数据怎么算的 |
| MCP（AI 远程只读体检 / 远程写文） | [MCP 配置指南](../docs/deploy/mcp.md) | 想让 AI 助手接管运维或写文 |
| 常见问题排查 | [排错必备](../docs/deploy/troubleshooting.md) | 出问题时 |
| 忘记后台密码 | [排错必备](../docs/deploy/troubleshooting.md#忘记后台密码怎么办) | 进不去后台 |
| 云服务器安全组（端口不通） | [排错必备](../docs/deploy/troubleshooting.md#云服务器安全组如果端口访问不通) | 端口访问不通 |
