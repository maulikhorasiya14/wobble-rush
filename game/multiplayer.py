"""Multiplayer rooms: friends type the same room code and race each other.

The Python server keeps track of rooms and runs the show (which rounds, who
is still in, who won). The moment-to-moment game runs in the browsers: each
player moves their own character in their own browser (so it responds
instantly) and reports where it is ("state"); the room host's browser runs
the rest of the round (bots, obstacles, the rules) in a background worker and
sends back what everyone should see ("snapshots").

    player browser --state--> server --state--> host's game worker (runs the round)
    player browser <--snap--- server <--snap--- host's game worker

Normally the *server* runs each round itself (game/simhost.py runs the same
JavaScript in an embedded engine), so no player's device has to keep up for
everyone else. Without that engine, the round runs in a browser instead: the
player whose device has been performing best ("round host"). That browser's
worker has its own connection ("attach", proved with a secret its page was
given), so the round never waits on the page.

If the room host leaves, the next player becomes host; a server-run round
just carries on. A browser-run round restarts with a new round host, and a
round host that can't keep up is replaced from the next round on.
"""
from __future__ import annotations

import json
import logging
import random
import secrets
import socket
import threading
import time
import uuid
from collections import deque

from . import anticheat, progression, rules
from .directory import LocalDirectory
from .levels import BOT_NAMES, LEVELS, MAX_ROOM_PLAYERS, MP_BOT_OPTIONS, MP_ROUND_OPTIONS, PALETTE, PHYSICS, make_show
from .ratelimit import RateLimiter

log = logging.getLogger(__name__)

CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # no I or O: easy to read out loud
CODE_LEN = 4
MAX_ROOMS = 100
INTRO_SECONDS = 3      # round intro card before the 3-2-1 countdown
RESULT_SECONDS = 6     # result card between rounds
STATE_EVENTS = {"jump", "dive", "land", "hit", "pad", "fall", "respawn", "bump", "struggle"}
ROUND_TIMEOUT = rules.MAX_TIME + 60  # give up on a round the host never finishes
IDLE_TIMEOUT = 120     # browsers send a heartbeat every few seconds; silent ones are dropped
RESUME_GRACE = 20      # a dropped connection keeps its place this long, so a Wi-Fi blip can rejoin
HOST_RESUME_GRACE = 8  # ...shorter for the round host: a browser-run round waits on them
                       # (generous: background tabs may only get to send one a minute)
SERVER_HOST = "server" # the round "host" id when the server runs the round
SLOW_LATE = 0.25       # a round host whose worker misses this share of its ticks is too slow
# Where things are in a state report's body row (see encodeBody in netsync.js).
ROW_X, ROW_Y, ROW_Z, ROW_FLAGS = 0, 1, 2, 20
FLAG_FALLING, FLAG_ELIMINATED = 1 << 1, 1 << 3
UNFAIR_NOTICE = 40     # rejected reports in a round before the player is told
EMOTE_GAP = 1.2        # seconds between one player's emotes
QUICK_WAIT = 15        # Quick Play: seconds a public room waits for people before bots fill it
QUICK_FULL_WAIT = 3    # ...and when it fills up with people
QUICK_READY_WAIT = 2   # ...and when everyone in it pressed "Start now"
QUICK_ROUNDS = 3
QUICK_CHAT = ("hi", "gl", "gg", "nice", "oops", "wait", "ready", "again", "thanks", "wow")
CHAT_RATE, CHAT_BURST = 0.5, 3   # quick-chat lines per second, and how many at once


def normalize_code(raw) -> str:
    return "".join(raw.split()).upper() if isinstance(raw, str) else ""


def _utcnow():
    import datetime
    return datetime.datetime.now(datetime.timezone.utc)


def profile_view(profile: dict) -> dict:
    """The profile as browsers see it (same as the HTTP API's)."""
    from .routes import view
    return view(profile)


def clean_name(raw) -> str | None:
    if not isinstance(raw, str):
        return None
    name = " ".join(raw.split())[:16]
    return name if name and name.isprintable() else None


