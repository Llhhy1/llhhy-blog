// SSE 实时推送客户端（v5.14.0）。
//
// 设计要点（每一条都对应线上会出的事）：
//
// 1. **单连接复用**：浏览器对同源 HTTP/1.1 默认只允许 6 条并发连接，一条 SSE 就占一条，
//    而且后端每条连接独占一个 gthread 线程。所以这里全局只维护**一个** EventSource，
//    多个订阅者共用（引用计数），不是每个组件各开一条。
// 2. **有界降级**：后端在连接超限/关闭时会回 503 + `fallback: polling`。但 EventSource
//    拿不到 HTTP 状态码（这是它的设计缺陷），只能看 error 事件。而浏览器收到 503 这类
//    非 200 响应的行为是：readyState 置 CLOSED、触发一次 error、**不再自动重连**。
//    所以这里不把重连交给浏览器，而是自己数失败：建连失败、10 秒没收到 ready、45 秒没有
//    任何事件帧，任一来源连续累计 3 次 → 判定不可用，切轮询并每 5 分钟试探一次恢复；
//    只有收到 ready 才清零计数。无论是否曾经连上过，失败都有界 —— 既不会无限重连，
//    也不会停在一个「既没有连接、也没开轮询」的状态。
// 3. **后台标签页关闭连接**：标签页在后台时没人看，白占一个线程。隐藏超过 60 秒就断开，
//    重新可见时重连——用户切回来的瞬间正好赶上重连，观感与常驻无异。
// 4. **不碰 CSRF / 不自定义请求头**：EventSource 无法设置 header，靠浏览器自动带同源
//    会话 Cookie，后端也只暴露 GET 只读端点。

const ENDPOINT = "/api/realtime/stream";
const RETRY_HINT = 5000;        // 与服务端 ready 帧里的 retry 保持一致
const MAX_ERRORS = 3;           // 连续失败（建连失败 / 就绪超时 / 停滞）到这个数就降级；只有 ready 能清零
const HIDDEN_GRACE_MS = 60000;  // 后台标签页允许挂多久
const READY_TIMEOUT_MS = 10000;   // 建连后这么久没收到 ready 算失败（如 CDN 边缘把首帧憋住）
const STALE_TIMEOUT_MS = 45000;   // ready 后这么久没有任何事件帧算停滞（心跳 15s 一帧，三帧都没到）
const PROBE_INTERVAL_MS = 300000; // 轮询模式下试探恢复 SSE 的间隔

let es = null;
let subscribers = 0;
let mode = "off";               // off | sse | polling
let errorStreak = 0;
let hiddenTimer = null;
let reconnectTimer = null;
let reconnectDelay = RETRY_HINT;   // 指数退避：5s → 10s → 20s → 40s → 60s 封顶
let readyTimer = null;             // 就绪看门狗
let staleTimer = null;             // 停滞看门狗
let probeTimer = null;             // 轮询模式的周期试探
let nextProbeAt = 0;               // 下次试探的最早时刻；到点时页面在后台则延到可见后再试
let handlers = { onOnline: null, onNotification: null, onPending: null, onModeChange: null };

function applyMode(next) {
  if (mode === next) return;
  mode = next;
  try { handlers.onModeChange && handlers.onModeChange(next); } catch (e) { /* 订阅者自己的异常不该影响连接 */ }
}

export function realtimeMode() {
  return mode;
}

function open() {
  if (es || typeof window === "undefined") return;
  if (!window.EventSource) {
    // 老浏览器（含部分 WebView）没有 EventSource：直接走轮询，不报错、也不试探
    applyMode("polling");
    return;
  }
  if (document.hidden) return;

  let src;
  try {
    src = new EventSource(ENDPOINT, { withCredentials: true });
  } catch (e) {
    // 构造函数都抛异常（如 URL 不被接受）：确定性失败，重试没有意义
    applyMode("polling");
    return;
  }
  es = src;

  // 就绪看门狗：连接建立了但 ready 迟迟不来（CDN 边缘缓冲、代理握手后不转发）——
  // 既没有 error 也没有事件，只有定时器能发现它。
  readyTimer = setTimeout(() => { if (es === src) failConnection(); }, READY_TIMEOUT_MS);

  // 只认「当前这条」连接的事件：被关掉的旧连接即便再吐事件也不能改动状态
  const on = (name, fn) => src.addEventListener(name, (ev) => { if (es === src) fn(ev); });

  on("ready", () => {
    errorStreak = 0;                // 失败计数只在收到 ready 时清零
    reconnectDelay = RETRY_HINT;    // 连上了就把退避复位
    clearTimeout(readyTimer);
    readyTimer = null;
    clearTimeout(probeTimer);       // 试探成功：回到 sse，不再需要周期试探
    probeTimer = null;
    touchStale();
    applyMode("sse");
    // 刻意**不关闭连接**：ready 只是握手帧，后面还有事件要收。
    // 重连间隔已由服务端的 ready 帧声明 `retry: 5000`（见 myblog/realtime.py 的 event_stream）。
  });

  on("online", (ev) => {
    touchStale();
    const d = safeParse(ev.data);
    if (d && handlers.onOnline) handlers.onOnline(d);
  });

  on("notification", (ev) => {
    touchStale();
    const d = safeParse(ev.data);
    if (d && handlers.onNotification) handlers.onNotification(d);
  });

  on("pending", (ev) => {
    touchStale();
    const d = safeParse(ev.data);
    if (d && handlers.onPending) handlers.onPending(d);
  });

  // 心跳：SSE 注释行浏览器不会派发给 JS，所以服务端发的是 `hb` 事件帧。
  // 这里只给停滞看门狗续命，不调用任何订阅者回调。
  on("hb", () => touchStale());

  src.onerror = () => {
    if (es !== src) return;
    const closed = src.readyState === 2; /* CLOSED */
    // CONNECTING(0)：网络断流，浏览器会按 retry 间隔自动重连 —— 前两次交给它（抖动通常秒级恢复）。
    // CLOSED(2)：非 200 响应（503 等），浏览器不再重连，必须由客户端处理。
    // 两种情况累计到 MAX_ERRORS 都由客户端接管：关闭连接、走统一失败处理。
    if (!closed && errorStreak + 1 < MAX_ERRORS) {
      errorStreak += 1;
      return;
    }
    failConnection();
  };
}

