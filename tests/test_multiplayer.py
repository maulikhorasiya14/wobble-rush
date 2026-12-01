"""Room codes, joining, and running a multiplayer show (no real sockets)."""
import json
import random

import pytest

from game.levels import MAX_ROOM_PLAYERS, make_show, qualify_counts
from game.multiplayer import Lobby


class FakeConn:
    """Stands in for a browser connection: records what the server sends."""

    def __init__(self, player_id):
        self.player_id = player_id
        self.id = None
        self.name = "Player"
        self.color = None
        self.room = None
        self.sent = []
        self.secret = "s3cret"
        self.sim = None
        self.owner = None
        self.closed = False
        self.dropped_at = None
        self.fps = 0.0
        self.slow = 0
        self.look = {}
        self.emotes = set()
        self.last_emote = 0.0
        self.ready = False

    def close(self, wait=False):
        self.closed = True

    def send(self, msg, droppable=False, key=None):
        self.sent.append(json.loads(msg) if isinstance(msg, str) else msg)

    def last(self, kind):
        return next(m for m in reversed(self.sent) if m["t"] == kind)

    def kinds(self):
        return [m["t"] for m in self.sent]


@pytest.fixture
def lobby(db):
    return Lobby(rng=random.Random(1), timers=False, db=db)


@pytest.fixture
def conn(db):
    return lambda: FakeConn(db.new_player())


def row(x, y, z=0, flags=0):
    """A full state report body (see encodeBody in netsync.js)."""
    return [x, y, z] + [0] * 17 + [flags]


def say(lobby, c, **msg):
    lobby.handle(c, json.dumps(msg))


def make_room(lobby, conn, people=3, **settings):
    settings.setdefault("bots", 0)
    host = conn()
    say(lobby, host, t="create", name="Host", color="#5b8cff", **settings)
    code = host.last("joined")["code"]
    others = []
    for i in range(people - 1):
        c = conn()
        say(lobby, c, t="join", code=code.lower(), name=f"Friend{i}", color="#ffd23f")
        others.append(c)
    return code, host, others


def test_qualify_counts_scale_with_players():
    assert qualify_counts(3, 12) == [8, 4, 1]
    for players in range(2, MAX_ROOM_PLAYERS + 1):
        for rounds in range(1, 6):
            if players < rounds + 1:
                with pytest.raises(ValueError):
                    qualify_counts(rounds, players)
                continue
            q = qualify_counts(rounds, players)
            assert q[-1] == 1 and q[0] < players
            assert all(a > b for a, b in zip(q, q[1:])), (players, rounds, q)


def test_short_shows_for_small_groups():
    assert [r["qualify"] for r in make_show(2, players=3)] == [2, 1]
    one = make_show(1, players=2)
    assert len(one) == 1 and one[0]["qualify"] == 1


def test_create_and_join_with_code(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn)
    assert len(code) == 4 and code.isalpha()
    room = a.last("room")
    assert [p["name"] for p in room["players"]] == ["Host", "Friend0", "Friend1"]
    assert room["host"] == host.id

    stranger = conn()
    say(lobby, stranger, t="join", code="ZZZZ", name="X")
    assert "No room" in stranger.last("error")["message"]


def test_room_is_capped_at_20(lobby, conn):
    code, host, others = make_room(lobby, conn, people=MAX_ROOM_PLAYERS)
    assert len(host.last("room")["players"]) == MAX_ROOM_PLAYERS
    late = conn()
    say(lobby, late, t="join", code=code, name="Late")
    assert "full" in late.last("error")["message"]


def test_duplicate_names_get_a_number(lobby, conn):
    code, host, _ = make_room(lobby, conn, people=1)
    twin = conn()
    say(lobby, twin, t="join", code=code, name="Host")
    assert twin.name == "Host 2"


def test_only_host_changes_settings_and_starts(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn)
    say(lobby, a, t="settings", rounds=1)
    say(lobby, a, t="start")
    assert host.last("room")["rounds"] == 3
    assert "round" not in a.kinds()
    say(lobby, host, t="start")  # 3 people can't play 3 rounds
    assert "at least 4" in host.last("error")["message"]
    say(lobby, host, t="settings", rounds=2)
    say(lobby, host, t="start")
    assert a.last("round")["qualify"] == 2


def test_new_rooms_fill_with_bots_by_default(lobby, conn):
    host = conn()
    say(lobby, host, t="create", name="Host")
    assert host.last("room")["bots"] == 12


def test_bots_fill_the_show(lobby, conn):
    code, host, others = make_room(lobby, conn, people=2, rounds=3, bots=12)
    say(lobby, host, t="start")
    rnd = host.last("round")
    assert len(rnd["roster"]) == 12
    assert sum(r["isHuman"] for r in rnd["roster"]) == 2


