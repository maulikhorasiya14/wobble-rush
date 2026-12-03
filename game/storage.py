"""Player profile shape and the old JSON save files.

Profiles now live in the database (game/db.py). The JSON helpers here read the
save files older versions wrote, so they can be imported once.
"""
from __future__ import annotations

import copy
import json
import os
import threading

_lock = threading.Lock()

DEFAULT_PROFILE = {
    "name": "Player",
    "color": "#ff5fa2",
    "tutorial_done": False,
    "stats": {"shows_played": 0, "wins": 0, "rounds_qualified": 0},
    "personal_best": {
        "best_score": 0,
        "furthest_round": 0,
        "levels": {},  # level id -> {"best_time": seconds}
    },
    # Progression (game/progression.py): XP, won cosmetics, what you wear.
    "progress": {"xp": 0},
    "inventory": [],
    "equipped": {"hat": None, "pattern": None, "tip": None, "accessory": None, "pose": "wave_pose"},
    "emotes": ["wave", "cheer", "laugh", None],
    "challenges": {},
    "first_win_day": None,
}
# Kept by "Reset progress" (which clears stats and personal bests only).
KEEP_ON_RESET = ("name", "color", "tutorial_done", "progress", "inventory", "equipped", "emotes",
                 "challenges", "first_win_day")


def _merge(defaults: dict, data: dict) -> dict:
    """Fill in keys missing from ``data`` so older save files keep working."""
    out = copy.deepcopy(defaults)
    for key, value in data.items():
        if isinstance(out.get(key), dict) and isinstance(value, dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def merge_defaults(data: dict) -> dict:
    """A full profile: ``data`` with any missing keys filled in from the defaults."""
    return _merge(DEFAULT_PROFILE, data if isinstance(data, dict) else {})


def load(path: str) -> dict:
    with _lock:
        if not os.path.exists(path):
            return copy.deepcopy(DEFAULT_PROFILE)
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                raise ValueError("save file is not an object")
        except (OSError, ValueError):
            # Keep the broken file for inspection and start fresh.
            os.replace(path, path + ".bak")
            return copy.deepcopy(DEFAULT_PROFILE)
        return _merge(DEFAULT_PROFILE, data)


def save(path: str, profile: dict) -> None:
    with _lock:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(profile, fh, indent=2)
        os.replace(tmp, path)


def reset_progress(profile: dict) -> dict:
    """Clear stats and personal bests; keep who you are (name, colour, level, cosmetics)."""
    fresh = copy.deepcopy(DEFAULT_PROFILE)
    for key in KEEP_ON_RESET:
        if key in profile:
            fresh[key] = copy.deepcopy(profile[key])
    return fresh
