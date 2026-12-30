<template>
  <div class="layout">
    <div class="content">
      <div class="post-detail">
        <p class="random-hint">{{ t("random_loading") }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted } from "vue";
import { useRouter } from "vue-router";
import { t } from "../store.js";
import { apiGet } from "../lib/api.js";
import { toast } from "../lib/toast.js";

const router = useRouter();

onMounted(async () => {
  try {
    const d = await apiGet("/api/random");
    if (d && d.slug) {
      await router.replace("/post/" + encodeURIComponent(d.slug));
      return;
    }
    toast(t("random_empty"));
  } catch (e) {
    toast(t("random_failed"));
  }
  router.replace("/");
});
</script>

<style scoped>
.random-hint {
  color: var(--text-muted, #8a8f98);
  font-size: var(--type-meta, 14px);
}
</style>
