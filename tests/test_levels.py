"""Sanity checks on level data so every course is actually playable."""
import random

import pytest

from game.levels import (
    LEVELS,
    PHYSICS,
    PLAYER_COUNT,
    POOL,
    ROUND_OPTIONS,
    SHOW,
    dive_jump_distance,
    jump_distance,
    make_show,
)


def on_floor(level, x, y):
    return any(f["x"] <= x <= f["x"] + f["w"] and f["y"] <= y <= f["y"] + f["h"]
               for f in level.get("floors", []))


def race_levels():
    return [lvl for lvl in LEVELS.values() if lvl["type"] == "race"]


def test_show_levels_exist():
    for rnd in SHOW:
        assert rnd["level"] in LEVELS
    assert SHOW[-1]["qualify"] == 1
    counts = [r["qualify"] for r in SHOW]
    assert counts == sorted(counts, reverse=True)


@pytest.mark.parametrize("level", race_levels(), ids=lambda lvl: lvl["id"])
def test_race_spawn_checkpoints_and_finish_on_floor(level):
    s = level["spawn"]
    for x in (s["x"], s["x"] + s["w"]):
        for y in (s["y"], s["y"] + s["h"]):
            assert on_floor(level, x, y), "spawn area must be on the floor"
    for cp in level["checkpoints"]:
        assert cp["spawn_y"] < cp["y"], "respawn point must be past the checkpoint line"
        for dx in (-cp["spread"], 0, cp["spread"]):
            assert on_floor(level, cp["x"] + dx, cp["spawn_y"])
    assert on_floor(level, level["bounds"]["w"] / 2, level["finish_y"] + 20)


def pad_reach(p):
    """How far a bounce pad throws you."""
    return p["speed"] * 2 * p["vz"] / PHYSICS["gravity"]


def standable(level):
    """Everything you can stand on: fixed floors plus the full sweep of lifts and turntables."""
    return list(level["floors"]) + [
        {"x": m["x"] - m["amp"] - m["w"] / 2, "y": m["y"], "w": m["w"] + 2 * m["amp"], "h": m["h"]}
        for m in level.get("movers", [])
    ] + [
        {"x": d["x"] - d["r"], "y": d["y"] - d["r"], "w": 2 * d["r"], "h": 2 * d["r"]}
        for d in level.get("discs", [])
    ] + [
        {"x": t["x"], "y": t["y"], "w": t["w"], "h": t["h"]} for t in level.get("tilts", [])
    ] + [
        {"x": r["x"], "y": r["y"], "w": r["w"], "h": r["h"]} for r in level.get("ramps", [])
    ] + [
        {"x": e["x"], "y": e["y"], "w": e["w"], "h": e["h"]} for e in level.get("elevators", [])
    ] + [
        # Switch bridges slide out whenever someone steps on their button.
        {"x": b["x"], "y": b["y"], "w": b["w"], "h": b["h"]} for b in level.get("bridges", [])
    ] + [
        # Disappearing platforms come back every few seconds.
        {"x": p["x"], "y": p["y"], "w": p["w"], "h": p["h"]} for p in level.get("blinks", [])
    ] + ghost_tiles(level)


def ghost_tiles(level):
    """Every tile of the trust/crumble grids (the real path is picked each round, so
    the test checks that the grid as a whole connects; the game guarantees a path)."""
    out = []
    for g in level.get("ghosts", []):
        cw, rh = g["w"] / g["cols"], g["h"] / g["rows"]
        for r in range(g["rows"]):
            for c in range(g["cols"]):
                out.append({"x": g["x"] + c * cw + g["gap"] / 2, "y": g["y"] + r * rh + g["gap"] / 2,
                            "w": cw - g["gap"], "h": rh - g["gap"]})
    return out


