# 读者在场感（Reader Alive）设计文档

> 状态：**草案 · 待评审**（只做设计，未改代码）
> 目标版本：v7.2.0（第一层）
> 关联：[ADR-001](adr/ADR-001-docs-single-source.md) · `DESIGN.md` · `myblog/API.md`

## 1. 背景与判断

现状：读者从列表点开文章、读完、离开，站点全程是被动的——不记得谁读到哪、不回应阅读行为。
「让网站会主动互动」这个方向成立，但原始设想（**长时间停留在卡片上 → 高亮 → 弹信息**）
照原样落地有三个硬伤，本方案全部修正：

| 原始设想 | 问题 | 本方案 |
|---|---|---|
| 停留时间作为兴趣信号 | 后台标签页、离开、锁屏都会累计；误触发会让提示显得很蠢 | 只算**活跃时间**：页面可见 + 窗口聚焦 + 近 30s 有交互；卡片可见面积 ≥ 60% 才计时 |
| 弹窗 / 弹出信息 | 遮内容、抢焦点、移动端易误触，是典型「烦人的增长手段」 | **卡片原位**一行小字 + 轻描边，不弹层、不移动焦点、不改布局（防 CLS） |
| 记住「你看了 30 秒」 | 被监控感；多一套服务端采集就多一个隐私面 | 判定与记忆**全在本地**（内存 / sessionStorage / localStorage），**零新增上报** |
| 无频控 | 每张卡都提示 = 噪声 | 每会话全站最多 2 次、同篇 1 次；可「不再提示」；可用后台开关整体关闭 |

## 2. 范围

**第一层（本版实现，纯前端为主）**
1. 停留提示 `.ra-dwell`（原设想的轻量安全版）
2. 继续阅读 `.ra-resume`（记住每篇进度，回来接着读）
3. 读完回执 `.ra-finish`（读完才出现的点赞 / 评论入口 + 积分回显）

**第二层（本期不实现，接口与字段先预留）**
- 「N 人正在读这篇」（5 分钟窗口计数，< 3 人不显示）
- 系列阅读进度：在现有 `.series-nav`（文章底部已有「系列：名称 + 上一篇/下一篇」）上补「第 2/5 篇」与完成标记，不另造导航
- 「你的评论被回复」轻提醒（复用现有 SSE `notification` 事件）

**第三层（更远）**
- 随机翻旧文、文末一题投票、作者最近回复时间

**明确不做**

- 右下角气泡 / 全屏欢迎层 / 自动播放 / 鼠标跟随特效
- 伪造在线人数或「xx 正在看」数据
- 基于 IP 位置、设备指纹的个性化搭讪文案
- 任何会阻断阅读（遮正文、抢焦点、锁滚动）的提示

## 3. 复用现有资产（不改已有接口）

| 现有能力 | 位置 | 本方案怎么用 |
|---|---|---|
| 顶部阅读进度条 | `App.vue` `#reading-progress`（rAF + `scaleX`） | 不改；读完判定读同一套 `scrollTop / (scrollHeight - clientHeight)` |
| 阅读停留上报 | `PostView.vue` → `POST /api/stats/read`（`duration` / `only_duration`） | 不改；读完回执**不额外请求** |
| 读者积分 / 勋章 | `store.js` `state.reader`、`/api/reader/me`、`gamify.py` | 读完回执直接读 `state.reader`，不自己算分 |
| 点赞接口 | `POST /api/post/<slug>/like` | 读完回执的「点赞」复用它 |
| 看了又看 | `PostView.vue` 已有 `also-viewed` 区块 | 不重复造推荐；停留提示只做「点开读全文」一句话 |
| 在线人数 | 页脚 `site-footer-online`、SSE `realtime.js` `onOnline` | 第二层「正在读」独立做，不复用在线数（口径不同） |
| 站点设置 | `Setting` KV、`admin/settings.py`、`/api/site` | 新增一个开关键 `reader_alive`（见 §5.2） |
| 文案词典 | `store.js` `t()` 与 zh/en 词典 | 新增文案同时补中英文两条 |
| 动效三档 | `data-motion="off|subtle|full"` | 新动效只在 `opacity` / `transform`，`off` 与 `prefers-reduced-motion` 下静态呈现 |

