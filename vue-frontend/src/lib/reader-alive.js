// v7.2.0 读者在场感（Reader Alive）—— 本地优先的轻互动调度层。
// 设计文档：docs/reader-alive-design.md
//
// 三条底线（守卫 tests/test_reader_alive_v720.py 钉死）：
// 1. 不做任何网络上报：停留、进度、回执全部在浏览器本地判断与记忆；
// 2. 只有一个全局 tick + 一个 IntersectionObserver，没有卡片时全部停掉；
// 3. 存储读写一律 try/catch：隐私模式 / 配额满时退回内存，不白屏。
import { ref } from "vue";
import { state } from "../store.js";

export const RA_CONFIG = Object.freeze({
  DWELL_VISIBLE_RATIO: 0.6,      // 卡片可见面积 ≥ 60% 才计时
  DWELL_LEAVE_RATIO: 0.4,        // 低于 40% 立即中止并隐藏提示
  DWELL_ACTIVE_MS: 20000,        // 连续活跃停留 20s 才出现提示
  DWELL_IDLE_MS: 30000,          // 30s 无交互视为不活跃：冻结计时（不清零）
  DWELL_GRACE_MS: 8000,          // 列表开始观察后至少 8s 才允许提示
  DWELL_SHOW_MS: 8000,           // 提示出现后自动收起（不打扰）
  SESSION_MAX_HINTS: 2,          // 每会话全站最多提示 2 次
  RESUME_MAX_ENTRIES: 20,        // 本地最多记 20 篇进度
  RESUME_MAX_AGE_DAYS: 30,       // 30 天未读自动过期
  RESUME_MIN_RATIO: 0.05,        // 低于 5% 不算读到过
  RESUME_DONE_RATIO: 0.95,       // ≥ 95% 记为读完（不再提示继续阅读）
  FINISH_RATIO: 0.95,            // 读完回执触发的滚动进度
  FINISH_MIN_MS: 30000,          // 读完回执最少停留 30s
  FINISH_MIN_RATIO_OF_EST: 0.3,  // 且不少于预计阅读时长的 30%
  FINISH_MAX_MIN_MS: 180000,     // 但最多要求 3 分钟（超长文 30% 也可能是十几分钟，不现实）
});

const MODES = ["off", "hint", "full"];

// 站点开关（/api/site 的 reader_alive；未加载 / 脏值回落默认 hint）。
// 读的是 reactive 的 state.site，所以后台切换后组件里的 computed 会跟着更新。
export function readerAliveMode() {
  const raw = state.site && state.site.reader_alive;
  const m = raw && typeof raw === "object" ? raw.mode : raw;
  return MODES.indexOf(m) >= 0 ? m : "hint";
}

export function readerAliveEnabled() {
  return readerAliveMode() !== "off";
}

// ---------- 本地存储（sessionStorage / localStorage，失败退内存） ----------
const SESSION_KEY = "llhhy:ra:session";
const RESUME_KEY = "llhhy:ra:resume";
const NEVER_KEY = "llhhy:ra:never";
const NEVER_MAX = 200;
const _mem = {};

function _store(kind) {
  try {
    return kind === "s" ? window.sessionStorage : window.localStorage;
  } catch (e) {
    return null;
  }
}

function _readJSON(kind, key, fallback) {
  try {
    let raw = null;
    try {
      const st = _store(kind);
      if (st) raw = st.getItem(key);
    } catch (e) { /* 隐私模式：getItem 也可能抛错，走下面的内存回落 */ }
    // ⚠️ 必须回落 _mem：配额满 / 隐私模式下 setItem 会抛错，此时 _writeJSON
    // 仍把值写进 _mem，但 storage 里没有 —— 只读 storage 会拿到 null，
    // 「降级内存」就成了空话（同一页里刚记的进度/频控立刻丢失）。
    if (!raw) raw = _mem[key];
    if (!raw) return fallback;
    const v = JSON.parse(raw);
    return v == null ? fallback : v;
  } catch (e) {
    return fallback;
  }
}

