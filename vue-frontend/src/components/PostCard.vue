<template>
  <article class="post-card">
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
    </p>
    <p v-if="post.summary" class="post-summary">{{ post.summary }}</p>
    <router-link class="read-more" :to="`/post/${post.slug}`">阅读全文 →</router-link>
  </article>
</template>

<script setup>
import { computed } from "vue";
import { state } from "../store.js";

const props = defineProps({ post: Object });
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
</script>