## 4. 功能规格（第一层）

### 4.1 停留提示 Dwell Hint

**目的**：给「在列表看到了这篇、但还没点开」的读者一个轻推，而不是把列表变成弹窗广告。

**触发条件（必须同时满足）**

| # | 条件 | 默认值 |
|---|---|---|
| 1 | 卡片可见面积 ≥ | 60%（`IntersectionObserver` `threshold: 0.6`） |
| 2 | 页面可见（`document.visibilityState === "visible"`）且窗口聚焦 | 必须 |
| 3 | 连续**活跃**停留 | 20s |
| 4 | 活跃定义：近 30s 内有 `pointermove / pointerdown / keydown / wheel / scroll`（`passive`） | 必须 |
| 5 | 列表完成首屏加载至少 | 8s |
| 6 | 该文章本会话未被提示过；不在「不再提示」名单；不是刚读完的文章 | 必须 |
| 7 | 本会话全站提示次数 | < 2 |

> 「活跃」冻结语义：30s 内无任何交互 → 计时暂停；用户再次交互 → 在当前累计值上继续。
> 切后台（`visibilitychange`）→ 立即归零（回到前台重新累计），避免「切走十分钟回来被推」。

**表现**
- 卡片保持原尺寸；右下角出现一行 `.ra-dwell`：`点开读全文 · 约 8 分钟`（分钟取 `post.reading_minutes`，缺失则省略该段）
- 卡片加 `.is-ra-dwell`：1px accent 描边 + 极轻外发光（仅视觉强化，**文字是主要信号**）
- 提示本身不覆盖正文或「阅读全文」按钮；长标题/窄屏允许换行
- 不弹层、不滚动、不抢焦点

**退出与频控**
- 卡片可见面积 < 40% / 用户滚动离开 → 立即消失（`opacity` 过渡，不参与布局）
- 出现后 8s 自动淡出（不再累计提示次数外的额外惩罚）
- 提示带一个真实 `<button class="ra-dwell-close" aria-label="不再提示这篇文章">×</button>`；点击写入永久「不再提示」localStorage
- 同一会话内再次满足条件也不再对同一篇提示；全站 2 次后本会话关闭该能力
- **同一时刻全站只显示一张卡片的提示**；当前提示 8s 收起前，其他卡暂停累计（避免整屏同时冒字）
- 关掉页面再开（新会话）重新计数，但「不再提示」名单与已读记录永久生效

**A11y**
- `.ra-dwell` 容器 `role="status"` + `aria-live="polite"`，只在出现时播报一次；不移动焦点
- 关闭按钮可 Tab 到达，`focus-visible` 有 accent 焦点环
- 不只用颜色区分状态（有文字）
- `prefers-reduced-motion: reduce` / `data-motion="off"`：无淡入淡出，直接显示/隐藏
- `text-size-adjust` / 200% 缩放：提示可换行，不设固定高度
- 对比度：文字用 `--text-muted` 或 `--text` 对 `--surface`（沿用 token，目标 ≥ 4.5:1；描边不承载信息）

**降级**
- 无 `IntersectionObserver` → 整个能力不启用（不做降级轮询）
- `navigator.connection && navigator.connection.saveData` → 不启用（零网络开销优先）
- 无 `localStorage` / 隐私模式抛错 → 用内存降级：本页可用，不持久

### 4.2 继续阅读 Resume

**目的**：跨页面记住「读到哪」，给回访读者一个低成本入口；同时让列表里「上次没读完的」显得活着。

**记录（文章页，本地）**
- 存储键：`llhhy:ra:resume`（localStorage，JSON 对象，按 `updatedAt` 最多保留 **20** 篇，超过 **30 天**的条目在读入时清理）
- 每篇：`{ slug, ratio, title, updatedAt, done }`
- 写时机：`scroll` 的 rAF 回调里节流，**每 2s 最多写一次**；同时 `pagehide` / `visibilitychange→hidden` 时兜底写一次
- `ratio` 读 0~1；`ratio ≥ 0.95` 记 `done: true`（不再出现在「继续阅读」）
- **只增不减**：按本次访问读到过的最远进度记账 —— 回顶重读不会把「读到一半」抹成 0
- 不写服务端；不新增接口；退出登录/换设备不共享（这是特性，不是缺陷）

