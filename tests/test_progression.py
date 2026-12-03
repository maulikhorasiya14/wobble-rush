"""XP, levels, cosmetics, emotes and challenges."""
import copy
import datetime as dt

import pytest

from game import progression as pg
from game import storage
from game.levels import LEVELS

NOW = dt.datetime(2026, 12, 1, 15, 0, tzinfo=dt.timezone.utc)


def fresh():
    return copy.deepcopy(storage.DEFAULT_PROFILE)


def test_level_curve():
    assert pg.level_info(0) == {"level": 1, "into": 0, "need": 100, "xp": 0}
    assert pg.level_info(100)["level"] == 2
    assert pg.level_info(100 + 125)["level"] == 3
    top = pg.level_info(10 ** 9)
    assert top["level"] == pg.MAX_LEVEL and top["need"] == 0


def test_catalog_is_consistent():
    ids = [c["id"] for c in pg.COSMETICS]
    assert len(ids) == len(set(ids))
    kinds = {c["kind"] for c in pg.COSMETICS}
    assert kinds == {"hat", "pattern", "tip", "accessory", "pose", "emote"}
    for c in pg.COSMETICS:
        assert c["unlock"] == {} or 1 < c["unlock"].get("level", 2) <= pg.MAX_LEVEL or c["unlock"] == {"challenge": True}
    # Every kind has something to unlock by levelling and something from challenges.
    for kind in kinds - {"emote", "pose"}:
        assert any(c["kind"] == kind and "level" in c["unlock"] for c in pg.COSMETICS)
    assert len(pg.CHALLENGE_ITEMS) >= pg.PER_PERIOD


def test_owned_and_equip():
    p = fresh()
    assert "wave" in pg.owned(p) and "top_hat" not in pg.owned(p)
    with pytest.raises(ValueError):
        pg.equip(p, "hat", "top_hat")      # level 6
    with pytest.raises(ValueError):
        pg.equip(p, "hat", "glasses")      # an accessory, not a hat
    p["progress"]["xp"] = 10_000
    pg.equip(p, "hat", "top_hat")
    assert p["equipped"]["hat"] == "top_hat" and pg.look(p)["hat"] == "top_hat"
    pg.equip(p, "hat", None)
    assert p["equipped"]["hat"] is None
    # A worn item the player doesn't own (edited save) isn't shown to others.
    p["equipped"]["hat"] = "cowboy"
    assert pg.look(p)["hat"] is None


def test_emote_slots():
    p = fresh()
    pg.set_emotes(p, ["cheer", None, "wave", "laugh"])
    with pytest.raises(ValueError):
        pg.set_emotes(p, ["cheer", "cheer", None, None])
    with pytest.raises(ValueError):
        pg.set_emotes(p, ["gg", None, None, None])
    with pytest.raises(ValueError):
        pg.set_emotes(p, ["wave"])


def test_round_xp():
    plan = [{"level": "spin_sprint", "qualify": 8}, {"level": "tile_panic", "qualify": 4}, {"level": "spin_arena", "qualify": 1}]
    won_race = dict(pg.round_xp(0, {"level": "spin_sprint", "qualified": True, "time": 70, "place": 1}, plan))
    assert won_race == {"Round played": 15, "Qualified": 40, "Finished #1": 40}
    lost = dict(pg.round_xp(1, {"level": "tile_panic", "qualified": False, "time": 30, "place": None}, plan))
    assert lost == {"Round played": 15, "Survival time": 10}
    crown = dict(pg.round_xp(2, {"level": "spin_arena", "qualified": True, "time": 60, "place": 1}, plan))
    assert crown["Crown!"] == 200