function _writeJSON(kind, key, value) {
  const raw = JSON.stringify(value);
  _mem[key] = raw;
  try {
    const st = _store(kind);
    if (st) st.setItem(key, raw);
  } catch (e) { /* 配额满 / 隐私模式：内存副本仍在，本页可用 */ }
}

function _session() {
  const s = _readJSON("s", SESSION_KEY, null);
  if (s && typeof s === "object") {
    return {
      hinted: Array.isArray(s.hinted) ? s.hinted : [],
      count: Number(s.count) || 0,
      finishShown: Array.isArray(s.finishShown) ? s.finishShown : [],
    };
  }
  return { hinted: [], count: 0, finishShown: [] };
}

function _saveSession(s) {
  _writeJSON("s", SESSION_KEY, s);
}

function _neverList() {
  const v = _readJSON("l", NEVER_KEY, []);
  return Array.isArray(v) ? v : [];
}

// ---------- 继续阅读（本地进度） ----------
export const readerResume = ref(null); // 最近一篇「读到一半」→ 给 ResumeBar 用

function _pruneResume(map, now) {
  const out = {};
  const maxAge = RA_CONFIG.RESUME_MAX_AGE_DAYS * 86400000;
  Object.keys(map || {}).forEach((slug) => {
    const e = map[slug];
    if (!e || typeof e !== "object") return;
    const ts = Number(e.updatedAt) || 0;
    if (!ts || now - ts > maxAge) return;
    out[slug] = {
      ratio: Math.max(0, Math.min(1, Number(e.ratio) || 0)),
      title: String(e.title || ""),
      updatedAt: ts,
      done: !!e.done,
    };
  });
  const keys = Object.keys(out).sort((a, b) => out[b].updatedAt - out[a].updatedAt);
  keys.slice(RA_CONFIG.RESUME_MAX_ENTRIES).forEach((k) => { delete out[k]; });
  return out;
}

function _refreshResume(map) {
  const clean = _pruneResume(map || _readJSON("l", RESUME_KEY, {}), Date.now());
  let best = null;
  Object.keys(clean).forEach((slug) => {
    const e = clean[slug];
    if (e.done) return;
    if (e.ratio < RA_CONFIG.RESUME_MIN_RATIO) return;
    if (e.ratio >= RA_CONFIG.RESUME_DONE_RATIO) return;
    if (!best || e.updatedAt > best.updatedAt) {
      best = { slug, title: e.title, ratio: e.ratio, updatedAt: e.updatedAt };
    }
  });
  readerResume.value = best;
  return clean;
}

const _lastResumeWrite = {};

// 记录阅读进度。默认每篇每 2s 最多落一次盘；离开页面时用 force 补一次。
export function recordProgress(slug, ratio, title, opts) {
  if (!slug || !readerAliveEnabled()) return;
  const now = Date.now();
  const force = !!(opts && opts.force);
  if (!force && _lastResumeWrite[slug] && now - _lastResumeWrite[slug] < 2000) return;
  _lastResumeWrite[slug] = now;
  const r = Math.max(0, Math.min(1, Number(ratio) || 0));
  const map = _pruneResume(_readJSON("l", RESUME_KEY, {}), now);
  const prev = map[slug] || {};
  map[slug] = {
    ratio: r,
    title: String(title || prev.title || ""),
    updatedAt: now,
    done: r >= RA_CONFIG.RESUME_DONE_RATIO,
  };
  const trimmed = _pruneResume(map, now);
  _writeJSON("l", RESUME_KEY, trimmed);
  _refreshResume(trimmed);
}

export function flushProgress(slug, ratio, title) {
  recordProgress(slug, ratio, title, { force: true });
}

// 返回某篇可恢复的进度（5% ~ 95%）；否则 null。
export function getProgress(slug) {
  if (!slug) return null;
  const map = _pruneResume(_readJSON("l", RESUME_KEY, {}), Date.now());
  const e = map[slug];
  if (!e) return null;
  if (e.ratio < RA_CONFIG.RESUME_MIN_RATIO || e.ratio >= RA_CONFIG.RESUME_DONE_RATIO) return null;
  return e;
}

