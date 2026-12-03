// Fallback for when the game server can't run a multiplayer round itself:
// the room host's browser runs it (roundhost.js) in this background worker.
//
// A worker keeps a steady pace even when the host's tab is in the background
// or busy drawing. It has its own connection to the server, so snapshots go
// straight out and players' reports come straight in without waiting on the
// host's page. (If that connection can't be made, the page relays instead.)
import { RoundHost } from "./roundhost.js";

let host = null, timer = null;
let ws = null, attached = false, cred = null, retry = null;
let perfT = 0, perfSteps = 0, perfTicks = 0, perfLate = 0;

const now = () => performance.now() / 1000;

self.onmessage = ({ data: m }) => {
  if (m.t === "start") {
    cred = m.cred;
    connect();
    clearInterval(timer);
    host = new RoundHost(m, now());
    timer = setInterval(tick, 4);
  } else if (m.t === "state") {
    host?.state(m, now());               // relayed by the page (fallback)
  } else if (m.t === "left") {
    host?.left(m.id);
  } else if (m.t === "stop") {
    clearInterval(timer);
    host = null;
  }
};

/** Our own line to the server, logged in as the host's game. */
function connect() {
  if (ws || !cred) return;
  const url = new URL(cred.url || "/ws", self.location.href);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  try {
    ws = new WebSocket(url);
  } catch {
    ws = null;
    return;
  }
  ws.onopen = () => ws.send(JSON.stringify({ t: "attach", id: cred.id, secret: cred.secret }));
  ws.onmessage = (e) => {
    let m;
    try { m = JSON.parse(e.data); } catch { return; }
    if (m.t === "attached") { attached = true; self.postMessage({ t: "attached" }); }
    else if (m.t === "state") host?.state(m, now());
    else if (m.t === "left") host?.left(m.id);
  };
  ws.onclose = () => {
    ws = null;
    if (attached) self.postMessage({ t: "detached" });
    attached = false;
    clearTimeout(retry);
    retry = setTimeout(connect, 1000);
  };
}

function send(text) {
  if (attached && ws && ws.readyState === WebSocket.OPEN) ws.send(text);
  else self.postMessage({ t: "relay", text });   // the page sends it for us
}

function tick() {
  if (!host) return;
  const t = now();
  // How well this device keeps up: ticks that came late, steps per second.
  if (host.last && t - host.last > 0.05) perfLate++;
  perfTicks++;
  const before = host.steps;
  for (const text of host.tick(t)) send(text);
  perfSteps += host.steps - before;
  if (t - perfT > 5) {
    if (perfT) self.postMessage({ t: "perf", late: perfLate / Math.max(1, perfTicks), sps: perfSteps / (t - perfT) });
    perfT = t; perfSteps = perfTicks = perfLate = 0;
  }
  if (host.done) { clearInterval(timer); host = null; }
}
