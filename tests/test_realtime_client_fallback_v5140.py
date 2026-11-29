# -*- coding: utf-8 -*-
"""v5.14.0 SSE 客户端降级逻辑守卫（第二轮 QA）。

被测文件：`vue-frontend/src/lib/realtime.js`（纯 ES 模块，不依赖 Vue）。
做法：pytest 把一段 Node 测试座写进 tmp_path，`node` 直接 import 真实的 realtime.js，
注入假的 `window.EventSource` / `document` / 虚拟时钟，按脚本推进事件序列，拿回 JSON 断言。

背景：第一轮 QA 用同构的 Node 实验证实了合并前版本的缺陷 D1 ——
「ready 过一次之后再遇 503 永不进入 polling、而 App.vue 的轮询已被停掉」，
页面既没有实时也没有轮询。本文件把那组实验固化成回归测试，并覆盖修复后新增的
就绪看门狗（10s）/ 停滞看门狗（45s）/ 周期试探（5min）。

假 EventSource 的行为按 WHATWG 规范：
- 非 200 响应（503）→ readyState=CLOSED + 一次 error，浏览器**不**自动重连；
- 网络断流 → readyState=CONNECTING + error，浏览器自行重连。

node 不在 PATH 时整文件 skip（CI 构建机都带 node，跳过只发生在没装 node 的机器）。
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

_NODE = shutil.which("node")
_MODULE = Path(__file__).resolve().parents[1] / "vue-frontend" / "src" / "lib" / "realtime.js"

pytestmark = pytest.mark.skipif(_NODE is None, reason="node 不在 PATH：无法在 Node 里加载 vue-frontend/src/lib/realtime.js")

HARNESS = r"""
import { pathToFileURL } from "node:url";

const [, , modulePath, scenario] = process.argv;

// ---------- 虚拟时钟 ----------
let now = 0;
let seq = 0;
let queue = [];
let fired = 0;
globalThis.setTimeout = (fn, ms) => { const id = ++seq; queue.push({ due: now + (ms || 0), fn, id }); return id; };
globalThis.clearTimeout = (id) => { queue = queue.filter((t) => t.id !== id); };
const BASE = 1700000000000;
Date.now = () => BASE + now;
function advance(ms) {
  const target = now + ms;
  for (;;) {
    queue.sort((a, b) => a.due - b.due);
    const t = queue[0];
    if (!t || t.due > target) break;
    queue.shift(); now = t.due; fired++; t.fn();
  }
  now = target;
}

// ---------- 假 EventSource（行为按 WHATWG 规范） ----------
const instances = [];
let policy = () => {};
class FakeEventSource {
  constructor(url, opts) {
    this.url = url; this.opts = opts; this.readyState = 0;
    this.l = {}; this.onerror = null; this.closedAt = null; this.born = now;
    instances.push(this);
    policy(this, instances.length - 1);  // 「服务器」在连接建立后按脚本行动
  }
  addEventListener(t, fn) { (this.l[t] ||= []).push(fn); }
  emit(t, data) { this.readyState = 1; (this.l[t] || []).forEach((fn) => fn({ data: data || "{}" })); }
  ready() { this.emit("ready", JSON.stringify({ tick: 2, interval: 20 })); }
  fail503() { this.readyState = 2; if (this.onerror) this.onerror({}); }   // CLOSED + error，不自动重连
  netDrop() { this.readyState = 0; if (this.onerror) this.onerror({}); }   // CONNECTING + error，浏览器会重连
  close() { this.readyState = 2; this.closedAt = now; }
}
// 浏览器里 window.X 与裸 X 是同一个全局；realtime.js 两种写法都用了，这里照搬
globalThis.window = { EventSource: FakeEventSource };
globalThis.EventSource = FakeEventSource;
globalThis.document = { hidden: false, addEventListener() {}, removeEventListener() {} };

const mod = await import(pathToFileURL(modulePath).href);

