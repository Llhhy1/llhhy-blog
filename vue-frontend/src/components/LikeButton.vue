<template>
  <button class="like-btn" :class="{ liked: liked }" type="button" :disabled="liked" @click="like">
    <span>👍</span> 点赞 <span class="like-count">{{ count }}</span>
  </button>
</template>

<script setup>
import { ref, watch } from "vue";
import { apiPost } from "../lib/api.js";
import { toastErr } from "../lib/toast.js";

// v7.4.0：已赞状态改看服务端真值（文章详情接口的 liked，由 ReaderAction 按读者去重）。
// 原先只存 localStorage：换设备 / 清缓存就能重复赞，且服务端从未去重。
const props = defineProps({
  slug: String,
  count: Number,
  liked: { type: Boolean, default: false },
});
const liked = ref(!!props.liked);
const count = ref(props.count || 0);

// 同组件在切换文章时被复用：跟着 props 重置（避免上一篇的 liked/count 带到下一篇）
watch(() => props.slug, () => {
  liked.value = !!props.liked;
  count.value = props.count || 0;
});
watch(() => props.liked, (v) => { liked.value = !!v; });
watch(() => props.count, (v) => { if (typeof v === "number") count.value = v; });

async function like() {
  if (liked.value) return;
  try {
    // v3.8.4 修复：改用 apiPost（自动携带 CSRF Token）。
    const data = await apiPost("/api/post/" + encodeURIComponent(props.slug) + "/like", {});
    if (data && typeof data.likes === "number") count.value = data.likes;
    liked.value = true;
  } catch (e) {
    // 失败不假加一 / 不假置已赞（v3.8.4：原 catch 分支本地 +1 误导用户，服务端实际未计入）
    toastErr(e && e.message ? e.message : "点赞失败，请重试");
  }
}
</script>
