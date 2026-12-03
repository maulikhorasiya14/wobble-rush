// Computer-controlled players. Each bot has a skill (0..1) that affects speed,
// reaction time and how cleanly it times its jumps.
const TAU = Math.PI * 2;
const OFFSETS = [0, -0.3, 0.3, -0.6, 0.6, -1.0, 1.0, -1.5, 1.5];
const PROBES = [24, 48, 80];

export function makeBrain(skill) {
  return {
    skill,
    think: 0,
    dx: 0,
    dy: -1,
    offset: Math.random() * 2 - 1,
    lead: 0.25,
    target: null,
    angPref: Math.random() * TAU,
    best: Infinity,
    stuckT: 0,
    panicT: 0,
    waitT: 0,
    engaged: false,
  };
}

export function botIntent(b, w, dt) {
  const it = moveIntent(b, w, dt);
  it.grab = grabIntent(b, w, it, dt);
  return it;
}

/**
 * Grabbing: chase tail holders in Ribbon Rumble, tangle with opponents near
 * the ball in Goal Rush, and now and then shove someone in the way. Held bots
 * wriggle (jump) to break free.
 */
function grabIntent(b, w, it, dt) {
  const br = b.brain, P = w.P;
  if (P.grab_reach === undefined || w.level.no_grab || w.status !== "running") return false;
  if (b.heldBy) {
    if (b.z <= 0 && Math.random() < (1.5 + br.skill * 3) * dt) it.jump = true;
    return false;
  }
  if (b.grab) return w.time < (br.holdUntil || 0);
  if (b.grabCd > 0 || b.stun > 0 || b.z > 0 || b.diving || b.finished) return false;
  const reach = 2 * w.R + P.grab_reach - 4;
  for (const o of w.bodies) {
    if (o === b || o.eliminated || o.hidden || o.falling || o.finished || o.heldBy || o.grabImm > 0) continue;
    const dx = o.x - b.x, dy = o.y - b.y, d = Math.hypot(dx, dy);
    if (d > reach || (dx * b.fx + dy * b.fy) / (d || 1) < 0.5) continue;
    let rate = 0, hold = 0.12;   // grabs per second while someone's in reach; a short hold is a shove
    if (w.game === "tag") {
      if (o.tail && !b.tail && o.immune <= 0) { rate = 6 + br.skill * 10; hold = 0.6; }
    } else if (w.type === "team") {
      if (o.team !== b.team && w.ball && Math.hypot(o.x - w.ball.x, o.y - w.ball.y) < 170) {
        rate = 0.8 + br.skill;
        hold = Math.random() < 0.5 ? 0.12 : 0.7;
      }
    } else {
      rate = 0.12 + br.skill * 0.12;   // races and survival: the odd cheeky shove
      if (Math.random() < 0.3) hold = 0.5 + Math.random() * 0.6;
    }
    if (rate && Math.random() < rate * dt) {
      br.holdUntil = w.time + hold;
      return true;
    }
  }
  return false;
}

