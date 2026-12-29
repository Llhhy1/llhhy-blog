<template>
  <!-- v4.6.1 根节点挂 .home-page：首屏要「破框」铺满整屏（整站外框 .site-frame 的
       限宽/边框/圆角会把壁纸套住），破框后下方区块靠 .home-page 重新限宽居中。 -->
  <div class="home-page">
    <!-- v7.1.0 梦屿（dream）布局：原创二次元清新风。全宽横幅卷首 + 三栏
         （左站点名片/分类 · 中文章流 · 右搜索/最新/热门）。横幅默认用站内原创插画，
         站主在后台配了壁纸则壁纸优先；数据全部来自 /api/site 与当前分页，不发额外请求。
         经典与章回的 DOM 原样保留在下方 v-else 中，一行未改。 -->
    <template v-if="isDream">
      <section class="dream-banner" :style="dreamBannerStyle">
        <div class="dream-banner-inner">
          <span class="dream-banner-badge">{{ zhLabels.hero_badge || 'DREAM ISLE' }}</span>
          <h2 class="dream-banner-title">{{ state.site.site_name || state.site.site_title || '我的博客' }}</h2>
          <p class="dream-banner-sub">{{ state.site.site_description || '记录思考，分享知识' }}</p>
        </div>
        <span class="dream-banner-hint" aria-hidden="true">↓</span>
      </section>

      <div class="dream-shell">
        <aside class="dream-col dream-col-left" aria-label="站点名片">
          <section class="dream-card dream-profile">
            <div class="dream-avatar" aria-hidden="true">
              <img v-if="state.site.site_logo" class="dream-avatar-img" :src="state.site.site_logo" alt="" />
              <template v-else>{{ dreamAvatar }}</template>
            </div>
            <p class="dream-profile-name">{{ state.site.site_name || state.site.site_title || '我的博客' }}</p>
            <p class="dream-profile-bio">{{ state.site.site_description || '记录思考，分享知识' }}</p>
            <dl class="dream-profile-stats">
              <div><dt>文章</dt><dd>{{ dreamStats.posts }}</dd></div>
              <div><dt>分类</dt><dd>{{ dreamStats.cats }}</dd></div>
              <div><dt>标签</dt><dd>{{ dreamStats.tags }}</dd></div>
            </dl>
            <router-link class="dream-profile-btn" to="/archive">进入归档</router-link>
            <div v-if="socials.length" class="dream-socials" aria-label="联系方式">
              <component
                :is="s.href ? 'a' : 'button'"
                v-for="s in socials.slice(0, 6)"
                :key="'dream-' + s.id"
                class="dream-social-item"
                :href="s.href || null"
                :target="s.href ? '_blank' : null"
                :rel="s.href ? 'noopener' : null"
                :type="s.href ? null : 'button'"
                :title="s.meta.label + (s.handle ? '：' + s.handle : '')"
                @click="s.href ? null : onCopySocial(s)"
              >{{ s.meta.icon }}</component>
            </div>
          </section>

          <section v-if="dreamCats.length" class="dream-card dream-cats">
            <h3 class="dream-card-title">分类</h3>
            <ul class="dream-cat-list">
              <li v-for="c in dreamCats" :key="'dcat-' + c.slug">
                <router-link :to="`/category/${c.slug}`">
                  <span class="dream-cat-dot" aria-hidden="true"></span>
                  <span class="dream-cat-name">{{ c.name }}</span>
                  <span class="dream-cat-count">{{ c.count }}</span>
                </router-link>
              </li>
            </ul>
          </section>
        </aside>

        <div class="dream-col dream-col-main">
          <div class="dream-feed-head">
            <div>
              <span class="dream-feed-eyebrow">{{ zhLabels.volume_en || 'DREAM ISLE' }}</span>
              <h1 class="dream-feed-title">最新文章</h1>
            </div>
            <span class="dream-feed-count">共 {{ total }} 篇</span>
          </div>

          <ResumeBar />

          <template v-if="loading">
            <div v-for="n in 3" :key="'dream-skel-' + n" class="skel-card dream-skel">
              <div class="skel-line skel-title"></div>
              <div class="skel-line"></div>
              <div class="skel-line skel-short"></div>
            </div>
          </template>
          <template v-else>
            <p v-if="!items.length" class="empty">还没有文章。</p>
            <PostCard v-for="(p, i) in items" :key="p.slug" :post="p" v-reveal="i" />
          </template>

          <nav v-if="!loading && totalPages > 1" class="pagination">
            <router-link v-if="page > 1" :to="{ query: { page: page - 1 } }">← 上一页</router-link>
            <span v-else class="disabled">← 上一页</span>
            <template v-for="(p, i) in pages" :key="i">
              <span v-if="p === '…'" class="ellipsis">…</span>
              <span v-else-if="p === page" class="current">{{ p }}</span>
              <router-link v-else :to="{ query: { page: p } }">{{ p }}</router-link>
            </template>
            <router-link v-if="page < totalPages" :to="{ query: { page: page + 1 } }">下一页 →</router-link>
            <span v-else class="disabled">下一页 →</span>
          </nav>
        </div>

        <aside class="dream-col dream-col-right" aria-label="侧栏">
          <Sidebar />
        </aside>
      </div>
    </template>

    <template v-else>
    <!-- v4.5.0 首页首屏大图：启用壁纸时铺满整屏，站点标题与联系方式图标叠加其上，
         向下滚动即进入文章列表；未配置壁纸时退化为 v3.4.1 的渐变横幅（原观感不变）。
         ⚠️ 亮/暗两套壁纸通过 CSS 变量交给 `[data-theme]` 选择器切换 ——
         主题切换发生在 App.vue，把这件事留在 JS 里就得双向同步，漏一处就会
         出现「切了主题壁纸还是亮色」。 -->
    <section ref="coverRef" class="home-cover" :class="{ 'has-wall': !!wallpaperUrl }" :style="coverStyle">
      <div class="home-cover-inner">
        <!-- v5.8.0：data-enter 只作阶梯入场的序号钩子，样式全在 CSS 里按
             [data-enter="N"] 取 animation-delay；不新增 class、不碰 .home-cover-title
             选择器（白字守卫会静态扫它），reduced-motion 下 CSS 会整体关掉。 -->
        <span v-if="isChapter" class="zh-hero-badge" data-enter="1">{{ zhLabels.hero_badge || '卷首' }}</span>
        <h2 class="home-cover-title" data-enter="2">{{ state.site.site_name || state.site.site_title || '我的博客' }}</h2>
        <p class="home-cover-sub" data-enter="3">{{ state.site.site_description || '记录思考，分享知识' }}</p>
        <div v-if="socials.length" class="home-cover-social" aria-label="联系方式" data-enter="4">
          <component
            :is="s.href ? 'a' : 'button'"
            v-for="s in socials.slice(0, 8)"
            :key="s.id"
            class="hcs-item"
            :href="s.href || null"
            :target="s.href ? '_blank' : null"
            :rel="s.href ? 'noopener' : null"
            :type="s.href ? null : 'button'"
            :title="s.meta.label + (s.handle ? '：' + s.handle : '')"
            @click="s.href ? null : onCopySocial(s)"
          >{{ s.meta.icon }}</component>
        </div>
      </div>
      <!-- v4.6.0：移到 .home-cover-inner 外 —— 贴视口底部绝对定位，不跟标题走 -->
      <div v-if="wallpaperUrl" class="home-cover-hint" aria-hidden="true">
        <span class="hch-arrow">↓</span><span>向下滚动</span>
      </div>
      <!-- v5.5.0 章回：首屏底部「最近更新」胶囊。数据来自首页文章列表本身，
           不发额外请求；没有文章时不渲染。 -->
      <div v-if="isChapter && items.length" class="zh-update-bar" data-enter="5">
        <span class="zh-update-label">最近更新</span>
        <router-link :to="`/post/${items[0].slug}`">{{ items[0].title }}</router-link>
      </div>
    </section>

    <!-- v4.7.0：原「站点概览 bento 六卡」与「找到我」社交墙已移入「运营驾驶舱」（/stats）。
         移走理由：满屏壁纸首屏之后立刻堆六张数据卡 + 一排社交入口，视觉噪声大于信息量；
         且首屏壁纸里已经有联系方式图标，与「找到我」一栏重复。
         数据本身没丢，只是不再占用首页黄金位。⚠️ `socials` 仍被首屏
         `.home-cover-social` 使用，**不可随之删除**。 -->

    <!-- v5.5.0 章回：同一份文章数据，仅在激活主题包时换容器类名与栏目标题；
         经典首页的 DOM 结构一行未改，靠 CSS 命名空间保持零影响。 -->
    <div class="layout" :class="{ 'zh-chapter-dark': isChapter }">
      <div class="content" :class="{ 'zh-card-grid': isChapter }">
        <div v-if="isChapter" class="zh-chapter-head">
          <h2>{{ zhLabels.volume || '卷一　新章' }}</h2>
          <span class="zh-chapter-en">{{ zhLabels.volume_en || 'CHAPTERS' }} / 共 {{ total }} 篇</span>
        </div>
        <h1 v-else class="page-title">✨ 最新文章</h1>
        <ResumeBar />
        <!-- v3.17.0 骨架屏：首屏加载中显示占位，避免「还没有文章」闪现 -->
        <template v-if="loading">
          <div v-for="n in 3" :key="n" class="skel-card">
            <div class="skel-line skel-title"></div>
            <div class="skel-line"></div>
            <div class="skel-line skel-short"></div>
          </div>
        </template>
        <template v-else>
          <p v-if="!items.length" class="empty">还没有文章。</p>
          <PostCard v-for="(p, i) in items" :key="p.slug" :post="p" v-reveal="i" />
        </template>

      <nav v-if="!loading && totalPages > 1" class="pagination">
          <router-link v-if="page > 1" :to="{ query: { page: page - 1 } }">← 上一页</router-link>
          <span v-else class="disabled">← 上一页</span>
          <template v-for="(p, i) in pages" :key="i">
            <span v-if="p === '…'" class="ellipsis">…</span>
            <span v-else-if="p === page" class="current">{{ p }}</span>
            <router-link v-else :to="{ query: { page: p } }">{{ p }}</router-link>
          </template>
          <router-link v-if="page < totalPages" :to="{ query: { page: page + 1 } }">下一页 →</router-link>
          <span v-else class="disabled">下一页 →</span>
        </nav>
      </div>
      <Sidebar />
    </div>

    <!-- v5.5.0 章回：分卷区（纸白）。分类数据直接复用 /api/site 下发的
         categories，不新增接口；水印/栏目标题全部来自主题包 labels。 -->
    <section v-if="isChapter" class="zh-chapter-light" ref="lightRef" :class="{ 'is-revealed': lightRevealed }">
      <div class="zh-watermark" aria-hidden="true">{{ zhLabels.watermark || 'FEN JUAN' }}</div>
      <div class="zh-section-head">
        <span class="zh-eyebrow">{{ zhLabels.categories_en || 'CATEGORIES' }}</span>
        <h2>{{ zhLabels.categories_title || '分卷' }}<span class="zh-seal-dot">.</span></h2>
      </div>
      <div class="zh-cat-grid">
        <router-link v-for="(c, i) in chapterCategories" :key="c.slug"
                     :to="`/category/${c.slug}`" class="zh-cat-card" v-reveal="i">
          <div class="zh-cat-thumb"></div>
          <div class="zh-cat-meta">
            <strong>{{ c.name }}</strong><span>{{ c.count }} 篇</span>
          </div>
        </router-link>
      </div>
      <div class="zh-cat-pills">
        <router-link v-for="c in chapterCategories" :key="'pill-' + c.slug"
                     :to="`/category/${c.slug}`" class="zh-cat-pill">{{ c.name }}</router-link>
      </div>
    </section>
    </template>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { apiGet } from "../lib/api.js";
