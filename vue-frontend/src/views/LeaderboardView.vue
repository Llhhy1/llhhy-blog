<template>
  <div class="layout">
    <div class="content">
      <div v-if="chapterOn()" class="zh-page-head">
        <span class="zh-page-eyebrow">READERS</span>
        <h1 class="zh-page-title">{{ t('leaderboard_title') }}</h1>
        <span class="zh-page-seal">{{ items.length }}</span>
      </div>
      <h1 v-else class="page-title">🏆 {{ t('leaderboard_title') }}</h1>

      <!-- 我的积分与勋章：来自 /api/reader/me（App 初始化时已拉到 state.reader） -->
      <section class="lb-me">
        <p class="lb-me-score">🏅 {{ t('leaderboard_my_points', { n: (state.reader && state.reader.points) || 0 }) }}</p>
        <p v-if="state.reader && state.reader.badges && state.reader.badges.length" class="lb-me-badges">
          <span v-for="b in state.reader.badges" :key="b.key" class="lb-badge"
                :title="b.name + ' · ' + b.description">{{ b.icon }} {{ b.name }}</span>
        </p>
        <p v-else class="lb-me-badges lb-me-none">{{ t('leaderboard_no_badges') }}</p>
        <p class="lb-rules">{{ t('leaderboard_rules') }}</p>
      </section>

      <p v-if="loading" class="empty">{{ t('loading') }}</p>
      <p v-else-if="!items.length" class="empty">{{ t('leaderboard_empty') }}</p>
      <ol v-else class="lb-list">
        <li v-for="(it, i) in items" :key="it.name + '-' + i" class="lb-item">
          <span class="lb-rank">{{ i + 1 }}</span>
          <span class="lb-name">{{ it.name }}</span>
          <span class="lb-badges" aria-hidden="true"><span v-for="(b, j) in (it.badges || [])" :key="j">{{ b }}</span></span>
          <span class="lb-points">{{ it.points }}</span>
        </li>
      </ol>
    </div>
    <Sidebar />
  </div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { apiGet } from "../lib/api.js";
import { chapterOn } from "../lib/chapter.js";
import { state, t } from "../store.js";
import Sidebar from "../components/Sidebar.vue";

const items = ref([]);
const loading = ref(true);
onMounted(async () => {
  try {
    const d = await apiGet("/api/reader/leaderboard?limit=20");
    items.value = (d && d.items) || [];
  } catch (e) { items.value = []; }
  loading.value = false;
});
</script>
