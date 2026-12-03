"""Progression: XP, levels, cosmetics, emotes and daily/weekly challenges.

Everything here runs on the server, from rounds the server has checked
(game/anticheat.py, or the server-run multiplayer round), so XP, unlocks and
challenge rewards can't be granted by a modified browser.

Profile fields (see storage.DEFAULT_PROFILE):
    progress   {"xp": total XP ever earned}
    inventory  cosmetics won from challenges (level unlocks are implied by level)
    equipped   {"hat", "pattern", "tip", "accessory", "pose"} -> item id or None
    emotes     up to EMOTE_SLOTS emote ids for the quick emote keys
    challenges {"daily": {...}, "weekly": {...}} (see refresh_challenges)
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import random

from .levels import LEVELS

MAX_LEVEL = 50
EMOTE_SLOTS = 4
SLOTS = ("hat", "pattern", "tip", "accessory", "pose")

# ------------------------------------------------------------------ cosmetics
# unlock: {"level": n} at that level, {"challenge": True} from weekly challenges,
# {} owned from the start. ``icon`` is shown in menus (the 3D look is drawn in
# render3d.js, keyed by id).

def _item(id_, name, kind, icon, **unlock):
    return {"id": id_, "name": name, "kind": kind, "icon": icon, "unlock": unlock}


COSMETICS = [
    # Hats (sit on top of the head, behind the antenna)
    _item("party_hat", "Party Hat", "hat", "\U0001F973", level=2),
    _item("beanie", "Cosy Beanie", "hat", "\U0001F9E2", level=4),
    _item("top_hat", "Top Hat", "hat", "\U0001F3A9", level=6),
    _item("propeller", "Propeller Cap", "hat", "\U0001F681", level=8),
    _item("chef", "Chef's Toque", "hat", "\U0001F468‍\U0001F373", level=11),
    _item("viking", "Horned Helm", "hat", "\U0001FA96", level=14),
    _item("flower_crown", "Flower Crown", "hat", "\U0001F33C", level=17),
    _item("halo", "Halo", "hat", "\U0001F607", level=20),
    _item("cowboy", "Ranch Hat", "hat", "\U0001F920", challenge=True),
    _item("cone", "Traffic Cone", "hat", "\U0001F6A7", challenge=True),
    # Body patterns
    _item("stripes", "Stripes", "pattern", "☰", level=3),
    _item("spots", "Polka Dots", "pattern", "⬤", level=5),
    _item("stars", "Starry", "pattern", "★", level=9),
    _item("zigzag", "Zigzag", "pattern", "〰", level=12),
    _item("checker", "Checkers", "pattern", "♟", level=15),
    _item("galaxy", "Galaxy", "pattern", "\U0001F30C", level=19),
    _item("swirl", "Candy Swirl", "pattern", "\U0001F36D", challenge=True),
    # Antenna tips
    _item("star_tip", "Star Tip", "tip", "⭐", level=2),
    _item("heart_tip", "Heart Tip", "tip", "❤️", level=7),
    _item("flower_tip", "Flower Tip", "tip", "\U0001F33A", level=10),
    _item("bolt_tip", "Bolt Tip", "tip", "⚡", level=13),
    _item("gem_tip", "Gem Tip", "tip", "\U0001F48E", level=16),
    _item("moon_tip", "Moon Tip", "tip", "\U0001F319", challenge=True),
    # Accessories
    _item("glasses", "Round Glasses", "accessory", "\U0001F453", level=3),
    _item("bow_tie", "Bow Tie", "accessory", "\U0001F380", level=6),
    _item("scarf", "Scarf", "accessory", "\U0001F9E3", level=9),
    _item("headphones", "Headphones", "accessory", "\U0001F3A7", level=12),
    _item("cape", "Hero Cape", "accessory", "\U0001F9B8", level=18),
    _item("backpack", "Backpack", "accessory", "\U0001F392", level=22),
    _item("monocle", "Monocle", "accessory", "\U0001F9D0", challenge=True),
    # Victory poses (the podium and your crown moments)
    _item("wave_pose", "Big Wave", "pose", "\U0001F44B"),
    _item("spin_pose", "Twirl", "pose", "\U0001F300", level=5),
    _item("flex_pose", "Flex", "pose", "\U0001F4AA", level=10),
    _item("dance_pose", "Wiggle Dance", "pose", "\U0001F483", level=15),
    _item("flip_pose", "Backflip", "pose", "\U0001F938", level=25),
    _item("bow_pose", "Grand Bow", "pose", "\U0001F647", challenge=True),
    # Emotes
    _item("wave", "Wave", "emote", "\U0001F44B"),
    _item("cheer", "Cheer", "emote", "\U0001F389"),
    _item("laugh", "Laugh", "emote", "\U0001F602"),
    _item("cry", "Sob", "emote", "\U0001F62D", level=4),
    _item("heart", "Love", "emote", "\U0001F496", level=8),
    _item("angry", "Grr", "emote", "\U0001F624", level=11),
    _item("dizzy", "Dizzy", "emote", "\U0001F635‍\U0001F4AB", level=14),
    _item("gg", "GG", "emote", "\U0001F91D", level=18),
    _item("shrug", "Shrug", "emote", "\U0001F937", challenge=True),
]
BY_ID = {c["id"]: c for c in COSMETICS}
CHALLENGE_ITEMS = [c["id"] for c in COSMETICS if c["unlock"].get("challenge")]
DEFAULT_EMOTES = ["wave", "cheer", "laugh", None]
DEFAULT_EQUIPPED = {"hat": None, "pattern": None, "tip": None, "accessory": None, "pose": "wave_pose"}


def xp_to_next(level: int) -> int:
    """XP needed to go from ``level`` to ``level + 1``."""
    return 100 + 25 * (level - 1)


def level_info(xp: int) -> dict:
    level, left = 1, max(0, int(xp))
    while level < MAX_LEVEL and left >= xp_to_next(level):
        left -= xp_to_next(level)
        level += 1
    need = xp_to_next(level) if level < MAX_LEVEL else 0
    return {"level": level, "into": left if level < MAX_LEVEL else 0, "need": need, "xp": int(xp)}


def owned(profile: dict) -> set[str]:
    level = level_info(profile["progress"]["xp"])["level"]
    have = set(profile.get("inventory") or [])
    for c in COSMETICS:
        u = c["unlock"]
        if not u or ("level" in u and level >= u["level"]):
            have.add(c["id"])
    return have


def unlocked_between(old_level: int, new_level: int) -> list[dict]:
    return [c for c in COSMETICS if old_level < c["unlock"].get("level", 0) <= new_level]


def equip(profile: dict, slot: str, item: str | None) -> None:
    """Wear an item (or take it off with None). Raises ValueError if not allowed."""
    if slot not in SLOTS:
        raise ValueError("unknown slot")
    if item is not None:
        c = BY_ID.get(item)
        if c is None or c["kind"] != slot:
            raise ValueError("that doesn't go there")
        if item not in owned(profile):
            raise ValueError("not unlocked yet")
    if slot == "pose" and item is None:
        item = "wave_pose"
    profile["equipped"][slot] = item


def set_emotes(profile: dict, emotes) -> None:
    if not isinstance(emotes, list) or len(emotes) != EMOTE_SLOTS:
        raise ValueError(f"pick {EMOTE_SLOTS} emotes")
    have = owned(profile)
    clean = []
    for e in emotes:
        if e is None:
            clean.append(None)
            continue
        c = BY_ID.get(e)
        if c is None or c["kind"] != "emote" or e not in have:
            raise ValueError("not unlocked yet")
        if e in clean:
            raise ValueError("each emote once")
        clean.append(e)
    profile["emotes"] = clean


def random_look(rng: random.Random) -> dict:
    """A bot's outfit: a random mix of level-unlock items (challenge rewards stay special)."""
    def pick(kind, chance):
        pool = [c["id"] for c in COSMETICS if c["kind"] == kind and "level" in c["unlock"]]
        return rng.choice(pool) if pool and rng.random() < chance else None
    return {"hat": pick("hat", 0.45), "pattern": pick("pattern", 0.3), "tip": pick("tip", 0.35),
            "accessory": pick("accessory", 0.3), "pose": None}