import { state } from "../store.js";
import PostCard from "../components/PostCard.vue";
import Sidebar from "../components/Sidebar.vue";
import ResumeBar from "../components/ResumeBar.vue";
import { copyText } from "../lib/clipboard.js";
import { toastOk, toastErr } from "../lib/toast.js";
import { toSocialItem } from "../lib/social.js";
// v7.1.0 梦屿：站内原创横幅插画（AI 生成，无第三方角色/素材版权），Vite 打包后带 hash
import dreamBannerImg from "../assets/mengyu-banner.webp";

const route = useRoute();
const items = ref([]);
const loading = ref(true);   // v3.17.0 骨架屏
const page = ref(1);
// v4.7.0：`siteStats` / `fmtNum` 随 bento 一起移入 /stats，首页不再需要。
// （社交账号仍要用 —— 首屏 `.home-cover-social` 依赖它，下面三行保留。）

// v3.17.9：社交账号（独立页 /social；首页仅首屏图标展示）
const rawSocials = ref([]);
const socials = computed(() => (rawSocials.value || []).map(toSocialItem));
async function loadSocials() {
  try { rawSocials.value = (await apiGet("/api/social-accounts")) || []; } catch (e) { rawSocials.value = []; }
}
async function onCopySocial(s) {
  const ok = await copyText(s.url);
  if (ok) toastOk("已复制：" + s.url);
  else toastErr("已弹窗，请手动复制");
}
onMounted(loadSocials);

