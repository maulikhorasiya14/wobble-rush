"""Persistent storage: player profiles, device identities and analytics events.

SQLite in WAL mode: several server processes on one machine can share the
file safely, and every profile change runs in its own transaction
(``update_profile``) so two requests for the same player never overwrite each
other's changes.

Players are identified by a random device token kept in a cookie. Only a
hash of the token is stored, so a copy of the database can't be used to log
in as anyone. A recovery code moves a player's progress to another device.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import secrets
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager

from . import storage

SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    id        TEXT PRIMARY KEY,
    created   REAL NOT NULL,
    last_seen REAL NOT NULL,
    profile   TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS devices (
    token_hash TEXT PRIMARY KEY,
    player_id  TEXT NOT NULL REFERENCES players(id),
    created    REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS devices_player ON devices(player_id);
CREATE TABLE IF NOT EXISTS recovery (
    code_hash TEXT PRIMARY KEY,
    player_id TEXT NOT NULL UNIQUE REFERENCES players(id),
    created   REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS imports (
    source    TEXT PRIMARY KEY,
    player_id TEXT NOT NULL,
    at        REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    at        REAL NOT NULL,
    day       TEXT NOT NULL,
    player    TEXT,
    session   TEXT,
    kind      TEXT NOT NULL,
    data      TEXT
);
CREATE INDEX IF NOT EXISTS events_kind_day ON events(kind, day);
CREATE TABLE IF NOT EXISTS shows (
    id        TEXT PRIMARY KEY,
    player_id TEXT NOT NULL,
    created   REAL NOT NULL,
    last_at   REAL NOT NULL,          -- when the last round was recorded (or the show began)
    plan      TEXT NOT NULL,
    results   TEXT NOT NULL,          -- the rounds recorded so far, as checked by the server
    done      INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS shows_player ON shows(player_id, created);
CREATE INDEX IF NOT EXISTS events_player ON events(player, day);
"""

RECOVERY_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I mix-ups


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def normalize_code(code: str) -> str:
    return "".join(ch for ch in code.upper() if ch in RECOVERY_CHARS)


