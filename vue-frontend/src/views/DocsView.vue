<template>
  <div ref="shellEl" class="docs-shell" :class="{ 'is-drawer-open': drawerOpen }">
    <!-- 窄屏顶栏：目录入口 + 当前页标题 + 搜索 -->
    <div class="docs-topbar">
      <button
        ref="menuBtn"
        type="button"
        class="docs-icon-btn"
        aria-label="打开文档目录"
        :aria-expanded="drawerOpen ? 'true' : 'false'"
        aria-controls="docs-nav"
        @click="openDrawer"
      >
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
          <line x1="4" y1="7" x2="20" y2="7" /><line x1="4" y1="12" x2="20" y2="12" /><line x1="4" y1="17" x2="20" y2="17" />
        </svg>
      </button>
      <div class="docs-topbar-title">
        <span class="docs-topbar-kicker">{{ currentEyebrow }}</span>
        <strong>{{ currentTitle }}</strong>
      </div>
      <button type="button" class="docs-icon-btn" aria-label="搜索文档" @click="openSearchFromTopbar">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
          <circle cx="11" cy="11" r="7" /><line x1="20" y1="20" x2="16.65" y2="16.65" />
        </svg>
      </button>
    </div>

    <div v-if="drawerOpen" class="docs-scrim" aria-hidden="true" @click="closeDrawer"></div>

    <!-- 左侧：目录 / 搜索 -->
    <aside id="docs-nav" class="docs-side" aria-label="文档目录">
      <div class="docs-side-inner">
        <div class="docs-brand">
          <div class="docs-brand-main">
            <span class="docs-brand-mark" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="8 6 2 12 8 18" /><polyline points="16 6 22 12 16 18" /><line x1="14" y1="4" x2="10" y2="20" />
              </svg>
            </span>
            <div class="docs-brand-text">
              <strong>API 文档</strong>
              <span>llhhy-blog</span>
            </div>
          </div>
          <span v-if="versionLabel" class="docs-ver" :title="'当前运行版本 ' + versionLabel">{{ versionLabel }}</span>
        </div>
        <button ref="sideClose" type="button" class="docs-side-close" aria-label="关闭目录" @click="closeDrawer">✕</button>

        <div class="docs-search">
          <svg class="docs-search-icon" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
            <circle cx="11" cy="11" r="7" /><line x1="20" y1="20" x2="16.65" y2="16.65" />
          </svg>
          <input
            ref="searchInput"
            v-model="searchQuery"
            type="search"
            class="docs-search-input"
            placeholder="搜索接口、路径或说明"
            aria-label="搜索接口文档"
            autocomplete="off"
            spellcheck="false"
            @keydown="onSearchKeydown"
          />
          <kbd v-if="!searchQuery" class="docs-kbd" aria-hidden="true">{{ shortcutLabel }}</kbd>
          <button v-else type="button" class="docs-search-clear" aria-label="清空搜索" @click="clearSearch">✕</button>
        </div>

        <!-- 搜索结果 -->
        <nav v-if="searchActive" ref="resultsEl" class="docs-nav" aria-label="搜索结果">
          <p class="docs-results-meta">
            <template v-if="searchResults.length">
              找到 <strong>{{ matchTotal }}</strong> 个结果<template v-if="searchTruncated">（显示前 {{ searchResults.length }} 条）</template>
            </template>
            <template v-else>没有匹配「{{ searchQuery.trim() }}」的条目</template>
          </p>
          <button
            v-for="(item, idx) in searchResults"
            :key="item.id"
            type="button"
            class="docs-result"
            :class="{ active: idx === activeIndex, 'is-current': item.id === currentId }"
            @click="selectSearch(item)"
            @mouseenter="activeIndex = idx"
          >
            <span v-if="item.methods && item.methods.length" class="docs-methods">
              <span v-for="mth in item.methods" :key="mth" class="m-badge m-badge--sm" :class="methodClass(mth)">{{ mth }}</span>
            </span>
            <span v-else class="docs-result-kind">{{ item.type === "guide" ? "指南" : "概览" }}</span>
            <span class="docs-result-main">
              <span class="docs-result-title">{{ item.title }}</span>
              <span v-if="item.path" class="docs-result-sub">{{ item.path }}</span>
              <span v-else class="docs-result-sub">{{ item.subtitle }}</span>
            </span>
          </button>
          <p v-if="searchActive && !searchResults.length" class="docs-results-hint">
            试试接口路径片段（如 <code>mobile</code>）、方法名（<code>POST</code>）或中文关键词。
          </p>
        </nav>

        <!-- 常规目录 -->
        <nav v-else class="docs-nav" aria-label="文档章节">
          <div class="docs-group">
            <div class="docs-group-label">指南</div>
            <button
              v-for="g in guides"
              :key="g.id"
              type="button"
              class="docs-link docs-link--plain"
              :class="{ active: currentId === g.id }"
              :aria-current="currentId === g.id ? 'page' : undefined"
              @click="go(g.id)"
            >
              <span class="docs-link-main">
                <span class="docs-link-text">{{ g.title }}</span>
              </span>
            </button>
          </div>

          <div class="docs-group">
            <div class="docs-group-label docs-group-label--row">
              <span>API 参考</span>
              <span class="docs-group-total">{{ endpointTotal }}</span>
            </div>
            <div
              v-for="mod in modules"
              :key="mod.id"
              class="docs-module"
              :class="{ 'is-active-mod': activeModuleId === mod.id }"
            >
              <button
                type="button"
                class="docs-module-head"
                :aria-expanded="openModules[mod.id] ? 'true' : 'false'"
                :aria-controls="'docs-mod-' + mod.id"
                @click="toggleModule(mod.id)"
              >
                <svg class="docs-chev" :class="{ open: !!openModules[mod.id] }" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <polyline points="9 6 15 12 9 18" />
                </svg>
                <span class="docs-module-title">{{ mod.title }}</span>
                <span class="docs-module-count">{{ mod.count }}</span>
              </button>
              <div v-show="openModules[mod.id]" :id="'docs-mod-' + mod.id" class="docs-module-body">
                <button
                  type="button"
                  class="docs-link docs-link--plain docs-link--overview"
                  :class="{ active: currentId === mod.id }"
                  :aria-current="currentId === mod.id ? 'page' : undefined"
                  @click="go(mod.id)"
                >
                  <span class="docs-link-main">
                    <span class="docs-link-text">模块概览</span>
                  </span>
                </button>
                <button
                  v-for="ep in mod.endpoints"
                  :key="ep.id"
                  type="button"
                  class="docs-link docs-link--ep"
                  :class="{ active: currentId === ep.id }"
                  :aria-current="currentId === ep.id ? 'page' : undefined"
                  :title="ep.methods.join(' / ') + ' ' + ep.path"
                  @click="go(ep.id)"
                >
                  <span class="docs-methods">
                    <span v-for="mth in ep.methods" :key="mth" class="m-badge m-badge--sm" :class="methodClass(mth)">{{ mth }}</span>
                  </span>
                  <span class="docs-link-main">
                    <span class="docs-link-text">{{ ep.title }}</span>
                    <code class="docs-link-path">{{ ep.path }}</code>
                  </span>
                </button>
              </div>
            </div>
          </div>
        </nav>

        <div class="docs-side-foot">
          <div class="docs-side-sync">
            <span class="docs-sync-dot" aria-hidden="true"></span>
            <span>与运行时路由同源</span>
            <span v-if="autoAdded" class="docs-auto-chip">自动收录 {{ autoAdded }} 条</span>
          </div>
          <div class="docs-side-meta">
            <template v-if="versionLabel">{{ versionLabel }} · </template>{{ endpointTotal }} 个接口<template v-if="updatedAt"> · {{ updatedAt }} 更新</template>
          </div>
        </div>
      </div>
    </aside>

    <!-- 中间：正文 -->
    <div class="docs-main">
      <div class="docs-main-inner">
        <p v-if="loadState === 'loading'" class="docs-state">正在加载接口文档…</p>

        <div v-else-if="loadState === 'error'" class="docs-state docs-state--error" role="alert">
          <strong>文档暂时无法加载</strong>
          <span>{{ loadError || "后端 /api/docs 未返回内容。" }}</span>
          <button type="button" class="docs-retry" @click="loadSpec">重新加载</button>
        </div>

        <div v-else-if="!currentPage" class="docs-state">
          <strong>没有可展示的文档页面</strong>
        </div>

        <article v-else ref="articleEl" class="docs-article">
          <!-- 指南页 -->
          <template v-if="currentPage.kind === 'guide'">
            <header class="doc-head">
              <p class="doc-eyebrow">指南</p>
              <h1 class="doc-title">{{ currentPage.guide.title }}</h1>
            </header>
            <div ref="proseEl" class="doc-prose" v-html="currentPage.guide.html"></div>
          </template>

          <!-- 模块概览 -->
          <template v-else-if="currentPage.kind === 'module'">
            <header class="doc-head">
              <p class="doc-eyebrow">
                <span>API 参考</span><span class="doc-crumb-sep">/</span><span>{{ currentPage.mod.tag || "模块" }}</span>
              </p>
              <h1 class="doc-title">{{ currentPage.mod.title }}</h1>
              <p class="doc-lede">
                共 <strong>{{ currentPage.mod.count }}</strong> 个接口<template v-if="currentPage.mod.tag">，路径前缀 <code>{{ currentPage.mod.tag }}</code></template>。
              </p>
            </header>
            <div v-if="currentPage.mod.overview_html" ref="proseEl" class="doc-prose doc-prose--overview" v-html="currentPage.mod.overview_html"></div>
            <h2 id="sec-endpoints" class="doc-subhead">本模块接口</h2>
            <div class="docs-ep-grid">
              <button
                v-for="ep in currentPage.mod.endpoints"
                :key="ep.id"
                type="button"
                class="docs-ep-card"
                @click="go(ep.id)"
              >
                <span class="docs-ep-card-top">
                  <span class="docs-methods">
                    <span v-for="mth in ep.methods" :key="mth" class="m-badge" :class="methodClass(mth)">{{ mth }}</span>
                  </span>
                  <span v-if="ep.auto" class="docs-auto-chip">自动收录</span>
                </span>
                <strong class="docs-ep-card-title">{{ ep.title }}</strong>
                <code class="docs-ep-card-path">{{ ep.path }}</code>
              </button>
            </div>
          </template>

          <!-- 接口详情 -->
          <template v-else>
            <header class="doc-head doc-head--ep">
              <p class="doc-eyebrow">
                <span>API 参考</span><span class="doc-crumb-sep">/</span>
                <button type="button" class="doc-eyebrow-link" @click="go(currentPage.mod.id)">{{ currentPage.mod.title }}</button>
              </p>
              <h1 class="doc-title">{{ currentPage.ep.title }}</h1>
              <div class="ep-line">
                <span class="docs-methods">
                  <span v-for="mth in currentPage.ep.methods" :key="mth" class="m-badge" :class="methodClass(mth)">{{ mth }}</span>
                </span>
                <code class="ep-path">{{ currentPage.ep.path }}</code>
                <button type="button" class="ep-copy" :class="{ done: copyState === 'ok' }" :aria-label="'复制接口路径 ' + currentPage.ep.path" @click="copyEndpoint(currentPage.ep)">
                  {{ copyState === "ok" ? "已复制" : copyState === "fail" ? "复制失败" : "复制" }}
                </button>
              </div>
              <div class="ep-meta">
                <span class="auth-chip" :class="'auth-' + currentPage.ep.auth.level">{{ currentPage.ep.auth.label }}</span>
                <span v-if="currentPage.ep.auth.detail_html" class="auth-detail" v-html="currentPage.ep.auth.detail_html"></span>
                <span v-if="currentPage.ep.auto" class="docs-auto-chip">运行时自动收录</span>
              </div>
            </header>

            <p v-if="currentPage.ep.auto" class="ep-auto-note">
              该接口已注册到当前运行的服务，但尚未在 API.md 中补充正式条目；以下说明由路由与函数文档自动生成。
            </p>

            <section
              v-for="f in endpointFields"
              :key="f.anchor"
              :id="f.anchor"
              class="ep-block"
              :class="'ep-block--' + f.kind"
            >
              <h2 class="ep-block-title">{{ f.heading }}</h2>
              <div class="ep-block-body doc-prose" v-html="f.html"></div>
            </section>

            <section v-if="currentPage.ep.footer_html" id="sec-footer" class="ep-block ep-block--footer">
              <h2 class="ep-block-title">补充信息</h2>
              <div class="ep-block-body doc-prose" v-html="currentPage.ep.footer_html"></div>
            </section>
          </template>

          <!-- 上一页 / 下一页 -->
          <nav v-if="prevPage || nextPage" class="docs-pager" aria-label="文档翻页">
            <button v-if="prevPage" type="button" class="docs-pager-link docs-pager-link--prev" @click="go(prevPage.id)">
              <span class="docs-pager-dir">← 上一页</span>
              <span class="docs-pager-title">{{ prevPage.title }}</span>
            </button>
            <span v-else class="docs-pager-spacer" aria-hidden="true"></span>
            <button v-if="nextPage" type="button" class="docs-pager-link docs-pager-link--next" @click="go(nextPage.id)">
              <span class="docs-pager-dir">下一页 →</span>
              <span class="docs-pager-title">{{ nextPage.title }}</span>
            </button>
          </nav>
        </article>
      </div>
    </div>

    <!-- 右侧：本页目录 -->
    <aside v-if="outlineItems.length" class="docs-outline" aria-label="本页目录">
      <div class="docs-outline-inner">
        <div class="docs-outline-title">本页目录</div>
        <nav class="docs-outline-nav">
          <a
            v-for="o in outlineItems"
            :key="o.id"
            :href="'#' + o.id"
            class="docs-outline-link"
            :class="{ active: activeOutline === o.id, 'is-sub': o.level === 3 }"
            @click.prevent="scrollToAnchor(o.id)"
          >{{ o.label }}</a>
        </nav>
      </div>
    </aside>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { copyText } from "../lib/clipboard.js";
