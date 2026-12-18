<template>
  <div class="container eco-page">
    <div class="eco-head">
      <div>
        <h1 class="page-title">🌐 生态</h1>
        <p class="eco-intro">
          由「部署实例主动上报心跳」实时统计的生态站点列表：<b>只展示当前在线且愿意公开的实例</b>，离线或已隐藏的站点不会计入数字。
        </p>
      </div>
      <button type="button" class="eco-refresh" :disabled="refreshing" @click="load(true)">
        {{ refreshing ? "刷新中…" : "刷新" }}
      </button>
    </div>

    <div v-if="loading" class="eco-loading">加载中…</div>
    <div v-else-if="failed" class="eco-error">
      <p>暂时无法获取生态数据，请稍后重试。</p>
      <button type="button" class="eco-refresh" @click="load(false)">重新加载</button>
    </div>
    <template v-else>
      <div class="eco-summary">
        <div class="eco-stat">
          <span class="eco-num">{{ onlineCount }}</span>
          <span class="eco-label">当前在线站点（含匿名）</span>
        </div>
        <div class="eco-stat">
          <span class="eco-num">{{ listedCount }}</span>
          <span class="eco-label">公开展示中的站点</span>
        </div>
        <div class="eco-stat">
          <span class="eco-num eco-num-time">{{ onlineHours }}<small> 小时</small></span>
          <span class="eco-label">在线判定窗口（有心跳即在线）</span>
        </div>
      </div>

      <div class="eco-list-head">
        <span>公开列出的站点</span>
        <span v-if="eco.updated_at" class="eco-updated">数据更新于 {{ eco.updated_at }}（北京时间）</span>
      </div>

      <p v-if="!eco.sites.length" class="eco-empty">当前没有在线且公开列出的站点。</p>
      <ul v-else class="eco-list">
        <li v-for="(s, i) in eco.sites" :key="i" class="eco-item">
          <div class="eco-main">
            <a v-if="safeUrl(s.url)" :href="safeUrl(s.url)" target="_blank" rel="noopener nofollow" class="eco-url">{{ s.url }}</a>
            <span v-else class="eco-url eco-anon">匿名站点（未公开地址）</span>
            <span class="eco-tag" v-if="s.version">v{{ s.version }}</span>
            <span class="eco-pulse" aria-hidden="true"></span>
          </div>
          <div class="eco-meta">
            <span class="eco-ago">{{ agoText(s.ago_minutes) }}心跳</span>
            <span class="eco-time">最近 {{ s.last_seen || "—" }} · 首次 {{ s.first_seen || "—" }}</span>
          </div>
        </li>
      </ul>

      <p class="eco-note">
        数据由使用者<b>自愿上报</b>（每小时一次）：仅包含站点地址、版本号与时间戳，不含任何访客数据、文章内容或账号信息；上报可随时在后台关闭。
        本页每 60 秒自动刷新，只统计<b>近 {{ onlineHours }} 小时内有心跳</b>且未被管理员隐藏的站点；取消公开的站点只计数不展示；
        超过该窗口无心跳的站点退出统计，并会被系统自动清理；管理员也会在后台对站点逐一<b>核验是否真实存在</b>。
      </p>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from "vue";
import { apiGet } from "../lib/api.js";

const loading = ref(true);
const refreshing = ref(false);
const failed = ref(false);
const eco = ref({
  total: 0, active: 0, online: 0, listed: 0, online_hours: 2,
  updated_at: "", sites: [],
});
let timer = null;

/** 只放行 http/https —— 站点地址是「自报」的，不能想当然当可信。 */
function safeUrl(u) {
  const s = String(u || "");
  return /^https?:\/\//i.test(s) ? s : "";
}

function agoText(m) {
  const n = Number(m);
  if (!Number.isFinite(n) || n < 0) return "近期";
  if (n < 1) return "刚刚";
  if (n < 60) return `${n} 分钟前`;
  return `${Math.floor(n / 60)} 小时前`;
}

const onlineCount = computed(() => Number(eco.value.online ?? eco.value.total ?? 0));
const listedCount = computed(() => Number(eco.value.listed ?? (eco.value.sites || []).length ?? 0));
const onlineHours = computed(() => Number(eco.value.online_hours ?? eco.value.active_hours ?? 2));

async function load(silent = false) {
  if (silent) refreshing.value = true;
  else loading.value = true;
  try {
    const e = await apiGet("/api/ecosystem/stats");
    if (e && typeof e === "object") {
      eco.value = {
        total: 0, active: 0, online: 0, listed: 0,
        online_hours: 2, updated_at: "", sites: [], ...e,
      };
      failed.value = false;
    }
  } catch (err) {
    if (!silent) failed.value = true;
  } finally {
    loading.value = false;
    refreshing.value = false;
  }
}

