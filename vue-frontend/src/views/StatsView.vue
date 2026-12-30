<template>
  <div class="stats-page">
    <!-- v5.11.1：章回页首结构补齐（原为裸 page-title）。计数用时间范围而非文章数
         —— 驾驶舱的每张卡都带自己的数字，页首重复一遍文章数没有信息量。 -->
    <div v-if="chapterOn()" class="zh-page-head">
      <span class="zh-page-eyebrow">{{ chapterLabels().stats_en || 'STATS' }}</span>
      <h1 class="zh-page-title">数据统计</h1>
      <span class="zh-page-seal">近 {{ range }} 天</span>
    </div>
    <h1 v-else class="page-title">📊 数据统计</h1>

    <!-- v4.7.0 站点概览：原首页 bento 六卡的接盘处。
         刻意放在 `v-if="!loaded"` **之外** —— 它读的是 /api/site（App.vue 已并入 store），
         不该跟着 dashboard 接口一起空着；也不该让驾驶舱整体卡在「加载中」。 -->
    <section class="stats-card site-overview" aria-label="站点概览">
      <h3>🏷️ 站点概览</h3>
      <div class="ov-grid">
        <router-link class="ov-cell" to="/archive">
          <span class="ov-k">文章</span><span class="ov-v">{{ fmt(overview.posts) }}</span>
          <span class="ov-s">全部归档 →</span>
        </router-link>
        <div class="ov-cell">
          <span class="ov-k">累计阅读</span><span class="ov-v">{{ fmt(overview.views) }}</span>
        </div>
        <div class="ov-cell">
          <span class="ov-k">评论</span><span class="ov-v">{{ fmt(overview.comments) }}</span>
        </div>
        <div class="ov-cell">
          <span class="ov-k">分类</span><span class="ov-v">{{ overview.categories }}</span>
        </div>
        <router-link class="ov-cell" to="/tags/hot">
          <span class="ov-k">标签</span><span class="ov-v">{{ overview.tags }}</span>
        </router-link>
        <router-link class="ov-cell" to="/links">
          <span class="ov-k">友链</span><span class="ov-v">{{ overview.links }}</span>
        </router-link>
        <div class="ov-cell ov-since" v-if="overview.since">
          <span class="ov-k">开站</span><span class="ov-v">{{ overview.since }}</span>
          <span class="ov-s" v-if="runningDays">已运行 {{ humanSince(runningDays) }}（{{ fmt(runningDays) }} 天）</span>
        </div>
      </div>
      <!-- ⚠️ 用 `v-if="!..."` 而非 `v-else`：`.ov-grid` 的闭合标签夹在两者之间，
           v-else 必须与 v-if **相邻**，否则编译器直接报
           "v-else/v-else-if has no adjacent v-if or v-else-if"。 -->
      <p class="ov-note" v-if="!overview.since">
        开站时间可在<a href="/admin/settings" target="_blank" rel="noopener">后台设置</a>里填写；
        留空时自动取最早一篇公开文章的发布时间。
      </p>
    </section>

    <div v-if="!loaded" class="stats-loading">数据加载中…</div>

    <template v-else>
      <!-- 概览卡片：核心指标 + 环比（vs 昨日 / vs 上周同期） -->
      <div class="dash-cards">
        <div v-for="c in cards" :key="c.label" class="dash-card">
          <span class="dash-icon">{{ c.icon }}</span>
          <span class="dash-label">{{ c.label }}</span>
          <span class="dash-num">{{ fmt(c.value) }}</span>
          <div class="dash-foot">
            <span v-if="c.delta === null" class="dash-delta new">新</span>
            <span v-else-if="c.delta !== undefined" class="dash-delta" :class="c.delta >= 0 ? 'up' : 'down'">
              {{ c.delta >= 0 ? '▲' : '▼' }} {{ Math.abs(c.delta) }}% <em>vs 昨日</em>
            </span>
            <span v-if="c.deltaWow === null" class="dash-delta new">新</span>
            <span v-else-if="c.deltaWow !== undefined" class="dash-delta wow" :class="c.deltaWow >= 0 ? 'up' : 'down'">
              {{ c.deltaWow >= 0 ? '▲' : '▼' }} {{ Math.abs(c.deltaWow) }}% <em>vs 上周</em>
            </span>
          </div>
        </div>
      </div>

      <div class="stats-grid">
        <!-- 热读 Top5 -->
        <section class="stats-card">
          <h3>📖 热读 Top 5</h3>
          <p v-if="!s.hot_reads.length" class="stats-empty">还没有阅读记录</p>
          <ul v-else class="rank-list">
            <li v-for="(p, i) in s.hot_reads" :key="p.slug" class="rank-row">
              <span class="rank-no" :class="{ top: i === 0 }">{{ i + 1 }}</span>
              <span class="rank-name post">
                <router-link :to="`/post/${p.slug}`">{{ p.title }}</router-link>
                <span class="rank-sub">{{ p.readers }} 位访客回读</span>
              </span>
              <div class="bar-track"><div class="bar-fill hot" :style="{ width: pct(p.reads, maxReads) + '%' }"></div></div>
              <span class="rank-count">{{ fmt(p.reads) }}</span>
            </li>
          </ul>
        </section>

        <!-- 热搜 Top5 -->
        <section class="stats-card">
          <h3>🔍 热搜 Top 5</h3>
          <p v-if="!s.hot_searches.length" class="stats-empty">还没有搜索记录</p>
          <div v-else class="search-tags">
            <router-link
              v-for="(t, i) in s.hot_searches" :key="t.keyword"
              :to="`/search?q=${encodeURIComponent(t.keyword)}`"
              class="search-tag" :class="{ hot: i === 0 }"
              :title="`${t.count} 次搜索`">{{ t.keyword }}<span class="search-count">{{ t.count }}</span>
            </router-link>
          </div>
        </section>

        <!-- 活跃地区 Top5 -->
        <section class="stats-card">
          <h3>🌏 活跃地区 Top 5</h3>
          <p v-if="!s.active_regions.length" class="stats-empty">今天还没有带属地的访问</p>
          <ul v-else class="rank-list">
            <li v-for="(r, i) in s.active_regions" :key="r.region" class="rank-row">
              <span class="rank-no" :class="{ top: i === 0 }">{{ i + 1 }}</span>
              <span class="rank-name">{{ r.region }}</span>
              <div class="bar-track"><div class="bar-fill" :style="{ width: pct(r.count, maxRegion) + '%' }"></div></div>
              <span class="rank-count">{{ fmt(r.count) }}</span>
            </li>
          </ul>
        </section>

        <!-- v3.17.3 访客来源 Top 10（referrer origin；不含本站与 bot） -->
        <section class="stats-card">
          <h3>🧭 访客来源 Top 10（近 {{ range }} 天）</h3>
          <p v-if="!refs.items.length" class="stats-empty">暂无外部来源记录（多为直接访问）</p>
          <ul v-else class="rank-list">
            <li v-for="(r, i) in refs.items" :key="r.source" class="rank-row">
              <span class="rank-no" :class="{ top: i === 0 }">{{ i + 1 }}</span>
              <span class="rank-name ref-name" :title="r.source">{{ refHost(r.source) }}</span>
              <div class="bar-track"><div class="bar-fill" :style="{ width: pct(r.count, maxRef) + '%' }"></div></div>
              <span class="rank-count">{{ fmt(r.count) }}</span>
            </li>
          </ul>
          <p class="stats-tip">另有直接访问 {{ fmt(refs.direct) }} 次（无来源页）</p>
        </section>

        <!-- 访客趋势图（二期：区间切换 + 4 曲线 + 悬浮提示 + CSV 导出；视觉升级：面积填充 + 网格 + 悬浮高亮） -->
        <section class="stats-card trend-card">
          <div class="card-head">
            <h3>📈 近 {{ range }} 天趋势</h3>
            <div class="card-tools">
              <div class="range-switch">
                <button v-for="r in [7, 30, 90]" :key="r" :class="{ active: range === r }" @click="setRange(r)">
                  {{ r }}天
                </button>
              </div>
              <button class="export-btn" @click="exportCsv" :disabled="!trendData.length">导出 CSV</button>
            </div>
          </div>
          <p v-if="!trendData.length" class="stats-empty">暂无趋势数据</p>
          <div v-else class="trend-wrap" ref="trendWrap">
            <svg class="trend-svg" :viewBox="`0 0 ${trendW} ${trendH}`" preserveAspectRatio="none"
                 @mousemove="onTrendMove" @mouseleave="hoverIdx = null">
              <defs>
                <linearGradient id="pvGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#196ddd" stop-opacity="0.26" />
                  <stop offset="100%" stop-color="#196ddd" stop-opacity="0" />
                </linearGradient>
                <linearGradient id="uvGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#34a853" stop-opacity="0.18" />
                  <stop offset="100%" stop-color="#34a853" stop-opacity="0" />
                </linearGradient>
              </defs>
              <!-- 横向网格线 -->
              <line v-for="(y, i) in gridLines" :key="'g' + i" :x1="padX" :x2="trendW - padX" :y1="y" :y2="y" class="grid-line" />
              <!-- 面积填充（PV / UV 左轴） -->
              <polygon :points="pvArea" fill="url(#pvGrad)" />
              <polygon :points="uvArea" fill="url(#uvGrad)" />
              <!-- 曲线：评论/新文（右轴）虚线在底层，PV/UV（左轴）实线在上层 -->
              <polyline :points="cmLine" class="ln-cm" fill="none" />
              <polyline :points="psLine" class="ln-ps" fill="none" />
              <polyline :points="uvLine" class="ln-uv" fill="none" />
              <polyline :points="pvLine" class="ln-pv" fill="none" />
              <!-- 悬浮竖线 + 高亮点 -->
              <line v-if="hoverIdx !== null" :x1="xAt(hoverIdx)" :x2="xAt(hoverIdx)" :y1="padTop" :y2="padTop + plotH" class="hover-line" />
              <circle v-if="hoverIdx !== null && trendData[hoverIdx]" :cx="xAt(hoverIdx)" :cy="yAt(trendData[hoverIdx].pv, trendMax)" r="3.6" class="hover-dot pv" />
              <circle v-if="hoverIdx !== null && trendData[hoverIdx]" :cx="xAt(hoverIdx)" :cy="yAt(trendData[hoverIdx].uv, trendMax)" r="3.6" class="hover-dot uv" />
            </svg>
            <!-- x 轴日期刻度（HTML 叠加，避免 SVG 缩放拉伸文字） -->
            <div class="trend-axis">
              <span v-for="t in xAxisTicks" :key="t.label" class="axis-tick" :class="{ first: t.first, last: t.last }"
                    :style="{ left: t.pct + '%' }">{{ t.label }}</span>
            </div>
            <div v-if="hoverIdx !== null && trendData[hoverIdx]" class="trend-tip" :style="tipStyle">
              <div class="tip-date">{{ trendData[hoverIdx].date }}</div>
              <div class="tip-row"><span class="dot pv"></span>PV：{{ fmt(trendData[hoverIdx].pv) }}</div>
              <div class="tip-row"><span class="dot uv"></span>UV：{{ fmt(trendData[hoverIdx].uv) }}</div>
              <div class="tip-row"><span class="dot cm"></span>评论：{{ fmt(trendData[hoverIdx].comments) }}</div>
              <div class="tip-row"><span class="dot ps"></span>新文：{{ fmt(trendData[hoverIdx].posts) }}</div>
            </div>
            <div class="trend-legend">
              <span class="lg lg-pv">■ PV（总访问）</span>
              <span class="lg lg-uv">■ UV（独立访客）</span>
              <span class="lg lg-cm">▨ 评论量（右轴）</span>
              <span class="lg lg-ps">▨ 新文量（右轴）</span>
            </div>
          </div>
        </section>

        <!-- 阅读时段分布 -->
        <section class="stats-card hour-card">
          <h3>🕐 访客阅读时段分布</h3>
          <p v-if="!s.total_visits" class="stats-empty">暂无访问数据</p>
          <div v-else class="hour-chart">
            <div v-for="b in s.hourly" :key="b.hour" class="hour-col" :title="b.hour + ' 时 · ' + b.count + ' 次'">
              <div class="hour-bar" :style="{ height: hourPct(b) + '%' }"></div>
              <span class="hour-label">{{ b.hour }}</span>
            </div>
          </div>
        </section>
      </div>
    </template>

    <p class="stats-tip" v-if="loaded">数据实时累计：每次打开页面/切换页面记一次访问；区域属地由服务器异步识别。最后更新 {{ s.generated_at }}</p>

    <!-- v7.9.0 统计与年报合并：原独立「/annual」页的全部区块（年度统计、月度发文、
         最热文章、高频标签、访客地图、访客地域榜、成就徽章）并入本页；/annual 路由
         已改为重定向到 /stats。 -->
    <section class="stats-card annual-review" aria-label="年度回顾">
      <h3>
        📅 {{ annual ? annual.year : '' }} 年度回顾
        <em class="ar-switch" v-if="annualYears.length">
          <button v-for="y in annualYears" :key="y" type="button"
                  class="ar-year" :class="{ active: y === annualYear }"
                  @click="loadAnnual(y)">{{ y }}</button>
        </em>
      </h3>
      <p v-if="annualLoading" class="stats-empty">加载中…</p>
      <template v-else-if="annual">
        <div class="ov-grid">
          <div class="ov-cell"><span class="ov-k">发文</span><span class="ov-v">{{ annual.posts }}</span></div>
          <div class="ov-cell"><span class="ov-k">阅读</span><span class="ov-v">{{ fmt(annual.views) }}</span></div>
          <div class="ov-cell"><span class="ov-k">评论</span><span class="ov-v">{{ fmt(annual.comments) }}</span></div>
          <div class="ov-cell"><span class="ov-k">字数</span><span class="ov-v">{{ fmt(annual.words) }}</span></div>
          <div class="ov-cell"><span class="ov-k">访客</span><span class="ov-v">{{ fmt(annual.visitors) }}</span></div>
        </div>

        <h4 class="ar-sub">月度发文</h4>
        <div class="ar-months">
          <div v-for="(m, i) in annual.months" :key="i" class="ar-month" :title="`${i + 1} 月：${m} 篇`">
            <div class="ar-bar-track"><div class="ar-bar" :style="{ height: pct(m, maxMonth) + '%' }"></div></div>
            <span class="ar-mlabel">{{ i + 1 }}</span>
            <span class="ar-mcount">{{ m }}</span>
          </div>
        </div>

        <div class="ar-cols">
          <div class="ar-col">
            <h4 class="ar-sub">🔥 最热文章</h4>
            <p v-if="!annual.hot_posts.length" class="stats-empty">这一年还没有文章</p>
            <ol v-else class="ar-list">
              <li v-for="(p, i) in annual.hot_posts" :key="p.slug">
                <span class="ar-no">{{ i + 1 }}</span>
                <router-link :to="`/post/${p.slug}`">{{ p.title }}</router-link>
                <span class="ar-num">{{ fmt(p.views) }}</span>
              </li>
            </ol>
          </div>
          <div class="ar-col">
            <h4 class="ar-sub">🏷️ 高频标签</h4>
            <p v-if="!annual.tags.length" class="stats-empty">这一年没有标签</p>
            <div v-else class="search-tags">
              <router-link v-for="t in annual.tags" :key="t.slug" class="search-tag"
                           :to="`/tag/${t.slug}`">{{ t.name }}<span class="search-count">{{ t.count }}</span></router-link>
            </div>
          </div>
        </div>

        <!-- 访客地图（DataV 合规底图，后端缓存；仅省级聚合，失败降级为地域榜） -->
        <h4 class="ar-sub">🗺️ 访客地图 <em class="ar-badge-count">近一年 · 按省</em></h4>
        <div v-if="geoLoading" class="stats-empty">地图数据加载中…</div>
        <template v-else-if="!geoFailed && geoPaths.length">
          <svg class="geo-svg" viewBox="0 0 640 500" role="img" aria-label="访客省份分布地图">
            <path v-for="p in geoPaths" :key="p.name" :d="p.d" class="geo-prov"
                  :fill="p.count ? heatColor(p.count) : 'var(--surface-2)'"
                  stroke="var(--border)" stroke-width="0.5">
              <title>{{ p.name }}：{{ p.count ? p.count + ' 次访问' : '暂无访问' }}</title>
            </path>
          </svg>
          <p class="ar-badge-tip">底图：阿里云 DataV 行政区划（含港澳台及南海诸岛）· 仅按省级聚合，不含任何个人位置数据</p>
        </template>
        <p v-else class="stats-empty">地图底图加载失败，请参考下方地域榜</p>

        <h4 class="ar-sub">🌏 访客地域 TOP 8 <em class="ar-badge-count">省级 / 国家</em></h4>
        <div class="ar-regions">
          <div v-for="r in annual.regions" :key="r.region" class="ar-region">
            <span class="ar-rname" :title="r.region">{{ r.region }}</span>
            <span class="ar-rbar"><i :style="{ width: regionW(r.count) }"></i></span>
            <span class="ar-rnum">{{ r.count }}</span>
          </div>
          <p v-if="!annual.regions.length" class="stats-empty">该年暂无地域数据</p>
        </div>

        <h4 class="ar-sub">🏅 成就徽章 <em class="ar-badge-count">{{ ms.unlocked }}/{{ ms.total }}</em></h4>
        <div class="ar-badges">
          <div v-for="b in ms.items" :key="b.id" class="ar-badge" :class="{ on: b.unlocked }" :title="b.desc">
            <span class="ar-badge-icon">{{ b.icon }}</span>
            <span class="ar-badge-name">{{ b.name }}</span>
            <span class="ar-badge-prog">{{ b.unlocked ? '已解锁' : b.current + '/' + b.target }}</span>
          </div>
        </div>
        <p class="ar-badge-tip">连续更新 {{ ms.streak }} 天 · 开博 {{ ms.running_days }} 天</p>
      </template>
      <p v-else class="stats-empty">年度数据暂不可用</p>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { apiGet } from "../lib/api.js";
