# CHANGELOG 历史归档件（v4.8.4 ~ v4.13.1）

> **归档件**：本文件是 `CHANGELOG.md` 的历史段落拆分快照，不是当前文档。
> **拆分点**：v7.3.0 发版前 CHANGELOG 主文件涨到 202,476 B（上限 200 KB = 204,800 B，仅余 2.3 KB），
> 按「新增版本写进主文件、最老一批历史段落才归档」搬出 v4.8.4 ~ v4.13.1（12 个版本段）。
> 近期版本请回主文件 `CHANGELOG.md` 顶部查看；本文件只保留历史，不再随版本更新。

---

## v4.13.1（2026-10-26）

> 纯文档补丁：清理 `SECURITY_AUDIT.md` 里重复出现的 R127 标题。**无代码变更、无前端变化、无迁移**。

### 修：审计文件里 `## R127` 出现两次

v4.13.0 的排查过程中发现本文件有两个 `## R127 · v4.8.7 …` 标题，但**两处内容并不相同**：

| 位置 | 内容 | 位置是否正确 |
|---|---|---|
| 原第 328 行（在 R128 与 R126 之间） | 只有 3 行结论的**简版** | ✅ 正确 |
| 原第 373 行（落在 R126 之后） | 带 `127.1` / `127.2` 小节的**完整版** | ❌ 破坏了降序 |

所以不能「直接删第二个」——那样会把信息量更大的完整版丢掉。修法是**保留完整版、删简版，
并把完整版放回原先正确的位置**（R128 → R127 → R126）。顺带删掉 R132.5 里那条
「本轮未修的既有文档缺陷」记录，它已不成立。

结果：总标题 23 → 22，R127 出现次数 2 → 1，文件 129067 → 128391 字节。

### 本版未新增审计轮次

按 `blog-release` 的口径，「新增轮次」是**发现安全问题并修复**时才做（v4.12.1 的
「表格对齐 + 审计归档 R101~R110」同样未新增轮次）。本版只有文档去重，无代码、无攻击面变化，
因此不新增 R133，在此说明以免被误当成漏项。

### 验证

- 全文件标题扫描：重复标题 **0**；R127 落在 R128 与 R126 之间，降序正确。
- `tests/test_doc_archival.py` **34 passed**（PAIRS 守卫未受影响）。
- 全量 **1195 passed**。
- 部署包内 `SECURITY_AUDIT.md` 已含清理后的版本（`myblog/` 整目录进包）。

---

## v4.13.0（2026-10-26）

> 由一次「帮我诊断一下博客」引出的两个自身缺陷：站点本身健康（19 维全绿），
> 坏的是**诊断链路自己**——它在拿写操作做能力探测，既让 3/4 的 worker 静默降级，
> 又会在并发时误报「数据库索引损坏、建议从备份恢复」。

### 修：FTS5 能力探测从「写库」改为「只读」

`fts._probe()` 原先用 `CREATE VIRTUAL TABLE _fts_probe USING fts5(...)` + `DROP` + `commit()`
来测 FTS5 是否可用，即**拿一次 DDL 当能力测试**，并把结果按进程永久缓存。两条实测后果：

1. **worker 永久降级。** `app.py` 里每个 gunicorn worker 启动都会走
   `fts.ensure()` → `available()` → `_probe()`，4 个进程同时抢写锁，抢输的拿到异常 →
   结果被写进模块级变量、终身不再重试 → 该 worker 此后所有 `fts.search()` 直接返回
   `None`，搜索永久退化为 LIKE 全表扫描，**且没有任何日志**。
   实测：同一查询连打 10 次 `/api/search?q=Flask`，`engine` 在 `fts5`(3 次) / `like`(7 次)
   之间翻转 —— 4 个 worker 里 3 个已降级。结果条数相同，用户看不出异常，只有性能与
   语义（词元匹配 vs 子串匹配）的差异。

2. **体检误报数据库损坏。** `diagnostics.check_search_index()` 会惰性调到这里，等于在
   「只读」体检里写库。多个连接同时 CREATE/DROP 搅动 `sqlite_master` 时，另一个连接跑
   `PRAGMA integrity_check` 会吐
   `malformed inverted index for FTS5 table main.post_fts`，notes 还写着「建议从备份恢复」——
   照做就是拿一次误报毁掉一个健康的库。
   隔离复现（在 `/tmp` 的库副本上，不碰生产）：1 个写者 60 次检查 **0** 假报，
   4 个写者 60 次里 **2** 次假报（`vtable constructor failed: post_fts`）。

修法：`SELECT sqlite_compileoption_used('ENABLE_FTS5')` 只读编译期选项，不开事务、不建表；
返回 0 时再查一次 `sqlite_master` 里 `post_fts` 是否已存在（老库可能早就建好表），
避免把能用的库判死。已核实生产 SQLite 3.46.1、本机 3.53.1、测试 venv 3.50.4 均返回 1。

### 修：探测失败不再永久缓存

`available()` 改为**只缓存成功**；失败只保留一个有界窗口（`_PROBE_RETRY_SECONDS = 60`），
窗口内不重复探测（避免每次搜索多一次查询），窗口外自动重试。单次瞬时故障不再扩散成
进程级状态。

### 修：把「未编译 FTS5」与「探测失败」分开报

`check_search_index()` 原先一律报「SQLite 未编译 FTS5：站内搜索退化为 LIKE 全表扫描」。
但实测里真正发生的是**探测本身失败**（抢不到写锁），FTS5 明明是好的 —— 这句话会把运维
指向「换一个编译了 FTS5 的 SQLite/Python 运行环境」这种完全无关的动作。

