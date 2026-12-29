// v7.4.0 收藏 / 稍后读：服务端 ReaderAction 存储（登录按账号跨设备合并，匿名按 reader_token）。
// 模块级响应式集合：卡片 / 文章页 / 收藏页共享同一份状态，一次拉取、处处同步。
// 接口失败时静默降级（收藏不可用不影响阅读主流程）；写操作失败由调用方 toastErr。
import { reactive } from "vue";
import { apiGet, apiPost } from "./api.js";
import { toastErr } from "./toast.js";

export const favState = reactive({ loaded: false, slugs: [], items: [] });

export async function initFavorites(force = false) {
  if (favState.loaded && !force) return;
  try {
    const d = await apiGet("/api/favorites");
    favState.items = d && Array.isArray(d.items) ? d.items : [];
    favState.slugs = favState.items.map((it) => it.slug);
    favState.loaded = true;
  } catch (e) { /* 静默：未登录 / 离线时收藏集合为空，不阻塞页面 */ }
}

export function isFav(slug) {
  return !!slug && favState.slugs.indexOf(slug) >= 0;
}

// 文章详情接口自带 favorited 真值：补齐集合，避免首次加载时序导致的按钮闪烁
export function syncFav(slug, on) {
  if (!slug) return;
  if (on && !isFav(slug)) favState.slugs = [...favState.slugs, slug];
  if (!on && isFav(slug)) {
    favState.slugs = favState.slugs.filter((s) => s !== slug);
    favState.items = favState.items.filter((it) => it.slug !== slug);
  }
}

export async function toggleFav(slug) {
  if (!slug) return false;
  const on = isFav(slug);
  try {
    const d = await apiPost(`/api/post/${encodeURIComponent(slug)}/favorite`, {
      action: on ? "remove" : "add",
    });
    const now = !!(d && d.favorited);
    if (now) {
      if (!isFav(slug)) favState.slugs = [...favState.slugs, slug];
      // 拉一次最新列表（带标题 / 摘要 / 收藏时间），收藏页可直接渲染
      initFavorites(true);
    } else {
      favState.slugs = favState.slugs.filter((s) => s !== slug);
      favState.items = favState.items.filter((it) => it.slug !== slug);
    }
    return now;
  } catch (e) {
    toastErr(e && e.message ? e.message : "收藏操作失败，请重试");
    return on;
  }
}
