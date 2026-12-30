<template>
  <!-- v3.20.0 a11y：跳到正文（skip link）。
       键盘用户按 Tab 时的第一个焦点就是它，不必再穿过整条导航 + 抽屉菜单才到内容。
       视觉上默认移出屏幕，获得焦点时浮出（见 .skip-link 样式）。 -->
  <a class="skip-link" href="#main-content" @click.prevent="focusMain">{{ t('skip_to_content') }}</a>
  <div class="reading-progress" id="reading-progress"></div>
  <!-- v2.6.0 mobile 抽屉式导航 -->
  <div class="drawer-mask" :class="{show: drawerOpen}" @click="drawerOpen = false"></div>
  <aside ref="drawerRef" class="drawer" :class="{open: drawerOpen}" :aria-label="t('nav_menu')" :aria-modal="drawerOpen ? 'true' : undefined" :role="drawerOpen ? 'dialog' : undefined">
    <div class="drawer-head">
      <router-link class="drawer-logo" to="/" @click="drawerOpen = false"><img v-if="state.site.site_logo" class="logo-img" :src="state.site.site_logo" alt="" />{{ state.site.site_name || state.site.site_title || t('blog') }}</router-link>
      <button class="drawer-close" type="button" :aria-label="t('close_menu')" @click="drawerOpen = false">×</button>
    </div>
    <nav class="drawer-nav">
      <router-link to="/" @click="drawerOpen = false"><span class="nav-emoji">🏠</span>{{ t('home') }}</router-link>
      <router-link to="/archive" @click="drawerOpen = false"><span class="nav-emoji">🗂️</span>{{ t('archive') }}</router-link>
      <router-link to="/stats" @click="drawerOpen = false"><span class="nav-emoji">📊</span>{{ t('stats') }}</router-link>
      <router-link to="/random" @click="drawerOpen = false"><span class="nav-emoji">🎲</span>{{ t('random') }}</router-link>
      <router-link to="/about" @click="drawerOpen = false"><span class="nav-emoji">ℹ️</span>{{ t('about') }}</router-link>
      <router-link to="/ecosystem" @click="drawerOpen = false"><span class="nav-emoji">🌐</span>{{ t('ecosystem') }}</router-link>
      <router-link to="/gallery" @click="drawerOpen = false"><span class="nav-emoji">🖼️</span>{{ t('gallery') }}</router-link>
      <router-link to="/links" @click="drawerOpen = false"><span class="nav-emoji">🤝</span>{{ t('links') }}</router-link>
      <router-link to="/square" @click="drawerOpen = false"><span class="nav-emoji">💬</span>{{ t('circle') }}</router-link>
      <router-link to="/social" @click="drawerOpen = false"><span class="nav-emoji">🔗</span>{{ t('social') }}</router-link>
      <router-link to="/series" @click="drawerOpen = false"><span class="nav-emoji">📚</span>{{ t('series') }}</router-link>
      <router-link to="/tags/hot" @click="drawerOpen = false"><span class="nav-emoji">🔥</span>{{ t('hot_tags') }}</router-link>
      <router-link to="/docs" @click="drawerOpen = false"><span class="nav-emoji">📖</span>{{ t('docs') }}</router-link>
      <router-link to="/guestbook" @click="drawerOpen = false"><span class="nav-emoji">📝</span>{{ t('guestbook') }}</router-link>
      <router-link to="/favorites" @click="drawerOpen = false"><span class="nav-emoji">⭐</span>{{ t('favorites') }}</router-link>
      <router-link to="/leaderboard" @click="drawerOpen = false"><span class="nav-emoji">🏆</span>{{ t('leaderboard') }}</router-link>
      <!-- v4.1.0：多条外部入口收进「🧰 工具箱」下拉（避免平铺撑破 nowrap 导航） -->
      <div v-if="siteEntries.length" class="nav-toolbox nav-toolbox--drawer">
        <button type="button" class="site-toolbox-toggle" aria-haspopup="true" :aria-expanded="toolboxOpen" @click="openToolbox"><span class="nav-emoji">🧰</span>{{ t('toolbox') }} <span class="toolbox-caret">▾</span></button>
        <div v-if="toolboxOpen" class="toolbox-menu">
          <a v-for="e in siteEntries" :key="'drawer-' + e.url" class="site-entry-link" :href="e.url" target="_blank" rel="noopener" @click="drawerOpen = false"><span class="nav-emoji">{{ e.icon }}</span>{{ e.label }}</a>
        </div>
      </div>
      <!-- v3.9.0 M2：插件导航入口（结构化 <a>，不用 v-html） -->
      <template v-for="ni in pluginNav" :key="'drawer-' + ni.label">
        <a :href="ni.href || ni.to" class="plugin-nav-link" @click="drawerOpen = false"><span v-if="ni.icon" class="nav-emoji">{{ ni.icon }}</span>{{ ni.label }}</a>
      </template>
    </nav>
    <div class="drawer-foot">
      <template v-if="state.user">
        <span class="drawer-user">👤 {{ state.user.username }}</span>
        <a v-if="state.user.is_admin" class="drawer-link" href="/admin" @click="drawerOpen = false">🛠️ {{ t('admin') }}</a>
        <a v-else class="drawer-link" href="/admin/post/new" @click="drawerOpen = false">✏️ {{ t('write') }}</a>
        <a class="drawer-link" href="#" @click.prevent="doLogout">{{ t('logout') }}</a>
      </template>
      <template v-else>
        <router-link class="drawer-link" to="/login" @click="drawerOpen = false">{{ t('login') }}</router-link>
        <router-link class="drawer-link" to="/register" @click="drawerOpen = false">{{ t('register') }}</router-link>
      </template>
      <button class="drawer-link drawer-theme" type="button" @click="toggleTheme(); drawerOpen = false">{{ t('theme') }}：{{ themeIcon }}</button>
      <button class="drawer-link drawer-lang" type="button" @click="toggleLang(); drawerOpen = false">{{ state.lang === 'en' ? '中文' : 'EN' }}</button>
    </div>
  </aside>

  <header class="site-header">
    <div class="container header-inner">
      <button ref="hamburgerRef" class="hamburger" type="button" :aria-label="t('open_menu')" @click="drawerOpen = true">☰</button>
      <router-link class="logo" to="/" @click="drawerOpen = false"><img v-if="state.site.site_logo" class="logo-img" :src="state.site.site_logo" alt="" />{{ state.site.site_name || state.site.site_title }}</router-link>
      <nav>
        <router-link to="/"><span class="nav-emoji">🏠</span>{{ t('home') }}</router-link>
        <router-link to="/archive"><span class="nav-emoji">🗂️</span>{{ t('archive') }}</router-link>
        <router-link to="/stats"><span class="nav-emoji">📊</span>{{ t('stats') }}</router-link>
        <router-link to="/tags/hot"><span class="nav-emoji">🔥</span>{{ t('hot_tags') }}</router-link>
        <router-link to="/links"><span class="nav-emoji">🤝</span>{{ t('links') }}</router-link>
        <router-link to="/square"><span class="nav-emoji">💬</span>{{ t('circle') }}</router-link>
        <router-link to="/guestbook"><span class="nav-emoji">📝</span>{{ t('guestbook') }}</router-link>
        <!-- v4.1.0：外站入口（「工具箱」）。⚠️ 与下面的「更多」是**两回事**：
             这里的条目是外部域名，必须带 target=_blank + rel=noopener，
             因此类名固定为 .site-entry-link（tests/test_nav_entries_v4_1.py 守着这条）。 -->
        <div v-if="siteEntries.length" class="nav-toolbox" @mouseenter="openToolbox" @mouseleave="closeToolbox" @keydown.esc="closeToolbox">
          <button type="button" class="site-toolbox-toggle" aria-haspopup="true" :aria-expanded="toolboxOpen" @click="openToolbox"><span class="nav-emoji">🧰</span>{{ t('toolbox') }} <span class="toolbox-caret">▾</span></button>
          <div v-if="toolboxOpen" class="toolbox-menu">
            <a v-for="e in siteEntries" :key="'desk-' + e.url" class="site-entry-link" :href="e.url" target="_blank" rel="noopener" @click="closeToolbox"><span class="nav-emoji">{{ e.icon }}</span>{{ e.label }}</a>
          </div>
        </div>
        <!-- v4.7.0 顶栏瘦身：原 13 项在英文下约需 1550px，1440 屏装不下。
             保留 7 项高频入口，站内次要页（系列/文档/关于/社交/游戏）收进「⋯ 更多」。
             「回顾」已并入 /stats 的年度回顾区块，故不再单列。
             ⚠️ 站内链接用 .more-link（不是 .site-entry-link）—— 后者的语义是
             「外域链接」，带 target/noopener，混用会被测试判为外链写法不合规。 -->
        <div class="nav-toolbox nav-more" @mouseenter="openMore" @mouseleave="closeMore" @keydown.esc="closeMore">
          <button type="button" class="site-toolbox-toggle" aria-haspopup="true" :aria-expanded="moreOpen" @click="openMore"><span class="nav-emoji">⋯</span>{{ t('more') }} <span class="toolbox-caret">▾</span></button>
          <div v-if="moreOpen" class="toolbox-menu">
            <router-link to="/series" class="more-link" @click="closeMore"><span class="nav-emoji">📚</span>{{ t('series') }}</router-link>
            <router-link to="/random" class="more-link" @click="closeMore"><span class="nav-emoji">🎲</span>{{ t('random') }}</router-link>
            <router-link to="/docs" class="more-link" @click="closeMore"><span class="nav-emoji">📖</span>{{ t('docs') }}</router-link>
            <router-link to="/about" class="more-link" @click="closeMore"><span class="nav-emoji">ℹ️</span>{{ t('about') }}</router-link>
            <router-link to="/ecosystem" class="more-link" @click="closeMore"><span class="nav-emoji">🌐</span>{{ t('ecosystem') }}</router-link>
            <router-link to="/gallery" class="more-link" @click="closeMore"><span class="nav-emoji">🖼️</span>{{ t('gallery') }}</router-link>
            <router-link to="/social" class="more-link" @click="closeMore"><span class="nav-emoji">🔗</span>{{ t('social') }}</router-link>
            <router-link to="/favorites" class="more-link" @click="closeMore"><span class="nav-emoji">⭐</span>{{ t('favorites') }}</router-link>
            <router-link to="/leaderboard" class="more-link" @click="closeMore"><span class="nav-emoji">🏆</span>{{ t('leaderboard') }}</router-link>
            <template v-for="ni in pluginNav" :key="'more-' + ni.label">
              <a :href="ni.href || ni.to" class="plugin-nav-link more-link" @click="closeMore"><span v-if="ni.icon" class="nav-emoji">{{ ni.icon }}</span>{{ ni.label }}</a>
            </template>
          </div>
        </div>
        <template v-if="state.user">
          <span class="nav-user">
            👤 {{ state.user.username }}
            <span v-if="state.user.is_admin"><a href="/admin">{{ t('admin') }}</a></span>
            <span v-else><a href="/admin/post/new">✏️ {{ t('write') }}</a></span>
          </span>
          <div class="nav-bell">
            <!-- v5.11.2 a11y：原实现是裸 div @click，键盘/读屏完全打不开通知面板。
                 触发改用真 button（继承全局实色 focus 环），面板留作兄弟节点，
                 保证交互元素不再嵌套在 role=button 容器里。 -->
            <button type="button" class="nav-bell-trigger"
                    :aria-label="t('notifications') + (notifUnread ? '（' + notifUnread + ' ' + t('unread') + '）' : '')"
                    :aria-expanded="showNotifPanel" aria-haspopup="true"
                    @click="toggleNotifPanel">
              🔔<span v-if="notifUnread" class="bell-badge">{{ notifUnread > 99 ? '99+' : notifUnread }}</span>
            </button>
            <div v-if="showNotifPanel" class="notif-panel">
              <div class="notif-head">
                <span>{{ t('notifications') }}（{{ notifUnread }} {{ t('unread') }}）</span>
                <a v-if="notifUnread" href="#" @click.prevent="markAllNotifRead">{{ t('all_read') }}</a>
              </div>
              <div v-if="notifList.length" class="notif-list">
                <a v-for="n in notifList" :key="n.id" class="notif-item" :class="{unread: !n.is_read}" :href="n.link || '#'" @click.prevent="openNotif(n)">
                  <span class="notif-time">{{ n.created_at }}</span>
                  <span class="notif-text">{{ n.content }}</span>
                </a>
              </div>
              <p v-else class="notif-empty">{{ t('no_notifications') }}</p>
            </div>
          </div>
          <a href="#" @click.prevent="doLogout">{{ t('logout') }}</a>
        </template>
        <template v-else>
          <router-link to="/login">{{ t('login') }}</router-link>
          <router-link to="/register">{{ t('register') }}</router-link>
        </template>
        <button class="lang-toggle" type="button" @click="toggleLang" :title="t('switch_lang')">{{ state.lang === 'en' ? '中' : 'EN' }}</button>
        <button class="theme-toggle" type="button" :aria-label="t('toggle_theme')" @click="toggleTheme">{{ themeIcon }}</button>
      </nav>
    </div>
  </header>

  <!-- 站点公告（后台可配置，可关闭） -->
  <div v-if="announcements.length" class="ann-wrap">
    <div v-for="a in announcements" :key="a.id" class="ann-bar" :class="'ann-' + a.level">
      <span v-html="a.content"></span>
      <button v-if="a.dismissible" class="ann-close" type="button" :aria-label="t('close')" @click="dismissAnn(a.id)">✕</button>
    </div>
  </div>

  <!-- 浏览器便签：后台可编辑，点 × 关闭（本次会话不再显示） -->
  <div v-if="state.site.site_note && !noteClosed" class="site-note">
    <span class="site-note-text">{{ state.site.site_note }}</span>
    <button class="site-note-close" type="button" :aria-label="t('close_note')" @click="noteClosed = true">✕</button>
  </div>

  <!-- 大框架：统一框住公告/便签/正文/页脚（v3.1.0，视觉与后台 .section-box 一致） -->
  <!-- 文档页（/docs）内容极宽，用 site-frame--wide 打破 1100px 限宽并放开裁剪，否则三栏布局被压窄、右侧「本页目录」被媒体查询隐藏 -->
  <div class="site-frame" :class="{ 'site-frame--wide': $route.name === 'docs' }">
    <div class="site-frame-body" :class="{ 'has-sidebar': pluginSidebar.length && $route.name !== 'docs' }">
      <!-- v3.20.0 a11y：skip-link 的落点。tabindex="-1" 让它可被脚本聚焦
           （但仍不进入 Tab 顺序，避免多一个停留点）。 -->
      <main class="site-frame-inner" id="main-content" tabindex="-1">
        <!-- v5.12.0 N2：面包屑。最后一级不可点并带 aria-current，前级可点回退。 -->
        <nav v-if="crumbItems.length" class="breadcrumb" aria-label="面包屑">
          <router-link to="/">{{ t('home') }}</router-link>
          <span class="bc-sep" aria-hidden="true">/</span>
          <template v-for="(c, i) in crumbItems" :key="c.label + i">
            <router-link v-if="c.to" :to="c.to">{{ c.label }}</router-link>
            <span v-else class="bc-current" aria-current="page">{{ c.label }}</span>
            <span v-if="i < crumbItems.length - 1" class="bc-sep" aria-hidden="true">/</span>
          </template>
        </nav>
        <router-view v-slot="{ Component }">
          <!-- v3.17.0：路由过渡（淡入上移；prefers-reduced-motion 下自动降级为瞬时） -->
          <Transition name="page" mode="out-in">
            <component :is="Component" :key="$route.path" />
          </Transition>
        </router-view>
      </main>
      <!-- v3.9.0 M2：插件侧栏槽位（结构化 <a>，不用 v-html） -->
      <aside class="plugin-sidebar" v-if="pluginSidebar.length && $route.name !== 'docs'">
        <p class="plugin-sidebar-title">{{ t('plugin_sidebar') }}</p>
        <a v-for="si in pluginSidebar" :key="si.label" class="plugin-sidebar-link"
           :href="si.href || si.to" target="_blank" rel="noopener">{{ si.icon ? si.icon + ' ' : '' }}{{ si.label }}</a>
      </aside>
    </div>

    <footer class="site-footer">
      <!-- v4.7.5：当前在线访客（近 10 分钟独立 IP）—— 放页脚而不是首页：
           页脚是全站统一的浅色背景区，明暗主题都自适应；首页首屏是壁纸层，
           文字颜色要单独适配，放页脚省事也更稳。 -->
      <p v-if="onlineCount > 0" class="site-footer-online">
        <span class="sfo-dot" aria-hidden="true"></span>{{ t('online_count', { n: onlineCount }) }}
      </p>
      <p>{{ state.site.footer_text }}</p>
      <!-- v5.3.0 订阅入口：页脚是全站唯一的常驻区，别人想订阅本站只会来这里找。
           跳 /feed 页而不是直接链 /feed.xml —— 直接打开 XML 在多数浏览器里是一屏源码，
           访客看不懂也不知道还能选 Atom。 -->
      <p class="site-footer-rss">
        <router-link to="/feed">{{ t('rss_entry') }}</router-link>
      </p>
      <p v-if="state.site.beian_code">
        <a href="https://beian.miit.gov.cn" target="_blank" rel="noopener">{{ state.site.beian_code }}</a>
      </p>
      <!-- v5.4.5 自定义页脚代码（后台「站点设置 → 自定义页脚代码」，仅超管可写）。
           内容由 store.js 的 injectFooterCode() 用原生 DOM 写入并重建 <script>，
           所以这里**必须保持空元素**、也不要改成 v-html（那样脚本不会执行）。 -->
      <div id="site-footer-code"></div>
      <div v-if="pluginFooter.length" class="plugin-footer-cards">
        <a v-for="c in pluginFooter" :key="c.id" class="plugin-footer-card"
           :href="c.link || '#'" target="_blank" rel="noopener">
          <strong v-if="c.title">{{ c.title }}</strong>
          <span v-if="c.text">{{ c.text }}</span>
          <span v-if="c.link_text" class="plugin-footer-link">{{ c.link_text }}</span>
        </a>
      </div>
      <!-- v3.9.0 M3：插件 html 富文本（DOMPurify 消毒后渲染） -->
      <template v-if="pluginHtml.length">
        <div v-for="h in pluginHtml" :key="h.slug" class="plugin-html" v-html="sanitizeHtml(h.html)"></div>
      </template>
    </footer>

    <!-- v3.9.0 M3：插件远程预构建组件（仅同源 /static/plugins/ 资源） -->
    <div v-if="Object.keys(remoteDefs).length" class="plugin-remote">
      <component :is="remoteDefs[name]" v-for="name in Object.keys(remoteDefs)" :key="name" />
    </div>
  </div>

  <button id="back-to-top" :title="t('back_to_top')" :aria-label="t('back_to_top')" @click="scrollTop">↑</button>