function moveIntent(b, w, dt) {
  const br = b.brain;
  const it = { mx: 0, my: 0, jump: false, dive: false };
  if (b.stun > 0 || b.falling) return it;

  // Human-like slips in races: clumsy bots sometimes trip...
  const L = w.level;
  if (L.bot_stumble && b.z <= 0 && Math.random() < L.bot_stumble * (1 - br.skill) * dt) {
    b.stun = 0.6;
    b.hitT = 0.2;
    w.events.push({ type: "bump", id: b.id, x: b.x, y: b.y, dx: b.fx, dy: b.fy });
    return it;
  }
  // ...or zone out for a moment (deadly on crumbling tiles).
  if (L.bot_dawdle && br.waitT <= 0 && b.z <= 0 && Math.random() < L.bot_dawdle * (1 - br.skill) * dt) {
    br.waitT = 0.25 + Math.random() * 0.45;
  }
  // ...and some wait for a spinning bar to pass instead of jumping it.
  if (br.waitT > 0) {
    br.waitT -= dt;
    return it;
  }

  trackStuck(b, w, br, dt);
  br.think -= dt;
  if (br.think <= 0) {
    br.think = (w.tiles || w.movers.length ? 0.05 : 0.1) + (1 - br.skill) * 0.15 + Math.random() * 0.06;
    // Timing noise: worse bots jump too early or too late more often.
    br.lead = 0.24 + (Math.random() - 0.5) * (0.08 + (1 - br.skill) * 0.3);
    steer(b, w, br);
  }
  it.mx = br.dx;
  it.my = br.dy;

  // On tiles, aim straight at the chosen neighbour and brake on top of it.
  const t = br.target;
  if (w.tiles && t && t.state !== "gone" && br.panicT <= 0) {
    const dx = t.x - b.x, dy = t.y - b.y, d = Math.hypot(dx, dy);
    if (d < 10) { it.mx = 0; it.my = 0; } else if (d < 90) {
      const k = Math.min(1, d / 45); // slow down on arrival
      it.mx = (dx / d) * k;
      it.my = (dy / d) * k;
    }
  }

  if (br.jumpNow && b.z <= 0 && !b.diving) {
    br.jumpNow = false;
    it.jump = true;
    return it;
  }
  if (br.diveBall && b.z <= 0 && !b.diving) { br.diveBall = false; it.dive = true; return it; }
  // Tag: dive at a tail holder who's just out of reach.
  if (w.game === "tag" && !b.tail && b.z <= 0 && !b.diving) {
    for (const h of w.bodies) {
      if (!h.tail || h.immune > 0 || h.eliminated || h.falling) continue;
      const dx = h.x - b.x, dy = h.y - b.y, d = Math.hypot(dx, dy);
      if (d > 30 && d < 80 && (dx * b.fx + dy * b.fy) / d > 0.85 && Math.random() < 0.3 + br.skill * 0.5) { it.dive = true; return it; }
    }
  }
  // A laser that's on (or about to be), or a bridge that isn't out yet: wait for it.
  if (b.z <= 0 && !b.diving && waitAhead(b, w)) { it.mx = it.my = 0; br.stuckT = Math.min(br.stuckT, 1); return it; }
  if (b.z <= 0 && !b.diving) {
    const bar = spinnerThreat(b, w, br);
    if (bar && L.bot_hesitation && !br.engaged) {
      br.engaged = true;
      if (Math.random() < L.bot_hesitation * (1.2 - br.skill)) {
        br.waitT = 0.4 + Math.random() * 0.8;
        it.mx = it.my = 0;
        return it;
      }
    }
    if (!bar) br.engaged = false;
    if (bar || gapAhead(b, w, br) || logAhead(b, w, br) || ledgeAhead(b, w)) it.jump = true;
  } else if (b.z > 0 && !b.diving && b.vz < 60 && shouldDive(b, w)) {
    it.dive = true;
  }
  return it;
}

function liftHeight(e, t) {   // same as elevatorHeight in world.js
  const f = ((((t + (e.phase || 0)) / e.period) % 1) + 1) % 1;
  const ease = (x) => 0.5 - 0.5 * Math.cos(Math.PI * x);
  const u = f < 0.3 ? 0 : f < 0.5 ? ease((f - 0.3) / 0.2) : f < 0.8 ? 1 : 1 - ease((f - 0.8) / 0.2);
  return e.z0 + (e.z1 - e.z0) * u;
}

function inRect(o, x, y) { return x >= o.x && x <= o.x + o.w && y >= o.y && y <= o.y + o.h; }

/** Elevators: board only while it's down at your level; ride it until the ledge ahead is level. */
function liftWait(b, w, ux, uy) {
  const lifts = w.level.elevators;
  if (!lifts || !lifts.length) return false;
  const feet = b.gz + b.z;
  const on = lifts.find((e) => inRect(e, b.x, b.y));
  for (const d of [24, 44]) {
    const x = b.x + ux * d, y = b.y + uy * d;
    const e = lifts.find((q) => inRect(q, x, y));
    if (on && e !== on) {
      const top = w.surfaceTop(x, y);
      return top !== null && Math.abs(top - feet) > 12;   // not up (or down) to that ledge yet
    }
    if (!on && e) {
      const now = liftHeight(e, w.time), soon = liftHeight(e, w.time + 0.3);
      return Math.abs(now - feet) > 8 || Math.abs(soon - feet) > 13;
    }
  }
  return false;
}