现在按 `probe_code()` 分流：`not-compiled` → 提示换运行环境；`probe-failed` →
明说「这是探测本身失败，多为数据库忙/连接回收，60 秒后自动重试」，并原样带出真实异常文案
（截断到 200 字符：SQLite 异常偶尔会带数据库绝对路径，超管可见但没必要整段外露）。

### 改：`health_score` 对异常维度回传原因

`MCP health_score` 原先只回各维度的 `key/title/status/问题数`，而 checker 走 `except`
降级时「为什么坏」只写进 `notes`（有时真实原因只在 `items[].value` 里，`notes` 只是一句
通用建议）。于是**瞬时错误一消失，根因就永久查不到了** —— 本次就是只看到
`database=error`，得再单独跑一次 `health_overview` 才捞到那句 `malformed inverted index`，
而那时错误往往已经消失。

现在 `status != ok` 的维度会一并带上 `notes` 与出问题的 `items`（正常维度仍不回传明细，
避免 19 个维度把响应撑大）。同一次会话里三次并发 `health_score` 给出 92/95/100 三个分数、
`generated_at` 却是同一秒 —— 这种「评分不可重复」的表现也因此可解释了。

### 验证

- 新增 `tests/test_fts_probe_readonly.py`（8 条）：在 `before_cursor_execute` 上挂事件
  收集实际执行的 SQL，断言 `_probe()` 期间**不含任何 DDL/DML**；断言探测后
  `sqlite_master` 一字不动、无 `_fts_probe` 残表；断言失败在窗口外会重试、成功会缓存；
  断言两种失败口径不互相污染；断言 `health_score` 会带出原因。
- **变异验证 4/4**（把修复逐个回退，对应测试必须变红，复原回绿）：
  ① 失败永久缓存 → 红；② 探测改回 DDL → 红；③ 体检口径退回「一律未编译」→ 红；
  ④ `health_score` 不回传 notes/items → 2 条红。
- 全量 **1195 passed**（352 秒）。后端改动，前端包无变化。
- 生产侧复核：独立只读连接连跑 3 次 `integrity_check` + `quick_check` 全 `ok`，
  `post_fts` 13 条与 13 篇文章一致，无 `_fts_probe` 残表 —— 确认真实数据一直健康，
  那句「索引损坏」纯属并发误报。

---

## v4.12.1（2026-10-25）

> v4.12.0 的部署因服务器直连 GitHub 下载超时（3.3 MB 的包两次都在 2.2~2.9 MB 处断开）未上线，
> 本轮把用户报的表格对齐问题一并带进来，重走镜像部署。

### 修：访问统计页「数值列表头与数据对不上」

现象：最后三张卡（来源渠道 / 设备分布 / 浏览器分布）的表头「次数」贴在列左边，
而数字贴在列右边，中间空出一大片。

根因：`.rank-count` 让**数据**右对齐，但 `<th>次数</th>` 继承的是 `.stats-table th` 的
`text-align: left`；表格是 `table-layout: auto`，当第一列内容（域名 / 浏览器名）较长时，
中间这列会被拉宽，于是同一列里的表头与数字分居左右两端。另外 `.stats-table` 的
`th:last-child` / `td:last-child` 都右对齐，所以「占比」列一直是对的 —— 只有
**夹在中间的数值列**中招，这也解释了为什么只有这三张卡明显。

修法：给中间数值列引入 `th.num` / `td.num`，表头与数据统一右对齐，
并用 `width: 1% + white-space: nowrap` 把它收窄到内容宽度（剩余宽度让给第一列）。
环比表的「本期 / 上期」同属数值列，一并统一，避免同一页一半右一半左。

### 修：≤900px 时整页表格表头错位（同一根源的另一半）

`admin.css` 在 `≤900px` 给 `.stats-table` 设了 `display: block` 来实现横滚，
但 `display: block` 会让 `thead` / `tbody` 各自成为「匿名表格」—— 列宽分别计算，
**表头与数据必然对不齐**。改为在移动端恢复 `display: table`，把横滚交给
`.stats-card` 容器（`.stats-page` 作用域内，不影响诊断页等其他使用方）。

### 验证

- 用真实 CSS 搭静态验证页（与模板同一份内联样式 + `admin.css` + `tokens.css`），
  逐列比较「文本边缘」而非元素左边界：三张表全部 `表头[L83 R792 R1197] == 数据[L83 R792 R1197]`。
- 390px 视口：`display` 回到 `table`，`scrollWidth == innerWidth == 390`（无横向溢出）。
- 全量 1184 passed。

---

## v4.12.0（2026-10-25）

### /docs 页修正与重做（前台 API 文档）

**修**
- **版本号写死在模板里**：正文写「当前版本基于 v3.8.7」，而线上已到 v4.11.0 —— 落后三个大版本。
  改为运行时取 `GET /api/health` 的 `version`（公开接口，只回 ok/version/db），
  取不到就渲染「—」，**不再回退到任何写死的字符串**。顶栏也加了版本徽标。
- **「覆盖全部 JSON 接口」是不成立的承诺**：实际文档详列的只是前台接口，而
  `/api/mobile/*` 74 条、`/api/og/*` 5 条、`/api/qr` 等均未提及。
  改为如实分层说明，并新增「其他接口 More」一节：分享卡 / 列表页壳页 / 二维码 / 通道自检
  逐个给边界条件，管理类 74 条按 12 个分组列表（不逐条抄，指向 `API.md`）。