// highlight.js 走本地打包（CSP 禁止远程脚本/样式）；仅注册文档实际用到的语言。
import hljs from "highlight.js/lib/core";
import "highlight.js/styles/github-dark.css";
import lBash from "highlight.js/lib/languages/bash";
import lJson from "highlight.js/lib/languages/json";
import lPython from "highlight.js/lib/languages/python";
import lJs from "highlight.js/lib/languages/javascript";
import lPlain from "highlight.js/lib/languages/plaintext";
hljs.registerLanguage("bash", lBash);
hljs.registerLanguage("shell", lBash);
hljs.registerLanguage("json", lJson);
hljs.registerLanguage("python", lPython);
hljs.registerLanguage("js", lJs);
hljs.registerLanguage("javascript", lJs);
// 无语言标注的围栏（目录树等）显式标 plaintext，避免 highlight.js 自动探测误上色。
hljs.registerLanguage("plaintext", lPlain);
hljs.registerLanguage("text", lPlain);
window.hljs = hljs;

const route = useRoute();
const router = useRouter();

/* ---------------------------------------------------------------- 文档数据 */
const spec = shallowRef(null);
const loadState = ref("loading");
const loadError = ref("");

async function loadSpec() {
  loadState.value = "loading";
  loadError.value = "";
  try {
    const r = await fetch("/api/docs", {
      headers: { Accept: "application/json" },
      credentials: "same-origin",
      cache: "no-store",
    });
    const ct = r.headers.get("content-type") || "";
    if (!ct.includes("application/json")) throw new Error("文档接口返回异常（非 JSON 响应）");
    const data = await r.json();
    if (!data || data.available === false || !Array.isArray(data.modules)) {
      throw new Error((data && data.reason) || "文档内容不可用");
    }
    spec.value = data;
    loadState.value = "ok";
  } catch (err) {
    loadState.value = "error";
    loadError.value = (err && err.message) || "加载失败";
  }
}

