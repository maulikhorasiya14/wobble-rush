"""Server-side round simulation.

Multiplayer rounds used to run in the room host's browser, so one slow phone
could slow down everyone. Now the server runs them itself, using the very
same JavaScript (roundhost.js, world.js, bots.js, netsync.js) in an embedded
V8 engine (the ``mini-racer`` package).

Each call into the engine has a fixed cost (it hands work to the engine's own
thread), so rooms share engines: a ``SimPool`` has a few *lanes*, each a
thread with one engine that runs all of its rooms in one batched call per
tick. Lanes run in parallel on separate cores.

If the engine isn't installed, ``available()`` is False and rooms fall back
to the host's browser, as before.
"""
from __future__ import annotations

import itertools
import json
import logging
import os
import re
import threading
import time

try:  # optional dependency
    from py_mini_racer import MiniRacer
except ImportError:  # pragma: no cover - depends on the install
    MiniRacer = None

log = logging.getLogger(__name__)

JS_DIR = os.path.join(os.path.dirname(__file__), "static", "js")
MODULES = ["bots.js", "world.js", "netsync.js", "roundhost.js"]  # dependency order
TICK = 1 / 60  # seconds between batched ticks (each round still steps its physics at 120 Hz)

_IMPORT = re.compile(r'^import\s*\{([^}]*)\}\s*from\s*"[^"]+";\s*$', re.M)
_EXPORT = re.compile(r"^export\s+(?:async\s+)?(function|class|const|let)\s+(\w+)", re.M)

RUNTIME = """
var __hosts = {};
function __batch(text) {
  var m = JSON.parse(text), now = m.now, res = {};
  globalThis.__nowMs = now * 1000;
  for (var i = 0; i < m.start.length; i++) {
    var s = m.start[i];
    try { __hosts[s.key] = new __mods.RoundHost(s.cfg, now); }
    catch (e) { res[s.key] = { error: String(e && e.stack || e) }; }
  }
  for (var i = 0; i < m.stop.length; i++) delete __hosts[m.stop[i]];
  for (var i = 0; i < m.states.length; i++) {
    var st = m.states[i], h = __hosts[st[0]];
    if (h) h.state(st[1], now);
  }
  for (var i = 0; i < m.left.length; i++) {
    var l = m.left[i], h = __hosts[l[0]];
    if (h) h.left(l[1]);
  }
  for (var key in __hosts) {
    var h = __hosts[key];
    try {
      var out = h.tick(now);
      res[key] = { out: out, done: h.done };
      if (h.done) delete __hosts[key];
    } catch (e) {
      res[key] = { error: String(e && e.stack || e) };
      delete __hosts[key];
    }
  }
  return JSON.stringify(res);
}
"""

_bundle: str | None = None
_bundle_lock = threading.Lock()


def available() -> bool:
    return MiniRacer is not None


def build_bundle() -> str:
    """The modules as one plain script: each in its own scope, sharing exports
    through ``__mods`` (the engine runs scripts, not ES modules)."""
    parts = ["var __mods = {};",
             # Only the snapshot clock reads this; the server sets it every tick.
             "var performance = { now: function () { return globalThis.__nowMs || 0; } };"]
    for name in MODULES:
        with open(os.path.join(JS_DIR, name), encoding="utf-8") as fh:
            src = fh.read()
        names = [m.group(2) for m in _EXPORT.finditer(src)]
        src = _IMPORT.sub(lambda m: f"const {{{m.group(1)}}} = __mods;", src)
        src = _EXPORT.sub(lambda m: m.group(0).replace("export ", "", 1), src)
        if re.search(r"^\s*import\s", src, re.M):
            raise ValueError(f"{name}: unsupported import form")
        parts.append(f"(function () {{\n{src}\nObject.assign(__mods, {{ {', '.join(names)} }});\n}})();")
    parts.append(RUNTIME)
    return "\n".join(parts)


def bundle() -> str:
    global _bundle
    with _bundle_lock:
        if _bundle is None:
            _bundle = build_bundle()
        return _bundle


class ServerSim:
    """One room's rounds, run by a lane of the pool. ``on_snap(text)`` gets each
    snapshot (JSON text), ``on_end(msg)`` the round's result once, and
    ``on_error(text)`` a crash. All are called from the lane's thread."""

    _keys = itertools.count(1)

    def __init__(self, pool: SimPool, on_snap, on_end, on_error=None):
        self.pool = pool
        self.lane = pool.pick()
        self.on_snap = on_snap
        self.on_end = on_end
        self.on_error = on_error
        self.key = None
        self.ended = False
        self.error: str | None = None
        self.callback_failed = False

    def start(self, cfg: dict) -> None:
        """cfg: {level, physics, roster, qualify, countdown, index, seed}."""
        self.stop()
        self.key = f"r{next(self._keys)}"
        self.ended = False
        self.lane.add(self, cfg)

    def state(self, msg: dict) -> None:
        if self.key:
            self.lane.queue_state(self.key, msg)

    def left(self, pid: str) -> None:
        if self.key:
            self.lane.queue_left(self.key, pid)

    def stop(self) -> None:
        if self.key:
            self.lane.remove(self.key)
            self.key = None

    @property
    def running(self) -> bool:
        return self.key is not None and self.lane.has(self.key)


