"""Privacy-conscious analytics and crash reports.

What is stored per event: the day, an anonymous player key (a salted hash of
the player id: it can't be turned back into the player or linked to their
profile without the salt), a per-visit session id, the event kind and a few
whitelisted fields. No IP addresses, no names, no full browser strings.

Recording never gets in the way of the game: every call swallows its errors.

``stats()`` turns the events into the numbers on /admin/stats.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import secrets
import time

# kind -> allowed data fields (anything else is dropped)
KINDS = {
    "session_start": {"device", "lang", "graphics", "returning"},
    "session_ping": {"seconds"},
    "session_end": {"seconds"},
    "round_start": {"level", "mode", "index"},
    "round_end": {"level", "mode", "index", "outcome", "time"},
    "round_quit": {"level", "mode", "index", "stage"},
    "show_end": {"mode", "won", "reached", "rounds"},
    "perf": {"fps", "device", "graphics"},
    "error": {"message", "source", "line", "stack", "device"},
    "mp_match": {"seconds", "found", "kind"},
    "mp_disconnect": {"reason"},
    "room_start": {"people", "bots", "public"},
}
MAX_TEXT = 300
MAX_BATCH = 50


def _clean(kind: str, data) -> dict:
    allowed = KINDS[kind]
    out = {}
    for k, v in (data or {}).items() if isinstance(data, dict) else ():
        if k not in allowed:
            continue
        if isinstance(v, bool) or v is None:
            out[k] = v
        elif isinstance(v, (int, float)):
            out[k] = round(float(v), 2) if abs(v) < 1e9 else None
        elif isinstance(v, str):
            out[k] = v[:MAX_TEXT]
    return out


class Analytics:
    def __init__(self, db, salt: str | None = None, clock=time.time):
        self.db = db
        self.clock = clock
        self.salt = salt or os.environ.get("WOBBLE_ANALYTICS_SALT") or self._stored_salt()

    def _stored_salt(self) -> str:
        """A random salt kept in the database, made on first use."""
        try:
            rows = self.db.query("SELECT player_id FROM imports WHERE source = 'analytics-salt'")
            if rows:
                return rows[0][0]
            salt = secrets.token_hex(16)
            with self.db.transaction() as c:
                c.execute("INSERT OR IGNORE INTO imports (source, player_id, at) VALUES ('analytics-salt', ?, ?)",
                          (salt, self.clock()))
            return self.db.query("SELECT player_id FROM imports WHERE source = 'analytics-salt'")[0][0]
        except Exception:
            return secrets.token_hex(16)

    def player_key(self, pid: str | None) -> str | None:
        if not pid:
            return None
        return hashlib.sha256(f"{self.salt}:{pid}".encode()).hexdigest()[:16]

    def record(self, pid: str | None, session: str | None, events) -> int:
        """Store a batch of {kind, data} events. Returns how many were kept."""
        try:
            now = self.clock()
            day = dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime("%Y-%m-%d")
            key = self.player_key(pid)
            session = session[:40] if isinstance(session, str) else None
            rows = []
            for e in (events or [])[:MAX_BATCH]:
                if not isinstance(e, dict) or e.get("kind") not in KINDS:
                    continue
                rows.append((now, day, key, session, e["kind"], json.dumps(_clean(e["kind"], e.get("data")))))
            self.db.add_events(rows)
            return len(rows)
        except Exception:
            return 0

    def server_event(self, kind: str, data: dict, pid: str | None = None) -> None:
        self.record(pid, None, [{"kind": kind, "data": data}])

    # ------------------------------------------------------------ the dashboard

    def stats(self, days: int = 14) -> dict:
        q = self.db.query
        today = dt.datetime.fromtimestamp(self.clock(), dt.timezone.utc).date()
        since = (today - dt.timedelta(days=days - 1)).isoformat()

        def data_rows(kind):
            return [(d, p, json.loads(x or "{}")) for d, p, x in
                    q("SELECT day, player, data FROM events WHERE kind = ? AND day >= ?", (kind, since))]

        # Players per day, and each player's first day ever.
        first = dict(q("SELECT player, MIN(day) FROM events WHERE player IS NOT NULL GROUP BY player"))
        active: dict[str, set] = {}
        for d, p in q("SELECT DISTINCT day, player FROM events WHERE player IS NOT NULL AND day >= ?", (since,)):
            active.setdefault(d, set()).add(p)
        daily = []
        for i in range(days):
            d = (today - dt.timedelta(days=days - 1 - i)).isoformat()
            players = active.get(d, set())
            new = sum(1 for p in players if first.get(p) == d)
            daily.append({"day": d, "active": len(players), "new": new, "returning": len(players) - new})

        # Next-day retention: of players whose first day was D, how many came back on D+1.
        cohort, back = 0, 0
        for p, d0 in first.items():
            d1 = (dt.date.fromisoformat(d0) + dt.timedelta(days=1)).isoformat()
            if d0 < since or d1 > today.isoformat():
                continue
            cohort += 1
            back += p in active.get(d1, set())

        # Session length: the longest time reported by each session.
        sessions = {}
        for (sid, sec) in q("SELECT session, data FROM events WHERE kind IN ('session_ping', 'session_end') "
                            "AND day >= ? AND session IS NOT NULL", (since,)):
            s = json.loads(sec or "{}").get("seconds") or 0
            sessions[sid] = max(sessions.get(sid, 0), s)
        lengths = sorted(sessions.values())

        # Rounds: started, finished, quit; lost and quit per level.
        starts = data_rows("round_start")
        ends = data_rows("round_end")
        quits = data_rows("round_quit")
        per_level: dict[str, dict] = {}
        for _, _, x in starts:
            per_level.setdefault(x.get("level", "?"), {"started": 0, "lost": 0, "won": 0, "quit": 0})["started"] += 1
        for _, _, x in ends:
            row = per_level.setdefault(x.get("level", "?"), {"started": 0, "lost": 0, "won": 0, "quit": 0})
            row["won" if x.get("outcome") == "qualified" else "lost"] += 1
        for _, _, x in quits:
            per_level.setdefault(x.get("level", "?"), {"started": 0, "lost": 0, "won": 0, "quit": 0})["quit"] += 1
        levels = [{"level": k, **v, "loss_rate": round(v["lost"] / max(1, v["lost"] + v["won"]), 2),
                   "quit_rate": round(v["quit"] / max(1, v["started"]), 2)} for k, v in per_level.items()]

        matches = data_rows("mp_match")
        found = [x for _, _, x in matches if x.get("found")]
        rooms = data_rows("room_start")
        errors = data_rows("error")
        common_errors: dict[str, int] = {}
        for _, _, x in errors:
            common_errors[x.get("message", "?")[:120]] = common_errors.get(x.get("message", "?")[:120], 0) + 1
        perf = data_rows("perf")
        fps_by_device: dict[str, list] = {}
        for _, _, x in perf:
            fps_by_device.setdefault(x.get("device", "?"), []).append(x.get("fps") or 0)

        def median(v):
            v = sorted(v)
            return v[len(v) // 2] if v else None

        return {
            "days": daily,
            "dau_today": daily[-1]["active"],
            "next_day_retention": {"players": cohort, "came_back": back, "rate": round(back / cohort, 2) if cohort else None},
            "sessions": {"count": len(lengths), "median_seconds": median(lengths),
                         "average_seconds": round(sum(lengths) / len(lengths), 1) if lengths else None},
            "rounds": {"started": len(starts), "finished": len(ends), "quit": len(quits),
                       "completion_rate": round(len(ends) / len(starts), 2) if starts else None,
                       "abandon_rate": round(len(quits) / len(starts), 2) if starts else None},
            "most_quit": sorted(levels, key=lambda r: (-r["quit_rate"], -r["started"]))[:5],
            "most_lost": sorted(levels, key=lambda r: (-r["loss_rate"], -r["started"]))[:5],
            "matchmaking": {"attempts": len(matches), "found": len(found),
                            "success_rate": round(len(found) / len(matches), 2) if matches else None,
                            "median_wait_seconds": median([x.get("seconds") or 0 for x in found])},
            "rooms": {"shows": len(rooms), "average_people": round(sum(x.get("people", 0) for _, _, x in rooms) / len(rooms), 1) if rooms else None,
                      "average_bots": round(sum(x.get("bots", 0) for _, _, x in rooms) / len(rooms), 1) if rooms else None},
            "disconnects": len(data_rows("mp_disconnect")),
            "errors": {"count": len(errors), "top": sorted(common_errors.items(), key=lambda kv: -kv[1])[:8]},
            "fps_median_by_device": {k: median(v) for k, v in fps_by_device.items()},
        }
