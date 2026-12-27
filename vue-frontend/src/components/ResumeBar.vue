<template>
  <!-- v7.2.0 读者在场感 · 继续阅读：列表页顶部一行入口。没有未读完记录 /
       开关关闭时整块不渲染（零 DOM、零占位）。百分数只是辅助，不是唯一信息。 -->
  <div v-if="entry" class="ra-resume" role="region" aria-label="继续阅读">
    <router-link
      class="ra-resume-link"
      :to="{ path: `/post/${entry.slug}`, query: { resume: '1' } }"
    >
      <span class="ra-resume-text">{{ t("ra_resume_label", { title: entry.title || entry.slug }) }}</span>
      <span class="ra-resume-pct">{{ t("ra_resume_pct", { p: pct }) }}</span>
    </router-link>
    <span class="ra-resume-bar" aria-hidden="true">
      <span class="ra-resume-fill" :style="{ transform: 'scaleX(' + ratio + ')' }"></span>
    </span>
  </div>
</template>

<script setup>
import { computed } from "vue";
import { t } from "../store.js";
import { readerResume, readerAliveMode } from "../lib/reader-alive.js";

const aliveOn = computed(() => readerAliveMode() !== "off");
const entry = computed(() => (aliveOn.value ? readerResume.value : null));
const ratio = computed(() => {
  const r = Number(entry.value && entry.value.ratio) || 0;
  return Math.max(0, Math.min(1, r));
});
const pct = computed(() => Math.round(ratio.value * 100));
</script>