class Lane(threading.Thread):
    """A thread with one engine that ticks all of its rooms together."""

    def __init__(self, index: int):
        super().__init__(daemon=True, name=f"sim-lane-{index}")
        self.ctx = MiniRacer()
        self.ctx.eval(bundle())
        self.lock = threading.Lock()
        self.sims: dict[str, ServerSim] = {}
        self.pending_start: list[tuple[str, dict]] = []
        self.pending_stop: list[str] = []
        self.states: list[list] = []
        self.lefts: list[list] = []
        self.wake = threading.Event()
        # Performance: milliseconds per batched tick (smoothed and worst recent).
        self.tick_ms = 0.0
        self.max_tick_ms = 0.0
        self.ticks = 0
        self.start()

    def load(self) -> int:
        with self.lock:
            return len(self.sims)

    def has(self, key: str) -> bool:
        with self.lock:
            return key in self.sims

    def add(self, sim: ServerSim, cfg: dict) -> None:
        with self.lock:
            self.sims[sim.key] = sim
            self.pending_start.append((sim.key, cfg))
        self.wake.set()

    def remove(self, key: str) -> None:
        with self.lock:
            if self.sims.pop(key, None) is not None:
                self.pending_stop.append(key)
            self.pending_start = [p for p in self.pending_start if p[0] != key]

    def queue_state(self, key: str, msg: dict) -> None:
        with self.lock:
            if key in self.sims:
                self.states.append([key, msg])

    def queue_left(self, key: str, pid: str) -> None:
        with self.lock:
            if key in self.sims:
                self.lefts.append([key, pid])

    def run(self) -> None:
        next_t = time.monotonic()
        while True:
            with self.lock:
                idle = not self.sims and not self.pending_stop
            if idle:
                self.wake.wait(1.0)
                self.wake.clear()
                next_t = time.monotonic()
                continue
            self._tick()
            next_t += TICK
            delay = next_t - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            else:
                next_t = time.monotonic()  # fell behind: don't catch up in a burst

    def _tick(self) -> None:
        with self.lock:
            batch = {"now": time.monotonic(), "start": [{"key": k, "cfg": c} for k, c in self.pending_start],
                     "stop": self.pending_stop, "states": self.states, "left": self.lefts}
            self.pending_start, self.pending_stop, self.states, self.lefts = [], [], [], []
            sims = dict(self.sims)
        t0 = time.perf_counter()
        try:
            res = json.loads(self.ctx.call("__batch", json.dumps(batch, separators=(",", ":"))))
        except Exception as exc:  # the whole engine failed: end every round on it
            res = {key: {"error": f"{type(exc).__name__}: {exc}"} for key in sims}
        ms = (time.perf_counter() - t0) * 1000
        self.ticks += 1
        self.tick_ms = self.tick_ms * 0.95 + ms * 0.05
        self.max_tick_ms = max(self.max_tick_ms * 0.995, ms)
        for key, r in res.items():
            sim = sims.get(key)
            if sim is None or sim.key != key:
                continue
            try:
                if "error" in r:
                    sim.error = r["error"]
                    self.remove(key)
                    sim.key = None
                    if sim.on_error:
                        sim.on_error(r["error"])
                    continue
                for text in r.get("out", []):
                    if sim.key != key:
                        break
                    if text.startswith('{"t":"snap"'):
                        sim.on_snap(text)
                    elif not sim.ended:
                        sim.ended = True
                        sim.on_end(json.loads(text))
                if r.get("done"):
                    with self.lock:
                        self.sims.pop(key, None)
            except Exception:  # a callback failing must not stop the other rooms
                if not sim.callback_failed:  # it may fail every tick: log it once per room
                    sim.callback_failed = True
                    log.exception("A room's simulation callback failed")


class SimPool:
    """The server's simulation lanes (created lazily, up to ``lanes``)."""

    def __init__(self, lanes: int | None = None):
        if MiniRacer is None:
            raise RuntimeError("mini-racer is not installed")
        self.max_lanes = lanes or max(1, min(8, (os.cpu_count() or 2) - 1))
        self.lanes: list[Lane] = []
        self.lock = threading.Lock()

    def pick(self) -> Lane:
        """The least busy lane, adding lanes until there are max_lanes."""
        with self.lock:
            if len(self.lanes) < self.max_lanes and (not self.lanes or min(lane.load() for lane in self.lanes) > 0):
                self.lanes.append(Lane(len(self.lanes)))
            return min(self.lanes, key=lambda lane: (lane.load(), lane.tick_ms))

    def stats(self) -> list[dict]:
        return [{"rooms": lane.load(), "tick_ms": round(lane.tick_ms, 2), "max_tick_ms": round(lane.max_tick_ms, 2)}
                for lane in self.lanes]
