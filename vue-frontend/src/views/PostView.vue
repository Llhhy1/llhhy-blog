<template>
  <div class="layout">
    <div class="content">
      <div v-if="notFound" class="post-detail">
        <h1>找不到这篇文章</h1>
        <p class="post-meta">可能已被删除或链接错误</p>
        <p style="margin-top: 18px;"><router-link to="/">← 回到首页</router-link></p>
      </div>

      <article v-else-if="post" class="post-detail" :class="{ 'zh-page': chapterOn() }">
        <!-- v5.6.0 P2：章回结构钩子。只在激活主题包时多一个眉标 + 标题类名，
             经典主题 DOM 一行不变；不复制首页的卷首/横卡 DOM（ADR-001）。 -->
        <span v-if="chapterOn()" class="zh-page-eyebrow">{{ chapterLabels().volume_en || 'CHAPTER' }} / 正文</span>
        <img v-if="post.cover" class="post-cover-hero" :src="post.cover" :alt="post.title" />
        <h1 :class="{ 'zh-page-title': chapterOn() }">{{ post.title }}</h1>
        <p class="post-meta">
          <span>{{ (post.created_at || "").slice(0, 16) }}</span>
          <span v-if="post.author"> · ✍️ {{ post.author }}</span>
          <span v-else-if="state.site.site_name"> · ✍️ {{ state.site.site_name }}</span>
          <span v-if="post.category"> · <router-link :to="`/category/${post.category.slug}`">{{ post.category.name }}</router-link></span>
          <span> · {{ post.views }} 阅读</span>
          <span v-if="post.word_count"> · 📖 {{ post.word_count }} 字 / {{ post.reading_minutes }} 分钟</span>
        </p>
        <!-- v7.9.0 文章更新标记：跨天更新显示「更新于 YYYY-MM-DD」；填了更新说明则一并显示（同日也会显示） -->
        <p v-if="showUpdated" class="post-updated">
          <span class="post-updated-tag">🔄 更新于 {{ (post.updated_at || "").slice(0, 10) }}</span>
          <span v-if="post.update_note" class="post-updated-note">{{ post.update_note }}</span>
        </p>
        <!-- v7.2.0 读者在场感 · 继续阅读：本地有该篇进度时才出现；点击才滚动，绝不自动跳 -->
        <div v-if="resumeRatio !== null" class="ra-resume ra-resume-inline">
          <span class="ra-resume-text">{{ t("ra_resume_last", { p: resumePct }) }}</span>
          <button type="button" class="ra-resume-go" @click="restoreResume('smooth')">{{ t("ra_resume_continue") }}</button>
        </div>
        <!-- v3.21.0 内容多语言：译文切换器（同组各语言独立 URL，slug 互链；hreflang 防重复内容） -->
        <nav v-if="langOptions.length > 1" class="lang-switcher" aria-label="语言版本">
          <span class="lang-switcher-label">🌐 语言：</span>
          <router-link
            v-for="opt in langOptions"
            :key="opt.lang"
            :to="'/post/' + opt.slug"
            class="lang-opt"
            :class="{ active: opt.current }">{{ langLabel(opt.lang) }}</router-link>
        </nav>
        <!-- v3.21.0 gamification：读者积分与已得勋章 -->
        <div class="reader-points" v-if="state.reader && (state.reader.points > 0 || state.reader.badges.length)">
          <span class="rp-score">🏅 {{ state.reader.points }} 积分</span>
          <span v-for="b in state.reader.badges" :key="b.key" class="rp-badge"
                :title="`${b.name}：${b.description}`">{{ b.icon }}</span>
        </div>
        <!-- v7.3.0 目录滚动联动：当前章节 li.toc-active + a[aria-current=location]；
             v7.3.1 只列 h2（h2+h3 全列时目录 34 项 / 1246px，占 1.5 屏） -->
        <nav v-if="tocItems.length" class="toc" aria-label="文章目录">
          <p class="toc-title">目录</p>
          <ul>
            <li v-for="t in tocItems" :key="t.id"
                :class="tocActive === t.id ? 'toc-active' : ''">
              <a :href="'#' + t.id" :aria-current="tocActive === t.id ? 'location' : null"
                 @click="onTocClick(t.id)">{{ t.text }}</a>
            </li>
          </ul>
        </nav>
        <!-- 正文渲染 -->
        <!-- v3.17.0：A 内容 AI 摘要（存在时展示） -->
        <div v-if="aiSummary" class="ai-summary">
          <span class="ai-badge">🤖 AI 摘要</span>
          <p class="ai-summary-text">{{ aiSummary }}</p>
          <div v-if="aiTagList.length" class="ai-tags">
            <router-link v-for="t in aiTagList" :key="t" :to="`/tag/${encodeURIComponent(t)}`" class="ai-tag">#{{ t }}</router-link>
          </div>
        </div>
        <div class="post-body" ref="bodyEl"></div>
        <div v-if="post.tags && post.tags.length" class="post-tags">
          <router-link v-for="t in post.tags" :key="t.slug" class="tag" :to="`/tag/${t.slug}`">{{ t.name }}</router-link>
        </div>

        <div v-if="post.series" class="series-nav">
          <span class="series-name">📚 系列：<router-link :to="`/series/${post.series.slug}`">{{ post.series.name }}</router-link><span v-if="post.series.total" class="series-progress">第 {{ post.series.index }} / {{ post.series.total }} 篇</span></span>
          <div class="series-prev-next">
            <router-link v-if="post.series.prev" :to="`/post/${post.series.prev.slug}`" class="series-link">← {{ post.series.prev.title }}</router-link>
            <span v-else class="series-link disabled">已是第一篇</span>
            <router-link v-if="post.series.next" :to="`/post/${post.series.next.slug}`" class="series-link">{{ post.series.next.title }} →</router-link>
            <span v-else class="series-link disabled">已是最后一篇</span>
          </div>
        </div>

        <div v-if="related.length" class="related-box">
          <h3 class="related-title">看了又看</h3>
          <ul class="related-list">
            <li v-for="r in related" :key="r.slug">
              <router-link :to="`/post/${r.slug}`">{{ r.title }}</router-link>
            </li>
          </ul>
        </div>

        <!-- 文章打赏（v3.0.0 功能14：仅超管开启时显示） -->
        <div v-if="post.reward_enabled" class="reward-box">
          <p class="reward-title">💝 觉得有用？请作者喝杯咖啡</p>
          <img v-if="post.reward_qr || rewardQrDefault" class="reward-qr" :src="post.reward_qr || rewardQrDefault" alt="打赏二维码" />
          <p v-else class="reward-hint">作者暂未上传收款二维码</p>
        </div>

        <!-- v7.2.0 读者在场感 · 读完回执：读完才在文末内联出现；只引导下方已有的
             点赞按钮与评论区，不复制第二个点赞按钮、不是浮层、不自动弹。 -->
        <div v-if="showFinish" class="ra-finish" role="status" aria-live="polite">
          <div class="ra-finish-main">
            <p class="ra-finish-title">{{ finishTitle }}</p>
            <p class="ra-finish-tip">{{ finishTip }}</p>
          </div>
          <div class="ra-finish-actions">
            <span v-if="state.reader && state.reader.points > 0" class="ra-finish-points">
              {{ t("ra_finish_points", { n: state.reader.points }) }}
            </span>
            <button type="button" class="ra-finish-go" @click="goComments">{{ t("ra_finish_go") }}</button>
            <button type="button" class="ra-finish-close" :aria-label="t('ra_finish_close')" @click="dismissFinish">×</button>
          </div>
        </div>

        <div class="share-row">
          <SharePanel :title="post.title" :slug="post.slug" />
          <!-- v7.4.0 收藏 / 稍后读：服务端 ReaderAction 存储；按钮态走共享响应式集合 -->
          <button type="button" class="fav-btn" :class="{ on: faved }"
                  :aria-pressed="faved ? 'true' : 'false'"
                  :aria-label="faved ? t('fav_remove') : t('fav_add')"
                  @click="onToggleFav">
            <span aria-hidden="true">{{ faved ? '★' : '☆' }}</span>
            {{ faved ? t('fav_added') : t('fav_add') }}
          </button>
        </div>

        <LikeButton :slug="post.slug" :count="post.likes || 0" :liked="!!post.liked" />
        <CommentForm :slug="post.slug" />
      </article>
    </div>
    <Sidebar />

    <!-- v3.16.0 图片灯箱：点击正文图片放大预览，支持 ←/→ 切换、Esc 关闭 -->
        <!-- v3.20.0 a11y：role="dialog" + aria-modal；焦点管理在 v3.20.0 已补齐 ——
             打开时记住来源焦点并聚焦关闭按钮（watch(lbIndex)）、Tab 在对话框内首尾循环
             （lbKey 的 Tab 分支）、关闭时把焦点归还来源元素。v7.3.0 更正：此处旧注释
             仍称焦点陷阱未实现，与 lbKey 的实际实现不符（注记滞后），已改成事实描述。 -->
        <div v-if="lbIndex >= 0" ref="lbBox" class="lightbox" role="dialog" aria-modal="true"
             aria-label="图片预览" @click="lbClose">
      <button class="lb-close" type="button" aria-label="关闭" @click.stop="lbClose">×</button>
      <img class="lb-img" :src="lbImgs[lbIndex]" alt="预览大图" @click.stop />
      <button v-if="lbImgs.length > 1" class="lb-nav lb-prev" type="button" aria-label="上一张" @click.stop="lbStep(-1)">‹</button>
      <button v-if="lbImgs.length > 1" class="lb-nav lb-next" type="button" aria-label="下一张" @click.stop="lbStep(1)">›</button>
      <span class="lb-count" v-if="lbImgs.length > 1">{{ lbIndex + 1 }} / {{ lbImgs.length }}</span>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onBeforeUnmount, ref, watch, nextTick, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { apiGet, apiPost } from "../lib/api.js";