- **锚点落点被顶栏遮住**：`scroll-margin-top` 原为 20px，而站点头是 sticky 58px，
  点目录后标题正好藏在顶栏下面。改为 74px（移动端 68px），h3 另给 82px。
- **复制按钮从来没有样式**：它是 `onMounted` 里 `document.createElement` 出来的，
  拿不到 scoped 的 `data-v` 属性，因此 `.copy-btn { … }` 编译成 `.copy-btn[data-v-x]`
  永不匹配 —— 线上一直是代码块左下角一段无样式裸文字（靠截图才发现）。
  改用 `pre :deep(.copy-btn)`；同时给 `pre code` 加右内边距，长代码首行不再被按钮压住。

**改（UI）**
- **颜色全部改为设计令牌**：原样式是整套硬编码色（`#3b82f6` / `#e5e7eb` / `#f8fafc`…），
  与全站 tokens.css 两套体系 —— 后台改主题色后这页仍是蓝的，深色模式要靠 20 多条
  `[data-theme="dark"]` 逐条覆盖。现统一走 `--accent / --border / --surface-* / --text-*`，
  换主题色跟着变，深色模式基本无需单独写。
- **两个目录不再互相抄**：左栏列章节、右栏原来把每节 h1 又列一遍（前几条完全重复），
  现在右栏只显示**当前章节的小节**并随滚动替换，与左栏形成互补关系；
  目录高亮由 IntersectionObserver 改为按位置判定（顺带让 v3.20.0 那个
  「observer 从不 disconnect」的泄漏从结构上消失，只剩一个 scroll 监听且卸载时摘除）。
- 侧栏新增**文档内搜索**：既匹配章节名，也匹配该节正文（可搜端点片段如 `mobile`、`slug`），
  命中数与空结果都有提示。
- 端点行、表格、代码块改用同一套间距节奏；方法徽标补齐 PUT/PATCH/DELETE；
  纵深色用 `--on-accent` 双向适配（暗色下亮底配深字，亮色下深底配白字）。
- 表格桌面改回 `table-layout: auto`（原来固定布局把「路径 / 说明」两列拉成 50/50，
  长度差一倍的两列被强行等宽）；窄屏仍用 fixed + 强制换行防撑破。
- 移动端侧栏由「200px 高的纵向滚动块」改为**横向滑动 chip**（`display: contents` 让
  链接直接进入 flex 行，不改模板）；新增回顶按钮（长文档实用）。
- 移动端横向溢出修复：纵向 flex 下必须把桌面为三栏短栏写的 `align-items: flex-start`
  复位成 `stretch`，否则正文按内容宽度撑开，整页被拉宽到 1245px、文字被切掉（实测）。

---

## v4.11.0（2026-10-25）

后台 UI 统一 + 诊断能力扩展。一句话概括：把「后台每个页面各写一套样式」收成一套组件层，
同时把体检从 **12 个维度扩到 19 个**、给 MCP 补上能直接用的三个工具。

### 一、后台统一组件层（`admin.css` +486 行）

此前「统一美化」只停留在各模板自己内联 `<style>`，同一件事（页面说明、空状态、徽标、
按钮尺寸）在每个页面写法都不同；更严重的是有**一批类名从未被定义**
（`.hint-block` / `.section-sub` / `.empty-tip` / `.row-off` / `.inline-details` /
`.entry-edit-form` / `.btn-danger` / `.btn-sm` / `.tag` / `.stats-sub` / `.ann-form-row`）——
模板写了等于没写，浏览器按裸标签渲染。**这才是「几个后台页面看着不像一套」的真实原因。**

本版把它收成后台**唯一**的组件真相源：

- 结构类：`.page-head`（标题 + 右侧操作）/ `.card` / `.toolbar` / `.field` / `.kv-list` / `.empty`
- 补齐上述历史欠账（同名保留，不改模板的 data 契约）
- 徽标体系统一为 `.tag` + 语义变体（`.tag-up/-down/-flat/-warn/-info`）
- 全部走 `tokens.css` 变量，暗色只补「品牌彩色底」这一层

### 二、表单控件统一基座

组件层解决的是「类名欠账 + 容器内宽度」，但它是**按容器类**生效的，没有一条全局控件
外观规则——没落进 `.field` / `.edit-form` / `.inline-form` 的控件（筛选栏、工具栏、
卡片里直接放的输入框）拿到的是浏览器默认样式。

新增一节 `:where()` **零特异性**全局控件基座：`input`/`select`/`textarea` 的
border / padding / radius / focus-visible 光晕 / disabled / readonly / placeholder，
外加 `checkbox`/`radio` 的 `accent-color`、`file` 的 `::file-selector-button`、`color` 的
尺寸。特异性为 0，所以既有的 `.edit-form input` 等规则**仍然优先**，不改任何现有视觉。

同时把「新建表单」统一到 `.field` + `.field-label` + `.field-hint` 范式（有可见标签，
不再用 placeholder 兼作标签）：`用户管理` 新增用户卡、`外部入口` 添加卡片。
⚠️ **刻意不统一**的地方：筛选栏（`.toolbar`）、表格行内操作（`.row-ops`）、
行内编辑浮层（`.inline-details > .entry-edit-form`）保持紧凑布局——套 `.field` 会撑破表格。