// ---------- v4.5.0 首页壁纸 ----------
// 后端 `/api/site` 下发 `wallpaper`（initSite 用 Object.assign，已自动进 state.site）。
// 这里只负责把「亮/暗两张 + 遮罩」转成 CSS 变量，具体按哪个主题取图交给 CSS：
// `[data-theme="dark"]` 换一张 url 即可，比在 JS 里监听主题切换再重算可靠。
const wallpaper = computed(() => state.site.wallpaper || null);
const wallpaperUrl = computed(() => {
  const wp = wallpaper.value;
  if (!wp || !wp.enabled) return "";
  return wp.light || wp.dark || "";
});
const coverStyle = computed(() => {
  const wp = wallpaper.value;
  if (!wp || !wp.enabled || !wallpaperUrl.value) return {};
  const o = veilOpacity.value;
  // v5.10.0：卷首改「左深右浅」不对称遮罩 —— 超大标题压在暗侧、壁纸在右侧透出。
  // o 仍参与每一段计算，后台「遮罩浓度」滑块必须继续有效，不能写死常量。
  const deep = Math.min(0.92, o * 2.4).toFixed(3);
  const mid = (o * 0.9).toFixed(3);
  const tail = (o * 0.28).toFixed(3);
  const veil = `linear-gradient(90deg, rgba(0,0,0,${deep}) 0%, rgba(0,0,0,${mid}) 45%, rgba(0,0,0,${tail}) 100%)`;
  // 用 JSON.stringify 生成 url() 里的引号转义：壁纸 URL 来自 Setting，
  // 即便后端已限定本站 uploads，也不该在模板绑定里裸拼进 CSS 声明。
  const light = wp.light ? `url(${JSON.stringify(wp.light)})` : "none";
  const dark = wp.dark ? `url(${JSON.stringify(wp.dark)})` : light;
  return {
    "--wall-veil": veil,
    "--wall-light": light,
    "--wall-dark": dark,
  };
});