import { copyText } from "../lib/clipboard.js";
import { state, setContentLang, t } from "../store.js";
import {
  RA_CONFIG, recordProgress, flushProgress, getProgress,
  canShowFinish, markFinishShown, readerAliveMode,
} from "../lib/reader-alive.js";
import { chapterOn, chapterLabels } from "../lib/chapter.js";
import hljs from "highlight.js/lib/core";
import "highlight.js/styles/github-dark.css";
import bash from "highlight.js/lib/languages/bash";
import css from "highlight.js/lib/languages/css";
import javascript from "highlight.js/lib/languages/javascript";
import json from "highlight.js/lib/languages/json";
import markdown from "highlight.js/lib/languages/markdown";
import python from "highlight.js/lib/languages/python";
import sql from "highlight.js/lib/languages/sql";
import typescript from "highlight.js/lib/languages/typescript";
import xml from "highlight.js/lib/languages/xml";
hljs.registerLanguage("bash", bash);
hljs.registerLanguage("css", css);
hljs.registerLanguage("javascript", javascript);
hljs.registerLanguage("json", json);
hljs.registerLanguage("markdown", markdown);
hljs.registerLanguage("python", python);
hljs.registerLanguage("sql", sql);
hljs.registerLanguage("typescript", typescript);
hljs.registerLanguage("xml", xml);
import Sidebar from "../components/Sidebar.vue";
import LikeButton from "../components/LikeButton.vue";
import CommentForm from "../components/CommentForm.vue";
import SharePanel from "../components/SharePanel.vue";
import { isFav, syncFav, toggleFav } from "../lib/favorites.js";

