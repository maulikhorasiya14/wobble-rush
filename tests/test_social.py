"""Room directory (one process or many via Redis), Quick Play, kicking, quick chat."""
import random

import pytest

from game import multiplayer
from game.directory import LocalDirectory, RedisDirectory
from game.levels import MAX_ROOM_PLAYERS
from game.multiplayer import Lobby

from .test_multiplayer import FakeConn, make_room, say


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def directories():
    out = [("local", lambda clock: LocalDirectory(clock))]
    try:
        import fakeredis
        out.append(("fakeredis", lambda clock: RedisDirectory(fakeredis.FakeRedis(), clock)))
    except ImportError:
        pass
    try:
        import redislite  # noqa: F401 - a real Redis server, when available
        out.append(("redis", lambda clock: _real_redis(clock)))
    except ImportError:
        pass
    return out


def _real_redis(clock):
    import redislite
    r = redislite.Redis()
    r.flushall()
    return RedisDirectory(r, clock)


@pytest.mark.parametrize("make", [m for _, m in directories()], ids=[n for n, _ in directories()])
def test_directory(make):
    clock = Clock()
    d = make(clock)
    assert d.reserve("ABCD") and not d.reserve("ABCD"), "codes are unique"
    d.release("ABCD")
    assert d.reserve("ABCD")
    d.publish("PUBA", {"players": 3, "max": 20, "phase": "lobby", "starts_at": 50})
    d.publish("PUBB", {"players": 9, "max": 20, "phase": "lobby", "starts_at": 60})
    d.publish("FULL", {"players": 20, "max": 20, "phase": "lobby", "starts_at": 10})
    d.publish("GOIN", {"players": 5, "max": 20, "phase": "round", "starts_at": None})
    assert [r["code"] for r in d.open_public()] == ["PUBB", "PUBA"], "fullest open room first"
    d.unpublish("PUBB")
    assert [r["code"] for r in d.open_public()] == ["PUBA"]
    clock.t += 60
    assert d.open_public() == [], "rooms that stop reporting drop out"


@pytest.fixture
def lobby(db, monkeypatch):
    return Lobby(rng=random.Random(5), timers=False, db=db)


@pytest.fixture
def conn(db):
    return lambda: FakeConn(db.new_player())


def quick(lobby, c, code=None):
    say(lobby, c, t="quick", name="Q", color="#5b8cff", **({"code": code} if code else {}))


def test_quick_play_fills_one_room_and_starts_with_bots(lobby, conn):
    a, b = conn(), conn()
    quick(lobby, a)
    code = a.last("joined")["code"]
    room = lobby.rooms[code]
    assert room.public and room.starts_at is not None
    assert a.last("room")["public"] is True and a.last("room")["starts_in"] > 0
    # The next player is matched into the same room.
    assert lobby.find_public() == code
    quick(lobby, b, lobby.find_public())
    assert b.last("joined")["code"] == code and len(room.players) == 2
    # Nobody can start it or change it by hand.
    say(lobby, a, t="start")
    assert room.phase == "lobby"
    # The wait ends: bots fill every empty spot.
    lobby.advance(code)
    rnd = a.last("round")
    assert len(rnd["roster"]) == MAX_ROOM_PLAYERS
    assert sum(r["isHuman"] for r in rnd["roster"]) == 2
    assert lobby.find_public() is None, "a running show isn't offered to new players"


def test_full_public_room_starts_soon_and_turns_people_away(lobby, conn, monkeypatch):
    first = conn()
    quick(lobby, first)
    code = first.last("joined")["code"]
    room = lobby.rooms[code]
    for _ in range(MAX_ROOM_PLAYERS - 1):
        quick(lobby, conn(), code)
    assert len(room.players) == MAX_ROOM_PLAYERS
    assert room.starts_at - multiplayer.time.time() <= multiplayer.QUICK_FULL_WAIT + 1
    late = conn()
    quick(lobby, late, code)
    err = late.last("error")
    assert err["retry"] is True and late.room is None
    assert lobby.find_public() is None


def test_public_room_starts_again_after_a_show(lobby, conn):
    a = conn()
    quick(lobby, a)
    code = a.last("joined")["code"]
    room = lobby.rooms[code]
    lobby.advance(code)                       # start
    lobby._show_over(room)
    assert room.phase == "lobby" and room.starts_at is not None
    assert lobby.find_public() == code


def test_rooms_release_their_codes(lobby, conn):
    code, host, (a,) = make_room(lobby, conn, people=2)
    assert not lobby.directory.reserve(code)
    lobby.disconnect(host)
    lobby.disconnect(a)
    assert code not in lobby.rooms and lobby.directory.reserve(code)


def test_create_with_a_reserved_code(lobby, conn):
    code = lobby.new_code()
    host = conn()
    say(lobby, host, t="create", name="H", color="#5b8cff", code=code.lower())
    assert host.last("joined")["code"] == code
    other = conn()
    say(lobby, other, t="create", name="O", color="#5b8cff", code=code)
    assert "taken" in other.last("error")["message"]


def test_host_can_kick_and_the_kicked_cant_return(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn, people=3)
    say(lobby, a, t="kick", id=b.id)          # only the host may
    assert b.room is not None
    say(lobby, host, t="kick", id=host.id)    # not yourself
    assert host.room is not None
    say(lobby, host, t="kick", id=b.id)
    assert b.room is None and b.last("kicked")
    assert [p["id"] for p in host.last("room")["players"]] == [host.id, a.id]
    say(lobby, b, t="join", code=code, name="Back", color="#ffd23f")
    assert "removed" in b.last("error")["message"] and b.room is None


def test_quick_chat_is_preset_and_rate_limited(lobby, conn):
    code, host, (a,) = make_room(lobby, conn, people=2)
    say(lobby, a, t="chat", id="gg")
    assert host.last("chat") == {"t": "chat", "from": a.id, "id": "gg"}
    say(lobby, a, t="chat", id="free text is not allowed")
    lines = [m for m in host.sent if m["t"] == "chat"]
    assert len(lines) == 1
    for _ in range(10):
        say(lobby, a, t="chat", id="wow")
    assert len([m for m in host.sent if m["t"] == "chat"]) <= 1 + multiplayer.CHAT_BURST


def test_room_and_quickplay_endpoints(client):
    code = client.post("/api/rooms/new").get_json()["code"]
    assert len(code) == 4
    q = client.post("/api/quickplay").get_json()
    assert q["new"] is True and len(q["code"]) == 4 and q["code"] != code


def test_everyone_ready_starts_a_public_show_now(lobby, conn):
    a, b = conn(), conn()
    quick(lobby, a)
    code = a.last("joined")["code"]
    quick(lobby, b, code)
    room = lobby.rooms[code]
    say(lobby, a, t="ready")
    assert a.last("room")["ready"] == [a.id]
    assert room.starts_at - multiplayer.time.time() > multiplayer.QUICK_READY_WAIT + 1, "not until everyone is ready"
    say(lobby, b, t="ready")
    assert room.starts_at - multiplayer.time.time() <= multiplayer.QUICK_READY_WAIT + 0.5
    lobby.advance(code)
    assert len(a.last("round")["roster"]) == MAX_ROOM_PLAYERS