class Conn:
    """One connected browser. Messages are queued and sent from a background
    thread so a slow connection never holds up the rest of the room."""

    MAX_SNAPS = 3  # queued snapshots beyond this are dropped (only the newest matter)

    def __init__(self, send_text, player_id: str | None):
        self._send_text = send_text
        self.player_id = player_id  # whose profile this connection saves to (None: nobody's)
        self.id: str | None = None
        self.name = "Player"
        self.color = PALETTE[0]
        self.room: Room | None = None
        self.closed = False
        self.last_seen = time.monotonic()
        self.secret = secrets.token_hex(16)  # lets this player's game worker attach
        self.sim: Conn | None = None         # host only: its game worker's connection
        self.owner: Conn | None = None       # set on a game worker's connection
        self.dropped_at: float | None = None # connection lost; may still resume
        self.look: dict = {}                 # cosmetics worn (from the player's saved profile)
        self.emotes: set[str] = set()        # emotes this player has unlocked
        self.ready = False                   # Quick Play: pressed "Start now"
        self.last_emote = 0.0
        self.fps = 0.0                       # how smoothly this browser runs (reported in pings)
        self.slow = 0                        # browser-run rounds where it couldn't keep up
        self._q: deque[list] = deque()  # [text, droppable, key]
        self._cv = threading.Condition()
        # This thread is the only one that writes to the socket: the socket
        # compresses messages, and two writers at once would garble them.
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def send(self, msg, droppable: bool = False, key: str | None = None) -> None:
        """Queue a message. ``droppable`` snapshots may be skipped on a slow
        connection; a message with a ``key`` replaces a queued one with the same key."""
        text = msg if isinstance(msg, str) else json.dumps(msg, separators=(",", ":"))
        with self._cv:
            if self.closed:
                return
            if key is not None:
                for item in self._q:
                    if item[2] == key:
                        item[0] = text
                        return
            if droppable and sum(1 for item in self._q if item[1]) >= self.MAX_SNAPS:
                for item in self._q:
                    if item[1]:
                        self._q.remove(item)
                        break
            self._q.append([text, droppable, key])
            self._cv.notify()

    def _run(self) -> None:
        while True:
            with self._cv:
                while not self._q and not self.closed:
                    self._cv.wait()
                if self.closed:
                    return
                text = self._q.popleft()[0]
            try:
                self._send_text(text)
            except Exception:  # connection gone; the receive loop cleans up
                self.close()
                return

    def close(self, wait: bool = False) -> None:
        with self._cv:
            self.closed = True
            self._cv.notify()
        if wait and threading.current_thread() is not self._thread:
            self._thread.join(timeout=2)


class Room:
    def __init__(self, code: str, host: Conn):
        self.code = code
        self.host = host
        self.players: list[Conn] = []
        self.phase = "lobby"      # lobby | round | result
        self.rounds = 3
        self.bots = 12            # fill up to this many players with bots (0 = off)
        self.plan: list[dict] = []
        self.index = 0
        self.roster: list[dict] = []   # everyone still in the show (people and bots)
        self.results: dict[str, list[dict]] = {}  # person id -> their round results
        self.names: dict[str, dict] = {}          # person id -> {name, color} for standings
        self.records: dict[str, list] = {}        # person id -> round records already saved
        self.round_msg: dict | None = None
        self.gen = 0              # bumps whenever the show moves on; stale timers check it
        self.timer: threading.Timer | None = None
        self.pending = None       # (gen, fn) waiting on the timer
        self.sim = None           # simhost.ServerSim running this room's rounds (server-run)
        self.round_host: Conn | None = None  # browser running the round (browser-run rounds)
        self.browser_only = False # the server engine failed here: run rounds in a browser
        self.guards: dict[str, anticheat.MotionGuard] = {}  # player id -> this round's movement check
        self.trusted_show = True  # every round of this show so far was run by the server
        self.public = False       # a Quick Play room: anyone can be matched in, it starts by itself
        self.starts_at: float | None = None  # public rooms: when the next show starts (wall clock)
        self.banned: set[str] = set()        # player ids the host kicked out

    def people(self) -> list[dict]:
        return [{"id": p.id, "name": p.name, "color": p.color, "look": p.look} for p in self.players]

    def state(self) -> dict:
        return {
            "t": "room", "code": self.code, "host": self.host.id, "phase": self.phase,
            "rounds": self.rounds, "bots": self.bots, "players": self.people(),
            "max": MAX_ROOM_PLAYERS, "round": self.index if self.phase != "lobby" else None,
            "public": self.public, "starts_in": max(0, round(self.starts_at - time.time())) if self.starts_at else None,
            "ready": [p.id for p in self.players if getattr(p, "ready", False)],
        }

    def broadcast(self, msg, skip: Conn | None = None, droppable: bool = False) -> None:
        text = msg if isinstance(msg, str) else json.dumps(msg, separators=(",", ":"))
        for p in tuple(self.players):  # a copy: players may join/leave on another thread
            if p is not skip:
                p.send(text, droppable)


