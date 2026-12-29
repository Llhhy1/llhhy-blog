<template>
  <div class="layout">
    <div class="content">
      <div v-if="chapterOn()" class="zh-page-head">
        <span class="zh-page-eyebrow">BOOKMARKS</span>
        <h1 class="zh-page-title">{{ t('fav_title') }}</h1>
        <span class="zh-page-seal">{{ items.length }}</span>
      </div>
      <h1 v-else class="page-title">⭐ {{ t('fav_title') }}</h1>
      <p class="fav-hint">{{ t('fav_hint') }}</p>

      <p v-if="!favState.loaded" class="empty">{{ t('loading') }}</p>
      <p v-else-if="!items.length" class="empty">{{ t('fav_empty') }}</p>
      <ul v-else class="fav-list">
        <li v-for="it in items" :key="it.slug" class="fav-item">
          <div class="fav-item-main">
            <router-link class="fav-item-title" :to="`/post/${it.slug}`">{{ it.title }}</router-link>
            <p class="fav-item-meta">
              <span>{{ (it.created_at || '').slice(0, 10) }}</span>
              <span v-if="it.reading_minutes"> · {{ it.reading_minutes }} 分钟</span>
              <span v-if="it.saved_at"> · {{ t('fav_saved_at', { time: it.saved_at }) }}</span>
            </p>
            <p v-if="it.summary" class="fav-item-summary">{{ it.summary }}</p>
          </div>
          <button type="button" class="fav-btn on" :aria-label="t('fav_remove')" @click="remove(it.slug)">
            ★ {{ t('fav_remove') }}
          </button>
        </li>
      </ul>
    </div>
    <Sidebar />
  </div>
</template>

<script setup>
import { computed, onMounted } from "vue";
import { favState, initFavorites, toggleFav } from "../lib/favorites.js";
import { chapterOn } from "../lib/chapter.js";
import { t } from "../store.js";
import Sidebar from "../components/Sidebar.vue";

const items = computed(() => favState.items);
async function remove(slug) { await toggleFav(slug); }
onMounted(() => { initFavorites(true); });
</script>