### 三、修复：访问统计页的样式越权（两个真 bug）

`stats.html` 的页面级 `<style>` 里有 13 个选择器**没有作用域前缀**，其中两个是全局类：

- `.tag` —— `announcements` / `bot_guard` / `email_settings` / `feed_diag` / `games`
  五处都在用，被这一页的定义覆盖，徽标样式全站走样；
- `.card-head` —— `admin.css` 有全局版本（带 `surface-2` 背景与 `14px 20px` 内边距），
  被这页的定义覆盖，所有卡片的头部一起变形。

已全部补上 `.stats-page` 前缀（13 处），页面样式不再外溢。

另修 `var(--muted)` —— 这个变量在 `tokens.css` 与 `admin.css` 里**都不存在**，
两处共用的结果是深色模式回退到硬编码 `#888`，文字糊在深色背景上。改为 `var(--text-muted)`。

### 四、全站体检：12 → 19 个维度

新增 7 个 checker：`plugins`（插件加载/启停状态）、`search_index`（FTS 索引一致性）、
`scheduler`（定时任务）、`outbound`（出站安全层）、`content_quality`（内容质量）、
`disk`（磁盘）、`mcp`（MCP 端点自检）。

**顺带修掉一个静默 bug**：体检页模板读 `sec.rows`，而 12 个 checker 里 10 个只返回
`items` → Jinja 取到 Undefined（falsy）→ **明细表恒不渲染**，页面只剩标题、徽标和 notes。
现在 `_normalize()` 双向补齐 `items` / `rows` 两个别名（这是「修 bug」不是「加功能」，
两半是同一个 bug）。

### 五、MCP 同步：新增 3 个工具

| 工具 | 用途 |
|---|---|
| `health_score` | 0-100 分 + 19 维状态一览，不含明细（先判断「整体多糟」） |
| `issues` | 跨维度问题清单，按严重度排序，每项含 key/dimension/value/level |
| `run_check` | 只跑单个维度，返回**全部明细**（不裁剪，含正常项实际值——排障时正需要看这些） |

`run_check` 的 `check` 取值由 `diagnostics.CHECKS_BY_KEY` 驱动，新增 checker 会自动可用。
权限面无变化：仍只读、仍需 `MCP_AUTH_TOKEN`、仍按客户端 IP 限流 60/分钟。

### 六、其他

- 10 个后台模板改造：`announcements` / `base` / `email_settings` / `feed_diag` / `games` /
  `mcp_services` / `moments` / `nav_entries` / `seo` / `settings`
- 新增 `tests/test_diagnostics_v4110.py`（184 行），`test_mcp_diag.py` 补 83 行
- 全量 **1181 passed**（v4.10.1 时 1154）
- **无迁移、无表结构变更**

## v4.10.1（2026-10-25）

**热修**：v4.10.0 上线后实测发现列表页壳页被 CDN 缓存，导致**真人看到无样式壳页**。

### 缺陷与根因

- 现象：`https://www.llhhy.cn/archive` 真人访问返回 11038 字节的壳页（无 `<div id="app">`、无导航样式），
  而 `/archive/`（带尾斜杠）、`/category/x`、`/tag/x` 正常返回 SPA；直连源站（`127.0.0.1` + `Host` 头）
  也完全正常 —— 说明**源站 nginx 逻辑正确，问题出在回源之后的缓存**。
- 证据：响应头 `eo-cache-status: HIT`、`age: 151`、`cache-control: public, max-age=300`。
- 根因：壳页与真人 SPA 是**同一个 URL 的两种表示**，只靠 `Vary: User-Agent` 区分。而 `Vary` 只是建议，
  **EdgeOne 实测不按它分桶** —— 爬虫先抓一次 `/archive`，接下来 5 分钟所有真人都拿到那张壳页。
- 这是 v4.10.0 引入的新问题（此前只有文章页壳页，且真人流量一直在刷它，掩盖了窗口期）。

### 修复

`api/og.py::_shell_headers` 的 `Cache-Control` 由 `public, max-age=300` 改为 **`no-store`**
（文章页与列表页壳页统一）。理由：**同一个 URL 有两种内容，就不能允许中间层缓存** ——
`Vary` 挡不住不守规范的 CDN / 反向代理 / 公司网关。

代价是爬虫每次回源：列表页本地 5~52ms，文章正文有 `content_html` 缓存，可忽略；
而真人看到壳页是不可接受的事故。

### 测试

新增 2 条断言（文章页 / 列表页各一条）：`Cache-Control` 必须含 `no-store`，且**不得**出现
`public` / `max-age`（只查前者的话，`public, max-age=300, no-store` 这种自相矛盾写法会假绿）。
变异验证：把 `no-store` 改回原值 → 两条同时变红。

## v4.10.0（2026-10-25）

按 `ROADMAP.md` §3.1 剩余待办做的第二轮升级（4 项功能 + lint 债务减半）。安全审查见 `SECURITY_AUDIT.md` R129。

### 一、推送配置进后台（含出站 SSRF 加固）· 安全前置先做

`TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` / `WECOM_WEBHOOK_URL` 此前只能写 `.env` 再重启，
现在后台「推送设置」页可配（`/admin/push-settings`，**仅超管**）：凭据 Fernet 加密落库、
页面只回显掩码、留空=保持不变、要清空须显式勾选，另有「保存并发送测试推送」做真实连通性校验。