</template>

<script setup>
import { onMounted, onBeforeUnmount, ref, h, reactive, computed, watch, nextTick } from "vue";
import { useRouter, useRoute } from "vue-router";
import { state, initSite, logout, t, setLang, applyActiveTheme } from "./store.js";
import { toast } from "./lib/toast.js";
import { apiPost, apiGet } from "./lib/api.js";
import { sanitizeHtml } from "./lib/sanitize.js";
import { subscribeRealtime } from "./lib/realtime.js";
const themeIcon = ref("🌙");
const noteClosed = ref(false);
const drawerOpen = ref(false);  // v2.6.0 mobile 抽屉开关

// ---------- v5.12.0 导航不迷路 ----------
// 线上实测：Vue Router 4 已自动给 exact-active 的 RouterLink 注入 aria-current="page"
// （首页 4 个），抽屉也有 14 个入口 —— 真缺口是「我在哪」的可见层级与键盘可达。
const route = useRoute();
const drawerRef = ref(null);
const hamburgerRef = ref(null);
const CRUMB_LABELS = {
  archive: "归档", stats: "统计", annual: "年度", about: "关于",
  ecosystem: "生态", gallery: "相册", links: "友链", square: "博客圈",
  social: "社交", series: "系列", tags: "标签", docs: "文档",
  guestbook: "留言", search: "搜索", post: "文章", login: "登录",
  register: "注册", hot: "热门", album: "相册", random: "随机漫游",
};
// 只取栏目级路径：/post/<slug> 与 /series/<slug> 停在「文章 / 系列」，
// 不把长 slug 塞进面包屑，也不依赖文章标题数据、不发额外请求。
const crumbItems = computed(() => {
  const segs = route.path.split("/").filter(Boolean);
  if (!segs.length) return [];
  const keep = (segs[0] === "post" || segs[0] === "series") ? segs.slice(0, 1) : segs.slice(0, 2);
  let acc = "";
  return keep.map((raw, i) => {
    acc += "/" + raw;
    return {
      label: CRUMB_LABELS[raw] || decodeURIComponent(raw),
      to: i === keep.length - 1 ? "" : acc,
    };
  });
});
function onDrawerKey(e) {
  if (!drawerOpen.value) return;
  if (e.key === "Escape") { drawerOpen.value = false; return; }
  if (e.key !== "Tab") return;
  const root = drawerRef.value;
  if (!root) return;
  const items = Array.from(root.querySelectorAll(
    'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])'
  )).filter(el => el.offsetParent !== null);
  if (!items.length) return;
  const first = items[0], last = items[items.length - 1];
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
}
watch(drawerOpen, async (open) => {
  if (open) {
    await nextTick();
    const el = (drawerRef.value && drawerRef.value.querySelector(".drawer-close")) || drawerRef.value;
    if (el && el.focus) el.focus();
    document.addEventListener("keydown", onDrawerKey);
  } else {
    document.removeEventListener("keydown", onDrawerKey);
    if (hamburgerRef.value && hamburgerRef.value.focus) hamburgerRef.value.focus();
  }
});
onBeforeUnmount(() => document.removeEventListener("keydown", onDrawerKey));
const announcements = ref([]);
const pluginFooter = ref([]);  // v3.9.0 插件页脚卡片
const pluginNav = ref([]);     // v3.9.0 M2 插件导航入口
const pluginSidebar = ref([]); // v3.9.0 M2 插件侧栏入口

