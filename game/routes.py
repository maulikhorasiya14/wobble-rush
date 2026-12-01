"""HTTP routes: the game page plus a small JSON API."""
from __future__ import annotations

import time as _time

from flask import Blueprint, current_app, jsonify, render_template, request

from . import anticheat, identity, progression, rules, storage
from .levels import LEVELS, PALETTE, ROUND_OPTIONS, game_data, make_show
from .ratelimit import RateLimiter

bp = Blueprint("game", __name__)
_restore_limit = RateLimiter(rate=1 / 30, burst=5)   # guessing recovery codes: 5 tries, then 1 per 30 s


def _pid() -> str:
    return identity.resolve()


def _db():
    return identity.db()


def _now():
    import datetime as _dt
    return _dt.datetime.fromtimestamp(_clock(), _dt.timezone.utc)


def view(profile: dict, pid: str | None = None, now=None) -> dict:
    """The profile as the browser sees it: plus level, owned cosmetics and challenges."""
    import datetime as _dt
    now = now or _dt.datetime.now(_dt.timezone.utc)
    return {**profile, "level": progression.level_info(profile["progress"]["xp"]),
            "owned": sorted(progression.owned(profile)),
            "board": progression.describe_challenges(profile, now)}


def _load() -> dict:
    return view(_db().load_profile(_pid()), now=_now())


def _update(fn):
    """Change this player's profile in one transaction; returns (fn's result, profile view)."""
    pid, now = _pid(), _now()

    def change(p):
        progression.refresh_challenges(p, pid, now)
        return fn(p)
    out, profile = _db().update_profile(pid, change)
    return out, view(profile, now=now)


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


@bp.get("/")
def index():
    _pid()  # a first visit gets its device identity (cookie) here
    return render_template("index.html")


@bp.get("/sw.js")
def service_worker():
    """The service worker must come from the site root to look after the whole site."""
    res = current_app.send_static_file("js/sw.js")
    res.headers["Cache-Control"] = "no-cache"
    res.headers["Service-Worker-Allowed"] = "/"
    return res


@bp.get("/api/levels")
def levels():
    return jsonify(game_data())


@bp.get("/api/profile")
def get_profile():
    _, profile = _update(lambda p: None)   # deals today's challenges if needed
    return jsonify(profile)


@bp.post("/api/profile")
def update_profile():
    data = request.get_json(silent=True) or {}
    changes = {}
    if "name" in data:
        name = data["name"]
        if not isinstance(name, str):
            return _error("name must be text")
        name = " ".join(name.split())[:16]
        if not name or not name.isprintable():
            return _error("name must be 1-16 printable characters")
        changes["name"] = name
    if "color" in data:
        if data["color"] not in PALETTE:
            return _error("unknown colour")
        changes["color"] = data["color"]
    _, profile = _update(lambda p: p.update(changes))
    return jsonify(profile)


@bp.post("/api/profile/tutorial")
def tutorial_done():
    data = request.get_json(silent=True) or {}
    time = data.get("time")
    if isinstance(time, bool) or not isinstance(time, (int, float)) or not 0 < time <= rules.MAX_TIME:
        return _error("time must be a number of seconds")
    def done(p):
        p["tutorial_done"] = True
        return rules.update_level_best(p, "practice", float(time))
    new_best, profile = _update(done)
    return jsonify({"profile": profile, "new_best": new_best})


@bp.post("/api/profile/reset")
def reset():
    def reset_(p):
        fresh = storage.reset_progress(p)
        p.clear()
        p.update(fresh)
    _, profile = _update(reset_)
    return jsonify(profile)


_show_limit = RateLimiter(rate=1 / 15, burst=8)       # new shows: a burst, then one per 15 s
WALL_SLACK = 3.0  # seconds: a round can't take longer than the real time since the last one