class Database:
    def __init__(self, path: str):
        self.path = path
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._local = threading.local()
        self._memory = None
        if path == ":memory:":  # tests: one shared connection
            self._memory = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
            self._memory_lock = threading.RLock()
        # Several server processes may start at once on a new file: setting up
        # the schema and WAL mode needs a moment alone with it, so retry.
        for attempt in range(50):
            try:
                with self._conn() as c:
                    c.executescript(SCHEMA)
                break
            except sqlite3.OperationalError as exc:
                if "locked" not in str(exc) or attempt == 49:
                    raise
                self._local.conn = None
                time.sleep(0.1 + 0.05 * attempt)

    # ------------------------------------------------------------ plumbing

    @contextmanager
    def _conn(self):
        if self._memory is not None:
            with self._memory_lock:
                yield self._memory
            return
        c = getattr(self._local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
            c.execute("PRAGMA busy_timeout=10000")
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA synchronous=NORMAL")
            c.execute("PRAGMA foreign_keys=ON")
            self._local.conn = c
        yield c

    @contextmanager
    def transaction(self):
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                yield c
            except BaseException:
                c.execute("ROLLBACK")
                raise
            c.execute("COMMIT")

    # ------------------------------------------------------------ players

    def new_player(self, profile: dict | None = None) -> str:
        pid = uuid.uuid4().hex
        now = time.time()
        data = storage.merge_defaults(profile or {})
        with self.transaction() as c:
            c.execute("INSERT INTO players (id, created, last_seen, profile) VALUES (?, ?, ?, ?)",
                      (pid, now, now, json.dumps(data)))
        return pid

    def exists(self, pid: str) -> bool:
        with self._conn() as c:
            return c.execute("SELECT 1 FROM players WHERE id = ?", (pid,)).fetchone() is not None

    def load_profile(self, pid: str) -> dict:
        with self._conn() as c:
            row = c.execute("SELECT profile FROM players WHERE id = ?", (pid,)).fetchone()
        if row is None:
            return copy.deepcopy(storage.DEFAULT_PROFILE)
        try:
            return storage.merge_defaults(json.loads(row[0]))
        except ValueError:
            return copy.deepcopy(storage.DEFAULT_PROFILE)

    def save_profile(self, pid: str, profile: dict) -> None:
        with self.transaction() as c:
            self._write(c, pid, profile)

    def _write(self, c, pid: str, profile: dict) -> None:
        now = time.time()
        cur = c.execute("UPDATE players SET profile = ?, last_seen = ? WHERE id = ?",
                        (json.dumps(profile), now, pid))
        if cur.rowcount == 0:
            c.execute("INSERT INTO players (id, created, last_seen, profile) VALUES (?, ?, ?, ?)",
                      (pid, now, now, json.dumps(profile)))

    def update_profile(self, pid: str, fn):
        """Load, change and save a profile in one transaction. ``fn(profile)`` edits it
        in place and may return a value, which is returned with the new profile."""
        with self.transaction() as c:
            row = c.execute("SELECT profile FROM players WHERE id = ?", (pid,)).fetchone()
            profile = storage.merge_defaults(json.loads(row[0])) if row else copy.deepcopy(storage.DEFAULT_PROFILE)
            out = fn(profile)
            self._write(c, pid, profile)
        return out, profile

    def touch(self, pid: str) -> None:
        with self._conn() as c:
            c.execute("UPDATE players SET last_seen = ? WHERE id = ?", (time.time(), pid))

    # ------------------------------------------------------------ devices

    def player_for_device(self, token: str | None) -> str | None:
        if not token or len(token) > 200:
            return None
        with self._conn() as c:
            row = c.execute("SELECT player_id FROM devices WHERE token_hash = ?", (_hash(token),)).fetchone()
        return row[0] if row else None

    def new_device(self, pid: str) -> str:
        token = secrets.token_urlsafe(32)
        with self.transaction() as c:
            c.execute("INSERT INTO devices (token_hash, player_id, created) VALUES (?, ?, ?)",
                      (_hash(token), pid, time.time()))
        return token

    def move_device(self, token: str, pid: str) -> None:
        with self.transaction() as c:
            c.execute("UPDATE devices SET player_id = ? WHERE token_hash = ?", (pid, _hash(token)))

    # ------------------------------------------------------------ recovery codes

    def new_recovery_code(self, pid: str) -> str:
        """A fresh code for this player (any older code stops working)."""
        raw = "".join(secrets.choice(RECOVERY_CHARS) for _ in range(12))
        with self.transaction() as c:
            c.execute("DELETE FROM recovery WHERE player_id = ?", (pid,))
            c.execute("INSERT INTO recovery (code_hash, player_id, created) VALUES (?, ?, ?)",
                      (_hash(raw), pid, time.time()))
        return "-".join(raw[i:i + 4] for i in range(0, 12, 4))

    def player_for_code(self, code: str) -> str | None:
        raw = normalize_code(code or "")
        if len(raw) != 12:
            return None
        with self._conn() as c:
            row = c.execute("SELECT player_id FROM recovery WHERE code_hash = ?", (_hash(raw),)).fetchone()
        return row[0] if row else None

    # ------------------------------------------------------------ old JSON saves

    def import_once(self, source: str, pid: str, path: str) -> bool:
        """Copy an old JSON save file into this player's profile, once per file."""
        if not os.path.exists(path):
            return False
        with self.transaction() as c:
            if c.execute("SELECT 1 FROM imports WHERE source = ?", (source,)).fetchone():
                return False
            c.execute("INSERT INTO imports (source, player_id, at) VALUES (?, ?, ?)", (source, pid, time.time()))
            self._write(c, pid, storage.load(path))
        return True

    # ------------------------------------------------------------ single-player shows

    def create_show(self, pid: str, plan: list[dict], now: float | None = None) -> str:
        sid = uuid.uuid4().hex
        now = time.time() if now is None else now
        with self.transaction() as c:
            c.execute("INSERT INTO shows (id, player_id, created, last_at, plan, results) VALUES (?, ?, ?, ?, ?, '[]')",
                      (sid, pid, now, now, json.dumps(plan)))
            # Forget this player's abandoned shows after a day.
            c.execute("DELETE FROM shows WHERE player_id = ? AND created < ?", (pid, now - 86400))
        return sid

    def get_show(self, sid: str, pid: str) -> dict | None:
        with self._conn() as c:
            row = c.execute("SELECT created, last_at, plan, results, done FROM shows WHERE id = ? AND player_id = ?",
                            (sid, pid)).fetchone()
        if row is None:
            return None
        return {"id": sid, "created": row[0], "last_at": row[1], "plan": json.loads(row[2]),
                "results": json.loads(row[3]), "done": bool(row[4])}

    def record_round(self, sid: str, results: list[dict], now: float | None = None) -> None:
        with self.transaction() as c:
            c.execute("UPDATE shows SET results = ?, last_at = ? WHERE id = ?",
                      (json.dumps(results), now or time.time(), sid))

    def finish_show(self, sid: str) -> bool:
        """Mark a show as submitted; False if it already was (each show counts once)."""
        with self.transaction() as c:
            return c.execute("UPDATE shows SET done = 1 WHERE id = ? AND done = 0", (sid,)).rowcount == 1

    # ------------------------------------------------------------ analytics

    def add_events(self, rows: list[tuple]) -> None:
        """rows: (at, day, player, session, kind, data_json)."""
        if not rows:
            return
        with self.transaction() as c:
            c.executemany("INSERT INTO events (at, day, player, session, kind, data) VALUES (?, ?, ?, ?, ?, ?)", rows)

    def query(self, sql: str, args: tuple = ()) -> list[tuple]:
        with self._conn() as c:
            return c.execute(sql, args).fetchall()