// ---------- v4.7.5 当前在线访客（页脚徽标） ----------
// 数据来自 `/api/stats/online`（近 10 分钟独立 IP 数，**近似值**）。
// 每 60 秒拉一次；页面隐藏时跳过（省流量，也省得在后台标签页一直打接口）。
const onlineCount = ref(0);
let _onlineTimer = null;
async function refreshOnline() {
  try {
    const d = await apiGet("/api/stats/online");
    onlineCount.value = Number(d && d.online) || 0;
  } catch (e) { /* 静默：在线数只是个锦上添花的小徽标，取不到就不显示 */ }
}
function startOnlineTimer() {
  stopOnlineTimer();
  refreshOnline();
  _onlineTimer = setInterval(() => {
    if (typeof document !== "undefined" && document.hidden) return;
    refreshOnline();
  }, 60000);
}
function stopOnlineTimer() {
  if (_onlineTimer) { clearInterval(_onlineTimer); _onlineTimer = null; }
}

// ---------- v5.14.0 实时推送（SSE，不可用时降级轮询） ----------
// 一条 SSE 连接同时带来三件事：在线人数、站内通知、后台待审数（管理员）。
// 前端只有这一个订阅点 —— 浏览器同源并发连接有限，后端每条连接又独占一个线程，
// 所以不按组件拆订阅，统一在这里收口。
let unsubRealtime = null;
let _notifPollTimer = null;

