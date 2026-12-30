// 路由表
import { createRouter, createWebHistory } from "vue-router";

const routes = [
  { path: "/", name: "home", component: () => import("./views/HomeView.vue") },
  { path: "/post/:slug", name: "post", component: () => import("./views/PostView.vue") },
  { path: "/category/:slug", name: "category", component: () => import("./views/CategoryView.vue") },
  { path: "/tag/:slug", name: "tag", component: () => import("./views/TagView.vue") },
  { path: "/archive", name: "archive", component: () => import("./views/ArchiveView.vue") },
  // v7.9.0：年度回顾已并入 /stats 单页（原 /annual 独立页删除），旧链接重定向保留可达
  { path: "/annual", redirect: "/stats" },
  { path: "/stats", name: "stats", component: () => import("./views/StatsView.vue") },
  // v7.10.0 随机漫游：拉 /api/random 后 replace 到文章页（不在历史里留中间态）
  { path: "/random", name: "random", component: () => import("./views/RandomView.vue") },
  { path: "/about", name: "about", component: () => import("./views/AboutView.vue") },
  { path: "/ecosystem", name: "ecosystem", component: () => import("./views/EcosystemView.vue") },
  { path: "/gallery", name: "gallery", component: () => import("./views/GalleryView.vue") },
  { path: "/album/:slug", name: "album", component: () => import("./views/AlbumView.vue") },
  { path: "/links", name: "links", component: () => import("./views/LinksView.vue") },
  { path: "/square", name: "square", component: () => import("./views/SquareView.vue") },
  { path: "/social", name: "social", component: () => import("./views/SocialView.vue") },
  { path: "/series", name: "series", component: () => import("./views/SeriesView.vue") },
  { path: "/series/:slug", name: "series-detail", component: () => import("./views/SeriesDetailView.vue") },
  { path: "/tags/hot", name: "hot-tags", component: () => import("./views/HotTagsView.vue") },
  { path: "/guestbook", name: "guestbook", component: () => import("./views/GuestbookView.vue") },
  { path: "/unsubscribe", name: "unsubscribe", component: () => import("./views/UnsubscribeView.vue") },
  { path: "/search", name: "search", component: () => import("./views/SearchView.vue") },
  { path: "/login", name: "login", component: () => import("./views/LoginView.vue") },
  { path: "/register", name: "register", component: () => import("./views/RegisterView.vue") },
  { path: "/docs", name: "docs", component: () => import("./views/DocsView.vue") },
  // v7.4.0 主动互动：收藏（稍后读） / 读者榜
  { path: "/favorites", name: "favorites", component: () => import("./views/FavoritesView.vue") },
  { path: "/leaderboard", name: "leaderboard", component: () => import("./views/LeaderboardView.vue") },
  // v5.3.0 订阅入口页：/feed 是 SPA 路由（nginx 的 location / 兜底给 index.html），
  // 而 /feed.xml / /feed.atom 是 Flask 的精确匹配 —— 两者不冲突，也不用改 nginx。
  { path: "/feed", name: "feed", component: () => import("./views/SubscribeView.vue") },
  { path: "/:pathMatch(.*)*", redirect: "/" },
];

export default createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior() { return { top: 0 }; },
});