const guides = computed(() => (spec.value && spec.value.guides) || []);
const modules = computed(() => (spec.value && spec.value.modules) || []);
const endpointTotal = computed(() => (spec.value && spec.value.counts && spec.value.counts.endpoints) || 0);
const autoAdded = computed(() => (spec.value && spec.value.counts && spec.value.counts.auto_added) || 0);
const updatedAt = computed(() => (spec.value && spec.value.updated_at) || "");
const versionLabel = computed(() => {
  const v = spec.value && spec.value.version ? String(spec.value.version) : "";
  return v ? "v" + v.replace(/^v/i, "") : "";
});

// 页面索引：指南 / 模块概览 / 接口详情共用一套 id 空间（后端保证唯一）
const pageIndex = computed(() => {
  const map = new Map();
  const data = spec.value;
  if (!data) return map;
  for (const g of data.guides || []) map.set(g.id, { kind: "guide", id: g.id, guide: g });
  for (const m of data.modules || []) {
    map.set(m.id, { kind: "module", id: m.id, mod: m });
    for (const ep of m.endpoints || []) map.set(ep.id, { kind: "endpoint", id: ep.id, ep, mod: m });
  }
  return map;
});

const defaultPageId = computed(() => {
  const data = spec.value;
  if (!data) return "";
  if (data.guides && data.guides.length) return data.guides[0].id;
  if (data.modules && data.modules.length) return data.modules[0].id;
  return "";
});

const currentId = computed(() => {
  const raw = route.query.p;
  const wanted = typeof raw === "string" ? raw : "";
  if (wanted && pageIndex.value.has(wanted)) return wanted;
  return defaultPageId.value;
});
const currentPage = computed(() => pageIndex.value.get(currentId.value) || null);

const currentTitle = computed(() => {
  const p = currentPage.value;
  if (!p) return "API 文档";
  if (p.kind === "guide") return p.guide.title;
  if (p.kind === "module") return p.mod.title;
  return p.ep.title;
});
const currentEyebrow = computed(() => {
  const p = currentPage.value;
  if (!p) return "API 文档";
  if (p.kind === "guide") return "指南";
  if (p.kind === "module") return "API 参考" + (p.mod.tag ? " · " + p.mod.tag : "");
  return "API 参考 · " + p.mod.title;
});
const activeModuleId = computed(() => {
  const p = currentPage.value;
  if (!p || p.kind === "guide") return "";
  return p.mod ? p.mod.id : p.id;
});

// 线性页面序列：翻页按「指南 → 各模块概览与接口」顺序前进
const flatPages = computed(() => {
  const data = spec.value;
  if (!data) return [];
  const arr = [];
  for (const g of data.guides || []) arr.push({ id: g.id, title: g.title });
  for (const m of data.modules || []) {
    arr.push({ id: m.id, title: m.title + " 概览" });
    for (const ep of m.endpoints || []) arr.push({ id: ep.id, title: ep.title });
  }
  return arr;
});
const currentFlatIndex = computed(() => flatPages.value.findIndex((p) => p.id === currentId.value));
const prevPage = computed(() => (currentFlatIndex.value > 0 ? flatPages.value[currentFlatIndex.value - 1] : null));
const nextPage = computed(() => {
  const i = currentFlatIndex.value;
  return i >= 0 && i < flatPages.value.length - 1 ? flatPages.value[i + 1] : null;
});

/* ---------------------------------------------------------------- 侧栏折叠 */
const openModules = reactive({});
function toggleModule(id) {
  openModules[id] = !openModules[id];
}

/* ---------------------------------------------------------------- 搜索 */
const searchInput = ref(null);
const resultsEl = ref(null);
const searchQuery = ref("");
const activeIndex = ref(0);
const searchActive = computed(() => searchQuery.value.trim().length > 0);
const shortcutLabel = (() => {
  if (typeof navigator === "undefined") return "Ctrl K";
  const p = navigator.platform || navigator.userAgent || "";
  return /Mac|iPhone|iPad|iPod/i.test(p) ? "⌘K" : "Ctrl K";
})();