async function run(policyFn, steps) {
  policy = policyFn;
  const modes = [{ mode: "off", at: 0 }];
  let unsub;
  unsub = mod.subscribeRealtime({ onModeChange: (m) => modes.push({ mode: m, at: now }) });
  const extra = (await steps()) || {};
  // 先取快照再退订：退订本身会把 mode 切回 off，不属于被测场景
  const res = {
    modes: modes.slice(),   // 快照：退订后 modes 还会追加 off，那不属于被测场景
    constructions: instances.length,
    borns: instances.map((i) => i.born),
    closedAt: instances.map((i) => i.closedAt),
    finalMode: mod.realtimeMode(),
    fired,
    pendingTimers: queue.length,
    ...extra,
  };
  unsub();
  res.afterUnsub = { pendingTimers: queue.length, mode: mod.realtimeMode() };
  return res;
}
// 「服务器」在 ms 毫秒后行动；除刻意模拟「流建立 1 秒后才断」外一律用 0，时间戳才能精确到退避表
const later = (es, ms, fn) => setTimeout(() => fn(es), ms);
let hbSeen = 0;
// 一条健康连接：立刻 ready，之后每 15 秒一帧 hb（与服务端心跳周期一致）
function healthy(es) {
  later(es, 0, (e) => e.ready());
  const hb = () => { es.emit("hb"); hbSeen++; setTimeout(hb, 15000); };
  setTimeout(hb, 15000);
}
const silence = () => {};

const SCENARIOS = {
  // ① 从未 ready、连续 CLOSED(503) 失败
  neverReady503: () => run((es) => later(es, 0, (e) => e.fail503()), async () => { advance(60000); }),
  // ② ready 一次之后服务端持续 503
  readyThen503: () => run(
    (es, n) => { if (n === 0) { later(es, 0, (e) => e.ready()); later(es, 1000, (e) => e.fail503()); } else later(es, 0, (e) => e.fail503()); },
    async () => { advance(600000); },
  ),
  // ③ 建连后始终没有任何帧（CDN 边缘把首帧憋住）
  neverAnyFrame: () => run(silence, async () => { advance(60000); }),
  // ④ ready 之后持续 CONNECTING 的 error
  readyThenConnectingErrors: () => run(
    (es, n) => { if (n === 0) { later(es, 0, (e) => e.ready()); later(es, 1000, (e) => e.netDrop()); later(es, 2000, (e) => e.netDrop()); later(es, 3000, (e) => e.netDrop()); } },
    async () => { advance(10000); },
  ),
  // ⑤a ready 之后 45 秒没有任何事件帧
  readyThenSilent45s: () => run((es) => later(es, 0, (e) => e.ready()), async () => {
    advance(44000);
    const at44 = { mode: mod.realtimeMode(), closed: instances[0].closedAt, constructions: instances.length, fired };
    advance(1000);
    const at45 = { mode: mod.realtimeMode(), closed: instances[0].closedAt, constructions: instances.length, fired };
    return { at44, at45 };
  }),
  // ⑤b ready 之后每 15 秒一帧 hb（健康连接：ready + 持续心跳）
  readyThenHeartbeats: () => run(healthy, async () => { advance(120000); return { hbSeen }; }),
  // ⑥ 进入 polling 后一次试探成功
  pollingThenProbeSucceeds: () => run(
    (es, n) => { if (n <= 2) later(es, 0, (e) => e.fail503()); else later(es, 0, (e) => e.ready()); },
    async () => {
      advance(20000);
      const before = { mode: mod.realtimeMode(), constructions: instances.length };
      advance(290000);          // now=310000 < 315000：到点前
      const still = { mode: mod.realtimeMode(), constructions: instances.length };
      advance(20000);           // 越过 315000：试探应发生
      return { before, still };
    },
  ),
  // ⑦ 普通抖动：ready → 掉线一次 → 重连成功（之后是带心跳的健康连接）
  jitterOnce: () => run(
    (es, n) => { if (n === 0) { later(es, 0, (e) => e.ready()); later(es, 1000, (e) => e.fail503()); } else healthy(es, n); },
    async () => { advance(120000); },
  ),
  // ⑧ unsubscribe 之后推进任意长时间
  unsubscribeStopsEverything: async () => {
    policy = (es) => later(es, 0, (e) => e.fail503());
    const modes = [{ mode: "off", at: 0 }];
    let unsub = mod.subscribeRealtime({ onModeChange: (m) => modes.push({ mode: m, at: now }) });
    advance(20000);          // 此时已在 polling，并排了一个 5 分钟后的试探
    const beforeFired = fired;
    unsub();
    const pendingAfterUnsub = queue.length;
    advance(10 * 365 * 24 * 3600 * 1000);
    return {
      modes, constructions: instances.length, borns: instances.map((i) => i.born),
      finalMode: mod.realtimeMode(), fired, pendingTimers: queue.length,
      firedAfterUnsub: fired - beforeFired, pendingAfterUnsub, wasPolling: modes.some((m) => m.mode === "polling"),
    };
  },
};

