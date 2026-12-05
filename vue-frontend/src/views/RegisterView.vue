<template>
  <div class="container">
    <div class="auth-box">
      <h1 class="page-title">{{ t("register_title") }}</h1>
      <p class="auth-tip">{{ t("register_tip") }}</p>
      <form class="comment-form" @submit.prevent="submit">
        <label class="sr-only" for="reg-user">{{ t("reg_username") }}</label>
        <input id="reg-user" name="username" autocomplete="username" type="text" v-model="username" :placeholder="t('reg_username')" :aria-label="t('reg_username')" minlength="2" maxlength="20" required />
        <label class="sr-only" for="reg-email">{{ t("reg_email") }}</label>
        <input id="reg-email" name="email" autocomplete="email" type="email" v-model="email" :placeholder="t('reg_email')" :aria-label="t('reg_email')" />
        <label class="sr-only" for="reg-pass">{{ t("reg_password") }}</label>
        <input id="reg-pass" name="password" autocomplete="new-password" type="password" v-model="password" :placeholder="t('reg_password')" :aria-label="t('reg_password')" minlength="8" required />
        <label class="sr-only" for="reg-confirm">{{ t("reg_confirm") }}</label>
        <input id="reg-confirm" name="confirm_password" autocomplete="new-password" type="password" v-model="confirm" :placeholder="t('reg_confirm')" :aria-label="t('reg_confirm')" minlength="8" required />
        <!-- v3.1.6 可选增强：注册验证码 -->
        <div v-if="captchaEnabled" class="captcha-row">
          <label class="sr-only" for="reg-captcha">{{ t("cf_captcha") }}</label>
          <input id="reg-captcha" name="captcha" type="text" v-model="captcha" :placeholder="t('cf_captcha')" :aria-label="t('cf_captcha')" maxlength="4" required />
          <button type="button" class="captcha-img captcha-refresh" :aria-label="t('captcha_refresh')" @click="refreshCaptcha" :title="t('captcha_refresh')"><img :src="captchaUrl" :alt="t('captcha_refresh')" /></button>
        </div>
        <div>
          <button type="submit">{{ t("register") }}</button>
          <span class="comment-status" :class="statusClass" role="status" aria-live="polite" style="margin-left: 10px;">{{ status }}</span>
        </div>
      </form>
      <p class="auth-tip">{{ t("has_account") }}<router-link to="/login">{{ t("go_login") }}</router-link></p>
    </div>
  </div>
</template>

<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { register, t } from "../store.js";
import { apiGet } from "../lib/api.js";

const router = useRouter();
const username = ref("");
const email = ref("");
const password = ref("");
const confirm = ref("");
const captcha = ref("");
const captchaEnabled = ref(true);
const captchaUrl = ref("");
const status = ref("");
const statusClass = ref("");

// v3.1.6 可选增强：注册验证码（CAPTCHA_ENABLED；后端/PIL 不可用时会返回降级关闭）
async function refreshCaptcha() {
  try {
    captchaUrl.value = "/api/captcha?" + Date.now() + "&from=register";
  } catch (e) {}
}
async function initCaptcha() {
  // v3.2.0：读取后台验证码配置，按「注册」场景显隐（全局关闭 / 场景关闭 / Pillow 缺失均自动隐藏）
  try {
    const cfg = await apiGet("/api/captcha/config");
    const ok = cfg && cfg.enabled && cfg.available && cfg.scenes && cfg.scenes.register;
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

async function submit() {
  if (password.value !== confirm.value) {
    status.value = "两次输入的密码不一致";
    statusClass.value = "error";
    return;
  }
  status.value = "注册中…";
  statusClass.value = "";
  try {
    await register(username.value.trim(), email.value.trim(), password.value, captcha.value);
    router.push("/");
  } catch (e) {
    status.value = e.message || "注册失败";
    statusClass.value = "error";
    if (captchaEnabled.value) refreshCaptcha();
  }
}
</script>