function stripHtml(html) {
  return String(html || "")
    .replace(/<[^>]*>/g, " ")
    .replace(/&[a-zA-Z#0-9]+;/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

// 只在首次搜索时构建一次检索语料（标题 / 方法 / 路径 / 模块 / 正文纯文本）
const searchIndex = computed(() => {
  const data = spec.value;
  if (!data) return [];
  const items = [];
  for (const g of data.guides || []) {
    items.push({
      id: g.id,
      type: "guide",
      title: g.title,
      subtitle: "指南",
      hay: (g.title + " " + stripHtml(g.html)).toLowerCase(),
    });
  }
  for (const m of data.modules || []) {
    items.push({
      id: m.id,
      type: "module",
      title: m.title,
      subtitle: "模块概览",
      path: m.tag || "",
      hay: (m.title + " " + m.tag + " " + stripHtml(m.overview_html)).toLowerCase(),
    });
    for (const ep of m.endpoints || []) {
      const body = stripHtml((ep.fields || []).map((f) => f.html).join(" ") + " " + (ep.footer_html || ""));
      items.push({
        id: ep.id,
        type: "endpoint",
        title: ep.title,
        methods: ep.methods || [],
        path: ep.path,
        moduleTitle: m.title,
        hay: (ep.title + " " + (ep.methods || []).join(" ") + " " + ep.path + " " + m.title + " " + ep.auth.label + " " + body).toLowerCase(),
      });
    }
  }
  return items;
});

const searchScored = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  if (!q) return { items: [], total: 0 };
  const tokens = q.split(/\s+/).filter(Boolean);
  const scored = [];
  for (const item of searchIndex.value) {
    if (!tokens.every((t) => item.hay.includes(t))) continue;
    const title = item.title.toLowerCase();
    const path = (item.path || "").toLowerCase();
    let score = 0;
    for (const t of tokens) {
      if (title.includes(t)) score += 4;
      if (title.startsWith(t)) score += 2;
      if (path.includes(t)) score += 3;
    }
    scored.push({ score, item });
  }
  scored.sort((a, b) => b.score - a.score);
  return { items: scored.slice(0, 80).map((x) => x.item), total: scored.length };
});
const searchResults = computed(() => searchScored.value.items);
const matchTotal = computed(() => searchScored.value.total);
const searchTruncated = computed(() => matchTotal.value > searchResults.value.length);

watch(searchQuery, () => {
  activeIndex.value = 0;
});
watch(activeIndex, async (idx) => {
  await nextTick();
  const root = resultsEl.value;
  if (!root) return;
  const el = root.querySelectorAll(".docs-result")[idx];
  if (el && el.scrollIntoView) el.scrollIntoView({ block: "nearest" });
});

function clearSearch() {
  searchQuery.value = "";
  nextTick(() => {
    const el = searchInput.value;
    if (el) el.focus();
  });
}

function selectSearch(item) {
  if (!item) return;
  searchQuery.value = "";
  go(item.id);
}

function onSearchKeydown(e) {
  if (e.key === "ArrowDown") {
    e.preventDefault();
    if (searchResults.value.length) activeIndex.value = Math.min(activeIndex.value + 1, searchResults.value.length - 1);
  } else if (e.key === "ArrowUp") {
    e.preventDefault();
    activeIndex.value = Math.max(activeIndex.value - 1, 0);
  } else if (e.key === "Enter") {
    const item = searchResults.value[activeIndex.value];
    if (item) {
      e.preventDefault();
      selectSearch(item);
    }
  } else if (e.key === "Escape") {
    e.preventDefault();
    if (searchQuery.value) searchQuery.value = "";
    else if (searchInput.value) searchInput.value.blur();
  }
}

/* ---------------------------------------------------------------- 窄屏抽屉 */
const drawerOpen = ref(false);
const menuBtn = ref(null);
const sideClose = ref(null);
const NARROW_QUERY = "(max-width: 900px)";
let savedBodyOverflow = "";

function isNarrow() {
  return typeof window !== "undefined" && window.matchMedia && window.matchMedia(NARROW_QUERY).matches;
}

function lockBody(on) {
  if (on) {
    if (!savedBodyOverflow) {
      savedBodyOverflow = document.body.style.overflow || " ";
      document.body.style.overflow = "hidden";
    }
  } else {
    document.body.style.overflow = savedBodyOverflow === " " ? "" : savedBodyOverflow;
    savedBodyOverflow = "";
  }
}

function openDrawer() {
  drawerOpen.value = true;
  lockBody(true);
  nextTick(() => {
    if (sideClose.value) sideClose.value.focus();
  });
}

function closeDrawer() {
  if (!drawerOpen.value) return;
  drawerOpen.value = false;
  lockBody(false);
  if (isNarrow()) {
    nextTick(() => {
      if (menuBtn.value) menuBtn.value.focus();
    });
  }
}

function focusSearch() {
  if (isNarrow() && !drawerOpen.value) {
    drawerOpen.value = true;
    lockBody(true);
  }
  nextTick(() => {
    const el = searchInput.value;
    if (el) {
      el.focus();
      if (typeof el.select === "function") el.select();
    }
  });
}

function openSearchFromTopbar() {
  focusSearch();
}

/* ---------------------------------------------------------------- 路由切换 */
const shellEl = ref(null);
const articleEl = ref(null);
const proseEl = ref(null);

function go(id) {
  if (!id) return;
  if (id !== currentId.value) {
    const query = { ...route.query };
    if (id === defaultPageId.value) delete query.p;
    else query.p = id;
    router.replace({ query });
  }
  closeDrawer();
}

function scrollShellTop() {
  const el = shellEl.value;
  if (!el) return;
  const y = el.getBoundingClientRect().top + window.pageYOffset - 72;
  window.scrollTo({ top: Math.max(0, y), behavior: "auto" });
}

// URL 里带了不存在的 ?p= → 回到默认页，保持地址与内容一致
watch([spec, () => route.query.p], ([data, p]) => {
  if (!data) return;
  if (typeof p === "string" && p && !pageIndex.value.has(p)) {
    const query = { ...route.query };
    delete query.p;
    router.replace({ query });
  }
});

/* ---------------------------------------------------------------- 正文装饰 */
const domOutline = ref([]);
const activeOutline = ref("");
const copyState = ref("");
let copyTimer = null;
let outlineSeq = 0;

const endpointFields = computed(() => {
  const page = currentPage.value;
  if (!page || page.kind !== "endpoint") return [];
  let otherIdx = 0;
  return (page.ep.fields || []).map((f) => {
    let heading = f.label;
    let anchor = "sec-extra-" + otherIdx++;
    if (f.kind === "desc") {
      heading = "说明";
      anchor = "sec-desc";
    } else if (f.kind === "request") {
      heading = "请求";
      anchor = "sec-request";
    } else if (f.kind === "success") {
      heading = "成功响应";
      anchor = "sec-success";
    } else if (f.kind === "fail") {
      heading = "错误响应";
      anchor = "sec-fail";
    }
    return { ...f, heading, anchor };
  });
});

const outlineItems = computed(() => {
  const page = currentPage.value;
  if (!page) return [];
  if (page.kind === "endpoint") {
    const items = endpointFields.value.map((f) => ({ id: f.anchor, label: f.heading, level: 2 }));
    if (page.ep.footer_html) items.push({ id: "sec-footer", label: "补充信息", level: 2 });
    return items;
  }
  if (page.kind === "module") {
    return [...domOutline.value, { id: "sec-endpoints", label: "本模块接口", level: 2 }];
  }
  return domOutline.value;
});

function collectDomOutline() {
  const root = proseEl.value;
  if (!root) {
    domOutline.value = [];
    return;
  }
  const heads = Array.from(root.querySelectorAll("h2, h3"));
  outlineSeq = 0;
  domOutline.value = heads.map((h) => {
    const id = "doc-h-" + (++outlineSeq);
    h.id = id;
    return { id, label: (h.textContent || "").trim(), level: h.tagName === "H2" ? 2 : 3 };
  });
}

// 把 <pre> 包装成「语言标签 + 复制按钮」代码块并调用 highlight.js 高亮。
// 必须在当前页内容注入 DOM 之后调用（切页时 v-html 会重建节点）。
function decorateCodeBlocks() {
  const root = articleEl.value;
  if (!root) return;
  root.querySelectorAll("pre").forEach((pre) => {
    if (pre.parentElement && pre.parentElement.classList.contains("code-block")) return;
    const code = pre.querySelector("code");
    let lang = "text";
    const cls = (code && code.className) || "";
    const m = cls.match(/language-([\w-]+)/);
    if (m) lang = m[1];
    else if (code) code.classList.add("language-plaintext");
    if (lang === "text" || lang === "plaintext") {
      lang = "text";
      if (code) code.classList.add("language-plaintext");
    }
    if (window.hljs && code) {
      try {
        window.hljs.highlightElement(code);
      } catch (e) { /* 高亮失败不影响阅读 */ }
    }
    const wrap = document.createElement("div");
    wrap.className = "code-block";
    const bar = document.createElement("div");
    bar.className = "code-block__bar";
    const langEl = document.createElement("span");
    langEl.className = "code-block__lang";
    langEl.textContent = lang;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "code-block__copy";
    btn.textContent = "复制";
    btn.addEventListener("click", () => {
      const text = (pre.querySelector("code") || pre).innerText;
      copyText(text).then((ok) => {
        btn.textContent = ok ? "已复制" : "已弹窗，请手动复制";
        setTimeout(() => { btn.textContent = "复制"; }, 1800);
      });
    });
    bar.appendChild(langEl);
    bar.appendChild(btn);
    pre.parentNode.insertBefore(wrap, pre);
    wrap.appendChild(bar);
    wrap.appendChild(pre);
  });
}

function revealActiveNav() {
  const scroller = document.querySelector(".docs-side-inner");
  if (!scroller) return;
  const active = scroller.querySelector(".docs-link.active");
  if (!active) return;
  const sr = scroller.getBoundingClientRect();
  const ar = active.getBoundingClientRect();
  if (ar.top < sr.top + 12) scroller.scrollTop -= (sr.top + 12 - ar.top);
  else if (ar.bottom > sr.bottom - 12) scroller.scrollTop += (ar.bottom - (sr.bottom - 12));
}

function syncActiveOutline() {
  const items = outlineItems.value;
  if (!items.length) return;
  let cur = items[0].id;
  for (const it of items) {
    const el = document.getElementById(it.id);
    if (el && el.getBoundingClientRect().top <= 118) cur = it.id;
  }
  activeOutline.value = cur;
}

function scrollToAnchor(id) {
  const el = document.getElementById(id);
  if (!el) return;
  const y = el.getBoundingClientRect().top + window.pageYOffset - 86;
  window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
  activeOutline.value = id;
}

async function afterPageRender() {
  await nextTick();
  if (loadState.value !== "ok" || !articleEl.value) return;
  const page = currentPage.value;
  if (!page) return;
  domOutline.value = [];
  if (page.kind !== "endpoint") {
    collectDomOutline();
    decorateCodeBlocks();
  }
  activeOutline.value = outlineItems.value[0] ? outlineItems.value[0].id : "";
  syncActiveOutline();
  revealActiveNav();
}

watch(currentPage, (page) => {
  if (!page) return;
  if (page.kind !== "guide" && page.mod) openModules[page.mod.id] = true;
  else if (page.kind === "module") openModules[page.id] = true;
  window.requestAnimationFrame(() => scrollShellTop());
  afterPageRender();
});

function methodClass(method) {
  return "m-" + String(method || "").toLowerCase();
}

function copyEndpoint(ep) {
  copyText(ep.path).then((ok) => {
    copyState.value = ok ? "ok" : "fail";
    if (copyTimer) clearTimeout(copyTimer);
    copyTimer = setTimeout(() => {
      copyState.value = "";
      copyTimer = null;
    }, 1600);
  });
}

/* ---------------------------------------------------------------- 全局事件 */
let scrollRaf = 0;
function onScroll() {
  if (scrollRaf) return;
  scrollRaf = window.requestAnimationFrame(() => {
    scrollRaf = 0;
    syncActiveOutline();
  });
}

function onResize() {
  if (!isNarrow() && drawerOpen.value) closeDrawer();
}

function onWindowKeydown(e) {
  const key = (e.key || "").toLowerCase();
  if ((e.metaKey || e.ctrlKey) && key === "k") {
    e.preventDefault();
    focusSearch();
    return;
  }
  if (key === "escape" && drawerOpen.value) {
    e.preventDefault();
    closeDrawer();
    return;
  }
  if (key === "/" && !e.metaKey && !e.ctrlKey && !e.altKey) {
    const t = e.target;
    const tag = (t && t.tagName ? t.tagName : "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select" || (t && t.isContentEditable)) return;
    e.preventDefault();
    focusSearch();
  }
}

onMounted(() => {
  loadSpec();
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onResize);
  window.addEventListener("keydown", onWindowKeydown);
});

