# DESIGN.md · 设计北极星

> 这份文件是本站视觉决策的**唯一真相源**。任何「这里该不该改」的争论，先回到这里对指标；
> 代码层面由 `tests/test_design_north_star_v5110.py` 与 `tests/test_visual_max_v5100.py` 把关。
> 主题包侧的可声明契约在 `myblog/theme_packs/<id>.json` 的 `design` 块（见 §6）。

---

## 1. 调性承诺

**章回（editorial / 书籍感）**：把首页当成**一册书的开卷**——满屏卷首 → 暗色新章 → 纸白分卷。
纸不是背景色，是材质；朱砂不是装饰色，是印章。

选了就全力投入。**中间地带是设计去死的地方**：每处都安全地好看，等于没有一处值得记住。

**v5.12.0 精修（按主题分流）**：卷首改用**纸墨**——真实自托管宋体 400 字重、纸 `#f3f0e8` 上的墨 `#232a28`、1px 朱砂细线、印章去阴影、最近更新并回主角左轴。
取证：线上 `global.css:227` 的 `font-weight: 800` 撞上只有 400 字重的 OFL 子集，卷首主角长期是**合成假粗体**；再叠 `-.035em` 负字距、白字双层黑阴影、8px 粗横线与右下大字，装饰全上齐反而没了主角。
分流只作用于 `data-layout="chapter"`：**保留 `.has-wall` class**（左对齐 9vw、破框、顶栏 IO 都依赖它），用章回专属选择器覆盖视觉层；其余 14 套无衬线主题保留满屏壁纸、白字与粗线，逐字不变。守卫见 `test_chapter_paper_v5120.py`。

## 2. 唯一难忘元素

> **左对齐 118px 巨型宋体站名 + 朱砂竖排「卷首」印章**

一个页面**只允许一个主角**。其余元素全部降级为它的配角：

| 元素 | 角色 | 具体降级方式 |
|---|---|---|
| 站名 `.home-cover-title` | **主角** | `clamp(52px, 9.2vw, 118px)`、左对齐 |
| 朱砂印章 `.zh-hero-badge` | 主角的印记 | 竖排、实底朱砂、贴左外边距 |
| 副标题 | 配角 | 20px（主角的 1/5.9） |
| 「最近更新」 | 配角 | 12px 标签 + 22px 标题，右下角右对齐 |
| 分卷水印 | 氛围 | 朱砂 14% 透明度，`clamp(72px, 12vw, 164px)` |

## 3. 硬指标（可判定，不是感觉）

| # | 指标 | 线 | 判定方式 |
|---|---|---|---|
| 1 | 字号跳跃：卷首 = 主标题 / 副标题；文章页 = H1 / 正文 | 卷首 **≥ 3×**；文章页 **≥ 2.2×**（桌面 ≥1024px） | 解析 CSS：clamp 上限 ÷ 对方字号（卷首用副标题 fallback，文章页用 `--type-md`） |
| 2 | 卷首不对称 | **禁止居中** | `.home-cover-inner` 不得出现 `margin: 0 auto` |
| 3 | 强调色占比（60-30-10 的 10） | 朱砂落在 **≥ 4 类结构元素**，且只做结构不做装饰 | 统计章回层「含 `var(--accent)` 的**去重选择器**」数（非出现次数，防同规则内重复刷） |
| 4 | 分卷封面零数据依赖 | `.zh-cat-thumb` 只用 counter/渐变 | 守卫检查 `counter(catvol` |
| 5 | 动效三档可关 | `data-motion` 三档 + reduced-motion 全关 | `test_motion_layer_v580.py` |
| 6 | 正文对比度 | **≥ 4.5:1**（AA） | `test_wcag_contrast.py` + 组件级抽查 |
| 7 | 列表页页首调性统一 | 所有索引类页面都有 `zh-page-head`；**禁止居中**；计数胶囊为**实底朱砂** | `test_list_pages_v5111.py` 逐页扫描 + 解析 `.zh-page-head` / `.zh-page-seal` 规则 |
| 8 | 卷内序号不越界 | 序号只出现在纸白区，**不得**泄漏到首页暗色横卡 | 每条含 `cardno` 的规则必须带 `:not(.zh-chapter-dark)` |
| 9 | 卷首字重不触发合成粗体 | 章回卷首 `font-weight < 600`；**全局基础规则保持 800** 给其余主题 | `test_chapter_paper_v5120.py` + `test_design_north_star_v5110.py`，并检查全局规则未被连坐删改 |
| 10 | 纸墨层按主题分流 | 章回专属覆盖规则**每一条**都带 `:root[data-layout="chapter"]` 前缀；纸底上顶栏不能留白字 | 按逗号拆单条选择器逐条扫描；真实浏览器分别渲染 chapter / classic 两路 |
| 11 | 手机端同样精致 | ≤640：印章横排独立行（不压眉标）、细线收短、底部避开 `safe-area-inset-bottom`、三宽度 `scrollWidth == innerWidth` | `test_chapter_paper_v5120.py` + 真实 Chrome 390/820/1440 截图 |

