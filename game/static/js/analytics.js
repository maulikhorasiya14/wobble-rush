// Anonymous gameplay analytics and crash reports (see game/analytics.py).
// Events are queued and sent in small batches; when the page closes the last
// batch goes with sendBeacon. Nothing here may ever break the game: every
// failure is swallowed and the queue is capped.
const session = Math.random().toString(36).slice(2) + Date.now().toString(36);
const started = performance.now();
let queue = [];
let errors = 0;

export function track(kind, data = {}) {
  try {
    if (queue.length < 200) queue.push({ kind, data });
    if (queue.length >= 20) flush();
  } catch { /* never mind */ }
}

export function flush(beacon = false) {
  if (!queue.length) return;
  const body = JSON.stringify({ session, events: queue.splice(0, 50) });
  try {
    if (beacon && navigator.sendBeacon) navigator.sendBeacon("/api/events", new Blob([body], { type: "application/json" }));
    else fetch("/api/events", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true }).catch(() => {});
  } catch { /* never mind */ }
}

export const seconds = () => Math.round((performance.now() - started) / 1000);

/** Start: a session event, a heartbeat for session length, crash reports, and a final flush. */
export function startAnalytics(info) {
  track("session_start", info);
  setInterval(() => { track("session_ping", { seconds: seconds() }); flush(); }, 60000);
  addEventListener("pagehide", () => { track("session_end", { seconds: seconds() }); flush(true); });
  const report = (message, source, line, stack) => {
    if (errors++ >= 5) return;   // a loop of errors shouldn't flood the server
    track("error", { message: String(message).slice(0, 300), source: String(source || "").split("/").pop(), line, stack: String(stack || "").slice(0, 300), device: info.device });
    flush();
  };
  addEventListener("error", (e) => report(e.message, e.filename, e.lineno, e.error?.stack));
  addEventListener("unhandledrejection", (e) => report(e.reason?.message || e.reason, "promise", 0, e.reason?.stack));
  return report;
}