onBeforeUnmount(() => {
  window.removeEventListener("scroll", onScroll);
  window.removeEventListener("resize", onResize);
  window.removeEventListener("keydown", onWindowKeydown);
  if (scrollRaf) window.cancelAnimationFrame(scrollRaf);
  if (copyTimer) clearTimeout(copyTimer);
  if (drawerOpen.value) lockBody(false);
});
</script>

<style scoped>
/* ════════════════════════════════════════════════════════════════════════
   API 文档页（/docs）：三栏式接口参考布局
   - 左：版本 + 搜索 + 分组目录（模块可折叠）
   - 中：指南 / 模块概览 / 单接口详情（每个接口独立深链 ?p=id）
   - 右：本页目录（滚动高亮）
   - ≤1180px 收右栏；≤900px 目录改抽屉，顶栏提供入口
   全部走设计 token（明暗主题随站点切换）；代码块保持深底配 github-dark。
   ════════════════════════════════════════════════════════════════════════ */

.docs-shell {
  display: flex;
  align-items: stretch;
  min-height: calc(100svh - 170px);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--ui-radius-card, 22px);
  box-shadow: var(--shadow-sm);
  position: relative;
}

/* 统一重置文档区按钮（覆盖全局按钮的实底胶囊样式） */
.docs-shell button {
  background: transparent;
  color: inherit;
  border: 1px solid transparent;
  padding: 0;
  border-radius: var(--radius-sm, 8px);
  font-family: inherit;
  font-weight: 500;
  line-height: var(--leading-normal, 1.5);
  letter-spacing: 0;
  text-align: left;
  cursor: pointer;
  transition: background var(--transition), color var(--transition), border-color var(--transition),
    box-shadow var(--transition), transform var(--transition);
}
.docs-shell button:hover {
  background: transparent;
  filter: none;
}
.docs-shell button:active {
  transform: none;
  opacity: 1;
}

/* ── 窄屏顶栏（桌面隐藏） ───────────────────────────────────────────── */
.docs-topbar {
  display: none;
}

/* ── 左侧目录 ───────────────────────────────────────────────────────── */
.docs-side {
  flex: 0 0 286px;
  width: 286px;
  min-width: 0;
  border-right: 1px solid var(--border);
  border-radius: var(--ui-radius-card, 22px) 0 0 var(--ui-radius-card, 22px);
  background: var(--surface);
}
.docs-side-inner {
  position: sticky;
  top: 74px;
  max-height: calc(100svh - 96px);
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 18px 12px 16px 16px;
  scrollbar-width: thin;
  scrollbar-color: var(--border-strong) transparent;
}
.docs-brand {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  padding: 0 4px 14px;
}
.docs-brand-main {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.docs-brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  flex: 0 0 34px;
  border-radius: 10px;
  background: var(--accent);
  color: var(--on-accent);
  box-shadow: 0 4px 12px var(--accent-soft);
}
.docs-brand-text {
  display: flex;
  flex-direction: column;
  line-height: var(--leading-tight, 1.3);
  min-width: 0;
}
.docs-brand-text strong {
  font-size: var(--type-md, 16px);
  font-weight: 700;
  color: var(--text);
  letter-spacing: -0.01em;
}
.docs-brand-text span {
  font-size: var(--type-2xs, 11px);
  color: var(--text-muted);
  letter-spacing: 0.02em;
}
.docs-ver {
  flex: 0 0 auto;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  font-weight: 600;
  color: var(--text-muted);
  padding: 2px 8px;
  border: 1px solid var(--border);
  border-radius: var(--radius-pill, 999px);
  background: var(--surface-2);
  white-space: nowrap;
}
.docs-side-close {
  display: none;
}

/* 搜索框 */
.docs-search {
  position: relative;
  margin-bottom: 14px;
}
.docs-search-icon {
  position: absolute;
  left: 11px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--text-muted);
  pointer-events: none;
}
.docs-shell .docs-search-input {
  width: 100%;
  box-sizing: border-box;
  height: 38px;
  padding: 0 54px 0 33px;
  font-size: var(--type-sm, 13px);
  font-family: inherit;
  line-height: var(--leading-normal, 1.5);
  color: var(--text);
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 10px;
  outline: none;
  -webkit-appearance: none;
  appearance: none;
  transition: border-color var(--transition), background var(--transition), box-shadow var(--transition);
}
.docs-shell .docs-search-input::placeholder {
  color: var(--text-muted);
}
.docs-shell .docs-search-input::-webkit-search-cancel-button {
  display: none;
}
.docs-shell .docs-search-input:focus {
  border-color: var(--accent);
  background: var(--surface);
  box-shadow: 0 0 0 3px var(--accent-soft);
}
.docs-kbd {
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-flat, 1);
  color: var(--text-muted);
  padding: 4px 6px;
  border: 1px solid var(--border);
  border-radius: 6px;
  background: var(--surface);
  pointer-events: none;
  white-space: nowrap;
}
.docs-shell .docs-search-clear {
  position: absolute;
  right: 5px;
  top: 50%;
  transform: translateY(-50%);
  width: 26px;
  height: 26px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-flat, 1);
  color: var(--text-muted);
  border-radius: 6px;
}
.docs-shell .docs-search-clear:hover {
  background: var(--surface-3);
  color: var(--text);
}

/* 目录区 */
.docs-nav {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding-bottom: 8px;
}
.docs-group {
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.docs-group-label {
  font-size: var(--type-2xs, 11px);
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--text-muted);
  padding: 4px 8px 6px;
}
.docs-group-label--row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.docs-group-total {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  font-weight: 600;
  color: var(--text-muted);
  background: var(--surface-2);
  border-radius: var(--radius-pill, 999px);
  padding: 1px 7px;
  letter-spacing: 0;
}

