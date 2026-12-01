"""Which rooms exist, across every server process.

One process keeps its own rooms in memory (game/multiplayer.py). When the game
runs as several processes (see deploy/), a front proxy sends every WebSocket
for the same room code to the same process (nginx: ``hash $arg_room
consistent``), and this directory, kept in Redis, makes sure that:

* room codes are unique across all processes (``reserve``), and
* Quick Play can find an open public room on any process (``publish`` /
  ``open_public``).

Without Redis (one process, or tests) ``LocalDirectory`` does the same in memory.
"""
from __future__ import annotations

import json
import threading
import time

CODE_TTL = 3600         # a reserved code lives this long without being refreshed
PUBLIC_STALE = 20       # seconds: a public room not updated for this long is ignored


class LocalDirectory:
    def __init__(self, clock=time.time):
        self.clock = clock
        self._codes: dict[str, float] = {}
        self._public: dict[str, dict] = {}
        self._lock = threading.Lock()

    def reserve(self, code: str) -> bool:
        """Claim a room code. False if it's taken."""
        now = self.clock()
        with self._lock:
            if self._codes.get(code, 0) > now:
                return False
            self._codes[code] = now + CODE_TTL
            return True

    def refresh(self, code: str) -> None:
        with self._lock:
            self._codes[code] = self.clock() + CODE_TTL

    def release(self, code: str) -> None:
        with self._lock:
            self._codes.pop(code, None)
            self._public.pop(code, None)

    def publish(self, code: str, info: dict) -> None:
        """A public room's state: {players, max, phase, starts_at}."""
        with self._lock:
            self._public[code] = {**info, "code": code, "updated": self.clock()}

    def unpublish(self, code: str) -> None:
        with self._lock:
            self._public.pop(code, None)

    def open_public(self) -> list[dict]:
        """Public rooms still waiting for players, fullest first."""
        now = self.clock()
        with self._lock:
            rooms = [r for r in self._public.values() if now - r["updated"] < PUBLIC_STALE]
        return _rank(rooms)

    def counts(self) -> dict:
        with self._lock:
            return {"codes": len(self._codes), "public": len(self._public)}


class RedisDirectory:
    """The same, shared by every process through Redis."""

    PREFIX = "wobble:"

    def __init__(self, client, clock=time.time):
        self.r = client
        self.clock = clock

    @classmethod
    def from_url(cls, url: str) -> "RedisDirectory":
        import redis
        return cls(redis.Redis.from_url(url, socket_timeout=2, socket_connect_timeout=2))

    def _code_key(self, code: str) -> str:
        return f"{self.PREFIX}room:{code}"

    def reserve(self, code: str) -> bool:
        return bool(self.r.set(self._code_key(code), "1", nx=True, ex=CODE_TTL))

    def refresh(self, code: str) -> None:
        self.r.expire(self._code_key(code), CODE_TTL)

    def release(self, code: str) -> None:
        self.r.delete(self._code_key(code))
        self.r.hdel(f"{self.PREFIX}public", code)

    def publish(self, code: str, info: dict) -> None:
        self.r.hset(f"{self.PREFIX}public", code, json.dumps({**info, "code": code, "updated": self.clock()}))

    def unpublish(self, code: str) -> None:
        self.r.hdel(f"{self.PREFIX}public", code)

    def open_public(self) -> list[dict]:
        now = self.clock()
        rooms, stale = [], []
        for code, raw in (self.r.hgetall(f"{self.PREFIX}public") or {}).items():
            try:
                info = json.loads(raw)
            except ValueError:
                stale.append(code)
                continue
            if now - info.get("updated", 0) < PUBLIC_STALE:
                rooms.append(info)
            else:
                stale.append(code)
        if stale:
            self.r.hdel(f"{self.PREFIX}public", *stale)
        return _rank(rooms)

    def counts(self) -> dict:
        return {"public": self.r.hlen(f"{self.PREFIX}public")}


def _rank(rooms: list[dict]) -> list[dict]:
    """Rooms you can still join: waiting in the lobby with space, fullest first
    (so people end up playing together), then the one starting soonest."""
    ok = [r for r in rooms if r.get("phase") == "lobby" and r.get("players", 0) < r.get("max", 0)]
    return sorted(ok, key=lambda r: (-r.get("players", 0), r.get("starts_at") or 1e18))


def make_directory(redis_url: str | None):
    return RedisDirectory.from_url(redis_url) if redis_url else LocalDirectory()