function waitAhead(b, w) {
  const sp = Math.hypot(b.vx, b.vy);
  const ux = sp > 20 ? b.vx / sp : b.fx, uy = sp > 20 ? b.vy / sp : b.fy;
  if (liftWait(b, w, ux, uy)) return true;
  const tall = w.spinners.some((s) => s.tall);
  if (!w.bridges.length && !tall && !w.zones.some((z) => z.type === "laser" || z.type === "stomper")) return false;
  for (const d of [24, 44, 64]) {
    const x = b.x + ux * d, y = b.y + uy * d;
    for (const z of w.zones) {
      if ((z.type === "laser" || z.type === "stomper") && (z.active || z.soon) && x >= z.x && x <= z.x + z.w && y >= z.y - 6 && y <= z.y + z.h + 6) return true;
    }
    for (const br of w.bridges) {
      if (x >= br.x && x <= br.x + br.w && y >= br.y && y <= br.y + br.h) return !br.on || br.warn > 0.5;
    }
    // Turnstiles: don't step into the circle while an arm is about to sweep that spot.
    if (tall && d === 44) {
      for (const s of w.spinners) {
        if (!s.tall) continue;
        const dx = x - s.x, dy = y - s.y, r = Math.hypot(dx, dy);
        if (r > s.arm + w.R || r < (s.hub || 0)) continue;
        if (Math.hypot(b.x - s.x, b.y - s.y) <= s.arm + w.R) continue;   // already inside: keep going
        const ang = Math.atan2(dy, dx), aw = Math.abs(s.omega) || 1;
        for (let k = 0; k < s.arms; k++) {
          let diff = ((ang - (s.angle + (k * Math.PI * 2) / s.arms)) * Math.sign(s.omega || 1)) % (Math.PI * 2);
          if (diff < 0) diff += Math.PI * 2;
          if (diff / aw < 0.55) return true;
        }
      }
    }
  }
  return false;
}

/** A step too high to walk up but low enough to jump (and pull yourself) onto, just ahead. */
function ledgeAhead(b, w) {
  if (!w.vertical) return false;
  const sp = Math.hypot(b.vx, b.vy);
  const ux = sp > 20 ? b.vx / sp : b.fx, uy = sp > 20 ? b.vy / sp : b.fy;
  const feet = b.gz + b.z;
  for (const d of [18, 34, 52]) {
    const top = w.surfaceTop(b.x + ux * d, b.y + uy * d);
    if (top !== null && top > feet + 14) return top <= feet + 88;
  }
  return false;
}

function trackStuck(b, w, br, dt) {
  if (w.type !== "race") return;
  if (b.y < br.best - 20) {
    br.best = b.y;
    br.stuckT = 0;
  } else {
    br.stuckT += dt;
  }
  if (br.stuckT > 2.5) {
    br.stuckT = 0;
    br.best = b.y;
    br.offset = Math.random() * 2 - 1;
    br.panicT = 0.5;
    // Wander off in a random forward-ish direction, but never straight off an edge.
    let a = -Math.PI / 2;
    for (let k = 0; k < 8; k++) {
      const c = -Math.PI / 2 + (Math.random() - 0.5) * 2.2;
      if (w.safeAt(b.x + Math.cos(c) * 40, b.y + Math.sin(c) * 40, 0.2)) { a = c; break; }
    }
    br.dx = Math.cos(a);
    br.dy = Math.sin(a);
  }
}

