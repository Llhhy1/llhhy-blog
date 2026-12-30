# 更新日志（CHANGELOG）

> **📦 历史归档**：v3.18.5 及以前 → `docs/archive/CHANGELOG_v1-v3.18.5.md`；
> v3.18.6 ~ v3.19.2 → `docs/archive/CHANGELOG_v3.18.6-v3.19.2.md`（v4.7.0 因体积守卫触发，按「新增轮次写进主文件、历史段落才归档」搬出）。
> v3.20.0 ~ v3.21.2 → `docs/archive/CHANGELOG_v3.20.0-v3.21.2.md`（v4.8.5 因体积守卫再次触发，按「新增轮次写进主文件、历史段落才归档」搬出）。
> v3.22.0 ~ v3.25.16 → `docs/archive/CHANGELOG_v3.22.0-v3.25.16.md`（v4.11.0 因体积守卫触发，主文件涨到 201 KB / 上限 200 KB）。
> v4.0.0 ~ v4.3.0 → `docs/archive/CHANGELOG_v4.0.0-v4.3.0.md`（v5.3.4 因体积守卫触发，主文件涨到 200 KB / 上限 200 KB）。
> v4.3.1 ~ v4.6.1 → `docs/archive/CHANGELOG_v4.3.1-v4.6.1.md`（v5.5.0 因体积守卫触发，搬走最老六个版本段）。
> v4.7.0 ~ v4.8.3 → `docs/archive/CHANGELOG_v4.7.0-v4.8.3.md`（v5.14.0 因体积守卫触发，搬走最老十三个版本段）。
> v4.8.4 ~ v4.13.1 → `docs/archive/CHANGELOG_v4.8.4-v4.13.1.md`（v7.3.0 因体积守卫触发，主文件 202,476 B / 上限 204,800 B，仅余 2.3 KB）。
> 本文件从 **v4.14.0** 起。**归档不是删除** —— 查旧版本变更细节时去上述文件。

## v7.10.0（2026-12-30 · 系列篇号 + 随机漫游 + 后台抽屉菜单排版）

### 1. 系列「第 N/M 篇」
- `GET /api/post/<slug>` 的 `series` 对象新增 `index`（可见系列内第几篇，1 起；找不到为 0）与 `total`（系列可见篇数）；`prev`/`next` 口径不变。
- 文章页系列条显示「第 N / M 篇」（`series-progress`）；草稿/定时/回收站/隐私文章不计入篇数与序号。
- 无迁移、无新表。

### 2. 随机漫游
- 新增公开只读接口 `GET /api/random`：走 `visible_posts_query()` 随机取一篇可见文章，只返回 `slug` / `title`；空库返回 `404 {"error":"no_posts"}`；限流 60 次/分钟；响应带 `Cache-Control: no-store`，防边缘缓存把随机结果固定成同一篇。
- 前台新增 `/random`（`RandomView.vue`）：拉取后 `router.replace('/post/<slug>')`，失败 toast 并回首页；抽屉导航与顶栏「更多」各加一个「🎲 随机漫游」入口（中英文词典齐平）。

### 3. 后台侧栏抽屉菜单排版修正
- 站主截图反馈手机端抽屉菜单「字体太小、间距太小」：`admin.css` 的 ≤1100px 规则（15px / 12px 14px / 44px 触控）被 v7.9.0 `admin-ui.css` 更高特异性规则（13px / 7px 10px）压掉。
- `admin-ui.css` 基础侧栏菜单上调：导航项字号 `--type-base`(15px)、`padding: 9px 12px`、圆角 8px；分组标题 `--type-xs`(12px)、上间距 20px；图标 22px / 16px。
- 新增 `@media (max-width: 1100px)` 抽屉段：侧栏宽 300px / `max-width: 86%`、右圆角 16px、菜单 `padding: 12px 14px` + `min-height: 44px` + `gap: 4px`、分组上间距 22px、图标 24px。
- `admin_css_v` 随 `APP_VERSION` 更新，在线后台样式缓存自动失效。

### 4. 守卫与验证
- 新增 `tests/test_random_series_v710.py`；更新 `tests/test_admin_redesign_v790.py`（≤1100px 抽屉字号 15px、`min-height: 44px`、`gap: 4px`）。
- 无新依赖、无数据库迁移（head 仍 `a9c4e7b1d2f3`）；新增 1 条 `/api/*` 路由（`GET /api/random`）。
- 真实浏览器：手机 390×844 亮/暗抽屉菜单 15px / `12px 14px` / 44px 高，无横向溢出；`/random` 桌面与手机均能落到文章页。

## v7.9.0（2026-12-30 · footer_html 白名单清洗 + 文章更新标记 + 统计与年报合并单页 + 公开统计脱敏）

来源：站主「补 footer_html 的 bleach 清洗、做评论回复角标 + 文章更新标记；前端的年报和统计合起来（功能重复）；有一些数据不能展示要脱敏」。
（评论被回复提醒 / 铃铛角标已于 v7.4.0 落地并上线：`notify_reply` + 审核通过补发 + SSE 实时角标 + 5 条守卫，本轮无需重做，仅清理 ROADMAP 过期条目。）

### 1. footer_html 白名单清洗（bleach）
- `utils/render.py` 新增 `sanitize_footer_html()`：bleach 白名单保留常用排版标签 / 链接 / 图片 / `<style>` / `<iframe>` / **`<script>`（内联 + 外链）**；剥离 `on*` 事件属性、`javascript:`/`data:` 等非 http(s)/mailto 协议、白名单外标签（`object`/`embed`/`form`…）、含 `url()`/`expression()`/`@import`/`behavior:` 的内联样式与 `<style>` 块。`<script>` 块先整体摘出再放回（bleach 会把脚本里的 `<`/`&` 转义成 `&lt;`/`&amp;`，统计脚本 `a && b` 会直接语法错误）。
- 三处接入：后台保存（`admin/settings.py`，清洗发生时 flash 提示）、`/api/site` 出口（兜住旧库存量脏值）、SSR 页脚（`app.py::inject_globals`，登录/注册页）；`templates/admin/settings.html` 提示文案同步。
- 无新依赖（未用 tinycss2，CSS 用极简 `sanitize_css` 挡危险构造）。

### 2. 文章更新标记（「更新于」+ 更新说明）
- **修正 `Post.updated_at` 语义**：去掉 `onupdate=utcnow`（此前阅读量 +1 的 commit 也会刷新它，sitemap lastmod / JSON-LD dateModified 拿到的其实是最后浏览时间）；改为 `update_post_core` 仅在正文/标题真正改动时显式写入，`rollback_post_core` 回滚同样刷新。
- 新增 `Post.update_note`（String(300)，更新说明可选，缺省不覆盖以兼容移动端老客户端）+ Alembic 迁移 `a9c4e7b1d2f3`（加列 + 存量 `updated_at` 重置回 `created_at`，down_revision `f3b8d1c6a2e4`）。
- 后台编辑页新增「更新说明」输入框；`_post_summary` 增加 `updated_at` / `update_note`；文章页标题下展示「🔄 更新于 YYYY-MM-DD」+ 说明（跨天更新显示日期；填了说明同日也显示）。

### 3. 统计与年报合并单页
- `StatsView.vue` 吸收原 `AnnualView.vue` 全部区块：年度回顾（发文/阅读/评论/字数/访客、月度发文、最热文章、高频标签）+ 访客地图 + 访客地域 TOP 8 + 成就徽章；删除 `AnnualView.vue`，`/annual` 路由改重定向到 `/stats`，抽屉导航去掉「年度」入口，后台侧栏「访客地图」改指 `/stats`；顺带修正年度标签链接 `/tags/:slug` → `/tag/:slug`。
- 标题改「数据统计」；`test_list_pages_v5111.py` 守卫名单同步移除 AnnualView。

### 4. 公开统计脱敏
- `stats.py` 新增公开脱敏口径：`public_region()` / `public_regions()`（属地收敛到省级/国家并合并计数：`广东潮州`→`广东`、`美国加利福尼亚`→`美国`、港澳台→`中国香港/中国澳门/中国台湾`、脏值→`其他`）、`public_keyword()` / `public_searches()`（过滤 `@`/URL/7 位以上连续数字/16 位以上字母数字串，超 20 字截断）、`public_referrer_origin()`（只回 origin）、`desensitize_summary()` / `desensitize_dashboard()`。
- `/api/stats/dashboard`：去掉 `subs_total`/`new_subs_today`/`new_subs_week`/`comments_unread` 与 `subs_dod`/`subs_wow`；属地省级化；热搜脱敏。
- `/api/stats/summary`：改为公开字段白名单（去掉 `bot_visits`/`human_visits`/`bot_today`/`bot_breakdown`/`referrers`/`devices`/`browsers`/`compare`）；属地省级化；热搜脱敏。
- `/api/stats/referrers`：只回 origin 并合并同源计数；`/api/review/annual`：`regions` 省级/国家聚合 TOP 8；`/api/geo/visitors`：改用 `public_region()`（修复旧实现按 `·` 切分匹配不到 `short_region()` 产出「广东潮州」的缺陷）+ 港澳台别名。
- 前端公开统计页去掉「今日新增订阅 / 订阅总数 / 未读评论」三张内部指标卡（保留 PV/UV/新增评论/新文/文章总数）。

### 5. 后台视觉重做（现代中性设计）
- 新增覆盖层 `myblog/static/admin-ui.css`（`base.html` 在 `admin.css` / `admin-pages.css` 之后加载）：在 `body.admin` 上重定义 `--ui-radius-pill: 8px` / `--ui-radius-card: 12px` / `--ui-radius-control: 8px`，把 v5.0 观感层的「全胶囊按钮 + 22px 大圆角 + 弹跳缩放」整体收回；按钮改 8px 圆角 36px 高、输入框白底 1px 边框 + 3px 聚焦环、卡片改细发丝边 + 极淡阴影（去 22px 圆角与渐变）、`section-box` 去双层大框（透明布局容器）、表格紧凑行高 + 行悬停、标签/徽章/分页/提示/汉堡按钮/侧栏主题切换统一新口径；侧栏导航 emoji 做 `grayscale(1)` 单色化，侧栏用户卡补「改密码」入口。
- 统计页专属渐变全部清掉：`.stats-page` 标题渐变下划线、卡片顶部渐变条、`stat-num` 渐变字、区间按钮胶囊（改 8px 分段按钮）、条形图发光与渐变（改实色 `--accent` / 6px 高）、常搜词胶囊；插件页此前无样式的裸表 `.data-table` 补表头/行样式。
- **仪表盘模板重写**（`admin/dashboard.html`）：删渐变欢迎卡 `hero-card` 与 4 个胶囊按钮；新结构 = 页头（标题 + 站点概况一句话 + 「查看前台」「写新文章」按钮）→ 未读提醒条 → 4 张数据卡（标签 / tabular-nums 大数字 / 日期或待审脚注）→ 4 个快捷入口 tile（线性 SVG 图标，手机 2×2）→ 左「全部文章」+ 右「今日访客区域 / 最近评论」两栏（≤980px 单列）；所有入口（随手写 / 写新文章 / 文章管理 / 访问统计 / 内容日历 / 评论 / 留言 / 改密码 / 分页 / 筛选 / CSRF / 置顶与删除确认）保留。
- 暗色单独重定义后台变量（`[data-theme="dark"] body.admin`），手机端表格卡片化与抽屉、汉堡按钮同步新风格。

### 守卫与证据
- 新增 `tests/test_footer_sanitize_v790.py`（8）、`tests/test_post_update_note_v790.py`（7）、`tests/test_stats_merge_v790.py`（14）、`tests/test_admin_redesign_v790.py`（7）；更新 `tests/test_dashboard_range.py`（订阅环比断言改为「不得下发」）、`tests/test_list_pages_v5111.py`。
- 无新依赖、无新路由（接口条数不变）；数据库：`post` 表 +1 列 `update_note`，迁移 `a9c4e7b1d2f3`（可 downgrade）。

## v7.8.0（2026-12-30 · 严格 CSP：script-src 去 unsafe-inline，改 'self' + 每请求 nonce）

来源：v7.7.2 落地 CSP Report-Only 观察期并盘点出 21 个模板的内联脚本 / 42 个模板的 46 处内联 `on*` 处理器；站主指示「全做了」后完成全量迁移并收紧强制策略。

### 内联脚本全部外链化（20 个后台模板 + 1 个前台入口 + 1 个公开 SSR 基座）
- 新增 `myblog/static/` 下 16 个页面脚本：`admin-base.js`（原 `admin/base.html` 6 段：防闪烁外的抽屉/更新横幅/复制+侧栏滚动记忆/SSE 角标/data-label 补齐）、`admin-theme-center.js`(657 行)、`admin-edit-post.js`(522)、`admin-album-edit.js`(290)、`admin-media-lib.js`(253)、`admin-write.js`(115)、`admin-seo.js`(108)、`admin-my-posts.js`、`admin-settings.js`、`admin-ai-summary.js`、`admin-backup.js`、`admin-links.js`、`admin-plugins.js`、`admin-categories.js`、`admin-comments.js`、`admin-mcp-instruction.js`
- 新增 `static/boot-theme.js`（防闪烁）：`admin/base.html`、`admin/login.html`、`admin/setup.html`、公开 `templates/base.html` 与前台 `vue-frontend/index.html`（构建产物 `boot-theme.js`）统一改引外部文件
- 页面参数改由 `<script type="application/json" id="page-data">` 数据块传入（`theme_center` / `edit_post` / `album_edit` / `media_lib` / `seo` / `ai_summary` / `backup`，均排在脚本之前）；后台全局参数（csrf、评论/留言 URL）走 `<body data-*>` → `window.__ADMIN__`
- `admin/announcements`、`admin/series` 的内联脚本完全消失（编辑行展开收口进基座）

### 内联事件处理器收口（46 处 / 42 个模板）
- `admin-base.js` 新增委托：`data-confirm`（表单提交 + 按钮点击二次确认，支持 `\n` 转义换行）、`data-autosubmit`（下拉变更即提交）、`data-edit-row`（编辑行展开/收起，含 `aria-expanded`/`primary` 切换）、`data-copy-target`（复制指定节点文本并反馈）、`data-prompt-password`（用户管理重置密码弹窗）
- `seo.html` 4 个按钮改 id 绑定（`admin-seo.js`）；`register.html` 验证码刷新改 `data-captcha-refresh`（`static/script.js` 委托）
- 所有 `onsubmit="return confirm(...)"` / `onclick="return confirm(...)"` 改为 `data-confirm="..."`；带 Jinja 文件名的 `|tojson` 改普通插值（自动转义）

### CSP 强制策略收紧（S-2 落地）
- `security.py`：`Content-Security-Policy` 的 `script-src` 由 `'self' 'unsafe-inline'` 改为 `'self' 'nonce-<每请求随机>'`；`style-src` 仍保留 `'unsafe-inline'`（内联 style 属性与 Vue 动态样式依赖）；`unsafe-eval` 继续禁止
- `app.py`：`before_request` 生成 `g.csp_nonce = secrets.token_urlsafe(16)`；新增模板过滤器 `csp_nonce_scripts` —— 给超管「自定义页脚代码」`footer_html` 里无 `src` 的 `<script>` 补 `nonce`（已有 nonce 不覆盖、外链不动），`templates/base.html` 改走该过滤器，保留自定义统计脚本在严格 CSP 下可执行
- `CSP_REPORT_ONLY` 开关保留（观察策略为无 nonce 的 `script-src 'self'`），默认关闭
- 前台 SPA 由 Nginx 静态服务、不下发 Flask CSP 头；`vue-frontend/index.html` 内联防闪烁脚本仍迁到 `/boot-theme.js` 以保持一致

### 测试
- 新增 `tests/test_csp_strict_v780.py`（8 条）：模板零内联脚本/零 `on*`、强制 CSP 形态、nonce 随机、footer nonce 注入、数据块顺序、静态脚本引用存在、基座委托齐全、注册页验证码委托、基座加载位置
- 更新旧守卫：`test_csp_no_eval_v600.py`（改为断言 self+nonce 无 unsafe-inline）、`test_footer_html_v545.py`（SSR 页脚 nonce 注入）、`test_v772_admin_polish.py`（slug 预览改查外部 js、CSP 形态）、`test_v770_upgrade.py`（data-label 改查 admin-base.js）、`test_theme_center_redesign_v760.py`（守卫 token 改模板+JS 合并查）
- 真浏览器回归（本地 36 个后台页 + SSR `/login` `/register`）：0 CSP 违例、0 pageerror；`data-confirm` 弹窗/取消不提交、`data-edit-row` 展开、评论全选、slug 预览、SEO 自检按钮、主题中心渲染、编辑页/相册页/媒体库数据块解析、插件页、`footer_html` 脚本经 nonce 执行、注册验证码点击刷新全部实测通过

**无接口变更 / 无迁移（head 仍 `f3b8d1c6a2e4`、45 表）/ 无新依赖；前端重建（`index.html` 改引 `/boot-theme.js`，入口 hash 仍 `index-BtxkH4EW.js` / `index-Bvd9DiDF.css`）。**

## v7.7.2（2026-12-30 · 后台真浏览器回归补漏 + CSP 观察期开关）

来源：v7.7.1 上线后按计划做后台真浏览器回归（26 个后台页 × 1440/390 × 亮/暗），实测发现 v7.7.0 的去框线段没覆盖干净：
v5.0+ 观感层在 `admin.css` 更后段又用 `--ui-hairline` 给表格/卡片描边，且 `.admin-main table` 等选择器特异性高于裸类，导致 `.section-box/.hero-card/.notify-card/.filter-form/.admin-table/.media-card/.auth-box/.settings-section/.bk-ov-card/.tc-*` 仍是 1px 描边；手机端 `.admin-table tr` 卡片描边写在 `base.html` 内联样式里（晚于 admin.css）同样没去掉。

- `myblog/static/admin.css` 末尾追加 v7.7.1 补充段（`.section-box/.hero-card/.notify-card/.filter-form/.admin-table/.hint-block` + `.admin-main .tc-*`）与 v7.7.2 收口段（`.admin-main table/.stats-table/.stat-card/.media-card/.auth-box/.settings-section/.bk-ov-card/.tc-import/details.panel/fieldset/.bulk-bar` + `.admin-main input[type=...]` 填充式输入 / 聚焦描边）
- `myblog/templates/admin/base.html`：手机端 `.admin-table tr` 行卡片改 `--edge-card` 透明边 + `--shadow-card` 阴影，单元分隔线改 `--edge-hairline`
- 修 `myblog/templates/admin/settings.html`：slug 实时预览请求 `/api/slug-preview`（无此路由，404）改为 `/admin/api/slug-preview`
- **S-2 前置（CSP 观察期）**：`Config.CSP_REPORT_ONLY`（env `CSP_REPORT_ONLY=true`）+ 可选 `CSP_REPORT_URI`；开启后额外下发 `Content-Security-Policy-Report-Only`（`script-src 'self'`，无 `unsafe-inline`），强制策略不变，不改变线上行为
- 观察期实测盘点（本地 26 个后台页）：内联 `<script>` 违例 166 次（21 个模板 / 27 段，另有前台 `index.html` 1 段防闪烁脚本）、内联 `on*` 事件处理器 42 次（静态 grep 46 处）→ 去掉 `unsafe-inline` 前需先把这些迁到外部 JS 或事件监听
- 新增 `tests/test_v772_admin_polish.py`（7 条）
- 无接口 / 无迁移 / 无新依赖；**仅后端静态资源与模板改动，无需重建前端**

## v7.7.1（2026-12-30 · 梦屿主题下卡片去框线生效）

- 线上当前启用的「梦屿」布局以 `:root[data-layout="dream"] .post-card` 等高特异性规则描边，v7.7.0 的裸类去框线段压不过它 → 补一组同前缀回写：`.post-card/.post-detail/.widget/.comments/.related-box/.dream-card` 的 `border-color` 统一走 `--edge-card`（透明），保留梦屿自带的柔和阴影
- 新增守卫：`tests/test_v770_upgrade.py` 断言梦屿前缀回写存在
- 无接口 / 迁移 / 后端逻辑变更；仅 `global.css` 与版本号；需重建前端

## v7.7.0（2026-12-30 · 去框线改造 + 响应式修正 + 安全加固）

来源：站主按外部《博客改造方案：去框线 · 响应式骨架 · 安全加固》要求实施；本轮落地其中的去框线/A-1~A-6、B-3/B-4/B-6、C 安全项（S-1/S-3~S-8）与 D-3；结构性重构项（断点重编号/@layer/CSS 拆层、CSP 去 unsafe-inline、文档拆分、hljs 子集）因与仓库既有守卫/运行前提冲突未随本版改动，详见文末「未纳入本版」。

### 去框线（A-1~A-6）
- `tokens.css`（前后端两份同步）新增语义边缘与阴影令牌：`--edge-card` / `--edge-field` / `--edge-field-on` / `--edge-hairline` / `--edge-strong` / `--edge-warn|info|danger|success` / `--shadow-card` / `--shadow-pop`（亮/暗两套）
- **硬编码 hex 边框清零**：5 个 CSS 文件里 border 声明中的裸 hex 全部归一为 token（`var()` 兜底值保留），脚本校验残留 0
- 前台/后台各追加「v7.7.0 去框线」样式段：卡片去描边 + `--shadow-card` 分层；表格去网格只留横向发丝线；输入框填充式、聚焦描边；列表分隔线降级；浮层保留边线 + `--shadow-pop`；不新增断点/不加权
- 保留 `<dialog>`/弹窗/分享面板边界与 `:focus-visible` 焦点环

### 响应式修正
- `global.css` 梦屿三栏 `grid-template-columns` 改为 `minmax(200px,236px) minmax(0,1fr) minmax(240px,292px)`；梦屿 `.sidebar` 不再写死 `width: 292px`（改 `width:100%; min-width:0`）
- 视口单位：`DocsView.vue`(3) / `AlbumView.vue`(2) / `PostView.vue`(1) / `_error_base.html`(1) 的 `vh` 全部改为 `svh`/`dvh`
- 后台 `base.html` 末尾新增脚本：为所有 `.admin-table` 的 `<td>` 自动补 `data-label`（取同列 `<th>` 文本），手机卡片化不再依赖模板手写

### 安全加固（C）
- **S-1**：`/admin/upload` 与 4 个分块上传路由 `@login_required` → `@admin_required`
- **S-3**：友链申请（`/api/link-apply`）与后台审核通过两处都调用 `outbound.check_public_url()`（DNS 解析 + 拒内网/回环/链路本地/保留地址），防 SSRF
- **S-4**：新增体检维度 `ratelimit`（未配 `REDIS_URL` 且非测试/调试时报黄）；`create_app` 启动日志显式告警
- **S-6**：自定义 CSS 保存时额外拒绝 `@import` / `expression()` / `javascript:`（`footer_html` 保留原样输出属超管信任边界，未改）
- **S-7**：`migrate_visit_log_*.py` 的 DDL 改用 `_ALLOWED_DDL` 白名单断言
- **S-8**：响应头新增 `Permissions-Policy: geolocation=(), microphone=(), camera=()`
- 说明：S-5 魔数校验早已存在（`media_service.validate_magic`，v4.x 起），未重复改；S-2（CSP 去 `unsafe-inline`）需 Report-Only 观察与 30+ 模板内联脚本改造，未纳入本版

### D-3 字体移出公开静态目录
- `wqy-microhei.ttc` 由 `myblog/static/fonts/` 移至 `myblog/assets/fonts/`（OG 分享卡仍正常，`og_image._FONT_DIR` 优先取新路径）；更新 `FONTS.md` 与 `deploy_guide.md` 引用

### 未纳入本版（与既有架构守卫冲突或需运维前提）
- B-1/B-2 断点重编号（767/1100）+ `@layer` + D-2 CSS 拆层：与 `main.js` 三行 import 断言、断点棘轮白名单（640/980）、梦屿前缀守卫冲突，且 `@layer` 与现行层级组合会改变主题覆盖语义，需单独立项
- S-2 CSP 去 `script-src 'unsafe-inline'`：须先 Report-Only 收集 3~7 天
- S-4 强制 Redis：线上尚未安装 Redis，先以体检报黄 + 启动告警落地
- D-4 hljs 子集、D-5 文档拆分、视觉回归 CI 基线

### 验证
- 新增 `tests/test_v770_upgrade.py`（12 条）；`tests/test_dream_theme_v710.py` 同步新 grid 断言
- 全量 pytest 结果见下；前端重建入口 `index-BAKeZvYI.js` / `index-MVXEZO1G.css`

## v7.6.1（2026-12-29 · 梦屿首页名片头像跟随站点头像）

来源：站主反馈截图——已上传站点头像（顶栏已生效），但梦屿首页正中站点名片里的圆形头像仍显示站名首字「小」，无从修改。核实：`HomeView.vue` 的 `.dream-avatar` 只渲染 `dreamAvatar`（站名首字），未接 `site_logo`；v7.6.0 的站点头像只接到了顶栏与手机抽屉。

- `HomeView.vue` 梦屿名片头像：`site_logo` 有值时渲染 `<img class="dream-avatar-img" :src="state.site.site_logo" alt="">`，未配置时保持原首字（逐字不变）
- `global.css` 末尾新增 v7.6.1 段（带 `:root[data-layout="dream"]` 前缀，无 `@media` / 无裸 hex / 无字号）
- 新增 `tests/test_dream_avatar_logo_v761.py`（4 条）：有图分支、无图回退、样式段约束、不含新断点

**无接口变更 / 无迁移 / 无新依赖，纯前端改动 → 必须重建前端；后端随包覆盖即可。** 构建产物入口 `index-_0EOrlp1.js` / `index-BGj9UYjf.css`（`HomeView-6_CaohZr.js`）。

## v7.6.0（2026-12-29 · 主题中心重做：站点形象 + 一页换主题 + 高级设置折叠）

来源：站主反馈「主题中心太难用、太复杂；网站头像、昵称更换这些个性化设置找不到入口」。核实：`/admin/theme-center` 是 943 行模板、7 个平铺区块（当前主题 / 壁纸 / 主题包 / 工坊 / 市场 / 预设 / 自定义 JSON）+ OKLCH / schema 等术语；且**站点头像此前根本不存在**（只有评论 Gravatar 与首字母头像），昵称=站点设置 ① 里的「博客名称」（埋在 6 组、几十个字段的大表单里）。