def test_challenges_are_dealt_once_per_period_and_pay_out():
    p = fresh()
    pg.refresh_challenges(p, "player1", NOW)
    daily = [it["id"] for it in p["challenges"]["daily"]["items"]]
    assert len(daily) == pg.PER_PERIOD == len(set(daily))
    pg.refresh_challenges(p, "player1", NOW + dt.timedelta(hours=3))
    assert [it["id"] for it in p["challenges"]["daily"]["items"]] == daily, "same all day"
    weekly = p["challenges"]["weekly"]["items"]
    assert all(it["item"] in pg.CHALLENGE_ITEMS for it in weekly)
    # Force a known daily challenge and complete it.
    p["challenges"]["daily"]["items"][0] = {"id": "d_play_rounds", "progress": 4, "goal": 5, "done": False, "item": None}
    plan = [{"level": "spin_sprint", "qualify": 8}, {"level": "spin_arena", "qualify": 1}]
    res = {"level": "spin_sprint", "qualified": False, "time": 80, "place": None}
    s = pg.award_round(p, "player1", 0, res, plan, NOW)
    assert s["challenges"] and s["challenges"][0]["xp"] == 50
    assert s["xp"] == 15 + 50 and p["progress"]["xp"] == 65
    # Completed challenges don't pay twice.
    s2 = pg.award_round(p, "player1", 0, res, plan, NOW)
    assert not s2["challenges"]
    # Next day: new challenges.
    pg.refresh_challenges(p, "player1", NOW + dt.timedelta(days=1))
    assert p["challenges"]["daily"]["key"] == "2026-12-02"


def test_weekly_challenge_unlocks_its_cosmetic():
    p = fresh()
    pg.refresh_challenges(p, "p2", NOW)
    it = p["challenges"]["weekly"]["items"][0]
    p["challenges"]["weekly"]["items"][0] = {**it, "id": "w_win", "goal": 1, "progress": 0}
    s = pg.award_show(p, "p2", [{"level": "spin_arena", "qualified": True, "time": 50, "place": 1}],
                      [{"level": "spin_arena", "qualify": 1}], True, NOW)
    assert it["item"] in p["inventory"] and it["item"] in pg.owned(p)
    assert any(u["id"] == it["item"] for u in s["unlocks"])
    lines = dict(s["lines"])
    assert lines["First crown today"] == 100
    s3 = pg.award_show(p, "p2", [{"level": "spin_arena", "qualified": True, "time": 50, "place": 1}],
                       [{"level": "spin_arena", "qualify": 1}], True, NOW)
    assert "First crown today" not in dict(s3["lines"])


def test_level_up_lists_unlocks():
    p = fresh()
    p["progress"]["xp"] = 95
    plan = [{"level": "spin_sprint", "qualify": 8}, {"level": "spin_arena", "qualify": 1}]
    s = pg.award_round(p, "x", 0, {"level": "spin_sprint", "qualified": True, "time": 60, "place": 2}, plan, NOW)
    assert s["level_up"] and s["after"]["level"] == 2
    assert {"party_hat", "star_tip"} <= {u["id"] for u in s["unlocks"]}


def test_every_level_has_a_category_for_challenges():
    for lid in LEVELS:
        if lid == "practice":
            continue
        assert pg._counts(0, {"level": lid, "qualified": True, "time": 10, "place": 1}, [{"level": lid}, {"level": lid}])


def test_profile_endpoints(client):
    p = client.get("/api/profile").get_json()
    assert p["level"]["level"] == 1 and "wave" in p["owned"]
    assert len(p["board"]["daily"]) == 3 and p["board"]["resets_in"]["daily"] > 0
    assert client.post("/api/equip", json={"slot": "hat", "item": "halo"}).status_code == 400
    assert client.post("/api/equip", json={"slot": "pose", "item": "wave_pose"}).status_code == 200
    assert client.post("/api/emotes", json={"emotes": ["laugh", "wave", None, "cheer"]}).get_json()["emotes"][0] == "laugh"
    data = client.get("/api/levels").get_json()
    assert len(data["cosmetics"]["items"]) == len(pg.COSMETICS)


def test_verified_rounds_earn_xp_and_unverified_dont(client, clock):
    from .conftest import play_round
    from .test_routes import race_time
    show = client.post("/api/show", json={"rounds": 3}).get_json()
    lvl = show["rounds"][0]["level"]
    res = play_round(client, clock, show, 0, race_time(lvl), True, place=2).get_json()
    assert res["xp"]["xp"] >= 15 + 40 and res["profile"]["progress"]["xp"] == res["xp"]["xp"]
    show2 = client.post("/api/show", json={"rounds": 3}).get_json()
    bad = play_round(client, clock, show2, 0, 2.0, True, place=1).get_json()
    assert "xp" not in bad and bad["profile"]["progress"]["xp"] == res["xp"]["xp"]