class Lobby:
    """All rooms on this server. Every method runs under one lock."""

    def __init__(self, rng: random.Random | None = None, timers: bool = True, db=None, sims=None, directory=None):
        self.db = db              # game.db.Database: where players' progress is saved
        self.directory = directory or LocalDirectory()  # room codes and public rooms, across processes
        self.analytics = None     # game.analytics.Analytics (optional)
        self.chat_limit = RateLimiter(rate=CHAT_RATE, burst=CHAT_BURST)
        self.sims = sims          # simhost.SimPool: runs rounds on the server (None: in a browser)
        self.rooms: dict[str, Room] = {}
        self.players: dict[str, Conn] = {}  # player id -> connection
        self.lock = threading.RLock()
        self.rng = rng or random.Random()
        self.use_timers = timers  # tests turn timers off and call advance() instead

    # ------------------------------------------------------------ messages

    def handle(self, conn: Conn, text: str) -> None:
        conn.last_seen = time.monotonic()
        # Hot path, many times a second: snapshots are passed on untouched and
        # without the lobby lock (they only read who is in the room).
        if text.startswith(('{"t":"snap"', '{"t": "snap"')):
            owner = conn.owner
            self._snap(owner or conn, text, from_worker=owner is not None)
            return
        try:
            msg = json.loads(text)
        except ValueError:
            return
        if not isinstance(msg, dict):
            return
        kind = msg.get("t")
        if kind == "state":          # also hot: 20 a second from every player
            if conn.owner is None:
                self._state(conn, msg)
            return
        if kind == "ping":
            fps = msg.get("fps")
            if isinstance(fps, (int, float)) and not isinstance(fps, bool) and 0 <= fps <= 1000:
                conn.fps = fps if not conn.fps else conn.fps * 0.7 + fps * 0.3
            conn.send({"t": "pong", "at": msg.get("at")})
            return
        with self.lock:
            if conn.owner is not None:
                # The host's game worker: it sends the round, nothing else.
                if kind == "round_end":
                    self._round_end(conn.owner, msg)
                return
            if kind == "attach":
                self._attach(conn, msg)
            elif kind == "resume":
                self._resume(conn, msg)
            elif kind == "create":
                self._create(conn, msg)
            elif kind == "join":
                self._join(conn, msg)
            elif kind == "settings":
                self._settings(conn, msg)
            elif kind == "start":
                self._start(conn)
            elif kind == "round_end":
                self._round_end(conn, msg)
            elif kind == "perf":
                self._perf(conn, msg)
            elif kind == "emote":
                self._emote(conn, msg)
            elif kind == "chat":
                self._chat(conn, msg)
            elif kind == "kick":
                self._kick(conn, msg)
            elif kind == "quick":
                self._quick(conn, msg)
            elif kind == "ready":
                self._ready(conn)
            elif kind == "leave":
                self.disconnect(conn)

    def _resume(self, conn: Conn, msg: dict) -> None:
        """A player whose connection dropped is back: give them their place again."""
        old = self.players.get(msg.get("id")) if isinstance(msg.get("id"), str) else None
        if conn.room or not old or not old.room or not secrets.compare_digest(str(msg.get("secret")), old.secret):
            return conn.send({"t": "error", "message": "That game has ended, so you can't rejoin it."})
        room = old.room
        conn.id, conn.name, conn.color, conn.secret = old.id, old.name, old.color, old.secret
        conn.player_id = old.player_id
        conn.look, conn.emotes = old.look, old.emotes
        conn.room, conn.sim = room, old.sim
        if conn.sim is not None:
            conn.sim.owner = conn
        room.players[room.players.index(old)] = conn
        if room.host is old:
            room.host = conn
        if room.round_host is old:
            room.round_host = conn
        self.players[conn.id] = conn
        old.room, old.sim = None, None
        old.close()
        conn.send({"t": "joined", "you": conn.id, "code": room.code, "color": conn.color, "secret": conn.secret,
                   "intro": INTRO_SECONDS, "result": RESULT_SECONDS, "resumed": True})
        conn.send(room.state())
        if room.phase == "round" and room.round_msg:
            conn.send(room.round_msg)

    def drop(self, conn: Conn) -> None:
        """The connection went away without saying goodbye: hold their place for a while."""
        with self.lock:
            if conn.owner is not None or not conn.room:
                return self.disconnect(conn)
            if self.players.get(conn.id) is not conn:
                return  # already replaced by a resumed connection
            if conn.dropped_at is None:
                conn.dropped_at = time.monotonic()
                conn.close()
                if self.analytics:
                    self.analytics.server_event("mp_disconnect", {"reason": "dropped"}, conn.player_id)

    def _attach(self, conn: Conn, msg: dict) -> None:
        owner = self.players.get(msg.get("id")) if isinstance(msg.get("id"), str) else None
        if conn.room or not owner or not secrets.compare_digest(str(msg.get("secret")), owner.secret):
            return conn.send({"t": "error", "message": "attach refused"})
        conn.owner = owner
        owner.sim = conn
        conn.send({"t": "attached"})

    def _to_round(self, room: Room) -> Conn:
        """Browser-run round: where its messages go (the round host's worker if attached)."""
        host = room.round_host or room.host
        sim = host.sim
        return sim if sim is not None and not sim.closed else host

    def _error(self, conn: Conn, message: str) -> None:
        conn.send({"t": "error", "message": message})

    def _profile(self, conn: Conn, msg: dict) -> None:
        conn.name = clean_name(msg.get("name")) or "Player"
        conn.color = msg.get("color") if msg.get("color") in PALETTE else PALETTE[0]
        # Cosmetics and emotes come from the saved profile, never from the message.
        if self.db is not None and conn.player_id:
            try:
                profile = self.db.load_profile(conn.player_id)
                conn.look = progression.look(profile)
                conn.emotes = {e for e in progression.owned(profile) if progression.BY_ID[e]["kind"] == "emote"}
            except Exception:  # still let them play, with the default look
                log.exception("Could not load a player's cosmetics")
        if not conn.emotes:
            conn.emotes = {"wave", "cheer", "laugh"}

    def _create(self, conn: Conn, msg: dict) -> None:
        if conn.room:
            return self._error(conn, "You're already in a room.")
        if len(self.rooms) >= MAX_ROOMS:
            return self._error(conn, "This server has too many rooms open right now.")
        code = self._claim_code(msg.get("code"))
        if code is None:
            return self._error(conn, "That room code is already taken. Try again.")
        room = Room(code, conn)
        if msg.get("rounds") in MP_ROUND_OPTIONS:
            room.rounds = msg["rounds"]
        if msg.get("bots") in MP_BOT_OPTIONS:
            room.bots = msg["bots"]
        self.rooms[code] = room
        self._profile(conn, msg)
        self._add(room, conn)

    def _join(self, conn: Conn, msg: dict) -> None:
        if conn.room:
            return self._error(conn, "You're already in a room.")
        code = normalize_code(msg.get("code"))
        room = self.rooms.get(code)
        if not room:
            return self._error(conn, f"No room with code {code or '?'}. Check the code and try again.")
        if conn.player_id and conn.player_id in room.banned:
            return self._error(conn, "The host removed you from this room.")
        if len(room.players) >= MAX_ROOM_PLAYERS:
            return self._error(conn, f"Room {code} is full ({MAX_ROOM_PLAYERS} players).")
        self._profile(conn, msg)
        self._add(room, conn)
        if room.phase != "lobby":
            # Joined mid-show: watch until it ends, then play the next one.
            conn.send({"t": "notice", "message": "A show is in progress: you can watch and join the next one."})
            if room.phase == "round" and room.round_msg:
                conn.send(room.round_msg)

    def _add(self, room: Room, conn: Conn) -> None:
        wanted = conn.color
        taken = {p.name for p in room.players}
        base, n = conn.name, 2
        while conn.name in taken:
            conn.name = f"{base[:13]} {n}"
            n += 1
        # Same colour as someone already here? Use a free one so players can tell each other apart.
        used = [p.color for p in room.players]
        if conn.color in used:
            free = [c for c in PALETTE if c not in used]
            conn.color = free[0] if free else min(PALETTE, key=used.count)
        conn.id = "p" + uuid.uuid4().hex[:8]
        conn.room = room
        room.players.append(conn)
        self.players[conn.id] = conn
        conn.send({"t": "joined", "you": conn.id, "code": room.code, "color": conn.color, "secret": conn.secret,
                   "intro": INTRO_SECONDS, "result": RESULT_SECONDS})
        if conn.color != wanted:
            conn.send({"t": "notice", "message": "Someone in this room already has your colour, so you've been given a different one."})
        if room.public and room.phase == "lobby" and len(room.players) >= MAX_ROOM_PLAYERS:
            self._schedule_public(room, QUICK_FULL_WAIT)   # full of people: go soon
        room.broadcast(room.state())
        self._publish(room)

    def new_code(self) -> str:
        """Reserve a fresh room code (unique across every server process)."""
        for _ in range(200):
            code = "".join(self.rng.choice(CODE_CHARS) for _ in range(CODE_LEN))
            if code not in self.rooms and self.directory.reserve(code):
                return code
        raise RuntimeError("no free room codes")

    def _claim_code(self, wanted) -> str | None:
        """The code for a room being created here: one reserved earlier over
        HTTP (so the proxy could route this socket by it), or a new one."""
        if wanted is None:
            return self.new_code()
        code = normalize_code(wanted)
        if len(code) != CODE_LEN or code in self.rooms:
            return None
        self.directory.reserve(code)   # (already ours if it came from /api/rooms/new)
        return code

    def _settings(self, conn: Conn, msg: dict) -> None:
        room = conn.room
        if not room or room.host is not conn or room.phase != "lobby":
            return
        if msg.get("rounds") in MP_ROUND_OPTIONS:
            room.rounds = msg["rounds"]
        if msg.get("bots") in MP_BOT_OPTIONS:
            room.bots = msg["bots"]
        room.broadcast(room.state())

    # ------------------------------------------------------------ the show

    def _start(self, conn: Conn) -> None:
        room = conn.room
        if not room or room.host is not conn or room.public:
            return
        if room.phase != "lobby":
            return self._error(conn, "A show is already running.")
        self._begin_show(room, conn)

    def _begin_show(self, room: Room, conn: Conn | None = None) -> None:
        room.starts_at = None
        for p in room.players:
            p.ready = False
        people = room.players[:MAX_ROOM_PLAYERS]
        n_bots = max(0, room.bots - len(people))
        total = len(people) + n_bots
        if total < room.rounds + 1:
            need = room.rounds + 1
            if conn is not None:
                self._error(conn, f"A {room.rounds}-round show needs at least {need} players. "
                                  "Invite more friends, add bots or pick fewer rounds.")
            return
        room.plan = make_show(room.rounds, self.rng, players=total)
        room.roster = [{"id": p.id, "name": p.name, "color": p.color, "isHuman": True, "look": p.look} for p in people]
        room.roster += self._bots(n_bots, {p.color for p in people})
        room.results = {p.id: [] for p in people}
        room.records = {}
        room.names = {p.id: {"name": p.name, "color": p.color} for p in people}
        room.index = 0
        room.trusted_show = True
        if self.analytics:
            self.analytics.server_event("room_start", {"people": len(people), "bots": n_bots, "public": room.public})
        self._start_round(room)
        self._publish(room)

    def _bots(self, n: int, used_colors: set[str]) -> list[dict]:
        names = BOT_NAMES[:]
        self.rng.shuffle(names)
        colors = [c for c in PALETTE if c not in used_colors] or PALETTE[:]
        bots = []
        for i in range(n):
            name = names[i % len(names)] + ("" if i < len(names) else f" {i // len(names) + 1}")
            bots.append({"id": f"bot{i}", "name": name, "color": colors[i % len(colors)],
                         "isHuman": False, "skill": round(0.2 + self.rng.random() * 0.65, 3),
                         "look": progression.random_look(self.rng)})
        return bots

    def _start_round(self, room: Room) -> None:
        self._cancel(room)
        people = [r for r in room.roster if r["isHuman"]]
        if not people or len(room.roster) <= 1:
            return self._show_over(room)
        cfg = room.plan[room.index]
        qualify = max(1, min(cfg["qualify"], len(room.roster) - 1))
        room.phase = "round"
        seed = self.rng.randrange(2 ** 31)   # same random door/tile layout for everyone
        on_server = self.sims is not None and not room.browser_only
        room.round_host = None if on_server else self._pick_round_host(room)
        level = LEVELS[cfg["level"]]
        room.guards = {r["id"]: anticheat.MotionGuard(level) for r in room.roster if r["isHuman"]}
        room.round_msg = {
            "t": "round", "index": room.index, "total": len(room.plan), "level": cfg["level"],
            "qualify": qualify, "final": room.index == len(room.plan) - 1,
            "roster": room.roster, "host": SERVER_HOST if on_server else room.round_host.id,
            "intro": INTRO_SECONDS, "seed": seed,
        }
        room.broadcast(room.round_msg)
        if on_server:
            self._start_sim(room, cfg["level"], qualify, seed)
        self._later(room, INTRO_SECONDS + ROUND_TIMEOUT, self._round_timeout)

    def _pick_round_host(self, room: Room) -> Conn:
        """For a browser-run round: the player whose device runs the game best.
        The room host keeps it unless someone is clearly smoother; anyone who
        couldn't keep up in an earlier round goes to the back of the queue."""
        def score(p: Conn) -> float:
            return (p.fps or 30.0) / (1 + 2 * p.slow)
        best = max(room.players, key=score)
        host = room.host
        return host if score(host) >= 0.8 * score(best) else best

    def _start_sim(self, room: Room, level: str, qualify: int, seed: int) -> None:
        from .simhost import ServerSim
        if room.sim is None:
            code = room.code

            def on_snap(text, room=room):
                if room.phase == "round":
                    room.broadcast(text, droppable=True)

            def on_end(msg, room=room):
                with self.lock:
                    if self.rooms.get(code) is room:
                        self._finish_round(room, msg)

            def on_error(err, room=room):
                with self.lock:
                    if self.rooms.get(code) is room and room.phase == "round":
                        room.browser_only = True
                        room.broadcast({"t": "notice", "message": "The round hit a problem, so it's starting again."})
                        self._start_round(room)

            room.sim = ServerSim(self.sims, on_snap, on_end, on_error)
        room.sim.start({
            "level": LEVELS[level], "physics": PHYSICS, "roster": room.roster, "qualify": qualify,
            # Browsers count the intro, then 3-2-1 (see mp.js): start together with them.
            "countdown": INTRO_SECONDS + 3, "index": room.index, "seed": seed,
        })

    def _stop_sim(self, room: Room) -> None:
        if room.sim is not None:
            room.sim.stop()

    def _round_timeout(self, room: Room) -> None:
        if room.phase == "round":
            self._stop_sim(room)
            room.broadcast({"t": "notice", "message": "The round got stuck, so the show has ended."})
            room.roster = []
            self._show_over(room)

    def _snap(self, conn: Conn, text: str, from_worker: bool = False) -> None:
        room = conn.room
        if room and room.round_host is conn and room.phase == "round":
            # From the worker, everyone (the host's page too) needs it; relayed
            # by the host's page, the page already has it.
            room.broadcast(text, skip=None if from_worker else conn, droppable=True)

    def _state(self, conn: Conn, msg: dict) -> None:
        """A player reports where their character is; pass it to the host's game."""
        room = conn.room
        if not room or room.phase != "round":
            return
        if not any(r["id"] == conn.id for r in room.roster):
            return
        row = msg.get("s")
        if not isinstance(row, list) or len(row) > 24:
            return
        row = [v if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e7 else 0 for v in row]
        events = []
        for e in msg.get("ev") or []:
            if isinstance(e, dict) and e.get("type") in STATE_EVENTS and len(events) < 12:
                events.append({k: e[k] for k in ("type", "x", "y", "dx", "dy")
                               if k in e and (k == "type" or isinstance(e[k], (int, float)))})
        if not self._plausible(room, conn, row, events):
            return
        at = msg.get("at")
        at = at if isinstance(at, (int, float)) and not isinstance(at, bool) else None
        state = {"t": "state", "id": conn.id, "at": at, "s": row, "ev": events}
        if room.round_host is None and room.sim is not None:
            room.sim.state(state)
        else:
            self._to_round(room).send(state)

    def _plausible(self, room: Room, conn: Conn, row: list, events: list) -> bool:
        """Is this move physically possible? Impossible ones are dropped, so the
        character stays where it last legitimately was."""
        guard = room.guards.get(conn.id)
        if guard is None or len(row) <= ROW_FLAGS:
            return guard is None
        flags = int(row[ROW_FLAGS])
        if flags & FLAG_ELIMINATED:
            return True   # going out early gains nothing
        ok, _ = guard.check(time.monotonic(), row[ROW_X], row[ROW_Y], row[ROW_Z],
                            bool(flags & FLAG_FALLING), any(e["type"] == "respawn" for e in events))
        if not ok and guard.strikes == UNFAIR_NOTICE:
            conn.send({"t": "notice", "message": "Your game is sending moves the server can't accept, so your "
                                                 "character is stuck. Reload the page if this keeps happening."})
        return ok

    def _emote(self, conn: Conn, msg: dict) -> None:
        """Show an emote over this player for everyone in the room (lobby, rounds, results)."""
        room, eid = conn.room, msg.get("id")
        if not room or eid not in conn.emotes:
            return
        now = time.monotonic()
        if now - conn.last_emote < EMOTE_GAP:
            return
        conn.last_emote = now
        room.broadcast({"t": "emote", "from": conn.id, "id": eid})

    # ------------------------------------------------------------ social

    def _chat(self, conn: Conn, msg: dict) -> None:
        """Quick chat: one of the preset lines (shown in each player's own language)."""
        room, line = conn.room, msg.get("id")
        if not room or line not in QUICK_CHAT or not self.chat_limit.allow(conn.id or "?"):
            return
        room.broadcast({"t": "chat", "from": conn.id, "id": line})

    def _kick(self, conn: Conn, msg: dict) -> None:
        """The host of a private room removes someone (they can't rejoin it)."""
        room = conn.room
        if not room or room.host is not conn or room.public:
            return
        target = next((p for p in room.players if p.id == msg.get("id")), None)
        if target is None or target is conn:
            return
        if target.player_id:
            room.banned.add(target.player_id)
        target.send({"t": "kicked", "message": "The host removed you from the room."})
        self.disconnect(target)
        room.broadcast({"t": "notice", "message": f"{target.name} was removed from the room."})

    # ------------------------------------------------------------ Quick Play

    def find_public(self) -> str | None:
        """The best open public room anywhere (fullest first), if any."""
        try:
            rooms = self.directory.open_public()
        except Exception:
            rooms = [{"code": c} for c, r in self.rooms.items()
                     if r.public and r.phase == "lobby" and len(r.players) < MAX_ROOM_PLAYERS]
        return rooms[0]["code"] if rooms else None

    def _quick(self, conn: Conn, msg: dict) -> None:
        """Quick Play: join the public room with this code, or open it. Without a
        code (one server, no proxy) pick or open one here."""
        if conn.room:
            return self._error(conn, "You're already in a room.")
        code = normalize_code(msg.get("code")) or self.find_public() or self.new_code()
        room = self.rooms.get(code)
        if room is None:
            if len(self.rooms) >= MAX_ROOMS:
                return self._error(conn, "This server has too many rooms open right now.")
            self.directory.reserve(code)
            room = Room(code, conn)
            room.public = True
            room.rounds = QUICK_ROUNDS
            room.bots = MAX_ROOM_PLAYERS      # bots fill every empty spot
            self.rooms[code] = room
            self._schedule_public(room, QUICK_WAIT)
        elif not room.public or room.phase != "lobby" or len(room.players) >= MAX_ROOM_PLAYERS:
            return conn.send({"t": "error", "message": "That show just filled up.", "retry": True})
        self._profile(conn, msg)
        self._add(room, conn)

    def _ready(self, conn: Conn) -> None:
        """Quick Play: "Start now". Once everyone in the room has pressed it, go."""
        room = conn.room
        if not room or not room.public or room.phase != "lobby":
            return
        conn.ready = True
        if all(p.ready for p in room.players):
            self._schedule_public(room, QUICK_READY_WAIT)
        room.broadcast(room.state())

    def _schedule_public(self, room: Room, seconds: float) -> None:
        """A public room starts by itself; until then more people can be matched in."""
        start = time.time() + seconds
        if room.starts_at is not None and room.starts_at <= start:
            return   # already starting sooner
        room.starts_at = start
        self._later(room, seconds, self._auto_start)

    def _auto_start(self, room: Room) -> None:
        if room.public and room.phase == "lobby" and room.players:
            self._begin_show(room)

    def _publish(self, room: Room) -> None:
        """Tell the directory whether Quick Play can send people to this room."""
        if not room.public:
            return
        if room.phase == "lobby" and 0 < len(room.players) < MAX_ROOM_PLAYERS:
            self._safe(self.directory.publish, room.code, {
                "players": len(room.players), "max": MAX_ROOM_PLAYERS, "phase": room.phase, "starts_at": room.starts_at})
        else:
            self._safe(self.directory.unpublish, room.code)

    def heartbeat(self) -> None:
        """Every few seconds: keep this process's codes and public rooms fresh in the directory."""
        with self.lock:
            rooms = list(self.rooms.values())
        for room in rooms:
            self._safe(self.directory.refresh, room.code)
            self._publish(room)

    @staticmethod
    def _safe(fn, *args):
        try:
            return fn(*args)
        except Exception:   # the directory (Redis) being down must not break rooms already running
            return None

    def _perf(self, conn: Conn, msg: dict) -> None:
        """A round host's worker says how well it keeps up."""
        room = conn.room
        late = msg.get("late")
        if not room or room.round_host is not conn or not isinstance(late, (int, float)):
            return
        if late > SLOW_LATE and not getattr(conn, "_slow_this_round", False):
            conn._slow_this_round = True
            conn.slow += 1   # someone else runs the next round

    def _round_end(self, conn: Conn, msg: dict) -> None:
        """A browser-run round finished (sent by the round host's game)."""
        room = conn.room
        if not room or room.round_host is not conn or room.phase != "round":
            return
        conn._slow_this_round = False
        self._finish_round(room, msg)

    def _finish_round(self, room: Room, msg: dict) -> None:
        if room.phase != "round" or msg.get("index") != room.index:
            return
        ids = {r["id"] for r in room.roster}
        qualified = msg.get("qualified")
        if not isinstance(qualified, list):
            return
        qualified = [q for q in qualified if q in ids]
        raw = msg.get("results") if isinstance(msg.get("results"), dict) else {}
        cfg = room.plan[room.index]
        trusted = room.round_host is None   # the server ran this round itself
        room.trusted_show = room.trusted_show and trusted
        results = {}
        xp = {}
        for r in room.roster:
            if not r["isHuman"]:
                continue
            got = raw.get(r["id"]) if isinstance(raw.get(r["id"]), dict) else {}
            time = got.get("time")
            time = min(rules.MAX_TIME, max(0.0, float(time))) if isinstance(time, (int, float)) and not isinstance(time, bool) else 0.0
            place = got.get("place")
            place = place if isinstance(place, int) and not isinstance(place, bool) and 1 <= place <= 100 else None
            res = {"level": cfg["level"], "qualified": r["id"] in qualified, "time": round(time, 2), "place": place}
            room.results.setdefault(r["id"], []).append(res)
            results[r["id"]] = {k: res[k] for k in ("qualified", "time", "place")}
            player = next((p for p in room.players if p.id == r["id"]), None)
            if player:  # keep round bests even if they leave before the show ends
                records, xp[player.id] = self._save_round(player, res, room.index, room.plan, trusted)
                room.records.setdefault(r["id"], []).extend(records)
        room.roster = [r for r in room.roster if r["id"] in qualified]
        last = room.index == len(room.plan) - 1
        done = last or len(room.roster) <= 1 or not any(r["isHuman"] for r in room.roster)
        room.phase = "result"
        room.round_msg = None
        room.broadcast({"t": "round_result", "index": room.index, "qualified": qualified,
                        "results": results, "done": done, "next_in": RESULT_SECONDS})
        for p in room.players:
            if xp.get(p.id):
                p.send({"t": "xp", "index": room.index, "xp": xp[p.id]})
        self._later(room, RESULT_SECONDS, self._next)

    def _next(self, room: Room) -> None:
        if room.phase != "result":
            return
        last = room.index == len(room.plan) - 1
        if last or len(room.roster) <= 1 or not any(r["isHuman"] for r in room.roster):
            return self._show_over(room)
        room.index += 1
        self._start_round(room)

    def _show_over(self, room: Room) -> None:
        self._cancel(room)
        self._stop_sim(room)
        room.round_host = None
        winners = room.roster if len(room.roster) <= 1 or room.index == len(room.plan) - 1 else []
        winner_ids = {w["id"] for w in winners}
        here = {p.id for p in room.players}
        standings = []
        for pid, res in room.results.items():
            standings.append({"id": pid, **room.names.get(pid, {"name": "?", "color": PALETTE[0]}),
                              "reached": len(res), "won": pid in winner_ids, "left": pid not in here})
        standings.sort(key=lambda s: (not s["won"], s["left"], -s["reached"]))
        base = {"t": "show_over", "winners": winners, "standings": standings}
        for p in room.players:
            mine = room.results.get(p.id)
            you = {"played": mine is not None}
            if mine:
                you.update(self._save(p, mine, room.plan, p.id in winner_ids, room.trusted_show))
                you["records"] = room.records.get(p.id, []) + you["records"]
            p.send({**base, "you": you})
        room.phase = "lobby"
        room.plan, room.roster, room.results, room.round_msg = [], [], {}, None
        room.index = 0
        if room.public and room.players:
            self._schedule_public(room, QUICK_WAIT)
        room.broadcast(room.state())
        self._publish(room)

    def _save_round(self, conn: Conn, res: dict, index: int, plan: list[dict], trusted: bool):
        """Save a round's personal best and, for rounds the server ran itself
        (so nobody's browser could have edited the result), its XP.
        Returns (new records, XP summary or None)."""
        if self.db is None or not conn.player_id:
            return [], None
        pid = conn.player_id

        def save(p):
            progression.refresh_challenges(p, pid, _utcnow())
            xp = progression.award_round(p, pid, index, res, plan) if trusted else None
            return rules.round_records(p, res), xp
        try:
            out, _ = self.db.update_profile(pid, save)
            return out
        except Exception:  # a storage hiccup must never stop the show
            log.exception("Could not save a round result")
            return [], None

    def _save(self, conn: Conn, rounds: list[dict], plan: list[dict], won: bool, trusted: bool = False) -> dict:
        """Add a finished show to this player's own stats and personal bests
        (and, if the server ran every round, its XP bonus)."""
        out = {"won": won, "reached": len(rounds), "score": rules.score_show(rounds, plan), "records": []}
        try:
            checked = rules.validate_rounds(rounds, plan)
        except ValueError:
            return out  # show cut short (everyone else left): nothing to save
        if self.db is None or not conn.player_id:
            return out
        pid = conn.player_id

        def save(p):
            progression.refresh_challenges(p, pid, _utcnow())
            xp = progression.award_show(p, pid, checked, plan, won) if trusted else None
            return rules.apply_results(p, checked, plan), xp
        try:
            ((out["score"], out["records"]), out["xp"]), profile = self.db.update_profile(pid, save)
            out["profile"] = profile_view(profile)
        except Exception:  # a storage hiccup must never stop the show
            log.exception("Could not save a show result")
        return out

    # ------------------------------------------------------------ leaving

    def disconnect(self, conn: Conn) -> None:
        with self.lock:
            if conn.owner is not None:  # a host's game worker went away
                if conn.owner.sim is conn:
                    conn.owner.sim = None
                return
            if self.players.get(conn.id) is conn:
                del self.players[conn.id]
            room = conn.room
            if not room:
                return
            conn.room = None
            if conn in room.players:
                room.players.remove(conn)
            if not room.players:
                self._cancel(room)
                self._stop_sim(room)
                self.rooms.pop(room.code, None)
                self._safe(self.directory.release, room.code)
                return
            was_host = room.host is conn
            if was_host:
                room.host = room.players[0]
            ran_round = room.round_host is conn
            in_round = any(r["id"] == conn.id for r in room.roster)
            room.roster = [r for r in room.roster if r["id"] != conn.id]
            room.broadcast(room.state())
            self._publish(room)
            if room.phase == "round" and ran_round:
                # The browser running the round is gone: start it again on another.
                who = "The host" if was_host else f"{conn.name}, whose device was running the round,"
                room.broadcast({"t": "notice", "message": f"{who} left: restarting the round."})
                self._start_round(room)
            elif room.phase == "round" and in_round:
                if room.round_host is None and room.sim is not None:
                    room.sim.left(conn.id)
                else:
                    self._to_round(room).send({"t": "left", "id": conn.id})
            if was_host and not ran_round:
                room.broadcast({"t": "notice", "message": f"{room.host.name} is the new host."})

    # ------------------------------------------------------------ timers

    def _later(self, room: Room, seconds: float, fn) -> None:
        self._cancel(room)
        room.gen += 1
        gen = room.gen
        room.pending = (gen, fn)
        if not self.use_timers:
            return

        def fire():
            with self.lock:
                if room.gen == gen and self.rooms.get(room.code) is room:
                    room.pending = None
                    fn(room)

        room.timer = threading.Timer(seconds, fire)
        room.timer.daemon = True
        room.timer.start()

    def _cancel(self, room: Room) -> None:
        if room.timer:
            room.timer.cancel()
            room.timer = None
        room.pending = None

    def reap(self, now: float | None = None) -> list[Conn]:
        """Remove players whose connection dropped and didn't come back in time,
        and players whose browser has gone silent (lost Wi-Fi, laptop closed)."""
        now = time.monotonic() if now is None else now
        gone = []
        with self.lock:
            for room in list(self.rooms.values()):
                for p in list(room.players):
                    dropped = getattr(p, "dropped_at", None)
                    grace = HOST_RESUME_GRACE if room.round_host is p else RESUME_GRACE
                    if (dropped is not None and now - dropped > grace) or now - getattr(p, "last_seen", now) > IDLE_TIMEOUT:
                        gone.append(p)
            for p in gone:
                self.disconnect(p)
        return gone

    def advance(self, code: str) -> None:
        """Tests: run the room's pending timer now."""
        with self.lock:
            room = self.rooms[code]
            pending = getattr(room, "pending", None)
            if pending:
                room.pending = None
                pending[1](room)


