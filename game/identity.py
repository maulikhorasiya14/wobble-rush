"""Who is playing: a persistent device identity kept in a cookie.

Every browser gets a random device token on its first visit (an HttpOnly
cookie). The token maps to a player in the database, so progress survives
restarts and server moves. A recovery code (see /api/account) links another
device to the same player.

Save files from older versions are imported once: the main save file
(data/save.json) goes to the first browser on the server's own computer, and
each friend's guest save (data/guests/<id>.json) to the browser that still
carries that guest cookie.
"""
from __future__ import annotations

import os
import re

from flask import current_app, g, request

DEVICE_COOKIE = "wobble_device"
GUEST_COOKIE = "wobble_guest"          # cookie from older versions (guest save files)
COOKIE_MAX_AGE = 5 * 365 * 24 * 3600
_GUEST_ID = re.compile(r"^[0-9a-f]{32}$")
_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def db():
    return current_app.extensions["wobble_db"]


def is_local() -> bool:
    """True when the request comes from the computer running the server (and not
    through a tunnel or proxy, which add X-Forwarded-For)."""
    return request.remote_addr in _LOOPBACK and "X-Forwarded-For" not in request.headers \
        and not current_app.config.get("BEHIND_PROXY")


def _legacy_guest_id() -> str | None:
    gid = request.cookies.get(GUEST_COOKIE, "")
    return gid if _GUEST_ID.match(gid) else None


def resolve(create: bool = True) -> str | None:
    """The player id for this request, creating a new player (and device cookie,
    set by ``set_cookie``) on a first visit."""
    if "player_id" in g:
        return g.player_id
    database = db()
    pid = database.player_for_device(request.cookies.get(DEVICE_COOKIE))
    if pid is None and create:
        pid = database.new_player()
        g.new_device = database.new_device(pid)
        _import_legacy(database, pid)
    g.player_id = pid
    return pid


def _import_legacy(database, pid: str) -> None:
    legacy = current_app.config.get("SAVE_PATH")
    if not legacy:
        return
    gid = _legacy_guest_id()
    if gid:
        path = os.path.join(os.path.dirname(legacy), "guests", f"{gid}.json")
        database.import_once(f"guest:{gid}", pid, path)
    elif is_local():
        database.import_once("main", pid, legacy)


def link_device(pid: str) -> None:
    """Point this browser's device token at another player (recovery code used)."""
    token = request.cookies.get(DEVICE_COOKIE) or g.get("new_device")
    if token and db().player_for_device(token):
        db().move_device(token, pid)
    else:
        g.new_device = db().new_device(pid)
    g.player_id = pid


def set_cookie(response):
    """after_request: hand a new browser its device token."""
    token = g.get("new_device")
    if token:
        response.set_cookie(DEVICE_COOKIE, token, max_age=COOKIE_MAX_AGE, httponly=True,
                            samesite="Lax", secure=request.is_secure)
    return response