function goalPoint(b, w, br) {
  const L = w.level;
  if (w.game === "tag") return tagGoal(b, w, br);
  if (w.game === "stars") return starGoal(b, w, br);
  if (w.game === "ball") return ballGoal(b, w, br);
  if (w.game === "paint") return paintGoal(b, w, br);
  if (w.game === "recall") return recallGoal(b, w, br);
  if (w.type === "race") {
    // Trust tiles: once a safe tile in the next row up is known, head straight for it.
    if (w.ghosts.length) {
      let best = null;
      for (const g of w.ghosts) {
        if (g.kind !== "trust" || !g.known || g.st === 2) continue;
        const gy = g.y + g.h / 2, ahead = b.y - gy;
        if (ahead < 25 || ahead > 220) continue;
        if (!best || ahead < best.ahead) best = { x: g.x + g.w / 2, y: gy, ahead };
      }
      if (best) return { x: best.x, y: best.y };
    }
    for (const wp of L.waypoints || []) {
      if (wp.y < b.y - 30) {
        // Several separate lanes (e.g. balance beams): each bot keeps to its own.
        if (wp.lanes) return { x: wp.lanes[Math.min(wp.lanes.length - 1, Math.floor(((br.offset + 1) / 2) * wp.lanes.length))], y: wp.y };
        return { x: wp.x + br.offset * wp.spread, y: wp.y };
      }
    }
    return { x: L.bounds.w / 2, y: L.finish_y - 200 };
  }
  if (w.tiles) {
    // Stand on a tile while it crumbles, then hop to a fresh neighbour.
    const t = br.target;
    const onIt = t && w.tileAt(b.x, b.y) === t;
    // Leave early enough to reach the next tile: crossing takes longer on big tiles.
    const cross = w.tiles.cfg.pitch / (w.P.max_speed * b.speedMul);
    const leaveAt = Math.min(w.tiles.cfg.crack_time * 0.85, 0.15 + cross * 0.5 + Math.random() * 0.1);
    const doomed = !t || t.state === "gone" || (t.state === "crack" && t.t < (onIt ? leaveAt : 0.55));
    if (doomed) br.target = pickTile(b, w);
    if (br.target) {
      const here = w.tileAt(b.x, b.y) === br.target;
      return { x: br.target.x, y: br.target.y, hold: here };
    }
    return { x: w.tiles.cx, y: w.tiles.cy };
  }
  const A = L.arena;
  const rr = w.arenaR * 0.5;
  let gx = A.x + Math.cos(br.angPref) * rr, gy = A.y + Math.sin(br.angPref) * rr;
  if (Math.hypot(gx - b.x, gy - b.y) < 30) br.angPref += 0.8 + Math.random();
  br.angPref += (Math.random() - 0.5) * 0.3;
  return { x: gx, y: gy };
}

// ---- party rounds

function others(b, w) {
  return w.bodies.filter((o) => o !== b && !o.eliminated && !o.hidden && !o.falling);
}

/** Keep a point on the arena (away from the edge). */
function inArena(w, x, y, k = 0.72) {
  const A = w.level.arena;
  if (!A) return { x, y };
  const dx = x - A.x, dy = y - A.y, d = Math.hypot(dx, dy), max = w.arenaR * k;
  return d <= max ? { x, y } : { x: A.x + (dx / d) * max, y: A.y + (dy / d) * max };
}

function tagGoal(b, w, br) {
  const os = others(b, w);
  if (b.tail) {
    // Run away from whoever is closing in, curving round the arena.
    let fx = 0, fy = 0;
    for (const o of os) {
      if (o.tail) continue;
      const dx = b.x - o.x, dy = b.y - o.y, d = Math.hypot(dx, dy) || 1;
      if (d < 280) { fx += (dx / d) * (280 - d); fy += (dy / d) * (280 - d); }
    }
    const A = w.level.arena;
    if (!fx && !fy) {
      br.angPref += 0.05;
      return inArena(w, A.x + Math.cos(br.angPref) * w.arenaR * 0.5, A.y + Math.sin(br.angPref) * w.arenaR * 0.5);
    }
    // Sideways a little, so we circle instead of running straight off the edge.
    const n = Math.hypot(fx, fy);
    const side = br.offset > 0 ? 1 : -1;
    const ux = fx / n - (fy / n) * 0.6 * side, uy = fy / n + (fx / n) * 0.6 * side;
    return inArena(w, b.x + ux * 140, b.y + uy * 140, 0.75);
  }
  let best = null, bd = Infinity;
  for (const o of os) {
    if (!o.tail) continue;
    const d = Math.hypot(o.x - b.x, o.y - b.y) + (o.immune > 0 ? 150 : 0);
    if (d < bd) { bd = d; best = o; }
  }
  if (!best) return { x: w.level.arena.x, y: w.level.arena.y };
  const lead = Math.min(0.5, bd / 400) * (0.4 + br.skill);
  return inArena(w, best.x + best.vx * lead, best.y + best.vy * lead, 0.9);
}

