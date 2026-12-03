"""Checks that a player's movement is physically possible.

Browsers move their own characters (so controls respond instantly) and tell
the server where they are. That means a modified browser could claim to
teleport to the finish, run at double speed or float across gaps. The server
checks every report against what the game's physics allow:

* **Speed**: a movement budget refills at the fastest speed you can keep up
  (running on a belt, chaining dives) and holds a reserve for short bursts
  (bounce pads, being flung by a hammer).
* **Teleports**: only respawns, and only to a real respawn spot. In a race
  that must be the start or a checkpoint you actually reached.
* **Floating**: you can't stay over empty space for longer than the highest
  bounce-pad arc plus a fall.
* **Race results**: a finish needs a believable time and a path that really
  reaches the line.

Multiplayer reports that fail are dropped (the character stays where it last
legitimately was). Single-player results carry a sampled trace of the run
(``validate_trace``); a result whose trace fails isn't saved or rewarded.
"""
from __future__ import annotations

import math

from .levels import LEVELS, PHYSICS

SUSTAINED_SPEED = 380.0   # px/s you can keep up (run 230 + belt 120 + slack)
BURST = 800.0             # px of extra reserve for pads, dives and knockbacks
MAX_Z = 420.0             # higher than any pad launch
MAX_VOID_TIME = 2.4       # seconds over empty space (pad arc ~1 s, fall 0.9 s, slack)
RESPAWN_RADIUS = 140.0    # how close to a respawn spot a respawn must land
OVERSHOOT = 1.6           # a move up to this much over budget is "close": allowed now and then
MAX_CLOSE = 20            # ...but not more often than this per round
MAX_FALL_TIME = 2.5       # seconds of "falling" before you must have respawned (a fall takes 0.9 s)
TRACE_EVERY = 0.25        # seconds between samples in a single-player trace
MAX_TRACE = 4000


def _rect(x, y, w, h):
    return (x, y, x + w, y + h)


def standable(level: dict) -> list[tuple]:
    """Rectangles (x0, y0, x1, y1) you can stand on at some point in the round,
    including the full sweep of anything that moves."""
    out = [_rect(f["x"], f["y"], f["w"], f["h"]) for f in level.get("floors") or []]
    for m in level.get("movers") or []:
        out.append(_rect(m["x"] - m["amp"] - m["w"] / 2, m["y"], m["w"] + 2 * m["amp"], m["h"]))
    for key in ("bridges", "switches"):   # switch bridges (when out) and their buttons
        for o in level.get(key) or []:
            out.append(_rect(o["x"], o["y"], o["w"], o["h"]))
    for e in level.get("elevators") or []:
        out.append(_rect(e["x"], e["y"], e["w"], e["h"]))
    for r in level.get("ramps") or []:
        out.append(_rect(r["x"], r["y"], r["w"], r["h"]))
    for d in level.get("discs") or []:
        out.append(_rect(d["x"] - d["r"], d["y"] - d["r"], 2 * d["r"], 2 * d["r"]))
    for key in ("tilts", "blinks", "popups"):
        for t in level.get(key) or []:
            out.append(_rect(t["x"], t["y"], t["w"], t["h"]))
    for g in level.get("ghosts") or []:
        out.append(_rect(g["x"], g["y"], g["w"], g["h"]))
    for s in level.get("sliders") or []:
        if s.get("platform"):
            out.append(_rect(s["x"] - s["amp"] - s["w"] / 2, s["y"], s["w"] + 2 * s["amp"], s["h"]))
    t = level.get("tiles")
    if t:
        if t.get("shape") == "hex":
            r = t.get("radius", t["cols"] * t["pitch"] / 2)
            out.append(_rect(t["x"], t["y"], 2 * r + t["pitch"], 2 * r + t["pitch"]))
        else:
            out.append(_rect(t["x"], t["y"], t["cols"] * t["pitch"], t["rows"] * t["pitch"]))
    a = level.get("arena")
    if a:
        out.append(("circle", a["x"], a["y"], a["r"]))
    return out


def on_standable(areas: list[tuple], x: float, y: float, margin: float = 24.0) -> bool:
    for a in areas:
        if a[0] == "circle":
            if math.hypot(x - a[1], y - a[2]) <= a[3] + margin:
                return True
        elif a[0] - margin <= x <= a[2] + margin and a[1] - margin <= y <= a[3] + margin:
            return True
    return False


def respawn_spots(level: dict) -> list[tuple[float, float, float, int]]:
    """(x, y, radius, checkpoint index) of every place a race respawns you; index -1 = the start."""
    spots = []
    s = level.get("spawn")
    if s:
        spots.append((s["x"] + s["w"] / 2, s["y"] + s["h"] / 2, RESPAWN_RADIUS + max(s["w"], s["h"]) / 2, -1))
    for i, cp in enumerate(level.get("checkpoints") or []):
        spots.append((cp["x"], cp["spawn_y"], RESPAWN_RADIUS + cp.get("spread", 0), i))
    return spots