@bp.post("/api/show")
def new_show():
    """Start a show: pick random rounds for the chosen number of rounds."""
    data = request.get_json(silent=True) or {}
    count = data.get("rounds")
    if count not in ROUND_OPTIONS:
        return _error(f"rounds must be one of {ROUND_OPTIONS}")
    if not _show_limit.allow(_pid()):
        return _error("You're starting shows too quickly. Wait a moment.", 429)
    plan = make_show(count)
    show_id = _db().create_show(_pid(), plan, now=_clock())
    return jsonify({"show_id": show_id, "rounds": plan})


def _number(value, lo, hi):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and lo <= value <= hi


@bp.post("/api/round")
def round_done():
    """A single-player round just ended: check it and save its personal best
    straight away (the show may be quit later).

    Body: {show_id, index, time, qualified, place, trace}. ``trace`` is the run
    sampled every quarter second (see anticheat.validate_trace). A round that
    fails the checks is kept (so the show can go on) but earns nothing."""
    data = request.get_json(silent=True) or {}
    show_id, index = data.get("show_id"), data.get("index")
    show = _db().get_show(show_id, _pid()) if isinstance(show_id, str) else None
    if show is None or show["done"]:
        return _error("unknown show")
    plan, done = show["plan"], show["results"]
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(plan):
        return _error("index must be a round of the show")
    time_, qualified = data.get("time"), data.get("qualified")
    if not _number(time_, 0, rules.MAX_TIME):
        return _error("time must be a number of seconds")
    if not isinstance(qualified, bool):
        return _error("qualified must be true or false")
    if index < len(done):   # sent twice (a retry): same answer, nothing new
        return jsonify({"records": [], "profile": _load(), "verified": done[index]["verified"]})
    if index != len(done) or (done and not done[-1]["qualified"]):
        return _error("rounds must be played in order")
    level = plan[index]["level"]
    place = data.get("place")
    if not (isinstance(place, int) and not isinstance(place, bool) and 1 <= place <= 100):
        place = None
    problems = anticheat.validate_trace(level, data.get("trace"), float(time_), qualified)
    elapsed = _clock() - show["last_at"]
    if time_ > elapsed + WALL_SLACK:
        problems.append("round took longer than the real time")
    if qualified and place is not None and place > plan[index]["qualify"]:
        problems.append("place doesn't qualify")
    res = {"level": level, "qualified": qualified, "time": round(float(time_), 2), "place": place,
           "verified": not problems}
    _db().record_round(show_id, done + [res], now=_clock())
    if problems:
        current_app.logger.info("unverified round %s/%s: %s", show_id, index, "; ".join(problems[:4]))
        return jsonify({"records": [], "profile": _load(), "verified": False})
    pid, now = _pid(), _now()

    def save(p):
        return rules.round_records(p, res), progression.award_round(p, pid, index, res, plan, now)
    (records, xp), profile = _update(save)
    return jsonify({"records": records, "profile": profile, "verified": True, "xp": xp})


def _clock() -> float:
    return current_app.config.get("CLOCK", _time.time)()


@bp.post("/api/results")
def results():
    """The show is over: add it to the player's stats, using the rounds the
    server checked and recorded as they ended (not a list from the browser)."""
    data = request.get_json(silent=True) or {}
    show_id = data.get("show_id")
    show = _db().get_show(show_id, _pid()) if isinstance(show_id, str) else None
    if show is None or show["done"]:
        return _error("unknown show")
    plan = show["plan"]
    try:
        rounds = rules.validate_rounds([{k: v for k, v in r.items() if k != "verified"} for r in show["results"]], plan)
    except ValueError as exc:
        return _error(str(exc))
    if not _db().finish_show(show_id):
        return _error("unknown show")
    verified = all(r["verified"] for r in show["results"])
    won = rules.is_win(rounds, plan)
    xp = None
    if verified:
        pid, now = _pid(), _now()

        def save(p):
            return rules.apply_results(p, rounds, plan), progression.award_show(p, pid, rounds, plan, won, now)
        ((score, records), xp), profile = _update(save)
    else:
        score, records, profile = rules.score_show(rounds, plan), [], _load()
    return jsonify({
        "score": score,
        "won": won,
        "verified": verified,
        "xp": xp,
        "records": records,
        "profile": profile,
        "level_names": {k: v["name"] for k, v in LEVELS.items()},
    })