onMounted(() => {
  load(false);
  timer = setInterval(() => load(true), 60000);
});
onUnmounted(() => {
  if (timer) clearInterval(timer);
});
</script>

<style scoped>
.eco-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; margin-bottom: 4px; }
.eco-intro { margin: 0 0 18px; font-size: var(--type-meta, 14px); color: var(--text-muted, #8a8f98); line-height: var(--leading-loose, 1.7); }
.eco-intro b { color: var(--text, #2c2c2c); font-weight: 600; }
.eco-refresh {
  flex: none; padding: 6px 14px; border-radius: 999px; cursor: pointer;
  font-size: var(--type-sm, 13px); font-family: inherit;
  color: var(--accent, #196ddd); background: var(--surface, #fff);
  border: 1px solid var(--border, #ececec);
}
.eco-refresh:hover:not(:disabled) { border-color: var(--accent, #196ddd); }
.eco-refresh:disabled { opacity: .6; cursor: default; }
.eco-loading { padding: 24px 0; color: var(--text-muted, #8a8f98); }
.eco-error { padding: 18px 20px; border: 1px solid var(--border, #ececec); border-radius: 12px; background: var(--surface, #fff); color: var(--text-muted, #8a8f98); font-size: var(--type-meta, 14px); }
.eco-error p { margin: 0 0 10px; }

.eco-summary {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}
.eco-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 18px 20px;
  border: 1px solid var(--border, #ececec);
  border-radius: 12px;
  background: var(--surface, #fff);
}
.eco-num {
  font-size: var(--type-3xl, 30px);
  font-weight: 800;
  line-height: var(--leading-tight, 1.1);
  color: var(--accent, #196ddd);
  letter-spacing: -.5px;
  font-variant-numeric: tabular-nums;
}
.eco-num-time small { font-size: var(--type-sm, 13px); font-weight: 500; letter-spacing: 0; }
.eco-label { font-size: var(--type-sm, 13px); color: var(--text-muted, #8a8f98); }

.eco-list-head { display: flex; align-items: baseline; justify-content: space-between; flex-wrap: wrap; gap: 4px 12px; margin: 0 0 10px; font-size: var(--type-meta, 14px); font-weight: 600; color: var(--text, #2c2c2c); }
.eco-updated { font-size: var(--type-xs, 12px); font-weight: 400; color: var(--text-muted, #8a8f98); }

.eco-list { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 10px; }
.eco-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px 16px;
  border: 1px solid var(--border, #ececec);
  border-radius: 10px;
  background: var(--surface, #fff);
}
.eco-main { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 10px; }
.eco-url {
  font-size: var(--type-meta, 14px);
  color: var(--text, #2c2c2c);
  text-decoration: none;
  border-bottom: 1px dotted var(--border, #d5d5d5);
  word-break: break-all;
}
.eco-url:hover { color: var(--accent, #196ddd); }
.eco-anon { border-bottom: none; color: var(--text-muted, #9aa0a6); font-style: italic; }
.eco-tag {
  font-size: var(--type-2xs, 11px);
  color: var(--text-muted, #9aa0a6);
  background: var(--surface-2, #f7f8fa);
  border: 1px solid var(--border, #ececec);
  border-radius: 999px;
  padding: 1px 8px;
}
.eco-pulse {
  width: 8px; height: 8px; border-radius: 50%; margin-left: auto; flex: none;
  background: var(--success, #188038);
  box-shadow: 0 0 0 3px rgba(24, 128, 56, 0.14);
}
.eco-meta { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 12px; font-size: var(--type-xs, 12px); color: var(--text-muted, #9aa0a6); }
.eco-ago { color: var(--success, #188038); }
.eco-time { margin-left: auto; }

.eco-empty { font-size: var(--type-meta, 14px); color: var(--text-muted, #8a8f98); }
.eco-note {
  margin: 22px 0 0;
  padding: 14px 16px;
  font-size: var(--type-sm, 12.5px);
  line-height: var(--leading-loose, 1.7);
  color: var(--text-muted, #8a8f98);
  background: var(--surface-2, #f7f8fa);
  border: 1px solid var(--border, #ececec);
  border-radius: 10px;
}
.eco-note b { color: var(--text-muted); }

@media (max-width: 560px) {
  .eco-time { margin-left: 0; width: 100%; }
}
</style>
