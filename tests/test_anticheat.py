"""The movement checks: honest play passes, cheats don't."""
import json

import pytest

from game import anticheat, simhost
from game.levels import LEVELS, PHYSICS

RACE = LEVELS["spin_sprint"]


def walk(guard, points, dt=0.05, t0=0.0, **kw):
    t = t0
    results = []
    for x, y in points:
        results.append(guard.check(t, x, y, **kw)[0])
        t += dt
    return results


def start():
    s = RACE["spawn"]
    return s["x"] + s["w"] / 2, s["y"] + s["h"] / 2


def test_running_pace_passes_and_speed_hacks_fail():
    x, y = start()
    g = anticheat.MotionGuard(RACE)
    assert all(walk(g, [(x, y - 11.5 * i) for i in range(200)]))      # 230 px/s for 10 s
    g = anticheat.MotionGuard(RACE)
    assert not all(walk(g, [(x, y - 35 * i) for i in range(200)]))    # 700 px/s
    assert g.strikes > 0


def test_teleport_and_fake_respawn_ahead_fail():
    x, y = start()
    g = anticheat.MotionGuard(RACE)
    g.check(0, x, y)
    assert not g.check(0.05, x, RACE["finish_y"] - 5)[0]
    assert not g.check(0.1, x, RACE["finish_y"] - 5, respawned=True)[0]
    cp = RACE["checkpoints"][-1]
    assert not g.check(0.15, cp["x"], cp["spawn_y"], respawned=True)[0], "a checkpoint you never reached"
    assert g.check(0.2, x, y + 5, respawned=True)[0], "respawning at the start is always fine"


def test_floating_over_a_gap_fails():
    g = anticheat.MotionGuard(RACE)
    # Find a spot over empty space next to the course.
    void_x = RACE["bounds"]["w"] + 400
    _, y = start()
    t, ok = 0.0, True
    g.check(t, void_x, y)
    for _ in range(80):
        t += 0.05
        ok = g.check(t, void_x, y)[0] and ok
    assert not ok and "floating" in g.reasons[-1]


def test_cannot_keep_falling_forever():
    x, y = start()
    g = anticheat.MotionGuard(RACE)
    results = walk(g, [(x, y)] * 80, falling=True)
    assert not all(results)


def test_trace_validation():
    x, y = start()
    fin = RACE["finish_y"]
    # A believable run: 230 px/s straight up the course.
    n = int((y - fin + 50) / (230 * 0.25)) + 1
    honest = [[i * 0.25, x, y - 230 * 0.25 * i, 0, 0] for i in range(n)]
    t_end = honest[-1][0]
    assert anticheat.min_race_time(RACE) < t_end
    assert anticheat.validate_trace("spin_sprint", honest, t_end, True) == []
    # Claiming a faster time than the trace shows.
    assert anticheat.validate_trace("spin_sprint", honest, t_end / 2, True)
    # Teleport in the middle.
    cheat = honest[:5] + [[1.5, x, fin - 20, 0, 0]]
    assert anticheat.validate_trace("spin_sprint", cheat, 1.5, True)
    # Qualified without reaching the line.
    assert "never reached the finish" in anticheat.validate_trace("spin_sprint", honest[:10], honest[9][0], True)
    assert anticheat.validate_trace("spin_sprint", "nope", 10, True) == ["missing trace"]
    assert anticheat.validate_trace("spin_sprint", [[0, 1, 2]], 0, False) == ["malformed trace"]


@pytest.mark.skipif(not simhost.available(), reason="needs mini-racer to run the bots")
@pytest.mark.parametrize("level_id", [k for k in LEVELS if k != "practice"])
def test_bots_never_trip_the_checks(level_id):
    """Bots play by the same physics as people: none of their moves may be rejected."""
    from py_mini_racer import MiniRacer
    ctx = MiniRacer()
    ctx.eval(simhost.bundle())
    ctx.eval("""
function runTraces(cfgText, seconds, every) {
  var c = JSON.parse(cfgText);
  var w = new __mods.World(c.level, c.physics, c.roster, {qualify: 8, countdown: 0.05, seed: 11});
  var out = {}, respawned = {}, t = 0, next = 0;
  for (var i = 0; i < c.roster.length; i++) out[c.roster[i].id] = [];
  while (t < seconds && w.status !== "ended") {
    w.update(1/120); t += 1/120;
    for (var k = 0; k < w.events.length; k++) { var e = w.events[k]; if (e.type === "respawn" && e.id) respawned[e.id] = true; }
    w.events.length = 0;
    if (t >= next) {
      next += every;
      for (var j = 0; j < w.bodies.length; j++) {
        var b = w.bodies[j];
        if (b.eliminated || b.hidden || b.finished) continue;
        out[b.id].push([w.time, b.x, b.y, b.z, (b.falling ? 1 : 0) | (respawned[b.id] ? 2 : 0)]);
        respawned[b.id] = false;
      }
    }
  }
  return JSON.stringify(out);
}""")
    roster = [{"id": f"b{i}", "name": "b", "color": "#fff", "isHuman": False, "skill": 0.15 + 0.07 * i} for i in range(12)]
    cfg = json.dumps({"level": LEVELS[level_id], "physics": PHYSICS, "roster": roster})
    traces = json.loads(ctx.call("runTraces", cfg, 60, 0.05))
    for bid, rows in traces.items():
        g = anticheat.MotionGuard(LEVELS[level_id])
        for t, x, y, z, f in rows:
            ok, why = g.check(t, x, y, z, bool(f & 1), bool(f & 2))
            assert ok, (bid, t, why, round(x), round(y), z)