import { chapterOn, chapterLabels } from "../lib/chapter.js";
import { state } from "../store.js";

const loaded = ref(false);
const range = ref(30);
const hoverIdx = ref(null);
const trendWrap = ref(null);
const s = ref({
  metrics: {}, deltas: {},
  hot_reads: [], hot_searches: [], active_regions: [],
  trend: [], hourly: [], total_visits: 0, generated_at: "",
});

const cards = computed(() => {
  const m = s.value.metrics || {};
  const d = s.value.deltas || {};
  // v7.9.0 脱敏：订阅数 / 待审评论数 / 爬虫等内部运营指标不再下发给公开页面，
  // 卡片只保留读者也看得到的公开指标。
  return [
    { icon: "👁", label: "今日访问 PV", value: m.pv_today, delta: d.pv_dod, deltaWow: d.pv_wow },
    { icon: "🧭", label: "今日访客 UV", value: m.uv_today, delta: d.uv_dod, deltaWow: d.uv_wow },
    { icon: "💬", label: "今日新增评论", value: m.new_comments_today, delta: d.comments_dod, deltaWow: d.comments_wow },
    { icon: "✍️", label: "今日新文", value: m.new_posts_today, delta: d.posts_dod, deltaWow: d.posts_wow },
    { icon: "📚", label: "文章总数", value: m.posts_total },
  ];
});