function starGoal(b, w, br) {
  if (b.finished) return { x: b.x, y: b.y, hold: true };
  const os = others(b, w);
  let best = null, bs = Infinity;
  for (const st of w.stars) {
    const d = Math.hypot(st.x - b.x, st.y - b.y);
    let crowd = 0;
    for (const o of os) if (Math.hypot(o.x - st.x, o.y - st.y) < d * 0.7) crowd++;
    const score = d + crowd * 90 - st.v * 70 + (st.id === br.star ? -60 : 0);
    if (score < bs) { bs = score; best = st; }
  }
  if (!best) return { x: w.level.bounds.w / 2 + br.offset * 80, y: w.level.bounds.h / 2 };
  br.star = best.id;
  return { x: best.x, y: best.y };
}

function ballGoal(b, w, br) {
  const B = w.ball, cfg = w.level.ball, R = w.R;
  const midY = (cfg.mouth[0] + cfg.mouth[1]) / 2;
  const attackRight = b.team === 0;
  const ex = attackRight ? cfg.goal_x[1] + 60 : cfg.goal_x[0] - 60;
  const ox = attackRight ? cfg.goal_x[0] : cfg.goal_x[1];
  // Some players hang back and guard their goal while the ball is far away.
  const ballOurHalf = attackRight ? B.x < (cfg.goal_x[0] + cfg.goal_x[1]) / 2 : B.x > (cfg.goal_x[0] + cfg.goal_x[1]) / 2;
  if (br.offset < -0.72 && !ballOurHalf) {
    return { x: ox + (B.x - ox) * 0.25, y: midY + (B.y - midY) * 0.5 };
  }
  let ux = ex - B.x, uy = midY - B.y;
  const n = Math.hypot(ux, uy) || 1;
  ux /= n; uy /= n;
  const back = B.r + R + 10;
  const sx = B.x - ux * back, sy = B.y - uy * back;          // the spot to push from
  const along = (b.x - B.x) * ux + (b.y - B.y) * uy;          // < 0: we're behind the ball
  if (along < -B.r * 0.4 && Math.hypot(b.x - sx, b.y - sy) < B.r) {
    // Lined up behind it: run it toward their goal (and dive at it when close to the goal).
    if (Math.abs(ex - B.x) < 380 && Math.random() < 0.08 * (0.5 + br.skill)) br.diveBall = true;
    return { x: B.x + ux * 60, y: B.y + uy * 60 };
  }
  if (along > -B.r * 0.4) {
    // We're on the wrong side: go round the ball, not through it.
    const px = -uy, py = ux, side = ((b.x - B.x) * px + (b.y - B.y) * py) >= 0 ? 1 : -1;
    return { x: B.x + px * side * (B.r + R + 30) - ux * B.r * 0.5, y: B.y + py * side * (B.r + R + 30) - uy * B.r * 0.5 };
  }
  return { x: sx, y: sy };
}

function paintGoal(b, w, br) {
  const t = br.target;
  if (!t || w.paint[t.i] === b.team || Math.hypot(t.x - b.x, t.y - b.y) < 20 || Math.random() < 0.02) {
    let best = null, bs = Infinity;
    for (const q of w.tiles.list) {
      if (w.paint[q.i] === b.team) continue;
      const d = Math.hypot(q.x - b.x, q.y - b.y);
      if (d > 320 || d < 30) continue;
      const score = d + Math.random() * 90 - (w.paint[q.i] >= 0 ? 25 : 0);
      if (score < bs) { bs = score; best = q; }
    }
    br.target = best || w.tiles.list[Math.floor(Math.random() * w.tiles.list.length)];
  }
  return { x: br.target.x, y: br.target.y };
}

function recallGoal(b, w, br) {
  const st = w.recallState(w.time);
  if (st.phase === "call" || st.phase === "drop") {
    if (br.recallCycle !== st.cycle) {
      br.recallCycle = st.cycle;
      // Better players remember more often; the rest guess.
      const remember = Math.random() < 0.3 + br.skill * 0.6;
      const pool = w.tiles.list.filter((t) => !remember || st.colors[t.i] === st.called);
      pool.sort((a, c) => Math.hypot(a.x - b.x, a.y - b.y) - Math.hypot(c.x - b.x, c.y - b.y));
      br.target = pool[Math.floor(Math.random() * Math.min(3, pool.length))];
    }
    if (br.target) return { x: br.target.x, y: br.target.y, hold: Math.hypot(br.target.x - b.x, br.target.y - b.y) < 12 };
  }
  br.target = null;
  const cx = w.tiles.cx, cy = w.tiles.cy;
  if (Math.hypot(b.x - cx, b.y - cy) > 230) return { x: cx + br.offset * 100, y: cy };
  return { x: b.x, y: b.y, hold: true };
}

