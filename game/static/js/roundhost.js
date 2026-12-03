// Runs one multiplayer round: bots, obstacles and the rules, with every
// person's character placed where their own browser says it is.
//
// The same code runs in two places: on the game server (game/simhost.py runs
// it in an embedded JavaScript engine, so no player's device has to) and, as a
// fallback, in the room host's browser (hostworker.js).
import { makeSnapshot, OWN_FIELDS, RemoteTrack, SHARED_EVENTS, SNAP_EVERY } from "./netsync.js";
import { World } from "./world.js";

const STEP = 1 / 120;
const UNSUPPORTED_LIMIT = 1.5; // seconds standing on nothing before it counts as cheating

export class RoundHost {
  /** m: {level, physics, roster, qualify, countdown, index, seed}; now: seconds. */
  constructor(m, now) {
    this.world = new World(m.level, m.physics, m.roster, {
      qualify: m.qualify, countdown: m.countdown, multiplayer: true, seed: m.seed,
      external: m.roster.filter((r) => r.isHuman).map((r) => r.id),
    });
    this.index = m.index;
    this.acc = 0;
    this.snapT = 0;
    this.afterEnd = 0;
    this.events = [];
    this.reported = false;
    this.done = false;
    this.last = now;
    this.tracks = new Map();
    this.steps = 0;       // simulation steps run (for performance monitoring)
  }

  /** A player's browser reported where its character is. */
  state(m, now) {
    if (!Array.isArray(m.s)) return;
    let track = this.tracks.get(m.id);
    if (!track) this.tracks.set(m.id, (track = new RemoteTrack()));
    track.push(m.at, m.s, m.ev, now);
  }

  left(id) {
    this.world.dropPlayer(id);
  }

  /** Move every person's character to where their (smoothed) reports say. */
  _applyTracks(now, dt) {
    const w = this.world;
    for (const [id, track] of this.tracks) {
      const b = w.bodies.find((q) => q.id === id);
      const got = track.sample(now);
      if (!b || !got || b.eliminated) continue;
      for (const f of OWN_FIELDS) b[f] = got.body[f];
      if (got.body.eliminated) w.eliminate(b);
      for (const e of got.events.slice(0, 12)) {
        if (e && SHARED_EVENTS.has(e.type)) w.events.push({ ...e, id });
      }
      this._checkGround(b, dt);
    }
  }

  /**
   * Only this simulation knows which tiles have crumbled and where the moving
   * platforms are right now. Someone standing on nothing for well over the
   * delay their reports arrive with isn't playing fair (or has lost touch):
   * they're out.
   */
  _checkGround(b, dt) {
    const w = this.world;
    if (w.status !== "running" || b.falling || b.eliminated || b.hidden || b.finished || b.z > 0 || w.onFloor(b.x, b.y)) {
      b.unsupported = 0;
      return;
    }
    b.unsupported = (b.unsupported || 0) + dt;
    if (b.unsupported > UNSUPPORTED_LIMIT) {
      w.eliminate(b);
      b.hidden = true;   // (the player's own browser only takes "out" from the host with this)
      w.events.push({ type: "unfair", id: b.id, x: b.x, y: b.y });
    }
  }

  /**
   * Advance to `now` (seconds). Returns the messages to send: snapshots (as
   * text, ready to pass on) and, once, the round's result.
   */
  tick(now) {
    const out = [];
    if (this.done) return out;
    const w = this.world;
    const dt = Math.min(0.25, Math.max(0, now - this.last));
    this.last = now;
    this._applyTracks(now, dt);
    // Nobody left racing: hurry the bots along.
    const ff = w.status === "running" && !w.bodies.some((b) => b.isHuman && !b.finished && !b.eliminated);
    this.acc += dt * (ff ? 3 : 1);
    let n = 0;
    while (this.acc >= STEP && n < 240) {
      w.update(STEP);
      this.acc -= STEP;
      n++;
    }
    this.steps += n;
    for (const e of w.events) this.events.push(e);
    w.events.length = 0;
    this.snapT += dt;
    const ended = w.status === "ended";
    if (this.snapT >= SNAP_EVERY || (ended && !this.reported)) {
      this.snapT -= SNAP_EVERY;
      if (this.snapT > SNAP_EVERY) this.snapT = 0;
      out.push(JSON.stringify(makeSnapshot(w, this.index, this.events, now)));
      this.events = [];
    }
    if (ended && !this.reported) {
      this.reported = true;
      out.push(JSON.stringify({ t: "round_end", index: this.index, qualified: w.result.qualified, results: w.result.players }));
    }
    if (ended) {
      this.afterEnd += dt;
      if (this.afterEnd > 3) this.done = true; // a few more snapshots so everyone sees the finish
    }
    return out;
  }
}