const maxReads = computed(() => Math.max(1, ...(s.value.hot_reads || []).map(p => p.reads)));
const maxRegion = computed(() => Math.max(1, ...(s.value.active_regions || []).map(r => r.count)));
// v3.17.3 访客来源（referrer origin 聚合；直接访问单独计）
const refs = ref({ direct: 0, items: [] });
const maxRef = computed(() => Math.max(1, ...(refs.value.items || []).map(r => r.count)));
function refHost(u) { try { return new URL(u).host || u; } catch (e) { return u; } }
const maxHour = computed(() => Math.max(1, ...(s.value.hourly || []).map(b => b.count)));

// ---------- 访客趋势图（SVG 坐标映射） ----------
const trendW = 720;
const trendH = 240;
const padX = 14;
const padTop = 18;
const padBottom = 26;
const plotH = computed(() => trendH - padTop - padBottom);

const trendData = computed(() => s.value.trend || []);
const trendMax = computed(() => Math.max(1, ...trendData.value.map(d => d.pv)));
// 评论量 / 新文量量级远小于 PV，用各自共享的最大值做独立刻度，避免被压成贴地线
const cmPsMax = computed(() =>
  Math.max(1, ...trendData.value.map(d => Math.max(d.comments || 0, d.posts || 0))));

function xAt(i) {
  const n = trendData.value.length;
  return padX + (i / Math.max(1, n - 1)) * (trendW - 2 * padX);
}
function yAt(v, max) {
  return padTop + (1 - v / max) * plotH.value;
}
function linePts(key, max) {
  const n = trendData.value.length;
  if (!n) return "";
  return trendData.value.map((d, i) => `${xAt(i).toFixed(1)},${yAt(d[key], max).toFixed(1)}`).join(" ");
}
function areaPts(key, max) {
  const n = trendData.value.length;
  if (!n) return "";
  const baseY = (padTop + plotH.value).toFixed(1);
  return `${padX},${baseY} ${linePts(key, max)} ${(xAt(n - 1)).toFixed(1)},${baseY}`;
}
const pvLine = computed(() => linePts("pv", trendMax.value));
const uvLine = computed(() => linePts("uv", trendMax.value));
const cmLine = computed(() => linePts("comments", cmPsMax.value));
const psLine = computed(() => linePts("posts", cmPsMax.value));
const pvArea = computed(() => areaPts("pv", trendMax.value));
const uvArea = computed(() => areaPts("uv", trendMax.value));
// 4 条横向网格线
const gridLines = computed(() => {
  const arr = [];
  for (let k = 0; k <= 4; k++) arr.push((padTop + (k / 4) * plotH.value).toFixed(1));
  return arr;
});
// x 轴刻度：首 / 1/3 / 2/3 / 尾
const xAxisTicks = computed(() => {
  const n = trendData.value.length;
  if (!n) return [];
  const idxs = n <= 1 ? [0] : [0, Math.floor((n - 1) / 3), Math.floor(2 * (n - 1) / 3), n - 1];
  return idxs.map((i, k) => ({
    pct: (xAt(i) / trendW * 100).toFixed(1),
    label: trendData.value[i].date.slice(5),
    first: k === 0,
    last: k === idxs.length - 1,
  }));
});