**入口**
- 列表页顶部（Home / Category / Tag / Search / Archive 中有共用列表的页面）：若存在 `ratio ≥ 0.05 且 < 0.95` 的最近一篇，显示一条 **单行** `.ra-resume`：
  `继续读《标题》 · 已读 42%`，点击进入 `/post/<slug>?resume=1`
- 文章页：重新进入某篇且本地有 5%–95% 的进度时，标题下方显示一枚胶囊 `上次读到 42% · 继续`，点击平滑滚到上次位置；不自动滚动（**绝不抢用户的阅读位置**）
- 读完（`done`）的文章不显示任何入口

**恢复位置**
- 仅在带 `?resume=1` 或点击「继续」时执行：在正文渲染完成（`nextTick` + 图片 `load` 至少等首屏 1 帧）后 `scrollTo({ top: ratio * maxScroll, behavior: "smooth" })`；`prefers-reduced-motion` 时 `behavior: "auto"`
- 不用 hash（避免 URL 污染与历史栈噪声）
- 恢复后 URL 去掉 `resume` 参数（`router.replace`）

**A11y**
- `.ra-resume` 是链接（`router-link`），描述文本完整可读；百分比不是唯一信息
- 平滑滚动受 reduced-motion 约束

### 4.3 读完回执 Finish Receipt

**目的**：给出「读完了」的即时反馈，并把阅读完成度转化成点赞/评论（比顶部的静态积分更有时机感）。

**触发条件（必须同时满足）**
- 文章页滚动进度 ≥ 95%
- 页面可见，且本文页内停留 ≥ `max(30s, min(reading_minutes × 60 × 0.3, 180s))`（防一进来飞快滚到底；封顶 3 分钟，避免超长文要求十几分钟）
- 本文本会话未出过回执；不是草稿/预览（PostView 正常可见文章即可）

**表现**
- 在文章底部**现有操作区**（`.share-row` / `LikeButton` / `CommentForm`）正上方插入一张内联 `.ra-finish` 小卡（不固定定位、不是浮层）：
  - 标题：`读完啦 · 全文约 N 分钟`
  - 提示语：`觉得有用的话，点个赞或留句话吧`（**指向下方已有的点赞按钮与评论框**，不再复制第二个点赞按钮）
  - 若 `state.reader.points > 0`：`🏅 当前积分 N`（**只回显** `store.state.reader`，不自行累加；真实积分由服务端 `gamify` 发放）
  - 操作：`去看看评论区 ↓`（按钮/链接，锚点滚到 `#comments`，不打开弹层）
- 出现动效只有 `opacity` + `translateY(8px)`；`off` 档/reduced-motion 直接呈现

**频控**
- 每篇每会话 1 次
- 本地 `liked.<slug>` 已为 `"1"`（已点过赞）：提示语改为 `已经点过赞，留句话再走？`
- 关闭（×）后本会话不再出现

**A11y**
- 卡片容器不加 `role="dialog"`；用 `role="status"` 的标题或普通 heading，不抢焦点
- 按钮是真实 `<button>`，`focus-visible` 可见；`aria-label` 明确指向文章（如 `点赞《标题》`）

### 4.4 状态机（停留提示，单卡片）

```
idle
 ├─ 可见≥60% & 活跃 ──► visible（累计 activeMs）
 │                        ├─ activeMs ≥ 20s & 全局条件通过 ──► shown
 │                        │                                     ├─ 8s / 离开视口 / 点击 ──► dismissed
 │                        └─ 可见<60% 或 30s 无交互 ──► idle（重置本卡累计）
 └─ 不可见 ──► idle
```

## 5. 技术设计

### 5.1 前端模块