/**
 * 统一的「这次没成功」：清定时器 → 关连接 → 记一次失败 →
 * 到阈值切轮询并排期试探，否则按退避排期重连。
 * onerror（CLOSED / CONNECTING 两条路径）、就绪看门狗、停滞看门狗都走这里。
 */
function failConnection() {
  errorStreak += 1;
  clearTimeout(readyTimer);
  readyTimer = null;
  clearTimeout(staleTimer);
  staleTimer = null;
  clearTimeout(reconnectTimer);
  reconnectTimer = null;
  closeConnection();
  if (errorStreak >= MAX_ERRORS) {
    applyMode("polling");
    scheduleProbe();
    return;
  }
  scheduleReconnect();
}

function scheduleReconnect() {
  // 阈值内的重连用指数退避：5 → 10 → 20 → 40 → 60 秒封顶（实际到不了 60，第 3 次失败就进轮询）。
  // 固定 5 秒重试在「连接名额长期占满」时会变成每客户端 12 次/分钟的无效请求。
  // 退避在收到 ready 时复位。
  clearTimeout(reconnectTimer);
  reconnectTimer = setTimeout(() => {
    reconnectTimer = null;
    if (subscribers > 0) open();
  }, reconnectDelay);
  reconnectDelay = Math.min(reconnectDelay * 2, 60000);
}

function touchStale() {
  // 每收到一个事件帧就重新计时。ready 之后流被中间层憋住时既没有 error 也没有事件，
  // 只有这个定时器能发现；心跳 15 秒一帧，正常流下它永远不会到点。
  clearTimeout(staleTimer);
  staleTimer = setTimeout(() => {
    staleTimer = null;
    if (es) failConnection();
  }, STALE_TIMEOUT_MS);
}

function scheduleProbe() {
  if (typeof window === "undefined" || !window.EventSource) return;
  clearTimeout(probeTimer);
  nextProbeAt = Date.now() + PROBE_INTERVAL_MS;
  probeTimer = setTimeout(() => {
    probeTimer = null;
    // 到点时页面在后台：跳过本次（后台没人看），可见后由 onVisibility 补探
    if (document.hidden) return;
    if (subscribers > 0 && !es) open();
  }, PROBE_INTERVAL_MS);
}

function closeConnection() {
  if (es) {
    try { es.close(); } catch (e) { /* ignore */ }
    es = null;
  }
}

function clearTimers() {
  clearTimeout(hiddenTimer);
  hiddenTimer = null;
  clearTimeout(reconnectTimer);
  reconnectTimer = null;
  clearTimeout(readyTimer);
  readyTimer = null;
  clearTimeout(staleTimer);
  staleTimer = null;
  clearTimeout(probeTimer);
  probeTimer = null;
}

function safeParse(raw) {
  try { return JSON.parse(raw); } catch (e) { return null; }
}

function onVisibility() {
  if (document.hidden) {
    // 不立刻断：短暂切标签页（比如复制个链接）不必重连
    clearTimeout(hiddenTimer);
    hiddenTimer = setTimeout(() => {
      hiddenTimer = null;
      // 藏够了：断开释放线程。重连与看门狗一起清掉，可见后重新 open 会重新计时
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
      clearTimeout(readyTimer);
      readyTimer = null;
      clearTimeout(staleTimer);
      staleTimer = null;
      closeConnection();
      // 只有 sse 才切 off（App.vue 在 off 下不启动轮询，等可见后重连）；
      // polling 下保持 polling —— App.vue 的轮询定时器自带「隐藏时跳过」
      if (mode === "sse") applyMode("off");
    }, HIDDEN_GRACE_MS);
  } else {
    clearTimeout(hiddenTimer);
    hiddenTimer = null;
    if (subscribers <= 0) return;
    if (mode === "polling") {
      // 轮询中：按周期试探，不是一可见就重连。但从后台切回且距上次试探已超过间隔 → 立即试一次
      if (Date.now() >= nextProbeAt) {
        scheduleProbe();
        open();
      }
      return;
    }
    open();
  }
}

/**
 * 开始订阅。重复调用只增加引用计数。
 * @param {{onOnline?:Function,onNotification?:Function,onPending?:Function,onModeChange?:Function}} cb
 * @returns {Function} 取消订阅
 */
export function subscribeRealtime(cb = {}) {
  handlers = { ...handlers, ...cb };
  subscribers += 1;
  if (subscribers === 1) {
    if (typeof document !== "undefined") document.addEventListener("visibilitychange", onVisibility);
    open();
  }
  let done = false;
  return function unsubscribe() {
    if (done) return;
    done = true;
    subscribers = Math.max(0, subscribers - 1);
    if (subscribers === 0) {
      // 全部定时器一起清：之后不可能再有任何回调触发，更不可能新建连接
      clearTimers();
      closeConnection();
      if (typeof document !== "undefined") document.removeEventListener("visibilitychange", onVisibility);
      errorStreak = 0;
      reconnectDelay = RETRY_HINT;
      nextProbeAt = 0;
      applyMode("off");
    }
  };
}