// 悬浮提示：把鼠标 x 映射回数据索引，tooltip 按百分比定位在容器上
function onTrendMove(e) {
  const n = trendData.value.length;
  if (!n) return;
  const rect = e.currentTarget.getBoundingClientRect();
  const x = ((e.clientX - rect.left) / rect.width) * trendW;
  const rel = (x - padX) / (trendW - 2 * padX);
  let idx = Math.round(rel * (n - 1));
  idx = Math.max(0, Math.min(n - 1, idx));
  hoverIdx.value = idx;
}
const tipStyle = computed(() => {
  if (hoverIdx.value === null) return {};
  return { left: (xAt(hoverIdx.value) / trendW) * 100 + "%" };
});

// CSV 导出：带 BOM 让 Excel 正确识别中文；列 = 日期/PV/UV/评论量/新文量
function exportCsv() {
  const rows = [["日期", "PV", "UV", "评论量", "新文量"]];
  for (const d of trendData.value) {
    rows.push([d.date, d.pv, d.uv, d.comments, d.posts]);
  }
  const csv = "﻿" + rows.map(r => r.join(",")).join("\r\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `dashboard_trend_${range.value}days.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

function pct(v, max) { return Math.max(2, Math.round((v / max) * 100)); }
function hourPct(b) { return pct(b.count, maxHour.value); }
function fmt(n) { return Number(n || 0).toLocaleString(); }

async function load() {
  try {
    s.value = await apiGet("/api/stats/dashboard?range=" + range.value);
  } catch (e) { console.warn("驾驶舱加载失败", e); }
  loaded.value = true;
  // v3.17.3 访客来源（独立接口，失败不影响主数据）
  apiGet("/api/stats/referrers?days=" + range.value)
    .then((r) => { if (r) refs.value = r; })
    .catch(() => {});
}
async function setRange(r) {
  if (r === range.value) return;
  range.value = r;
  hoverIdx.value = null;
  await load();
}

// ---------- v4.7.0 站点概览（首页 bento 移入此处） ----------
// 数据源是 /api/site（App.vue 的 initSite 已把它并进 state.site），
// 所以这里只是读现成数据，不额外发请求 —— 概览卡不必等 dashboard 接口。
const overview = computed(() => {
  const st = state.site || {};
  const q = st.stats || {};
  return {
    posts: q.posts || 0,
    views: q.views || 0,
    comments: q.comments || 0,
    categories: (st.categories || []).length,
    tags: (st.tags || []).length,
    links: (st.links || []).length,
    since: st.site_since || "",
  };
});
// 已运行天数。⚠️ 只按「自然日差」算，不做「满 N 月」那种含糊换算 ——
// 后者会在同一天里随小时变化，读起来像 bug。
const runningDays = computed(() => {
  const d = overview.value.since;
  if (!d) return 0;
  const t = new Date(d + "T00:00:00");
  if (isNaN(t.getTime())) return 0;
  return Math.max(0, Math.floor((Date.now() - t.getTime()) / 86400000));
});
// 「已运行 3 年 2 个月」比「1094 天」好读；不足 1 年只报月，不报 0 个月。
function humanSince(days) {
  if (!days) return "";
  const y = Math.floor(days / 365);
  const m = Math.floor((days % 365) / 30);
  if (y && m) return y + " 年 " + m + " 个月";
  if (y) return y + " 年";
  if (m) return m + " 个月";
  return days + " 天";
}

// ---------- v4.7.0 年度回顾（/annual 页的内容并入此处） ----------
// /api/review/annual 已支持 ?year=，且响应里带 years[]，正好做切换器的可选项。
// 独立请求、独立失败 —— 挂掉不影响上方驾驶舱主体。
const annual = ref(null);
const annualYear = ref(0);
const annualLoading = ref(false);
async function loadAnnual(year) {
  annualLoading.value = true;
  try {
    annual.value = await apiGet("/api/review/annual", year ? { year: year } : {});
    annualYear.value = (annual.value && annual.value.year) || 0;
  } catch (e) {
    console.warn("年度回顾加载失败", e);
    annual.value = null;
  } finally {
    annualLoading.value = false;
  }
}
const maxMonth = computed(() => Math.max(1, ...((annual.value && annual.value.months) || [0])));
const annualYears = computed(() => ((annual.value && annual.value.years) || []).slice().sort((a, b) => b - a));
function regionW(n) {
  const max = Math.max(1, ...((annual.value && annual.value.regions) || []).map((r) => r.count));
  return Math.max(4, Math.round((n / max) * 100)) + "%";
}

// ---------- v7.9.0 年度回顾合并：成就徽章 + 访客地图（原 AnnualView 逻辑搬入） ----------
const ms = ref({ unlocked: 0, total: 0, items: [], streak: 0, running_days: 0 });
const geoLoading = ref(false);
const geoFailed = ref(false);
const geoPaths = ref([]);
const geoMax = ref(1);
let geoTried = false;
async function loadMap() {
  if (geoTried) return;
  geoTried = true;
  geoLoading.value = true;
  try {
    const [g, d] = await Promise.all([
      fetch("/api/geo/china.json").then((r) => { if (!r.ok) throw new Error("geo unavailable"); return r.json(); }),
      apiGet("/api/geo/visitors?days=365").catch(() => ({ provinces: [] })),
    ]);
    buildMap(g, (d && d.provinces) || []);
  } catch (e) {
    geoFailed.value = true;
  } finally {
    geoLoading.value = false;
  }
}
function buildMap(g, provinces) {
  const feats = (g && g.features) || [];
  const proj = ([lng, lat]) => [lng, Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI / 180) / 2)) * 180 / Math.PI];
  let minX = 180, minY = 90, maxX = -180, maxY = -90;
  feats.forEach((f) => {
    const polys = f.geometry.type === "MultiPolygon" ? f.geometry.coordinates : [f.geometry.coordinates];
    polys.forEach((pl) => pl.forEach((ring) => ring.forEach((pt) => {
      const [x, y] = proj(pt);
      if (x < minX) minX = x; if (x > maxX) maxX = x;
      if (y < minY) minY = y; if (y > maxY) maxY = y;
    })));
  });
  const W = 640, H = 500, pad = 6;
  const s = Math.min((W - pad * 2) / (maxX - minX), (H - pad * 2) / (maxY - minY));
  const cnt = {};
  provinces.forEach((p) => { cnt[p.name] = p.count; });
  geoPaths.value = feats.map((f) => {
    const polys = f.geometry.type === "MultiPolygon" ? f.geometry.coordinates : [f.geometry.coordinates];
    let d = "";
    polys.forEach((pl) => pl.forEach((ring) => {
      ring.forEach((pt, i) => {
        const [x, y] = proj(pt);
        d += (i ? "L" : "M") + (pad + (x - minX) * s).toFixed(1) + " " + (pad + (maxY - y) * s).toFixed(1);
      });
      d += "Z";
    }));
    const name = (f.properties && f.properties.name) || "";
    return { name, d, count: cnt[name] || 0 };
  });
  geoMax.value = Math.max(1, ...geoPaths.value.map((p) => p.count));
}
function heatColor(c) {
  const t = Math.min(1, Math.max(0, c / geoMax.value));
  return `color-mix(in srgb, var(--accent) ${Math.round(25 + t * 75)}%, var(--surface-2))`;
}