# ------------------------------------------------------------------ cosmetics

@bp.post("/api/equip")
def equip():
    """Wear a cosmetic: {slot, item} (item null takes it off)."""
    data = request.get_json(silent=True) or {}
    try:
        _, profile = _update(lambda p: progression.equip(p, data.get("slot"), data.get("item")))
    except ValueError as exc:
        return _error(str(exc))
    return jsonify(profile)


@bp.post("/api/emotes")
def emotes():
    """Choose the emotes on the quick keys: {emotes: [4 ids or null]}."""
    data = request.get_json(silent=True) or {}
    try:
        _, profile = _update(lambda p: progression.set_emotes(p, data.get("emotes")))
    except ValueError as exc:
        return _error(str(exc))
    return jsonify(profile)


# ------------------------------------------------------------------ multiplayer rooms

_room_limit = RateLimiter(rate=1 / 3, burst=6)


def _lobby():
    return current_app.extensions["wobble_lobby"]


@bp.post("/api/rooms/new")
def new_room():
    """Reserve a code for a new private room. The browser then opens
    /ws?room=CODE, so a proxy in front of several server processes can send
    everyone in the room to the same one."""
    if not _room_limit.allow(_pid()):
        return _error("Slow down a little.", 429)
    return jsonify({"code": _lobby().new_code()})


@bp.post("/api/quickplay")
def quickplay():
    """Quick Play: the open public room to join (fullest first), or a new one."""
    if not _room_limit.allow(_pid()):
        return _error("Slow down a little.", 429)
    lobby = _lobby()
    code = lobby.find_public()
    current_app.extensions["wobble_analytics"].server_event("mp_match", {"found": code is not None, "kind": "quick"}, _pid())
    return jsonify({"code": code or lobby.new_code(), "new": code is None})


# ------------------------------------------------------------------ analytics

_event_limit = RateLimiter(rate=1 / 5, burst=10)   # a batch every few seconds is plenty


@bp.post("/api/events")
def events():
    """A batch of anonymous analytics events (see game/analytics.py). Never fails loudly."""
    data = request.get_json(silent=True, force=True) or {}
    if not _event_limit.allow(_pid() or request.remote_addr or "?"):
        return jsonify({"ok": False}), 429
    n = current_app.extensions["wobble_analytics"].record(_pid(), data.get("session"), data.get("events"))
    return jsonify({"ok": True, "kept": n})


@bp.get("/admin/stats")
def admin_stats():
    """The analytics dashboard (needs WOBBLE_ADMIN_TOKEN, as ?token= or an X-Admin-Token header)."""
    import hmac
    want = current_app.config.get("ADMIN_TOKEN")
    got = request.args.get("token") or request.headers.get("X-Admin-Token") or ""
    if not want or not hmac.compare_digest(str(want), got):
        return _error("not found", 404)
    stats = current_app.extensions["wobble_analytics"].stats(int(request.args.get("days", 14)))
    if request.args.get("format") == "json":
        return jsonify(stats)
    return render_template("stats.html", s=stats)


# ------------------------------------------------------------------ account

@bp.post("/api/account/code")
def recovery_code():
    """A new recovery code for this player: type it on another device to carry on there."""
    return jsonify({"code": _db().new_recovery_code(_pid())})


@bp.post("/api/account/restore")
def restore():
    """Use a recovery code: this browser becomes that player."""
    if not _restore_limit.allow(request.remote_addr or "?"):
        return _error("Too many tries. Wait a minute and try again.", 429)
    code = (request.get_json(silent=True) or {}).get("code")
    pid = _db().player_for_code(code) if isinstance(code, str) else None
    if pid is None:
        return _error("That recovery code doesn't match any player.")
    identity.link_device(pid)
    return jsonify(_load())