.docs-shell .docs-link {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  width: 100%;
  padding: 7px 9px;
  border-radius: 9px;
  color: var(--text-muted);
  position: relative;
}
.docs-shell .docs-link:hover {
  background: var(--surface-2);
  color: var(--text);
}
.docs-shell .docs-link.active {
  background: var(--surface-2);
  color: var(--accent);
}
.docs-shell .docs-link.active::before {
  content: "";
  position: absolute;
  left: 0;
  top: 7px;
  bottom: 7px;
  width: 3px;
  border-radius: 3px;
  background: var(--accent);
}
.docs-link-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1;
}
.docs-link--plain {
  align-items: center;
}
.docs-link-text {
  font-size: var(--type-sm, 13px);
  line-height: var(--leading-snug, 1.4);
  font-weight: 500;
  overflow-wrap: anywhere;
}
.docs-shell .docs-link.active .docs-link-text {
  font-weight: 600;
}
.docs-link-path {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-snug, 1.4);
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  display: block;
  max-width: 100%;
}
.docs-link--overview {
  padding-left: 31px;
  margin-top: 2px;
}
.docs-link--overview .docs-link-text {
  font-size: var(--type-xs, 12px);
  color: var(--text-muted);
}
.docs-shell .docs-link--overview.active .docs-link-text {
  color: var(--accent);
}

/* 模块折叠 */
.docs-module {
  display: flex;
  flex-direction: column;
}
.docs-shell .docs-module-head {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 7px 8px;
  border-radius: 9px;
  color: var(--text);
}
.docs-shell .docs-module-head:hover {
  background: var(--surface-2);
}
.docs-chev {
  flex: 0 0 14px;
  color: var(--text-muted);
  transition: transform var(--transition);
}
.docs-chev.open {
  transform: rotate(90deg);
}
.docs-module-title {
  flex: 1;
  min-width: 0;
  font-size: var(--type-sm, 13px);
  line-height: var(--leading-snug, 1.4);
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.docs-module.is-active-mod .docs-module-title {
  color: var(--accent);
}
.docs-module-count {
  flex: 0 0 auto;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-normal, 1.5);
  color: var(--text-muted);
  background: var(--surface-2);
  border-radius: var(--radius-pill, 999px);
  padding: 0 7px;
}
.docs-module.is-active-mod .docs-module-count {
  background: var(--surface-3);
  color: var(--text-muted);
}
.docs-module-body {
  display: flex;
  flex-direction: column;
  gap: 1px;
  padding: 2px 0 8px;
}

/* 方法徽标：浅底 + 语义前景色（明暗两套 token 均满足对比度） */
.docs-methods {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex: 0 0 auto;
  margin-top: 1px;
}
.m-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 42px;
  padding: 2px 7px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-snug, 1.4);
  font-weight: 700;
  letter-spacing: 0.03em;
  border-radius: 6px;
  border: 1px solid var(--border);
  background: var(--surface);
  white-space: nowrap;
}
.m-badge--sm {
  min-width: 0;
  padding: 1px 5px;
  font-size: var(--type-2xs, 11px);
  border-radius: 5px;
}
.m-get {
  color: var(--success);
}
.m-post {
  color: var(--accent);
}
.m-put,
.m-patch {
  color: #a15c00;
}
[data-theme="dark"] .m-put,
[data-theme="dark"] .m-patch {
  color: var(--warning);
}
.m-delete {
  color: var(--danger);
}
.m-head,
.m-options {
  color: var(--text-muted);
}

.docs-side-foot {
  border-top: 1px solid var(--border);
  margin-top: 10px;
  padding: 12px 6px 2px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-normal, 1.5);
  color: var(--text-muted);
}
.docs-side-sync {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.docs-sync-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--success);
  flex: 0 0 6px;
}
.docs-auto-chip {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  border-radius: var(--radius-pill, 999px);
  border: 1px dashed var(--border-strong);
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-normal, 1.5);
  color: var(--text-muted);
  background: var(--surface-2);
  white-space: nowrap;
}
.docs-side-meta {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  color: var(--text-muted);
  overflow-wrap: anywhere;
}

/* 搜索结果 */
.docs-results-meta {
  margin: 0 0 4px;
  padding: 0 8px;
  font-size: var(--type-xs, 12px);
  line-height: var(--leading-normal, 1.5);
  color: var(--text-muted);
}
.docs-results-meta strong {
  color: var(--text);
}
.docs-results-hint {
  margin: 4px 0 0;
  padding: 0 8px;
  font-size: var(--type-xs, 12px);
  line-height: var(--leading-loose, 1.75);
  color: var(--text-muted);
}
.docs-results-hint code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  background: var(--surface-2);
  padding: 1px 4px;
  border-radius: 4px;
  color: var(--text-muted);
}
.docs-shell .docs-result {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  width: 100%;
  padding: 8px 9px;
  border-radius: 9px;
  color: var(--text-muted);
}
.docs-shell .docs-result:hover,
.docs-shell .docs-result.active {
  background: var(--surface-2);
  color: var(--text);
}
.docs-shell .docs-result.is-current .docs-result-title {
  color: var(--accent);
}
.docs-result-kind {
  flex: 0 0 auto;
  margin-top: 1px;
  padding: 1px 6px;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-snug, 1.4);
  font-weight: 600;
  color: var(--text-muted);
  border: 1px solid var(--border);
  border-radius: 5px;
  background: var(--surface);
  white-space: nowrap;
}
.docs-result-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  flex: 1;
}
.docs-result-title {
  font-size: var(--type-sm, 13px);
  line-height: var(--leading-snug, 1.4);
  font-weight: 500;
  color: var(--text);
  overflow-wrap: anywhere;
}
.docs-result-sub {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-snug, 1.4);
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* ── 中间正文 ───────────────────────────────────────────────────────── */
.docs-main {
  flex: 1;
  min-width: 0;
}
.docs-main-inner {
  max-width: 880px;
  margin: 0 auto;
  padding: 34px 44px 44px;
}
.docs-state {
  margin: 40px 0;
  padding: 36px 20px;
  text-align: center;
  font-size: var(--type-meta, 14px);
  line-height: var(--leading-loose, 1.75);
  color: var(--text-muted);
}
.docs-state--error {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}
.docs-state--error strong {
  color: var(--text);
  font-size: var(--type-md, 16px);
}
.docs-shell .docs-retry {
  margin-top: 8px;
  padding: 8px 18px;
  border-radius: var(--radius-pill, 999px);
  background: var(--accent);
  color: var(--on-accent);
  border: 1px solid transparent;
  font-size: var(--type-sm, 13px);
  font-weight: 600;
  text-align: center;
}
.docs-shell .docs-retry:hover {
  background: var(--accent-hover);
  color: var(--on-accent);
}

.doc-head {
  margin-bottom: 18px;
}
.doc-eyebrow {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0 0 6px;
  font-size: var(--type-xs, 12px);
  line-height: var(--leading-normal, 1.5);
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--text-muted);
}
.doc-crumb-sep {
  color: var(--text-muted);
  font-weight: 400;
}
.doc-eyebrow-link {
  font-size: var(--type-xs, 12px);
  line-height: var(--leading-normal, 1.5);
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--accent);
  padding: 0;
  border-radius: 4px;
}
.doc-eyebrow-link:hover {
  text-decoration: underline;
}
.doc-title {
  margin: 0;
  font-size: var(--type-2xl, 28px);
  line-height: var(--leading-tight, 1.3);
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--text);
  overflow-wrap: anywhere;
}
.doc-lede {
  margin: 10px 0 0;
  font-size: var(--type-sm, 13px);
  line-height: var(--leading-loose, 1.75);
  color: var(--text-muted);
}
.doc-lede code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-xs, 12px);
  color: var(--text);
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 1px 5px;
}
.doc-subhead {
  margin: 28px 0 12px;
  scroll-margin-top: 86px;
  font-size: var(--type-lg, 18px);
  line-height: var(--leading-tight, 1.3);
  font-weight: 700;
  color: var(--text);
}