def can_reach(level, lower, upper):
    """Can you get from floor ``lower`` onto ``upper`` (further toward the finish)?"""
    if upper["y"] >= lower["y"]:
        return False
    overlap = min(lower["x"] + lower["w"], upper["x"] + upper["w"]) - max(lower["x"], upper["x"])
    if overlap <= 2 * PHYSICS["radius"]:
        return False
    gap = lower["y"] - (upper["y"] + upper["h"])
    if gap <= 0:
        return True  # touching: walk across
    # A bounce pad at the far edge of the lower floor that lands you on the upper one.
    for p in level.get("pads", []):
        if lower["y"] <= p["y"] <= lower["y"] + 60 and upper["x"] <= p["x"] and p["x"] + p["w"] <= upper["x"] + upper["w"]:
            landing = p["y"] + p["h"] / 2 - pad_reach(p)
            if upper["y"] + 20 < landing < upper["y"] + upper["h"] - 20:
                return True
    jump = jump_distance() + PHYSICS["radius"]
    dive = dive_jump_distance() + PHYSICS["radius"]
    limit = (dive if level["id"] == "practice" else jump) * 0.8
    # Low gravity: jumps carry about 1 / 0.38 as far (world.js lowGrav).
    if any(z["type"] == "lowgrav" and z["y"] <= upper["y"] + upper["h"] and lower["y"] <= z["y"] + z["h"]
           for z in level.get("zones", [])):
        limit /= 0.42
    return gap < limit


def geyser_lift(level, upper):
    """How high a geyser right at the foot of ``upper`` can throw you (0 if none)."""
    best = 0
    for z in level.get("zones", []):
        if z["type"] == "geyser" and abs((z["y"]) - (upper["y"] + upper["h"])) <= 2 and \
                z["x"] < upper["x"] + upper["w"] and upper["x"] < z["x"] + z["w"]:
            best = max(best, z.get("power", 560) ** 2 / (2 * PHYSICS["gravity"]))
    return best


@pytest.mark.parametrize("level", race_levels(), ids=lambda lvl: lvl["id"])
def test_race_course_can_be_completed(level):
    """There's a route from the start to the finish, and no platform is a dead end."""
    spans = standable(level)
    n = len(spans)
    edges = {i: [j for j in range(n) if i != j and can_reach(level, spans[i], spans[j])] for i in range(n)}

    def inside(f, x, y):
        return f["x"] <= x <= f["x"] + f["w"] and f["y"] <= y <= f["y"] + f["h"]

    s = level["spawn"]
    start = next(i for i, f in enumerate(spans) if inside(f, s["x"] + s["w"] / 2, s["y"] + s["h"] / 2))
    goal = next(i for i, f in enumerate(spans) if inside(f, level["bounds"]["w"] / 2, level["finish_y"] + 20))
    seen, todo = {start}, [start]
    while todo:
        for j in edges[todo.pop()]:
            if j not in seen:
                seen.add(j)
                todo.append(j)
    assert goal in seen, "the finish can't be reached from the start"
    assert len(seen) == n, f"unreachable platforms: {[spans[i] for i in range(n) if i not in seen]}"
    # From every platform you can still get to the finish.
    back = {goal}
    changed = True
    while changed:
        changed = False
        for i in range(n):
            if i not in back and any(j in back for j in edges[i]):
                back.add(i)
                changed = True
    assert len(back) == n, f"dead-end platforms: {[spans[i] for i in range(n) if i not in back]}"


@pytest.mark.parametrize("level", race_levels(), ids=lambda lvl: lvl["id"])
def test_race_courses_are_long_and_varied(level):
    """4-5 long subsections, each a different kind of challenge from the one before,
    leaning on the race's signature mechanic; long enough that the finish starts hidden."""
    if level["id"] == "practice":
        return
    assert level["spawn"]["y"] - level["finish_y"] > 5000
    inner = level["sections"][1:-1]
    cats = level["section_cats"][1:-1]
    assert len(inner) == 4, inner
    assert len(inner) == len(set(inner)), "no subsection should repeat within a race"
    assert all(a != b for a, b in zip(cats, cats[1:])), f"two {cats} subsections in a row"
    assert len(set(cats)) >= 3, "at least three kinds of challenge per race"
    assert len(level["checkpoints"]) >= 5
    gaps = sorted(a["y"] - b["y"] for a, b in zip(level["checkpoints"], level["checkpoints"][1:]))
    assert gaps[-1] < 2000, "no stretch longer than 2000 px without a checkpoint"


def test_every_round_in_the_pool_exists():
    for ids in POOL.values():
        for level_id in ids:
            assert level_id in LEVELS
    assert len(POOL["race"]) >= 9 and len(POOL["survival"]) >= 3 and len(POOL["final"]) >= 3
    # Openers are races; finals are last-one-standing rounds.
    assert all(LEVELS[i]["type"] == "race" for i in POOL["opener"])
    # Finals are last-one-standing arenas or tile floors, or a race where only the winner goes through.
    assert all(LEVELS[i]["type"] in ("arena", "tiles", "race") for i in POOL["final"])