### 站点形象（新增能力）
- 主题中心顶部新增「① 站点形象」：头像（上传 / 从媒体库选 / 清除 + 120px 圆形预览）、站点昵称（`site_name`）、一句话简介（`site_description`）；独立表单 `POST /admin/theme-center/profile`（`@super_required` + 全局 CSRF；写同一批 Setting 键，与站点设置互相可见；改前拍配置快照、写 `log_audit`）
- 新 `themes.safe_logo_url()`：头像只认 `/static/uploads/` 相对路径（拒 `..` `?` `#` `\`、>300 字符），与壁纸 `_safe_wp_url` 同口径 —— 防外链跟踪（每个访客都向第三方发请求暴露 IP/UA）与 `javascript:` / `data:` 脏值
- `GET /api/site` 新增 `site_logo`（同样清洗）；前台 `App.vue` 顶栏 `.logo` 与手机抽屉 `.drawer-logo` 在配置了头像时渲染 `<img class="logo-img">`，未配置保持纯文字站名（零变化）
- `global.css` 末尾新增 v7.6.0 段（无 `@media` / 无裸 hex / 无字号）

### 信息架构重排（功能零删减）
- 顶部「当前外观」摘要：头像 + 昵称 + 简介 + 当前主题中文名（主题包名 / 预设中文名 / 自定义配色）+ 5 色板 + 一键回滚
- 「② 换主题」：`布局主题包`（章回 / 梦屿）与 `配色预设`（15 套）合并到同一区块、统一卡片；当前生效卡片高亮 + 「当前」徽标；预设点一下立即生效并提示，主题包应用后整页刷新
- 「③ 高级设置」`<details>` 默认折叠：首页壁纸（含媒体库选择）、主题工坊（可视化调色 + 真实前台 iframe 预览）、我的主题库（含导入 JSON）、自定义主题 JSON
- 原 500 行脚本与全部 id 保留（`wsBase` / `wsFields` / `tcMarketGrid` / `tcJson` / …），旧守卫 `test_theme_center` / `test_theme_library` / `test_wallpaper_media_ref` / `test_dream_theme_v710` 全绿

### 守卫与验证
- 新增 `tests/test_theme_center_redesign_v760.py`（10 条）：三段式结构与站点形象要素、保留旧守卫 token、`safe_logo_url` 白名单、`/api/site` 下发与脏值清洗、profile 权限（未登录 / 普通管理员 403、超管 302 + 跳回 `#tc-brand`）、三字段写入 + 审计、非法头像不覆盖旧值、留空清除、App.vue 顶栏 + 抽屉渲染头像、样式段约束
- 变异验证 7/7 红（`safe_logo_url` 放宽 / `site.py` 去清洗 / profile 覆写受保护逻辑 / profile 审计 target 改名 / App.vue 去掉顶栏 img / 高级区加 `open` / 样式段加 `@media`）
- 全量：**1745 passed / 0 failed**（1 skipped）；ruff 0；`lint_debt.py` 256 基线无新增；`check_i18n.py` 通过；`vite build` 通过（入口 `index-BE6jZSlV.js`）
- 无新 `/api` 接口（总数 173 不变）；无迁移（head 仍 `f3b8d1c6a2e4`，表数 45）；无新依赖；前端需重建

## v7.5.0（2026-12-29 · 移除微动态兼容层：7 条接口 + 后台页 + 两张空表）

来源：站主问「既然微动态不要了，是不是不必保留接口兼容」→ 复核证据：`moment` / `moment_comment` 两表均 **0 行**；前端零引用；`www.llhhy.cn.log` 全量 247 条相关命中里，v7.2.0（12-27）之前带 `Referer: /square` 的是旧前端行为，之后只剩 curl×4、Baiduspider 渲染旧快照、无 Referer 的 Nexus 5 UA（都是爬虫 / 探测，无一条 POST）；`/api/mobile/moments` 全日志仅 1 次（10/13），`/api/mobile/*` 12 月整月 0 次。站主选「一次删干净（含空表）」。

### 删除
- **公开接口 4 条**（`myblog/api/social.py`）：`GET /api/moments`、`POST /api/moment`、`POST /api/moment/<mid>/like`、`POST /api/moment/<mid>/comment`；同文件保留 `GET /api/feed/circle`、`GET /api/social-accounts`（原 import 里的 `db` / `stats` 与 4 条路由一并清掉）。
- **移动端接口 3 条**（`myblog/api/mobile.py`）：`GET /api/mobile/moments`、`POST /api/mobile/moment`、`POST /api/mobile/moment/<mid>/delete`，及 `_moment_json()`、models 导入里的 `Moment`。
- **后台**：`myblog/admin/moments.py`（5 条路由）、`templates/admin/moments.html`、`moment_edit.html`、`admin/__init__.py` 的 `from . import moments`（菜单 v7.2.0 已撤，但 URL 直达仍能进）。
- **服务层**：`api/common.py` 的 `_moment` / `_mcomment` 与 `Moment, MomentComment` 导入；`models.py` 的 `Moment` / `MomentComment`。
- **数据表**：新增迁移 `f3b8d1c6a2e4_drop_moment_tables.py`（down_revision `e7a4c9d2b8f1`）：幂等 drop `moment_comment`、`moment`（先子后父）；downgrade 按原模型定义重建两张空表。线上表数 47 → 45。
- **测试 / 文档**：删 `tests/test_moments_admin.py`；`test_square_retire_v720.py` 去掉「保留兼容」两条、只留前端形态；`test_diagnostics_v4110.py` 的 ADMIN_PAGES 去掉 `/admin/moments`；`test_api_mobile.py` 删「微动态发布与删除」、403 列表去 `/api/mobile/moments`、CSRF 用例改走 `/api/mobile/announcement`（并清掉该用例写入的审计，防 SQLite id 复用污染 `_audit_count`）、`_drop` 去 `mids` 参数；`API.md` 删 7 条并按新口径改计数（180 → 173；社交广场 6 → 2、移动端 74 → 71，`mobile.py` 66 → 63），示例中的 `/api/moments` / 「微动态发布 5 次/分钟」与模块树注释同步清掉。

### 守卫与验证
- 新增 `tests/test_moments_removal_v750.py`（7 条）：7 条路由不在 `url_map` 且公开请求 404、邻居接口（`/api/feed/circle`、`/api/social-accounts`、`/api/mobile/overview`）仍在、幽灵文件与 admin 导入已删、模型与序列化器已删、源码无残留路由定义、迁移 head `f3b8d1c6a2e4` 且 drop 两张表 + downgrade 重建、`API.md` 条目与计数同步。
- 变异验证 4/4 红：回潮 `/api/moments` 路由 / 恢复 `moments.html` 空壳 / 迁移 drop 改错表名 / `models.py` 写回 `class Moment`（均已还原）。
- 迁移实测（临时库）：`upgrade` 到 `f3b8d1c6a2e4` 后 `moment` / `moment_comment` 不存在；`downgrade e7a4c9d2b8f1` 重建两表（列与原模型一致）；再次 `upgrade` 幂等。全新库迁移到旧 head 时本无这两张表（迁移对全新库是 no-op）。
- 全量：**1735 passed / 0 failed**（1 skipped）；ruff 0；`lint_debt.py` 256 基线；`check_i18n.py` 通过。前端源码无改动（不重建）；无新依赖；`gunicorn_conf.py` 未动；数据库删 2 张空表（head `e7a4c9d2b8f1` → `f3b8d1c6a2e4`）。

## v7.4.0（2026-12-29 · 主动互动闭环：回复通知 / 点赞与表情服务端去重 / 收藏稍后读 / 分享积分 / 读者榜 / 留言匿名）

来源：站主问「现在有哪些功能，特别是主动互动环节」，盘点后暴露 6 处断点（评论被回复无通知、无收藏、点赞与表情不去重、积分榜无前台页、留言板前后端口径不一致、分享积分预留未接）→ 站主确认「全部都做」，并同意新增一张 `reader_action` 表（**只加新表、不改既有表**）。

### 数据层
- 新增 `ReaderAction`（`models.py` + 迁移 `e7a4c9d2b8f1_reader_action.py`，down_revision `b7c2e91a4d63`）：`reader_id + kind + target_id + extra` 唯一键，承载三类动作 —— `like`（文章）/ `fav`（文章）/ `react`（评论，extra=emoji）；迁移幂等（已 create_all 的库不重复建），可 downgrade。
- 新增服务模块 `myblog/reader_actions.py`：身份口径 = 登录账号（按 `Reader.user_id` 合并全部设备读者档案）/ 匿名 `reader_token` Cookie；**登出后残留的已绑定 Cookie 不再代表原账号**（匿名读写新建匿名档案，避免共享设备串号）；提供 `record / remove / has / mine_for / attach_cookie`。

### 六项互动改造
- **评论被回复通知**：`utils/web.py::notify_reply`（父评论作者能对应到注册用户、且非自己回复自己才发）；`api/posts.py` 评论提交时若已通过审核立即发；走审核流的在 `admin/comments.py` 通过（含批量）时补发且不重复；`link = /post/<slug>#comments`。SSE 通知流按 Notification 增量推送，实时层零改动。
- **点赞按读者去重**：`POST /api/post/<slug>/like` 先查 `reader_action` 再记，已赞幂等不再 +1；响应加 `liked`；`GET /api/post/<slug>` 加 `liked` / `favorited`；`LikeButton.vue` 改用服务端 `liked` prop（删 localStorage）。
- **评论表情按读者去重**：`POST /api/comments/<cid>/reactions` 记录 `reader_action`，重复 add 不再加计数、remove 只在自己记录存在时减（历史计数不会被任意人清零）；POST 补可见性校验（与 GET 同口径，私密文章评论 404）；GET 增加 `mine`；`CommentForm.vue` 用 `d.mine` 替代 localStorage（删 `reacts_*`）。
- **收藏 / 稍后读**：`POST /api/post/<slug>/favorite`（add/remove 幂等）+ `GET /api/favorites`（可见文章 + `saved_at`）；前端 `lib/favorites.js`（模块级响应式集合、initSite 拉取）+ 文章页 / 卡片收藏按钮 + `/favorites` 页面 + 抽屉 / 更多菜单入口；登录后按账号跨设备合并。
- **分享积分接上**：新增 `POST /api/post/<slug>/share`（`gamify.award_interaction_info("share")`，+3 / 篇 / 天，`PointLog` 唯一键去重）；`SharePanel.vue` 在复制成功 / 系统分享 / 外站入口点击 / 二维码打开时上报，加分则更新 `state.reader.points` 并提示「分享成功，积分 +3」。
- **留言板登录口径统一**：后端本就允许匿名（带 author），前端 `GuestbookView.vue` 去掉「仅登录可见表单」，匿名补昵称输入（`name="author"`），与评论一致；`guestbook_tip` 文案同步、移除 `guestbook_login_hint_a/b`。
- **读者榜前台页**：`/leaderboard`（LeaderboardView）展示我的积分 / 勋章 + `/api/reader/leaderboard?limit=20` + 积分规则；无新接口。

### 接线与样式
- `router.js` 增 `/favorites`、`/leaderboard`；`App.vue` 抽屉与「更多」下拉各加入口；`store.js` 新增中英文 key（`favorites` / `leaderboard` / `fav_*` 等），`initSite` 末尾 `await initFavorites()`。
- `global.css` 追加 v7.4.0 段（收藏按钮 / 收藏页 / 读者榜 / 留言昵称输入）：无 `@media`、无 `!important`、无裸 hex、字号全走 `--type-*` 令牌。

### 守卫与证据
- 新增 `tests/test_interactions_v740.py`（16 条）：回复通知（含审核通过补发不重复、自己不通知）、点赞去重、表情去重 + `mine`、收藏幂等 + 跨设备、分享积分按篇按天去重、留言匿名、前端接线与样式段约束、迁移锚点。
- 变异验证 7/7 全红：评论通知调用 / 审核补发 / 点赞去重分支 / 表情 add 计数分支 / 跨设备 reader 合并 / 分享按篇去重 / PostView `syncFav` 各改坏一处 → 对应用例红（已还原）。
- 迁移实证：临时库 `flask db upgrade` 至 `e7a4c9d2b8f1`（`reader_action` 6 列 + `uq_reader_action` 唯一索引 + 2 普通索引）。
- 全量：**1738 passed / 0 failed**（1 skipped）；ruff 0；`lint_debt.py` 256 基线无新增；`check_i18n.py` 通过；`vite build` 通过。无新依赖；前端需重建；数据库新增 1 张表（head `e7a4c9d2b8f1`）。

## v7.3.1（2026-12-29 · 目录瘦身：只列 h2 + 限高内部滚动）

来源：站主反馈「v7.3.0 的更新体验不到」。线上真浏览器实测（`post-16`，1280×900）：
- 目录是 `static` 定位、位于页面顶部 `top=363px`、高 **1246px**（h2+h3 共 34 项，占 1.5 屏），把正文整体推下去；
- 滚到中段（`scrollY=9515`）时目录 `top=-9152px` 早已滚出视口 —— v7.3.0 的高亮状态在 DOM 里是对的（当时是「五、未来汽车工业…」），但用户看不到目录；
- 手机 390×844 下 `.toc` 为 `display:none`（既有规则，本版未改）。
v7.3.0 验收只测了 DOM 状态、没测可见性，这是漏项。本版只做形态收敛（不动布局、不加粘性定位）：

- `PostView.vue`：`buildToc()` 只列 `h2`（h3 不进目录、不再分配 id → 不留无引用锚点）；`_tocHeadings()` 同步只认 `h2[id]`；模板去掉 `toc-sub` 分支，目录项不再带 `level`。
- `global.css` 追加 v7.3.1 段：`.toc { max-height: 260px; overflow-y: auto; overscroll-behavior: contain; }`（约 8 项可见；`post-16` 目录从 1246px 降到 ≤260px）。
- 守卫 `tests/test_toc_slim_v731.py`（4 条）：只列 h2 / 高亮只认 h2 / 模板无 `toc-sub` / 限高为具体像素且无 `@media`、`!important`、裸 hex、无粘性定位。变异验证：改回 `h2, h3` → 红；`max-height: none` → 红（已还原）。
- 全量：**1722 passed / 0 failed**（1 skipped）；ruff 0；`lint_debt.py` 256 基线；`vite build` 通过。无接口变化、无迁移、无依赖变化；前端需重建。

## v7.3.0（2026-12-29 · 打磨版：文章页 TOC 滚动联动 + 正文图片尺寸占位 + 文档归档）

来源：站主给出《后续升级方向与展望（v7.2.0 之后）》，评估后取第一批 —— 按「可回退、零迁移、先兑现再扩功能」原则，只做体验与工程债。本版**不新增接口、不改表结构、无迁移、无新依赖**。

### 1. 文章页 TOC 滚动联动（A1）
- `PostView.vue`：目录此前只有点击跳转、无当前章节高亮。新增 `scroll` + rAF 的当前章节计算（「最后一个上沿越过 120px 的标题」），命中项加 `li.toc-active` 与 `a[aria-current="location"]`；点击目录后 600ms 锁定点击项防抖；滚到文末强制高亮末节；卸载时移除监听并取消 rAF；`buildToc()` 换篇时重置。
- `global.css` 追加 v7.3.0 段：色条（`::before`）+ 字重 600 双通道（不只靠颜色），颜色走 `--accent`（浅底 4.78:1 / 深底 4.70:1）；无新 `@media`、无 `!important`、无裸 hex。
- 顺带修：文章页 `h2`/`h3` 补 `scroll-margin-top: 86px` —— 此前点击目录标题会顶到 58px 吸顶头之下（`/docs` v4.12.0 已修，文章页漏了）。

### 2. 灯箱注释纠偏（A2）
- `PostView.vue` 灯箱注释仍写「未做完整焦点陷阱」，而 `lbKey` 的 Tab 分支早已实现首尾循环、打开聚焦关闭按钮、关闭归还焦点 —— 注释与实现不符（注记滞后），改为事实描述；实现一行未动。

### 3. 正文图片尺寸占位（防 CLS，B1）
- `utils/render.py` 新增 `_fill_img_size()`：bleach 之后按 `src` 一次 `IN` 查询 `MediaAsset.width/height`，给站内 `/static/` 图片补 `width`/`height` 属性（与 `loading="lazy"` 同一注入思路，**不放宽白名单**）；外链 / 查不到 / 无宽高记录原样返回；无 app 上下文或查询异常静默回落。
- `_RENDER_VERSION` **5 → 6**：渲染输出变了，旧 `content_html` 缓存整体失效重渲染（`test_render_allowlist_ratchet` 同步为 6）。
- 样式前提已存在：`.post-body img { max-width: 100%; height: auto }`，不会拉伸。

### 4. 文档债（F1 / F2）
- **F2 CHANGELOG 归档**：主文件 202,476 B（上限 204,800 B，仅余 2.3 KB）→ 搬出最老 12 段 v4.8.4 ~ v4.13.1 到 `docs/archive/CHANGELOG_v4.8.4-v4.13.1.md`（-38.9 KB，主文件回落到 163.5 KB），头部留指针并同步 `test_doc_archival.py` 的 PAIRS（anchor 与 stale 均取最老段标题 v4.8.4）。
- **F1 ROADMAP 校准**：头部 / §一 从 v4.13.1 校准到 v7.3.0；§二 补 v6.0→v7.3 演进主线、`A 社交聚合` 改为博客圈（微动态 UI 已撤）；§三.1 补 v7.3 之后候选与 Pillow CVE 豁免、lint 基线校准为 256（BLE001 244 / ARG 1 / F401 3 / S110 1 / SIM 7）；§三.2 补 PWA / Web Push / 无限滚动 / 恢复微动态 / 「N 人正在读」等不做项。

### 5. 守卫与验证
- 新增 `tests/test_post_toc_v730.py`（8 条）：模板标记 / 计算函数与清理 / 点击锁定 / 换篇重置 / 灯箱注释与实现 / 样式纪律（无 @media / !important / hex）/ 不只靠颜色 / 锚点避让。
- 新增 `tests/test_img_size_v730.py`（7 条）：站内补尺寸 / 外链不补 / 查不到原样 / 无宽高不补 / AVIF `<picture>` 兼容 / 无 app 上下文不炸 / 白名单未放宽。
- 变异验证：去掉 `_fill_img_size` 调用 → 2 条红；`font-weight: 600` 改 400 → 1 条红（均已还原）。
- 全量：**1718 passed / 0 failed**（1 skipped）；ruff 0；`lint_debt.py` 无新增（256 基线）；`check_i18n.py` 通过；`vite build` 通过。无迁移（head 仍 `b7c2e91a4d63`）；前端需重建。

## v7.2.0（2026-12-27 · 读者在场感：停留提示 / 继续阅读 / 读完回执 + 微动态轻撤）

来源：站主希望站点不再「冷冰冰」，能主动回应读者（如停留久了给提示）。定调为**原位、轻量、可忽略**——不弹层、不抢焦点、不上报隐私；先做纯本地的第一层三件套（带 Setting 开关，可整体回退），设计文档见 `docs/reader-alive-design.md`。同期站主确认线上微动态从未被使用（`/api/moments` total=0），按「轻撤微动态、保留博客圈」处理。

### 1. 停留提示（卡片原位）
- `PostCard.vue` 新增 `.ra-dwell`：文章无封面时也保持原有卡片高度，出现时只是右下角一行「点开读全文 · 约 N 分钟」+ 关闭 `×` 与轻描边，**不弹层**。
- 触发条件全在本地、零请求：页面可见 + 窗口聚焦 + 30s 内有交互；卡片 ≥60% 在视口内**持续 20s**（列表开始观察后 8s 宽限）；同一时刻**全站只提示一张卡**（8s 自动收起并暂停其它卡计时）；每会话全站最多 2 次；关闭后该篇**永久不再提示**。
- 可访问性：提示容器 `role="status"` / `aria-live="polite"`；关闭为原生 `<button>`（不占 Tab 顺序之外的新焦点）；不自动移动焦点。

### 2. 继续阅读（本地进度）
- `lib/reader-alive.js`：localStorage 存最多 **20 篇 / 30 天**的进度与标题（只增不减：回顶部重读不会把进度抹回 0；隐私模式/存储失败降级内存）。
- 新增 `components/ResumeBar.vue`，接入首页（梦屿 + 经典/章回两分支）、分类、标签、系列详情：有未读完记录时在列表顶部显示一行「继续读《…》· 已读 42%」，点击带 `?resume=1` 进入文章。
- 文章页新增「上次读到 42% · 继续」胶囊；只有点击胶囊或 URL 带 `?resume=1` 才恢复滚动（先 `router.replace` 清参数再滚，避开路由 `scrollBehavior` 把页面拉回顶部）；不自动跳转、不打断当前阅读。

### 3. 读完回执（文末内联）
- 进度 ≥ 95% 且本文页内停留 ≥ `max(30s, min(预计阅读时长 × 30%, 180s))` 时，在文末分享栏之前内联出现 `.ra-finish`「读完啦 · 全文约 N 分钟」；每会话每篇 1 次。
- 只引导到**已有**点赞按钮（`LikeButton`）与评论区（`#comments`），不复制第二个点赞组件、不打开弹层；预计时长按 30% 算对超长文过久，故设 3 分钟封顶（`FINISH_MAX_MIN_MS`）。
- 新增 14 个中英文词条（`store.js`）；样式追加 `global.css` 的 `v7.2.0 · 读者在场感` 段：全部 token 化、无 hex / `!important` / 新 `@media`，`data-motion="off"` 与 reduced-motion 下静态呈现。

### 4. 开关与下发
- 新增 `Setting.reader_alive`（`off | hint | full`，默认 `hint`，出口非法值回落默认）；后台「站点设置」（④ 链接后缀规则与语言卡末尾）新增「读者在场感」下拉（关闭（不认识我）/ 轻提示（默认）/ 全部（预留））；`/api/site` 下发 `reader_alive: {mode}`。`off` 时三处入口一律不渲染、不读写本地存储。**无新接口、无迁移、无表结构变化。**

### 5. 微动态轻撤（`/square` → 博客圈）
- `SquareView.vue` 重写：删除发布框、「我的动态」、微动态卡、点赞/评论及 `.sq-moment*` 样式与请求；只保留友链 RSS 聚合（刷新按钮）与指向 `/social` 的关注入口。
- 导航/面包屑/词条把「广场」改为「博客圈」（`t('circle')`，删死键 `square`）；后台 `admin/base.html` 移除「💭 微动态」菜单。
- **兼容保留**：`myblog/admin/moments.py`、`/api/moments`、`/api/moment*`、`Moment` 表、`/api/mobile/moments*` 均未删除，旧链接与管理接口仍可用。

### 6. 守卫与验证
- 新增 `tests/test_reader_alive_v720.py`（13 条）：阈值与开关默认、零网络上报、只增不减进度、无重复像、`aria-live`/原生按钮、样式纪律、`off` 零渲染等；6 处变异验证全部变红。
- 新增 `tests/test_square_retire_v720.py`（4 条）：`/square` 不再请求 `moment` 接口、导航用 `circle`、后端接口保留、后台无微动态菜单；4 处变异验证全部变红。
- 真实数据（线上 `/api/posts`、`/api/site`）CDP 验收：停留提示宽限/出现/关闭/频控、继续阅读条、文章页胶囊与 `?resume=1` 恢复、读完回执、评论区跳转 12/12；`off` 模式零渲染与 390px 不溢出 4/4。
- 全量 **1700 passed / 1 skipped / 0 failed**；`lint_debt` 基线 256 无新增；`npm run build` 通过。
- **CI 依赖扫描临时豁免**：Pillow 13.0.0 命中新披露的 `CVE-2026-137940`（GHSA-rr9w-vmjp-9cg9，仅 `ImageMath` 对伪造 mode-I TIFF 做 ÷/-1 或 %/-1 触发；本站只用 open/resize/ImageDraw/ImageFont，未用 `ImageMath`）。上游 `13.0.0` 即 `last_affected`、PyPI 尚无修复版，故 `.github/workflows/ci.yml` 的 `pip-audit` 暂加 `--ignore-vuln CVE-2026-137940`（注释写明原因与到期条件）；待 Pillow 发修复版后抬 `requirements.txt` 下限并移除该参数。

### 7. 合并前独立评审修正（PR #58）
- **修复「降级内存」不生效**：`reader-alive.js` 的 `_readJSON` 在 storage 读不到值（隐私模式 / 配额满时 `setItem` 抛错，`_writeJSON` 只写进了 `_mem`）时直接返回 fallback，从不回落 `_mem[key]` → 同一页里刚记的进度 / 会话频控立刻丢失。改为先读 storage、读不到回落 `_mem`；守卫补断言钉住这一行。
- `admin/base.html` 移除微动态菜单时「系列管理」那行多缩进 2 空格（纯格式），已对齐。
- 复核：真实构建产物 + 真实 `/api/site` 数据无头验收 20 项（ResumeBar 显示与跳转清参恢复位置、停留提示出现/互斥/关闭写 `never`、滚动写进度、胶囊「继续」滚动、读完回执内联与评论区跳转、`off` 模式不渲染不写存储、390 不溢出、`/square` 只留博客圈）；变异 8 项关键回退全部被守卫捕获（另 1 项「仅恢复 import 不调用」无行为变化）。

### 8. 随版依赖更新（dependabot #59 / #60 / #61）
- 后端：`markdown` 3.11.4 → **3.11.5**（smarty 引号修复等）、`pypinyin >=0.56.0,<1.0`（0.56.0 修复盲文韵母拆分等）。
- 前端：`dompurify` **3.5.2**（修复 SAFE_FOR_TEMPLATES / FORCE_BODY 绕过）、`vue-router` **5.7.7**、`vite` **8.4.6**（前端必须重建）。

**无接口路径增减 / 无迁移 / 无表结构变化、`gunicorn_conf.py` 未动；依赖为小步更新（见 §8）；前端有改动 → 必须重建**（新增 `ResumeBar` chunk，`PostCard`/`PostView`/`SquareView`/入口 chunk hash 变化）。守卫 17 条（`test_reader_alive_v720.py` 13 + `test_square_retire_v720.py` 4），全量 **1701 passed / 0 failed**。

## v7.1.0（2026-12-26 · 新主题「梦屿」：宽幅原创动漫卷首 + 天蓝白卡三栏）

