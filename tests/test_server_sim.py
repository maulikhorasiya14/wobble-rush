"""Multiplayer rounds run on the server (game/simhost.py), end to end."""
import json
import random
import time

import pytest

from game import multiplayer, simhost
from game.levels import LEVELS
from game.multiplayer import Lobby

from .test_multiplayer import FakeConn, make_room, say

pytestmark = pytest.mark.skipif(not simhost.available(), reason="mini-racer not installed")

# A short straight course: walk 300 px to the finish.
MINI = {
    "id": "test_mini", "name": "Mini", "type": "race", "camera": "follow", "par_time": 5,
    "description": "", "goal": "", "bounds": {"w": 400, "h": 800},
    "theme": dict(LEVELS["spin_sprint"]["theme"]),
    "floors": [{"x": 0, "y": 0, "w": 400, "h": 800}],
    "spawn": {"x": 180, "y": 700, "w": 40, "h": 40}, "finish_y": 400,
    "checkpoints": [], "waypoints": [{"x": 200, "y": 100}],
}


@pytest.fixture
def sims():
    return simhost.SimPool(lanes=1)


@pytest.fixture
def lobby(db, sims, monkeypatch):
    monkeypatch.setattr(multiplayer, "INTRO_SECONDS", 0)   # 3-2-1 only
    lob = Lobby(rng=random.Random(3), timers=False, db=db, sims=sims)
    return lob


@pytest.fixture
def conn(db):
    return lambda: FakeConn(db.new_player())


def wait_for(pred, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.02)
    return False


def snaps(c):
    return [m for m in c.sent if m["t"] == "snap"]


def test_bundle_builds_and_names_the_round_host_as_server(lobby, conn, monkeypatch):
    assert "RoundHost" in simhost.bundle()
    monkeypatch.setitem(LEVELS, "test_mini", MINI)
    monkeypatch.setattr(multiplayer, "make_show", lambda *a, **k: [{"level": "test_mini", "qualify": 1}])
    code, host, (a,) = make_room(lobby, conn, people=2, rounds=1)
    say(lobby, host, t="start")
    rnd = host.last("round")
    assert rnd["host"] == multiplayer.SERVER_HOST
    assert wait_for(lambda: len(snaps(a)) > 5), "snapshots reach every player"
    lobby.rooms[code].sim.stop()


def test_a_server_run_round_finishes_and_ends_the_show(lobby, conn, monkeypatch):
    monkeypatch.setitem(LEVELS, "test_mini", MINI)
    monkeypatch.setattr(multiplayer, "make_show", lambda *a, **k: [{"level": "test_mini", "qualify": 1}])
    code, host, (a,) = make_room(lobby, conn, people=2, rounds=1)
    say(lobby, host, t="start")
    assert wait_for(lambda: any(s["s"] == "running" for s in snaps(a)), 6)
    # a walks to the finish at running speed, reporting 20 times a second.
    t0 = time.monotonic()
    y = 720.0
    while y > 380 and time.monotonic() - t0 < 5:
        now = time.monotonic()
        y = 720 - 220 * (now - t0)
        row = [200, round(y, 1), 0, 0, -220, 0, 0, -1] + [0] * 12 + [1 << 7]
        say(lobby, a, t="state", at=round(now, 3), s=row, ev=[])
        time.sleep(0.05)
    assert wait_for(lambda: "round_result" in a.kinds(), 5), "the server decides the round"
    result = a.last("round_result")
    assert result["qualified"] == [a.id] and result["done"] is True
    assert result["results"][a.id]["qualified"] is True
    lobby.advance(code)
    over = a.last("show_over")
    assert over["you"]["won"] is True
    assert lobby.db.load_profile(a.player_id)["stats"]["wins"] == 1


def test_host_leaving_doesnt_restart_a_server_run_round(lobby, conn, monkeypatch):
    monkeypatch.setitem(LEVELS, "test_mini", MINI)
    monkeypatch.setattr(multiplayer, "make_show", lambda *a, **k: [{"level": "test_mini", "qualify": 1}])
    code, host, (a, b) = make_room(lobby, conn, people=3, rounds=1)
    say(lobby, host, t="start")
    seed = a.last("round")["seed"]
    lobby.disconnect(host)
    assert sum(1 for k in a.kinds() if k == "round") == 1, "no restart"
    assert a.last("round")["seed"] == seed
    assert lobby.rooms[code].host is a
    assert "new host" in a.last("notice")["message"]
    lobby.rooms[code].sim.stop()


def test_engine_errors_fall_back_to_a_browser(lobby, conn, monkeypatch):
    broken = dict(MINI, id="broken", spinners=5)   # not a list: the world constructor throws
    monkeypatch.setitem(LEVELS, "broken", broken)
    monkeypatch.setattr(multiplayer, "make_show", lambda *a, **k: [{"level": "broken", "qualify": 1}])
    code, host, (a,) = make_room(lobby, conn, people=2, rounds=1)
    say(lobby, host, t="start")
    assert wait_for(lambda: sum(1 for k in a.kinds() if k == "round") == 2, 5)
    assert a.last("round")["host"] == host.id, "the round restarts in the host's browser"
    assert lobby.rooms[code].browser_only