| 新增 / 修改 | 文件 | 职责 |
|---|---|---|
| 新增 | `vue-frontend/src/lib/reader-alive.js` | 纯 JS 单例：一个全局 1s tick（仅在有登记卡片时运行）、`IntersectionObserver`、活跃事件监听（passive）、会话频控、localStorage 读写与异常兜底；导出 `observeDwellCard(el, meta)`、`unobserveDwellCard`、`recordProgress(slug, ratio)`、`resumeEntry()`、`markFinishShown(slug)` 及对应的 Vue `ref` 响应式状态 |
| 新增 | `vue-frontend/src/components/ResumeBar.vue` | 列表页顶部「继续读《…》」单行入口；数据来自 `reader-alive.js` 的响应式状态 |
| 修改 | `vue-frontend/src/components/PostCard.vue` | `ref` 拿到根节点，`onMounted` 登记 / `onBeforeUnmount` 注销；渲染 `.ra-dwell` 与 `.is-ra-dwell`；样式只影响「本卡片被提示」态，不改卡片结构 |
| 修改 | `vue-frontend/src/views/PostView.vue` | 进度记录（节流写）；`?resume=1` 或胶囊点击时恢复滚动；读完判定与 `.ra-finish` 内联卡；不改现有 `stats/read` 逻辑 |
| 修改 | 列表页（`HomeView / CategoryView / TagView / SeriesDetailView`） | 在列表上方插入 `<ResumeBar />`（无未读完记录时不渲染任何 DOM）；`SearchView` / `ArchiveView` 是纯文本列表，可选同样加这个单行入口 |
| 修改 | `vue-frontend/src/styles/global.css` | 末尾追加 `v7.2.0 读者在场感` 段（`.ra-*`）；`:root[data-motion="off"]` 与既有 `@media (prefers-reduced-motion: reduce)` 块内追加本段选择器，**不新增断点** |
| 修改 | `vue-frontend/src/store.js` | 词典补 `zh`/`en` 文案（约 8 条）；不改 `state` 结构（开关从 `state.site.reader_alive` 读取） |

**约束核对（写完即跑守卫）**
- 不新建 CSS 文件；CSS 导入顺序不变（`global → responsive → look`）
- 不新增 `@media` 像素断点（现有棘轮）
- 不写裸 hex 颜色（用 token）；不靠 `!important`
- 动画只动 `transform`/`opacity`；`data-motion="off"` 与 `prefers-reduced-motion` 下无动画
- 卡片提示用 `position: absolute` 的内层节点，不改变卡片高度（**0 CLS**）

### 5.2 开关与配置

- Setting 键：`reader_alive`，JSON 字符串：`{"mode": "off|hint|full"}`（默认 `hint`，即第一层三件套开启但停留提示可单独关）
  - `off`：前端不登记、不渲染三类入口
  - `hint`：三件套全开（默认）
  - 预留 `full`：第二层上线后同时开启「正在读 / 系列进度」
- `admin/settings.py` 的 `fields` 加该键；对应模板加一个下拉（`关闭 / 轻提示（默认）/ 全部`）
- `GET /api/site` 增加 `"reader_alive": {"mode": "hint"}`（只读，无用户数据）
- 第一层**不改数据库表结构**、不新增查询

### 5.3 本地存储

| 键 | 位置 | 内容 | 上限 / 清理 |
|---|---|---|---|
| `llhhy:ra:session` | sessionStorage | `{ hinted: [slug...], count, dismissedFinish: [slug...], hidden: bool }` | 会话结束即失效 |
| `llhhy:ra:resume` | localStorage | `{ [slug]: { ratio, title, updatedAt, done } }` | 20 篇、30 天 |
| `llhhy:ra:never` | localStorage | `[slug...]`（「不再提示」名单） | 最多 200 条，LRU |

所有读写 `try/catch`；存储异常 → 内存降级（同一页面内仍可用）。不存任何用户标识、不存 IP、不存停留时长明细。

### 5.4 性能

- **单 tick**：模块内一个 `setInterval(1000)`；没有登记卡片时 `clearInterval`；`document.hidden` 时不跑
- **一个 `IntersectionObserver`** 观察全部卡片（阈值 `[0.4, 0.6]`），不逐卡建 observer
- **被动监听**：`keydown` / `wheel` / `scroll`（`{ passive: true }`）/ `pointerdown` / `pointermove`（节流到每 500ms 只记一次活跃时间戳）
- **零布局读取在循环里**：可见性由 IO 回调给出，容器高度不需要测；卡片卸载即 `unobserve` + 从 Map 删除
- **预算**：空闲时 0 定时器；列表页运行期间目标 < 2ms / 秒主线程；不产生任何网络请求
- **测量方法**（实现后验收）：
  - DevTools Performance 录制列表页 60s 空闲 + 滚动，确认无 `Layout`/`Recalculate Style` 长任务（>50ms 为 0）
  - Lighthouse 移动端跑列表页与文章页，对比改前改后的 LCP / CLS / TBT（同一构建、各 3 次取中位）
  - 真实设备（中低端安卓 / iOS Safari）手测滚动与切后台