const route = useRoute();
const router = useRouter();
const post = ref(null);
// v7.9.0 文章更新标记：跨天更新显示日期；填了更新说明则同日也显示
const showUpdated = computed(() => {
  const p = post.value;
  if (!p || !p.updated_at) return false;
  if (p.update_note) return true;
  return !!(p.created_at && p.updated_at.slice(0, 10) !== p.created_at.slice(0, 10));
});
// v7.4.0 收藏：按钮态来自共享响应式集合（服务端 ReaderAction 为真值）
const faved = computed(() => isFav(post.value && post.value.slug));
async function onToggleFav() {
  if (!post.value || !post.value.slug) return;
  await toggleFav(post.value.slug);
}
// v3.17.0：A 内容 AI 摘要（后端 Setting 存储，公开只读获取）
const aiSummary = ref("");
const aiTags = ref("");
const aiTagList = computed(() =>
  (aiTags.value || "").split(/[，,;；]/).map((s) => s.trim()).filter(Boolean));
const notFound = ref(false);
const bodyEl = ref(null);
const tocItems = ref([]);
// v7.3.0 文章页 TOC 滚动联动（A1）：当前章节 id + 滚动节流 rAF
const tocActive = ref("");
let _tocRaf = 0;
let _tocLockUntil = 0;
const related = ref([]);
const rewardQrDefault = ref("");
// v3.21.0 内容多语言：当前文章的译文切换选项（当前语言 + 同组其它语言）
const langOptions = computed(() => {
  if (!post.value) return [];
  const opts = [{ lang: post.value.lang, slug: post.value.slug, title: post.value.title, current: true }];
  (post.value.translations || []).forEach((x) =>
    opts.push({ lang: x.lang, slug: x.slug, title: x.title, current: false }));
  return opts;
});
const LANG_LABELS = { zh: "中文", en: "English", ja: "日本語", ko: "한국어", fr: "Français", es: "Español", de: "Deutsch", ru: "Русский" };
function langLabel(l) { return LANG_LABELS[l] || l; }
// v3.16.0 图片灯箱
const lbImgs = ref([]);
const lbIndex = ref(-1);
// v3.20.0 a11y：灯箱容器 ref + 打开前的焦点元素（关闭后归还焦点）
const lbBox = ref(null);
let lbPrevFocus = null;