// 降级模式的通知轮询：SSE 正常时完全不需要，故只在 mode === "polling" 时开。
// 间隔 60 秒而不是更短：这是「退而求其次」的路径，宁可慢一点也不给没线程的服务器加压。
function startNotifPollTimer() {
  if (_notifPollTimer) return;
  _notifPollTimer = setInterval(() => {
    if (typeof document !== "undefined" && document.hidden) return;
    loadNotifs();
  }, 60000);
}
function stopNotifPollTimer() {
  if (_notifPollTimer) { clearInterval(_notifPollTimer); _notifPollTimer = null; }
}

function onRealtimeMode(mode) {
  if (mode === "sse") {
    // 实时通道已建立：停掉两个轮询，避免同一份数据两路拉取
    stopOnlineTimer();
    stopNotifPollTimer();
    return;
  }
  // off：标签页在后台，什么都不用做（可见时会重连）
  // polling：连接超限 / 浏览器不支持 / 站主关闭了开关 → 回到原来的轮询节奏
  if (mode === "polling") {
    startOnlineTimer();
    startNotifPollTimer();
  }
}

function onRealtimeOnline(d) {
  const n = Number(d && d.online);
  if (Number.isFinite(n)) onlineCount.value = n;
}

function onRealtimeNotification(n) {
  if (!state.user || !n) return;
  if (typeof n.unread === "number") notifUnread.value = n.unread;
  else notifUnread.value = Math.min(99, notifUnread.value + 1);
  // 面板开着就顺手插到最前面（用户正在看这个列表，不该等下次手动刷新）
  if (showNotifPanel.value && Array.isArray(notifList.value)) {
    notifList.value = [{
      id: n.id,
      content: n.content,
      link: n.link || "",
      is_read: false,
      created_at: n.created_at || "",
    }, ...notifList.value].slice(0, 20);
  }
  toast("收到一条新通知", "success");
}
const pluginHtml = ref([]);    // v3.9.0 M3 插件富文本（已消毒渲染）
// v4.1.0：多条自定义外链入口，**统一收进「🧰 工具箱」下拉**。
// 为什么不逐条平铺：导航栏是 `flex-wrap: nowrap`（global.css），条目多了会横向撑破
// 而不是换行 —— 收进下拉后，加 10 条入口也只占导航栏 1 个位置。
// 后端已过滤掉非 http/https 的地址，这里只做判空兜底；外域一律新窗口 + noopener。
const siteEntries = computed(() => {
  const list = Array.isArray(state.site.entries) ? state.site.entries : [];
  // 后端还没升到 v4.1.0（或前端拿到的是旧缓存）时，退回 v4.0.0 的单入口字段。
  const single = state.site.entry;
  const source = list.length
    ? list
    : (single && single.enabled && single.url ? [single] : []);
  return source
    .filter((e) => e && e.url)
    .map((e) => ({
      url: e.url,
      // v4.8.1：英文界面优先用条目自己配的英文名（后台「导航入口」可填），
      // 没配就回退中文名 —— 这样既有配置不会突然变空。
      label: (state.lang === "en" && e.label_en) ? e.label_en : (e.label || t("toolbox")),
      icon: e.icon || "🧰",
    }));
});
const toolboxOpen = ref(false);
// v4.7.1 修「点开更多后鼠标一移开菜单就没了」：
//   根因是 `.toolbox-menu` 的 `margin:6px 0 0` 在容器与菜单间留出一段**不属于容器**的
//   空隙，鼠标穿过时触发容器 mouseleave；且 mouseleave 不可逆，关掉就再也回不去。
//   CSS 侧已把 margin 归零（间隙改由菜单自身 padding 提供）。
//   这里再把开关语义收敛成**幂等的「确保打开」**，而不是取反：
//   若保留 toggle，鼠标移上去（mouseenter 已开）再点击就会把它关掉 —— 用户看到的是
//   「点一下开了、又点一下没了」，比原 bug 更迷惑。
const openToolbox = () => { toolboxOpen.value = true; };
const closeToolbox = () => { toolboxOpen.value = false; };
// v4.7.0 顶栏「⋯ 更多」下拉（桌面顶栏专用；抽屉里仍平铺全部入口）
const moreOpen = ref(false);
const openMore = () => { moreOpen.value = true; };
const closeMore = () => { moreOpen.value = false; };
// v3.9.0 M3 远程预构建组件注册表：name -> 组件定义（由 widget.js 经 window.__pluginRegister 注入）
const remoteDefs = reactive({});
const router = useRouter();

