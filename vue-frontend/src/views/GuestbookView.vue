<template>
  <div class="layout">
    <div class="content">
      <h1 class="page-title">留言墙</h1>
      <p class="hint" v-if="!state.user">{{ t("guestbook_tip") }}</p>

      <!-- v7.4.0：登录口径统一 —— 后端本就允许匿名留言（带 author），此前前端却只对登录用户
           显示表单。现补上昵称输入，与文章评论保持一致的低门槛。 -->
      <form class="guestbook-form" @submit.prevent="submit">
        <div v-if="!state.user" class="gb-author-row">
          <label class="sr-only" for="gb-author">{{ t("cf_author") }}</label>
          <input id="gb-author" name="author" autocomplete="nickname" type="text" v-model="author" :placeholder="t('cf_author')" :aria-label="t('cf_author')" maxlength="20" required />
        </div>
        <label class="sr-only" for="gb-content">{{ t("gb_content_label") }}</label>
        <textarea id="gb-content" name="content" v-model="content" :placeholder="t('gb_content')" :aria-label="t('gb_content_label')" maxlength="500" rows="4" required></textarea>
        <!-- v3.1.6 可选增强：留言验证码 -->
        <div v-if="captchaEnabled" class="captcha-row">
          <label class="sr-only" for="gb-captcha">{{ t("cf_captcha") }}</label>
          <input id="gb-captcha" name="captcha" type="text" v-model="captcha" :placeholder="t('cf_captcha')" :aria-label="t('cf_captcha')" maxlength="4" required />
          <button type="button" class="captcha-img captcha-refresh" :aria-label="t('captcha_refresh')" @click="refreshCaptcha" :title="t('captcha_refresh')"><img :src="captchaUrl" :alt="t('captcha_refresh')" /></button>
        </div>
        <div>
          <button type="submit">{{ t("gb_submit") }}</button>
          <span :class="'comment-status ' + statusClass" role="status" aria-live="polite" style="margin-left:10px;">{{ status }}</span>
        </div>
      </form>

      <div class="guestbook-list">
        <div v-for="g in items" :key="g.id" class="guestbook-item">
          <p class="gb-meta">{{ g.author }} · {{ (g.created_at || "").slice(0, 16) }} <span v-if="g.region">· 📍 {{ g.region }}</span></p>
          <p class="gb-content">{{ g.content }}</p>
          <button class="gb-like-btn" type="button" @click="like(g)">👍 {{ g.likes }}</button>
        </div>
      </div>
      <p v-if="!items.length" class="empty">还没有留言，来当第一个吧！</p>
    </div>
    <Sidebar />
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { apiGet, apiPost } from "../lib/api.js";
import { state, t } from "../store.js";
import Sidebar from "../components/Sidebar.vue";

const items = ref([]);
const author = ref("");
const content = ref("");
const status = ref("");
const statusClass = ref("");
const captcha = ref("");
const captchaEnabled = ref(true);
const captchaUrl = ref("");

// v3.1.6 可选增强：留言验证码（CAPTCHA_ENABLED；后端/PIL 不可用时会返回降级关闭）
function refreshCaptcha() {
  captchaUrl.value = "/api/captcha?" + Date.now() + "&from=guestbook";
}
async function initCaptcha() {
  // v3.2.0：读取后台验证码配置，按「留言」场景显隐
  try {
    const cfg = await apiGet("/api/captcha/config");
    const ok = cfg && cfg.enabled && cfg.available && cfg.scenes && cfg.scenes.guestbook;
    if (ok) {
      captchaEnabled.value = true;
      refreshCaptcha();
    } else {
      captchaEnabled.value = false;
    }
  } catch (e) {
    captchaEnabled.value = false;
  }
}
initCaptcha();

async function load() {
  try { const d = await apiGet("/api/guestbook"); items.value = d.items || []; }
  catch (e) { items.value = []; }
}
async function submit() {
  if (!content.value.trim()) { status.value = "留言不能为空"; statusClass.value = "error"; return; }
  if (!state.user && !author.value.trim()) { status.value = "请填写昵称"; statusClass.value = "error"; return; }
  const body = { content: content.value.trim() };
  if (!state.user) body.author = author.value.trim();
  if (captchaEnabled.value) body.captcha = captcha.value.trim();
  status.value = "发送中…"; statusClass.value = "";
  try {
    await apiPost("/api/guestbook", body);
    status.value = "留言成功！"; statusClass.value = "success"; content.value = "";
    if (captchaEnabled.value) refreshCaptcha();
    load();
  } catch (e) { status.value = e.message || "网络错误"; statusClass.value = "error"; if (captchaEnabled.value) refreshCaptcha(); }
}
async function like(g) {
  try { const r = await apiPost(`/api/guestbook/${g.id}/like`); g.likes = r.likes; }
  catch (e) {}
}
onMounted(load);
</script>