function pickTile(b, w) {
  const cfg = w.tiles.cfg;
  const cx = w.tiles.cx, cy = w.tiles.cy;
  const sp = Math.hypot(b.vx, b.vy) || 1;
  // Neighbour offsets: 6 directions on a hex grid, 8 on a square one.
  const dirs = w.tiles.hex
    ? [0, 1, 2, 3, 4, 5].map((k) => [Math.cos((k * Math.PI) / 3) * cfg.pitch, Math.sin((k * Math.PI) / 3) * cfg.pitch])
    : [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]].map(([a, b2]) => [a * cfg.pitch, b2 * cfg.pitch]);
  const others = w.bodies.filter((o) => o !== b && !o.eliminated && !o.falling);
  let best = null, bestScore = -Infinity;
  for (const t of w.tiles.list) {
    if (t.state !== "solid") continue;
    const d = Math.hypot(t.x - b.x, t.y - b.y);
    if (d < 20 || d > 260) continue;
    let n = 0;
    for (const [ox, oy] of dirs) {
      const o = w.tileAt(t.x + ox, t.y + oy);
      if (o && o.state === "solid") n++;
    }
    let blocked = 0;
    for (let f = 20; f < d; f += 20) {
      if (!w.safeAt(b.x + ((t.x - b.x) * f) / d, b.y + ((t.y - b.y) * f) / d, f / 200)) blocked = 1;
    }
    let crowd = 0;
    for (const o of others) if (Math.hypot(o.x - t.x, o.y - t.y) < 100) crowd++;
    const forward = ((t.x - b.x) * b.vx + (t.y - b.y) * b.vy) / (d * sp);
    const score = n * 0.5 + forward * 0.3 - d / 60 - Math.hypot(t.x - cx, t.y - cy) / 220
      - crowd * 0.9 - blocked * 2 + Math.random() * 0.4 - (t.worn ? 1.6 : 0);
    if (score > bestScore) { bestScore = score; best = t; }
  }
  return best;
}

function steer(b, w, br) {
  if (br.panicT > 0) { br.panicT -= br.think; return; }
  const goal = goalPoint(b, w, br);
  const distGoal = Math.hypot(goal.x - b.x, goal.y - b.y);
  if (goal.hold && distGoal < 10) { br.dx = 0; br.dy = 0; return; }
  const base = Math.atan2(goal.y - b.y, goal.x - b.x);
  if (w.movers.length && waitForPlatform(b, w, br, base)) return;
  const maxProbe = w.tiles ? Math.max(24, distGoal + 8) : Infinity;
  const A = w.level.arena;
  let best = -Infinity, bestA = base;
  for (const off of OFFSETS) {
    const a = base + off, ca = Math.cos(a), sa = Math.sin(a);
    let s = Math.cos(off) * 1.2;
    let onPad = !!w.padAt(b.x, b.y);
    for (const d of PROBES) {
      if (d > maxProbe) break;
      const px = b.x + ca * d, py = b.y + sa * d;
      const weight = 24 / d;
      const ahead = d / (w.P.max_speed * b.speedMul);
      if (w.padAt(px, py)) { onPad = true; s += 0.2; continue; }
      if (!w.safeAt(px, py, ahead)) {
        if (onPad) break; // the pad will throw us across this gap
        s -= !A && jumpLands(w, b, ca, sa) ? 0.35 : 4 * weight;
        break;
      }
      if (w.solidAt(px, py, d / 200)) s -= 1.6 * weight;
      // Trust tiles: follow tiles already shown to be safe; be wary of untried ones.
      if (w.ghosts.length) {
        const g = w.ghostAt(px, py);
        if (g && g.kind === "trust") s += g.known ? 0.9 * weight : -0.35 * weight;
      }
      if (A) {
        const rr = Math.hypot(px - A.x, py - A.y) / w.arenaR;
        if (rr > 0.78) s -= (rr - 0.78) * 8;
      }
    }
    s += Math.random() * 0.15 * (1.2 - br.skill);
    if (s > best) { best = s; bestA = a; }
  }
  br.dx = Math.cos(bestA);
  br.dy = Math.sin(bestA);
}

