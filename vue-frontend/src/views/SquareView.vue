<template>
  <!-- v7.2.0：广场收成「博客圈」。微动态线上 total=0 从未被使用，本页只保留友链 RSS 聚合；
       社交账号墙已在 /social（「关注」直接过去），不再在这里重复一份账号列表。 -->
  <div class="layout">
    <div class="content">
      <h1 class="page-title">博客圈 · 友邻动态</h1>

      <nav class="sq-tabs" aria-label="博客圈导航">
        <span class="sq-tab active" aria-current="page">博客圈</span>
        <router-link class="sq-tab" to="/social">关注 →</router-link>
      </nav>

      <div class="sq-circle-head">
        <p class="sq-circle-hint">来自友链站点的最近更新（RSS 聚合）；友链填了 RSS 地址就会出现在这里。</p>
        <button type="button" class="sq-refresh" :disabled="loadingC" @click="loadCircle(true)">↻ 刷新聚合</button>
      </div>
      <p v-if="loadingC && !circle.length" class="empty">正在聚合友邻动态…</p>
      <p v-if="!loadingC && !circle.length" class="empty">还没有可聚合的友链 RSS，去后台给友链填上 RSS 地址吧。</p>
      <article v-for="(it, i) in circle" :key="'c' + i" class="post-card sq-circle">
        <div class="sq-circle-badge">博客圈 · 来自 <a :href="it.source_url" target="_blank" rel="noopener">{{ it.source }}</a></div>
        <a class="sq-circle-title" :href="it.url" target="_blank" rel="noopener">{{ it.title }}</a>
        <p v-if="it.summary" class="sq-circle-summary" v-html="it.summary"></p>
        <div class="post-meta">{{ (it.published_at || '').slice(0, 16) }}</div>
      </article>
    </div>

    <Sidebar />
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { apiGet } from "../lib/api.js";
import Sidebar from "../components/Sidebar.vue";

const circle = ref([]);
const loadingC = ref(false);

async function loadCircle(force) {
  loadingC.value = true;
  try {
    const d = await apiGet("/api/feed/circle" + (force ? "?refresh=1" : ""));
    circle.value = d.items || [];
  } catch (e) {
    circle.value = [];
  }
  loadingC.value = false;
}

onMounted(() => loadCircle());
</script>

<style scoped>
.sq-tabs { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
.sq-tab { display: inline-flex; align-items: center; padding: 6px 16px; border: 1px solid var(--border-strong); background: var(--surface); border-radius: 999px; font-size: var(--type-meta); color: var(--text-muted); text-decoration: none; }
.sq-tab.active { background: var(--accent); border-color: var(--accent); color: var(--on-accent); }
.sq-tab:hover:not(.active) { border-color: var(--accent); color: var(--accent); }
.sq-circle-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin-bottom: 12px; }
.sq-circle-hint { margin: 0; font-size: var(--type-sm); color: var(--text-muted); }
.sq-refresh { padding: 6px 14px; border: 1px solid var(--border-strong); background: var(--surface); color: var(--accent); border-radius: var(--radius-pill); cursor: pointer; font-size: var(--type-sm); }
.sq-refresh:hover { background: var(--accent); color: var(--on-accent); }
.sq-refresh:disabled { opacity: .6; cursor: default; }
.sq-circle-badge { font-size: var(--type-xs); color: var(--text-muted); margin-bottom: 6px; }
.sq-circle-badge a { color: var(--accent); text-decoration: none; }
.sq-circle-title { display: block; font-size: var(--type-lg); font-weight: 600; color: var(--text); text-decoration: none; }
.sq-circle-title:hover { color: var(--accent); }
.sq-circle-summary { font-size: var(--type-meta); color: var(--text-muted); margin: 6px 0; }
.sq-circle-summary :deep(img) { max-width: 100%; height: auto; }
</style>