指标 1/2/3 由 `test_design_north_star_v5110.py` 断言；7/8 由 `test_list_pages_v5111.py` 断言；
6 的组件级缺口见 §4。

## 4. 实测现状与缺口（2026-11-11 线上实测）

| 页面 | 实测 | 判定 |
|---|---|---|
| 首页卷首 | 主标题 **117.76px** / 副标题 20px = **5.89×** | ✅ 达标（≥3×） |
| 首页卷首 | 容器 `left: 9vw`、无 `margin: 0 auto` | ✅ 不对称 |
| 分卷区 | 卷号 01–04 + 朱砂竖条；水印 153.6px / 14% | ✅ 成立 |
| 分类页「阅读全文」 | 朱砂 `rgb(168,68,42)` 对白底 **5.96:1** | ✅ 修复（原 1.25:1） |
| **文章页标题** | **H1 44px / 正文 16px = 2.75×** | ✅ v5.11.0 修复（原 22px = 1.38×） |
| **列表页页首** | 分类页 H1 **44px** / 卡片标题 15px = **2.93×** | ✅ v5.11.1（字号是 v5.11.0 放大 `.zh-page-title` 的连带效果） |
| **列表页调性** | 页首原本 `text-align: center` + 计数胶囊灰 `rgb(107,117,111)` | ✅ v5.11.1 修复为左对齐 + 实底朱砂 |
| **页首覆盖面** | 标签/热门标签/搜索/系列列表/系列详情/年度/统计 **7 页只有裸 `.page-title`** | ✅ v5.11.1 补齐 |

**文章页修复说明**：原 `.zh-page-title` 是 `var(--type-xl, 22px)`，对 16px 正文只有 **1.38×**——
标题与正文同级，等于没有主角。v5.11.0 改为 `clamp(34px, 3vw + 8px, 44px)`：
桌面 44/16 = **2.75×**、1024px 约 38.7/16 = 2.42×（**指标以桌面 ≥1024px 计**）；
窄屏落到 30px（1.88×）——这是为可读性**主动让步**：36px 在 390 宽会把长标题折成 5 行且断行难看。
另加 `text-wrap: balance` 让行长分配均匀。
**正文基准口径**：`look.css` 最后写 `.post-body { font-size: var(--type-md, 17px) }`，
`tokens.css` 的 `--type-md` = **16px**（导入顺序 global → responsive → look，后者胜）。
**只放大不改 `font-weight`**：OFL 字体子集只有 400 字重，提 weight 会触发合成粗体，反而更丑。

## 5. 架构判定：为什么内置主题包的 `css` 必须是空字符串

**结论：`css: ""` 是正确设计，不是遗漏。**

取证（2026-11-11）：

1. `theme_bundles.py:15` 说明 `css` 是主题包唯一能注入样式的地方，且有 8000 字符上限、
   危险子串黑名单、选择器命名空间白名单（只允许 `.zh-*` / `[data-layout…]` / `:root`）。
2. 注入方式是**客户端动态创建**：`store.js` 的 `applyThemeBundle()` 在
   `document.getElementById("site-bundle-css")` 取不到时 `createElement("style")`。
3. `#site-bundle-css` 在 `myblog/templates/`、`vue-frontend/index.html`、
   以及构建产物 `_vite_build30/index.html` 中**均不存在** —— 没有任何 SSR 注入点。
