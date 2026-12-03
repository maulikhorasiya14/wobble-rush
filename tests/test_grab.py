"""Grabbing and shoving, run in the real game physics (world.js in V8)."""
import json

import pytest

from game import simhost
from game.levels import LEVELS, PHYSICS

pytestmark = pytest.mark.skipif(not simhost.available(), reason="needs mini-racer")

HARNESS = """
function setup(levelText, physText, ids, ext) {
  var roster = ids.map(function (id, i) { return { id: id, name: id, color: '#fff', isHuman: true, skill: 0.5 }; });
  globalThis.W = new __mods.World(JSON.parse(levelText), JSON.parse(physText), roster,
    { qualify: 8, countdown: 0.01, seed: 1, multiplayer: true, external: ext });
  W.update(0.02);
  W.update(0.02);   // running now
  W.bodies.forEach(function (b) { b.stun = 0; b.vx = b.vy = 0; });
  // Line them up: a at the centre facing +x, b just in front of it.
  var a = W.bodies[0], b = W.bodies[1];
  var cx = W.bodies[0].x, cy = W.bodies[0].y;
  a.x = cx; a.y = cy; a.fx = 1; a.fy = 0;
  b.x = cx + 2 * W.R + 6; b.y = cy;
  for (var i = 2; i < W.bodies.length; i++) { W.bodies[i].x = cx + 400 + i * 50; W.bodies[i].y = cy; }
  return true;
}
// Step with intents: {id: {grab, jump, mx, my}}. Bodies keep still otherwise.
function run(seconds, intents) {
  var log = [];
  var steps = Math.round(seconds * 120);
  for (var s = 0; s < steps; s++) {
    W.intents = new Map();
    W.bodies.forEach(function (b) {
      var it = (intents || {})[b.id] || {};
      var full = { mx: it.mx || 0, my: it.my || 0, jump: !!it.jump, dive: false, grab: !!it.grab };
      if (!W.external.has(b.id)) { W._control(b, full, 1 / 120); }
      else { b.grabKey = !!it.grab; }
    });
    W.events.length = 0;
    W._updateGrabs(1 / 120);
    for (var k = 0; k < W.events.length; k++) log.push(W.events[k].type);
    W.bodies.forEach(function (b) { if (!W.external.has(b.id)) W._integrate(b, 1 / 120); });
    W.time += 1 / 120;
  }
  var a = W.bodies[0], b = W.bodies[1];
  return JSON.stringify({ log: log, aGrab: a.grab, bHeld: b.heldBy, bVx: b.vx, bStun: b.stun, aCd: a.grabCd, bImm: b.grabImm,
                          hb: b.hb, aTail: a.tail, bTail: b.tail });
}
"""


@pytest.fixture
def world():
    from py_mini_racer import MiniRacer
    ctx = MiniRacer()
    ctx.eval(simhost.bundle())
    ctx.eval(HARNESS)

    def make(level="spin_arena", ext=(), n=2, tails=False):
        lvl = dict(LEVELS[level])
        ctx.call("setup", json.dumps(lvl), json.dumps(PHYSICS), [f"p{i}" for i in range(n)], list(ext))
        if tails:
            ctx.eval("W.bodies[1].tail = true; W.bodies[1].immune = 0; W.bodies[0].tail = false;")
        return lambda seconds, intents=None: json.loads(ctx.call("run", seconds, intents or {}))
    return make


def test_hold_slows_and_lets_go_by_itself(world):
    run = world()
    r = run(0.5, {"p0": {"grab": True}})
    assert r["aGrab"] == "p1" and r["bHeld"] == "p0" and r["hb"] == 1
    assert "grab" in r["log"]
    r = run(1.5, {"p0": {"grab": True}})       # still holding the key...
    assert r["aGrab"] is None and r["bHeld"] is None, "holds can't last forever"
    assert r["aCd"] > 0 and r["bImm"] > 0, "a cooldown and a moment of immunity follow"
    r = run(0.2, {"p0": {"grab": False}})
    r = run(0.2, {"p0": {"grab": True}})
    assert r["aGrab"] is None, "can't grab them again straight away"


def test_tap_shoves(world):
    run = world()
    run(0.1, {"p0": {"grab": True}})
    r = run(0.05, {"p0": {"grab": False}})
    assert "shove" in r["log"] and r["bVx"] > 200 and r["bStun"] > 0


def test_wriggling_breaks_free(world):
    run = world()
    step = 1 / 120   # one jump press
    run(0.1, {"p0": {"grab": True}})
    r = run(step, {"p0": {"grab": True}, "p1": {"jump": True}})
    assert r["bHeld"] == "p0", "one wriggle isn't enough"
    run(0.1, {"p0": {"grab": True}})
    r = run(step, {"p0": {"grab": True}, "p1": {"jump": True}})
    assert r["bHeld"] is None and "breakfree" in r["log"]


def test_must_face_and_reach(world):
    run = world()
    r = run(0.1, {"p0": {"grab": True, "mx": -1}})   # turned away
    assert r["aGrab"] is None and "grabmiss" in r["log"]


def test_grabbing_the_tail_holder_takes_the_tail(world):
    run = world("ribbon_rumble", tails=True)
    r = run(0.1, {"p0": {"grab": True}})
    assert r["aTail"] is True and r["bTail"] is False


def test_remote_players_get_the_verdict_not_the_push(world):
    """A held/shoved player moved by another browser: the host only sets the flags and events."""
    run = world(ext=["p1"])
    run(0.1, {"p0": {"grab": True}})
    r = run(0.05, {"p0": {"grab": False}})
    assert "shove" in r["log"] and abs(r["bVx"]) < 1, "their own browser applies the shove"