// ---------- 读完回执（会话内每篇一次） ----------
export function canShowFinish(slug) {
  if (!slug || !readerAliveEnabled()) return false;
  return _session().finishShown.indexOf(slug) < 0;
}

export function markFinishShown(slug) {
  if (!slug) return;
  const s = _session();
  if (s.finishShown.indexOf(slug) < 0) s.finishShown.push(slug);
  _saveSession(s);
}

// ---------- 停留提示调度（单 tick + 单观察器） ----------
const _cards = new Map(); // el -> entry
let _observer = null;
let _tickTimer = null;
let _listening = false;
let _lastInteraction = 0;
let _lastMoveMark = 0;
let _graceUntil = 0;
let _activeHint = null; // 同一时刻只让一张卡片出提示，避免整屏同时冒字

function _markActive() {
  _lastInteraction = Date.now();
}

function _onPointerMove() {
  // 指针移动可能每秒几十次：500ms 节流，只记时间戳，不做别的
  const now = Date.now();
  if (now - _lastMoveMark < 500) return;
  _lastMoveMark = now;
  _lastInteraction = now;
}

function _onKey() {
  // 不记录按了什么键，只说明「人还在」；输入框打字同样算活跃
  _lastInteraction = Date.now();
}

function _onVisibility() {
  if (document.hidden) {
    // 切后台：所有卡片活跃累计清零，回落中的提示立即收起；回前台重新累计
    _cards.forEach((c) => {
      c.activeMs = 0;
      _notifyHide(c);
    });
    _lastInteraction = 0;
  } else {
    _markActive();
  }
}

function _notifyHide(c) {
  if (_activeHint === c) _activeHint = null;
  if (!c.notified) return;
  c.notified = false;
  try {
    if (c.onHide) c.onHide();
  } catch (e) { /* 单个卡片的回调异常不能拖垮调度 */ }
}

function _canHint(slug) {
  if (_neverList().indexOf(slug) >= 0) return false;
  const s = _session();
  if (s.count >= RA_CONFIG.SESSION_MAX_HINTS) return false;
  return s.hinted.indexOf(slug) < 0;
}

function _sessionMarkHint(slug) {
  const s = _session();
  s.hinted.push(slug);
  s.count += 1;
  _saveSession(s);
}

function _onIntersect(entries) {
  entries.forEach((en) => {
    const c = _cards.get(en.target);
    if (!c) return;
    const ratio = en.isIntersecting ? en.intersectionRatio : 0;
    c.visibleRatio = ratio;
    if (ratio < RA_CONFIG.DWELL_LEAVE_RATIO) {
      c.activeMs = 0;
      _notifyHide(c);
    }
  });
}

function _tick() {
  if (typeof document !== "undefined" && document.hidden) return;
  if (!readerAliveEnabled()) {
    _cards.forEach((c) => { c.activeMs = 0; _notifyHide(c); });
    return;
  }
  const now = Date.now();
  // 同一时刻只提示一张卡：当前提示到点自动收起前，其他卡暂停累计（也避免整屏同时冒提示）
  if (_activeHint) {
    if (now >= _activeHint.hideAt) _notifyHide(_activeHint);
    return;
  }
  const active = now - _lastInteraction <= RA_CONFIG.DWELL_IDLE_MS;
  _cards.forEach((c) => {
    if (_activeHint) return; // 本轮已有一张卡出提示，其余卡不再检查
    if (c.shown) return;
    if (c.visibleRatio < RA_CONFIG.DWELL_VISIBLE_RATIO) { c.activeMs = 0; return; }
    if (!active) return; // 不活跃：冻结累计值，等下一次交互继续
    if (now < _graceUntil) return; // 列表加载后先安静 8s
    c.activeMs += 1000;
    if (c.activeMs < RA_CONFIG.DWELL_ACTIVE_MS) return;
    if (!_canHint(c.slug)) { c.shown = true; return; }
    c.shown = true;
    c.notified = true;
    c.hideAt = now + RA_CONFIG.DWELL_SHOW_MS;
    _activeHint = c;
    _cards.forEach((o) => { if (o !== c) o.activeMs = 0; });
    _sessionMarkHint(c.slug);
    try {
      if (c.onShow) c.onShow({ slug: c.slug, minutes: c.minutes });
    } catch (e) { /* 同上 */ }
  });
}