// v3.9.0 M3：把 Vue 运行时（h）与远程组件注册入口暴露给插件预构建 JS。
window.__vueH = h;
window.__pluginRegister = (name, def) => { remoteDefs[name] = def; };

// v3.9.0 M3：仅加载同源 /static/plugins/ 下的远程组件脚本（防止任意外链注入）。
function loadRemoteComponent(url) {
  if (!url || !url.startsWith("/static/plugins/")) return;
  const s = document.createElement("script");
  s.src = url;
  s.async = true;
  s.onerror = () => console.warn("[插件] 远程组件加载失败：", url);
  document.head.appendChild(s);
}
// 站内通知（A4）
const notifUnread = ref(0);
const notifList = ref([]);
const showNotifPanel = ref(false);

async function loadNotifs() {
  if (!state.user) { notifUnread.value = 0; notifList.value = []; return; }
  try {
    const d = await apiGet("/api/notifications");
    notifUnread.value = d.unread || 0;
    notifList.value = d.items || [];
  } catch (e) { toast("通知加载失败，请稍后重试", "danger"); }
}
function toggleNotifPanel() {
  showNotifPanel.value = !showNotifPanel.value;
  if (showNotifPanel.value) loadNotifs();
}
async function openNotif(n) {
  if (!n.is_read) {
    try { await apiPost(`/api/notification/${n.id}/read`, {}); n.is_read = true; notifUnread.value = Math.max(0, notifUnread.value - 1); } catch (e) { toast("标记已读失败，请稍后重试", "danger"); }
  }
  showNotifPanel.value = false;
  if (n.link) { location.href = n.link; }
}
async function markAllNotifRead() {
  // v5.11.2：原实现空 catch，请求失败时红点不消失、列表不变且零提示，
  // 用户会以为没点中而反复点击。与单条标记已读 / 加载失败保持同一反馈口径。
  try { await apiPost("/api/notifications/read-all", {}); notifList.value.forEach(n => n.is_read = true); notifUnread.value = 0; }
  catch (e) { toast("标记全部已读失败，请稍后重试", "danger"); }
}