@pytest.mark.parametrize("rounds", ROUND_OPTIONS)
def test_make_show_structure(rounds):
    rng = random.Random(rounds)
    for _ in range(50):
        plan = make_show(rounds, rng)
        levels = [r["level"] for r in plan]
        assert len(plan) == rounds
        assert levels[0] in POOL["opener"]
        assert all(lvl in POOL["middle"] for lvl in levels[1:-1])
        assert levels[-1] in POOL["final"] and plan[-1]["qualify"] == 1
        assert sum(lvl in POOL["survival"] for lvl in levels) <= (2 if rounds >= 5 else 1)
        assert len(set(levels)) == len(levels), "no repeated rounds"
        counts = [PLAYER_COUNT] + [r["qualify"] for r in plan]
        assert counts == sorted(counts, reverse=True) and len(set(counts)) == len(counts)


def test_tutorial_has_a_dive_gap_and_tips():
    practice = LEVELS["practice"]
    floors = sorted(practice["floors"], key=lambda f: -f["y"])
    gaps = [a["y"] - (b["y"] + b["h"]) for a, b in zip(floors, floors[1:])]
    assert max(gaps) > jump_distance(), "tutorial should teach jump + dive"
    assert len(practice["tips"]) >= 5


def test_races_each_have_their_own_character():
    """Every subsection is built around real obstacles, no obstacle family turns up
    in more than two races, and within a race no two subsections are the same mix."""
    from collections import defaultdict

    from game.courses import section_families
    races = [lvl for lvl in race_levels() if lvl["id"] != "practice"]
    used = defaultdict(set)
    for lvl in races:
        fams = section_families(lvl)[1:-1]
        assert all(fams), (lvl["id"], "a subsection with nothing to play with")
        assert len({frozenset(f) for f in fams}) == len(fams), (lvl["id"], fams)
        for f in fams:
            for name in f:
                used[name].add(lvl["id"])
    too_many = {name: sorted(ids) for name, ids in used.items() if len(ids) > 2}
    assert not too_many, too_many
    kits = [frozenset(lvl["section_kinds"]) for lvl in races]
    assert len(set(kits)) == len(kits)


def test_every_level_has_a_world():
    """Each level is set in one of the themed worlds, and the races cover all of them."""
    from game.courses import ENVS
    for lvl in LEVELS.values():
        assert lvl["theme"].get("env") in ENVS, lvl["id"]
    races = [lvl for lvl in race_levels() if lvl["id"] != "practice"]
    assert {lvl["theme"]["env"] for lvl in races} == set(ENVS)
    from collections import Counter
    assert max(Counter(lvl["theme"]["env"] for lvl in races).values()) <= 3


def test_new_obstacles_are_used():
    races = [lvl for lvl in race_levels() if lvl["id"] != "practice"]
    for kind in ("hammers", "blinks", "bouncers", "bridges", "switches", "elevators"):
        assert sum(bool(lvl.get(kind)) for lvl in races) >= 2, kind
    for ztype in ("laser", "geyser", "mud", "boost", "lowgrav", "ice", "wind", "conveyor", "stomper"):
        want = 1 if ztype in ("ice", "conveyor") else 2
        assert sum(any(z["type"] == ztype for z in lvl.get("zones", [])) for lvl in races) >= want, ztype
    assert sum(any(f.get("glass") for f in lvl["floors"]) for lvl in races) >= 1


@pytest.mark.parametrize("level", race_levels(), ids=lambda lvl: lvl["id"])
def test_vanishing_platforms_always_leave_a_way_across(level):
    """In every row of disappearing platforms, at least one is there at any moment."""
    rows = {}
    for p in level.get("blinks", []):
        rows.setdefault(p["y"], []).append(p)
    for row in rows.values():
        if len(row) < 2:
            continue   # a lone blinking hop: you wait for it
        for step in range(300):
            t = step * 0.01 * row[0]["period"]
            on = [((t + p["phase"]) % p["period"]) < p["period"] * p["duty"] for p in row]
            assert any(on), (level["id"], t)


def test_waypoints_ordered_toward_finish():
    for level in race_levels():
        ys = [w["y"] for w in level["waypoints"]]
        assert ys == sorted(ys, reverse=True)