// v4.6.0：顶栏浮到壁纸上后，它不在 .home-cover 的 background-image 里，
// 拿不到那层遮罩 → 白字可能压在亮色壁纸上读不清。补一条顶部渐变，取遮罩的七成。
// 🔑 **这条变量必须挂 :root，不能放进 coverStyle**：.site-header 与 .home-cover
// 是兄弟节点，CSS 自定义属性只向下继承，写在 .home-cover 的 inline style 上
// 永远传不到 header —— 那样 header 只会拿到 fallback 常量，遮罩滑块就联动不了。
const veilOpacity = computed(() => {
  const wp = wallpaper.value;
  if (!wp || !wp.enabled || !wallpaperUrl.value) return 0;
  return Math.min(0.8, Math.max(0, Number(wp.overlay) || 0));
});
const veilTop = computed(() => {
  if (!veilOpacity.value) return "";
  // ⚠️ 有下限 0.28：顶栏白字压在**亮色**壁纸上时，只靠遮罩滑块会糊掉
  // （实测遮罩 0.15 时导航项几乎看不清）。顶栏可读性优先，不跟着滑块一路降到 0。
  const top = Math.max(0.28, veilOpacity.value * 0.7).toFixed(3);
  return `linear-gradient(rgba(0,0,0,${top}), rgba(0,0,0,0))`;
});
function _applyVeilTop(v) {
  const el = document.documentElement;
  if (!el) return;
  if (v) el.style.setProperty("--wall-veil-top", v);
  else el.style.removeProperty("--wall-veil-top");
}
watch(veilTop, _applyVeilTop, { immediate: true });

