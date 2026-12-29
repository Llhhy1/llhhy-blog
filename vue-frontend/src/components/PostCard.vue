<template>
  <article ref="cardEl" class="post-card" :class="{ 'is-ra-dwell': showHint }">
    <router-link v-if="post.cover" :to="`/post/${post.slug}`" class="cover-wrap">
      <img :src="post.cover" :alt="post.title" loading="lazy" />
    </router-link>
    <!-- v7.1.0 梦屿：文章没有封面图时，用纯 CSS 原创「梦境封面」（渐变 + 光晕 + 首字），
         不拉外图、不改接口、不依赖封面字段。整块是装饰性重复链接：
         aria-hidden + tabindex="-1"，不占 Tab 顺序、不对读屏重复播报。 -->
    <router-link v-else-if="isDream" :to="`/post/${post.slug}`" class="cover-wrap dream-cover"
                 :class="'dream-cover--' + dreamTone" aria-hidden="true" tabindex="-1">
      <span class="dream-cover-glyph" aria-hidden="true">{{ dreamGlyph }}</span>
    </router-link>
    <h2>
      <span v-if="post.is_pinned" class="pin-badge" title="置顶文章">📌</span>
      <router-link :to="`/post/${post.slug}`">{{ post.title }}</router-link>
    </h2>
    <p class="post-meta">
      <span>{{ (post.created_at || "").slice(0, 10) }}</span>
      <span v-if="post.author"> · ✍️ {{ post.author }}</span>
      <span v-if="post.category"> · <router-link :to="`/category/${post.category.slug}`">{{ post.category.name }}</router-link></span>
      <span> · {{ post.views || 0 }} 阅读</span>
      <!-- v7.4.0 卡片快捷收藏（服务端 ReaderAction，与文章页/收藏页共享同一状态） -->
      <button type="button" class="fav-btn fav-btn--mini" :class="{ on: isFav(post.slug) }"
              :aria-pressed="isFav(post.slug) ? 'true' : 'false'"
              :aria-label="isFav(post.slug) ? t('fav_remove') : t('fav_add')"
              :title="isFav(post.slug) ? t('fav_remove') : t('fav_add')"
              @click.prevent.stop="onFav">{{ isFav(post.slug) ? '★' : '☆' }}</button>
    </p>
    <p v-if="post.summary" class="post-summary">{{ post.summary }}</p>
    <router-link class="read-more" :to="`/post/${post.slug}`">阅读全文 →</router-link>
    <!-- v7.2.0 读者在场感 · 停留提示：卡片原位一行字，不弹层、不抢焦点、不改卡片高度。
         role=status + aria-live=polite 只在出现时轻轻播报一次；关闭是原生 button。 -->
    <div v-if="showHint" class="ra-dwell" role="status" aria-live="polite">
      <router-link class="ra-dwell-text" :to="`/post/${post.slug}`" @click="hideHint">{{ dwellText }}</router-link>
      <button type="button" class="ra-dwell-close" :aria-label="t('ra_dwell_never')" @click.stop="neverHint">×</button>
    </div>
  </article>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { state, t } from "../store.js";
import { observeDwellCard, dismissDwell, readerAliveMode } from "../lib/reader-alive.js";
import { isFav, toggleFav } from "../lib/favorites.js";

const props = defineProps({ post: Object });
async function onFav() {
  if (!props.post || !props.post.slug) return;
  await toggleFav(props.post.slug);
}
// v7.1.0 梦屿布局判定：与 HomeView 同源（state.site.theme_bundle），无包时回落 false。
const isDream = computed(() => {
  const b = state.site.theme_bundle;
  return !!(b && b.layout && b.layout.mode === "dream");
});
// 封面色调由 slug 哈希稳定取 1~5：同一篇文章刷新/翻页不变色，列表整体有节奏。
const dreamTone = computed(() => {
  const s = String((props.post && props.post.slug) || "");
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return (h % 5) + 1;
});
// 封面大字取分类首字（没有分类退标题首字，再退「梦」）——避免标题以「一/我/的」
// 开头时封面只剩一个像减号的字；分类字与卡片上的分类胶囊同源，读者有呼应。
const dreamGlyph = computed(() => {
  const p = props.post || {};
  const c = (p.category && p.category.name) || "";
  const t = String(c || p.title || "梦").trim();
  return t ? t.charAt(0) : "梦";
});

// ---------- v7.2.0 读者在场感 · 停留提示（本地判断，零请求） ----------
const cardEl = ref(null);
let stopDwell = null;
const showHint = ref(false);
const aliveOn = computed(() => readerAliveMode() !== "off");
const dwellText = computed(() => {
  const mins = Number(props.post && props.post.reading_minutes) || 0;
  return mins > 0 ? t("ra_dwell_cta_min", { n: mins }) : t("ra_dwell_cta");
});

function hideHint() {
  showHint.value = false;
}

function neverHint() {
  dismissDwell(props.post && props.post.slug);
  hideHint();
}

function registerDwell() {
  if (!cardEl.value || stopDwell) return;
  stopDwell = observeDwellCard(cardEl.value, {
    slug: props.post && props.post.slug,
    minutes: (props.post && props.post.reading_minutes) || 0,
    onShow: () => { showHint.value = true; },
    onHide: hideHint,
  });
}

function unregisterDwell() {
  if (stopDwell) { stopDwell(); stopDwell = null; }
  hideHint();
}

onMounted(() => { if (aliveOn.value) registerDwell(); });
onBeforeUnmount(unregisterDwell);
// 站点设置异步到达后开关可能从默认 hint 变成 off（或反过来）：跟着登记 / 注销
watch(aliveOn, (on) => { if (on) registerDwell(); else unregisterDwell(); });
</script>