function dismissAnn(id) {
  announcements.value = announcements.value.filter((a) => a.id !== id);
}

// 访问埋点：每次路由切换上报一次（后台页面跳过）
function trackVisit(to) {
  const path = to.path || window.location.pathname || "/";
  if (path.startsWith("/admin")) return;
  // v3.17.3：上报 document.referrer（仅真实入口有值；后端只保留 origin 存储）
  const ref = document.referrer || "";
  apiPost("/api/stats/visit", { path, referrer: ref }).catch(() => {});
}
router.afterEach((to) => trackVisit(to));

// v3.17.0：手势导航 / 彩蛋 生命周期清理
// v3.20.0：一并清掉滚动/尺寸监听（原先只清手势与彩蛋）。
// 说明：App.vue 是**根组件**，SPA 内导航时不会卸载，所以这两个监听
// 实际上活到整页结束、并非真实泄漏；但既然这里已有 onBeforeUnmount，
// 顺手收口更不容易被后人误认为「遗漏」。
onBeforeUnmount(() => {
  stopOnlineTimer();
  stopNotifPollTimer();
  if (unsubRealtime) { unsubRealtime(); unsubRealtime = null; }
  uninstallGestures();
  uninstallEasterEgg();
  window.removeEventListener("scroll", onScroll);
  window.removeEventListener("resize", onScroll);
});

// v3.20.0 a11y：skip-link 的目标聚焦
function focusMain() {
  const el = document.getElementById("main-content");
  if (!el) return;
  el.focus();
  el.scrollIntoView({ block: "start" });
}

// v3.17.0 手势导航：移动端从左缘右滑开抽屉、抽屉内左滑关闭（阈值 60px、纵向容差 50px）
let _gx = 0, _gy = 0;
function _onTouchStart(e) {
  const t = e.changedTouches && e.changedTouches[0];
  if (!t) return;
  _gx = t.clientX; _gy = t.clientY;
}
function _onTouchEnd(e) {
  const t = e.changedTouches && e.changedTouches[0];
  if (!t) return;
  const dx = t.clientX - _gx, dy = t.clientY - _gy;
  if (Math.abs(dx) < 60 || Math.abs(dy) > 50) return;
  if (!drawerOpen.value && _gx <= 24 && dx > 0) drawerOpen.value = true;
  else if (drawerOpen.value && dx < 0) drawerOpen.value = false;
}
function installGestures() {
  window.addEventListener("touchstart", _onTouchStart, { passive: true });
  window.addEventListener("touchend", _onTouchEnd, { passive: true });
}
function uninstallGestures() {
  window.removeEventListener("touchstart", _onTouchStart);
  window.removeEventListener("touchend", _onTouchEnd);
}

// v3.17.0 彩蛋：依次输入 llhhy 触发（输入框内不触发）
let _eggSeq = "";
function _onEggKey(e) {
  const el = e.target || {};
  const tag = el.tagName ? el.tagName.toLowerCase() : "";
  if (tag === "input" || tag === "textarea" || tag === "select" || el.isContentEditable) return;
  const ch = (e.key || "").toLowerCase();
  if (!/^[a-z]$/.test(ch)) return;
  _eggSeq = (_eggSeq + ch).slice(-5);
  if (_eggSeq === "llhhy") {
    _eggSeq = "";
    document.documentElement.classList.add("egg-pop");
    setTimeout(() => document.documentElement.classList.remove("egg-pop"), 1400);
    toast("✨ 你发现了彩蛋：llhhy", "success", 2200);
  }
}
function installEasterEgg() { window.addEventListener("keydown", _onEggKey); }
function uninstallEasterEgg() { window.removeEventListener("keydown", _onEggKey); }

function currentTheme() {
  return document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
}
function applyTheme(t) {
  document.documentElement.setAttribute("data-theme", t);
  themeIcon.value = t === "dark" ? "☀️" : "🌙";
  // v3.16.0 主题中心：应用当前主题包的亮/暗 token（含导航变量），覆盖默认暗色块，
  // 同时根治「内联 --nav-fg 覆盖导致暗色抽屉文字看不清」的历史问题。
  applyActiveTheme(t);
}
function toggleTheme() {
  const next = currentTheme() === "dark" ? "light" : "dark";
  applyTheme(next);
  try { localStorage.setItem("theme", next); } catch (e) {}
}

// 读取用户手动选择的主题（localStorage），无则返回 null（交由系统/后台默认决定）
function savedTheme() {
  try { return localStorage.getItem("theme"); } catch (e) { return null; }
}