// ---------- v4.6.0 顶栏：浮在壁上 → 滚过首屏变实心固定条 ----------
// 顶栏的位置样式由 CSS `:root:has(.home-cover.has-wall)` 决定，JS 只负责一个
// 「滚过去了没」的开关。用 IntersectionObserver 而不是 scroll 事件 ——
// 后者每帧回调，而这个 100svh 元素整页生命周期里进出视口最多两次。
const coverRef = ref(null);
let _coverIO = null;
function _setHeaderSolid(on) {
  const hd = document.querySelector(".site-header");
  if (hd) hd.classList.toggle("is-solid", !!on);
}
onMounted(() => {
  _setHeaderSolid(false);
  if (!("IntersectionObserver" in window) || !coverRef.value) return;
  _coverIO = new IntersectionObserver((entries) => {
    _setHeaderSolid(!entries[0].isIntersecting);
  }, { threshold: 0 });
  _coverIO.observe(coverRef.value);
});
// v5.8.0：分卷区「揭幕」。默认状态完全可见（不依赖 JS），IO 命中后只追加
// 一次性 class 触发一段 reveal 动画 —— 即使 IO 不可用 / JS 出错，纸白区也
// 不会白屏。reduced-motion 与 data-motion=off 由 CSS 关掉整段动画。
// 🔴 不能用 onMounted 直接取 lightRef：theme_bundle 来自 /api/site 异步回填，
// 子组件挂载时 isChapter 多半还是 false、v-if 的 section 尚未渲染，ref 为 null，
// IO 会直接 return 且再不重试。改 watch template ref + flush:'post'，等真实
// DOM 出现（含主题包晚到、路由复用组件）再观察；卸载时一并断开。
const lightRef = ref(null);
const lightRevealed = ref(false);
let _lightIO = null;
watch(lightRef, (el) => {
  if (_lightIO) { _lightIO.disconnect(); _lightIO = null; }
  if (!el || !("IntersectionObserver" in window)) return;
  _lightIO = new IntersectionObserver((entries) => {
    if (entries.some((en) => en.isIntersecting)) {
      lightRevealed.value = true;
      _lightIO.disconnect();
      _lightIO = null;
    }
  }, { rootMargin: "0px 0px -12% 0px", threshold: 0.08 });
  _lightIO.observe(el);
}, { flush: "post" });
onBeforeUnmount(() => {
  if (_lightIO) { _lightIO.disconnect(); _lightIO = null; }
  if (_coverIO) { _coverIO.disconnect(); _coverIO = null; }
  _setHeaderSolid(false);
  _applyVeilTop("");   // 别把首页专用的渐变留在 :root 上污染其他页面
});
function fmtNum(n) {
  n = Number(n) || 0;
  if (n >= 10000) return (n / 10000).toFixed(1) + "w";
  if (n >= 1000) return (n / 1000).toFixed(1) + "k";
  return String(n);
}
const totalPages = ref(1);
const total = ref(0);
const PAGE_SIZE = 8;