/* 接口头部行（方法 + 路径 + 复制） */
.ep-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 14px;
  padding: 10px 12px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 10px;
}
.ep-line .docs-methods {
  margin-top: 0;
}
.ep-line .m-badge {
  background: var(--surface);
  min-width: 48px;
  padding: 3px 9px;
}
.ep-path {
  flex: 1;
  min-width: 0;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-sm, 13px);
  line-height: var(--leading-snug, 1.4);
  font-weight: 600;
  color: var(--text);
  overflow-wrap: anywhere;
}
.docs-shell .ep-copy {
  flex: 0 0 auto;
  padding: 4px 11px;
  font-size: var(--type-xs, 12px);
  font-weight: 600;
  line-height: var(--leading-normal, 1.5);
  color: var(--text-muted);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-pill, 999px);
  text-align: center;
}
.docs-shell .ep-copy:hover {
  color: var(--accent);
  border-color: var(--accent);
  background: var(--surface);
}
.docs-shell .ep-copy.done {
  color: var(--success);
  border-color: var(--success);
}

/* 鉴权信息 */
.ep-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
  font-size: var(--type-xs, 12px);
  line-height: var(--leading-normal, 1.5);
  color: var(--text-muted);
}
.auth-chip {
  display: inline-flex;
  align-items: center;
  flex: 0 0 auto;
  padding: 2px 9px;
  font-size: var(--type-xs, 12px);
  font-weight: 600;
  line-height: var(--leading-normal, 1.5);
  border-radius: var(--radius-pill, 999px);
  border: 1px solid var(--border);
  background: var(--surface);
  white-space: nowrap;
}
.auth-public {
  color: var(--text-muted);
  background: var(--surface-2);
  border-color: transparent;
}
.auth-login,
.auth-key {
  color: var(--accent);
}
.auth-admin,
.auth-super {
  color: var(--danger);
}
.auth-unknown {
  color: var(--text-muted);
}
.auth-detail {
  min-width: 0;
  color: var(--text-muted);
  font-size: var(--type-xs, 12px);
  line-height: var(--leading-normal, 1.5);
}
.auth-detail :deep(p) {
  display: inline;
  margin: 0;
}
.auth-detail :deep(code) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  color: var(--text-muted);
  background: var(--surface-2);
  border-radius: 4px;
  padding: 1px 4px;
}
.ep-auto-note {
  margin: 14px 0 0;
  padding: 10px 12px;
  font-size: var(--type-xs, 12px);
  line-height: var(--leading-loose, 1.75);
  color: var(--text-muted);
  background: var(--surface-2);
  border-left: 3px solid var(--border-strong);
  border-radius: 0 8px 8px 0;
}

/* 接口字段区块 */
.ep-block {
  margin-top: 28px;
  scroll-margin-top: 86px;
}
.ep-block-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 10px;
  font-size: var(--type-lg, 18px);
  line-height: var(--leading-tight, 1.3);
  font-weight: 700;
  color: var(--text);
}
.ep-block-title::before {
  content: "";
  width: 3px;
  height: 15px;
  border-radius: 3px;
  background: var(--border-strong);
  flex: 0 0 3px;
}
.ep-block--desc .ep-block-title::before {
  background: var(--accent);
}
.ep-block--request .ep-block-title::before {
  background: var(--info);
}
.ep-block--success .ep-block-title::before {
  background: var(--success);
}
.ep-block--fail .ep-block-title::before {
  background: var(--danger);
}
.ep-block--footer {
  padding-top: 18px;
  border-top: 1px solid var(--border);
}
.ep-block--footer .ep-block-title {
  font-size: var(--type-meta, 14px);
  color: var(--text-muted);
  font-weight: 600;
}

/* 模块概览的接口卡片 */
.docs-ep-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(236px, 1fr));
  gap: 10px;
}
.docs-shell .docs-ep-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  padding: 12px 14px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
}
.docs-shell .docs-ep-card:hover {
  border-color: var(--accent);
  box-shadow: 0 4px 14px var(--accent-soft);
  background: var(--surface);
  filter: none;
}
.docs-ep-card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.docs-ep-card-top .docs-methods {
  margin-top: 0;
}
.docs-ep-card-title {
  font-size: var(--type-meta, 14px);
  line-height: var(--leading-snug, 1.4);
  font-weight: 600;
  color: var(--text);
  overflow-wrap: anywhere;
}
.docs-ep-card-path {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-snug, 1.4);
  color: var(--text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  display: block;
}

/* 正文排版（指南 / 字段内容共用） */
.docs-article {
  min-width: 0;
}
.doc-prose {
  color: var(--text);
  font-size: var(--type-base, 15px);
  line-height: var(--leading-relaxed, 1.85);
  overflow-wrap: break-word;
}
.doc-prose--overview {
  margin-bottom: 4px;
}
.doc-prose :deep(p) {
  margin: 0 0 12px;
}
.doc-prose :deep(p:last-child) {
  margin-bottom: 0;
}
.doc-prose :deep(strong) {
  font-weight: 600;
  color: var(--text);
}
.doc-prose :deep(a) {
  color: var(--accent);
  text-decoration: none;
  border-bottom: 1px solid var(--accent-soft);
}
.doc-prose :deep(a:hover) {
  border-bottom-color: var(--accent);
}
.doc-prose :deep(code) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-sm, 13px);
  color: var(--text);
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 5px;
  padding: 1px 5px;
  overflow-wrap: anywhere;
}
.doc-prose :deep(ul),
.doc-prose :deep(ol) {
  margin: 8px 0 12px;
  padding-left: 22px;
}
.doc-prose :deep(li) {
  margin: 4px 0;
}
.doc-prose :deep(li::marker) {
  color: var(--text-muted);
}
.doc-prose :deep(blockquote) {
  margin: 14px 0;
  padding: 2px 0 2px 14px;
  border-left: 3px solid var(--border-strong);
  color: var(--text-muted);
}
.doc-prose :deep(blockquote p:last-child) {
  margin-bottom: 0;
}
.doc-prose :deep(hr) {
  border: none;
  border-top: 1px solid var(--border);
  margin: 24px 0;
}
.doc-prose :deep(h2),
.doc-prose :deep(h3),
.doc-prose :deep(h4) {
  color: var(--text);
  font-weight: 700;
  line-height: var(--leading-tight, 1.3);
  scroll-margin-top: 86px;
}
.doc-prose :deep(h2) {
  font-size: var(--type-xl, 22px);
  margin: 28px 0 10px;
}
.doc-prose :deep(h3) {
  font-size: var(--type-lg, 18px);
  margin: 24px 0 8px;
}
.doc-prose :deep(h4) {
  font-size: var(--type-md, 16px);
  margin: 18px 0 6px;
}
.doc-prose :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0 16px;
  font-size: var(--type-meta, 14px);
  line-height: var(--leading-normal, 1.5);
}
.doc-prose :deep(th),
.doc-prose :deep(td) {
  text-align: left;
  vertical-align: top;
  padding: 8px 11px;
  border: 1px solid var(--border);
  overflow-wrap: anywhere;
}
.doc-prose :deep(th:first-child),
.doc-prose :deep(td:first-child) {
  white-space: nowrap;
}
.doc-prose :deep(th) {
  background: var(--surface-2);
  color: var(--text);
  font-weight: 600;
  white-space: nowrap;
}
.doc-prose :deep(td) {
  color: var(--text-muted);
}
.doc-prose :deep(tbody tr:nth-child(even) td) {
  background: var(--surface-2);
}
.doc-prose :deep(td code),
.doc-prose :deep(th code) {
  font-size: var(--type-xs, 12px);
}