function lbClose() { lbIndex.value = -1; }
function lbStep(d) {
  if (!lbImgs.value.length) return;
  lbIndex.value = (lbIndex.value + d + lbImgs.value.length) % lbImgs.value.length;
}

// v3.20.0 a11y：完整的焦点管理。此前只有 role="dialog"，Tab 仍会跑到背后页面上，
// 键盘/读屏用户会「掉出对话框」。现在：打开时记住来源焦点并聚焦关闭按钮，
// 关闭时把焦点还回去（不还回去会让键盘用户回到页面顶部，丢失位置）。
watch(lbIndex, async (v) => {
  if (v >= 0) {
    lbPrevFocus = document.activeElement;
    await nextTick();
    const btn = lbBox.value && lbBox.value.querySelector(".lb-close");
    if (btn) btn.focus();
  } else {
    const prev = lbPrevFocus;
    lbPrevFocus = null;
    if (prev && typeof prev.focus === "function" && document.contains(prev)) prev.focus();
  }
});

function lbKey(e) {
  if (lbIndex.value < 0) return;
  if (e.key === "Escape") { lbClose(); return; }
  if (e.key === "ArrowLeft") { lbStep(-1); return; }
  if (e.key === "ArrowRight") { lbStep(1); return; }
  if (e.key === "Tab") {
    // 焦点陷阱：只在对话框内的可聚焦元素之间循环
    const box = lbBox.value;
    if (!box) return;
    const list = Array.prototype.filter.call(
      box.querySelectorAll("button, [href], [tabindex]:not([tabindex='-1'])"),
      (el) => !el.disabled && el.offsetParent !== null
    );
    if (!list.length) return;
    const first = list[0];
    const last = list[list.length - 1];
    if (!box.contains(document.activeElement)) {
      e.preventDefault(); first.focus();
    } else if (e.shiftKey && document.activeElement === first) {
      e.preventDefault(); last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault(); first.focus();
    }
  }
}

async function load() {
  const slug = route.params.slug;
  const ql = route.query.lang;
  notFound.value = false;
  post.value = null;
  tocItems.value = [];
  _resetPresence();
  try {
    const url = `/api/post/${encodeURIComponent(slug)}` + (ql ? `?lang=${encodeURIComponent(ql)}` : "");
    const data = await apiGet(url);
    post.value = data;
    // v7.4.0 收藏：详情接口自带 favorited 真值，同步进共享集合（防加载时序导致按钮闪错）
    syncFav(data.slug, !!data.favorited);
    related.value = [];
    rewardQrDefault.value = state.site.reward_qr_default || "";
    setContentLang(data.lang || "zh");   // v3.21.0：内容语言驱动列表 ?lang= 与 <html lang>
    await nextTick();
    renderBody(data.html || "");
    buildToc();
    highlight();
    enhanceBody();
    setOgMeta(data);
    // v3.17.0：拉取 A 内容 AI 摘要（存在时前台展示）
    aiSummary.value = "";
    aiTags.value = "";
    apiGet(`/api/ai/summary/${encodeURIComponent(slug)}`)
      .then((r) => { aiSummary.value = (r && r.summary) || ""; aiTags.value = (r && r.tags) || ""; })
      .catch(() => {});
    // 阅读埋点（统计"反复阅读"的文章）
    apiPost("/api/stats/read", { slug }).catch(() => {});
    // v4.5.0：开始计时，离开/切后台时补报停留时长
    _startReadTimer(slug);
    // v7.2.0 读者在场感：读本地进度（不自动滚动，除非 ?resume=1）
    _enterPresence();
    // 「看了又看」协同过滤推荐（v3.0.0 功能8）
    apiGet(`/api/post/${encodeURIComponent(slug)}/also-viewed`)
      .then((r) => { related.value = r.items || []; }).catch(() => {});
  } catch (e) {
    notFound.value = true;
  }
}

function renderBody(html) {
  if (bodyEl.value) bodyEl.value.innerHTML = html;
}

function buildToc() {
  tocItems.value = [];
  tocActive.value = "";
  _tocLockUntil = 0;
  if (!bodyEl.value) return;
  // v7.3.1 只列 h2：h2+h3 全列时目录 34 项、高 1246px（线上实测，占 1.5 屏）把正文整体
  // 推下去；h3 不再进目录，也不再分配 id（避免留下无引用的锚点）。
  const hs = bodyEl.value.querySelectorAll("h2");
  hs.forEach((h, i) => {
    if (!h.id) h.id = "h-" + i;
    tocItems.value.push({ id: h.id, text: h.textContent || "" });
  });
  computeTocActive();
}