def test_arena_and_tiles_config():
    assert LEVELS["spin_arena"]["arena"]["min_r"] < LEVELS["spin_arena"]["arena"]["r"]
    t = LEVELS["tile_panic"]["tiles"]
    assert t["size"] <= t["pitch"]
    assert t["cols"] * t["pitch"] <= LEVELS["tile_panic"]["bounds"]["w"]


def test_finals_are_varied():
    rng = random.Random(3)
    finals = {make_show(3, rng)[-1]["level"] for _ in range(200)}
    assert finals == set(POOL["final"])


# ---------------------------------------------------------------- party rounds

PARTY_TYPES = ("hunt", "team", "logic")


def test_party_pool_holds_every_party_round():
    from game.levels import SLOTS
    party = {lid for lid in SLOTS if LEVELS[lid]["type"] in PARTY_TYPES}
    assert set(POOL["party"]) == party
    assert {LEVELS[i]["type"] for i in party} == set(PARTY_TYPES), "a round of every party kind"
    for lid in party:
        assert LEVELS[lid]["category"] == LEVELS[lid]["type"]
        assert lid not in POOL["opener"] and lid not in POOL["final"], "party rounds are middle rounds"
        assert LEVELS[lid]["time_limit"] > 0


def in_rect(r, x, y):
    return r["x"] <= x <= r["x"] + r["w"] and r["y"] <= y <= r["y"] + r["h"]


def tile_area(level):
    t = level["tiles"]
    return {"x": t["x"], "y": t["y"], "w": t["cols"] * t["pitch"], "h": t["rows"] * t["pitch"]}


@pytest.mark.parametrize("level", [lvl for lvl in LEVELS.values() if lvl["type"] == "team"], ids=lambda lvl: lvl["id"])
def test_team_rounds_have_colours_and_spawns_on_the_floor(level):
    from game.levels import TEAM_COLORS
    spawns = level["team_spawns"]
    teams = level.get("teams") or 4  # paint rounds use 2-4 teams depending on the players left
    assert len(spawns) >= teams
    assert len(level["team_colors"]) >= teams and len(level["team_names"]) >= teams
    assert len(set(level["team_colors"])) == len(level["team_colors"])
    assert set(level["team_colors"]) <= set(TEAM_COLORS)
    for s in spawns[:teams]:
        corners = [(s["x"], s["y"]), (s["x"] + s["w"], s["y"]), (s["x"], s["y"] + s["h"]), (s["x"] + s["w"], s["y"] + s["h"])]
        for x, y in corners:
            if "tiles" in level:
                assert in_rect(tile_area(level), x, y), (level["id"], s)
            else:
                assert on_floor(level, x, y), (level["id"], s)


def test_goal_rush_pitch():
    lvl = LEVELS["goal_rush"]
    b = lvl["ball"]
    field = lvl["floors"][0]
    assert in_rect(field, b["x"], b["y"]), "the ball starts on the pitch"
    left, right = b["goal_x"]
    assert left < b["x"] < right, "the ball starts between the goals"
    assert left == field["x"] and right == field["x"] + field["w"], "goals sit on the pitch ends"
    lo, hi = b["mouth"]
    assert field["y"] < lo < hi < field["y"] + field["h"]
    assert hi - lo > 2 * b["r"], "the ball fits through the goal mouth"
    # Each team starts in its own half.
    mid = (left + right) / 2
    s0, s1 = lvl["team_spawns"]
    assert s0["x"] + s0["w"] <= mid <= s1["x"]


def test_star_scramble_config():
    lvl = LEVELS["star_scramble"]
    s = lvl["stars"]
    assert 0 < s["start"] <= s["max"], "the arena starts with stars, but no more than the cap"
    assert s["every"] > 0 and 0 <= s["gold"] <= 0.5
    assert all(0 < i < len(lvl["floors"]) for i in s["islands"]), "islands are real floors (0 is the plaza)"
    # Enough stars come up in the time limit for the qualifiers to reach the target.
    total = s["start"] + lvl["time_limit"] / s["every"]
    assert total >= PLAYER_COUNT * s["target"]