def look(profile: dict) -> dict:
    """What other players see: only items this player really owns."""
    have = owned(profile)
    eq = profile.get("equipped") or {}
    return {slot: (eq.get(slot) if eq.get(slot) in have else None) for slot in SLOTS}


# ------------------------------------------------------------------ XP

def _category(level_id: str, final: bool) -> str:
    lvl = LEVELS[level_id]
    if final:
        return "final"
    return lvl.get("category") or ("race" if lvl["type"] == "race" else "survival")


def round_xp(index: int, result: dict, plan: list[dict]) -> list[list]:
    """[label, xp] lines for one finished round."""
    final = index == len(plan) - 1
    cat = _category(result["level"], final)
    lines = [["Round played", 15]]
    if result["qualified"]:
        if final:
            lines.append(["Crown!", 200])
        else:
            lines.append(["Qualified", 40])
            place = result.get("place")
            if cat == "race" and isinstance(place, int) and place <= 5:
                lines.append([f"Finished #{place}", (6 - place) * 8])
    if cat in ("survival", "final") and LEVELS[result["level"]]["type"] != "race":
        lines.append(["Survival time", min(30, int(result["time"] // 3))])
    return [line for line in lines if line[1] > 0]


def show_xp(rounds: list[dict], plan: list[dict], won: bool, profile: dict, today: str) -> list[list]:
    lines = []
    if len(rounds) == len(plan):
        lines.append(["Reached the final", 30])
    if won and profile.get("first_win_day") != today:
        lines.append(["First crown today", 100])
    return lines


# ------------------------------------------------------------------ challenges
# stat: what a round adds to the counter (see _counts); goal and xp per template.

DAILY = [
    {"id": "d_qualify_races", "text": "Qualify from {goal} races", "stat": "race_q", "goal": 2, "xp": 60},
    {"id": "d_play_rounds", "text": "Play {goal} rounds", "stat": "rounds", "goal": 5, "xp": 50},
    {"id": "d_survive", "text": "Survive {goal} seconds in survival rounds", "stat": "survive_s", "goal": 60, "xp": 60},
    {"id": "d_party", "text": "Play {goal} party rounds", "stat": "party", "goal": 2, "xp": 50},
    {"id": "d_top3", "text": "Finish a race in the top 3", "stat": "race_top3", "goal": 1, "xp": 70},
    {"id": "d_final", "text": "Reach a final", "stat": "finals", "goal": 1, "xp": 80},
    {"id": "d_qualify", "text": "Qualify {goal} times", "stat": "qualified", "goal": 4, "xp": 60},
]
WEEKLY = [
    {"id": "w_win", "text": "Win {goal} shows", "stat": "wins", "goal": 2, "xp": 300},
    {"id": "w_races", "text": "Qualify from {goal} races", "stat": "race_q", "goal": 12, "xp": 250},
    {"id": "w_shows", "text": "Play {goal} shows", "stat": "shows", "goal": 10, "xp": 200},
    {"id": "w_finals", "text": "Reach {goal} finals", "stat": "finals", "goal": 4, "xp": 250},
    {"id": "w_survival", "text": "Qualify from {goal} survival rounds", "stat": "survival_q", "goal": 5, "xp": 250},
    {"id": "w_party", "text": "Qualify from {goal} party rounds", "stat": "party_q", "goal": 5, "xp": 250},
]
TEMPLATES = {t["id"]: t for t in DAILY + WEEKLY}
PER_PERIOD = 3


def period_keys(now: _dt.datetime) -> tuple[str, str]:
    """Daily and weekly reset keys (UTC). Weeks start on Monday."""
    iso = now.isocalendar()
    return now.strftime("%Y-%m-%d"), f"{iso[0]}-W{iso[1]:02d}"


def next_resets(now: _dt.datetime) -> dict:
    tomorrow = (now + _dt.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    monday = (now + _dt.timedelta(days=7 - now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return {"daily": int((tomorrow - now).total_seconds()), "weekly": int((monday - now).total_seconds())}


def _pick(pool: list[dict], seed: str, k: int) -> list[dict]:
    rng = random.Random(int(hashlib.sha256(seed.encode()).hexdigest()[:12], 16))
    return rng.sample(pool, k)


def refresh_challenges(profile: dict, player_id: str, now: _dt.datetime) -> None:
    """Deal this period's challenges (the same ones all day/week for this player)."""
    day, week = period_keys(now)
    ch = profile.setdefault("challenges", {})
    for kind, key, pool in (("daily", day, DAILY), ("weekly", week, WEEKLY)):
        cur = ch.get(kind) or {}
        if cur.get("key") == key:
            continue
        items = []
        picks = _pick(pool, f"{player_id}:{key}", PER_PERIOD)
        reward_items = _pick(CHALLENGE_ITEMS, f"items:{key}", PER_PERIOD) if kind == "weekly" else [None] * PER_PERIOD
        for t, item in zip(picks, reward_items):
            items.append({"id": t["id"], "progress": 0, "goal": t["goal"], "done": False, "item": item})
        ch[kind] = {"key": key, "items": items}


def describe_challenges(profile: dict, now: _dt.datetime) -> dict:
    out = {"resets_in": next_resets(now)}
    for kind in ("daily", "weekly"):
        items = []
        for it in (profile.get("challenges", {}).get(kind) or {}).get("items", []):
            t = TEMPLATES[it["id"]]
            items.append({**it, "text": t["text"].format(goal=it["goal"]), "xp": t["xp"]})
        out[kind] = items
    return out


def _counts(index: int, result: dict, plan: list[dict]) -> dict:
    final = index == len(plan) - 1
    cat = _category(result["level"], final)
    q = result["qualified"]
    lvl_type = LEVELS[result["level"]]["type"]
    c = {"rounds": 1, "qualified": int(q)}
    if cat == "race":
        c["race_q"] = int(q)
        place = result.get("place")
        c["race_top3"] = int(q and isinstance(place, int) and place <= 3)
    if cat == "survival":
        c["survival_q"] = int(q)
    if cat in ("hunt", "team", "logic"):
        c["party"] = 1
        c["party_q"] = int(q)
    if lvl_type not in ("race", "hunt", "team"):
        c["survive_s"] = int(result["time"])
    if final:
        c["finals"] = 1
    return c


def _advance(profile: dict, counts: dict, summary: dict) -> None:
    for kind in ("daily", "weekly"):
        for it in (profile.get("challenges", {}).get(kind) or {}).get("items", []):
            if it["done"]:
                continue
            t = TEMPLATES[it["id"]]
            add = counts.get(t["stat"], 0)
            if not add:
                continue
            it["progress"] = min(it["goal"], it["progress"] + add)
            if it["progress"] >= it["goal"]:
                it["done"] = True
                summary["lines"].append([f"Challenge: {t['text'].format(goal=it['goal'])}", t["xp"]])
                done = {"text": t["text"].format(goal=it["goal"]), "xp": t["xp"], "kind": kind}
                if it.get("item") and it["item"] not in profile["inventory"]:
                    profile["inventory"].append(it["item"])
                    done["item"] = BY_ID[it["item"]]
                    summary["unlocks"].append(BY_ID[it["item"]])
                summary["challenges"].append(done)


# ------------------------------------------------------------------ awarding

def _summary(profile: dict) -> dict:
    return {"lines": [], "unlocks": [], "challenges": [], "before": level_info(profile["progress"]["xp"])}


def _finish(profile: dict, summary: dict) -> dict:
    gained = sum(x for _, x in summary["lines"])
    profile["progress"]["xp"] += gained
    after = level_info(profile["progress"]["xp"])
    before = summary.pop("before")
    summary["unlocks"] = unlocked_between(before["level"], after["level"]) + summary["unlocks"]
    summary.update({"xp": gained, "before": before, "after": after, "level_up": after["level"] > before["level"]})
    return summary


def award_round(profile: dict, player_id: str, index: int, result: dict, plan: list[dict],
                now: _dt.datetime | None = None) -> dict:
    """XP and challenge progress for one checked round."""
    now = now or _dt.datetime.now(_dt.timezone.utc)
    refresh_challenges(profile, player_id, now)
    summary = _summary(profile)
    summary["lines"] += round_xp(index, result, plan)
    _advance(profile, _counts(index, result, plan), summary)
    return _finish(profile, summary)


def award_show(profile: dict, player_id: str, rounds: list[dict], plan: list[dict], won: bool,
               now: _dt.datetime | None = None) -> dict:
    """Bonus XP and challenge progress for a finished show (after its rounds)."""
    now = now or _dt.datetime.now(_dt.timezone.utc)
    refresh_challenges(profile, player_id, now)
    today, _ = period_keys(now)
    summary = _summary(profile)
    summary["lines"] += show_xp(rounds, plan, won, profile, today)
    if won:
        profile["first_win_day"] = today
    _advance(profile, {"shows": 1, "wins": int(won)}, summary)
    return _finish(profile, summary)


def catalog() -> dict:
    return {"items": COSMETICS, "slots": list(SLOTS), "emote_slots": EMOTE_SLOTS, "max_level": MAX_LEVEL,
            "curve": [xp_to_next(n) for n in range(1, MAX_LEVEL)]}