def init_multiplayer(app) -> Lobby:
    """Add the /ws endpoint that browsers connect to for multiplayer."""
    from flask_sock import ConnectionClosed, Sock

    from . import identity

    # No library pings: they'd be written from another thread (see Conn). The
    # browser sends its own heartbeat instead and reap() drops silent ones.
    app.config.setdefault("SOCK_SERVER_OPTIONS", {"ping_interval": None, "max_message_size": 1 << 20})
    sims = None
    if app.config.get("SERVER_SIM", True):
        from . import simhost
        if simhost.available():
            sims = simhost.SimPool(app.config.get("SIM_LANES"))
    from .directory import make_directory
    lobby = Lobby(db=app.extensions["wobble_db"], sims=sims, directory=make_directory(app.config.get("REDIS_URL")))
    lobby.analytics = app.extensions.get("wobble_analytics")
    app.extensions["wobble_lobby"] = lobby
    sock = Sock(app)
    sockets: dict[Conn, object] = {}

    def reaper():
        beat = 0
        while True:
            time.sleep(1)
            beat += 1
            if beat % 5 == 0:
                lobby.heartbeat()
            for conn in lobby.reap():
                conn.close(wait=True)
                ws = sockets.get(conn)
                try:
                    ws.close()
                except Exception:  # already gone (or never opened): nothing left to close
                    log.debug("Closing a dropped connection failed", exc_info=True)

    threading.Thread(target=reaper, daemon=True, name="wobble-reaper").start()

    @sock.route("/ws")
    def ws_endpoint(ws):
        try:  # send small messages immediately instead of bundling them (up to ~40 ms)
            ws.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except (AttributeError, OSError):
            pass
        conn = Conn(ws.send, identity.resolve(create=False))
        sockets[conn] = ws
        try:
            while True:
                data = ws.receive()
                if isinstance(data, str):
                    lobby.handle(conn, data)
        except ConnectionClosed:
            pass
        finally:
            sockets.pop(conn, None)
            lobby.drop(conn)       # keeps their place for a moment in case they reconnect
            conn.close(wait=True)  # stop writing before flask-sock closes the socket

    return lobby