// 系统深色偏好变化监听（仅当用户未手动选择主题时跟随系统，v3.1.0 修复）
let _darkMq = null;
function watchSystemTheme() {
  if (!window.matchMedia) return;
  _darkMq = window.matchMedia("(prefers-color-scheme: dark)");
  const handler = () => {
    // 用户手动选过主题则不再跟随系统，保持手动选择
    if (savedTheme()) return;
    applyTheme(_darkMq.matches ? "dark" : "light");
  };
  if (_darkMq.addEventListener) _darkMq.addEventListener("change", handler);
  else if (_darkMq.addListener) _darkMq.addListener(handler);
}

// v3.0.0 功能11：中英语言切换
function toggleLang() {
  setLang(state.lang === "en" ? "zh" : "en");
}

function scrollTop() { window.scrollTo({ top: 0, behavior: "smooth" }); }

async function doLogout() {
  // v5.11.2：logout() 失败时会自行 toast 并返回 false；此时不跳首页、不清抽屉，
  // 避免「界面显示已退出、刷新后仍是登录态」。
  if (!(await logout())) return;
  drawerOpen.value = false;
  router.push("/");
}

// 阅读进度条 + 回到顶部显示
// v5.8.0：旧实现每次 scroll 都写 bar.style.width（改 width 触发 layout）且
// 没有合帧；现改为 rAF 内只写 transform: scaleX（合成层，不触发 layout），
// 回顶按钮也从 display:none/block 硬切改成 .is-visible 的 opacity 过渡。
let _scrollRaf = 0;
function onScroll() {
  if (_scrollRaf) return;
  _scrollRaf = window.requestAnimationFrame(() => {
    _scrollRaf = 0;
    const h = document.documentElement;
    const scrolled = h.scrollTop || document.body.scrollTop;
    const total = (h.scrollHeight || document.body.scrollHeight) - h.clientHeight;
    const bar = document.getElementById("reading-progress");
    const top = document.getElementById("back-to-top");
    const ratio = total > 0 ? Math.min(1, Math.max(0, scrolled / total)) : 0;
    if (bar) bar.style.transform = "scaleX(" + ratio.toFixed(4) + ")";
    if (top) top.classList.toggle("is-visible", scrolled > 320);
  });
}

onMounted(async () => {
  startOnlineTimer();
  installGestures();
  installEasterEgg();
  await initSite();
  // v3.1.0 修复：initSite 内部 applyDefaultTheme 仅在「用户未手动选过主题」时设置 data-theme；
  // 若用户曾手动切到 dark（localStorage 有值），需在此据 localStorage 修正并同步图标，
  // 否则页面会停在 light，导致手机端汉堡菜单等暗色样式不生效（不随主题切换）。
  const saved = savedTheme();
  if (saved === "dark" || saved === "light") {
    applyTheme(saved);
  } else {
    applyTheme(currentTheme());
  }
  watchSystemTheme();
  try {
    const an = await apiGet("/api/announcements");
    announcements.value = an.items || [];
  } catch (e) { toast("公告加载失败，请稍后重试", "danger"); }
  loadNotifs();  // 加载站内通知未读数
  // v5.14.0 实时推送：先保留上方的轮询兜底，SSE 一旦 ready 会自动停掉轮询；
  // 若后端回 503（连接名额满 / 开关关闭）或浏览器无 EventSource，则停留在轮询模式。
  unsubRealtime = subscribeRealtime({
    onOnline: onRealtimeOnline,
    onNotification: onRealtimeNotification,
    onModeChange: onRealtimeMode,
  });
  // v3.9.0：插件系统（M0/M2/M3）— 拉取页脚/导航/侧栏/html/远程组件渲染数据
  try {
    const pd = await apiGet("/api/plugins");
    if (pd && pd.footer) pluginFooter.value = pd.footer;
    if (pd && pd.nav) pluginNav.value = pd.nav;
    if (pd && pd.sidebar) pluginSidebar.value = pd.sidebar;
    if (pd && pd.html) pluginHtml.value = pd.html;
    if (pd && Array.isArray(pd.remote_components)) {
      pd.remote_components.forEach((rc) => loadRemoteComponent(rc.url));
    }
  } catch (e) { toast("插件加载失败，请稍后重试", "danger"); }
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  onScroll();
});
// 路由切换后刷新通知（评论被@后能及时看到）
router.afterEach(() => { loadNotifs(); });
</script>

<style scoped>
/* v3.20.0 a11y：跳到正文链接。
   默认移出视口（不是 display:none —— 那样会从 Tab 顺序里消失，skip link 就失效了），
   获得键盘焦点时浮到左上角可见。 */