4. 而 `theme_bundle` 由 `/api/site` 回填，`initSite()` 在首屏**之后**才完成。

⇒ 章回视觉语言若搬进 `css`，首屏会先以无章回样式渲染、随后跳变成书页 —— **必然 FOUC**。
因此：**首屏可见的视觉语言一律编译期进 `global.css`；`css` 只留给第三方向导包做非关键覆盖。**

守卫 `test_design_north_star_v5110.py` 会钉住 `zhanghui` 的 `css == ""` 并断言本文件记录了理由，
防止后来者「顺手把 CSS 搬进去」重新引入闪烁。

## 6. 主题包的 `design` 契约

主题包除了 tokens/palette/layout，还要声明**它想让人记住什么**：

```json
"design": {
  "tone": "editorial",                 // 10 种调性枚举之一
  "signature": "左对齐 118px 巨型宋体站名 + 朱砂竖排「卷首」印章",
  "type_jump_min": 3.0,                // 字号跳跃下限，2.0–6.0
  "accent_share": 10,                  // 强调色目标占比 %，5–20
  "asymmetry": true                    // 是否要求非对称版式
}
```

- **不参与渲染**，是给守卫与主题市场看的声明层。
- 显式写错 `tone` 会**拒绝整包**（与 layout/motion 同策略）；缺字段走默认值。
- `signature` ≤ 60 字、禁尖括号；最多一句，**只能有一个**主角。

## 7. 新增主题包 checklist

1. `design.signature` 写成一句可被截图验证的话（"左对齐 + 朱砂印章"，不是"简洁大方"）。
2. 字号跳跃先算：主角上限 ÷ 配角 = ? 必须 ≥ `type_jump_min`（默认 3×）。
3. 强调色至少落到 4 类**结构**元素上（印章/横线/箭头/卷号这种），不要拿它做装饰——装饰会把 10% 稀释成噪音。
4. **首屏视觉写进 `global.css`**，`css` 留空（§5）。
5. 跑 `pytest tests/test_design_north_star_v5110.py tests/test_theme_bundles.py`。

## 8. 梦屿（v7.1.0）：参考与版权边界

`mengyu` 是第二个内置主题包，`layout.mode = "dream"`：

- **灵感来源**：[halo-theme-dream](https://github.com/nineya/halo-theme-dream)（MIT，© 2021 Nineya）的「宽幅动漫横幅 + 天蓝白卡三栏」气质。
  按 MIT 要求保留署名与许可信息（主题包 `source` 字段与本文件）。
- **独立重写**：**未复用其任何 CSS/JS 代码、图片、字体（WenCang / AlimamaDaoLiTi）、
  表情包、`.cur` 鼠标指针、Live2D 模型或 `DREAM` Logo/文字标**。版权法保护表达不保护
  版式思路，因此只借鉴布局与配色气质，实现全部自己写；守卫 `tests/test_dream_theme_v710.py`
  会扫描源码目录，发现以上第三方素材即变红。
- **原创素材**：仅一张横幅 `vue-frontend/src/assets/mengyu-banner.webp`，由站内 AI 生成
  （蓝天白云/风铃/银发少女剪影，不指向任何既有作品或角色），随构建产物分发；后台已启用
  壁纸时优先用站主自己的壁纸。
- **视觉签名**：`宽幅原创动漫横幅 + 天蓝白卡三栏 + 圆角缩略文章流`。主色 `#0b76b0`
  （亮色）走 token 并过 WCAG 4.5:1；天空蓝 `#50bfff` 只作装饰渐变/光晕，不承载正文。
- **实现纪律**：样式追加在 `global.css` 的 `v7.1.0 · 梦屿` 段，每条规则带
  `:root[data-layout="dream"]` 前缀；不新建 CSS 文件、不新增 `@media`（三栏折叠挂既有
  1280 / 820 块内，用 `html:root[...]` 提升特异性压过文末基础规则）；无封面文章由
  PostCard 的纯 CSS「梦境封面」（5 套渐变按 slug 哈希稳定取色）兜底，装饰链接不占 Tab 顺序。