// v7.3.0 文章页 TOC 滚动联动（A1）：高亮「最后一个上沿越过视口阈值」的标题。
// 滚到文末时强制高亮最后一节（末节可能永远到不了视口上沿）；点击跳转后 600ms 内
// 锁定点击项，避免跳转途中高亮抖动。与阅读进度共用同一个 scroll 源，各自独立节流。
function _tocHeadings() {
  if (!bodyEl.value) return [];
  return Array.prototype.slice.call(bodyEl.value.querySelectorAll("h2[id]"));
}

function computeTocActive() {
  if (Date.now() < _tocLockUntil) return;
  const hs = _tocHeadings();
  if (!hs.length) { tocActive.value = ""; return; }
  let cur = hs[0].id;
  for (const h of hs) {
    if (h.getBoundingClientRect().top <= 120) cur = h.id;
    else break;
  }
  if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) {
    cur = hs[hs.length - 1].id;
  }
  if (tocActive.value !== cur) tocActive.value = cur;
}

function onTocScroll() {
  if (_tocRaf) return;
  _tocRaf = window.requestAnimationFrame(() => {
    _tocRaf = 0;
    computeTocActive();
  });
}

function onTocClick(id) {
  tocActive.value = id;
  _tocLockUntil = Date.now() + 600;
}

function highlight() {
  // 使用本地打包的 highlight.js（不再依赖外部 CDN，避免供应链劫持风险）
  if (!bodyEl.value) return;
  bodyEl.value.querySelectorAll("pre code").forEach((block) => {
    try { hljs.highlightElement(block); } catch (e) {}
  });
}

// v3.16.0 正文增强：图片灯箱 + 代码块复制（在 highlight 之后调用）
function enhanceBody() {
  const root = bodyEl.value;
  if (!root) return;
  // 1) 图片灯箱（跳过被链接包裹的图片，避免与外链冲突）
  const imgs = [...root.querySelectorAll("img")].filter((i) => !i.closest("a"));
  imgs.forEach((img) => {
    img.classList.add("img-zoomable");
    img.addEventListener("click", () => {
      lbImgs.value = imgs.map((i) => i.currentSrc || i.src);
      lbIndex.value = imgs.indexOf(img);
    });
  });
  // 2) 代码块复制按钮（pre 定位锚点，按钮绝对定位右上角）
  root.querySelectorAll("pre").forEach((pre) => {
    if (pre.querySelector(".code-copy-btn")) return;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "code-copy-btn";
    btn.textContent = "复制";
    btn.addEventListener("click", async () => {
      const text = (pre.querySelector("code") || pre).innerText;
      // v3.17.9：三层兜底复制，避免 http/微信/权限被拒时失效
      const ok = await copyText(text);
      btn.textContent = ok ? "已复制 ✓" : "已弹窗，请手动复制";
      setTimeout(() => { btn.textContent = "复制"; }, 1800);
    });
    pre.appendChild(btn);
  });
}