.skip-link {
  position: absolute;
  left: -9999px;
  top: 0;
  z-index: 9999;
  padding: 10px 16px;
  background: var(--accent, #196ddd);
  color: #fff;
  border-radius: 0 0 8px 0;
  font-size: var(--type-meta, 14px);
  text-decoration: none;
}
.skip-link:focus {
  left: 0;
  outline: 2px solid #fff;
  outline-offset: -3px;
}
/* v5.3.0 页脚订阅入口：页脚其余文字是 #999 的说明性灰色，
   这条是**可点入口**，要跟它们区分开 —— 用主色 + 稍大字号。 */
.site-footer-rss {
  margin: 8px 0 0;
  font-size: var(--type-sm, 13px);
}
.site-footer-rss a {
  color: var(--accent, #196ddd);
  text-decoration: none;
}
.site-footer-rss a:hover {
  text-decoration: underline;
}
/* 主内容被脚本聚焦时不要出现整块焦点框（视觉噪音），
   但保留「确实获得焦点」这件事以利读屏。 */
#main-content:focus { outline: none; }
#main-content:focus-visible { outline: 2px solid var(--accent, #196ddd); outline-offset: 2px; }

.site-frame-body { display: block; }
.site-frame-body.has-sidebar { display: flex; gap: 24px; align-items: flex-start; }
.site-frame-body.has-sidebar .site-frame-inner { flex: 1 1 auto; min-width: 0; }
.plugin-sidebar {
  flex: 0 0 240px; width: 240px;
  background: var(--card-bg, #fff);
  border: 1px solid var(--border-color, #ececec);
  border-radius: 12px;
  padding: 14px 16px;
  align-self: flex-start;
}
.plugin-sidebar-title { margin: 0 0 8px; font-size: var(--type-sm, 13px); color: var(--muted, #888); font-weight: 600; }
.plugin-sidebar-link { display: block; padding: 6px 0; color: var(--link, #196ddd); text-decoration: none; font-size: var(--type-meta, 14px); }
.plugin-sidebar-link:hover { text-decoration: underline; }
.plugin-html { margin-top: 10px; font-size: var(--type-sm, 13px); }
.plugin-html :deep(a) { color: var(--link, #196ddd); }
.plugin-remote-badge {
  display: inline-block; margin: 8px 0 0; padding: 6px 14px;
  background: var(--accent, #196ddd); color: #fff; border-radius: 20px;
  text-decoration: none; font-size: var(--type-sm, 13px);
}
.plugin-nav-link { /* 视觉由全局导航样式兜底 */ }
/* v4.1.0 外部入口「🧰 工具箱」下拉 —— 视觉由全局导航样式兜底。
   关键：必须显式清掉 `.site-header nav a` 与 `.drawer-nav a` 继承来的
   margin-left / padding，否则菜单项会错开一个间距，看起来像没对齐。 */
.nav-toolbox { position: relative; margin-left: 18px; }
.nav-toolbox--drawer { margin-left: 0; display: flex; flex-direction: column; }
.site-toolbox-toggle {
  background: none; border: none; padding: 0; cursor: pointer;
  display: inline-flex; align-items: center; gap: 5px;
  color: var(--nav-fg); font-size: var(--type-base, 15px); font-family: inherit; white-space: nowrap;
}
.site-toolbox-toggle:hover { color: var(--accent); }
.toolbox-caret { font-size: var(--type-3xs, 10px); opacity: .7; }
.toolbox-menu {
  position: absolute; top: 100%; left: 0; z-index: 60; min-width: 158px;
  /* v4.7.1：`margin` 必须为 0 —— 原来 `margin: 6px 0 0` 会在容器（.nav-toolbox）与
     菜单之间留出一段**不属于容器**的空隙。鼠标从按钮向下穿过那段空隙时，
     容器触发 mouseleave → 菜单立刻关闭，而 mouseleave 不可逆（不像 mouseenter
     能再触发回来）→ 用户「点开后鼠标一移开菜单就没了，根本点不到」。
     视觉间隙改由本元素自己的 `padding: 6px 0` 提供，容器与菜单保持连续。 */
  display: flex; flex-direction: column; padding: 6px 0; margin: 0;
  background: var(--surface-2, #fff);
  border: 1px solid var(--border, #e6e8eb);
  border-radius: 10px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, .12);
}
.toolbox-menu .site-entry-link {
  margin-left: 0 !important; padding: 9px 14px;
  display: flex; align-items: center; gap: 8px;
  color: var(--nav-fg); text-decoration: none; font-size: var(--type-meta, 14px); white-space: nowrap;
  border-left: 0 !important;
}
.toolbox-menu .site-entry-link:hover { background: rgba(25, 109, 221, .08); color: var(--accent); }
/* v4.7.0「⋯ 更多」里的**站内**链接。刻意不与 .site-entry-link 共用类名：
 * 后者带 target=_blank + rel=noopener，语义是「外域链接」，
 * 混用会让 tests/test_nav_entries_v4_1.py 的外链守卫判为不合规。 */
.toolbox-menu .more-link {
  margin-left: 0 !important; padding: 9px 14px;
  display: flex; align-items: center; gap: 8px;
  color: var(--nav-fg); text-decoration: none; font-size: var(--type-meta, 14px); white-space: nowrap;
  border-left: 0 !important;
}
.toolbox-menu .more-link:hover,
.toolbox-menu .more-link.router-link-active { background: rgba(25, 109, 221, .08); color: var(--accent); }
/* 抽屉里不做浮层：跟随抽屉本身的纵向堆叠，避免二级浮层遮住菜单 */
.nav-toolbox--drawer .toolbox-menu {
  position: static; margin: 0; min-width: 0; padding: 0 0 0 18px;
  background: none; border: none; border-radius: 0; box-shadow: none;
}
.nav-toolbox--drawer .site-toolbox-toggle { padding: 13px 18px; width: 100%; justify-content: flex-start; }
@media (max-width: 900px) {
  .site-frame-body.has-sidebar { flex-direction: column; }
  .plugin-sidebar { width: 100%; flex-basis: auto; }
}

/* v5.12.0 导航不迷路：可见当前态（不能只靠颜色，用下划线 / 左侧竖条）。
   刻意不新增 @media —— 断点棘轮 27 已用满，窄屏间距交给 clamp()。 */
.breadcrumb {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
  padding: clamp(8px, 1.2vw, 10px) 0 clamp(10px, 1.4vw, 14px);
  font-size: var(--type-xs, 12px); color: var(--text-muted);
}
.breadcrumb a { color: inherit; text-decoration: none; }
.breadcrumb a:hover { color: var(--accent); text-decoration: underline; }
.breadcrumb .bc-sep { opacity: .45; }
.breadcrumb .bc-current { color: var(--text); }
.site-header > .container > nav > a.router-link-exact-active {
  border-bottom: 2px solid var(--accent);
  color: var(--text);
}
.drawer-nav > a.router-link-exact-active {
  border-left: 3px solid var(--accent);
  color: var(--accent);
}
</style>