⚠️ **落地前先补了 `notify._post_json` 的出站防护**（R128 §128.3 开列的前置条件）：
改走统一出站层 `outbound.open_url()` —— https 白名单 + 公网解析 + **IP pinning**（防 DNS
rebinding）+ **禁跟随 3xx**（防「公网 302 → 内网」）。若不做这一步，后台化就等于给每个后台
账号开一个直连内网的 SSRF 出口。另：`OutboundRejected`（配置错误）**不再重试**，避免白耗 7 秒
并把真错误埋进 3 条重复日志。

### 二、SPA 列表路径的服务端 SEO meta

`/archive`、`/category/*`、`/tag/*`、`/series/*`、`/about`、`/links` 此前对爬虫是一张
**共用站点级默认 meta 的空壳**（所有列表页同一个标题、同一段描述、无实质内容）。
新增 `/api/og/page/<path>` 出口，渲染带真实文章列表的壳页（title / description / canonical /
OG / CollectionPage JSON-LD），爬虫经 nginx rewrite 进入，真人照旧走 SPA。

- 可见性口径与前台列表**完全一致**（草稿/定时/回收站/隐私一律不出现）。
- **不认识的路径一律 404 + noindex**，绝不给通用兜底页（否则等于开放无限重复 URL）。
- 闸门与文章页共用 `_shell_gate()`，判定只写一份（这类逻辑漂移的表现是「收录静默归零」，最难排查）。
- 部署需在 nginx 加一段 `location ~ ^/(archive|about|links|(category|tag|series)/[^/]+)/?$`，
  见 `deploy_guide.md` 第 4b 步 ②。

### 三、移动端第二批「数据与设置」（D8.3 ②）

新增 7 组 JSON 端点（`api/mobile_ops.py`）：统计多维报表（含日趋势 / 设备 / 浏览器 / 来源）、
审计日志、备份列表、站点设置（白名单只读）、收录概览、证书状态、用户列表 + 改角色。

**权限逐条对齐后台页面**（D8.3 明确要求重新判，不沿用「管理员可读」）：除统计报表对齐
`admin.stats` 的 `@admin_required` 外，其余六组全部**超管专属**。PII 收口照旧：邮箱遮敏、
审计 `payload` 不返回、设置走白名单。**刻意不做**备份触发（含 300s 远程同步）与设置写入。

> D8.3 ①「前台浏览」是原生 App 侧界面，不在本仓库范围。

### 四、`update.sh` 版本号解析加固

两处 `grep -oE 'APP_VERSION *= *"[0-9.]+"'` 强绑字面格式，改单引号 / 带 `-rc1` / 加行尾注释
都会静默失配；而它用在「覆盖后校验」，失配时 `fail_exit`「版本号校验失败」会把人引向
「zip 没覆盖成功」的错误方向。改为 `read_app_version()`（python 解析优先、正则回退），
并把**「解析不到」与「版本不符」分开报错**。

### 五、lint 债务 472 → 241（-49%）

| 规则 | 前 | 后 | 处置 |
| --- | --- | --- | --- |
| F401 未使用导入 | 118 | 0 | **真删**死代码；`api/__init__.py`（注册式导入）与 `api/common.py`（再导出契约）逐条核实后加 `noqa` + 理由 |
| S110 try-except-pass | 60 | 0 | 逐条确认**全是刻意忽略**（可选依赖 / 清理动作 / 旁路信号），按语义分类登记理由 |
| SIM | 27 | 0 | 改用 with / 三元 / 合并条件（`open(...).read()` 全部改上下文管理器） |
| T20 print | 21 | 0 | 全在 CLI 脚本（`backup.py` __main__ / `migrate_*.py` / `tools/seed_games.py`），print 就是其输出接口 |
| ARG 未用参数 | 8 | 0 | 全是路由/回调签名参数，不能改名或删除 |
| BLE001 盲捕获 | 241 | 241 | **本轮不动**：逐条具体化需要业务判断，改错会让应有的兜底失效。留作后续专项 |

基线已 `--update` 收紧到 241。

### 六、其他

- `deploy_guide.md`：第 4b 步补列表页 rewrite 片段；升级要点加 v4.10.0。
- 全量测试 **1200+ 项通过**；四处变异验证实测变红（详见 R129 §129.6）。

## v4.9.0（2026-10-24）

按 `ROADMAP.md` §3.1「真·待办」做的一次**功能升级**（6 项落地 + 3 处文档过时描述修正 + 棘轮收紧）。
一句话概括：把升级地图里**还没有真正做完**的小项一次补齐，其中两项此前被误判为「没做 / 成本很高」。

### 一、设备 / 浏览器分布（新）

后台「访客统计」新增**设备分布 TOP** 与**浏览器分布 TOP** 两张表（最近 30 天，含占比）。

- 落地方式：给 `visit_log` 加 `device` / `browser` 两列（Alembic 迁移 `d9f1a4c7b2e8`），**没有新建表** ——
  升级地图原写「需新表」是过时判断，`utils.parse_device()` 早就存在，补两列即可直接 GROUP BY。
- **隐私收口**：只存解析后的粗分类（`手机` / `Chrome`），**不落原始 UA**。
  原始 UA 含设备型号与系统小版本，可指纹化；这与 `referrer` 只存 origin 是同一条原则。
  测试里有反向断言守着（型号串 `SM-S918B` 不得出现在任何一列）。
- 空串（v4.9.0 之前的老访问）**不参与聚合**，否则会聚成一大坨「未知」把真实分布压扁。

### 二、推送指数退避重试