def test_color_recall_config():
    lvl = LEVELS["color_recall"]
    r = lvl["recall"]
    assert len(r["colors"]) == len(r["names"]) == len(set(r["colors"]))
    assert r["show_min"] <= r["show"] and min(r["blank"], r["call"], r["drop"], r["back"]) > 0
    assert lvl["tiles"]["cols"] * lvl["tiles"]["rows"] >= 4 * len(r["colors"]), "each colour gets several tiles"


def test_tidal_run_and_crown_summit():
    tide = LEVELS["tidal_run"]["flood"]
    assert tide["delay"] > 0 and tide["speed"] > 0
    # A runner at full speed outpaces the tide comfortably; only stragglers get caught.
    assert PHYSICS["max_speed"] > 2 * tide["speed"]
    crown = LEVELS["crown_summit"]
    assert crown["type"] == "race" and crown.get("crown_finish") is True
    assert crown["id"] in POOL["final"] and crown["id"] not in POOL["race"]


def test_make_show_mixes_in_party_rounds():
    rng = random.Random(7)
    seen = set()
    for rounds in ROUND_OPTIONS:
        cap = 2 if rounds >= 5 else 1
        for _ in range(200):
            plan = make_show(rounds, rng)
            party = [r for r in plan if r["level"] in POOL["party"]]
            assert len(party) <= cap
            seen.update(r["level"] for r in party)
    assert seen == set(POOL["party"]), "every party round comes up"


@pytest.mark.parametrize("players", [4, 5, 6, 7, 9, 20])
def test_team_rounds_only_with_enough_players(players):
    from game.levels import TEAM_MIN_PLAYERS
    rng = random.Random(players)
    for rounds in (3, 4, 5):
        if players < rounds + 1:
            continue
        for _ in range(200):
            plan = make_show(rounds, rng, players=players)
            entering = players
            for r in plan:
                if LEVELS[r["level"]]["type"] == "team":
                    assert entering >= TEAM_MIN_PLAYERS, (players, plan)
                entering = r["qualify"]



# ---------------------------------------------------------------- height

MAX_STEP = 14          # world.js STEP_UP: walk up without jumping
JUMP_UP = 60           # a standing jump lifts your feet this high
MANTLE = 30            # ...and you can pull yourself onto a ledge this far above them


def heights(level, span):
    """(height at the start-side edge, height at the far edge) of a floor or ramp."""
    for r in level.get("ramps", []):
        if (r["x"], r["y"], r["w"], r["h"]) == (span["x"], span["y"], span["w"], span["h"]):
            return r["z0"], r["z1"]
    for e in level.get("elevators", []):   # an elevator meets both its bottom and its top
        if (e["x"], e["y"], e["w"], e["h"]) == (span["x"], span["y"], span["w"], span["h"]):
            return min(e["z0"], e["z1"]), max(e["z0"], e["z1"])
    for f in level.get("floors", []):
        if (f["x"], f["y"], f["w"], f["h"]) == (span["x"], span["y"], span["w"], span["h"]):
            return f.get("z", 0), f.get("z", 0)
    return 0, 0


@pytest.mark.parametrize("level", [lvl for lvl in race_levels() if lvl.get("ramps") or any(f.get("z") for f in lvl["floors"])],
                         ids=lambda lvl: lvl["id"])
def test_heights_are_climbable(level):
    """Every rise on the way to the finish is a step, a jump or a jump and a pull-up."""
    spans = standable(level)
    for a in spans:
        for b in spans:
            if a is b or not can_reach(level, a, b):
                continue
            _, top_a = heights(level, a)
            start_b, _ = heights(level, b)
            rise = start_b - top_a
            gap = a["y"] - (b["y"] + b["h"])
            limit = MAX_STEP if gap <= 0 and rise <= MAX_STEP else JUMP_UP + MANTLE
            if gap > 0:
                limit = JUMP_UP   # across a gap you need to land on it, not climb its side
            limit = max(limit, geyser_lift(level, b) - MAX_STEP)   # a geyser at its foot throws you up
            assert rise <= limit, (level["id"], a, b, rise)


def test_ramps_are_walkable_and_stairs_are_steps():
    from game.courses import STAIRWAY_SCRAMBLE
    for r in STAIRWAY_SCRAMBLE["ramps"]:
        assert abs(r["z1"] - r["z0"]) / r["h"] <= 0.6, "no ramp steeper than about 30 degrees"
    zs = sorted({f.get("z", 0) for f in STAIRWAY_SCRAMBLE["floors"]})
    assert max(zs) >= 120 and 0 in zs