/**
 * Gap toward the goal with a moving platform beyond it: stand at the edge and
 * jump once the platform will be under us when we land. Returns true when it
 * has set the bot's movement for this think.
 */
function waitForPlatform(b, w, br, base) {
  const ux = Math.cos(base), uy = Math.sin(base);
  if (w.safeAt(b.x + ux * 34, b.y + uy * 34, 0.15)) return false; // no gap right ahead
  const air = airTime(w.P);
  const target = w.moverAt(b.x + ux * 105, b.y + uy * 105, air) || w.onFloor(b.x + ux * 105, b.y + uy * 105);
  if (target && w.safeAt(b.x + ux * 125, b.y + uy * 125, air + 0.1)) {
    br.dx = ux;
    br.dy = uy;
    br.jumpNow = true;
  } else {
    br.dx = 0;
    br.dy = 0;
  }
  return true;
}

function airTime(P, b = null) {
  return (2 * P.jump_speed) / (P.gravity * (b?.lowGrav ? 0.38 : 1));   // low gravity: you float much further
}

function jumpLands(w, b, ux, uy, speed = w.P.max_speed * b.speedMul) {
  const air = airTime(w.P, b);
  const reach = speed * air;
  return w.safeAt(b.x + ux * reach * 0.9, b.y + uy * reach * 0.9, air)
    && w.safeAt(b.x + ux * reach * 1.08, b.y + uy * reach * 1.08, air + 0.1);
}

function gapAhead(b, w, br) {
  if (w.level.arena) return false;
  const sp = Math.hypot(b.vx, b.vy);
  if (sp < 100) return false;
  const ux = b.vx / sp, uy = b.vy / sp;
  const look = w.R * 0.5 + sp * (0.04 + (1 - br.skill) * 0.05 * Math.random());
  if (w.safeAt(b.x + ux * look, b.y + uy * look, look / sp)) return false;
  return jumpLands(w, b, ux, uy, sp);
}

function landingPoint(b, P, vx, vy, vz) {
  const t = (vz + Math.sqrt(vz * vz + 2 * P.gravity * Math.max(0, b.z))) / P.gravity;
  return { x: b.x + vx * t, y: b.y + vy * t };
}

function shouldDive(b, w) {
  const P = w.P;
  const land = landingPoint(b, P, b.vx, b.vy, b.vz);
  if (w.onFloor(land.x, land.y)) return false;
  const sp = P.dive_speed * b.speedMul;
  const dive = landingPoint(b, P, b.fx * sp, b.fy * sp, Math.max(b.vz, P.dive_hop));
  const slide = sp / P.slide_friction;
  return w.safeAt(dive.x, dive.y, 0.5) && w.safeAt(dive.x + b.fx * slide, dive.y + b.fy * slide, 0.8);
}

/** A rolling log about to reach us: time the jump so we're in the air as it passes. */
function logAhead(b, w, br) {
  for (const lg of w.logs) {
    if (b.x < lg.x0 - 10 || b.x > lg.x1 + 10) continue;
    const dist = b.y - lg.y - lg.r - w.R;
    if (dist < -lg.r) continue;
    const t = dist / (lg.speed + Math.max(0, -b.vy));
    if (t < br.lead * 0.9 + 0.05) return true;
  }
  return false;
}

function spinnerThreat(b, w, br) {
  const R = w.R;
  for (const s of w.spinners) {
    const dx = b.x - s.x, dy = b.y - s.y, d = Math.hypot(dx, dy);
    if (d > s.arm + R + 4 || d < (s.hub || 0)) continue;
    const om = s.omega, aw = Math.abs(om);
    if (aw < 0.01) continue;
    const ang = Math.atan2(dy, dx);
    const half = Math.asin(Math.min(1, (R + s.thick / 2) / Math.max(d, 1)));
    for (let k = 0; k < s.arms; k++) {
      const a = s.angle + (k * TAU) / s.arms;
      let diff = ((ang - a) * Math.sign(om)) % TAU;
      if (diff < 0) diff += TAU;
      const t = (diff - half) / aw;
      if (t < br.lead && t > -0.05) return true;
    }
  }
  return false;
}