`notify_new_post` 各渠道此前失败**完全静默**（只记一条 warning，运营侧无人知晓新文章没推到群里）。
改为 **1s / 2s / 4s 退避重试 3 次**，只在**全失败**时才记日志（中间失败的堆栈是噪声）。
重试跑在既有后台线程里（v3.20.0 起就不在请求路径上），单渠道最坏多耗 7s 不影响前台。
`sleep` 做成可注入参数，单测不必真等 7 秒。

### 三、留言墙敏感词过滤（补缺口）

评论侧自 v3.0.0 就有 `comment_spam_keywords` 过滤，**留言墙一直没有** —— 同样匿名可提交、
且直接公开展示，暴露面其实更大。属「改了一处忘了另一处」的规则漂移。

修法是抽公共函数 `api/common.py::find_spam_hit()`，评论与留言**共用同一份词表与匹配语义**，
从此不可能再漂移。已做变异验证：摘掉留言侧过滤后测试必须变红。

### 四、搜索历史（纯前端）

搜索页新增「最近搜索」胶囊：localStorage 记最近 10 条，可点击重搜、单条删除、一键清空。
零后端、零表结构变更 —— 搜索词属本机浏览痕迹，没有理由上报服务器。
全函数 try/catch（Safari 无痕模式下 `setItem` 会抛错，不能因此让搜索页挂掉）。

### 五、内容日历（后台）

后台新增 `/admin/content-calendar`：月历视图聚合**草稿 / 定时发布 / 已发布**，
按归属日期铺到日历格子上，点标题进编辑页。归属日期 = 有定时时间用定时，否则用创建时间（均显示北京时间）。
带渲染测试守着（Jinja 子模板 block 外内容不渲染，项目已踩过一次）。

### 六、分享卡片模板库

后台「站点设置」新增**分享卡片模板**下拉，4 套：经典渐变 / 微信方图 / 深色极简 / 暖色纸感。

- **微信方图（800×800）是这次最值得做的一项**：微信会把 og:image **裁成正方形**，
  1200×630 横图两侧会被切掉、贴边标题只剩半截 —— 所以单独给一套方图模板。
- 主色优先级：**站点自定义主题色 > 模板默认色**；classic 默认色沿用 `#1a73e8`，升级前后默认表现一致。
- ⚠️ **缓存 key 必须含模板名**：classic 与 wechat_square 默认主色**故意相同**、只有尺寸不同，
  若 key 只按 accent 算，换模板会命中旧缓存吐回横图，且缓存命中时**没有任何日志** —— 已配专项测试。

### 七、升级地图 3 处过时描述修正

瘦身后的 `ROADMAP.md` 里有 3 条与代码实际不符，一并改正（避免后人照着错误描述重复劳动）：

| 条目 | 原描述 | 实际 |
| --- | --- | --- |
| 来源渠道 referer | 需新列、隐私待定 | **v3.17.3 已做**（`referrer` 列 + `_top_referrers()` + `/api/stats/referrers`） |
| 评论审核增强 | 敏感词 + 验证码都缺 | **验证码 v3.2.0 已做**（含独立设置页），仅敏感词缺 |
| 版本号多处复制 | 5+ 处副本 | 只有 `config.py` 一处权威源，其余 8 处是 `import` **引用**；真风险仅 `update.sh` 正则强绑字面写法 |

### 八、lint 棘轮收紧

本轮改动一度引入 +3 债务（SIM102 嵌套 if、F401 未用 `pytest`、`Setting` 导入因改用
`find_spam_hit` 后失去唯一使用点），已逐条**真修**（不是抬基线）。
债务 475 → **472**，基线同步 `--update` 压到 472 锁住改善。

### 兼容性

- 新增 1 个 Alembic 迁移（`d9f1a4c7b2e8`），`device` / `browser` 均为 `NOT NULL DEFAULT ''`，历史行不受影响。
- 新增后台页 `/admin/content-calendar`（`@login_required`）与设置项 `og_template`（留空 = 经典渐变）。

## v4.8.7（2026-10-24）

纯前端呈现打磨（后台访客统计页「表单数据」展示）：**无逻辑 / 无安全面变化，仅 CSS**。

### 一、数据表（`.stats-table`）统一美化

上一轮只美化了卡片 / KPI / 进度条 / 标签，但多张**数据表**仍是浏览器默认表格渲染
（`.stats-table` 在 `admin.css` 里仅有一行 `overflow-wrap`，无表头 / 边框 / 数值强调样式）。本轮补齐：

- 表头：小号弱化字、底部分隔线、禁止换行；数值列表头右对齐。
- 单元格：内边距、细分隔线、行 hover 高亮（accent 极浅底色）。
- **数值列**：右对齐 + `tabular-nums` 等宽数字 + accent 强调色，长数字不再左对齐发飘。
- 「区间访客数据」指标表加 `metrics` 类：PV/UV/真人/爬虫等数值放大到 18px 渐变描边，成视觉重点。
- 环比表的 `.tag-up / .tag-down / .tag-flat` 涨跌徽章**此前全局未定义**（裸文字），
  本轮在 `.stats-page` 作用域内补上绿涨 / 红跌 / 灰平三色胶囊。

全部限定在 `.stats-page` 作用域（`admin.css` 里诊断页用的 `.stats-table` 不受影响），
暗色主题同步适配。模板新增 `tests` 已含渲染用例（5 passed）。

## v4.8.6（2026-10-24）