### 5.5 与后端职责边界

- 第一层**不需要后端改动逻辑**，仅新增设置项与 `/api/site` 透传；
- 「正在读人数」需要后端聚合 ReadLog 时间窗（`ReadLog` 有 `UNIQUE(post_id, ip)` 与时间列）——第二层再评估是否值得为它加缓存与查询；
- 若未来要给停留提示做真实点击率统计，应通过**显式**的点击参数或独立轻量计数实现，不采集停留数据。

## 6. 指标与验收

**技术验收（必须全过）**
- 新增 `tests/test_reader_alive_v720.py` 守卫 + 变异验证
- 全量 `pytest tests -q --ignore=tests/e2e` 全绿；`tools/lint_debt.py` 不新增债务
- `npm run build` 通过；`test_ui_state_layer.py`（断点棘轮 / 导入顺序）、`test_typography_scale_v570.py`、`test_wcag_contrast.py`、`test_motion_layer_v580.py` 全绿
- 手测清单：
  - [ ] 桌面 Chrome / Firefox / Safari：停留 20s 出提示；切后台回来不误触
  - [ ] 390px 移动端：提示不遮挡按钮、可关闭、触控目标 ≥ 40px
  - [ ] 键盘：Tab 可达关闭按钮与「继续阅读」入口，焦点可见
  - [ ] `data-motion="off"` 与系统 reduced-motion：无动画
  - [ ] 读完到 95% 才出回执；快速滚到底不出（停留不达标）
  - [ ] 开关 `off`：页面无任何 `.ra-*` 节点与定时器
  - [ ] 清空 localStorage / 隐私模式：不报错、不白屏

**产品验收（上线后看）**
- 列表页「卡片 → 文章」点击率 相对基线（上线前 7 天）
- 「继续阅读」入口点击率、「读完回执」点赞 / 评论转化
- 停留提示：点击率与「出现后自动消失率」；若自动消失率 > 70% 或明显抬高跳出 → 调阈值或默认关
- 文章页跳出率不上升；无相关投诉

## 7. 工作包与回滚

| 工作包 | 内容 | 可独立回滚 |
|---|---|---|
| WP1 | `reader-alive.js` 基础（tick / IO / 存储 / 频控）+ `Setting` 开关 + `/api/site` 透传 + 词典 | 是 |
| WP2 | **停留提示**（PostCard + 样式 + 守卫） | 是 |
| WP3 | **继续阅读**（ResumeBar + PostView 记录/恢复） | 是 |
| WP4 | **读完回执**（PostView 内联卡 + 复用点赞） | 是 |
| WP5 | 守卫、构建、手测、截图对比 | — |

每个 WP 单独提交；整体关闭只需后台 `reader_alive.mode = off`（无需回滚代码）。

## 8. 待确认（括号内为本草案默认值）

1. 默认开关：`hint` 默认开、可后台关（建议先在后台开着，有问题立刻切 `off`）
2. 停留阈值：卡片可见 **60%** / 活跃停留 **20s** / 首屏加载后至少 **8s**（阈值全部集中成常量便于调）
3. 频控：每会话全站 **2 次**、同篇 **1 次**；「不再提示」永久（默认）
4. 文案语气：帮助型而非监控型：
   - `点开读全文 · 约 8 分钟` / `继续读《…》 · 已读 42%` / `读完啦`
5. 读完回执是否显示积分：**显示**（只读 `state.reader`，不自行加分）
6. 是否把「继续阅读」入口也放到侧栏？**默认只在列表顶部**，避免多入口噪声

---

*评审通过后才进入实现；实现时先写守卫再写代码，并做变异验证。*
