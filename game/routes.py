"""HTTP routes: the game page plus a small JSON API."""
from __future__ import annotations

import uuid

from flask import Blueprint, current_app, jsonify, render_template, request

from . import identity, rules, storage
from .levels import LEVELS, PALETTE, ROUND_OPTIONS, game_data, make_show
from .ratelimit import RateLimiter

bp = Blueprint("game", __name__)
_restore_limit = RateLimiter(rate=1 / 30, burst=5)   # guessing recovery codes: 5 tries, then 1 per 30 s


def _pid() -> str:
    return identity.resolve()


def _db():
    return identity.db()


def _load() -> dict:
    return _db().load_profile(_pid())


def _update(fn):
    """Change this player's profile in one transaction; returns (fn's result, profile)."""
    return _db().update_profile(_pid(), fn)


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


@bp.get("/")
def index():
    _pid()  # a first visit gets its device identity (cookie) here
    return render_template("index.html")


@bp.get("/api/levels")
def levels():
    return jsonify(game_data())


@bp.get("/api/profile")
def get_profile():
    return jsonify(_load())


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


def _shows() -> dict:
    return current_app.config.setdefault("SHOWS", {})


@bp.post("/api/show")
def new_show():
    """Start a show: pick random rounds for the chosen number of rounds."""
    data = request.get_json(silent=True) or {}
    count = data.get("rounds")
    if count not in ROUND_OPTIONS:
        return _error(f"rounds must be one of {ROUND_OPTIONS}")
    plan = make_show(count)
    shows = _shows()
    while len(shows) >= 50:  # forget abandoned shows
        shows.pop(next(iter(shows)))
    show_id = uuid.uuid4().hex
    shows[show_id] = plan
    return jsonify({"show_id": show_id, "rounds": plan})


@bp.post("/api/round")
def round_done():
    """Save a finished round's personal best straight away (the show may be quit later)."""
    data = request.get_json(silent=True) or {}
    show_id, index = data.get("show_id"), data.get("index")
    plan = _shows().get(show_id) if isinstance(show_id, str) else None
    if plan is None:
        return _error("unknown show")
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(plan):
        return _error("index must be a round of the show")
    time, qualified = data.get("time"), data.get("qualified")
    if isinstance(time, bool) or not isinstance(time, (int, float)) or not 0 <= time <= rules.MAX_TIME:
        return _error("time must be a number of seconds")
    if not isinstance(qualified, bool):
        return _error("qualified must be true or false")
    res = {"level": plan[index]["level"], "qualified": qualified, "time": round(float(time), 2)}
    records, profile = _update(lambda p: rules.round_records(p, res))
    return jsonify({"records": records, "profile": profile})


@bp.post("/api/results")
def results():
    data = request.get_json(silent=True) or {}
    show_id = data.get("show_id")
    if show_id is None:
        plan = rules.SHOW  # the classic show
    else:
        plan = _shows().get(show_id) if isinstance(show_id, str) else None
        if plan is None:
            return _error("unknown show")
    try:
        rounds = rules.validate_rounds(data.get("rounds"), plan)
    except ValueError as exc:
        return _error(str(exc))
    if show_id is not None:
        _shows().pop(show_id, None)  # each show can be submitted once
    (score, records), profile = _update(lambda p: rules.apply_results(p, rounds, plan))
    return jsonify({
        "score": score,
        "won": rules.is_win(rounds, plan),
        "records": records,
        "profile": profile,
        "level_names": {k: v["name"] for k, v in LEVELS.items()},
    })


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
    return jsonify(_db().load_profile(pid))