三件事：**历史脏数据清理（数据操作，已在线上完成）+ 后台「常搜词汇」重置按钮 + 访客统计页 UI 美化**。

### 一、历史 `visit_log` 脏数据清理（线上数据操作，本次发版前已完成）

**背景**：站点套 EdgeOne 之前（v4.8.5 才接真实访客 IP 还原），`visit_log` 长期被 CDN 回源节点 IP 污染。发版前已整体备份并清空：

- 备份：`/www/wwwroot/myblog/data/blog.db.bak_before_visitlog_clear_20261024_172109`（5.1MB，已 `chown www:www`）。
- 清空前 **4722 行**（created_at 2026-08-25 ~ 2026-10-24）→ 清空后 0 行。
- **`search_log` 未动**（仅清访问日志，热搜词保留）。
- 清空走 `PRAGMA busy_timeout=60000` + `BEGIN IMMEDIATE` + 重试，规避 gunicorn 持 WAL 写锁导致的 `database table is locked`。

> 为什么不按「IP 段」删：用户的真实设备 IP（`116.16.142.74`）也落在 `116.16.x.x` 段内，
> 按段删会误杀真实记录。故采用「整体备份 + 整体清空」而非前缀过滤。

### 二、后台「常搜词汇」重置按钮（超管专属）

`myblog/admin/stats.py` 新增路由 `POST /admin/stats/reset-searches`：

- 权限：`@login_required` + `@super_required`（与既有 `/admin/audit-logs/clear` 同网关）。
- 防护：CSRF 由 `app.py` 全局 `before_request` 钩子统一校验（表单携带 `csrf_token`）；无 token 直接 403，且**不清数据**（`tests/test_stats_reset_searches.py` 正反双向覆盖）。
- 行为：`SearchLog.query.delete()` 全清空 → `log_audit("clear","search_log",...)` 落审计 → flash 提示 → 跳回 stats 页。
- 模板：`templates/admin/stats.html` 的「常搜词汇」卡片加 `card-head` 布局 + 重置按钮（带 `onsubmit` 二次确认）。

### 三、访客统计页 UI 美化

`templates/admin/stats.html` 大幅扩展 `<style>`，全部限定在 `.stats-page` 作用域（不影响其它后台页），并兼容明暗主题：

- 卡片柔和阴影 + hover 上浮 + 顶部渐变描边。
- KPI 大号渐变数字、横向条形图圆角发光平滑动画、24h 柱状图 hover 高亮。
- 常搜标签胶囊化 hover 上浮、区间切换圆角高亮 active、表格行 hover 高亮。
- 修复 `.card-head h3` 双下边框（提升选择器特异性到 `.stats-page .card-head h3`）。

### 安全审计

本轮新增 5 条测试（`tests/test_stats_reset_searches.py`），覆盖匿名拦截 / 普通管理员 403 / 超管清空 + 审计落库 / 缺 CSRF 拒删 / 页面渲染出按钮。完整套件 **1064 passed**。

## v4.8.5（2026-10-24）

两件事：**EdgeOne 真实访客 IP 还原**（统计失真的根治）+ **`update.sh` 不再绕开宝塔面板**。

### 一、EdgeOne 真实访客 IP 还原

**实测证据**：站点套腾讯 EdgeOne 后，线上 `visit_log` TOP IP 全是 `223.74.x.x` /
`116.16.x.x`（腾讯回源段），**单个 IP 426 次访问**——成千访客被合并成几个节点，
访客记录、实时在线、基于 IP 的限流全部失真。

**根因（关键，决定了方案）**：Nginx 配了
`proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for`，它把 **EO 节点 IP
追加到 XFF 末尾**；而 `get_client_ip()` 取「XFF 最右端」→ 拿到的必然是节点 IP。
所以**只开 EdgeOne 的「客户端 IP 头部」标准开关也不够**（XFF 变成 `真实IP, 节点IP`，
取最右端仍是节点 IP）。

**方案**：读 EdgeOne 内置回源头 `EO-Client-IP`（控制台「站点加速 → 回源配置 →
客户端 IP 头部」打开即有，**不需规则引擎、不需猜变量**），并用共享密钥 `X-EO-Auth`
防伪造（需 EdgeOne 规则引擎「修改 HTTP 回源请求头」加一条）。

| 配置状态 | 行为 | 风险 |
|---|---|---|
| 只开 EO 开关，**没配** `EO_AUTH_KEY` | 采纳 `EO-Client-IP` | ⚠️ 该头可被直连源站者伪造 → 限流可被轮换假 IP 绕过。**换统计准确性** |
| 配了 `EO_AUTH_KEY` + 规则引擎加了 `X-EO-Auth` | 要求密钥匹配才采纳 | ✅ 不可伪造 |

未配密钥时**不退回旧行为**（旧行为=节点 IP，统计全废），否则功能在最常见配置下
根本不生效。密钥只走环境变量，绝不进仓库。

改动：`config.py` 新增 `EO_AUTH_KEY` / `EO_BLOCK_DIRECT`；
`utils/net.py` 的 `get_client_ip()` 新增第 0 级 EO 分支 + `_clean_ip()`（IP 合法性归一，
兼容 `1.2.3.4:5678` / `[v6]:443` / 裸 v6，拒脏值）；
`app.py` 新增 `enforce_edgeone_only()` 钩子（`EO_BLOCK_DIRECT` 开时才拦，默认放行，
放行 `/.well-known/`、`/api/health`、OPTIONS）。