function _ensureStarted() {
  if (!_listening) {
    _listening = true;
    _lastInteraction = Date.now();
    window.addEventListener("pointerdown", _markActive, { passive: true });
    window.addEventListener("pointermove", _onPointerMove, { passive: true });
    window.addEventListener("keydown", _onKey, { passive: true });
    window.addEventListener("wheel", _markActive, { passive: true });
    window.addEventListener("scroll", _markActive, { passive: true });
    document.addEventListener("visibilitychange", _onVisibility);
  }
  if (!_observer && typeof IntersectionObserver !== "undefined") {
    _observer = new IntersectionObserver(_onIntersect, {
      threshold: [RA_CONFIG.DWELL_LEAVE_RATIO, RA_CONFIG.DWELL_VISIBLE_RATIO],
    });
  }
  if (!_tickTimer) {
    if (!_graceUntil) _graceUntil = Date.now() + RA_CONFIG.DWELL_GRACE_MS;
    _tickTimer = setInterval(_tick, 1000);
  }
}

function _teardownIfIdle() {
  if (_cards.size) return;
  if (_tickTimer) { clearInterval(_tickTimer); _tickTimer = null; }
  if (_observer) { _observer.disconnect(); _observer = null; }
  if (_listening) {
    window.removeEventListener("pointerdown", _markActive);
    window.removeEventListener("pointermove", _onPointerMove);
    window.removeEventListener("keydown", _onKey);
    window.removeEventListener("wheel", _markActive);
    window.removeEventListener("scroll", _markActive);
    document.removeEventListener("visibilitychange", _onVisibility);
    _listening = false;
  }
  _graceUntil = 0;
  _activeHint = null;
}

// 观察一张卡片。返回注销函数（PostCard 在 onBeforeUnmount 调用）。
// 回调：onShow({ slug, minutes }) 出现提示；onHide() 收起提示（离开视口/切后台/关开关）。
export function observeDwellCard(el, opts) {
  const options = opts || {};
  const slug = options.slug;
  if (!el || !slug || typeof window === "undefined") return () => {};
  if (typeof IntersectionObserver === "undefined") return () => {}; // 老浏览器：不启用，不降级轮询
  try {
    const conn = navigator.connection;
    if (conn && conn.saveData) return () => {}; // 省流量模式：不打扰
  } catch (e) { /* 旧环境无 connection */ }
  const entry = {
    el,
    slug,
    minutes: Number(options.minutes) || 0,
    onShow: options.onShow,
    onHide: options.onHide,
    visibleRatio: 0,
    activeMs: 0,
    shown: false,
    notified: false,
    hideAt: 0,
  };
  _cards.set(el, entry);
  _ensureStarted();
  if (_observer) _observer.observe(el);
  return () => {
    _cards.delete(el);
    if (_observer) {
      try { _observer.unobserve(el); } catch (e) { /* 已断开 */ }
    }
    _teardownIfIdle();
  };
}

// 永久「不再提示这篇文章」。
export function dismissDwell(slug) {
  if (!slug) return;
  const list = _neverList().filter((x) => x !== slug);
  list.push(slug);
  _writeJSON("l", NEVER_KEY, list.slice(-NEVER_MAX));
  _cards.forEach((c) => {
    if (c.slug === slug) { c.shown = true; _notifyHide(c); }
  });
}

if (typeof window !== "undefined") _refreshResume();