// v5.5.0：主题包展示层。所有字段都带兜底 —— 包损坏 / 未激活时 isChapter=false，
// 首页仍按经典结构渲染，不会因为一个坏 JSON 白屏。
const bundle = computed(() => state.site.theme_bundle || null);
const isChapter = computed(() => !!(bundle.value && bundle.value.layout
  && bundle.value.layout.mode === "chapter"));
// v7.1.0 梦屿（dream）：布局判定与主题包同源，缺字段一律回落经典，不白屏。
const isDream = computed(() => !!(bundle.value && bundle.value.layout
  && bundle.value.layout.mode === "dream"));
const zhLabels = computed(() => (bundle.value && bundle.value.labels) || {});
// v5.6.0 P2：分卷不再硬砍前 4 类 —— 分类有多少就显示多少，列数交给
// .zh-cat-grid 的 auto-fit 自适应（窄屏仍由既有 820/520 断点收成 2/1 列）。
// 站主在后台新增分类时，首页分卷区无需改代码即可跟着长。
const chapterCategories = computed(() => state.site.categories || []);

// ---------- v7.1.0 梦屿：横幅 / 名片 / 分类，全部复用 /api/site 已有数据 ----------
// 不发额外请求：分类/标签计数/文章总数都在 state.site 里（stats.posts 与当前
// 分页 total 取其一），社交图标沿用首屏已有的 socials。
const dreamCats = computed(() => state.site.categories || []);
const dreamTags = computed(() => state.site.tags || []);
const dreamStats = computed(() => {
  const st = state.site.stats || {};
  const posts = st.posts != null ? Number(st.posts) : Number(total.value || 0);
  return {
    posts: Number.isFinite(posts) ? posts : 0,
    cats: dreamCats.value.length,
    tags: dreamTags.value.length,
  };
});
// 站内没有头像字段：取站名首字做渐变圆徽（纯文本节点，天然转义，不拉外图）
const dreamAvatar = computed(() => {
  const n = String(state.site.site_name || state.site.site_title || "梦").trim();
  return n ? n.charAt(0).toUpperCase() : "梦";
});
// 横幅图源优先级：后台已启用壁纸 → 亮/暗两张壁纸；否则用站内原创插画。
// 仍写 --dream-banner-light/dark 两变量，由 [data-theme="dark"] 选图（与既有壁纸
// 机制同款理念），切主题无需重算样式。
const dreamBannerStyle = computed(() => {
  const fallback = `url(${JSON.stringify(dreamBannerImg)})`;
  const wp = wallpaper.value;
  if (!wp || !wp.enabled || !wallpaperUrl.value) {
    return { "--dream-banner-light": fallback, "--dream-banner-dark": fallback };
  }
  const light = wp.light ? `url(${JSON.stringify(wp.light)})` : fallback;
  const dark = wp.dark ? `url(${JSON.stringify(wp.dark)})` : light;
  return { "--dream-banner-light": light, "--dream-banner-dark": dark };
});

const pages = computed(() => {
  const list = [];
  const total = totalPages.value;
  const cur = page.value;
  if (total <= 7) { for (let i = 1; i <= total; i++) list.push(i); }
  else {
    list.push(1);
    if (cur > 4) list.push("…");
    for (let i = Math.max(2, cur - 1); i <= Math.min(total - 1, cur + 1); i++) list.push(i);
    if (cur < total - 3) list.push("…");
    list.push(total);
  }
  return list;
});

async function load() {
  page.value = parseInt(route.query.page || "1", 10) || 1;
  loading.value = true;
  try {
    const data = await apiGet("/api/posts", { page: page.value, page_size: PAGE_SIZE, lang: state.contentLang });
    items.value = data.items || [];
    totalPages.value = data.total_pages || 1;
    total.value = data.total || items.value.length;
  } catch (e) { items.value = []; totalPages.value = 1; }
  finally { loading.value = false; }
}

onMounted(load);
watch(() => route.query.page, load);
watch(() => state.contentLang, load);   // v3.21.0 内容多语言：随内容语言刷新列表
</script>