class MotionGuard:
    """Follows one player through one round and rejects impossible moves."""

    def __init__(self, level: dict, physics: dict = PHYSICS):
        self.level = level
        self.race = level.get("type") == "race"
        self.areas = standable(level)
        self.spots = respawn_spots(level) if self.race else []
        self.checkpoints = level.get("checkpoints") or []
        self.last: tuple[float, float, float] | None = None   # (t, x, y) of the last accepted position
        self.budget = BURST
        self.void_time = 0.0
        self.fall_time = 0.0
        self.reached = -1        # furthest checkpoint reached by accepted moves
        self.best_y = math.inf   # furthest toward the finish (races run toward y = 0)
        self.strikes = 0
        self.close = 0           # slightly-too-fast moves let through so far
        self.reasons: list[str] = []

    def _fail(self, reason: str) -> tuple[bool, str]:
        self.strikes += 1
        if len(self.reasons) < 20:
            self.reasons.append(reason)
        return False, reason

    def check(self, t: float, x: float, y: float, z: float = 0.0, falling: bool = False,
              respawned: bool = False) -> tuple[bool, str]:
        """Is this report possible? ``t`` is in seconds (server time, or round time for traces)."""
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (t, x, y, z)):
            return self._fail("bad numbers")
        if z > MAX_Z or z < -5000:   # falling characters sink far below the floor
            return self._fail("too high")
        if self.last is None:
            return self._accept(t, x, y, falling)
        lt, lx, ly = self.last
        dt = max(0.0, t - lt)
        dist = math.hypot(x - lx, y - ly)
        self.budget = min(BURST, self.budget + SUSTAINED_SPEED * dt)
        if dist > self.budget:
            if respawned and self._respawn_ok(x, y):
                self.budget = BURST
                self.void_time = self.fall_time = 0.0
                return self._accept(t, x, y, falling)
            # Several pushes can stack (riding a lift while diving, two hammers in
            # a row): let the odd slightly-too-fast move through.
            if dist <= self.budget * OVERSHOOT + 40 and self.close < MAX_CLOSE:
                self.close += 1
                self.budget = 0.0
            else:
                return self._fail(f"moved {dist:.0f}px in {dt:.2f}s")
        else:
            self.budget -= dist
        self.fall_time = self.fall_time + dt if falling else 0.0
        if self.fall_time > MAX_FALL_TIME:
            return self._fail("falling forever")
        if not falling and z <= MAX_Z and not on_standable(self.areas, x, y):
            self.void_time += dt
            if self.void_time > MAX_VOID_TIME:
                return self._fail("floating over empty space")
        else:
            self.void_time = 0.0
        return self._accept(t, x, y, falling)

    def _respawn_ok(self, x: float, y: float) -> bool:
        if not self.race:
            return on_standable(self.areas, x, y)
        return any(math.hypot(x - sx, y - sy) <= r and idx <= self.reached
                   for sx, sy, r, idx in self.spots)

    def _accept(self, t: float, x: float, y: float, falling: bool) -> tuple[bool, str]:
        self.last = (t, x, y)
        if self.race and not falling:
            self.best_y = min(self.best_y, y)
            while self.reached + 1 < len(self.checkpoints) and y < self.checkpoints[self.reached + 1]["y"]:
                self.reached += 1
        return True, ""


def min_race_time(level: dict) -> float:
    """The fastest a race could possibly be finished."""
    s = level.get("spawn")
    if not s:
        return 0.0
    # Running flat out in a straight line, with dives and pads adding a quarter on
    # top. The fastest bots take nearly twice this; nobody runs a course straight.
    return max(0.0, (s["y"] - level["finish_y"]) / (PHYSICS["max_speed"] * 1.25))


def validate_trace(level_id: str, trace, claimed_time: float, qualified: bool) -> list[str]:
    """Check a single-player round's trace. Returns problems ([] when it's fine).

    trace: [[t, x, y, z, flags], ...] sampled every ~0.25 s; flags bit 0 =
    falling, bit 1 = respawned since the last sample."""
    level = LEVELS[level_id]
    problems = []
    if not isinstance(trace, list) or len(trace) > MAX_TRACE:
        return ["missing trace"]
    rows = []
    for row in trace:
        if not (isinstance(row, list) and len(row) >= 5
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in row[:5])):
            return ["malformed trace"]
        rows.append(row)
    if not rows:
        return ["missing trace"]
    times = [r[0] for r in rows]
    if any(b < a for a, b in zip(times, times[1:])):
        return ["trace goes back in time"]
    if abs(times[-1] - claimed_time) > 1.5:
        problems.append("time doesn't match the trace")
    guard = MotionGuard(level)
    for t, x, y, z, flags, *_ in rows:
        ok, why = guard.check(float(t), float(x), float(y), float(z), bool(int(flags) & 1), bool(int(flags) & 2))
        if not ok:
            problems.append(why)
            if len(problems) > 3:
                break
    if level["type"] == "race" and qualified:
        if claimed_time < min_race_time(level):
            problems.append("faster than possible")
        if guard.best_y > level["finish_y"] + 80:
            problems.append("never reached the finish")
    return problems
