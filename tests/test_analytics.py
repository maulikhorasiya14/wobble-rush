"""Anonymous analytics: what's stored, the dashboard numbers, and access."""
import json

from game.analytics import Analytics

DAY = 86400.0


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def test_only_whitelisted_fields_and_no_player_ids(db):
    a = Analytics(db, salt="pepper")
    a.record("player-1", "s1", [
        {"kind": "error", "data": {"message": "boom", "ip": "1.2.3.4", "stack": "x" * 999}},
        {"kind": "made_up", "data": {}},
        "junk",
    ])
    rows = db.query("SELECT player, kind, data FROM events")
    assert len(rows) == 1
    player, kind, data = rows[0]
    assert player != "player-1" and len(player) == 16, "players are stored as salted hashes"
    d = json.loads(data)
    assert "ip" not in d and len(d["stack"]) == 300


def test_recording_never_raises():
    class Broken:
        def query(self, *a):
            raise RuntimeError

        def add_events(self, *a):
            raise RuntimeError
    assert Analytics(Broken(), salt="s").record("p", "s", [{"kind": "perf", "data": {}}]) == 0


def test_dashboard_numbers(db):
    clock = Clock(1_765_000_000.0)
    a = Analytics(db, salt="s", clock=clock)
    # Day 1: two new players; one plays and quits a round.
    a.record("p1", "s1", [{"kind": "session_start", "data": {}}, {"kind": "round_start", "data": {"level": "spin_sprint"}},
                          {"kind": "round_end", "data": {"level": "spin_sprint", "outcome": "eliminated"}},
                          {"kind": "session_end", "data": {"seconds": 300}}])
    a.record("p2", "s2", [{"kind": "round_start", "data": {"level": "tile_panic"}}, {"kind": "round_quit", "data": {"level": "tile_panic"}}])
    # Day 2: p1 comes back, p3 is new.
    clock.t += DAY
    a.record("p1", "s3", [{"kind": "session_start", "data": {}}])
    a.record("p3", "s4", [{"kind": "session_start", "data": {}}])
    a.server_event("mp_match", {"found": True, "seconds": 4})
    a.server_event("mp_match", {"found": False})
    s = a.stats(days=3)
    assert [d["active"] for d in s["days"]][-2:] == [2, 2]
    assert s["days"][-1]["new"] == 1 and s["days"][-1]["returning"] == 1
    assert s["next_day_retention"] == {"players": 2, "came_back": 1, "rate": 0.5}
    assert s["rounds"]["started"] == 2 and s["rounds"]["quit"] == 1 and s["rounds"]["abandon_rate"] == 0.5
    assert s["most_quit"][0]["level"] == "tile_panic" and s["most_lost"][0]["level"] == "spin_sprint"
    assert s["matchmaking"]["success_rate"] == 0.5
    assert s["sessions"]["median_seconds"] == 300


def test_events_endpoint_and_admin_page(app, client):
    res = client.post("/api/events", json={"session": "abc", "events": [{"kind": "session_start", "data": {"device": "desktop"}}]})
    assert res.get_json()["kept"] == 1
    assert client.get("/admin/stats").status_code == 404, "no token configured: no dashboard"
    app.config["ADMIN_TOKEN"] = "sekret"
    assert client.get("/admin/stats?token=wrong").status_code == 404
    page = client.get("/admin/stats?token=sekret")
    assert page.status_code == 200 and b"players today" in page.data
    assert client.get("/admin/stats?token=sekret&format=json").get_json()["dau_today"] == 1
