<template>
  <div class="container">
    <div class="auth-box">
      <h1 class="page-title">{{ t("login") }}</h1>
      <!-- v3.21.0 2FA：第一步通过后切换为「输入动态码」，不再显示账号密码表单 -->
      <form v-if="twofaStep" class="comment-form" @submit.prevent="submit2fa">
        <p class="auth-tip">{{ t("twofa_tip") }}</p>
        <label class="sr-only" for="login-2fa">{{ t("twofa_code") }}</label>
        <input id="login-2fa" name="code" type="text" v-model="twofaCode" :placeholder="t('twofa_code')" :aria-label="t('twofa_code')"
               inputmode="numeric" autocomplete="one-time-code" maxlength="64" required autofocus />
        <div>
          <button type="submit">{{ t("twofa_verify") }}</button>
          <button type="button" class="oauth-btn" style="margin-left:8px;width:auto;display:inline-block;"
                  @click="cancel2fa">{{ t("cancel") }}</button>
          <span class="comment-status" :class="statusClass" role="status" aria-live="polite" style="margin-left: 10px;">{{ status }}</span>
        </div>
      </form>

      <form v-else class="comment-form" @submit.prevent="submit">
        <label class="sr-only" for="login-user">{{ t("field_username") }}</label>
        <input id="login-user" name="username" autocomplete="username" type="text" v-model="username" :placeholder="t('field_username')" :aria-label="t('field_username')" required autofocus />
        <label class="sr-only" for="login-pass">{{ t("field_password") }}</label>
        <input id="login-pass" name="password" autocomplete="current-password" type="password" v-model="password" :placeholder="t('field_password')" :aria-label="t('field_password')" required />
        <div>
          <button type="submit">{{ t("login") }}</button>
          <span class="comment-status" :class="statusClass" role="status" aria-live="polite" style="margin-left: 10px;">{{ status }}</span>
        </div>
      </form>
      <p v-if="state.user" class="auth-tip" style="color: var(--accent);">
        ✅ 已登录：{{ state.user.username }}（{{ state.user.role_label }}）
      </p>
      <p class="auth-tip">{{ t("no_account") }}<router-link to="/register">{{ t("register_link") }}</router-link></p>
      <p class="auth-tip" v-if="state.user">
        快捷入口：<a :href="state.user.is_admin ? '/admin' : '/admin/post/new'">进入写作后台 →</a>
      </p>

      <!-- v3.21.0 OAuth 第三方登录：仅当后端已配置对应 provider 才显示按钮 -->
      <div class="oauth-box" v-if="state.oauthProviders.length && !twofaStep">
        <div class="oauth-divider"><span>或</span></div>
        <button
          v-for="p in state.oauthProviders"
          :key="p"
          type="button"
          class="oauth-btn"
          :class="'oauth-' + p"
          :disabled="oauthBusy"
          @click="startOAuthLogin(p)"
        >{{ oauthLabel(p) }}</button>
        <span class="comment-status" v-if="oauthBusy">{{ t('oauth_being_redirected') }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { login, verify2fa, state, t, initOAuthProviders, startOAuth } from "../store.js";
import { apiGet } from "../lib/api.js";

const route = useRoute();
const router = useRouter();
const username = ref("");
const password = ref("");
const status = ref("");
const statusClass = ref("");
const oauthBusy = ref(false);
// v3.21.0 2FA：第一步通过后进入第二步骤（输入动态码/恢复码）
const twofaStep = ref(false);
const twofaCode = ref("");

onMounted(() => {
  initOAuthProviders();
  // v3.25.12：第三方账号开了两步验证时，回调不建立登录态，只挂起后回到本页
  // （`?twofa=1`）。这里切到「输动态码」这一步 —— 与账号密码登录第一步返回
  // `twofa_required` 的落点完全一致，用户看到的是同一张表单、同一句话。
  // **是否真在挂起态要问服务端**（`pending`）：同一个落点也用于「已登录但没过
  // 二因素」被判 401 后的兜底跳转 —— 那条路没有挂起态，只能请用户重新登录。
  if (route.query.twofa === "1") {
    apiGet("/api/auth/2fa/status")
      .then((d) => {
        if (d && d.pending) {
          twofaStep.value = true;
          status.value = "请输入验证器 App 的 6 位动态码";
        } else {
          status.value = "两步验证会话已过期，请重新登录";
          statusClass.value = "error";
        }
      })
      .catch(() => {});
  }
});

function goAfterLogin(user) {
  // 登录成功：按来源与角色分流
  // - 带了合法的 next（非后台首页）→ 优先跳过去（后端会再校验权限）
  // - 管理员 → 仪表盘
  // - 普通用户 → 写作区（写文章）
  const next = route.query.next || "";
  if (next && next.startsWith("/") && !next.startsWith("//") && !(next === "/admin" || next === "/admin/")) {
    router.push(next);
  } else if (user.is_admin) {
    router.push("/admin");
  } else {
    router.push("/admin/post/new");
  }
}

async function submit() {
  status.value = "登录中…";
  statusClass.value = "";
  try {
    const user = await login(username.value.trim(), password.value);
    if (user && user.twofa_required) {
      // 第一步通过但需二次验证：停留本页等待动态码
      twofaStep.value = true;
      status.value = "请输入验证器 App 的 6 位动态码";
      statusClass.value = "";
      return;
    }
    goAfterLogin(user);
  } catch (e) {
    status.value = e.message || "登录失败";
    statusClass.value = "error";
  }
}

async function submit2fa() {
  status.value = "验证中…";
  statusClass.value = "";
  try {
    const user = await verify2fa(twofaCode.value.trim());
    twofaStep.value = false;
    goAfterLogin(user);
  } catch (e) {
    status.value = e.message || "验证失败";
    statusClass.value = "error";
  }
}

function cancel2fa() {
  twofaStep.value = false;
  twofaCode.value = "";
  status.value = "";
  statusClass.value = "";
}

function oauthLabel(p) {
  if (p === "github") return t("login_github");
  if (p === "google") return t("login_google");
  return "Sign in with " + p;
}

async function startOAuthLogin(p) {
  oauthBusy.value = true;
  try {
    await startOAuth(p);  // 成功会整页跳转，此函数不返回
  } catch (e) {
    oauthBusy.value = false;
    status.value = e.message || "第三方登录启动失败";
    statusClass.value = "error";
  }
}
</script>

<style scoped>
/* v5.0.0 观感层：虚线分隔改发丝线（--ui-hairline 在暗色下自动反相） */
.oauth-box { margin-top: 20px; padding-top: 16px; border-top: 1px solid var(--ui-hairline, rgba(60, 60, 67, .12)); }
.oauth-divider {
  position: relative; text-align: center; margin: 10px 0 12px;
}
.oauth-divider::before {
  content: ""; position: absolute; left: 0; right: 0; top: 50%;
  border-top: 1px solid var(--ui-hairline, rgba(60, 60, 67, .12));
}
.oauth-divider span {
  position: relative; background: var(--bg); padding: 2px 12px;
  border-radius: var(--ui-radius-pill, 999px);
  font-size: var(--type-xs, 12px); color: var(--text-muted);
}
.oauth-btn {
  display: block; width: 100%; margin-bottom: 8px;
  padding: 11px 18px; border-radius: var(--ui-radius-pill, 999px);
  border: 1px solid var(--ui-hairline, rgba(60, 60, 67, .12));
  background: var(--ui-fill, rgba(120, 120, 128, .10)); color: var(--text);
  font-size: var(--type-meta, 14px); font-weight: 500; cursor: pointer;
  transition: background-color var(--ui-dur-fast, 180ms) ease,
              border-color .15s,
              transform var(--ui-dur-fast, 180ms) var(--ui-ease, cubic-bezier(.32, .72, 0, 1));
}
.oauth-btn:hover:not(:disabled) {
  background: var(--accent-soft, rgba(25, 109, 221, .10));
  border-color: var(--accent);
}
.oauth-btn:active:not(:disabled) { transform: scale(.97); }
.oauth-btn:disabled { opacity: .6; cursor: not-allowed; }
.oauth-github { font-weight: 600; }
.oauth-google { font-weight: 600; }
</style>