### 二、`update.sh` 修复：不再绕开宝塔面板（v4.8.5 实测踩坑）

**现象**：在宝塔面板加环境变量后保存成功，但点「重启」报失败；站点其实正常。

**根因**：宝塔 Python 项目的启停**只认一个文件**
`/www/server/python_project/vhost/pids/<项目名>.pid`。而 `update.sh` 用 `setsid`
自己拉起 gunicorn，那个文件从没被更新 → 面板「重启」时：
① 停：读到的 pid 已是死进程，杀不到真实 gunicorn；
② 起：新 gunicorn 看到 `gunicorn_conf.py` 的 pidfile 里老 master 还活着 →
**拒绝启动**（`Error: Already running on PID xxx`）→ 面板报「重启失败」，
站长无法用面板启停项目。

> 面板有一个「按命令行兜底」的自愈逻辑，但它要求**唯一匹配**；gunicorn 的 master
> 与 N 个 worker 命令行完全相同，会匹配到 N+1 个 → **兜底失效**（读面板源码
> `pythonModel.py::get_project_run_state` 确认）。

**修复（两处）**：

1. **新增 `sync_panel_pid()`**：启动成功后把真实 master pid 写进面板的 pid 文件
   （优先读 gunicorn 自写的 `gunicorn.pid`，缺失时 `pgrep` 兜底）。启动日志会打印
   `✅ 已同步宝塔面板 PID（... = <pid>）—— 现在可在面板停止/启动本项目`。
2. **`setsid` 改为 `setsid -f/--fork`**：不带 `-f` 时，若调用方不是进程组组长，
   setsid 直接 `setsid()+exec`，**子进程的父进程仍是调用方** → 留下一个停在
   `do_wait` 等 gunicorn 的壳（实测：`update.sh` 自己就因此变成 ppid=1 的僵尸，
   每次部署都产生一个）。实测对比：

   | 方式 | 子进程 ppid | 父进程 |
   |---|---|---|
   | `setsid -f` | **1** | `/sbin/init` → 不留残壳 |
   | `setsid`（旧） | shell pid | `/bin/sh -c ...` → 留壳 |

   老版本 util-linux 没有 `-f` 时自动退化为裸 `setsid`（行为同旧版，不更差）。

### 三、验证

- `tests/test_edgeone_client_ip.py` **28 项**（含伪造攻击、无密钥取舍、向后兼容、脏值归一）；
  三处变异验证均实测变红（不校验密钥 / 不校验 IP 合法性 / EO 分支优先级降到 XFF 之后）。
- 真机验证：`setsid -f` vs 裸 `setsid` 的父进程对比见上表；
  面板 PID 同步后，模拟面板读取逻辑确认能识别到 master + 4 children。
- **无迁移、无表结构变更**（Alembic head 仍为 `c3d9e2f71a04`）。

### 四、需要站主手工配置（否则功能不生效）

详见 `docs/deploy/edgeone-real-ip.md`：
① EdgeOne 开「客户端 IP 头部」② （可选，防伪造）规则引擎加 `X-EO-Auth`
③ 宝塔加环境变量 `EO_AUTH_KEY` 并重启。

## v4.8.4（2026-10-23）

`update.sh` 部署前三查的两处**打磨修正**（v4.8.3 首次实战暴露）。应用代码零变更。

### 一、修掉 stderr 噪音（重定向顺序）

v4.8.3 的 argv 判据写成 `done < "/proc/$p/cmdline" 2>/dev/null` —— bash 会**先尝试打开文件**，
打开失败的错误先于 `2>/dev/null` 生效。于是瞬时进程消失时，日志里刷一行
`update.sh: line 374: /proc/1800279/cmdline: No such file or directory`，
**吓人但无害**。改为 `done 2>/dev/null < "/proc/$p/cmdline"`（重定向放在输入之前）。

### 二、日志明确化（不再「什么都不说」）

v4.8.3 只有 `pgrep` **完全没命中**时才打「✅ 无残留 update.sh 进程」；而实战中
`pgrep -f "update[.]sh"` 几乎总会命中一些**包装层**（MCP 的 bwrap / `sh -c`，
其命令行里含脚本文本），这些被 argv 精确判据排除后，日志**既不说「无残留」也不说排除了什么**，
看起来像功能没跑。现在区分三种情况：

- 有命中且全部是包装层 → `✅ 无残留 update.sh 进程（pgrep 命中 N 个，均为祖先链 / 包装层等非执行者，已按 argv 精确判据排除）`
- 有命中且清理了僵尸 → 原有的 `🧹 清理残留更新进程 …`
- 完全没命中 → `✅ 无残留 update.sh 进程`

### 三、v4.8.3 首次实战的验证结果（补记）

- `⓪ 部署前三查` 正常执行并打印当前线上版本；
- **脚本自检端到端跑通**：`脚本自检：本地 update.sh sha256=cb7ad49f…` →
  `✅ 脚本已是最新（与 v4.8.3 一致）`（经 gh-proxy 取 raw 成功）；
- 部署**照例留下一个僵尸**（`ppid=1` + `do_wait` + 0 个下载文件，正是三查设计要处理的形态）；
- 随后真机测试中，三查**自动清掉了那个真僵尸**，且 gunicorn master 被 init 接管、
  4 worker 完整、端口与公网 health 全程正常 —— **服务零影响**。

### 四、其他

- **无迁移、无表结构变更**（Alembic head 仍为 `c3d9e2f71a04`）。