来源：站主希望参考 [`halo-theme-dream`](https://github.com/nineya/halo-theme-dream)（MIT，© 2021 Nineya）做一版二次元清新主题。先核版权：只借鉴「宽幅横幅 + 天蓝白卡三栏」的气质与版式思路，**代码与素材全部独立重写**，未复用其 CSS/JS、图片、字体（WenCang / AlimamaDaoLiTi）、表情、`.cur` 光标、Live2D 模型或 DREAM Logo；来源与独立重写声明写入 `mengyu.json.source` 与 `DESIGN.md §8`。

### 1. 新增内置主题包「梦屿」（id `mengyu`，`layout.mode = "dream"`）
- 亮色 token：accent `#0b76b0`、天蓝底 `#eef6fd`、白卡 + 大圆角（10/16/22px）+ 蓝调柔和阴影，无衬线系统栈（梦屿专属；章回仍用站内宋体）。暗色由 OKLCH 自动推导；亮/暗 `text` / `text_muted` / `text_faint` / `accent` / `nav_fg` 与 `on_accent` 均 ≥ 4.5:1（三层明度顺序保持）。
- `myblog/theme_bundles.py` 的 `LAYOUT_MODES` 增加 `dream`；后台主题工坊布局下拉增加「梦屿」；`css` 保持为空（视觉走编译期 `global.css`，防 FOUC）。

### 2. 首页梦屿布局（`HomeView.vue`）
- **全宽横幅卷首**：站内原创插画 `vue-frontend/src/assets/mengyu-banner.webp`（2400×960，143KB，AI 生成：蓝天白云 / 风铃 / 银发少女剪影，无特定角色）为默认图；后台启用壁纸时亮/暗壁纸优先。居中站名 + 副标题 + DREAM ISLE 胶囊，深蓝渐变遮罩保证白字可读。
- **三栏**：左栏站点名片（站名首字渐变圆徽、站名/简介、文章/分类/标签数、进入归档、社交图标）与分类卡；中栏文章流；右栏复用既有 `Sidebar` 组件（不改其 DOM，用 `order` 重排为 搜索 → 最新文章 → 热门文章 → 标签，并隐藏订阅/RSS/天气/分类/统计/友链，标签只留前 18 个）。
- **无封面兜底**：`PostCard.vue` 在梦屿下为无封面文章渲染纯 CSS「梦境封面」（5 套渐变按 slug 哈希稳定取色、分类首字徽章、光晕/云层；装饰性重复链接带 `aria-hidden` + `tabindex="-1"`，不占 Tab 顺序、不对读屏重复播报）。
- **全站统一**：文章页/列表页/侧栏/页脚/顶栏毛玻璃在梦屿下同步换装；暗色自动适配。
- **响应式不新增 `@media`**（断点棘轮 27 已满）：≤1280 收起左栏（中+右两列）、≤820 收单栏且名片回到顶部；用 `html:root[data-layout="dream"]` 抬高特异性压过文件尾基础规则。

### 3. 守卫与适配
- 新增 `tests/test_dream_theme_v710.py`（14 条，含评审补充）：来源声明与 MIT/独立重写、源码目录禁止出现第三方素材名/扩展名、本地原创横幅、亮暗对比度与层级、枚举与后台字段、首页结构/仅复用 `/api/site` 与当前分页（无额外请求/AI）、无封面封面兜底与 Tab 顺序、每条样式带 dream 前缀、无新断点/`!important`、折叠特异性、暗色变量与 `data-motion="off"` 兜底。
- 同步适配两条既有守卫：`test_theme_library.py` 内置包列表断言不再假定唯一包排第一；`test_font_subset_v590.py` 允许「梦屿」有意使用无衬线系统栈（仍禁旧字体名，章回仍强制站内宋体）。

### 4. 合并前独立评审修正（PR #57）
- **外框留白修复**：原 dream 段把 `.site-frame-inner` 内边距全局清零 → 归档 / 统计 / 文档等普通页的标题、面包屑与内容贴住视口左缘（首页自带 `.dream-shell` 留白不需要全局清零）。改为只对首页生效：`:root[data-layout="dream"]:has(.home-page) .site-frame-inner { padding: 0; }`，普通页恢复默认 22/18/8、docs 恢复 24px；补守卫「非首页保留外框留白不被全局清零」。
- **清 v6.5.0 遗留的 lint 债务**（三个 PR 的 CI lint 都因它变红）：`ecosystem.py` 的 `try/except: pass` 改记告警日志、`docs_spec.py` 合并嵌套 if → `tools/lint_debt.py` 回基线 256、`ruff check .` 全过。
- 参考项目补来源链接：`mengyu.json.source`、`DESIGN.md §8` 与本节均带 `https://github.com/nineya/halo-theme-dream`。
- 变异验证 6/6 全部变红（source 去「未复用」/ 封面去 `tabindex="-1"` / 后台下拉去梦屿 / 留白回退全局清零 / 规则去 dream 前缀 / accent 改浅蓝）。

### 5. 随版依赖更新（dependabot #55 / #56）
- 后端：`redis>=8.2.1,<9.0.0`（抬高下限；修复 re_auth_callback / BlockingConnectionPool 崩溃、集群 topology 与带反斜杠的 MONITOR 解析）。
- 前端：highlight.js **11.13.0**、vue **3.5.48**、vue-router **5.7.6**、@vitejs/plugin-vue **6.1.2**、vite **8.4.4**（前端必须重建）。

**无接口路径增减 / 无迁移 / 无表结构变化、`gunicorn_conf.py` 未动；依赖为小步更新（见 §5）；前端有改动 → 必须重建**（新增 `assets/mengyu-banner-*.webp`，`HomeView`/`PostCard`/入口 chunk hash 变化）。守卫 14 条（`tests/test_dream_theme_v710.py`），全量 **1684 passed / 0 failed**。

## v6.5.0（2026-12-19 · 生态页实时化 + 后台生态管理：核验 / 隐藏 / 删除 / 立即清理）

来源：站主反馈「生态页数字总觉得很多人在用其实没有；等 24 小时才清理太慢了；后台要能单独验证站点是否真实存在」。

### 1. 公开统计改为实时在线口径
- 在线窗口 **2 小时**（心跳每小时一次）：`GET /api/ecosystem/stats` 的 `total` / `active` / `online` 只计近 2 小时有心跳且未被管理员隐藏的站点（含匿名）；`listed` 与 `sites` 只列其中愿意公开的在线站点，按最近心跳倒序，新增 `ago_minutes` / `online_hours` / `updated_at`，时间统一北京时间。
- 离线僵尸行不再撑高数字；自动清理阈值 **24 小时 → 3 小时**（删除后对方下次心跳按原 `site_key` 自动重新登记，无副作用）；后台可立即按 2 小时窗口清理。

### 2. 后台「🌐 生态管理」`/admin/ecosystem`（仅超管）
- 汇总卡（当前在线 / 总记录 / 离线待清理 / 已隐藏）+ 全量注册表：站点或匿名、安装 ID 前缀、本机/公开/匿名/隐藏徽标、版本、在线/离线、最近心跳（多久前 + 首次）、上次核验结果。
- **验证**：服务端探测 `{url}/api/health`，走统一 `outbound.open_url`（仅公网 http/https、固定已校验 IP、禁跟 3xx、6 秒超时、最多读 4KB）；区分已验证可达（带版本）/ 可访问但非本系统 / HTTP 错误 / 出站被拒 / 匿名无地址；结果记入 `Setting` 供页面展示，**不伪造也不刷新心跳**。
- **隐藏 / 恢复展示**：从公开展示与公开统计中移除/恢复，不删数据；**删除**：删单条并同步清隐藏标记与核验记录；**立即清理离线站点**：一键清掉超过 2 小时无心跳的记录。
- **无表结构变更 / 无迁移 / 无新依赖**：隐藏列表存 `Setting.ecosystem_hidden_sites`（上限 2000），核验结果存 `Setting.ecosystem_verify_results`（上限 500），删除/清理时自动清理孤儿条目。
- 写操作全部 `@super_required` + 全局 CSRF + `log_audit`；设置页与前台说明同步更新。

### 3. 前台生态页 `/ecosystem` 完善
- 三张卡：当前在线站点（含匿名）/ 公开展示中的站点 / 在线判定窗口；列表显示「x 分钟前心跳」与在线点、版本、首次/最近心跳；新增刷新按钮 + 每 60 秒自动刷新 + 失败重试态；说明如实写明在线窗口、自动清理与管理员核验。

**无接口路径增减、无迁移 / 表结构 / `gunicorn_conf.py` 变化；前端有改动 → 必须重建。** 新增守卫 14 条（`tests/test_ecosystem_manage_v650.py`：在线/隐藏口径、核验成功/非本系统/HTTP 错/SSRF 拒绝/匿名零请求、后台权限 403、隐藏恢复删除、立即清理、核验落库、CSRF、删除不存在记录），全量 **1670 passed / 0 failed**。

## v6.4.0（2026-12-18 · 文档页重做：三栏式接口手册 + 结构化 `/api/docs` + 实时跟随）

来源：站主反馈「文档页还是太难用、太难看」。旧 `/docs` 是把整份 `API.md` 整篇渲染成一个长页面，既没有目录定位也很难读。本版只重做文档页与它的数据接口，**内容仍然只在 `myblog/API.md` 维护一份**。

### 1. 前台 `/docs` 重做为三栏式接口参考页
- **左栏**：品牌与实时版本号、搜索框（`Ctrl/⌘+K` 或 `/` 聚焦，上下键选择 / 回车跳转）、指南列表（5 篇）、25 个接口模块目录（可折叠）；当前接口所在模块自动展开，侧栏自动滚动到当前条目。
- **中栏**：三类页面——指南（表格 / 列表 / 代码块，带语言标签、复制按钮、语法高亮）、模块概览（说明 + 接口卡片网格）、单接口详情（深链 `?p=<id>`，方法 / 路径可复制、鉴权徽标、说明 / 请求 / 成功响应 / 错误响应 / 备注分块展示，底部上一个 / 下一个）。
- **右栏**：本页目录，按正文标题或接口字段自动生成，滚动高亮。
- **手机端**：固定顶栏提供目录、搜索与当前页标题；目录改为滑出抽屉（遮罩锁滚动、Esc 关闭、焦点归还）。
- 样式全部用站点既有 token（明暗主题适配），不新增 CSS 文件与断点。

### 2. `GET /api/docs` 改为结构化 JSON
- 新增 `myblog/docs_spec.py`：把 `API.md` 解析为 `guides / modules / endpoints / fields` 结构；鉴权解析归一为 `public / login / admin / super / key / unknown`；接口页 id 由方法与路径稳定生成（如 `get-api-auth-me`）。
- 保留既有容错：文件缺失 / 读取失败 / 渲染异常 → `200 {"available": false, "reason": ...}`；所有 md → HTML 仍走 `utils.render_markdown`（bleach 白名单）。
- 删掉旧响应里已不再使用的 `html` 整篇字段与解析中间字段（`raw` 等）——单接口页只取所需字段，响应更小。

### 3. 实时同步：文档改了就生效
- 缓存键 = `API.md` 的 `mtime_ns + size` + 运行时路由签名：改文件或改路由后下一次请求自动重建；
- 响应与前端请求均 `Cache-Control: no-store`，刷新页面不读旧缓存；
- 每次构建比对运行时 `url_map`：运行时新增但 `API.md` 尚未收录的接口自动进入目录（`auto: true`，按最长路径前缀归入模块，说明取视图 docstring）；CI 同步守卫仍会要求补正式条目；
- 响应中的 `version` 取运行时 `APP_VERSION`，`doc_version` 取文档版本头。

### 4. 文档清理
- 移除 `API.md` 移动端章节里只用于给接口分组的 `**概览**`、`**文章**` 等加粗独立行，避免其混入模块导语或字段页脚；
- `API.md` 的 `/api/docs` 条目更新为结构化返回说明，并在「如何新增一个 API」补一句自动收录提示；
- `API.md` 头部版本与接口示例同步到 v6.4.0。

**无接口路径增减、无迁移 / 表结构 / 依赖 / `gunicorn_conf.py` 变化；前端有改动 → 必须重建。** 新增守卫 `tests/test_api_docs_structured.py` 共 10 条（结构覆盖 / 字段齐全 / 鉴权归一 / id 规则唯一 / 自动收录 / 缓存失效 / 无内部字段泄漏 / 版本取运行时等），全量 **1655 passed / 0 failed**。

## v6.3.0（2026-12-18 · AI 稳定化：超时 / 重试 / 容错解析 / 状态可见 / 后台任务）

来源：站主反馈「AI 时好时坏」。实查不是玄学，是 6 个工程问题叠加：超时 90s 长于网关 60s 截断、无重试、解析只认行首精确格式、失败无可见状态、后台生成同步阻塞 90s、状态不可观测。本版逐个收口，不改提示词、不改接口契约、不加依赖。

### 1. 超时 90s → 30s（`_llm_chat`）
- 原 `timeout=90`：反向代理 60s 就截断成 504，前端报失败而后端还在跑 → 典型「时好时坏」。
- 现默认 30s，调用方显式传 `timeout=` 仍尊重（兼容脚本/外部调用）。

### 2. 重试矩阵：只对瞬时故障重试 1 次（退避 1s）
- 首次 + 重试共最多 2 次请求：网络错误 / 超时 / HTTP 429 / 5xx 会重试 1 次；
- HTTP 401/403/404 等 4xx 不重试（配置错误重试也没用，直接给可读原因）；
- 错误信息翻成中文可读原因：`模型鉴权失败（HTTP 401），请检查 API Key` / `触发模型限流（HTTP 429）` / `请求超时（30s）（已重试 1 次）` 等。

### 3. 输出解析容错（`parse_ai_summary_reply`，API 与后台共用一份）
- 原实现只认「行首精确 `标签建议`」+ 全角冒号：模型加粗（`**标签建议：**`）、带列表/引用前缀、用半角冒号就会把标签混进摘要或解析出整行原文。
- 现规则：任意行去掉行首 Markdown 修饰（`# > - * •`）与全部 `**` 后以「标签建议」开头即识别为标签行，剥掉中英文冒号；其余行组成摘要；**没有标签行时整段作摘要、标签留空**，不再整次失败；标签行在前/在后都能正确拆分。
- `api/ai.py` 与 `admin/ai_summary.py` 原先各有一份解析循环，现统一调用同一函数（消除口径漂移）。

### 4. 失败不覆盖 + 状态可见
- 失败（超时/异常/模型返回空/仅标签行）绝不覆盖已有 `Post.ai_summary` / `Post.ai_tags`（成功且无新标签时也保留旧标签）。
- 新增 `record_ai_status` / `get_ai_status`：在 Setting 单键 `ai_llm_status`（固定 1 行 JSON，不随文章数增长）记录上次成功时间 / 失败时间 + 错误原因 + 文章 id；后台「AI 摘要」页与「LLM 接口配置」页顶部展示「上次成功：… ｜ 上次失败：…（原因）」。

### 5. 后台生成改后台任务（不占并发槽）
- `/admin/ai-summary/generate/<id>` 与 `/admin/ai-summary/batch` 原先同步跑（最长 90s / 270s），会长期占住 gunicorn gthread 并发槽；改走既有 `tasks.py`（`ai-summary-<id>` / `ai-summary-batch` 锁），提交后 302 带 `?task=<id>` 回页，模板轮询 `/admin/task/<id>`（3s）完成后自动刷新；单篇/批量并发防重入由 tasks 锁保证。
- 审计日志 `generate_submit` / `batch_submit` 记录提交；任务内仍写 `generate` / `generate_fail`（user 显式传 id，线程内可查）。
- `POST /api/ai/summary/<slug>` 保持同步契约与返回结构不变（编辑页 AI 按钮/外部调用零改动，文档已更新说明）。

### 守卫
新增 `tests/test_ai_resilience_v630.py`（14 条）：解析容错（加粗/半角冒号/前缀/标签在前/无标签行/只有标签行）· 默认超时=30s · 503/429/超时重试 1 次后成功 · 401 不重试 · 两次 429/超时最终失败且带「已重试」· 显式 timeout 兼容 · API 失败保留旧摘要/旧标签并记录失败状态 · API 成功走容错解析并记录成功状态 · 仅标签行保留旧摘要 · 后台单篇/批量路由提交任务且带 task= · 任务 worker 落库并记状态 · 管理页展示「上次成功/上次失败」与任务轮询脚本。变异验证：超时改回 90s / 重试改 0 / 解析改回严格行首 → 分别 2 / 3 / 2 红；恢复后 14 passed。

### 验证
全量 pytest **1643 passed / 1 skipped / 0 failed**（1644 收集，含新增 14 条守卫）；ruff 0、lint_debt 256 = 基线、i18n 132 key；本版无 Vue 前端改动（仅后端 + 后台 SSR 模板）→ **前端无需重建**。真实后台线程端到端验证：POST 生成 → 302 `?task=` → `/admin/task/<id>` 轮询 done → DB 写入 + 状态展示全链路通过。

**无接口 / 响应结构变化、无迁移、无表结构变更、CSP 未动。**

### 随发版合并的依赖更新（dependabot #52 / #53）
- 后端：`cryptography` `>=50.0.0,<51.0.0` → `>=51.0.1,<52.0.0`（Fernet / X.509 兼容；`pip install -r requirements.txt` 即可，无代码改动）。
- 前端：`vue` 3.5.46→3.5.47 · `vue-router` 5.5.3→5.6.1 · `@vitejs/plugin-vue` 6.0.11→6.1.1 · `vite` 8.4.0→8.4.1 · `dompurify` 3.5.0→3.5.1 → **必须 `npm ci && npm run build` 重建**（chunk hash 变）。

## v6.2.0（2026-12-17 · 后台极简写作页 /admin/write）

来源于站主反馈「写作太繁琐、没有写作欲望」。实查 `admin/edit_post.html`：770 行、55 个表单控件、17 个字段全平铺默认展开；新建无云端自动保存、无粘贴/拖拽上传、保存后跳走。本版新增极简写作页，只写正文即可发布，其余字段全部保留在折叠区，不动内容模型与任何推荐/搜索/通知逻辑。

### 新增：`/admin/write`（`myblog/admin/quick_write.py` + `admin/write.html`）
- **只写正文就能发**：标题缺省自动取正文首个非空行（去 Markdown 前缀，截 30 字）；摘要缺省取正文纯文本前 120 字；封面缺省取正文首个图片 URL（只接受 http(s) 或站内相对路径，拒绝 javascript: / data:）。slug / 字数 / 阅读时长沿用 `create_post_core` 既有逻辑。
- **默认发布 + 发布后不跳走**：POST 后 302 回 `/admin/write?ok=<id>`，页内显示「已发布 · 查看 · 编辑」并清空表单可继续写下一篇；PRG 防重复提交。取消「立即发布」则存草稿；定时发布照旧。
- **17 个字段一个不少**：摘要 / 分类 / 系列 / 标签 / 封面 / SEO×2 / 语言 / 译文组 / 定时 / 置顶 / 隐私 / 打赏 全在 `<details>` 折叠区，默认收起；标签区列出既有标签，点一下加入/取消；支持就地新建分类 / 系列（同名复用）。
- **权限分层与 `/admin/post/new` 完全一致**：普通登录用户可发；`is_pinned` 仅管理员/超管；`is_private` / `reward_*` 仅超管（表单值一律忽略）。
- **零 AI 依赖**：全部自动推导为本地确定性规则，发布流程不调用任何 LLM/AI 接口（守卫用 monkeypatch 把 `_llm_chat` 换成抛错验证）。
- **体验**：`Ctrl / Cmd + Enter` 发布；正文/标题 localStorage 本地草稿（`draft:llhhy:quick`）刷新不丢；粘贴 / 拖入图片走 `/admin/upload` 插入 Markdown；插入 / 封面上传复用 `script.js` 的 `bindUpload`；移动端文档流单列 + 底部 sticky 发布条。
- **入口**：后台侧栏（桌面 + 抽屉两处）「⚡ 随手写」与仪表盘 hero 区按钮；`myblog/admin/__init__.py` 显式导入注册。
- **CodeQL ReDoS 修复（同 PR 补丁）**：`_plain_text` / `extract_first_image` 原先对用户正文跑 `!\[[^\]]*\]\(...`、`\[([^\]]*)\]\(...`、`<[^>]+>` 等正则，大量未闭合标记（`![x](` / `[` / `<` 重复数千次）会平方级回溯；改为手写单趟线性扫描（`_iter_md_images` / `_iter_html_image_urls` / `_strip_md_links` / `_strip_html_tags` / `_strip_code_blocks`），病态输入从 >10s 降到 ~1ms，CodeQL 4 条 high 告警清零。守卫新增 `test_pathological_input_is_linear_not_redos` 断言 0.5s 内完成。

### 守卫
`tests/test_quick_write_v620.py`（17 条）：纯函数推导（标题/摘要/封面及不安全 scheme 拒绝）· 病态输入线性（ReDoS）· 页面渲染（大框 + `<details>` 折叠 + 全部字段名）· 只填正文可发（自动 title/summary/slug、默认发布、留页 `ok=`）· 显式标题优先 · 空正文拒发 · 高级字段落库 · 封面自动取首图 · 普通用户可发但置顶/隐私/打赏被忽略 · 超管高级标记生效 · 发布不调用 AI · `ok` 回页横幅 + 继续写 · 粘贴/拖拽/本地草稿存在 · 导航与仪表盘入口及显式导入。变异验证：破坏标题推导 / 去掉留页 `ok=` / 去掉置顶权限判断 → 8 红；恢复后 17 passed。

### 验证
全量 pytest 见交付报告；ruff 0、lint_debt 256 = 基线、i18n 132 key；本版无 Vue 前端改动（仅后台 SSR 模板 + admin.css + admin 模块）→ **前端无需重建**。

**无接口 / 响应结构变化、无迁移、无表结构变更、无新依赖、CSP 未动。**

## v6.1.0（2026-12-05 · 表单语义与焦点可见性）

v6.0.0 补齐了「可访问名 + 状态播报 + 验证码键盘可达」后，实码复查发现三件同为 WCAG AA/A 级、
且既有守卫（`test_wcag_contrast.py` 判对比度、`test_a11y_*` 判标签存在）都没覆盖的事。

### 1.3.5 输入用途（AA）：补 `autocomplete`
- 登录页：`username` / `current-password`（原来是 `new-password` 语义缺失，密码管理器不分登录与注册）；动态码沿用既有 `one-time-code`。
- 注册页：`username` / `email` / `new-password`（确认密码同为 `new-password`，浏览器会把两格当「设置新密码」一次填）。
- 评论表单昵称补 `nickname`、邮箱补 `email`。
- **不含验证码**：CAPTCHA 不是用户身份字段，浏览器不该填 —— 守卫按字段白名单断言，不做「所有 input 都要 autocomplete」的全量判定，避免逼出 `autocomplete="off"` 的噪音。

### 表单 `name` 属性（自动填充基础设施）
- 12 个表单控件全缺 `name`，只有 `id`。`id` 供 `label[for]` / `aria-label` 用，但自动填充与密码管理器认的是 `name`。
- Vue 的 `v-model` 不需要 `name` 提交，所以这层一直没人补 —— 属**语义基础设施缺口**，不是样式问题。
- 补齐：登录 3（username / password / code）、注册 5、评论 4、留言 2、侧栏 2。

### 2.4.7 焦点可见（AA）：后台 Markdown 编辑区
- `.md-pane textarea` 是 `border: none; outline: none` 且无任何替代焦点指示 —— 键盘用户进入编辑区看不到光标落点。
- admin.css 其余 7 处 `outline: none` 均有 `border-color + box-shadow` 替代，唯独这处漏。
- 补 `:focus-visible` 内嵌 `outline: 2px solid var(--accent)` + `outline-offset: -2px`：该 textarea 全宽无边框，外扩 box-shadow 会顶破分栏容器。

### 守卫
新增 `tests/test_a11y_semantics_v601.py`（8 条：5 个组件逐个断言 input 有 name / 登录 autocomplete / 注册 autocomplete 且不得用 current-password / 后台编辑区焦点替代）。
变异验证三处（去 login autocomplete、去 reg-pass name、删 focus 规则）均变红，恢复后 8 passed。

### 验证
全量 pytest 见交付报告；ruff 0、lint_debt 256 = 基线、i18n 132 key、vite build 通过（主包 178.71 kB 不变 —— 纯属性不增体积）。
真实构建产物含 `name`/`autocomplete` 属性。

接口契约不变、无迁移、无表结构变更、无新依赖；前端有改动 → 必须重建。前后台均受影响（admin.css 是后台样式）。

## v6.0.0（2026-12-05 · 暗色×主题对比度修复 + 表单无障碍）

来源：UI 设计全栈专家团三维度只读审查（视觉 / 体验 / 工程），本轮实施 P0-1 + P0-2；CSP 按用户决策留待下一轮仅去 `unsafe-eval`。

### P0-1 暗色 × 主题包交叉态对比度（三处实算低于 AA）
- **后台 / SSR 登录页**：`--accent` 亮色值注入写在 tokens.css 之后，同特异性但更晚，把暗色 accent 覆盖成亮色 —— 链接实测 3.91:1（默认蓝）/ 3.23:1（章回朱砂），按钮同理。修法：两个 SSR 模板改为 `html:not([data-theme=dark]):root { --accent: ... }`（复用项目 v3.17.1 的 `theme_nav_css` 现成范式，**无引号**防 Jinja autoescape）；`theme_css`（radius/font-size）拆到独立 `:root` 规则，避免暗色下丢失用户圆角/字号设置（二阶效应已处置）。
- **章回 × 暗色顶栏**：纸底墨色 `--zh-paper-fg` 无 data-theme 分支，落暗底只有 1.31:1。补 `:root[data-layout="chapter"][data-theme="dark"]:has(...)` 分支，文字走 `--zh-ink-fg`、hover 走暗朱砂（derive_dark 实算 5.86:1）。
- **朱砂印章**：`--accent + #fff` 在暗色 accent 提亮后只有 3.28:1。底色保留 `--accent`（DESIGN.md 把印章算「强调色四类落点」之一，改固定色会掉指标），前景字改走 `--on-accent`：暗色下是深字 `#0b0f14`（实算 5.87~6.04:1），亮色下仍是白字，明暗双向达标。
- **新增守卫** `tests/test_dark_theme_cross_v5140.py`（5 条）：三处交叉态 + 暗色 accent AA 实算 + 印章实底；三处分别变异回旧值均变红、恢复后全绿。既有 `test_chapter_paper_v5120.py` 按语义排除暗色分支（暗底不属「纸底墨字」），原断言强度不变。

### P0-2 表单无障碍与 i18n
- CommentForm / LoginView / RegisterView / GuestbookView / Sidebar：所有 input/textarea 补 `label.sr-only` + `aria-label`（placeholder 不再当唯一标签）；状态容器补 `role="status" aria-live="polite"`；验证码 `<img @click>` 改 `<button><img></button>` 包装（键盘可达 + focus-visible 环）。
- 核心流程文案（登录/注册/评论/留言/两步验证）全部走 `t()`；i18n 词典 zh/en 各补 30 key（102 → 132），缺键回退中文机制不变。
- `global.css` 补 `.sr-only` 工具类与验证码按钮样式。
- 修复一次 zh 词典块边界错误（新 keys 插在 zh 闭合之后导致 zh 读不到）——i18n 守卫当场抓出并已修正。

### P0-3 CSP 去掉 unsafe-eval（保留 unsafe-inline）
- 按用户决策收敛专家建议：专家建议「前后台分离 CSP + 去 inline/eval」，但 `unsafe-inline` 是 v5.4.5 起 `footer_html`（超管可写任意 JS 到页脚，产品明确要求）与后台 SSR 模板的运行依赖，简单删除会直接打断产品功能。故只去 `unsafe-eval`。
- 取证：前端 Vue 3.5 走 runtime-only 构建，源码与构建产物均零 `eval` / `new Function` —— 去 eval 功能零回退。
- 新守卫 `tests/test_csp_no_eval_v600.py`（4 条）：eval 必须消失 / inline 必须保留 / 其余 9 条 CSP 指令不变 / 前端无 eval 依赖；变异验证改回 unsafe-eval 立即变红。
- 真实验证：`/login` 响应头实际输出 `script-src 'self' 'unsafe-inline'`（无 eval），页面 200 正常。

### 验证
新增守卫 5 条 + 既有章回守卫 15 passed；全量 pytest **1599 passed / 1 skipped / 0 failed**（1600 收集，含新增 5 条守卫）；ruff 0、lint_debt 256=基线、i18n 132 key 通过、vite build 通过（主包 178.71 kB，+2.4 kB）。真实 Jinja 渲染验证：`/login` 输出 `html:not([data-theme=dark]):root { --accent: #196ddd }`，theme_css 独立规则保留。

接口契约不变、无迁移、无新依赖、无表结构变更；前端有改动 → 必须重建。CSP 未动（用户决策：下一轮只去 `unsafe-eval`，`unsafe-inline` 是 `footer_html` 产品功能依赖，不能简单删除）。

## v5.14.0（2026-11-29 发版 · SSE 实时推送：通知 / 待审计数 / 在线人数；含 v5.13.0 依赖升级）

站内通知此前**只有点开铃铛面板才拉一次**，红点不会自己更新；后台待审角标要刷新页面才变；在线人数 60 秒轮询。本版用一条 SSE 长连接同时替换这三条轮询路径。**新增 1 条接口（176 → 177）、无迁移、无新依赖、无表结构变化。**

### 为什么是「数据库游标 + SSE」而不是「发布订阅」

gunicorn 下 `workers=4` 是 **4 个独立进程**，内存订阅者表互不相通 —— A worker 里 `publish()` 推不到连在 B worker 上的浏览器。跨进程只有两条路：把 Redis pub/sub 变成**硬依赖**（本项目 Redis 一直是可选的），或**让每条连接自己盯库的游标**。选后者：事件源就是数据库行，`id > 游标` 即新事件，天然跨进程、幂等、断线重连不漏；代价是最坏 2 秒延迟（`SSE_TICK_SECONDS`）。

### 为什么必须有连接上限（本版最重要的设计约束）

gthread 下**一条 SSE 独占一个线程**。原配置 `4 workers × 2 threads = 8 槽`，若 8 个访客各开一个标签页，整站就没有线程接普通请求了 —— 这是「加了实时推送，网站反而打不开」的典型翻车。故：

- `gunicorn_conf.py`：`threads 2 → 8`，`workers` 仍为 4（**总槽 8 → 32**），`worker_class` 从隐式升级改为**显式** `'gthread'`，`timeout = 120`、`graceful_timeout = 10`（gunicorn 27 的 gthread 收到 TERM 后会等在途连接满该时长才退出，而 `update.sh` 只等 25 秒就强杀；合并前评审由 30 收紧为 10）
- `SSE_MAX_CONNECTIONS` 默认 **4/进程**（与 threads=8 配对：一半给长连接、一半给普通请求），全局 16 条
- 超限**立即**返回 `503 {fallback: "polling"}`，前端据此降级为轮询 —— **有界降级，不报错、不白屏**

### 实现要点

| 位置 | 内容 |
|---|---|
| `myblog/realtime.py` | SSE 内核：额度（幂等 release）、帧格式、事件源。零新依赖 |
| `myblog/api/realtime.py` | `GET /api/realtime/stream`，单端点承载三类事件 |
| `vue-frontend/src/lib/realtime.js` | 单连接复用 + 引用计数；后台标签页 60 秒后断开；**有界降级**：连续 3 次失败（建连失败 / 10 秒无 ready / 45 秒无事件帧）切轮询并每 5 分钟试探恢复 |
| `vue-frontend/src/App.vue` | 通知红点/列表、在线人数改由 SSE 驱动；SSE 就绪即停轮询，降级则恢复轮询 |
| `myblog/templates/admin/base.html` | 后台侧栏待审角标实时更新（只订阅 `pending`，不重载页面） |

- **名额归还有三条路径**：生成器 finally、`Response.call_on_close`、以及「生成器未被消费就废弃」时 `call_on_close` 兜底。`release` 幂等，重复调用只减一次 —— 漏一条就会「用一会儿永远降级成轮询」。
- **每轮 `db.session.remove()`**：长连接不能把 SQLAlchemy 会话攥在手里，否则一条只读推送能耗尽连接池。
- **未登录不查用户表**：流里只有 `online`；`notification` 查询强制 `user_id == 自己`。
- **Nginx 零改动**：靠响应头 `X-Accel-Buffering: no` 关闭缓冲；15 秒心跳续 `proxy_read_timeout`。心跳是 `event: hb` 事件帧（合并前评审由注释行改为事件帧，前端据此做停滞看门狗）。站点若前置 CDN，该响应头只对 Nginx 生效，边缘缓冲 / 断流时前端会在 3 次失败内退回轮询。

### 合并发版前独立评审（2026-11-29）

PR 自带的 R180 / R181 是作者自审计。合并前由未参与编写的架构师与 QA 独立评审：QA 在 PR 头提交上跑出全量 **1578 passed / 0 failed / 0 skipped**、真实服务冒烟 7 项、真实 Chrome 5 项全过，但独立实验复现了一个**上线前必须修**的前端缺陷；架构评审结论「有条件通过」。

- **前端降级缺陷（已修）**：`realtime.js` 原逻辑只在「从未 ready」时才降级。收到过一次 ready 的页面，之后服务端持续回 503（发版重启后全员重连而名额只有 16 条，或站主关掉 SSE）→ 5→10→…→60 秒无限重连、永不进入轮询，而轮询定时器早已停掉 → **在线人数与通知红点静默冻结**；另有「200 建立但一直没有 ready」无超时、「建立后被掐断」无上限两处同类漏洞。修法：失败计数只在收到 ready 时清零，连续 3 次（建连失败 / 10 秒无 ready / 45 秒无事件帧）一律切轮询并每 5 分钟试探恢复；心跳由注释行改为 `event: hb` 事件帧，客户端据此做停滞看门狗。Node 假 EventSource 新旧对照：旧版 570 秒内重连 13 次仍不降级，新版 3 次内切轮询。
- **其它修复**：SSE 推送的通知时间差 8 小时（`strftime` 输出的是 UTC → 改用与 `/api/notifications` 相同的 `fmt_bj`）；去掉应用自设的 `Connection` 头（逐跳头交给服务器）；`Retry-After` 的 tick 上限与生成器对齐（30 秒）；后台角标脚本失败计数在收到事件后清零；`graceful_timeout` 30 → 10；订正 `workers=2 × threads=16`、「sync worker」等过期注释。
- **守卫补强**：QA 变异验证发现 4 处盲区（去掉 release 幂等保护、生成器 `is_admin` 恒真、路由层 `is_admin` 判定、游标回放历史通知 —— 改坏后原 13 条守卫仍全绿）→ 已补 `tests/test_realtime_sse_guards_v5140.py` 5 条（旧连接的 release 回调不能偷走新连接的名额、普通用户流读满帧无 pending、管理员流对照、经路由按角色判定、游标不回放旧通知）与 `tests/test_realtime_client_fallback_v5140.py` 9 条（Node + 假 EventSource 下验证 8 类降级 / 恢复场景）；复验 4 个变异 + 1 个前端回归变异全部变红
- **明确不在本版处理**（已评估：最坏结果只是退回轮询，站点可用性不受影响）：匿名连接可占满 16 条名额且端点在 `bot_guard` 跳过前缀里、无每 IP 上限；半开连接最坏约 15 分钟才归还名额；在线人数与管理员待审计计数为全表扫描；长连接期间不复查登录态。
- **上线硬条件**：`gunicorn_conf.py` 不在后端 zip 里，必须**先**手动同步**再**跑 `update.sh`；gunicorn 27 只能在 Linux 服务器预演；SSE 经 EdgeOne 的真实表现须上线后实测（详见 `deploy_guide.md` 升级要点与 `SECURITY_AUDIT.md` R182）。

### 验证

- 新增 `tests/test_realtime_sse_v5140.py` **16 条**（帧格式、503 降级、响应头、名额归还/幂等、事件隔离、游标语义、管理员才收 pending、心跳事件帧、通知时间口径、tick 上限）
- 真实服务冒烟：`retry: 5000` + `ready` + `online` + `pending` 逐条落地；连接后插入一条通知，**约 2 秒内**收到 `notification` 帧，`unread` 计数正确；连接上限 503 与名额归还；长连接占满时普通接口不被饿死
- 真实 Chrome + 真实构建产物（Vite 8 / Vue Router 5）：首页 / 归档 / 文章 / 搜索路由正常，console 0 error；SSE 就绪后 65 秒内不再轮询 `/api/stats/online`，服务端关闭 SSE 后 3 次失败内恢复轮询
- 前端 `vite build` 通过；最终发版树全量 pytest **1595 passed**、0 failed、0 skipped（见上「合并并发版前独立评审」）

### 部署注意

- ⚠️ **必须重启 gunicorn**（`worker_class` 与 `threads` 都变了），否则新线程预算不生效、SSE 很快把 8 个槽吃满。
- ⚠️ **`gunicorn_conf.py` 不在 `myblog-backend.zip` 里**（`package.py` 只收 `myblog/`）：必须**先**把它同步到 `/www/wwwroot/myblog/gunicorn_conf.py`，**再**跑 `update.sh` —— 后者用服务器上的现役配置重启，顺序反了就还是 2 线程的旧配置
- ⚠️ 想关掉整个功能：`SSE_ENABLED=false`（前端自动全程轮询，无需改前端）
- ⚠️ 调大 `SSE_MAX_CONNECTIONS` 必须同步调大 `threads`，二者是同一份预算的两半
- **文档**：本条目让 CHANGELOG 涨到 202 KB（上限 200 KB），按体积守卫把最老的十三段 `v4.7.0 ~ v4.8.3` 归档到 `docs/archive/CHANGELOG_v4.7.0-v4.8.3.md`（-43 KB），主文件从 v4.8.4 起

## v5.13.0（2026-11-24 · 依赖升级：gunicorn 22→27 / Vite 6→8 / Vue Router 4→5）

**接口 / 表结构 / 迁移脚本零变化。但运行时依赖有变化**：服务器必须 `pip install -r myblog/requirements.txt` 后重启 gunicorn；前端必须重新 `vite build`（打包器换了，产物文件名全变）。

### 后端（`myblog/requirements.txt`）

| 依赖 | 原 | 新 | 说明 |
|---|---|---|---|
| gunicorn | 22.0.0 | **27.0.1** | 落后 5 个大版本。23.0.0 起 HTTP/1.1 解析收紧（拒绝空 uri、拒绝头部值含 CR/LF/NUL、移除 `--tolerate-dangerous-framing`），对「Nginx 反代 + 请求走私加固」是刚需；另含 chunked 解析中途断连的死锁修复。24.0.0 起 gevent≥24.10.1 / tornado≥6.5.0 的 CVE 下限（本项 sync worker，不受影响） |
| markdown | 3.11.2 | 3.11.3 | 补丁版 |

其余全部已是最新，未动：Flask 3.1.3 / Flask-SQLAlchemy 3.1.1 / bleach 6.4.0 / feedparser 6.0.14 / segno 1.6.6 / pypinyin 0.55.0 / Flask-Migrate 4.1.0；区间锁定 `cryptography>=50,<51`（实到 50.0.2）、`Pillow>=13,<14`（实到 13.0.0）、`redis>=8.1,<9`（实到 8.2.0）继续覆盖最新版。

### 前端（`vue-frontend/package.json`）

| 依赖 | 原 | 新 | 风险 |
|---|---|---|---|
| vue | 3.5.44 | 3.5.46 | 补丁 |
| dompurify | 3.4.17 | 3.5.0 | 补丁/次版本，XSS 净化器（`src/lib/sanitize.js`）必须跟最新 |
| vue-router | 4.6.4 | **5.5.1** | v4 用户零破坏（官方承诺）。本项目 `router.js` 为手写路由、无 `beforeEach` / `next()` 守卫，未用 `unplugin-vue-router`，故无代码改动 |
| vite | 6.4.5 | **8.3.8** | 两个大版本：换 Rolldown 打包器、CSS 压缩换 Lightning CSS、`build.rollupOptions` 更名 `build.rolldownOptions`。本项目 `vite.config.js` 只有 `plugins` / `server.proxy` / `build.outDir`，**全部不命中破坏点** |
| @vitejs/plugin-vue | 6.0.10 | 6.0.11 | 补丁 |

**顺带钉回浏览器目标**（`vite.config.js` 的 `build.target`）：Vite 8 默认 target 由 Chrome 107 / Safari 16.0 抬到 **Chrome 111 / Safari 16.4**，而微信内置浏览器（X5）与旧 Android WebView 常停在 Chrome 87~102 —— 用默认值会产出它们跑不动的语法，**构建期不告警、线上直接白屏**。显式钉回 `chrome87 / safari14.1 / firefox78 / edge88`，主包仅从 172.09 kB 涨到 172.86 kB（+0.77 kB）。

### 为什么 Vue Router 5 与 Vite 8 必须同批升

`vue-router@5.5.1` 的 peerOptional 是 `vite ^7.3.0 || ^8.0.0`。单升 router 会被 npm 直接 ERESOLVE 挡下（实测：`Could not resolve dependency: peerOptional vite@"^7.3.0 || ^8.0.0" from vue-router@5.5.1`）。两项绑成一轮。

**构建机 Node 需 ≥ 22.12**（Vite 8 硬下限；CI 写作 `"22"`，实测本地 22.22.2 通过）。

### 验证

- 全量 pytest **1561 passed, 1 skipped**，0 failed（与 v5.12.0 基线 1562 项一致；这是 PR 作者在该提交上的记录。v5.13.0 未单独发版，随 v5.14.0 一起发布，最终发版树的数字见 v5.14.0 条目）
- `ruff check .` 0 条；`tools/lint_debt.py` 256 = 基线 256；`tools/check_i18n.py` 通过（102 个 key）
- `gunicorn_conf.py` 的 10 个键在 gunicorn 27 的 115 个 setting 中**全部存在**（Windows 无 `fcntl`，`--check-config` 只能在 Linux 执行）
- Vite 8 / Rolldown 构建 536ms，产物 643K（`_vite_build30/`）

### 部署注意

- ⚠️ **前端不能沿用旧构建产物**：Rolldown 的 chunk 命名与 hash 全部变化，旧 `_vite_build*` 目录与新源码不匹配。
- ⚠️ **gunicorn 解析更严**：若 Nginx 侧有非常规重写产生空 URI 或异常头，升级后会开始返回 400。本项目配置未用 `--tolerate-dangerous-framing`，无配置迁移动作。

## v5.12.0（2026-11-12 · 章回纸墨精修 + 手机端排印 + 导航不迷路）

卷首主角 `font-weight:800` 在只有 400 字重的 OFL 子集上被浏览器合成假粗体（横竖等粗、字面发闷），再叠负字距/双层阴影/8px 粗线，装饰全上齐反而没了主角。**无接口 / 迁移 / 依赖 / 表结构变化，`update.sh` 未动。**

- **纸墨精修**：章回专属段（`:root[data-layout="chapter"]`）：400 字重、字距 `-.012em`、墨字 `#232a28`、去双层阴影、细线 8px→1px、印章去阴影缩小、最近更新并回左轴；顶栏白字翻墨。**按主题分流**：其余 14 套壁纸/白字/8px 粗线逐字保留，实测 classic 未被误伤。
- **手机端**：印章横排独立行 + safe-area、书眉简化、列表/长文页 ≤640 行宽与字号节奏；三宽度 `scrollWidth == innerWidth`。
- **导航**：面包屑（两级栏目级）、主导航可见当前态（Vue Router `aria-current` 已有，补视觉线）、抽屉 `role=dialog` + 焦点进入 / Tab 循环 / Esc / 归还汉堡。
- **守卫**：新增 `test_chapter_paper_v5120.py`（10 条）+ `test_nav_breadcrumb_v5120.py`（6 条），15 个变异点全红；`test_visual_max_v5100` / `test_design_north_star` 加段边界防误扫新层；卷首纳入字重 <600 判据。
- **验证**：全量 **1562 passed**、ruff 0、断点棘轮 27/27；真实 Chrome 分流两路 + 面包屑 + 抽屉键盘 + console 0。

## v5.11.2（2026-11-12 · PWA 整套移除 + 交互可达性修复）

`sw.js` 自 v3.21.0 起缓存名未 bump、缓存了 `/api/posts` 列表，是「发版看不到新内容」的一类真因。**无接口 / 迁移 / 依赖 / 表结构变化。**

- **移除**：安装按钮与整条 PWA 链路、`sw.js` / `manifest` / `offline.html` / 4 图标；入口留幂等的存量 SW 注销 + 缓存清理。
- **a11y**：铃铛、相册大图、搜索历史删除键改键盘可达；4 条焦点环改实色 2px outline。
- **反馈 / 对比度**：「全部已读」「退出登录」失败不再静默；7 处浅灰小字改用 `--text-muted`。
- **验证**：11 守卫 + 6 变异点全红；全量 **1545 passed**；Chrome 实测 Enter 可开面板 / 删历史，console 0。
- ⚠️ `rsync -a` 无 `--delete`，线上 7 个旧 PWA 文件需手动删。

## v5.11.1（2026-11-12 · 列表页调性统一：页首覆盖面补齐 + 卷内序号）

把 v5.11.0 立下的章回调性扩到全部索引页。**接口向后兼容（`labels` 多 5 键）、无迁移、无新依赖、无表结构变更、`update.sh` 未动。**

- **覆盖面**：线上实测标签/热门标签/搜索/系列列表/系列详情/年度/统计 **7 页只有裸 `.page-title`**，与分类/归档页的「眉标 + 衬线大标题 + 朱砂计数」是两套语言。按 `CategoryView` 模式补 `v-if="chapterOn()"` 三件套 + `v-else` 经典分支，计数用真实数据。
- **调性**：`.zh-page-head` 原居中，与首页卷首 `left:9vw` 破格相反 → 改左对齐（文章页标题刻意保留居中）；`.zh-page-seal` 原灰描边灰字 → 改**实底朱砂 + 纸白字**（6.4:1，明暗都达标）。
- **卷内序号**：纸白区 `.post-card::before` 用 CSS counter 出 01/02/03，零模板改动零数据依赖，以 `:not(.zh-chapter-dark)` 锁死（实测首页暗色横卡为 `none`）。
- **眉标可声明**：`LABEL_KEYS` 加 `tags_en`/`search_en`/`series_en`/`annual_en`/`stats_en`，章回包同步声明，模板带 `|| 'TAGS'` 回退。
- **守卫**：新增 `tests/test_list_pages_v5111.py`（8 条）；按「每一条含 `cardno` 的规则都必须隔离」收口，3 种变异全捕获。
- **验证**：全量 **1534 passed**、ruff 0；真实浏览器 light/dark × 1280/390 覆盖 10 页，console 0 error、无横向溢出。

## v5.11.0（2026-11-11 · 设计北极星：调性可声明 / 可校验 + 文章页层级修复）

把「设计意图散在 5703 行 CSS 里」收成一份**可断言的规格**，并修掉 v5.10.0 诊断里最后一处「主角缺失」。
**接口向后兼容（展示层新增 `design` 键）、无迁移、无新依赖、无表结构变更、`update.sh` 未动。**

- **`DESIGN.md`（新）**：调性承诺 / 唯一难忘元素 / 6 条可判定硬指标 / 实测表 / 架构判定 / 新增主题包 checklist，成为视觉决策的单一真相源。
- **主题包 `design` 契约**：`theme_bundles.py` 新增 10 种调性枚举与 `_f_clamp`，`design` 块（`tone` / `signature` / `type_jump_min` / `accent_share` / `asymmetry`）经校验并入 `clean` 与 `public_bundle`；显式写错 `tone` 拒绝整包（与 layout 同策略）。章回包 1.0.2 → 1.1.0。
- **推翻旧判断**：内置主题包 `css: ""` **不是缺陷** —— `#site-bundle-css` 在 `myblog/templates/`、`vue-frontend/index.html` 与构建产物中均不存在，是 `/api/site` 之后由 `applyThemeBundle()` `createElement` 的运行时注入点；首屏视觉写进 `css` 必然 FOUC。取证与结论写进 `DESIGN.md §5` 并由守卫钉住。
- **文章页层级修复**：`.zh-page-title` 由 `var(--type-xl, 22px)` 改为 `clamp(30px, 3vw + 8px, 44px)` + `text-wrap: balance`。桌面 **44/16 = 2.75×**（原 1.38×），390 为 30px（1.88×，为可读性主动让步）。`font-weight` 保持 500：OFL 子集只有 400 字重，≥600 会触发合成粗体。
- **守卫**：新增 `tests/test_design_north_star_v5110.py`（8 条，5 种变异验证）；`test_theme_bundles.py` 的前台契约键集显式扩一项 `design` 并钉死 5 个子键。
- **验证**：全量 **1526 passed**、ruff 0；真实浏览器 1280/390 文章页 console 0 error、无横向溢出。

## v5.10.0（2026-11-10 · 章回视觉推到极致：一个主角 / 不对称 / 朱砂强调）

资深评审取证后由站主选定方向 **A**，P1 卷首 + P2 分卷 + P3 对比度一次交付。
**接口契约不变、无迁移、无新依赖、无表结构变更、主题包 schema 与 `update.sh` 未动。**

- **诊断**：线上实测卷首主标题 44px / 副标题 16px（仅 2.75×）、文章 H1 22px / 正文 16px（**1.38×**）；主题包 `css` 字段 0 字节、章回语言硬编码在 `look.css` 的 47 条选择器；全仓 114 个守卫。结论是「每处都安全地好看，但没有一处推到极致」。
- **P1 卷首**：主标题 `clamp(24px,5.4vw,44px)` → **`clamp(52px,9.2vw,118px)`**（跳跃约 7.4×）；`.home-cover-inner` 从居中改**左对齐 9vw**；`coverStyle` 遮罩改**左深右浅三段渐变**，但仍消费 `veilOpacity`，后台遮罩浓度滑块继续有效；`.zh-hero-badge` 从 12px 胶囊改**朱砂竖排印章**（复用 `data-enter="1"`，模板零改动）；新增 `.home-cover-title::after` 8px 朱砂粗横线；`.zh-update-bar` 从居中墨色胶囊改**右下角大字排版**。
- **P2 分卷**：`/api/site` 的 categories 只有 `{count,name,slug}`、**无 cover 字段** → 用 CSS counter + 纸纹做**程序化卷号封面**（零数据依赖、不改表）；`FEN JUAN` 水印放大到 `clamp(72px,12vw,164px)` 并改朱砂淡印，刻意用 `color` 的 alpha 而非 `opacity`（避开 reduced-motion 块里 `opacity:1 !important` 的突变）。
- **P3 对比度**：根因是 `global.css:1582` 的 `:root[data-card="row"] .post-card .read-more` 浅字规则权重高于 `look.css:885` 章回层朱砂规则，而 `data-card="row"` 是**全站**属性 → 暗色横卡区的浅字**泄漏到纸白分类页**（实测 1.25:1，AA 需 4.5:1）。已把作用域收窄到 `.layout.zh-chapter-dark`，亮色页回落朱砂（≥4.5:1）。
- **守卫**：新增 `tests/test_visual_max_v5100.py`（11 条，已变异验证：把主标题改回 44px 立刻变红）。全程不新建 CSS 文件、不新增 `@media` 块（断点棘轮只许减不许增）、不动 `[data-enter]` 五串与动效参数名、不改两份 `tokens.css`；`look.css` 的 P2 章回块一行未动。
- **工程约束**：字号沿用既有 `clamp()` 惯例（不命中 `FS_LITERAL` 正则），新增 `var(--type-*, Npx)` 兜底值全部落在 `FS_FALLBACKS` 收敛表内；朱砂一律走 `var(--accent, #a8442a)` 兜底形式。

## v5.9.0（2026-11-10 · 前台字体换为 OFL 子集：后端包 27.96 MB → 约 4 MB）

京华老宋体 503 分片占发布包 88%，无法子集化 → 改用 **Noto Serif SC（SIL OFL 1.1）** 按站点真实用字生成单 woff2（0.61 MB / 2563 字形，缩小 40.8×）。🔴 三处真相源需同步：`themes.py` / `theme_packs/zhanghui.json` / `Setting.theme_tokens` 快照，只改前两者线上零效果。`package.py` 排除旧字体；守卫 `test_font_subset_v590.py`。**接口不变、无迁移、无新增生产依赖。**

## v5.8.0（2026-11-10 · 动效层补齐与章回质感：三档 motion 落地 / 错峰渐入 / 卷首入场与分章揭幕）

按「资深开发评审」的取证结论动手：主题包 schema 早有 `MOTION_LEVELS = (off, subtle, full)`、后台主题中心有对应下拉、`store.js` 也确实注入 `data-motion`，但 `global.css` 只实现了 `off` 一档（3 条 `transition:none`），`subtle`（当前激活档）与 `full` **零规则** —— 站主在后台选「明显」不会有任何变化。本轮先补欠账，再做质感，未引入任何动效库。

- **P0 · 三档真正生效**：`global.css` 末尾新增独立动效层，用 6 个 `--motion-*` 参数把时长 / 阶梯延迟 / 位移幅度做成档位变量；`full` 明显强于 `subtle`，`off` 归零并彻底关掉动画。`look.css` 的 P2 章回语言层**一行未动**（该块禁 `@media` / 禁 `!important` / 每条选择器必须带 `:root[data-layout="chapter"]` 前缀），`tokens.css` 与 `main.js` 的三行 CSS import 也未动（守卫冻结，不能新建样式文件）。
- **P0 · 渐入错峰与扩面**：`v-reveal` 从「每个元素各 new 一个 IntersectionObserver、无卸载解绑」改成**模块级单例 + `unmounted` 解绑**；`binding.value` 传列表序号，写入 `--reveal-delay`（55ms 递增、封顶 7 档，防长列表末卡久等）。覆盖从首页 8 张卡扩到**首页卡 + 分卷卡 + 分类页卡**。经典主题与无主题包时 `var()` 兜底值等于旧行为，观感不变。
- **P0 · 滚动性能**：`App.vue` 的 `onScroll` 旧实现每次滚动写 `bar.style.width`（触发 layout）且不合帧；改成 **rAF 合帧 + `transform: scaleX()`（合成层）**，回顶按钮从 `display:none/block` 硬切改为 `.is-visible` 的 opacity/pointer-events 过渡。
- **P1 · 卷首阶梯入场**：`HomeView.vue` 给徽章 / 标题 / 副标题 / 社交图标 / 最近更新胶囊加 `data-enter="1..5"` 序号钩子（不新增 class、不碰被白字守卫静态扫描的 `.home-cover-title` 选择器），CSS 按 `--motion-stagger` 递延。`fill-mode` 用 `backwards` 而非 `both` —— 动画结束回到原有可见样式，不锁末态、不影响 LCP 与主题切换。
- **P1 · 明暗分章揭幕**：分卷区默认**完全可见**（不依赖 JS），IO 命中后才追加一次性 `.is-revealed` 播一段 `clip-path` 自上而下展开 —— 即使 IO 不可用或 JS 出错也不会白屏。只加过渡，**不改「突然切到纸白」的硬切语义**。🔴 这里踩了一个真坑：`theme_bundle` 由 `/api/site` 异步回填，子组件 `onMounted` 时 `isChapter` 多半还是 false、`v-if` 的 section 尚未渲染，直接取 `lightRef` 会拿到 null 且再不重试 —— 改成 `watch(lightRef, ..., {flush:"post"})` 等真实 DOM 出现再观察。
- **P1 · 其余质感**：顶栏「浮在壁纸上 → 滚过首屏变实心」**复用** `HomeView.vue` 已有的 `_coverIO` / `.is-solid`，只给这个切换补颜色与毛玻璃过渡，不重造逻辑；`FEN JUAN` 水印视差只在 `full` 档 + `@supports (animation-timeline: view())` 成立时启用，Safari / 老浏览器完全静态，无需 JS 兜底。全部动效只用 `opacity` / `transform` / `clip-path`，不碰 `width` / `top` / `left`。
- **无障碍**：`off` 档与 `prefers-reduced-motion` 都彻底静态并强制可见。既有全局兜底只压 `animation-duration`、**不压 `animation-delay`**，阶梯入场的延迟若不显式清掉，开了「减少动态效果」的用户仍会看到元素先隐藏一小会儿 —— 本轮补上。
- **守卫**：新增 `tests/test_motion_layer_v580.py`（11 条），钉住三档参数强度递增、错峰延迟被消费、单例 IO 与卸载解绑、进度条不再写 width、五个入场序号齐全、`backwards`、揭幕默认可见且用 `watch`、水印视差仅 full 档、动效不污染章回层、不新建 CSS 文件、主题包档位契约未变。
- **验证口径**：vite build、全量 pytest、ruff、compileall；真实浏览器按 1280 / 390 两档 × 亮 / 暗 × 开启 reduced-motion 复核，比对首页三段式、文章页、分类页与控制台 0 error。

**接口契约不变**（`API.md` 只 bump 头部版本）、无迁移、无新依赖、主题包 schema 未改、`update.sh` 未动、无表结构变化。**前端 CSS/JS 与模板都改了 → 必须重新 `vite build` 再打包**；后端包仍约 29 MB，一键更新必须带 `GH_MIRROR=https://gh-proxy.com/`。

## v5.7.0（2026-11-08 · 设计系统收口二期：后台去内联 / 暗色 token 化 / 排版尺度统一）

承接 v5.6.0 明确延后的四项，本轮全部落地。

- **后台模板去内联**：新增 `myblog/static/admin-pages.css`，把各页静态内联 `<style>` 抽取到共享文件，由 `admin/base.html` 在 `admin.css` 之后引入（tokens 变量先加载）。**刻意保留**：`base.html` 的两个动态注入块（`:root` 主题注入、`custom_css`）、响应式卡片化基座（`td[data-label]::before`）、`backup.html` 的 `bk-table` 卡片化规则、`theme_center.html` 的市场样式 —— 前两者含 Jinja 变量，后三者被 `test_admin_table_data_label.py` / `test_base_css_规则与守卫同口径` 按「规则在模板内」钉死，搬走会让守卫假红。内联块数量 **14 → 11**（守卫按字符串计数，含 content_calendar.html 里 JS 字符串中的 `<style>` 字样；真实块 10 个），`test_admin_componentization.py` 棘轮同步下调。
- **宏全量迁移**：`admin/_components.html` 的 `btn` / `empty_state` / `section_title` 等宏从 3 个高频页扩到全部能找到逐字等价静态片段的模板；每处都是「1 行 from-import + 1~2 行替换」，可逐行回退。表单 action/name、CSRF 隐藏字段、`data-label`、`aria-label`、`hidden` 一个没动，`theme_center.html` 只有 `<style>` 段与元素内联样式的字号/行高走尺度，市场卡片的上色逻辑与页面 JS 一行未动（该页禁用 CSS 变量上色）。
- **暗色硬编码 + 裸 hex 收敛**：`admin.css` 与 `static/style.css` 里与亮/暗语义 token 精确相等的裸色统一改成 `var(--token, #原值)` 兜底写法；暗色段写死的灰阶（`#e6e8eb` / `#9aa0a8` / `#333842` 一类）改走 `[data-theme="dark"]` 的对应 token，消除「暗色另有一套 hardcoded 灰阶」的双真相源。渐变端点色、状态徽章专用底色、阴影 rgba 保留并登记理由。`static/style.css` 非兜底裸 hex **156 → 21**；`admin.css` 的降幅由 `test_css_token_ratchet.py` 的新基线记录。所有替换都带兜底值，token 未加载（旧缓存 / 旧模板）时表现不变。
- **排版尺度统一**：两份 `tokens.css` 同步扩到 **13 级字号**（`--type-3xs` … `--type-display`）+ **7 级排版行高**（`--leading-flat` … `--leading-relaxed`）与 2 个布局专用档（`--leading-none: 0` / `--leading-double: 2`）；SPA CSS、Vue SFC 全文（含 `<template>` 内联 `style`）、`admin.css`、`static/style.css`、`admin-pages.css`，以及后台模板全文（含元素内联 `style`）里，原先 **21 种 px 字号 / 19 种行高字面量全部归零**，每处带 `var(--token, 原值)` 兜底。模板内联 CSS 的**颜色**按动态注入 / 守卫依赖 / 市场卡片配色的边界保留原样，不在本轮收敛范围。新增 `tests/test_typography_scale_v570.py`：断言全库零字面量、两份 tokens 的尺度定义逐字一致，**反查每个兜底值确实落在收敛映射表内**（防 `var(--type-sm, 19px)` 把新尺度架空），并钉住「`var(--leading-*)` 后必须有分号或规则闭合」—— 批量替换曾把 `line-height: 1.6;` 的分号吃掉，写成 `... 1.6) color: ...`，浏览器静默丢弃整条声明，全库共修回 36 处。`test_design_system_v560.py` 的字号棘轮由 18 收紧到 **0**。
- **验证口径**：全量 pytest、ruff、compileall、`vite build`；真实浏览器用「本地构建产物 + 反代线上真实 API」的预览服务，逐页对比首页 / 文章 / 分类 / 归档 / 登录页的亮暗两套表现，不用手写等价 DOM。

**接口契约不变**（`API.md` 只 bump 头部版本）、无迁移、无新依赖、主题包 schema 未改、`update.sh` 未动。**前端 CSS 与后台 CSS 都改了 → 必须重新 `vite build` 再打包**；后端包仍约 29 MB，一键更新必须带 `GH_MIRROR=https://gh-proxy.com/`。

## v5.6.1（2026-11-08 · 章回内页网格回归修复）

> **来源**：v5.6.0 上线后的「真实浏览器逐项核验」抓到的真问题，不是本地推测。
> 按回归修复闭环补一个补丁版并重新发版上线；v5.6.0 的四个阶段内容不变。

- **现象**：章回主题（`sidebar=hide`）下，文章页与分类页内容整体偏左、右侧约 300px 空白。
- **根因**：`global.css` 把侧栏设为 `display:none`，但 `.layout` 的网格仍是
  `698px 300px` 两条轨道 —— **隐藏元素不会让 grid 轨道消失**。线上实测
  `gridTemplateColumns = "698px 300px"`、`content x=204 w=698`、`frame x=170 w=1100`。
  这是 v5.5.0 主题包引入布局原语时就存在的实现缺口，站主激活章回后一直可见。
- **修法**：`look.css` 章回语言层补两条规则 —— `data-sidebar=hide` 时收成单轨、
  正文限宽 760px 居中；**选择器必须带 `:not(.zh-chapter-dark)`**，否则首页
  `display:block` 的两列横卡会被挤窄。修复前先在真实浏览器注入等价样式模拟，
  截图确认分类页与文章页两侧留白均衡、无重叠，再落到源码。
- **守卫**：`test_chapter_coverage_v560.py` 新增一条，钉死「收单轨 + 居中 +
  排除首页暗色分卷」三件事；变体（去掉 `:not(...)`）会立刻变红。
- **口径**：纯 CSS 补丁，接口契约不变（`API.md` 只 bump 头部）、无迁移、无新依赖、
  不改 `update.sh`；主题包 schema 与后台模板均未动。前端改了 `src/styles/look.css`
  → **必须重新 `vite build` 再打包**。后端包仍 29 MB，部署必须带 `GH_MIRROR`。

## v5.6.0（2026-11-08 · UI 深度优化四阶段：章回贯通 / 四态 / 设计系统 / 后台组件化）

> 依据 `docs/audit/2026-10-31-v5.3.3-audit-and-theme.md` 的 7 类观感问题与
> 「三套主题管线仍未合并，是下一轮视觉升级的主要工作」结论，按 **P1 → P2 → P3 → P4**
> 依赖顺序一次发版。**四个阶段各自可独立验证，未跨阶段混改。**

### P1 · 状态与刻度

- 新增 `vue-frontend/src/components/AsyncState.vue`：骨架 / 空 / 错误+重试 / 正常四态统一，
  容器常驻 `role="status" aria-live="polite"`，颜色全走设计系统变量、零裸 hex。
- `CategoryView.vue` / `ArchiveView.vue` 接入四态：原来请求失败会把分类名或「暂无文章」
  当成空列表，现在能区分 loading / empty / error 并可重试。首页保留其专用三卡骨架，不强迁。
- `App.vue` / `store.js` 的静默 `catch` 补用户可见提示，降级行为不变。
- 新增断点棘轮守卫 `tests/test_ui_state_layer.py`：扫描 `@media` 硬编码像素值，
  只允许减少、不许新增；同时钉死 `main.js` 的三文件 CSS 导入顺序。
  ⚠️ 原生 CSS 变量不能用于 `@media` 条件，所以「统一刻度」是**约定 + 扫描守卫**，不是变量替换。

### P2 · 章回贯通（消除「首页章回、点进去变经典」）

- 新增 `vue-frontend/src/styles/look.css` 末尾的「章回全站语言层」：纸白 / 墨色 / 朱砂 /
  衬线标题贯通到首页以外的视图；**每条选择器都以 `:root[data-layout="chapter"]` 开头**，
  并用 `:not(.zh-chapter-dark)` 排除首页暗色分卷，避免最后加载的 look.css 盖掉横卡暗底。
- 新增 `vue-frontend/src/lib/chapter.js` 作为章回判定单一入口；
  `PostView.vue` / `CategoryView.vue` / `ArchiveView.vue` 补结构钩子（眉标 + 衬线大标题 + 朱砂计数），
  经典分支 DOM 一行不变。**不做 DOM 重构**（ADR-001 已放弃需重构 DOM 的结构性版面）。
- 分卷区不再硬砍前 4 类（`HomeView.vue` 去掉 `slice(0, 4)`），列数改 `repeat(auto-fit, …)`；
  恰好 4 个分类时观感与原 `repeat(4)` 一致。
- 新增 `tests/test_chapter_coverage_v560.py`：逐条扫描语言层选择器前缀、暗色分卷排除、
  壁纸联动 18 处不减少、cover 标题白字守卫、`data-columns` 契约不变。
- ⚠️ 列数仍是 `store.js` 注释里记录的四条 `repeat(N, …)` 规则：`repeat(var(--n), 1fr)`
  的计数位在 Chrome 判为计算值期无效，会静默塌成单列，**这是刻意保留的兼容性写法**。

### P3 · 设计系统收口

- SSR 登录 / 错误页（`myblog/templates/base.html`）补引 `tokens.css`，与 SPA `global.css`
  的 `@import`、后台 `admin.css` 的 `@import` 形成**三面共享同一份真相源**；
  `tests/test_design_system_v560.py` 钉死加载顺序与两份 tokens 变量集合 / 取值一致。
- `myblog/static/style.css` 8 处次级灰字（`#999` 压白卡 **2.85:1**）统一到
  `var(--text-muted, …)` + `--type-meta`：实测 **4.9:1**，13px 小字过 4.5:1 门槛；
  非兜底裸 hex 从 177 降到 **156**（棘轮只减不增）。
- 新增「真实页面组合」对比度守卫：不再只校验 token 对，而是计算 `.post-meta` 前景压
  `.post-card` 白底的实际比值，并用旧灰值作反证。
- 字号尺度棘轮：SPA 四份 CSS 共 **18 种** px 字号，守卫只允许减少；新增语言层一律用 `--type-*`。
  27 种字号 / 24 种行高的**全量收敛不做**（会牵动 `themes.py:_BASE_LIGHT` 双向绑定与视觉回归），
  改为先用棘轮止住新增。
- 确认 `look.css:43` 与天气组件按钮的圆角冲突已在既有版本收口，补守卫防回退。

### P4 · 后台组件化（一期）

- 新增 `myblog/templates/admin/_components.html`：`btn` / `card` / `empty_state` /
  `field_hint` / `section_title` 五个宏，只复用 `admin.css` 已有类、参数自动转义、不输出脚本。
- 在 3 个高频后台页小范围落地（不改表单 action / name / CSRF / `data-label`），
  新增内联 `<style>` 棘轮守卫 `tests/test_admin_componentization.py`。
- 明确**未做**：其余 52 个模板的批量迁移、后台暗色硬编码全量 token 化、
  `test_css_token_ratchet.py` 里 admin.css 234 处裸 hex 的收敛 —— 这些都需要单独的设计决策，
  本版用棘轮止住新增，不假装已经做完。

### 发布与部署口径

- **接口契约不变**：`API.md` 仅 bump 头部版本；无新增 / 修改接口、无环境变量变化、
  主题包 schema（`theme_bundles.py`）一行未改、导入包仍禁 CSS。
- **无数据库迁移、无新依赖、不改 `update.sh`**；`alembic_version` 仍 `b7c2e91a4d63`。
- **前后端都改了**：`vue-frontend/src/**` 必须先 `vite build` 再打包（`package.py` 打 `_vite_build30/`）；
  后端包仍约 29 MB（503 个字体分片），一键更新**必须带 `GH_MIRROR`**。

## v5.5.1（2026-11-07 · 主题说明整理与发布检查修复）

- 精简「章回」主题元数据、更新日志与路线图；主题包版本为 1.0.1，配色、布局、字体和功能不变。
- 删除主题设置读取的重复异常兜底；主题库解析显式区分无应用上下文与数据库异常，不再吞掉程序错误。
- 修复 v5.5.0 新增的 6 条 BLE001，沿用原 lint 债务基线，不放宽门禁。
- 同步版本文档，重新构建两个部署包并生成哈希与 Ed25519 签名。无数据库迁移、无新依赖。

## v5.5.0（2026-11-07 · 主题包「章回」+ 主题工坊 + 主题市场 + 外观回滚）

> 站主要求「升级主题定制、上架主题市场，并先做一套自己觉得好看的主题」。方向澄清后定为
> **站主主题库**：主题只有超管能换，部署本系统的人可以换自己想要的；**访客换肤不回归**
> （v5.4.5 下架的档 1 缺席守卫原样保留）。三步（地基 / 工坊 / 市场）一次发版。

### A. 架构决策（ADR-001 定案，记录取舍而非只记做法）

| 决策 | 换来了什么 / 放弃了什么 |
|---|---|
| 主题包 = 纯声明式 JSON（`theme_packs/*.json`），布局靠 `data-*` + CSS 变量驱动 | 换来换主题可逆、24 个视图零改动、第三方包无需代码审核；放弃三栏 wiki 这类需要重构 DOM 的结构性版面 |
| 主题库存 `Setting` KV，不建表 | 换来不动生产 schema、零迁移；放弃索引与无限容量，改为 24 套 / 单套 16 KB / 总 192 KB 三道上限（后台低频写入可接受） |
| 布局用「原语 + 有限结构钩子」，不做视图级布局组件 | 换来主题包与前端组件版本解耦；放弃 CSS 表达不了的自由度 |
| 回滚存五个 Setting 原值整组回写，不存主题 id 再重放 | 换来可逆性最强、不会漏键造成「颜色回来了但布局没回来」；代价是快照体积略大 |
| 三层信任边界：内置只读 / 站主自建 / 第三方导入（**禁 CSS**） | 换来导入包仍能用颜色、字体、版面，且信任级别清晰；放弃第三方 CSS 兜底片段，市场卡明确标注 |

**19 处** `:root:has(.home-cover.has-wall)` 壁纸联动未改动，主题包契约显式声明
`layout.hero = required | optional | none`；「章回」取 `required`，将来切到无首屏版面时须提示壁纸停用。

### B. 落地内容

- **① 地基**：`myblog/theme_bundles.py`（schema 白名单 + OKLCH 暗色推导 + 受限 CSS 命名空间）、
  `myblog/theme_packs/zhanghui.json`、布局原语 CSS、`HomeView.vue` 的 `isChapter` 结构钩子。
- **② 工坊**：`myblog/theme_library.py`（库 CRUD + 五键快照/回滚）、后台可视化编辑器
  （38 字段：拾色器 / 版面枚举 / 栏目文案）、**真实前台 iframe 预览**、一键回滚（可反悔）。
- **③ 市场**：内置 / 自建 / 导入三类卡片，应用 / 编辑 / 导出 JSON / 复制副本 / 删除；JSON 导入走严格模式。
- **接口契约**：`GET /api/theme` 增主题包摘要、`POST /api/theme` 支持 `bundle_id`（含 `lib:` 前缀）
  并返回 `prev`；新增 `GET/POST /api/theme/library`；`GET /api/site` 下发 `theme_bundle` 展示层。
  `myblog/API.md` 全量同步（头部版本与 `APP_VERSION` 一致）。

### C. 本版修掉的真问题

- **半新半旧**：编辑器提交的是校验补齐后的完整 token，若原样落库，`normalize_custom_theme`
  见 `accent_hover` / `accent_soft` / `info` / `text_muted` 已存在就**不重算** —— 改了主色但 hover
  与整套暗色还停在旧主题。保存前剥掉派生键与 `dark`，让服务端按新亮色重推。
- **回滚快照时序**：`capture_look()` 必须在任何 `set_kv` 之前，否则 SQLAlchemy identity map
  会读到同一 session 里尚未提交的新值。
- **PV 翻倍**：后台预览 iframe 会重新加载前台、重跑统计脚本；前台 `initSite()` 见
  `tc_preview=1` 跳过 `injectFooterCode`，自定义 CSS 照常注入。
- **两条既有守卫正确拦下新代码**：带 placeholder 的 textarea 缺 `aria-label`；市场卡片用 CSS
  变量上色违反「后台配色只来自 tokens.css」，改为 inline 具体属性（连注释里的 `setProperty`
  字面量都会被逐行文本扫描命中）。
- **视觉**：无壁纸时 `.home-cover` 仅 300px，「最近更新」胶囊压住副标题；胶囊半透明底在米色
  浅底上糊成浅灰、链接落回默认蓝。已改 `min-height:460px + padding-bottom:118px`（仅
  `:not(.has-wall)`）与深墨实底 + `--zh-ink-fg` 接管链接色。

### D. 验证与部署注意

- 全量 pytest **1439 passed**；ruff 0；`npm run build` ✓。变异验证两条关键守卫（派生 token
  归一化 / 导入 CSS 剥离）改坏均变红。
- 真实浏览器（本地 Flask + Vite dev + 隔离库 6 篇文章）：改主色 → 应用 → 快照 → 导入 → 回滚
  全链路；「章回」首屏 / 暗色卷一两列横卡 / 纸白分卷区三屏截图核验。
- **后端与前端都改了 → 两个包都要覆盖**；前端动了 `store.js` / `global.css` / `HomeView.vue`，
  **必须先 `npm run build` 再打包**。无迁移、无新依赖、无改 `update.sh`。
- 后端包仍含 503 个京华老宋体分片（v5.4.4 起 ~29 MB），一键更新**必须带 `GH_MIRROR`**
  （直连实测 21~28 KB/s 会顶爆 `--max-time 180`）。
- 文档瘦身：CHANGELOG 逼近 200 KB 上限，按「归档不删除」把 v4.3.1~v4.6.1 搬进
  `docs/archive/CHANGELOG_v4.3.1-v4.6.1.md`，主文件留指针并登记 `test_doc_archival.py` 的 PAIRS。

## v5.4.5（2026-11-03 · 自定义页脚代码 + 访客自选主题下架）

> 来源：分支 `feat/footer-code-and-tier1-removal`（待合并）。站主反馈：档 1「访客自选主题」是多余功能，拆掉；要一个能自己写页脚代码的入口。

### A. 自定义页脚代码（`footer_html`）

- 后台「站点设置 → ① 站点信息」新增 textarea（挨着页脚文字/备案号），内容**原样输出**到页脚：统计代码、自定义链接、版权行都行。
- **不做任何清洗**（转义 `<` 或剥 `<script>` 会让头号用途失效）。信任边界改由三处守住：
  ① 只有 `@super_required` 的 `/admin/settings` 能写（普通管理员 403，移动端 `_SETTING_KEYS` 只读、MCP 无写入口）；
  ② 长度上限 `FOOTER_HTML_MAX = 20000`（它进的是**每个前台页面**，防误粘贴整份 HTML）；
  ③ 改动写一条审计日志（`target=自定义页脚代码`），值没变不刷日志；同时进配置快照 → 可回滚。
- **前端脚本会真的执行**：`v-html` / `innerHTML` 插进去的 `<script>` 按规范不运行，所以 `store.js:injectFooterCode()` 插入后把每个 script 换成新建元素（内联与外链同路）；`data-src` 比对保证幂等，SPA 换路由不会把统计脚本重跑一遍（否则 PV 翻倍）。
- SSR 侧（`templates/base.html`，登录/注册页）`| safe` 直出。注意 CSP：Flask 渲染的页面 `script-src 'self' 'unsafe-inline' 'unsafe-eval'` → **内联脚本可跑，外链 `<script src="https://…">` 会被拦**；SPA 首页由 nginx 直出、不带 CSP 头，所以站外统计代码在前台正常加载。
- 接口契约：`GET /api/site` 新增 `footer_html`（恒有键，未配置为 `""`）。

### B. 档 1「访客自选主题」下架

- 删除范围：`themes.ALLOW_VISITOR_KEY` / `visitor_theme_allowed()`、`POST /api/theme` 的 `visitor_theme` 分支、`GET /api/theme` 与 `GET /api/site` 的 `allow_visitor_theme`、主题中心开关卡片、`ThemePicker.vue`、`store.js` 的 `themePacks`/`visitorPack`/`loadThemePacks`/`setVisitorTheme`/`VISITOR_THEME_KEY`、3 个 i18n 键、`tests/test_audit_v542_visitor_theme.py`（23 条）。
- **保留**：批次 D 的主题校验加固（`tests/test_audit_v543_sage_theme.py`、`test_audit_v542_theme_input.py` 不动）与第 15 套预设「青野」。
- 新增缺席守卫 `test_visitor_theme_switch_is_gone_from_code`：扫 `myblog/`、`vue-frontend/src/`、`tests/`、`tools/`，任何残影（含 `localStorage` 键名）即变红 —— 本项目由 AI 协助维护，留残影等于邀请下一次改动把它接回去。
- 线上库里那行 `allow_visitor_theme` Setting **不用清**：已无人读取，留着无害；`localStorage` 里访客存过的 `visitorTheme` 同理。

### C. 验证

- 新增 `tests/test_footer_html_v545.py`（19 条）：原样存/原样输出（含「登录页 302 导致断言假绿」的坑已用匿名 client 规避）、超限拒绝且其他字段照常保存、边界值恰好可存、普通管理员 403、无 API 写入口、审计一条且不重复、进快照、前端契约（mount + 重建 script + 幂等）、档 1 缺席扫描。
- 全量 pytest / ruff / `lint_debt`（基线不放宽）/ `check_i18n` / `vite build` 见 PR。

### D. 部署

- **前端有改动 → 必须 `npm run build` 再打包**（`App.vue`、`store.js`，并删了 `components/ThemePicker.vue`）。
- **无数据库迁移**：`footer_html` 是 Setting KV（`_ensure_settings` 会补默认空值行）。旧前端配新后端 → 少一个页脚 div，不报错；新前端配旧后端 → `footer_html` 缺失即不注入。

## v5.4.4（2026-11-02 · 主题「青野」+ 京华老宋体自托管 + 主题 token 真正被消费）

> 来源：PR #36 `feat/sage-theme`（2 提交 / 12 文件 / +482−28，`mergeable_state=clean`），本地快进合并为 `3288b15`；同批并入 PR #37（Dependabot：`github/codeql-action` 3→4，只改 `.github/workflows/codeql.yml`，不进部署包）。

### A. 第 15 套预设「青野」（`sage-sand`）

- 浅鼠尾草 + 沙橙的纸感方向：bg `#f5f5f5` / surface `#fff` / surface_2 `#efefe8` / text `#333` / 圆角 10-15-20 / 单层柔影 / 行高 1.62。
- **accent 没有直接拿浅绿用**：`#7ea774` 白字只有 2.74:1、当链接压 `#f5f5f5` 只有 2.51:1，过不了 `test_wcag_contrast.py` 的 4.5:1；accent 取同色相加深的 `#4e7544`（白字 5.31:1），`#7ea774` 原封留在 `accent_soft` 当 wash / 标签底 —— 观感来源保住，不靠放宽断言换可读性。

### B. 京华老宋体自托管（`tools/fetch_kinghua_font.py`）

- 官方 cn-font-split 产物**原样**落地：503 个 woff2 / 24.8 MB + 生成的 `kinghua.css`（只把路径改成本地、只补 `font-display: swap`，不动字体二进制）。
- **不入 git**（`.gitignore` 只加 `kinghua/` 与 `kinghua.css` 两条，`fonts/` 其余照旧入库），但**会进后端 zip**：`package.py` 的 `add_tree()` 递归收 `myblog/`，后端包体积由 ~5 MB 涨到 ~30 MB。不想带就删掉这两条路径再打包，前台回落 `Noto Serif SC / Songti SC / SimSun / serif`。
- 为什么必须自托管：CSP 是 `font-src 'self' data:`（`security.py`），hotlink 会被浏览器直接拦掉；即便放开，也是让每个访客替本站去请求第三方（IP/UA 外流）。
- `--check` 是部署后唯一的自检入口；它读**改写后**的 CSS —— 正则只认官方原始路径时会数出 0/0 并「报就绪」（本轮实际踩过）。
- `vite.config.js` 给 dev 补 `/static` 代理：本地不再出现「字体不生效、壁纸 404」的假象。

### C. 主题 token 终于被消费（换色才露出来的硬编码蓝）

- `body` 之前写死系统无衬线栈 + `line-height: 1.7`，主题包的 `font_sans` / `line_height_base` **从来没生效**（实测全站只有后台预览卡用了 `var(--font-sans)`）。改接 `var(--font-sans)` / `var(--line-height-base)`；`tokens.css` 的 `--font-sans` 与原栈逐字相同 → 其余 14 套外观不变。
- `.home-cover` 无壁纸首屏：旧渐变终点写死 `#6aa9ff`（蓝色专属），14 套里 13 套是「主色→蓝」的脏渐变。改为主色淡 wash + 深字；配壁纸走 `.has-wall` 分支，仍是图上白字 + 双层阴影。
- `.home-hero` 渐变终点 → `var(--accent-hover)`、投影 → `var(--shadow-lg)`；抽屉 hover / 热门标签 / 统计卡光斑 / 手机汉堡投影等 6 处 `rgba(25,109,221,…)` → `--accent-soft` / `--ui-fill` / 中性黑。
- `.post-body a` 补 `color: var(--accent)`：此前只有断行规则、没有颜色，链接一直是浏览器默认蓝。

### D. 兼容与代价

- 无接口契约变化、**无数据库迁移**；`API.md` 仅版本号同步。新增 `tests/test_audit_v543_sage_theme.py`（9 条：预设可读性、token 真被 CSS 消费、字体 link 与 CSP 一致、分片不入库、`build_css` 幂等、正文链接跟随主题、无硬编码蓝、白字只作用于壁纸态）。
- 首次部署多一步：分片不在仓库里，打包机上必须跑过 `python tools/fetch_kinghua_font.py`，否则包里没有字体（不报错，只是回落系统宋体）。

### E. 验证

- 合并后本机：`npm run build` ✓（`_vite_build30` / 5.87s）、全量 pytest 1405 passed；两条失败均为版本号守卫（`myblog/README.md` 未同步、CHANGELOG 缺本节），补齐后定向复跑转绿；字体 `--check` = 503/503 齐全。

## v5.4.3（2026-11-02 · 批次 D 主题校验加固 + 档 1 访客自选主题（默认关））

> 来源：PR #35 `feat/theme-validation-and-picker`（5 提交 / 23 文件 / +1146−40，CI 6/6 通过），本地快进合并为 `a4e4599`。完整说明见 `docs/audit/2026-11-01-v5.4.x-batch-D-and-tier1.md`。

### A. 批次 D：4 个 P2 收口（共同点是「值被原样搬进 CSS/XML 上下文」）

| 面 | 之前 | 现在 |
|---|---|---|
| `custom_css` | 只转义小写 `</style`，`</StYlE><script>` 可逃逸出样式上下文 | `utils.css_context_escape()` 大小写不敏感；写入侧再拒一次 `</` |
| `accent_color` | 原样拼进 SSR `--accent: {{…}}`，可注入任意 CSS 规则 | `themes.validate_accent()` 写入校验 + 渲染前再洗（`accent_hex`） |
| 自定义主题 token | 只判 `light.accent` 存不存在，任意键值落库 | 键走白名单、值按类别校验；非法 400 + 逐条 `details`；读侧 `current_theme()` 再洗一遍 |
| `post.lang` | 只 `strip()`，`x'><script>…` 能落库 | `normalize_lang()` 写入收敛 + 4 处输出转义 |

### B. 档 1：访客自选主题（默认关）

- 主题中心新增站主总开关（Setting KV `allow_visitor_theme`，**默认关**；首次保存才建行 → **无迁移**）。
- 开放后前台顶栏与手机抽屉各出现一个选择器，访客可在 14 套预设里挑；选择**只写自己的 `localStorage`**，不改 Setting、不影响其他访客。
- 站主关掉开关 → 选择器不再渲染，访客残留选择立即失效。
- 接口变化：`GET /api/theme`、`GET /api/site`、`POST /api/theme` 的返回多 `allow_visitor_theme`；`POST /api/theme` 新增 `visitor_theme`（只收 `true`/`false` 或 `"true"`/`"false"`，其他一律 400）。**`API.md` 已同步这三处契约。**

### C. 行为变化（会咬到存量脚本，先看一眼）

- `POST /api/theme` 的 `custom` **变严**：未知 token 键、`url(...)`、颜色名 `red`、`12px; body{…}` 一律 400（`details` 逐条说明）。以前是静默收下并落库 —— 历史主题 JSON 导入前要先按文案清理。
- 自定义主题现在**补齐基准**：只传 `accent` 也得到完整一套 token，且 `accent_hover / accent_soft / info / text_muted / text_faint` 按新主色重算（不再留旧蓝）。
- 库里已有脏 token（备份还原 / 直接改库）在**读取时**被剔除并回落基准，不必手工清库；`post.lang` 白名单只作用于写入，存量脏值靠输出转义兜住。

### D. 验证

- PR 侧：新增 `test_audit_v542_theme_input.py`（32 条）+ `test_audit_v542_visitor_theme.py`（23 条）；全量 1390 passed、`ruff` 0 错、`lint_debt` 无新增债务、`check_i18n` 通过、`vite build` 通过、CI 6/6 success。
- 合并后本机：`compileall` exit 0、`ruff check .` 全绿、**定向回归 198 passed**（主题 / SEO / site / 文档守卫共 12 个文件）、`npm run build` ✓、**全量 pytest 1396 passed**（发布前实测）。
- **未验**：像素级观感（PR 作者本机拿不到可见视口）。上线后需真机看一眼顶栏胶囊、抽屉整行按钮、14 套时面板滚动。

**前端源码有改动 → 本版必须重新构建前端**（`_vite_build30/` 已按合并后源码重建）；无数据库迁移，head 仍 `b7c2e91a4d63`。

## v5.4.2（2026-11-01 · 修 `/docs`「如何新增一个 API」步骤编号错乱）

> 起因：`/docs` 上这一节的步骤编号显示成 **6/7/8/9/10/11**。不是编号写错，是 **Markdown 缩进**：步骤 4「鉴权按需选」下的 4 个子项只缩进 **3 空格**，而 Python-Markdown 的嵌套列表要 **4 空格** —— 少一个空格，这 4 项就被并进同一个 `<ol>` 成了第 5~8 步，后面的 5/6/7 步顺延成 9/10/11。

### A. 修法

- 那 4 行（公开 / 登录 / 管理员 / 超管）改为 **4 空格**缩进，正文一字未改。
- 渲染实测：该小节 `<ol>` 恰好 **7 个** `<li>`，步骤 4 内嵌 `<ul>`（4 项）；全文 `<pre>` 仍为 **2**，语言仍 `text` + `python`。

### B. 守卫

`tests/test_docs_codeblock_design.py::test_apimd_列表子项缩进不会被并进有序列表`，两条互补判据：

- **静态**：围栏外不允许出现「恰好 3 空格 + `- `」—— 这是「被并进父级 `<ol>`」的唯一指纹；
- **渲染**：真实走 `render_markdown()`，断言该小节 `<ol>` 里确实嵌着 `<ul>`、且紧跟「鉴权按需选」这一步。

已做变异验证：把 4 空格改回 3，守卫立刻变红并报出 `(1974, '   - 公开 → 不判断')`。

纯文档内容变更，无代码改动、无迁移，head 仍 `b7c2e91a4d63`。

## v5.4.1（2026-11-01 · 部署脚本热修：venv 属 root 时装不上新依赖）

> 起因：v5.4.0 首次真的新增 Python 依赖（`pypinyin`），部署时暴露 `update.sh` 的一个潜伏缺陷 —— ④b 用运行身份（www）跑 `pip install`，而宝塔「Python 项目」的 venv 属 **root**：

```text
ERROR: Could not install packages due to an OSError: [Errno 13] Permission denied:
'/www/server/pyporject_evn/blog_env/lib/python3.13/site-packages/pypinyin'
```

**为什么潜伏这么久**：此前每一版都是「依赖已满足」，pip 从不写盘，这条路径从未真正执行过；而且报错发生在 `Downloading pypinyin-0.55.0 … 840 kB` **之后**，看起来极像镜像/网络失败（本次一度按网络查，实测三个镜像索引都返回 200）。

### A. 修复 `update.sh::install_deps`

- **可写性预判**：先用 `sysconfig.get_paths()['purelib']` 取 site-packages，再以运行身份 `test -w`；不可写就跳过该身份，不再「下载完才报权限错」。
- **root 兜底**：仅当 `id -u == 0` 且运行身份不是 root 时，先镜像、再官方 PyPI 各装一次。
- **`( umask 022; … )`**：root 默认 umask 可能是 077，否则会装出运行身份读不到的包 —— 表现为「部署日志全绿、运行期 `ModuleNotFoundError`」，比装不上更难查。
- **失败原因判定**：pip 日志命中 `Errno 13|Permission denied` 时明写「与网络无关」，避免下次又被下载日志误导。

**没有改 venv 属主**：该 venv 由宝塔面板创建与管理，改属主可能影响面板自身；由 root 安装更安全，且产物按 umask 022 生成、运行身份可读。

### B. 生效方式与验证

- `update.sh` **不在发布 zip 里**，靠同 tag 的 raw 自更新：`self_update_check()` 末尾 `exec bash "$canon"` —— 本次部署会先自更新再重跑，**本次部署即用上新逻辑**，不需要手工覆盖生产文件。
- 验证：`bash -n` 通过；把 `install_deps()` 真实抽出配 stub 跑 4 个分支（www 全失败 → 4 次调用且落到 root／www 第 2 次成功 → 不触发 root／预判不可写 → 只 2 次 root 调用／root 首次成功）；新增守卫 `test_依赖安装_venv属root时要能自动兜底` 并做**变异验证**（`umask 022`→`077` 立刻变红）；全量 pytest 全绿、`ruff check .` 通过。
- 服务器只读确认：`purelib` 属 `root:root`、以 www `test -w` 为假 → 修复后的脚本会走 root 分支（与预判一致）。

无数据库迁移，head 仍 `b7c2e91a4d63`。

## v5.4.0（2026-11-01 · 分类/标签/系列 slug 可读化：中文名转 ASCII，旧地址自动跳转）

> 起因：中文标签的访问日志与分享链接是 `%e6%99%ba%e8%83%bd%e4%bd%93%e5%ae%89%e5%85%a8`。查明是 RFC 3986 的标准百分号编码 —— `make_slug()` 保留汉字，46 个标签的 slug 就是中文，本身不是故障，但可读性差、也不利于英文关键词匹配。

### A. 纯 ASCII slug
- 新增 `utils.slug.ascii_slug()`：ASCII 小写保留、符号转 `-`、汉字走 `pypinyin.lazy_pinyin`（**惰性导入**，缺库时降级剔汉字而非崩站）、超长截断。
- `unique_model_slug()` 统一改走它，并新增 `explicit=` 显式 slug 参数。
- `requirements.txt` 增 `pypinyin>=0.53,<1.0`（纯 Python，无二进制依赖）。

### B. 后台可读可改
- 建标签/分类/系列可选填「地址 slug」，留空按名字自动转拼音（`智能体安全` → `zhi-neng-ti-an-quan`）。
- 标签管理页每行可直接改地址（`set_tag_slug_core`）；分类/系列编辑表单新增「地址」栏。
- **行为变更**：改名不再自动重算 slug。slug 是对外地址，改名顺带换地址会让已发链接 404；现在只有显式填「地址」才改，并提示「旧 → 新」。

### C. 旧地址兼容
- `utils.taxonomy_slug.resolve_taxonomy()` 四路兜底：精确 → 忽略大小写 → `name`（历史中文 slug）→ `ascii_slug(name)`（旧自动拼音）。
- `/api/tag|category|series/<旧slug>`：200 + `"moved": true` + 新 `slug`，前端 `router.replace` 换地址栏（数据不重取）。
- `/api/rss/tag|category/<旧slug>` 与爬虫壳页 `/api/og/page/*` 对旧地址发 **301**（nginx 的爬虫通道已存在，无需改配置）。
- 壳页 canonical 一律用解析后的新 slug，避免同一内容出现两个可索引地址。

### D. 数据迁移（上线后执行）
- 一次性脚本把 **56 个标签 / 4 个分类 / 1 个系列**的中文 slug 改成 ASCII（品牌用官方名如 `qwen`/`hunyuan`，通用词用英文如 `cybersecurity`/`fields-medal`）。
- **顺序不可颠倒**：先发代码（旧地址靠 `name` 反查仍可用）→ 再跑迁移；反序会让旧代码 404。

**实证**：新增 `tests/test_slug_ascii.py` **16 条**；全量 pytest **1333 passed**；`ruff check .` 全绿；`vite build` 通过。无 schema 变更，head 仍 `b7c2e91a4d63`。

## v5.3.4（2026-10-31 · v5.3.3 审计修复 + 设计系统收口 + lint 门禁归零）

> 基于 v5.3.3（`669f749`）的审计结果，按 **E → A → B → C → F** 五批执行修复。完整审计与主题系统评估见 `docs/audit/2026-10-31-v5.3.3-audit-and-theme.md`。

### E. lint 门禁归零

- 修复 10 条 ruff 错误：`media_service.py` 4×B904、`media_storage.py` 2×C408、tests 3×F841、1×RET504。
- v5.3.3 的 CI `lint` 是红的（run 41066023513），本版后 `ruff check .` = **0**。
- 修复第二个门禁问题：`tools/lint_debt.py` 基线由旧版 ruff 生成（F401/SIM 等基线为 0），在 0.16.8 下同一快照实际命中 3/7/1/1/244 → 主分支自己会卡在棘轮上。本版将 CI ruff 固定为 `0.16.8` 并重设基线；今后升级 ruff 需同步 `--update`。

### A. 会话与 2FA

- `/logout`、`/admin/logout`、`/api/auth/logout` 统一 `session.clear()`（此前只 pop `user_id`，`twofa_ok=True` 残留）。
- `/login`、`/admin/login`、注册、首次设置密码显式写 `twofa_ok=False`。
- `/admin/logout` 加入 2FA 放行清单（仅密码会话也能退出）。
- `/admin/login` 补 10 次/60 秒限流与失败延迟；2FA 生效时不再提前记「登录成功」。

### B. 可见性收口

- `Post.in_group()` 默认走 `visible_posts_query()`；`hreflang_alternates()` 同口径。
- `/api/post/<slug>` 的 `translations[]` 不再泄露私密/草稿/回收站译文。
- `GET /api/comments/reactions` 校验评论所属文章可见，且不回显不存在的 id。
- `/api/tags`、`/api/site` 的文章数/阅读量/评论数只统计可见文章。

### C. 限流与出站

- `client_key()` 改用 `get_client_ip(strict=True)`：未配 `EO_AUTH_KEY` 时**不再采信** `EO-Client-IP`（防轮换假头绕过限流）；统计/属地仍走宽松档，行为不变。
- `/api/feed/circle?refresh=1`：管理员不限；匿名 1 次/5 分钟，超出静默回落缓存并在 `debug.refresh_throttled` 标记。

### F. 设计系统收口

- 删除 `--accent: var(--accent)` 自引用；默认品牌色统一 `#196ddd`。
- 正文代码块改用 `highlight.js/styles/github-dark.css`，`pre` 背景对齐 `#0d1117`。
- 封面副标题恢复白色 + 文字阴影。
- 元信息 13px faint（3.81:1）→ 14px muted（4.9:1）；标签 chip 改 `--text`（≥5.1:1）。
- 通知面板、SquareView、StatsView 的写死颜色改 token，暗色自动翻转；按钮圆角统一。
- 两份 `tokens.css` 增加字号尺度 `--type-*`。

### 需要重点注意的行为变化

1. **登出清整份 session**：CSRF token 也会清空；前端 `logout()` 已调用 `clearCsrfToken()`，下一次请求会重新获取。
2. **`/admin/login` 限流 10/60s**：自动化脚本/压测可能受影响。
3. **限流键 strict IP**：EdgeOne 未配 `EO_AUTH_KEY` 时，限流按 `remote_addr` 聚合；统计不变。若线上依赖「无密钥也按真实客户端 IP 限流」，需要先配密钥。
4. **博客圈匿名强制刷新 1/5min**：超出不报错，静默回缓存。
5. **视觉变化**：默认蓝色 `#1a73e8 → #196ddd`、代码块深色高亮、元信息字号 13→14px，属预期变化。
6. **测试断言变更**：`tests/test_posts_pagination_v4.py::test_tags_endpoint_matches_naive` 原先断言「标签计数包含回收站/隐私文章」——那正是本次修复的泄露行为，已改为 `visible_posts_query()` 口径。**不是为让测试变绿而放宽断言，而是契约本身被修正。**
7. **安全提示**：审计报告含漏洞细节（2FA 绕过条件、可见性泄露路径）。仓库是公开的，**已随合并进入 main，请尽快部署**，使公开细节对应的线上已是修复态。

### 实证

- `python -m ruff check .` → **0**。
- 全量 `pytest` → **1311 passed, 0 failed**（合并后本地复跑，5:52）。
- `vite build`（vue-frontend）→ **通过**。
- 新增 25 条回归测试：`test_audit_v533_session.py`(7) / `test_audit_v533_visibility.py`(6) / `test_audit_v533_ratelimit.py`(5) / `test_audit_v533_design.py`(7)。
- 无迁移，head 仍 `b7c2e91a4d63`。

## v5.3.3（2026-10-30 · 热修 /docs 代码块整体失效：API.md 闭合围栏写错）

> **这是 v5.3.2 的热修**。v5.3.2 上线后 `/docs` 的代码块设计仍未生效 —— 根因**不在前端**（`decorateCodeBlocks` 逻辑正确），而在 `myblog/API.md`：给目录树补 `text` 语言时，**误把第一棵目录树的闭合围栏也改成了 ` ```text `**。markdown 的闭合围栏不允许带 info string，于是该代码块永不闭合，**整篇文档从第 138 行起所有围栏都退化成行内 `<code>`**（渲染结果 `<pre>`=0、`<code>`=1870），前端 `decorateCodeBlocks()` 自然找不到任何 `<pre>`。
> 另有第二个坑：`python` 示例原本缩进在有序列表第 3 步内，Python-Markdown 3.8 的 `fenced_code` **不支持列表项内的缩进围栏**，同样不产出 `<pre>`。

### 改动内容

- **`myblog/API.md`**：
  - 第 165 行闭合围栏 ` ```text ` → ` ``` `（核心修复）；
  - 「如何新增一个 API」的 `python` 示例从有序列表第 3 步内**提到列表之后顶格**（保持 1-7 步编号连续），确保被渲染为 `<pre><code class="language-python">`。
- **`tests/test_docs_codeblock_design.py`**：守卫从「只查源码文本」升级为双判据 ——
  - 静态：闭合围栏必须是纯 ` ``` `、围栏必须顶格、必须严格成对；
  - 渲染：真实调用 `render_markdown(API.md)`，断言 `<pre>` 数量 == 围栏块数、语言标注含 `text`+`python`；
  - 已做**变异验证**：把闭合围栏改回 ` ```text `，两条守卫立刻变红。
- `APP_VERSION` 与 `API.md` 版本头同步到 `v5.3.3`。

### 实证

- 真实 `API.md` 渲染：`<pre>` = **2**，语言标注 `text` + `python`，围栏 4 行严格配对（138 开 / 165 闭、1979 开 / 1990 闭）。
- 前端 `DocsView.vue` 与后端 `render_markdown` 均未改动（v5.3.2 已部署且正确），本次纯文档内容修复。
- 无迁移，head 仍 `b7c2e91a4d63`。

## v5.3.2（2026-10-30 已发布 · /docs 代码块重做：语言标签栏 + 复制按钮 + 真高亮）

> v5.3.1 修好搜索/目录后，/docs 的代码块仍是「无设计 + 不高亮」：围栏没有语言标签、复制按钮漂浮在右上角、且因异步时序 bug，highlight.js 装饰的是空容器，真正的代码块从未被高亮。本次把代码块做成统一的「语言标签栏 + 复制按钮」深色块，并修好高亮时机。

### 改动内容

- **`vue-frontend/src/views/DocsView.vue`**：
  - 新增 `decorateCodeBlocks()`：在 `/api/docs` 内容注入 DOM 后，把每个 `<pre>` 包装成 `.code-block`（圆角深色容器 → `.code-block__bar` 语言标签 + 复制按钮 + `pre`），并真正调用 `hljs.highlightElement` 高亮。
  - **修时序 bug**：原 `tryHl()` 在 `onMounted` 立即跑，此时异步内容未到、装饰的是空容器；内容到达后 `v-html` 重建出新的 `<pre>`，再没人高亮 → 高亮形同虚设。现改由 `loadFullList()` 在 `buildToc()` 之后统一调用。
  - **修误上色**：无语言标注的围栏（目录树）显式标 `language-plaintext`，避免 highlight.js 退化成自动探测把目录树误判成 bash/python。新增 `plaintext`/`text` 语言注册。
  - 复制按钮从 `onMounted` 漂浮式改为落在标签栏内，样式走 `:deep()` 命中动态创建节点（同旧 `.copy-btn` 的坑）。
  - `API.md` 两处目录树围栏补 `text` 语言标注（原裸 ``` 无语言）。
- **`myblog/config.py` / `myblog/API.md`**：`APP_VERSION` 与文档头部版本号同步到 `v5.3.2`（守卫 `test_api_doc_sync.py` 强制一致）。

### 设计要点（为何如此）

- 代码块**刻意保持深底**不随明暗模式翻转：highlight.js 的 github-dark 主题要求深底，落在浅底上几乎不可读；统一深底是「文档代码块」最稳的观感。
- 标签栏显示的语言名取自后端 markdown 渲染出的 `class="language-xxx"`（fenced_code 扩展产物），与文档同源、无需前端硬编码。

### 实证（发版前本地验证）

- `npm run build` 通过；`tests/test_docs_codeblock_design.py` 守卫通过（含「源码含 `decorateCodeBlocks` + `.code-block` 结构」「`API.md` 无裸 ``` 围栏」变异验证）。
- 用真实 `render_markdown(API.md)` 产出 HTML，确认 `python`/`text` 围栏均带 `language-*` class；`decorateCodeBlocks` 命中后每个 `pre` 被包进 `.code-block`、标签栏显示正确语言名、复制按钮可用。

---

## v5.3.1（2026-10-30 · 修复 /docs 搜索与目录失效 + API.md 版本头补 bump）

> v5.3.0 把 `/docs` 改成渲染 `API.md` 后，搜索框和左侧目录同时失效：输入任何关键词都「没找到」、左栏空空、右侧「本节内容」也空。根因是建树逻辑写错，不是布局方向问题（BigModel 那种三栏范式本来就对）。

### 修复内容

- **`DocsView.vue` 建树逻辑（`buildToc`/`syncActive`）**：
  - 原实现在 h2 分支只 `subs.push`、**漏了 `links.push`** → 左栏接口链接数组恒空、搜索 `visibleSections` 永远 0 命中（即「没找到」）；
  - `sectionText` 的 key 错挂成 h2 id，而搜索查的是 h3 的 link id → 正文匹配也永远不中；
  - `syncActive()` 把 `activeId` 设成 `.doc-section` 容器 id（`full-list`）而非 h2 模块 id → 右栏「本节内容」恒空、左栏无高亮。
  - 修法：h2 分支 `subs`/`links` 都 push 同一组 h3；`sectionText` 改为 key=h3 link id、value=该模块整段正文；`syncActive` 改为跟踪 h2；左栏当前模块加 `.nav-section-active` 高亮。
- **`myblog/API.md` 头部版本号**：v5.3.0 发版时漏 bump，仍写 `v5.2.6`（被弱断言假通过）。本次补为 `v5.3.1`，并把版本断言收紧。
- **`tests/test_api_doc_sync.py`**：版本断言由「子串 `vX.Y.Z` in doc」升级为严格匹配头部 `> 版本：**vX.Y.Z**` 整段，杜绝假通过（v5.3.0 的坑）。

### 实证（发版前本地验证）

- `npm run build` 通过；`test_api_doc_sync.py` 5 passed；
- 用真实 `render_markdown(API.md)` 产出 HTML 忠实复刻建树：**30 模块 / 198 端点条目**，links/subs 非空；搜索 `mobile`→81、`/api/auth/me`→24、`rollback`→74、`slug`→140、`订阅`→112 命中。

### 新增发版纪律（已自动把关）

> 每次发版凡新增/修改接口，`API.md` 与前端 `/docs`（消费 API.md）必须同步；`API.md` 头部版本号须 bump。此纪律已由 `tests/test_api_doc_sync.py` 在发版全量 pytest 阶段强制（路由表 ↔ 文档条目 + 版本头双重断言），漏写会在测试阶段直接红。

无表结构变更、无迁移（alembic head 仍为 `b7c2e91a4d63`）。


## v5.3.0（2026-10-29 · RSS 订阅入口 + 写文章相册素材 + /docs 单源）

> 三个彼此独立的能力，统一进本次发版：① 给访客一个**明确的 RSS 订阅入口**；
> ② 写文章时能从**已发布相册**拉素材、把相册渲染成正文里的「打开相册」卡片；
> ③ 把 `/docs` 页从「第二份手写清单」改成**唯一数据源**（API.md）的消费者。

### 1. RSS 订阅入口（访客侧）

后端 `/feed.xml`（RSS 2.0）与 `/feed.atom`（Atom）两条路由**早已存在**（各取最新 20 篇公开文），
缺的只是「访客从哪点进去」。本次补的是**前端入口**，不动任何生成逻辑：

- 新增 `/feed` 订阅页（`SubscribeView.vue`）：并列列出两个源、一键复制地址、订阅步骤、
  以及「源里最近 5 篇」佐证源是活的；
- 全站入口两处：页脚「📡 RSS 订阅」+ 侧栏 RSS 小挂件（与邮件订阅并列，
  让访客知道「不想留邮箱也能订阅」）；
- **同源取址**：地址用 `window.location.origin + 路径`，不读后台手填的 `SITE_URL`——
  换域名 / 多域名时复制到的地址点开一定还是本站，避免硬编码域名在换域时静默失效；
- 语言键 `rss_*` 中英文齐全，i18n 无混排。

判据：两者都是 SPA 的 `/feed` 路由与后端的精确匹配 `/feed.xml` `/feed.atom` 并存，
**nginx 无需改动**（SPA 的 `/` fallback 只匹配不到精确路由时才生效）。

### 2. 写文章相册素材入口（编辑侧）

写长文配图时，作者常有「这张图在我某个相册里、又得去媒体库翻一遍」的摩擦。本次在
`edit_post.html` 编辑器加两个只读弹层：

- **🖼 从相册选图**：复用 `/admin/albums/media-picker`，新增 `album_id` 参数——
  传了就只返回该相册内素材，且**按相册内编排顺序**（而非素材创建时间）返回；
- **🔗 插入相册卡片**：复用新增的 `/admin/albums/picker-list`（含私密相册，
  作者自己看得到全部），往正文插一段 `@album[slug]`。

渲染侧（`utils/render.py` 的 `inject_album_cards`，在**正文缓存之外**注入）：

- 正文**独占一段**写 `@album[slug]`，渲染成一张「打开相册 →」链接卡片；
- 卡片 HTML **完全服务端生成**，标题/摘要/地点/封面 URL 一律 `_esc()` 转义，
  **不经过 bleach、也不扩大白名单**（作者不该拥有写 `<div>` 的能力）；
- **私密相册（is_public=0）不渲染**，整段移除 —— 公开文章引用私密相册时若吐出卡片，
  等于泄露「存在一个叫 X 的私密相册」；
- 放缓存之外而非 `render_markdown()` 内：改相册标题/封面时，引用它的文章缓存不必失效，
  卡片永远反映相册当前状态，真正的 CPU 大头（Markdown 渲染）仍命中缓存。

### 3. /docs 单源（消除两份清单漂移）

`myblog/API.md` 是**唯一权威**的接口清单（覆盖 176 条 `/api/*` + 17 条后台 JSON 接口）。
原先前台 `/docs` 是另一份**手写摘要**，改了 API.md 页面不跟着变（v5.2.5 之后实测「文档怎么没更新」）。

- 后端新增 `GET /api/docs`：读 `myblog/API.md` → 复用 `render_markdown`（markdown → bleach 清洗），
  按**文件 mtime + 大小**缓存，失败返回 `available:false` 而不让文档缺失变 500；
- 前台 `/docs` 页直接消费 `/api/docs`，删除约 520 行手写摘要段落；
- 配套 `docs/adr/ADR-001-docs-single-source.md` 记录这个决策与回退理由。

### 安全审计要点（本次改动）

- 全部查询走 SQLAlchemy 参数化（`like` 模式以绑定参数传递，无拼接 SQL）；
- `album_id` 经 `type=int` 强转；`picker-list` 与 `media-picker` 均 `@admin_required`；
- `/api/docs` 源路径写死为仓库内 `API.md`，无路径遍历、错误不回显路径；
- 编辑页弹层所有 innerHTML 拼接都对服务端数据走 `esc()`，且数据落点是 textarea `.value`
  （纯文本上下文，非 HTML）；`inject_album_cards` 全动态内容转义；
- 订阅页无用户输入、Vue 插值自动转义、取公开 `/api/posts`（服务端固定 per_page）。

## v5.2.6（2026-10-28 · v5.2.5 的视频播放按钮点不动 —— 元素查找写错）

> v5.2.5 上线后浏览器实测发现的**真 bug**：视频能正常加载（`readyState=4`、时长 7.8/8.6/8.7 秒
> 全部秒出），但**点播放按钮毫无反应** —— 不播、按钮不消失、原生控件也不出现。

### 根因：元素查找依赖了错误的 DOM 层级假设

```js
// ❌ v5.2.5 首版
function videoElOf(it) {
  const box = document.querySelector('[data-video-id="' + it.id + '"]');
  return box ? box.querySelector("video") : null;   // ← 恒为 null
}
```

模板里 `data-video-id` 挂在 **`<video>` 自己**身上：

```html
<video :data-video-id="it.id" ...></video>
```

所以 `querySelector('[data-video-id="7"]')` 命中的**就是那个 video 元素本身**，
它内部没有 video 子节点 → `box.querySelector("video")` **恒为 `null`** →
`playVideo()` 第一行 `if (!v) return;` 直接返回 → **点了没反应**。

### 修法：用 Vue 的函数式 ref 直接持有元素

```js
const videoEls = new Map();
function bindVideo(id, el) {
  if (el) videoEls.set(id, el);
  else videoEls.delete(id);
}
function videoElOf(it) {
  return videoEls.get(it.id) || null;
}
```

模板里 `:ref="(el) => bindVideo(it.id, el)"`（章节内 + 未分组两处都加）。
不再依赖 DOM 层级假设，也不受同名元素干扰。

### 为什么这个 bug 能溜过去（教训）

它的特征是**静默失败**：构建通过、测试全绿、页面能渲染、**视频甚至能正常加载**
（`readyState=4`、时长正确），**只有「点击播放」这一下没反应**。

🔴 **根因是我自己的验证方法有缺陷**：修复后我用一个**手写的探针页**验证，
把 `data-video-id` 挂在了**容器**上（`<div data-video-id><video></video></div>`）——
而真实组件挂在 `<video>` 自己身上。**探针页结构与真实组件不一致，掩盖了这个 bug。**

→ **通用教训**：验证前端交互必须用**真实组件**（或从真实组件产物派生的探针），
不能用「手写等价物」—— 后者的结构差异会让验证结果失真。
（同源教训：`tests/test_update_chain_contract.py` 里匹配 `cd "$WORK"` 时命中了
注释里的同名字样 → 判据必须**跳过注释行**。）

### 守卫（`tests/test_album_video_ref.py`，6 条）

1. 禁止「先按 `data-video-id` 找元素、再在它内部 `querySelector('video')`」的嵌套写法
2. 必须用函数式 ref 登记 video 元素
3. 两处 video 卡片（章节内 + 未分组）**都要**绑定 —— 漏一处那处就点不动
4. 不允许用 `querySelector('[data-video-id...]')` 定位元素
5. 播放按钮与 video 元素绑定**同一个** id 键
6. `videoElOf` 函数体内**不得出现任何 DOM 查询**（`querySelector` / `getElementById` /
   `closest` / `document.`）—— 它是所有播放逻辑的唯一入口

**变异验证**：把 `videoElOf` 改回旧写法 → 第 6 条变红；
改成 `document.getElementById` → 第 6 条变红；恢复后全绿。

### 兼容性

**无迁移**（head 仍 `b7c2e91a4d63`）、无新依赖、无新环境变量、无数据回填、
无后端业务代码改动（仅版本号）。**后端包与前端包都要覆盖**（本版改的是前端）。
安全审查见 `myblog/SECURITY_AUDIT.md` R157。

## v5.2.5（2026-10-28 · API 文档全量重写 + 视频一直转圈/悬浮挡页面）

> 用户反馈两条：「最近新增了很多接口，文档也要同步更新才行，现有的所有可用接口全部更新上文档」、
> 「视频展示有问题，前台也一样，点击加载视频就一直悬浮在最上层，还会挡住我看图片」。

### ① 视频一直转圈 + 点击后悬浮在最上层挡住页面

**根因分两层，都实测确认：**

**(a) nginx 把 `Range` 头剥掉了 → 视频没法流式播放**

宝塔全局 `/www/server/nginx/conf/proxy.conf` 里有 `proxy_cache cache_one;`（**http 级，全局生效**）。
nginx 启用代理缓存后，会**剥掉客户端的 `Range` 头**去拉完整对象。实测：

| 层次 | 带 `Range: bytes=0-1023` 的结果 |
|---|---|
| 直连 Flask（`127.0.0.1:8686`） | **206 PARTIAL CONTENT**，`Content-Range: bytes 0-1023/17628112` ✓ |
| 经 nginx | **200** + 整个 17MB ✗ |

而这三个 mp4 的 **moov 在文件尾部**（实测 `head moov = -1`），浏览器要读到时长/首帧
就必须拿到尾部 —— 没有 Range 就只能**把整个 17MB 下载完**。三个视频 = 一进页面 57MB。
所以视频一直转圈、`duration` 读不出来（实测 `readyState=0`）。

**修法（改生产 nginx 配置，已授权、已备份、已 reload）**：
1. 新增 `location ^~ /static/uploads/`，用 `root` 让 **nginx 直接 serve** ——
   Range 原生支持 + sendfile 直读，视频**不再占 gunicorn worker**（生产只有 2 核 4 worker）；
2. 现有 `location ^~ /static/` 加 `proxy_cache off`，让 Range 正常透传给 Flask。

**修复后实测**：经 nginx 带 Range → **206**；三个视频 `readyState=3`、
时长 7.8 / 8.6 / 8.7 秒、分辨率 1080×1920 全部正常读出。

**(b) 点视频触发移动端原生全屏接管 → 浮层挡住整页**

`<video controls>` 在 iOS Safari / 微信内置浏览器里，用户点一下就被系统接管成
**原生全屏播放器**（一层盖在整页上的系统浮层），退出后部分浏览器还会把 video
元素留在视口顶层继续挡着内容 —— 这正是「悬浮在最上层、挡住看图片」。

**修法（前端）**：
- 前台相册页：**去掉原生 `controls`**，改成**自绘播放按钮**。用户点的是普通按钮，
  JS 再调 `video.play()`；因为有 `playsinline`，这次调用走**内联播放**，不触发系统全屏接管。
  真要全屏时，播放中才把 `controls` 挂上，用户可在控件里自己选。
- 后台两处（媒体库缩略图、相册编排页缩略图）：`pointer-events: none` ——
  缩略图不该可点，点了就是误触全屏。

**竖屏视频的观感**：1080×1920 的竖屏片放进 4:3 横格，左右必然留边。
原来留的是纯黑 `#000`，看着像破图；改成卡片同色的中性底 + 居中的圆形播放按钮。

### ② API 文档全量重写 + 同步守卫

`myblog/API.md` 停在 v3.6.0，而代码已有 166 条 `/api/*`（含插件 4 条共 176 条）
+ 17 条后台 JSON 接口，新增的十几个模块（相册/媒体/AI 摘要/生态/分享卡/表情/读者/
回顾/主题/插件）**一条都没进文档**。改法不止是补写：

1. **清单从代码枚举**，不靠人工回忆；
2. **逐条回源码核对**鉴权级别、请求参数、返回字段、错误码，顺带纠正旧文档里
   **10 处与源码不符**的描述（详见下方「顺手纠错」）；
3. **写进守卫测试**（`tests/test_api_doc_sync.py`，5 条）：以后新增接口忘了写文档、
   或者删接口忘了删文档，**测试立刻变红**。

### 文档结构

| 章节 | 条数 | 说明 |
|---|---|---|
| 通用约定 | — | 重写：补上 2FA 闸门、反爬闸门、错误信封表、分页口径差异表 |
| 认证与验证码 /auth | 17 | 含 OAuth、两步验证、验证码 |
| 站点信息 /site | 4 | |
| 文章 /posts | 17 | |
| 统计 /stats | 8 | 标注了哪几条**会写库** |
| 社交广场 /social | 6 | |
| 专题 /series | 2 | |
| 留言墙 /guestbook | 3 | |
| 邮件订阅 /subscribe | 2 | |
| 站内通知 /notifications | 3 | |
| 移动端管理 /mobile | 74 | 按功能分组，标出「按对象归属分权」的接口 |
| 相册 /album | 2 | 新增 |
| 公开媒体 /media | 3 | 新增 |
| AI 摘要 /ai | 2 | 新增 |
| 生态统计 /ecosystem | 2 | 新增 |
| 分享卡与爬虫通道 /og | 4 | 新增 |
| 列表页壳页 /og/page | 1 | 新增 |
| 天气 /weather | 1 | 新增 |
| 评论表情 /reactions | 2 | 新增 |
| 读者积分 /reader | 2 | 新增 |
| 回顾与地域 /review | 4 | 新增 |
| 主题中心 /theme | 2 | 新增 |
| 插件 /plugins | 4 | 新增 |
| 系统与版本 /system | 5 | |
| 后台 JSON 接口 /admin | 17 | 新增（含分块上传四件套） |

### 顺手纠错（旧文档与源码不符的 10 处）

| 接口 | 旧文档 | 源码实际 |
|---|---|---|
| `GET /api/posts` | 支持 `per_page` 参数 | 每页取服务端配置 `POSTS_PER_PAGE`（默认 8），**不接受该参数** |
| `GET /api/categories` / `GET /api/tags` | 返回项含 `id` | 只有 `name / slug / count` |
| `GET /api/hot-tags` | 裸数组 | `{"items": [...]}` |
| `GET /api/archive` | `{"year": 2026, "months": [{"month": 1, "count": 3}]}` | `{"year": "2026", "months": [{"month": "01", "posts": [<文章卡片>...]}]}` |
| `GET /api/post/<slug>` | `{"post": {...}, ...}` | 文章字段**平铺在顶层**，另加 `html / comments / series / translations` |
| `GET /api/post/<slug>/related`、`/also-viewed` | 裸数组 | `{"items": [...]}` |
| `POST /api/post/<slug>/like` | 支持 `{"unlike": true}` | **只支持加**，无取关参数 |
| `POST /api/post/<int:post_id>/publish-now` | 鉴权「超管」 | 登录 + 对该文有编辑权（普通用户仅能操作自己的文章） |
| `GET /api/announcements` | 裸数组 | `{"items": [...]}`（含 `level` / `dismissible`） |
| `GET /api/captcha/config` | `global_enabled` / `pil_available` | `enabled` / `available` / `scenes` |

另修：CSRF 失败文案、CSRF 豁免白名单（漏了 `/api/ecosystem/heartbeat`）、
`/api/mobile/*` 5 条接口实际同时支持 `POST` 与 `PUT`（旧文档只写 POST）、
分块上传的内容字段名是 `chunk`（不是裸字节）。

### 守卫测试（`tests/test_api_doc_sync.py`，5 条）

1. `test_所有真实接口都在文档里` —— 真实路由 ⊆ 文档条目（防**漏写**）
2. `test_文档里没有已废弃的接口` —— 文档条目 ⊆ 真实路由（防**留残骸**）
3. `test_文档目录锚点全部有效` —— 目录里 28 个锚点必须都指向真实章节（防死链）
4. `test_文档版本号与代码一致` —— 文档头版本 == `APP_VERSION`
5. `test_文档文件存在`

**插件路由的特殊处理**：`load_plugins()` 在 `PLUGINS_DIR` 不存在时直接 return，
`plugins_bp` 从未注册 —— 测试环境通常没有插件目录，光靠 `app.url_map` 会漏掉这 4 条，
导致「文档写了接口、代码里找不到」的常态性假失败。故用**独立探针 app** 注册同一个蓝图
取它自己的 url_map，与运行环境无关。

### 前台文档页同步（`vue-frontend/src/views/DocsView.vue`）

修了 3 处与源码不符的约定文案：CSRF 豁免白名单、分页口径（并非所有列表都支持 `per_page`）、
限流阈值（登录/注册是 10 次/分不是 5；前台微动态 20 次/分，5 次/分的是 App 端）。

### 打包前漏洞审查（R156）

定稿后做了一次**独立复核**（不是增量续写），并且**首次把「生产 nginx 配置」
纳入审查范围**（前几版只审代码，没审过生产配置）。

**静态分析工具报的 7 条 Critical，逐条回源码验证后全部为误报**：
「硬编码密钥」判据无法区分**键名映射表**与真密钥（`BACKUP_OSS_SECRET` /
`oauth.*.client_secret` 都是键名，真值走环境变量 / Setting 表）；
「SQL 拼接」判据无法区分**拼接常量**与拼接用户输入（两个 migrate 脚本拼的是
模块内写死的 dict）。

**真正审的是 nginx 直出的攻击面**（逐项实测，非推断）：

| 攻击面 | 实测 | 结论 |
|---|---|---|
| 路径穿越读源码 | `/static/uploads/../../config.py` → 200，但返回的是 **SPA 首页 HTML**（`grep APP_VERSION` 命中 0）；越界读 `.env` / `requirements.txt` → 404，`/etc/passwd` → 400 | 无源码泄露 |
| 上传 SVG → 存储型 XSS | 实测**若能落盘就会执行**（直出返回 `image/svg+xml`），但上传链三道闸门在**落盘前**拦住：① `kind_of()` 扩展名白名单（不含 svg/html）② `validate_magic()` 复核文件头 ③ `nosniff` | 走不进来 |
| 目录列举 / 子目录 | `autoindex` 未开 → 403；uploads 内无子目录 | 安全 |
| 误改全局配置 | 未改（全局 `proxy_cache cache_one;` 原样，只在站点 conf 加了 `proxy_cache off`） | 其它站点不受影响 |
| 可回滚 | 备份 `html_www.llhhy.cn.conf.bak_v5255_20261028_215636` 在位 | 有 |

**遗留观察项（非漏洞）**：直出资源没有 CSP（Flask 侧有）。判定可接受 ——
CSP 约束的是文档上下文，而图片/视频响应本身不是文档；**但若将来放开 SVG/HTML
上传，必须同步在 nginx 侧加 `Content-Disposition: attachment`**。

### 兼容性

**无迁移**（head 仍 `b7c2e91a4d63`）、无新依赖、无新环境变量、无数据回填。
除视频卡片（`AlbumView.vue` / 两个后台模板）与前台文档页文案外**无业务代码改动**。
安全审查见 `myblog/SECURITY_AUDIT.md` R154、R155、**R156**。

### 远端分支清理（同批处理）

关闭了 5 个 dependabot 自动开的依赖升级 PR（#29~#33）及其分支 —— 远端现在只剩
`main`。逐项核实后确认关闭无实际损失：
`cryptography` 50.0.2 **只改了 wheel 的 OpenSSL 版本、无安全修复**（CVE-2026-69247
已被服务器上的 50.0.1 消化）；`markdown` 3.11.2 是 patch（下次扫描会重新提出）；
`gunicorn` 22→26 / `vite` 6→8 / `vue-router` 4→5 是**未经生产验证的大版本跳跃**
（其中 vue-router 的 CI build 还是失败的），按仓库既定策略「机器提议、人工裁决」关闭。

## v5.2.4（2026-10-28 · 属主探测把 4 个 worker 的用户名拼成一个 → 全部静默降级为 root）

> v5.2.3 上线后从部署日志里发现的**第二个真缺陷**：v5.2.3 修好的「探测 worker 属主」
> 拿到的却是一个**不存在的用户** `wwwwwwwwwww`。

### 根因：`tr -d '[:space:]'` 把换行也删了

```bash
APP_USER_FINAL=$(ps -o user= --ppid "$pid" | tr -d '[:space:]' | head -1)
```

`ps -o user= --ppid $pid` 返回的是**每个子进程一行**（4 个 worker → 4 行 `www`），
而 `tr -d '[:space:]'` 会把**换行符也一并删掉** → 4 行拼成 `wwwwwwwwwww`（13 个字符）。

### 后果：静默降级（比直接失败危险得多）

- `run_as` 每次都报「用户 wwwwwwwwwwww 不存在，以当前身份执行」→ **全部以 root 跑**；
- `chown` 全部失败（用户不存在）→ 属主校正形同虚设；
- 但部署日志**仍然显示「✅ 全部完成」** —— 表面成功，实际文件属主成了 root。

本次实测：5 个业务文件 + 3 个模板 + 29 个 `__pycache__/*.pyc` 变成 root:root。
站点当时仍正常（读权限够），但这正是 v5.2.2 那次 `data/upload_tmp` 事故的同一个病根
——「属主错位」会**在下一次需要写文件的操作上才爆出来**。

### 修法（三层）

1. **先 `head -1` 再去空白**（顺序反了才是 bug 本身）；
2. **校验探测结果是真实存在的用户**（`id "$APP_USER_FINAL"`），无效则作废并继续兜底链；
3. 其余 `ps` 读取一律统一补 `head -1`，防同类问题复发。

### 线上已修正

本次部署后已手工把 root 属主的文件全部 chown 回 `www`（含清理 root 生成的 `.pyc`，
移到 `/tmp/pycache_root_20261028/` 保留回滚），`data/backup/` 按设计**不校正**。

### 验证

- `tests/test_update_chain_contract.py` **11 passed**，新增 1 条：
  `test_属主探测不会被多行输出拼坏` —— 断言 ① 多行 `ps --ppid` 必须先 `head -1`
  （只查代码行，跳过注释）；② 探测结果必须校验是真实用户；
  ③ 其余 `ps -o … -p` 读取也统一 `head -1`。
- `bash -n update.sh` 通过。

### 兼容性

**无迁移**（head 仍 `b7c2e91a4d63`）、无新依赖、无新环境变量、无数据回填。
安全审查见 `myblog/SECURITY_AUDIT.md` R153。

## v5.2.3（2026-10-28 · 部署脚本自更新认不出自己 → 脚本类改动送不到服务器）

> v5.2.2 上线时从部署日志里发现的**真缺陷**：本版承诺的「属主探测改看 worker」
> 与「部署后校正 data/ 属主」两项 `update.sh` 改动**根本没送到服务器**。

### 根因：`cd "$WORK"` 之后才算自己的路径

`update.sh` 第 80 行会 `cd "$WORK"`（切到 `/tmp/llhhy_update`），
而自更新函数 `self_update_check()` 用 `readlink -f "$0"` 判断「当前运行的是不是
规范路径 `$APP_DIR/update.sh`」。

用**相对路径**调用时（`cd /www/wwwroot/myblog && bash update.sh`），
`$0 = "update.sh"`，`readlink -f` 在**已经被 cd 改掉的 cwd** 下解析 →
得到 `/tmp/llhhy_update/update.sh` ≠ 规范路径 → 脚本判定
「当前运行的不是 update.sh，不自动替换」，**拒绝自更新**。

后果：线上 `update.sh` 永远停在旧版，**所有脚本类改动都不会生效**。
本次日志里只有一句「请手动更新该文件」——不盯着看会以为已经更新了。
（后台「立即更新」按钮传的是绝对路径，所以平时不触发；手动 `cd` 后执行就中招。）

### 修法

在任何 `cd` 之前先把 `$0` 解析成绝对路径存进 `SELF_PATH_ABS`，自更新判据一律用它；
`readlink -f "$0"` 保留为兜底分支。

### 顺带

本次部署还发现并修掉了 v5.2.2 引入的另一个自伤：`fix_data_owner()` 会对
`data/` 整棵 `chown -R`，而 `data/backup/` 下是**历次部署的备份**（属主可能是 root），
会被一起改写。现改为只校正 `data/` 下的**业务目录**，不动 `backup/`。

### 验证

- `tests/test_update_chain_contract.py` 新增 1 条守卫：
  `SELF_PATH_ABS` 必须在行首 `cd "$WORK"` **之前**捕获（用行首正则匹配，
  避免误匹配注释里的同名字样），且自更新判据必须优先用它。
- 线上实测：改完后自更新日志出现「✅ 脚本已是最新（与 v5.2.3 一致）」，
  说明脚本能正确认出自己并完成替换。

### 兼容性

**无迁移**（head 仍 `b7c2e91a4d63`）、无新依赖、无新环境变量、无数据回填。
安全审查见 `myblog/SECURITY_AUDIT.md` R152。

## v5.2.2（2026-10-28 · 编辑器被圆角裁掉 / 选图格子被压扁 / 大文件上传 500）

> 用户反馈三条：「倒圆角之后写文章页编辑功能显示不全」、
> 「手机端上传和选图时已上传的图片堆叠在一起，很容易选错」、
> 「视频和图片一起上传会报 `Unexpected token '<', "<!DOCTYPE "... is not valid JSON`」。

### ① 编辑器工具栏被裁掉：状态类被当成按钮类

观感层里有一条给视图切换按钮加药丸圆角的规则：

```css
.view-split, .md-vw { border-radius: 999px; overflow: hidden; }
```

而编辑器的容器 class 是 **`md-stage view-split`** —— `view-split` 是**视图状态**，
不是按钮。于是整个 62vh 高的编辑器被设成 999px 圆角，浏览器把半径压到高度的一半，
工具栏左右各几百 px 落进圆角裁切区，「B」「粗体」和右侧的「分栏/仅编辑/仅预览」
全部看不见。

修法：这条规则只留给 `.md-vw`；`view-*` 只做后代选择器（`.view-edit .md-body`）。

### ② 选图格子被压扁：grid 行高按 min-content 算

手机端选图弹层一屏 8 张，每张只露出上半截、下半截被裁掉，看起来「叠在一起」。

根因不在 `aspect-ratio` 本身，而在 **行高**：
`.album-picker-grid` 用 `grid-auto-rows: auto`，而格子高度来自 `aspect-ratio`——
它在 min-content 计算里算不出值，四行于是均分容器、每行只剩 **85px**（实测），
`overflow: hidden` 把图裁成一条条。改 `aspect-ratio`、把 button 换成 div，全都没用。

修法三道：`grid-auto-rows: minmax(96px, auto)` 给不依赖比例的确定下限；
`gap` 8→10px 拉开间距；**每格压一条名字**（`media.title`），
因为一屏七八张风景照只靠画面根本分不清哪张是哪张 —— 这才是「容易选错」的正解。

### ③ 大文件上传 500：`data/upload_tmp` 属主是 root

`>16MB` 的文件走分块上传，要写 `data/upload_tmp`。这个目录由 `config.py` 在
**import 时** `os.makedirs()` 创建；而 `update.sh` 探测运行属主时看的是 gunicorn
**master**（root），可实际接请求、写文件的是**worker**（www）。
于是目录建成 `root:root 755`，www 写不进去 → `PermissionError` → Flask 返回 **500 HTML**
→ 前端 `r.json()` 抛 `Unexpected token '<'`。图片（≤16MB 走单请求）一切正常，
唯独视频必炸 —— 这就是「视频和图片一起上传才触发」的原因。

四处一起改：

1. **线上立即恢复**：`chown -R www:www data/upload_tmp`（已执行并实测分块初始化通过）；
2. `media_service.chunk_init` 把 `OSError` 翻成 `MediaError(507)`，前端拿到的是
   「服务器无法写入上传临时目录…」而不是 500 HTML；
3. `album_edit.html` 的上传链路统一走 `readJson()`，非 JSON 响应翻成人话
   （413 / 会话失效 / 502 分别提示），不再把 `Unexpected token '<'` 甩给用户；
4. `update.sh`：属主探测改为**取 master 的子进程（worker）**，取不到再退回
   blog.db 属主；并在迁移后新增 `⑤c 校正 data/ 属主`，每次部署顺手纠一次 —— 只改属主，
   不动内容与权限位。

### 影响面

- **无表结构变更**：Alembic head 仍 `b7c2e91a4d63`。
- 无新依赖、无新环境变量。
- `update.sh` 有改动 → 本次部署需设 `GH_MIRROR`（服务器直连 `raw.githubusercontent.com` 被重置，脚本自更新会跳过）。

## v5.2.1（2026-10-28 · 相册封面与名字同步修复）

> 用户反馈两条：「相册里改了文件名称之后呢，媒体库的名称不会跟着改」、
> 「设置好封面之后返回相册管理页面，然后还是显示无封面」。

### ① 封面永远显示「无封面」（确定性 bug）

`album_list()` 取封面时写的是：

```
ids = [a.id for a in rows if a.cover_media_id]      # 相册 id
MediaAsset.query.filter(MediaAsset.id.in_(ids))     # 当媒体 id 用
```

相册 id 与媒体 id 是**两套自增序列**，除偶然相等外一定查不到 →
`covers.get(a.cover_media_id)` 恒为空，列表页永远「无封面」。
改成 `a.cover_media_id` 即可。

判据不是「页面上有没有图」，而是**两者错开**时还取不取得到：
测试刻意让相册 id=1、封面媒体 id=2，旧写法必红（已做变异验证）。
顺带把编辑页 `cover_url` 的「条件里查一次、取值再查一次」合成一次查询。

### ② 名字只能有一份（设计修正）

v5.2.0 把图注（`album_item.caption`）设计成「相册语境的说明」，与素材标题并存，
靠展示层回退避免重复填。**但用户不认这个区分** —— 在相册里起了名，
回媒体库还是一串 `1000142174_1_1_7212616`，「改一处、另一处不动」又变成两份要维护的数据。

v5.2.1 起：

- 名字只存在 `media_asset.title`。编排页输入框直接写它，**改这里 = 改媒体库标题**；
- 媒体库改标题，编排页与前台立刻跟着变（读同一份，不是副本）；
- `album_item.caption` **冻结不再写入**（列保留，不改表结构）；旧页面（浏览器缓存未过期）若仍发 `caption` 字段，也落到素材标题上，避免从缓存页面长回两份；
- 迁移 `b7c2e91a4d63` 把历史 caption 合并进素材标题并清空。
  **覆盖规则是 caption 覆盖 title** —— 用户抱怨的正是「相册里改的名字媒体库不认」，
  若反过来保留 title、丢掉 caption，现象与修复前一模一样。
  生产实测一例：`潮州1` → `意溪渡口`（只换不删，且那正是他最后写下的名字）。

代价（明确承认）：同一张图不能在不同相册有不同说明。真要做那个场景，
应该另加一个可选字段，而不是让主名字分叉。

### 影响面

- **无表结构变更**：Alembic head 变为 `b7c2e91a4d63`（仅数据迁移）。
- 无新依赖、无新环境变量。
- 部署时 `flask db upgrade` 自动跑合并，无需手工回填。

## v5.2.0（2026-10-28 · 媒体库与相册双向打通）

> 用户反馈：「媒体库和相册可以融合一下，太难用了，总是在不同页面切来切去」。
> 补充约束：「有一些多余的信息就不要总是重复填，直接引用就行」。

### 问题在哪：上传与编排被拆在两个页面

加照片的实际路径是：

```
相册页 → 媒体库 → 上传 → 回相册页 → 打开选择器 → 找到刚传的那张 → 勾选 → 加入
```

两侧能力是互补而非重叠的：**上传只在媒体库**（相册的选择器里没有任何上传入口），
**编排只在相册页**（媒体库不知道这张图进了哪个相册，所以会重复挑同一张）。

### 改了四处

**① 相册编排页可直接上传并入册**
选择器顶部加「📤 上传并加入」：选文件（支持多选）→ 上传 → 自动落到「加入章节」
下拉选中的位置 → 刷新。沿用媒体库同一套接口（单请求 + 分块三件套），
阈值也取同一个配置项 `UPLOAD_SINGLE_SHOT_MAX`，避免两处各写一套、日后改一边忘另一边。

**② 媒体库每张素材可「加入相册」**
卡片操作区加「➕ 相册」→ 选相册（章节可选，随相册切换）→ 确定。**不填任何字段**。
成功后**就地补一个标签、不刷新页面**，方便连续给多张图加同一个相册。

**③ 媒体库显示素材归属**
每张素材下面显示「📚 相册名」标签（点击跳转编排页），没有归属的显示「未加入任何相册」。
后端用**一次聚合查询**（`AlbumItem join Album`，按 media_id 归组）算出归属，避免逐行查（N+1）。

**④ 图注留空即引用素材标题（核心：不重复填）**
`AlbumView.vue` 新增 `capOf(it)`：`caption || media.title`。
也就是说同一张图在媒体库叫「梯田晨雾」，编进相册时**不必再抄一遍**；
只有这个相册需要不同说法时才填 caption。纯展示层回退 —— 不写库、不复制，
**媒体库改了标题，前台相册会跟着变**。
后台编排页的图注输入框 placeholder 会直接显示「留空即显示「梯田晨雾」」，
把「不填也有内容」这件事变得可见。

### 刻意没做的事

- **没有把两个页面合并成一个**。用户原话是「融合」，但媒体库承担的是「素材总览 +
  存储设置 + 磁盘同步」这些**维护性**职责，塞进编排页会让日常写相册的路径变重。
  真正要消灭的是「为了加照片而跳页」，不是页面数量。
- **没有在加入相册时弹表单**。标题、日期、地点、图注全都可以后填，加进去就是加进去。
- **没有给 `caption` 做「回填」到素材标题的双向同步**。那会让「同一张图在两个相册
  不同说明」失效，也会产生两处都能改、谁覆盖谁的歧义。

### 影响面

- **无迁移**：Alembic head 仍 `a1c9e4f72b38`。**无新依赖、无新环境变量、无数据回填。**
- 新增路由 `POST /admin/media/<id>/to-album`（管理员）。
- 改动文件：`admin/media.py`、`admin/album.py`、`templates/admin/media_lib.html`、
  `templates/admin/album_edit.html`、`static/admin.css`、`views/AlbumView.vue`。

### 验证

- `tests/test_album.py` **19 passed**（新增 5 条）：
  媒体库页面显示归属、加入相册成功且 `caption` 必须留空、跨相册章节必须拒绝、
  相册不存在返回 404、详情接口带出 `media.title` 供前端回退。
- **变异验证**：把 `caption=""` 改成 `caption=(m.title or "")`（典型的「重复填」实现）
  → 立即变红：`AssertionError: caption 必须留空（前台回退显示素材标题，不复制）`。
- 全量回归见下。

### 顺手修的一处测试互扰

新增的「媒体库页面」测试会让 `collect_media()` 的 60 秒磁盘同步节流被消耗掉，
导致随后 60 秒内手工写进 uploads 的文件不登记，打挂
`test_api_mobile.py::test_媒体库删除需_force_且路径穿越无效`（实测 `StopIteration`）。
在 `test_album.py` 加了 autouse fixture，每条测试后清零 `_SYNC_AT` —— 谁污染谁清理。
**这不是线上缺陷**：正常上传走 `save_single()` 直接登记，不依赖节流同步。

## v5.1.4（2026-10-28 · 保存相册信息后页面变成一串 JSON）

> 用户报：编好相册点「保存相册信息」，页面直接显示 `{"ok":true,"slug":"album-1793152410"}`，
> 既回不去也不知道到底存没存。

### 根因：同一个端点，两种提交方式，只有一种返回值

编排页的「保存相册信息」是**传统表单提交**：

```html
<form method="post" action="{{ url_for('admin.album_update', aid=album.id) }}">
```

而 `album_update` 是按 JSON API 写的，末尾无条件 `return _ok(slug=a.slug)`。
浏览器提交表单后会**导航到 POST 的响应体**——于是把 JSON 当页面渲染了。
既没有 `Location` 可跳转，页面上也没有任何链接，用户就「卡」在那串 JSON 上。

同页其余操作（章节增删、条目增删、排序、设封面）都是 `fetch` + JSON，
所以只有这一处踩到——**契约不一致，不是逻辑写错**。

### 修复：按请求类型分支，一个端点服务两种调用

```python
form_mode = not request.is_json

def fail(msg, code=400):
    if form_mode:
        flash(msg)
        return redirect(url_for("admin.album_edit", aid=aid))
    return _fail(msg, code)
```

- **表单提交** → `flash` + 302 回编排页（成功提示「相册信息已保存」）；
  校验失败（标题空 / slug 冲突 / 日期格式错）同样 flash + 回跳，不会把
  `{"ok":false,...}` 甩在页面上。
- **fetch 调用** → 仍返回 JSON，现有 JS 一行不用改。
- 判据用 `request.is_json` 而不是「谁调的」：**顺带让无 JS 环境也能保存**。

### 顺带做的一次全量排查

把后台 **107 处 POST 表单**全部对了一遍「对应的路由函数返回什么」：
只有 `album_update` 一处属于「只返回 JSON」。另有 5 处（`mcp_services_*`）
的 `jsonify` 只出现在「id 不存在」的错误分支，成功路径是 flash + redirect，
属既有正常写法，不在本次范围。

### 影响面

只改 `myblog/admin/album.py`（一个函数）+ `tests/test_album.py`（新增 3 条）。
**无迁移、无前端包改动、无新路由、无新依赖。**

### 验证

- 新增 3 条回归测试（**共 14 passed**）：表单提交必须 302 且响应体不是 JSON、
  跟随重定向后页面出现「相册信息已保存」、JSON 提交仍返回 `{"ok":true,...}`、
  校验失败也走重定向。
- **变异验证**：把 `form_mode` 恒定为 `False`（退回旧行为）→ 测试立即变红，
  且报错信息正是 `AssertionError: 表单提交应重定向，实际 200（b'{"ok":true,"slug":"form-mode"}'）`
  —— 与用户看到的现象逐字一致。
- 端到端核对六个字段（title / summary / trip_days / intro / location / is_public）
  全部正确落库：**用户的修改在修复前其实已经存进去了**，只是页面显示错了。

## v5.1.3（2026-10-28 · 媒体选择器弹层关不掉）

> 用户报：相册编排页点「从媒体库添加图片」，没选图就点关闭，**点了没反应**，
> **刷新后弹窗还在**。

### 根因：`hidden` 属性被 `display` 覆盖

模板靠 HTML 的 `hidden` 属性隐藏弹层：

```html
<div class="album-picker-mask" id="picker-mask" hidden>
```

而 `admin.css` 里 `.album-picker-mask { display: flex }`。

`hidden` 属性只是浏览器默认样式表里的一条 `[hidden] { display: none }`，
而 **UA 样式表的优先级低于任何作者样式** —— 只要 CSS 给同一元素写了 `display`，
`hidden` 就彻底失效（这与特异性无关，是**来源顺序**问题）。

于是：

- 弹层从页面加载起就一直显示；
- 点「关闭」执行 `el.hidden = true`，属性确实设上了，但视觉毫无变化
  → 用户看到的是「点关闭没响应」；
- 刷新后仍然带着 `hidden` 属性重新渲染，还是被 `display: flex` 盖掉
  → 用户看到的是「刷新后还是这个弹窗」。

**排查陷阱**：这个症状极易被误判成「JS 报错、事件没绑上」。本次先抽出模板脚本
跑 `node --check` 确认语法 OK（`picker-close` 的绑定在顶层、会执行到），
才把矛头转向 CSS。

### 修复

`admin.css` 末尾加基础兜底：

```css
[hidden] { display: none !important; }
```

`!important` 是必要的：同特异性下 `[hidden]` 与 `.某类` 打平，后写的 `display` 仍会赢。
加上之后语义变成「带 `hidden` 就一定隐藏」，这正是该属性的本意。
同时防住未来所有同类写法（后台模板里还有 6 处用 `hidden` 属性隐藏 `input[type=file]`
与 `.wp-lib`，此前只是碰巧没有 `display` 冲突）。

### 验证

隔离验证（最小 HTML + 真实 `admin.css`，本地 HTTP）：

| 操作 | computed `display` |
|---|---|
| 带 `hidden` 属性 | `none` |
| `el.hidden = false` | `flex` |
| `el.hidden = true` | `none` |
| **删掉兜底规则后**（反证） | **`flex`** ← 证明是这条规则在起作用 |

新增 `tests/test_hidden_attribute_guard.py` **4 条**并做变异验证：
把 `!important` 去掉 → 立即变红；恢复 → 4 passed。

### 影响面

只改 `myblog/static/admin.css`（后端包）+ 新增测试。
**无迁移、无路由变更、无依赖变更、前端包无改动。**
## v5.1.2（2026-10-28 · 移动端抽屉菜单滚不动）

> 用户报「菜单栏在移动端上下划不动」。

### 根因

`styles/look.css` 里有一条为圆角裁切写的共享规则：

```css
.drawer, .notif-panel, .toolbox-menu { ... overflow: hidden; }
```

**`overflow` 是简写**，它把 `.drawer` 与 `.notif-panel` 在 `global.css` 里原有的
`overflow-y: auto` **一并重置成 hidden**。线上实测（390×844 视口）：

```
overflowY: "hidden"  scrollHeight: 1062  clientHeight: 818  → 溢出 244px
```

内容比屏幕高 244px（约 5 个菜单项），却完全划不动。

**为什么之前没被发现**：`overflow: hidden` 下**程序设 `el.scrollTop` 仍然生效**
（实测设 400 后读回 244），只看 DOM、或跑一行 `scrollTop = N` 会得出「能滚」的
错误结论。判据必须是 **computed `overflowY`**，而且要看**用户手势路径**。

### 修复

- `.notif-panel` 显式恢复 `overflow-y: auto`（站内通知面板此前同样被锁死）。
- `.drawer` 改为：**外层 `overflow: hidden` 裁圆角，`.drawer-head` / `.drawer-foot`
  固定，只让 `.drawer-nav` 滚动**。
  顺带修掉一个隐藏的可用性坑 —— 原来整个抽屉滚，滚到底部时关闭按钮会一起滚走，
  手机上只能点遮罩才能关。`.drawer-nav` 必须带 `min-height: 0`
  （flex 子项默认 `min-height: auto`，不置 0 就不会收缩，`overflow` 也不生效）。
- `.toolbox-menu` 保留 `overflow: hidden`：它是下拉菜单，没有 `max-height`、
  内容不溢出，需要裁掉 hover 底色顶破圆角的部分。

### 影响面

只改 `styles/look.css`：**无迁移、无新路由、无新依赖、无新环境变量、无后端改动**。

### 验证

- 修复前（线上）：`overflowY: hidden`，溢出 244px，滚不动。
- 修复后（本地 390×844）：`.drawer` `hidden` / `.drawer-nav` `auto`，
  `scrollHeight 737 > clientHeight 540`，可滚到底 197px。
- 截图对照：滚到底部时标题与关闭按钮仍固定在顶部、登录/注册/主题/EN 固定在底部、
  圆角完整无溢出。
- 构建产物层叠顺序核对：`.drawer` 相关规则的最后一条为修复后的值
  （`body.drawer-open-lock { overflow: hidden }` 只锁 body，不影响抽屉内部）。

## v5.1.1（2026-10-28 · 相册正文渲染修复）

> v5.1.0 上线后实测发现：行程概览与小提示的纯文本渲染器只认「空行分段 + `- ` 列表」，
> 管理员一旦写 `**粗体**`（写「路线 / 里程 / 住宿」这类键值时几乎必然），星号会原样露出来。
> 根因是**对输入语法的假设太窄** —— 不是解析写错，是只实现了最容易想到的那一种。

### 修复

- **`**粗体**` 支持**：按 `**` 把每行切成片段（`{text, bold}`），渲染时用 `<strong>`/`<span>`
  插值。**仍然不用 `v-html`、不引 markdown 库** —— HTML 永远不会被当作标签执行。
  未成对的 `**` 会作为普通文本保留，不吞字符。
- **段内换行保留**：原来同一段落的多行被 `join(" ")` 合成一行，
  导致「路线 / 里程 / 住宿」三行挤成一段。改为逐行渲染、行间 `<br>`。
- 后台两个输入框的 placeholder 由「支持 Markdown 换行」改为**明确列出支持的语法**
  （空行分段 / 行首 `- ` 成列表 / `**文字**` 加粗）—— 原文案会让人以为支持完整 Markdown。

### 影响面

- 只改前端渲染层与后台文案：**无迁移、无新路由、无新依赖、无新环境变量**。
- 安全面不变：渲染仍走 Vue 插值，未引入 `v-html`。

### 验证

- 实测截图对照：修复前 `**路线**：… **里程**：…` 露出星号且三行并成一段；
  修复后三行分开、加粗生效。
- 全量回归通过。

## v5.1.0（2026-10-28 · 相册：把素材编排成游记页）

> 相册：把图床里的素材编排成**可发布的图文集合**——一次旅行/一个主题一个页面，
> 章节分组、逐张图注、可写行程概览与小提示。

### 新：相册（媒体编排层）

**为什么不是继续扩展媒体库**：`media_asset` 回答「我有什么素材」，相册回答
「这些素材怎么讲一个故事」。同一张梯田照片既属于「云和自驾」也可能属于
「年度精选」，说明文字在两个相册里还不一样——所以相册**只引用** media_id，
不复制文件、不复制 URL。删掉一张图不会让整篇游记崩掉（空引用在该层被过滤）。

**三张表（只加新表，不改任何既有表）**：
- `album`：slug / 标题 / 摘要 / 封面 / 事件日期 / 地点 / 节奏(trip_days) /
  行程概览(intro) / 小提示(tips) / 是否公开。
- `album_section`：相册内**可选**的分组（「D1 畲乡之窗」「梯田晨雾」…），
  自带标题与说明，可排序。不建分组就是一面扁平照片墙。
- `album_item`：一条「素材 + 图注 + 归属分组 + 顺序」。

**后台**：新增 `/admin/albums`（列表）与编排页——基本信息、行程概览、小提示、
章节增删改、从媒体库挑素材（支持搜索/类型筛选/多选）、写图注、上下移排序、
设封面、移除条目。移除条目**不删文件**，素材仍在媒体库。

**前台**：`/gallery` 从「全站素材平铺」改造为**相册卡片墙**（封面、摘要、
日期/地点/节奏、项数、预览带）；新增 `/album/<slug>` 游记页——封面大图、
行程概览、按章节分组的图文、未分组区、小提示、灯箱（点击放大、左右键翻页、
Esc 关闭、显示图注与序号）。

**渲染安全**：行程概览与小提示按「空行分段、整段 `- ` 转列表」在前端解析，
**不引 markdown 库、不用 `v-html`** —— 少一个 XSS 面。

### 影响面

- **新增路由**：`/album/<slug>`（前台）、`/api/albums`、`/api/albums/<slug>`、
  `/admin/albums`、`/admin/albums/<id>/edit`、`/admin/albums/create`、
  `/admin/albums/<id>/update|delete`、`/admin/albums/<id>/sections[/<sid>[/delete]]`、
  `/admin/albums/<id>/items[/<iid>[/delete]]`、`/admin/albums/<id>/items/sort`、
  `/admin/albums/media-picker`。
- **表结构**：新增 `album` / `album_section` / `album_item` 三张表
  （Alembic `a1c9e4f72b38`，down_revision `f3b7d2a91c58`）；不改任何既有表。
- **权限**：`/admin/albums*` 全部要求管理员；`/api/albums*` 公开只读。
- **前端**：`/gallery` 语义由「素材列表」变为「相册列表」；新增 `AlbumView` chunk。

### 验证

- `tests/test_album.py` **11 passed**：公开过滤（私密相册不进列表、详情 404）、
  非公开媒体不进相册、已删媒体的条目被 join 过滤（不渲染破图）、
  删章节后条目回到未分组、删相册不删媒体、批量添加与指定章节、slug 不冲突、
  后台列表页与编排页能渲染（含游记三块与图注）。
- **全量回归：1199 passed / 0 failed**（v5.0.0 为 1186，本版新增 13）。
- `vite build` 通过，`AlbumView` chunk（6.69 kB）正常产出。
- 无障碍守卫：章节说明 textarea 补 `aria-label`（placeholder 不算可访问名）。

## v5.0.0（2026-10-28 · 媒体库升级为图床 + 游戏下线 + 前后台统一观感）

> 大版本：**媒体库升级为图床**（视频播放 / 分类归档 / 云存储外挂）+ **游戏板块整体下线**
> + 生态统计优化 + 部署门槛文档 + 前后台统一观感改版。
>
> 原计划的 v4.13.2 未单独发版，内容已并入本版。

### 新：媒体库升级为图床（视频 / 归档 / 云存储）

**支持视频**：新增 `mp4 / m4v / mov / webm`（浏览器能原生播放的容器；刻意不收
avi/wmv/flv —— 收了也播不了，除非上 ffmpeg 转码）。上限分级：**图片 50MB、视频 500MB**
（`MEDIA_IMAGE_MAX_MB` / `MEDIA_VIDEO_MAX_MB` 可调）。

**分块上传**：>16MB 的文件自动切 8MB 块逐块上传（`/admin/upload/chunk/init|part|complete`）。
这不是花活：500MB 单请求在国内家宽上行要 80~250 秒，而 gunicorn 默认 `timeout=30s`
会把 worker 直接杀掉，表现为「传到一半 502」。分块后每块最慢也在 30s 内完成，且天然可续传。

**新建 `media_asset` 表**（唯一表结构变更，只加新表）：承载标题 / 归档分类 / 时长 /
封面 / 是否公开等元数据。此前媒体库是纯目录扫描 + `O(文件数 × 文章数)` 的引用判定，
几百个视频进来首屏就会秒级卡顿。旧图片由 `sync_from_disk()` 自动补登记（幂等），
**不会出现「升级后媒体库全空」**。

**云存储外挂**：媒体库可切到**对象存储（OSS/COS/S3 兼容）** 或 **WebDAV 网盘**
（坚果云 / Nextcloud / 群晖）。通道复用 `backup.py` 已趟过的 boto3 / curl 两条路，
但与备份配置**完全独立**（备份桶通常私有，图床桶必须公开可读，混用会 403）。
密钥 Fernet 加密落库、页面只回显掩码。云端失败时**保留本地副本**并提示，
不把「云挂了」变成「文章写不了」。

**归档页面**：后台 `/admin/media` 重做（图片/视频分栏、分类筛选、关键词搜索、
编辑标题/分类/公开状态/视频封面、复制 URL 与 Markdown）；前台新增 `/gallery`
（分类 chips + 图片墙 + 视频内嵌播放 + 分页）。

**正文视频播放**：`![](/static/uploads/x.mp4)` 会渲染成 `<video controls preload="metadata">`
（`_img_to_video()`），白名单新增 `video/source`（**没有 style、没有 on\*、没有 iframe**）。
`_RENDER_VERSION` 4 → 5，强制历史缓存重渲染。

**磁盘闸门**：上传前检查剩余空间 ≥ 文件大小 + `MEDIA_DISK_RESERVE_GB`（默认 2GB），
不足直接拒传。磁盘写满会让 SQLite 全线失败，那比「传不上去」严重得多。

### 删：游戏板块整体下线

按你的判断「实际不会打开、白占资源」，整体移除：
`api/games.py`、`admin/games.py`、`games_safety.py`、`tools/seed_games.py`、
`Game` 模型、3 个后台模板、3 个前端页面（`/games`、`/games/dev`、`/games/:slug`）、
后台导航与抽屉/顶栏入口、相关测试与 i18n 键。

**没有跟着一起删的东西**（刻意保留）：
- `games_llm_*` 设置键：AI 摘要一直在用同一套 OpenAI 兼容配置。键名不改（改键名会让
  存量部署加密存的 Key 静默失效）。配置入口从「游戏收录 → LLM 审计」搬到
  **`/admin/ai-summary/llm-config`**，`ai_summary.html` 里的链接同步改掉 ——
  否则 `url_for('admin.games')` 会 BuildError，AI 摘要页直接 500。
- 数据库 `game` 表与 `data/games/` 目录：**不删数据**。代码不再引用它们，需要清空可自行操作。
- `gamify.py`（读者积分勋章）：名字含 game 但与本功能无关，**没动**。

### 新：生态统计独立页面 `/ecosystem`

原「关于」页里的「🌐 生态」板块（跨站点注册表统计）迁出，单独成
`/ecosystem` 页面（抽屉导航 + 顶栏「更多」均加入口）。关于页仅保留本站
「当前在线访客」指标（与生态注册表无关）。新页面拉取既有公开接口
`GET /api/ecosystem/stats`，无新增后端接口、无权限变更。

### 改：离线站点超过 24 小时无心跳自动删除

原逻辑：注册表里超过 30 天无心跳的站点只是「不展示」，行仍在，导致
「站点总数」被早已离线的实例虚高（实测曾出现 2 条 10-25 发版当天的本地
实例一直计入 `total`）。

新逻辑：中心端每小时心跳后顺手调用 `ecosystem.prune_stale_sites()`，
**硬删** `last_seen` 早于 `now - 24h` 的行（心跳每小时一次，24h≈24 次
连续错过，足以判定部署已不在）。`stats()` 的展示窗口同步从 30 天收敛到
24h，并给站点输出补 `first_seen` 与带时分的 `last_seen` 时间戳。

`prune_stale_sites()` 的 `exclude_self=True` 会排除本机 `site_key`
对应的那一行 —— 即使某次心跳偶发失败，中心站也不会把自己误删；心跳先跑
（刷新自身 `last_seen`）、prune 后跑，进一步保证不会误删自己。

### 文档：README 补「服务器最低配置」

README 的 `## 部署` 下新增 `### 服务器最低配置` 小节，给出 **CPU / 内存 / 磁盘 /
系统 / Python** 五项「最低 vs 推荐」对照，并显式列出**不需要**的东西（MySQL /
Redis / Node.js / 独立数据库服务器），省掉新用户的选型纠结；原本的部署要点
收进 `### 部署要点` 小标题。`myblog/deploy_guide.md` 的「部署前置条件」加入
对应指引与锚点链接，`myblog/README.md` 的「部署」段也加一行指向根 README
（**只放链接不复制表格**，避免两份文档的数字漂移）。

内存口径为实测而非估算：Python 解释器空载 22 MB，导入 Flask / SQLAlchemy /
Pillow / cryptography / markdown / bleach / feedparser 全套后 **81 MB**；据此推算
4 worker + Nginx + 宝塔面板合计约 1.2~1.5 GB。故 1 GB 只在「worker 降到 2 +
开 2 GB swap」时可用，2 GB 是省心起点。此前 README 只有零散的「Python ≥3.10」
和 `gunicorn_conf.py` 注释里的「2 核机器」，读者无法据此选机型。

### 改：前后台统一观感（v5.0.0 主线）

**刻意没做的事：换配色。** `--text` / `--bg` / `--text-muted` 这些语义色既被
WCAG 守卫视死（`test_wcag_contrast.py`），又与 `myblog/themes.py` 的 `_BASE_LIGHT`
逐字绑定（`test_base_light_matches_token_files`）—— 改一个值就是「前后台灰阶不一致」
或「对比度不达标」。所以这套观感全部由**形状 + 动效 + 层级**来出：

| 维度 | 做法 |
|---|---|
| 形状 | 卡片 22px、分组 14px、控件 12px、**按钮全胶囊** |
| 动效 | 系统缓动 `cubic-bezier(.32,.72,0,1)`；按压 `scale(.96)` 回弹；卡片 hover 上浮 |
| 层级 | 1px 发丝分隔线 + 半透明填充（tertiary fill）+ 顶栏**毛玻璃**（backdrop-filter） |
| 排版 | 导航大标题：`clamp(24px,3.4vw,32px)`、字距 `-0.02em`；去掉标题左侧竖条 |
| 后台 | 侧栏激活项从「左侧渐变竖杠」改为**填充胶囊**；表格改分组圆角 |

新增 21 条 `--ui-*` 令牌，两份 `tokens.css`（前台 / 后台）**取值逐字一致**。
暗色下发丝线与填充**反相叠白**（亮色的 12% 黑在深底上几乎看不见，会整片糊掉）。
`prefers-reduced-motion` 打开时位移全部关闭，只保留颜色过渡。

**踩到的真坑（已修 + 已加守卫）**：第一版把规则追加在 `global.css` 末尾，
构建通过但页面没变 —— `main.js` 里 `responsive.css` 在 `global.css` **之后**导入，
它的 `.page-title { clamp(19px…) }` 同特异性下赢过了新规则。改为单独
`styles/look.css` 排在 responsive.css 之后，并新增 `test_frontend_css_order.py` 锁住顺序。
判据是构建产物里 `.page-title` 的最后一条是否为新值 —— **构建通过证明不了样式生效**。

顺带修了 `test_css_token_ratchet.py` 的计数 bug：`find(")", v, m.end())` 区间右开，
导致 `var(--accent, #196ddd)` 这种**标准兜底写法**会被误判成裸 hex
（闭合 var( 的 `)` 恰好在 hex 之后）。已补回归用例锁住。

**逐页精修（第二轮）**：在全局组件层之上，对读者停留最久的几处做针对性打磨。

- **文章卡片**（`PostCard.vue` 无 scoped 样式，改 `look.css` 即首页 / 归档 / 分类 /
  标签 / 搜索结果**全部跟着变**）：22px 分组卡、标题 20px/600、封面比卡片小一档
  圆角形成层次、「阅读全文」从裸链接改为灰填充胶囊按钮。
- **分页**：改为分段控件（38px 胶囊，当前页填充品牌色）。
- **文章页阅读排版**：正文 17px / 行距 1.86（阅读器式）、标题字阶与段前距重排、
  图片与视频 14px 圆角、代码块 12px 圆角、引用块改「左侧品牌色竖条 + 填充底」、
  目录 / 语言切换 / 标签 / AI 摘要统一为分组卡与胶囊。
- **侧栏**：标签云改胶囊 chips、列表行改用发丝线分隔、搜索框改胶囊字段。
- ⚠️ **刻意没动 `.post-body table`** —— v4.12.1 修过「表头与数据分居两端」的对齐 bug，
  表格的圆角/边框改动容易把那套对齐口径弄坏，收益不抵风险。


**逐页精修（第三轮）**：前台交互页 + 后台 48 个模板的结构类。

- **登录 / 注册**：卡片 22px；表单标签从「粗体黑字」弱化为 13px/500 灰阶
  （原来标签比输入内容还抢眼）；验证码图 12px 圆角可点。
- **留言墙**：条目改分组卡 + hover 上浮；点赞按钮从「1px 描边方角」改灰填充胶囊
  + 按压 `scale(.94)`；元信息与提示改用令牌色。
- **归档时间线**：轴线从 2px 实线改 1px 发丝线，节点圆点带底色环，年月字阶重排。
- **搜索结果**：22px 分组卡 + hover 上浮；搜索历史 chips 与「清空」按钮统一胶囊、
  去掉下划线（`SearchView.vue` 的 `<style scoped>` 内改 —— 它的属性选择器特异性
  高于全局类，只能在组件内改）。
- **后台**：只覆盖跨模板复用的结构类（`.card` 系 / `.field` 系 / `.stat-card` /
  编辑器 `.md-*`），一轮覆盖几十个模板；复选框行补 hover 反馈；统计卡统一圆角与上浮。
- ⚠️ **踩到的坑（自查修掉）**：给 `.md-toolbar` / `.md-pane` 加全边框时，忘了它们
  在 `.md-stage`（自带边框 + `overflow:hidden`）**内部**，会画成嵌套双框；`.md-stage`
  不是 flex/grid，给它写 `gap` 是无效规则；`.field-grid` 原 `gap: 4px 16px` 的紧凑
  行距被我压成 16px、`.stats-grid` 原 18px 被我改小 —— 三处均已回退到原意图。
  教训：**给子元素加边框前，先确认祖先有没有边框**（与 v4.12.1「改铺满视口前查
  祖先限宽」是同一类错误）。

**命名合规**：本轮把所有风格相关命名从厂商产品名改为中性名 ——
`--ios-*` → `--ui-*`（21 条令牌）、`styles/ios.css` → `styles/look.css`、
文档措辞改为「统一观感层 / 圆润风格」，`Large Title`、`tertiary fill`、
`inset grouped` 等专有叫法一并换成通用说法。
**保留**的 4 处是技术事实指代，不属于风格自述：`utils/text.py` 里 UA 设备识别
（Windows / Android / macOS 并列）、以及「某浏览器对 `background-attachment: fixed`
存在支持缺陷」这类兼容性说明。判据是：**说别人家的浏览器/系统 → 保留；说自己
产品的风格 → 改掉。**

### 影响面

- **新增路由**：`/gallery`（前台）；`/api/media/list|folders/<id>`；
  `/admin/media/update|embed|sync|storage`；
  `/admin/upload/chunk/init|part|complete|abort`；`/admin/ai-summary/llm-config`。
- **删除路由**：`/api/games*`、`/admin/games*`、前台 `/games`、`/games/dev`、`/games/:slug`。
- **表结构**：新增 `media_asset` 表（Alembic `f3b7d2a91c58`，down_revision `d9f1a4c7b2e8`）；
  **不改任何既有表**。`game` 表保留但代码不再读写。
- **权限**：媒体库页面/上传/删除要求管理员；**存储后端设置要求超管** ——
  能改「文件往哪写」等于接管存储，不能下放给普通管理员。
- **部署**：Nginx 必须加 `client_max_body_size 40m`（默认 1MB，否则大图直接 413，
  且后端日志里什么都没有）；`data/upload_tmp/` 需可写（分块临时目录，超 24h 自动清）。
- **环境变量（可选）**：`MEDIA_IMAGE_MAX_MB`（默认 50）、`MEDIA_VIDEO_MAX_MB`（默认 500）、
  `MEDIA_DISK_RESERVE_GB`（默认 2）。小盘服务器建议调低视频上限。
- **依赖**：仅在选择 OSS 后端时需要 `boto3`；未安装会在媒体库页面**明确报错**，
  不静默降级成本地存储（否则用户以为文件在云上，本地盘被悄悄写满）。

### 验证

- `tests/test_media_asset.py` 新增 **17 条**：伪装视频拒绝、图片/视频上限分流、
  磁盘闸门、分块合并 / 缺块 / 大小不符、会话 ID 路径穿越、公开接口只吐 `is_public`、
  外链播放器白名单、正文 `img→video` 转换与 script/iframe 剥离。
- `tests/test_ecosystem.py` 28 passed（含 3 个 prune 用例）。
- 渲染白名单棘轮：`EXPECTED_ALLOWLIST_SHA256` 与 `_RENDER_VERSION=5` 已同步更新
  （白名单新增 `video/source`，属性仍无 style、无 on\*、无 iframe）。
- `vite build` 通过，`GalleryView` chunk 正常产出。
- 删除游戏后回归：`/admin/games` 相关诊断用例与游戏测试一并移除，无残留 500。
- **全量回归：1186 passed / 0 failed**（较 v4.13.1 的 1195：媒体 +18、前台样式顺序 +2、棘轮计数回归 +1，删除 2 个游戏测试文件 −15）。三轮精修后复跑仍为 1186 / 0 failed。
- `vite build` 通过；构建产物里 `.page-title` / `.post-card` / `.pagination` / `.toc` /
  `.post-body` / `.tag-cloud .tag` / `.read-more` / `button,.btn` / `@supports backdrop-filter`
  的**最后生效规则均为观感层新值**（不是只看构建成功）。