console.log(JSON.stringify(await SCENARIOS[scenario]()));
"""


def _run(tmp_path, scenario):
    harness = tmp_path / ("harness_%s.mjs" % scenario)
    harness.write_text(HARNESS, encoding="utf-8")
    proc = subprocess.run(
        [_NODE, str(harness), str(_MODULE), scenario],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    assert proc.returncode == 0, "node 测试座异常退出：%s\n%s" % (proc.stderr[-1500:], proc.stdout[-500:])
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _mode_seq(r):
    return [m["mode"] for m in r["modes"]]


def _first_at(r, mode):
    return next(m["at"] for m in r["modes"] if m["mode"] == mode)


def _at_most_three_failures(r):
    """进入 polling 前，客户端最多只能建 3 次连接（MAX_ERRORS=3）。"""
    assert r["constructions"] <= 4, "进入轮询前建的连接数超过阈值：constructed=%d modes=%r" % (
        r["constructions"], r["modes"])
    # modes 里 polling 出现时，已建的连接数就是「失败次数」；borns 的时间戳能反推
    at = _first_at(r, "polling")
    assert len([b for b in r["borns"] if b <= at]) <= 3, "polling 之前尝试了超过 3 次：%r" % (r["borns"],)


# ---------- ① 从未 ready ----------


def test_从未ready_连续3次CLOSED失败_进入polling(tmp_path):
    r = _run(tmp_path, "neverReady503")
    assert _mode_seq(r) == ["off", "polling"], r["modes"]
    assert r["finalMode"] == "polling"
    assert r["constructions"] == 3, "应当恰好 3 次失败后停止重连：%r" % (r["borns"],)
    assert _first_at(r, "polling") == 15000, "退避 5s + 10s，第 3 次失败在 15s：%r" % (r["modes"],)
    assert r["pendingTimers"] == 1, "进入轮询后只剩一个周期试探定时器：%d" % r["pendingTimers"]


# ---------- ② ready 之后持续 503（第一轮缺陷 D1） ----------


def test_ready之后持续503_3次内进入polling(tmp_path):
    r = _run(tmp_path, "readyThen503")
    assert _mode_seq(r) == ["off", "sse", "polling"], "ready 之后再遇持续 503 必须回到轮询：%r" % (r["modes"],)
    _at_most_three_failures(r)
    assert _first_at(r, "polling") == 16000, "应当在 1s 断线 + 5s + 10s 退避内进入轮询：%r" % (r["modes"],)
    # 5 分钟后的周期试探仍然拿不到名额：不能再回到 sse，也不能无限建连
    assert r["finalMode"] == "polling"
    assert r["constructions"] == 4, "10 分钟内只应多试探 1 次（300s 一次）：%r" % (r["borns"],)
    assert r["borns"][3] - _first_at(r, "polling") == 300000
    assert r["pendingTimers"] == 1, "试探失败后应继续排下一次试探：:%d" % r["pendingTimers"]


# ---------- ③ 建连后 10 秒没有 ready ----------


def test_建连后10秒没有任何帧_第3次时进入polling(tmp_path):
    r = _run(tmp_path, "neverAnyFrame")
    assert _mode_seq(r) == ["off", "polling"], r["modes"]
    assert r["constructions"] == 3
    lifetimes = [c - b for b, c in zip(r["borns"], r["closedAt"], strict=True)]
    assert all(x >= 10000 for x in lifetimes), "就绪看门狗应在 10s 到点才关闭：%r" % (lifetimes,)
    assert _first_at(r, "polling") == 45000, "10s + 5s + 10s + 10s + 10s：%r" % (r["modes"],)
    assert r["fired"] >= 3, "三次失败都必须由看门狗定时器发现（没有 error 事件）"


# ---------- ④ ready 之后持续 CONNECTING error ----------


def test_ready之后持续CONNECTING的error_3次内进入polling(tmp_path):
    r = _run(tmp_path, "readyThenConnectingErrors")
    assert _mode_seq(r) == ["off", "sse", "polling"], r["modes"]
    assert r["constructions"] == 1, "前两次 CONNECTING error 交给浏览器，不另建连接：%r" % (r["borns"],)
    assert r["closedAt"][0] == 3000, "第 3 次 error 时客户端应主动关闭这条连接：%r" % (r["closedAt"],)
    assert _first_at(r, "polling") == 3000


# ---------- ⑤ 停滞看门狗 ----------


def test_ready之后45秒没有任何事件_判失败并关闭连接(tmp_path):
    r = _run(tmp_path, "readyThenSilent45s")
    assert r["at44"]["mode"] == "sse" and r["at44"]["closed"] is None, "44s 还不该判失败：%r" % (r["at44"],)
    assert r["at45"]["closed"] == 45000, "45s 没有任何事件帧应关闭连接：%r" % (r["at45"],)
    assert r["at45"]["fired"] - r["at44"]["fired"] >= 1, "必须由停滞看门狗发现"
    assert "polling" not in _mode_seq(r), "单次停滞只记一次失败，不该直接进轮询：%r" % (r["modes"],)


def test_ready后每15秒一帧hb_不判停滞(tmp_path):
    r = _run(tmp_path, "readyThenHeartbeats")
    assert _mode_seq(r) == ["off", "sse"], r["modes"]
    assert r["constructions"] == 1 and r["closedAt"][0] is None, "心跳正常时连接不应被关闭"
    assert r["finalMode"] == "sse"
    assert r["hbSeen"] == 8, "120s 内应有 8 帧 hb 送达（15s 一帧）：%d" % r["hbSeen"]


# ---------- ⑥ 周期试探 ----------


def test_polling后一次试探成功_回到sse(tmp_path):
    r = _run(tmp_path, "pollingThenProbeSucceeds")
    assert r["before"]["mode"] == "polling"
    assert r["still"]["constructions"] == 3 and r["still"]["mode"] == "polling", "到点前不应试探"
    assert _mode_seq(r) == ["off", "polling", "sse"], r["modes"]
    assert r["constructions"] == 4 and r["borns"][3] == 315000, "试探应在进入轮询 300s 后：%r" % (r["borns"],)
    assert r["finalMode"] == "sse"
    assert r["pendingTimers"] == 1, "回到 sse 后只剩停滞看门狗，周期试探应清掉：%d" % r["pendingTimers"]


# ---------- ⑦ 普通抖动 ----------


def test_普通抖动掉线一次_全程不进polling(tmp_path):
    r = _run(tmp_path, "jitterOnce")
    assert _mode_seq(r) == ["off", "sse"], "一次掉线重连成功，不应经过 polling：%r" % (r["modes"],)
    assert r["constructions"] == 2 and r["borns"] == [0, 6000], "5s 退避后重连：%r" % (r["borns"],)
    assert r["closedAt"][0] == 1000 and r["closedAt"][1] is None
    assert r["finalMode"] == "sse"
    assert r["closedAt"][1] is None


# ---------- ⑧ unsubscribe ----------


def test_unsubscribe之后_没有任何定时器触发也没有新建连接(tmp_path):
    r = _run(tmp_path, "unsubscribeStopsEverything")
    assert r["wasPolling"], "前提：取消前已处于 polling 并排了周期试探"
    assert r["pendingAfterUnsub"] == 0, "取消订阅时应清掉全部定时器：%d" % (r["pendingAfterUnsub"],)
    assert r["firedAfterUnsub"] == 0, "推进 10 年后仍有定时器触发"
    assert r["constructions"] == 3 and r["borns"] == [0, 5000, 15000], "取消后不应新建连接：%r" % (r["borns"],)
    assert r["finalMode"] == "off"