/* 代码块（深底 + github-dark 高亮；由 decorateCodeBlocks 动态包装） */
.doc-prose :deep(.code-block) {
  margin: 14px 0;
  border: 1px solid #0b1220;
  border-radius: 12px;
  overflow: hidden;
  background: #1f2937;
  box-shadow: var(--shadow-sm);
}
.doc-prose :deep(.code-block__bar) {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 12px;
  background: #111827;
  border-bottom: 1px solid #0b1220;
}
.doc-prose :deep(.code-block__lang) {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-2xs, 11px);
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #8b98a9;
}
.doc-prose :deep(.code-block__copy) {
  flex: 0 0 auto;
  font-family: inherit;
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-normal, 1.5);
  font-weight: 500;
  padding: 3px 10px;
  color: #cbd5e1;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: 6px;
  cursor: pointer;
  opacity: 0.72;
  transition: opacity var(--transition), background var(--transition);
}
.doc-prose :deep(.code-block__copy:hover),
.doc-prose :deep(.code-block__copy:focus-visible) {
  opacity: 1;
  background: rgba(255, 255, 255, 0.16);
  filter: none;
}
.doc-prose :deep(.code-block pre) {
  margin: 0;
  padding: 14px 16px;
  background: #1f2937;
  overflow-x: auto;
  border-radius: 0;
}
.doc-prose :deep(.code-block pre code) {
  display: block;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: var(--type-sm, 13px);
  line-height: var(--leading-loose, 1.75);
  overflow-wrap: normal;
}

/* 翻页 */
.docs-pager {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-top: 40px;
  padding-top: 20px;
  border-top: 1px solid var(--border);
}
.docs-shell .docs-pager-link {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--surface);
  min-width: 0;
}
.docs-shell .docs-pager-link:hover {
  border-color: var(--accent);
  background: var(--surface);
}
.docs-pager-link--next {
  text-align: right;
  align-items: flex-end;
}
.docs-pager-dir {
  font-size: var(--type-2xs, 11px);
  line-height: var(--leading-normal, 1.5);
  color: var(--text-muted);
}
.docs-pager-title {
  font-size: var(--type-meta, 14px);
  line-height: var(--leading-snug, 1.4);
  font-weight: 600;
  color: var(--text);
  overflow-wrap: anywhere;
}
.docs-shell .docs-pager-link:hover .docs-pager-title {
  color: var(--accent);
}

/* ── 右侧本页目录 ───────────────────────────────────────────────────── */
.docs-outline {
  flex: 0 0 218px;
  width: 218px;
  border-left: 1px solid var(--border);
  border-radius: 0 var(--ui-radius-card, 22px) var(--ui-radius-card, 22px) 0;
}
.docs-outline-inner {
  position: sticky;
  top: 74px;
  max-height: calc(100svh - 96px);
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 28px 16px 24px 18px;
  scrollbar-width: thin;
  scrollbar-color: var(--border-strong) transparent;
}
.docs-outline-title {
  margin-bottom: 10px;
  font-size: var(--type-2xs, 11px);
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--text-muted);
}
.docs-outline-nav {
  display: flex;
  flex-direction: column;
}
.docs-outline-link {
  display: block;
  padding: 4px 0 4px 11px;
  border-left: 2px solid transparent;
  font-size: var(--type-sm, 13px);
  line-height: var(--leading-normal, 1.5);
  color: var(--text-muted);
  text-decoration: none;
  overflow-wrap: anywhere;
  transition: color var(--transition), border-color var(--transition);
}
.docs-outline-link.is-sub {
  padding-left: 21px;
  font-size: var(--type-xs, 12px);
  color: var(--text-muted);
}
.docs-outline-link:hover {
  color: var(--text);
}
.docs-outline-link.active {
  color: var(--accent);
  border-left-color: var(--accent);
  font-weight: 600;
}

/* ── 中屏：隐藏右栏 ─────────────────────────────────────────────────── */
@media (max-width: 1180px) {
  .docs-outline {
    display: none;
  }
}

/* ── 窄屏：目录改抽屉，显示顶栏 ─────────────────────────────────────── */
@media (max-width: 900px) {
  .docs-shell {
    display: block;
    min-height: 0;
    overflow: visible;
  }
  .docs-topbar {
    display: flex;
    align-items: center;
    gap: 10px;
    position: sticky;
    top: 58px;
    z-index: 25;
    padding: 8px 10px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    border-radius: var(--ui-radius-card, 22px) var(--ui-radius-card, 22px) 0 0;
  }
  .docs-shell .docs-icon-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex: 0 0 36px;
    width: 36px;
    height: 36px;
    padding: 0;
    color: var(--text);
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
  }
  .docs-shell .docs-icon-btn:hover {
    background: var(--surface-2);
    border-color: var(--border-strong);
    color: var(--accent);
  }
  .docs-topbar-title {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 1px;
    line-height: var(--leading-tight, 1.3);
  }
  .docs-topbar-kicker {
    font-size: var(--type-2xs, 11px);
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .docs-topbar-title strong {
    font-size: var(--type-meta, 14px);
    font-weight: 600;
    color: var(--text);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .docs-scrim {
    position: fixed;
    inset: 0;
    z-index: 55;
    background: rgba(0, 0, 0, 0.42);
  }
  .docs-shell .docs-side {
    position: fixed;
    top: 0;
    left: 0;
    bottom: 0;
    z-index: 60;
    width: min(86vw, 340px);
    max-width: 340px;
    border-right: 1px solid var(--border);
    border-radius: 0 16px 16px 0;
    box-shadow: var(--shadow-lg);
    transform: translateX(-104%);
    visibility: hidden;
    transition: transform var(--transition-slow) var(--ease-standard), visibility var(--transition-slow);
  }
  .docs-shell.is-drawer-open .docs-side {
    transform: translateX(0);
    visibility: visible;
  }
  .docs-side-inner {
    position: static;
    height: 100%;
    max-height: none;
    padding: 18px 14px 24px 16px;
  }
  .docs-shell .docs-side-close {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    position: absolute;
    top: 16px;
    right: 12px;
    width: 32px;
    height: 32px;
    padding: 0;
    font-size: var(--type-sm, 13px);
    line-height: var(--leading-flat, 1);
    color: var(--text-muted);
    border: 1px solid var(--border);
    border-radius: 9px;
    background: var(--surface);
  }
  .docs-shell .docs-side-close:hover {
    background: var(--surface-2);
    color: var(--text);
  }
  .docs-brand {
    padding-right: 40px;
  }

  .docs-main-inner {
    padding: 22px 18px 32px;
  }
  .doc-title {
    font-size: var(--type-2xl, 28px);
  }
  .docs-ep-grid {
    grid-template-columns: 1fr;
  }
  .doc-prose {
    font-size: var(--type-base, 15px);
    line-height: var(--leading-loose, 1.75);
  }
  .doc-prose :deep(table) {
    display: block;
    overflow-x: auto;
    white-space: normal;
  }
  .doc-prose :deep(th) {
    white-space: normal;
  }
  .docs-pager {
    grid-template-columns: 1fr;
  }
  .docs-pager-spacer {
    display: none;
  }
  .docs-pager-link--next {
    text-align: left;
    align-items: flex-start;
  }
}

@media (prefers-reduced-motion: reduce) {
  .docs-side,
  .docs-chev,
  .docs-link,
  .docs-result,
  .docs-pager-link,
  .docs-ep-card {
    transition: none;
  }
}
</style>