def test_states_go_to_host_and_snapshots_to_everyone(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    say(lobby, a, t="state", s=[1.5, 2, "x", True] + [0] * 17, ev=[{"type": "jump", "x": 3, "y": 4}, {"type": "hack"}])
    got = host.last("state")
    assert got == {"t": "state", "id": a.id, "at": None, "s": [1.5, 2, 0, 0] + [0] * 17, "ev": [{"type": "jump", "x": 3, "y": 4}]}
    # Rows too short to check are dropped.
    say(lobby, a, t="state", s=[1, 2], ev=[])
    assert len(host.last("state")["s"]) == 21
    say(lobby, a, t="snap", i=0)  # only the host may send snapshots
    assert "snap" not in b.kinds()
    say(lobby, host, t="snap", i=0, b=[])
    assert b.last("snap")["i"] == 0 and "snap" not in host.kinds()


def play_round(lobby, host, qualified, results):
    rnd = host.last("round")
    say(lobby, host, t="round_end", index=rnd["index"], qualified=qualified, results=results)
    lobby.advance(host.room.code)


def test_full_show_ends_with_a_winner_and_saves_stats(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    first = host.last("round")
    race = first["level"]
    # Round 1: host and a qualify, b is out.
    play_round(lobby, host, [host.id, a.id], {
        host.id: {"time": 40.5, "place": 1}, a.id: {"time": 44.0, "place": 2}, b.id: {"time": 60, "place": None},
    })
    result = b.last("round_result")
    assert result["results"][b.id]["qualified"] is False and result["done"] is False
    final = b.last("round")  # b still gets the next round, to watch
    assert final["index"] == 1 and {r["id"] for r in final["roster"]} == {host.id, a.id}
    # Final: a wins.
    play_round(lobby, host, [a.id], {host.id: {"time": 20.0, "place": 2}, a.id: {"time": 25.0, "place": 1}})
    assert host.last("round_result")["done"] is True
    lobby.advance(code)
    over = a.last("show_over")
    assert over["you"]["won"] is True and [w["id"] for w in over["winners"]] == [a.id]
    assert [s["id"] for s in over["standings"]][0] == a.id
    assert host.last("show_over")["you"]["won"] is False
    assert a.last("room")["phase"] == "lobby"

    saved = lobby.db.load_profile(a.player_id)
    assert saved["stats"]["wins"] == 1 and saved["stats"]["shows_played"] == 1
    assert saved["personal_best"]["levels"][race]["best_time"] == 44.0
    assert lobby.db.load_profile(b.player_id)["stats"]["shows_played"] == 1


def test_host_leaving_mid_round_hands_over_and_restarts(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    lobby.disconnect(host)
    rnd = a.last("round")
    assert rnd["host"] == a.id and rnd["index"] == 0
    assert host.id not in {r["id"] for r in rnd["roster"]}
    assert a.last("room")["host"] == a.id


def test_player_leaving_mid_round_is_dropped_by_host(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    lobby.disconnect(b)
    assert host.last("left") == {"t": "left", "id": b.id}


def test_everyone_else_leaving_ends_the_show(lobby, conn):
    code, host, (a,) = make_room(lobby, conn, people=2, rounds=1)
    say(lobby, host, t="start")
    lobby.disconnect(host)
    over = a.last("show_over")
    assert [w["id"] for w in over["winners"]] == [a.id]


def test_empty_room_is_removed(lobby, conn):
    code, host, (a,) = make_room(lobby, conn, people=2)
    lobby.disconnect(a)
    lobby.disconnect(host)
    assert code not in lobby.rooms


def test_late_joiner_watches_the_current_round(lobby, conn):
    code, host, (a,) = make_room(lobby, conn, people=2, rounds=1)
    say(lobby, host, t="start")
    late = conn()
    say(lobby, late, t="join", code=code, name="Late")
    assert late.last("round")["index"] == 0
    assert late.id not in {r["id"] for r in late.last("round")["roster"]}


def test_silent_players_are_dropped(lobby, conn):
    code, host, (a,) = make_room(lobby, conn, people=2)
    host.last_seen = a.last_seen = 100.0
    say(lobby, host, t="ping")  # host is still there
    host.last_seen = 200.0
    assert lobby.reap(now=230.0) == [a]  # a silent for 130 s
    assert [p["id"] for p in host.last("room")["players"]] == [host.id]


def test_joiners_get_a_free_colour(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn)  # Friend0 and Friend1 both asked for yellow
    colours = [p["color"] for p in host.last("room")["players"]]
    assert len(set(colours)) == 3
    assert b.last("joined")["color"] == b.color != "#ffd23f"
    assert "different one" in b.last("notice")["message"]


def test_players_who_left_are_marked_in_standings(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    play_round(lobby, host, [host.id, a.id, b.id][:2], {})
    lobby.disconnect(b)
    play_round(lobby, host, [a.id], {})
    lobby.advance(code)
    standings = {s["id"]: s for s in a.last("show_over")["standings"]}
    assert standings[b.id]["left"] is True and standings[a.id]["won"] is True


def test_host_game_worker_attaches_and_runs_the_round(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    worker = conn()
    say(lobby, worker, t="attach", id=host.id, secret="wrong")
    assert worker.last("error") and host.sim is None
    say(lobby, worker, t="attach", id=host.id, secret=host.secret)
    assert worker.last("attached") and host.sim is worker
    say(lobby, host, t="start")
    # Reports go straight to the worker, with their timestamp.
    say(lobby, a, t="state", at=12.5, s=row(1, 2), ev=[])
    assert worker.last("state")["at"] == 12.5 and "state" not in host.kinds()
    # The worker's snapshots reach everyone, the host's page included.
    say(lobby, worker, t="snap", i=0, b=[])
    assert host.last("snap") and a.last("snap") and b.last("snap")
    # Its round result counts as the host's.
    say(lobby, worker, t="round_end", index=0, qualified=[host.id, a.id], results={})
    assert a.last("round_result")["qualified"] == [host.id, a.id]
    # Players leaving are reported to the worker; the worker going away detaches it.
    lobby.advance(code)
    lobby.disconnect(b)
    lobby.disconnect(worker)
    assert host.sim is None and host.room is not None


def test_dropped_player_can_rejoin_the_round(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    lobby.drop(a)                       # Wi-Fi blip: socket gone
    assert a.room is not None and "left" not in host.kinds()
    back = conn()
    say(lobby, back, t="resume", id=a.id, secret=a.secret)
    assert back.last("joined")["you"] == a.id and back.last("joined")["resumed"] is True
    assert back.last("round")["index"] == 0
    assert any(p["id"] == a.id for p in host.last("room")["players"])
    # Their reports reach the host again.
    say(lobby, back, t="state", at=1.0, s=row(1, 2), ev=[])
    assert host.last("state")["id"] == a.id


def test_wrong_secret_cannot_take_a_place(lobby, conn):
    code, host, (a,) = make_room(lobby, conn, people=2)
    lobby.drop(a)
    thief = conn()
    say(lobby, thief, t="resume", id=a.id, secret="nope")
    assert "can't rejoin" in thief.last("error")["message"]


def test_dropped_player_is_removed_after_the_grace_period(lobby, conn):
    from game.multiplayer import RESUME_GRACE
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    lobby.drop(a)
    assert lobby.reap(now=a.dropped_at + 1) == []
    assert lobby.reap(now=a.dropped_at + RESUME_GRACE + 1) == [a]
    assert host.last("left") == {"t": "left", "id": a.id}


def test_host_drop_hands_over_after_a_short_wait(lobby, conn):
    from game.multiplayer import HOST_RESUME_GRACE
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    lobby.drop(host)
    lobby.reap(now=host.dropped_at + HOST_RESUME_GRACE + 1)
    assert a.last("round")["host"] == a.id


def test_snapshots_are_relayed_without_decoding(lobby, conn):
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    lobby.handle(host, '{"t":"snap","i":0,"b":[]}')
    assert a.last("snap") == {"t": "snap", "i": 0, "b": []}


def test_impossible_moves_are_dropped(lobby, conn, monkeypatch):
    clock = [100.0]
    monkeypatch.setattr("game.multiplayer.time.monotonic", lambda: clock[0])
    code, host, (a, b) = make_room(lobby, conn, rounds=2)
    say(lobby, host, t="start")
    level = __import__("game.levels", fromlist=["LEVELS"]).LEVELS[host.last("round")["level"]]
    sx, sy = level["spawn"]["x"] + 20, level["spawn"]["y"] + 20

    def report(x, y, ev=()):
        before = len([m for m in host.sent if m["t"] == "state"])
        say(lobby, a, t="state", s=row(x, y), ev=list(ev))
        return len([m for m in host.sent if m["t"] == "state"]) > before

    assert report(sx, sy)
    clock[0] += 0.05
    assert report(sx, sy - 11), "running pace is fine"
    clock[0] += 0.05
    assert not report(sx, level["finish_y"] - 10), "teleporting to the finish is not"
    clock[0] += 0.05
    assert not report(sx, level["finish_y"] - 10, ev=[{"type": "respawn"}]), "nor is a fake respawn there"
    clock[0] += 0.05
    assert report(sx, sy - 22), "the player carries on from where they really were"
    assert not report(sx, sy - 22 - 5000)


def test_looks_come_from_the_saved_profile_and_emotes_are_checked(lobby, conn):
    host = conn()
    lobby.db.update_profile(host.player_id, lambda p: (p["progress"].update(xp=10_000),
                                                       p["equipped"].update(hat="top_hat")))
    say(lobby, host, t="create", name="Host", color="#5b8cff", look={"hat": "cowboy"})
    assert host.last("room")["players"][0]["look"]["hat"] == "top_hat"
    say(lobby, host, t="emote", id="gg")       # level 18: unlocked at this XP
    assert host.last("emote") == {"t": "emote", "from": host.id, "id": "gg"}
    n = len(host.sent)
    say(lobby, host, t="emote", id="cheer")    # too soon after the last one
    assert len(host.sent) == n
    guest = conn()
    say(lobby, guest, t="join", code=host.last("joined")["code"], name="G", color="#ffd23f")
    guest.last_emote = 0
    say(lobby, guest, t="emote", id="gg")      # not unlocked for a new player
    assert not [m for m in guest.sent if m["t"] == "emote"]
