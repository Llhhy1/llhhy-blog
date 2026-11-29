# gunicorn 生产配置（v3.20.0 起入库）
#
# ## 为什么现在才入库
#
# 线上这份配置是**宝塔面板自动生成**的（`/www/wwwroot/myblog/gunicorn_conf.py`），
# 从来没进过仓库。风险很实在：删站重建 / 换机器时这份文件会凭空消失，
# 而它决定了并发能力与稳定性，且**重建后静默退化**（没人会注意到）。
# 入库后「重建站点」有据可依。
#
# ## 关键事实：这份配置一直是 gthread（v5.14.0 起改为显式声明）
#
# 宝塔生成的原始配置是 `workers = 4, threads = 2, worker_class = 'sync'`。
# 而 **gunicorn 只要看到 `threads > 1`，就会自动把 worker 升级为 `gthread`**
# （config.py 的线程设置文档明说：*"If you try to use the sync worker type and
# set the threads setting to more than 1, the gthread worker type will be used
# instead."*）。启动日志可见 `[INFO] Using worker: gthread`。
#
# → **实际并发槽 = workers × threads**。v5.14.0 之前是 4 × 2 = 8；
#   v5.14.0 起是 4 × 8 = 32（SSE 需要线程，见下方 `threads` 注释）。
# 排查「慢请求/自请求占满 worker」类问题时，请按 gthread 判断；
# 曾有一份第三方审计报告据此误判为「2~3 个 sync worker、两个并发点击即可打挂全站」。
# 详见 `myblog/SECURITY_AUDIT.md` R91。
#
# ## 调参建议
#
# * 机器是 **2 核**（`nproc` = 2）。gunicorn 官方建议 `(2 × 核数) + 1`，
#   据此 4 个 worker 是合理的；再加 worker 只会加剧 SQLite 写锁竞争。
# * `threads` 对**本项目**的意义：多数请求是 SQLite 读 + 模板渲染（IO/等锁型），
#   多线程有收益。v5.14.0 起 `worker_class` 显式写 `'gthread'`（此前写 'sync' 靠 gunicorn
#   看到 threads>1 自动升级，语义隐晦）；两者行为完全一致，显式化只是把规则写明。
# * `timeout = 120` 只对 sync worker 有意义（纵深防御：万一有人把 worker_class 改回 sync，
#   没有它 SSE 会在 30 秒被砍断）。gthread 下由 worker 主循环的心跳维持，长连接不会被它杀掉。
#   注意本项目有几处**同步外网调用**（如 `notify.py` 每个渠道 6s、游戏 LLM 审计 120s），
#   sync 下 worker 超时被 kill 会造成请求 502 —— 这也是 ROADMAP §5.9 把「请求路径内的
#   同步外网调用」列为待还债务的原因。
#
# ## 部署方式
#
# 本文件**不在部署包（`myblog-backend.zip`）里** —— `package.py` 只收 `myblog/`，
# 而这份配置在仓库根。所以：
#   * 首次部署 / 重建站点时，进宝塔「网站 → Python 项目」把 `启动文件` 的
#     `-c` 参数指向本文件（或在项目根放一份副本）；
#   * 日常升级（update.sh）不覆盖它，无需关心。**但当本文件在版本间有变更时（如 v5.14.0），
#     必须先手动同步到服务器再跑 update.sh** —— update.sh 会用服务器上的现役配置重启。

# 项目目录
chdir = '/www/wwwroot/myblog'

# 进程数：2 核机器按 (2 × nproc) + 1 = 5 的官方建议偏保守取 4
workers = 4

# 每个进程的工作线程数（v5.14.0：2 → 8）。
# ⚠️ >1 会让 gunicorn 自动把 worker_class 升级为 gthread（见上文）。
# v5.14.0 起显式声明 gthread 并抬到 8 线程：SSE 实时推送的每条长连接要独占一个线程，
# 2 线程的进程里只要开 2 条连接就再没有线程接普通请求了。
# 线程预算：4 workers × 8 threads = 32 槽；其中每进程最多 4 条 SSE（SSE_MAX_CONNECTIONS
# 默认 4），合计 16 条长连接，另 16 槽留给普通请求。
# ⚠️ 调大 SSE_MAX_CONNECTIONS 必须同步调大 threads —— 二者是同一份预算的两半。
threads = 8

# 启动用户（宝塔 Python 项目默认 www）
user = 'www'

# 启动模式。v5.14.0 起显式写 'gthread'（此前写 'sync' 靠 gunicorn 看到 threads>1
# 自动升级，语义隐晦；SSE 依赖「心跳由 worker 主循环发出」这一 gthread 特性，
# 继续依赖隐式升级等于把长连接的可用性押在一条未写明的规则上）。
# sync 模型下一条 SSE 会独占整个 worker，4 个 worker 被占满即整站无响应。
worker_class = 'gthread'

# 绑定的 ip 与端口
bind = '0.0.0.0:8686'

# 进程文件目录（用于停止/重启服务，请勿删除）
pidfile = '/www/wwwroot/myblog/gunicorn.pid'

# 访问日志与错误日志
accesslog = '/www/wwwlogs/python/myblog/gunicorn_acess.log'
errorlog = '/www/wwwlogs/python/myblog/gunicorn_error.log'

# 日志级别（错误日志级别；访问日志级别无法在此设置）
# debug / info / warning / error / critical
loglevel = 'info'

# 长连接超时（v5.14.0）。gthread 的心跳由 worker 主循环发出、不由请求线程代劳，
# 故 SSE 长连接本不会被 timeout 杀掉；这条是纵深防御 —— 万一有人把 worker_class
# 改回 sync，没有它 SSE 会在 30 秒（默认值）被砍断成「每 30 秒重连一次」。
timeout = 120

# 优雅停机。gunicorn 27 的 gthread worker 收到 TERM 后，会等在途连接（SSE 长连接也算在途）
# 满这个时长才退出；而 update.sh 只等 25 秒就 `pkill -KILL` —— 取 30 秒会让每次部署多停约 15 秒，
# 且必走强杀路径。SSE 客户端本来就会自动重连，所以取 10 秒：既给普通请求收尾时间，
# 又让停机走干净退出路径。
graceful_timeout = 10