onMounted(() => {
  load();
  // v4.7.0：年度回顾与驾驶舱并发拉，互不阻塞
  loadAnnual(0);
  // v7.9.0：成就徽章 / 访客地图独立请求，失败不影响页面主体
  apiGet("/api/milestones").then((r) => { if (r) ms.value = r; }).catch(() => {});
  loadMap();
});
</script>

<style scoped>
/* ===== v4.7.0 站点概览（首页 bento 的接盘处）=====
 * 沿用 dashboard 卡的语言（圆角 + 悬停微抬），但网格更密：概览是「一眼扫完」的信息，
 * 不该跟需要逐条对比的指标卡抢注意力。 */
.site-overview { margin-bottom: 16px; }
.ov-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(132px, 1fr));
  gap: 10px;
}
.ov-cell {
  display: flex; flex-direction: column; gap: 2px;
  padding: 12px 14px; border-radius: 10px;
  background: var(--surface-2, #f7f8fa);
  border: 1px solid var(--border, #ececec);
  text-decoration: none; color: inherit;
  transition: transform .16s ease, border-color .16s ease;
}
a.ov-cell:hover { transform: translateY(-2px); border-color: var(--accent, #196ddd); }
.ov-k { font-size: var(--type-xs, 12px); color: var(--text-muted, #8a8f98); }
.ov-v { font-size: var(--type-xlg, 20px); font-weight: 700; color: var(--text, #222); line-height: var(--leading-tight, 1.25) }
/* 开站时间字符串比数字长，允许占两格并在窄屏独占一行 */
.ov-since { grid-column: span 2; }
.ov-s { font-size: var(--type-2xs, 11px); color: var(--text-muted, #8a8f98); }
.ov-note { margin: 10px 0 0; font-size: var(--type-xs, 12px); color: var(--text-muted, #8a8f98); }
.ov-note a { color: var(--accent, #196ddd); }

/* ===== v4.7.0 年度回顾 ===== */
.annual-review { margin-top: 16px; }
.ar-switch { float: right; font-style: normal; display: flex; gap: 4px; }
.ar-year {
  border: 1px solid var(--border, #ececec); background: transparent;
  color: var(--text-muted, #8a8f98); font-size: var(--type-xs, 12px);
  padding: 2px 9px; border-radius: 999px; cursor: pointer;
}
.ar-year.active { background: var(--accent, #196ddd); border-color: var(--accent, #196ddd); color: var(--on-accent); }
.ar-sub { margin: 16px 0 8px; font-size: var(--type-sm, 13px); color: var(--text-muted, #6b7280); font-weight: 500; }
.ar-months { display: flex; align-items: flex-end; gap: 6px; height: 96px; }
.ar-month { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: center; gap: 3px; height: 100%; }
.ar-bar-track { flex: 1; width: 100%; display: flex; align-items: flex-end; background: var(--surface-2, #f7f8fa); border-radius: 5px; overflow: hidden; }
.ar-bar { width: 100%; background: linear-gradient(180deg, #7cb0ff, var(--accent, #196ddd)); border-radius: 5px; min-height: 2px; transition: height .3s ease; }
.ar-mlabel { font-size: var(--type-3xs, 10px); color: var(--text-muted, #8a8f98); }
.ar-mcount { font-size: var(--type-2xs, 11px); color: var(--text, #222); font-weight: 500; }
.ar-cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 18px; }
.ar-list { margin: 0; padding: 0; list-style: none; }
.ar-list li { display: flex; align-items: center; gap: 8px; padding: 6px 0; border-bottom: 1px dashed var(--border, #ececec); font-size: var(--type-sm, 13px); }
.ar-list li:last-child { border-bottom: none; }
.ar-no { width: 18px; color: var(--text-muted, #8a8f98); font-weight: 700; font-size: var(--type-xs, 12px); flex-shrink: 0; }
.ar-list a { flex: 1; min-width: 0; color: var(--text, #222); text-decoration: none; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ar-list a:hover { color: var(--accent, #196ddd); }
.ar-num { color: var(--text-muted, #8a8f98); font-size: var(--type-xs, 12px); flex-shrink: 0; }
/* v7.9.0 年度回顾合并：访客地图 / 地域榜 / 成就徽章（原 AnnualView 样式搬入，全部走令牌） */
.geo-svg { width: 100%; height: auto; display: block; margin-top: 4px; }
.geo-prov { cursor: default; }
.ar-regions { display: flex; flex-direction: column; gap: 8px; }
.ar-region { display: grid; grid-template-columns: 84px 1fr 46px; align-items: center; gap: 10px; font-size: var(--type-sm, 13px); }
.ar-rname { color: var(--text-muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ar-rbar { background: var(--surface-2); border-radius: 999px; height: 8px; overflow: hidden; }
.ar-rbar i { display: block; height: 100%; background: var(--accent); border-radius: 999px; transition: width var(--transition, 160ms ease); }
.ar-rnum { text-align: right; color: var(--text-muted); }
.ar-badge-count { font-style: normal; color: var(--text-muted); font-size: var(--type-sm, 13px); margin-left: 6px; font-weight: 400; }
.ar-badges { display: grid; grid-template-columns: repeat(auto-fill, minmax(108px, 1fr)); gap: 10px; }
.ar-badge { display: flex; flex-direction: column; align-items: center; gap: 3px; padding: 12px 8px;
  border: 1px solid var(--border); border-radius: var(--radius-md, 12px); background: var(--surface-2);
  filter: grayscale(1); opacity: .5;
  transition: transform var(--transition, 160ms ease), opacity var(--transition, 160ms ease); }
.ar-badge.on { filter: none; opacity: 1; background: var(--surface); border-color: var(--accent); }
.ar-badge.on:hover { transform: translateY(-2px); }
.ar-badge-icon { font-size: var(--type-xl, 22px); line-height: var(--leading-flat, 1); }
.ar-badge-name { font-size: var(--type-sm, 12.5px); font-weight: 600; }
.ar-badge-prog { font-size: var(--type-2xs, 11px); color: var(--text-muted); }
.ar-badge-tip { margin: 12px 0 0; font-size: var(--type-xs, 12px); color: var(--text-faint); }
@media (max-width: 640px) {
  .ov-since { grid-column: span 1; }
  .ar-switch { float: none; margin-top: 6px; }
  .ar-region { grid-template-columns: 72px 1fr 40px; }
}
/* ===== 概览指标卡片 ===== */
.dash-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}
.dash-card {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  background: var(--surface, #fff);
  border: 1px solid var(--border-strong, #ececf0);
  border-radius: var(--theme-radius, 14px);
  padding: 16px 16px 14px;
  box-shadow: 0 1px 3px rgba(20, 30, 50, 0.05);
  transition: transform .18s ease, box-shadow .18s ease;
}
.dash-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 10px 24px rgba(20, 30, 50, 0.12);
}
.dash-card::after {
  content: "";
  position: absolute;
  right: -22px;
  top: -22px;
  width: 72px;
  height: 72px;
  border-radius: 50%;
  background: radial-gradient(circle at center,
    color-mix(in srgb, var(--accent, #196ddd) 14%, transparent), transparent 70%);
}
.dash-icon {
  font-size: var(--type-md, 17px);
  line-height: var(--leading-flat, 1);
  margin-bottom: 9px;
  width: 34px;
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: color-mix(in srgb, var(--accent, #196ddd) 10%, transparent);
  border-radius: 10px;
}
.dash-label {
  font-size: var(--type-sm);
  color: var(--text-muted, #8a8f98);
  margin-bottom: 3px;
}
.dash-num {
  font-size: var(--type-2xl, 28px);
  font-weight: 800;
  color: var(--accent, #196ddd);
  line-height: var(--leading-tight, 1.1);
  letter-spacing: -.5px;
}
.dash-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}
.dash-delta {
  font-size: var(--type-xs, 12px);
  padding: 2px 8px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-weight: 600;
  white-space: nowrap;
}
.dash-delta.up { color: var(--success); background: color-mix(in srgb, var(--success) 12%, transparent); }
.dash-delta.down { color: var(--danger); background: color-mix(in srgb, var(--danger) 12%, transparent); }
.dash-delta.new { color: var(--text-muted); background: color-mix(in srgb, var(--warning) 14%, transparent); }
/* 「新」徽章改用主题 token：明暗主题都自适应，不再需要额外的暗色补丁覆盖
   （原先的深棕字在深底不可读，那条暗色规则就是给它打的裸色补丁）。
   up/down 同样已用 --success / --danger token 自动翻转。 */
.dash-delta em { font-style: normal; opacity: .65; font-weight: 500; }
.dash-delta.wow { font-size: var(--type-2xs, 11px); opacity: .9; }

/* ===== 网格布局：三列小卡 + 趋势/时段全宽 ===== */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 18px;
}
.trend-card,
.hour-card { grid-column: 1 / -1; }
@media (max-width: 980px) {
  .stats-grid { grid-template-columns: 1fr; }
}

/* ===== 趋势图 ===== */
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.card-head h3 { margin: 0; }
.card-tools { display: flex; align-items: center; gap: 10px; }
.range-switch { display: inline-flex; border: 1px solid var(--border, #e3e3e3); border-radius: 8px; overflow: hidden; }
/* 按钮底色/文字统一用已定义的 --surface / --text：原先误用的卡片变量在
   tokens.css 里没有定义，其回退白底在暗色主题下配浅色文字几乎不可读，
   这是本次修掉的深色不可读根因。 */
.range-switch button {
  border: none; background: var(--surface); color: var(--text);
  padding: 4px 10px; cursor: pointer; font-size: var(--type-xs, 12px);
}
.range-switch button.active { background: var(--accent, #196ddd); color: var(--on-accent); }
.export-btn {
  border: 1px solid var(--border, #e3e3e3); background: var(--surface);
  color: var(--text); border-radius: 8px; padding: 4px 10px;
  cursor: pointer; font-size: var(--type-xs, 12px);
}
.export-btn:disabled { opacity: .5; cursor: not-allowed; }

.trend-wrap { position: relative; }
.trend-svg { width: 100%; height: 240px; display: block; }
.grid-line { stroke: var(--border-strong, #ececec); stroke-width: 1; vector-effect: non-scaling-stroke; }
/* 图表系列色（下方 .ln-* / .hover-dot / .dot / .trend-legend、模板里 SVG 渐变 stop、
   以及 .ar-bar 渐变起点、.trend-tip 浮层）刻意保留颜色字面量：
   它们是数据系列的固定识别色 / 跨主题保持一致的浮层配色，换成主题变量会让
   同一指标在明暗主题下颜色漂移、图例与曲线对不上。仅结构性的背景/文字/边框
   裸色才替换成 CSS 变量，避免逐条机械全换丢掉图表语义。 */
.ln-pv { stroke: #196ddd; stroke-width: 2.4; vector-effect: non-scaling-stroke; stroke-linejoin: round; stroke-linecap: round; }
.ln-uv { stroke: #34a853; stroke-width: 2.4; vector-effect: non-scaling-stroke; stroke-linejoin: round; stroke-linecap: round; }
.ln-cm { stroke: #f4b400; stroke-width: 2; stroke-dasharray: 5 4; vector-effect: non-scaling-stroke; }
.ln-ps { stroke: #e8710a; stroke-width: 2; stroke-dasharray: 5 4; vector-effect: non-scaling-stroke; }
.hover-line { stroke: #c2c6cc; stroke-width: 1; vector-effect: non-scaling-stroke; }
.hover-dot.pv { fill: #196ddd; stroke: #fff; stroke-width: 1.5; }
.hover-dot.uv { fill: #34a853; stroke: #fff; stroke-width: 1.5; }

.trend-axis { position: relative; height: 16px; margin-top: 2px; }
.axis-tick {
  position: absolute;
  transform: translateX(-50%);
  font-size: var(--type-2xs);
  color: var(--text-faint);
  white-space: nowrap;
}
.axis-tick.first { transform: translateX(0); }
.axis-tick.last { transform: translateX(-100%); }

.trend-tip {
  position: absolute;
  top: 6px;
  transform: translateX(-50%);
  background: rgba(30, 30, 30, .92);
  color: #fff;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: var(--type-xs, 12px);
  line-height: var(--leading-normal, 1.5);
  pointer-events: none;
  white-space: nowrap;
  box-shadow: 0 4px 12px rgba(0, 0, 0, .25);
  z-index: 5;
}
.tip-date { font-weight: 600; margin-bottom: 2px; }
.tip-row { display: flex; align-items: center; gap: 6px; }
.tip-row .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.dot.pv { background: #196ddd; }
.dot.uv { background: #34a853; }
.dot.cm { background: #f4b400; }
.dot.ps { background: #e8710a; }
.trend-legend { margin-top: 8px; display: flex; gap: 14px; flex-wrap: wrap; font-size: var(--type-xs); color: var(--text-muted); }
.trend-legend .lg-pv { color: #196ddd; }
.trend-legend .lg-uv { color: #34a853; }
.trend-legend .lg-cm { color: #f4b400; }
.trend-legend .lg-ps { color: #e8710a; }

/* v3.17.3 来源卡 */
.ref-name { max-width: 180px; }
@media (max-width: 760px) { .ref-name { max-width: 110px; } }
</style>