// 动态注入 Open Graph 分享元信息（D1 · 分享卡片）
function setOgMeta(p) {
  document.title = (p.title || "") + " · " + (state.site.site_name || state.site.site_title);
  const set = (prop, content) => {
    let m = document.querySelector(`meta[property="${prop}"]`) || document.querySelector(`meta[name="${prop}"]`);
    if (!m) {
      m = document.createElement("meta");
      m.setAttribute(prop.startsWith("og:") ? "property" : "name", prop);
      document.head.appendChild(m);
    }
    m.setAttribute("content", content || "");
  };
  set("og:title", p.title);
  set("og:description", p.seo_description || p.summary || (p.content || "").slice(0, 120));
  // v3.15.0：og:image 必须是绝对 URL，且无封面时回退站点默认分享图（微信/QQ 卡片硬性要求）
  let img = p.cover || "";
  try { if (img && !/^https?:\/\//i.test(img)) img = new URL(img, location.origin).href; } catch (e) {}
  if (!img) img = new URL("/og-default.png", location.origin).href;
  set("og:image", img);
  set("og:url", location.href);
  set("og:type", "article");
  set("description", p.seo_description || p.summary || "");
  set("keywords", p.seo_keywords || (p.tags || []).map((t) => t.name).join(","));
}

// ---------- v4.5.0 阅读时长埋点 ----------
// 口径：离开文章页 / 切后台 / 关标签时，把这一段停留秒数补报一次。
// 报的是**分段累计**（一次阅读可能被切成多段），后端累加到同一行，
// 所以反复切后台不会重复计时、也不会漏计。
let _readEnterAt = 0;
let _readSlug = "";

function _startReadTimer(slug) {
  _readSlug = slug;
  _readEnterAt = Date.now();
}

function _reportReadDuration() {
  if (!_readEnterAt || !_readSlug) return;
  const secs = Math.round((Date.now() - _readEnterAt) / 1000);
  _readEnterAt = 0; // 幂等：这一段只报一次
  if (secs < 3) return; // 秒开秒关没有统计意义，留着只会拉低均值
  const payload = { slug: _readSlug, duration: secs, only_duration: true };
  // ⚠️ 卸载/关标签期间 fetch 会被浏览器直接丢弃，必须走 sendBeacon。
  // `/api/stats/read` 在 CSRF 豁免名单内，所以这里无需带 token。
  if (navigator.sendBeacon) {
    const blob = new Blob([JSON.stringify(payload)], { type: "application/json" });
    if (navigator.sendBeacon("/api/stats/read", blob)) {
      _readSlug = "";
      return;
    }
  }
  apiPost("/api/stats/read", payload).catch(() => {});
}

// ---------- v7.2.0 读者在场感（继续阅读 + 读完回执） ----------
// 与停留提示同一原则：只读本地、不新增请求；读完回执只引导文末已有的
// LikeButton / CommentForm，不复制按钮、不弹层。
const resumeRatio = ref(null);       // null = 不显示「上次读到」胶囊
const showFinish = ref(false);
let _postEnterAt = 0;
let _progressRaf = 0;
let _progressMax = 0;   // 本次访问读到过的最远进度：回顶重读不抹掉「读到一半」

const aliveOn = computed(() => readerAliveMode() !== "off");
const resumePct = computed(() => Math.round((Number(resumeRatio.value) || 0) * 100));
const finishTitle = computed(() => {
  const m = Number(post.value && post.value.reading_minutes) || 0;
  return m > 0 ? t("ra_finish_title_min", { n: m }) : t("ra_finish_title");
});
const finishTip = computed(() => {
  const slug = post.value && post.value.slug;
  let liked = false;
  try { liked = !!slug && localStorage.getItem("liked." + slug) === "1"; } catch (e) { /* 隐私模式 */ }
  return liked ? t("ra_finish_tip_liked") : t("ra_finish_tip");
});

function _resetPresence() {
  showFinish.value = false;
  resumeRatio.value = null;
  _postEnterAt = 0;
  _progressMax = 0;
  if (_progressRaf) {
    window.cancelAnimationFrame(_progressRaf);
    _progressRaf = 0;
  }
}

function _readRatio() {
  const h = document.documentElement;
  const max = Math.max(0, (h.scrollHeight || document.body.scrollHeight) - h.clientHeight);
  if (max <= 0) return 0;
  const y = window.scrollY || h.scrollTop || 0;
  return Math.max(0, Math.min(1, y / max));
}

function _prefersReducedMotion() {
  try {
    return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  } catch (e) {
    return false;
  }
}

// 仅由用户点击「继续」或 URL 带 ?resume=1 调用；绝不每次进文章都自动跳
function restoreResume(behavior) {
  const ratio = Number(resumeRatio.value) || 0;
  if (ratio <= 0) return;
  const h = document.documentElement;
  const max = Math.max(0, (h.scrollHeight || document.body.scrollHeight) - h.clientHeight);
  const top = Math.round(ratio * max);
  window.scrollTo({
    top,
    behavior: behavior === "smooth" && !_prefersReducedMotion() ? "smooth" : "auto",
  });
  resumeRatio.value = null;
}

function goComments() {
  const el = document.getElementById("comments");
  if (!el) return;
  el.scrollIntoView({ behavior: _prefersReducedMotion() ? "auto" : "smooth", block: "start" });
}

function dismissFinish() {
  showFinish.value = false;
}

function onPostScroll() {
  if (_progressRaf) return;
  _progressRaf = window.requestAnimationFrame(() => {
    _progressRaf = 0;
    const p = post.value;
    if (!p || !p.slug || !aliveOn.value) return;
    const ratio = _readRatio();
    if (ratio > _progressMax) _progressMax = ratio;
    recordProgress(p.slug, _progressMax, p.title || "");
    // 读完回执：进度 ≥ 95% 且停留 ≥ max(30s, min(预计时长 × 30%, 3 分钟))，每会话每篇一次
    if (!showFinish.value && _progressMax >= RA_CONFIG.FINISH_RATIO) {
      const mins = Number(p.reading_minutes) || 0;
      const need = Math.max(
        RA_CONFIG.FINISH_MIN_MS,
        Math.min(mins * 60000 * RA_CONFIG.FINISH_MIN_RATIO_OF_EST, RA_CONFIG.FINISH_MAX_MIN_MS)
      );
      if (Date.now() - _postEnterAt >= need && canShowFinish(p.slug)) {
        markFinishShown(p.slug);
        showFinish.value = true;
      }
    }
  });
}

function flushPostProgress() {
  const p = post.value;
  if (p && p.slug && aliveOn.value) {
    flushProgress(p.slug, _progressMax, p.title || "");
  }
}

async function _enterPresence() {
  const p = post.value;
  _postEnterAt = Date.now();
  showFinish.value = false;
  resumeRatio.value = null;
  if (!p || !p.slug || !aliveOn.value) return;
  const saved = getProgress(p.slug);
  if (!saved) return;
  _progressMax = saved.ratio;
  if (route.query.resume === "1") {
    await nextTick();
    const q = Object.assign({}, route.query);
    delete q.resume;
    // 必须先清参数再滚动：router.replace 的 scrollBehavior 固定回顶部（router.js），
    // 先在原地 scroll 会被它立刻拉回 0。等 replace 落定后再恢复位置。
    try {
      await router.replace({ path: route.path, query: q });
    } catch (e) { /* 重复导航会 reject，忽略即可 */ }
    window.requestAnimationFrame(() => window.requestAnimationFrame(() => {
      resumeRatio.value = saved.ratio;
      restoreResume("auto");
    }));
  } else {
    resumeRatio.value = saved.ratio;
  }
}

function _onPresenceVisibility() {
  if (document.visibilityState === "hidden") flushPostProgress();
}

watch(aliveOn, (on) => {
  if (!on) {
    showFinish.value = false;
    resumeRatio.value = null;
  }
});

function _onVisibility() {
  if (document.visibilityState === "hidden") {
    _reportReadDuration();
  } else if (_readSlug) {
    // 回到前台且仍在同一篇 → 重新开始计时
    _readEnterAt = Date.now();
  }
}

onMounted(() => {
  load();
  document.addEventListener("keydown", lbKey);
  document.addEventListener("visibilitychange", _onVisibility);
  document.addEventListener("visibilitychange", _onPresenceVisibility);
  window.addEventListener("pagehide", _reportReadDuration);
  window.addEventListener("pagehide", flushPostProgress);
  window.addEventListener("scroll", onPostScroll, { passive: true });
  window.addEventListener("scroll", onTocScroll, { passive: true });
});
onBeforeUnmount(() => {
  _reportReadDuration();
  flushPostProgress();
  window.removeEventListener("scroll", onPostScroll);
  window.removeEventListener("scroll", onTocScroll);
  if (_tocRaf) { window.cancelAnimationFrame(_tocRaf); _tocRaf = 0; }
  document.removeEventListener("keydown", lbKey);
  document.removeEventListener("visibilitychange", _onVisibility);
  document.removeEventListener("visibilitychange", _onPresenceVisibility);
  window.removeEventListener("pagehide", _reportReadDuration);
  window.removeEventListener("pagehide", flushPostProgress);
  if (_progressRaf) { window.cancelAnimationFrame(_progressRaf); _progressRaf = 0; }
});
watch(() => route.params.slug, () => {
  _reportReadDuration(); // 换文章前先结算上一篇
  flushPostProgress();   // v7.2.0：换篇前落一次本地进度
  load();
});
</script>

<style scoped>
.share-row {
  display: flex; align-items: center; flex-wrap: wrap; gap: 8px;
  margin-top: 18px;
}

/* v7.9.0 文章更新标记（更新于 + 更新说明） */
.post-updated {
  display: flex; flex-wrap: wrap; align-items: baseline; gap: 8px;
  margin: 0 0 16px; padding: 8px 12px;
  font-size: var(--type-xs, 12px); line-height: var(--leading-normal, 1.5);
  color: var(--text-muted);
  background: var(--surface-2);
  border-left: 3px solid var(--accent);
  border-radius: var(--radius-sm, 8px);
}
.post-updated-tag { color: var(--accent); font-weight: 600; white-space: nowrap; }
.post-updated-note { color: var(--text); }

/* v3.17.0：AI 摘要块 */
.ai-summary {
  background: var(--surface-2); border: 1px solid var(--border);
  border-left: 3px solid var(--accent); border-radius: var(--radius-md, 12px);
  padding: 14px 16px; margin: 0 0 20px;
}
.ai-badge { display: inline-block; font-size: var(--type-xs, 12px); font-weight: 600; color: var(--accent); margin-bottom: 6px; }
.ai-summary-text { margin: 0; font-size: var(--type-meta, 14px); line-height: var(--leading-loose, 1.75); color: var(--text); }
.ai-tags { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.ai-tag { font-size: var(--type-xs, 12px); color: var(--accent); text-decoration: none; background: var(--accent-soft, rgba(25,109,221,.1)); border-radius: 999px; padding: 2px 10px; }

/* v3.21.0 内容多语言：译文切换器 */
.lang-switcher { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin: 6px 0 16px; font-size: var(--type-sm, 13px); }
.lang-switcher-label { color: var(--text-muted); }
.lang-opt { text-decoration: none; padding: 3px 11px; border: 1px solid var(--border, #e2e2e2); border-radius: 999px; color: var(--text); background: var(--surface-2, #f4f6f8); transition: border-color .15s ease, color .15s ease; }
.lang-opt:hover { border-color: var(--accent, #196ddd); color: var(--accent, #196ddd); }
.lang-opt.active { background: var(--accent, #196ddd); color: #fff; border-color: var(--accent, #196ddd); }

/* v3.21.0 gamification：读者积分/勋章条 */
.reader-points { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin: 4px 0 16px; font-size: var(--type-sm, 13px); }
.rp-score { padding: 3px 11px; border-radius: 999px; background: var(--surface-2, #f4f6f8); border: 1px solid var(--border, #e2e2e2); color: var(--text); }
.rp-badge { font-size: var(--type-lg, 18px); line-height: var(--leading-flat, 1); cursor: default; }

/* v3.16.0 正文增强：图片灯箱 + 代码复制（作用于 v-html 注入的内容，必须用 :deep 命中） */
.post-body :deep(.img-zoomable) {
  cursor: zoom-in; transition: transform .2s ease;
}
.post-body :deep(.img-zoomable:hover) { transform: scale(1.012); }

.post-body :deep(pre) { position: relative; }
.post-body :deep(.code-copy-btn) {
  position: absolute; top: 8px; right: 8px; z-index: 5;
  border: 1px solid var(--border, #e2e2e2); background: rgba(255,255,255,.9); color: #444;
  border-radius: 8px; padding: 3px 10px; font-size: var(--type-xs, 12px); cursor: pointer;
  opacity: .82; transition: opacity .18s ease, color .18s ease, border-color .18s ease;
}
.post-body :deep(pre):hover .code-copy-btn { opacity: 1; }
.post-body :deep(.code-copy-btn:hover) { color: var(--accent, #196ddd); border-color: var(--accent, #196ddd); }

/* v3.16.0 图片灯箱（模板内元素，scoped 正常生效） */
.lightbox {
  position: fixed; inset: 0; z-index: 1000;
  display: flex; align-items: center; justify-content: center;
  background: rgba(0,0,0,.86); padding: 24px;
  animation: lb-fade .2s ease;
}
@keyframes lb-fade { from { opacity: 0; } to { opacity: 1; } }
.lb-img {
  max-width: 92vw; max-height: 88dvh; border-radius: 10px;
  box-shadow: 0 20px 60px rgba(0,0,0,.5);
  animation: lb-pop .24s cubic-bezier(.2,.8,.2,1);
}
@keyframes lb-pop { from { transform: scale(.94); opacity: 0; } to { transform: scale(1); opacity: 1; } }
.lb-close {
  position: fixed; top: 18px; right: 22px; z-index: 1001;
  width: 42px; height: 42px; border-radius: 50%; border: none;
  background: rgba(255,255,255,.16); color: #fff; font-size: var(--type-2xl, 26px); line-height: var(--leading-flat, 1);
  cursor: pointer; transition: background .18s ease;
}
.lb-close:hover { background: rgba(255,255,255,.32); }
.lb-nav {
  position: fixed; top: 50%; transform: translateY(-50%); z-index: 1001;
  width: 48px; height: 48px; border-radius: 50%; border: none;
  background: rgba(255,255,255,.16); color: #fff; font-size: var(--type-3xl, 30px); line-height: var(--leading-flat, 1);
  cursor: pointer; transition: background .18s ease;
}
.lb-nav:hover { background: rgba(255,255,255,.32); }
.lb-prev { left: 20px; }
.lb-next { right: 20px; }
.lb-count {
  position: fixed; bottom: 22px; left: 50%; transform: translateX(-50%);
  color: #fff; font-size: var(--type-sm, 13px); background: rgba(0,0,0,.4);
  padding: 4px 12px; border-radius: 999px;
}
</style>
