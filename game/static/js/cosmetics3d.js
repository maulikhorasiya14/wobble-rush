// Cosmetics for the 3D characters: hats, body patterns, antenna tips,
// accessories, victory poses and emote bubbles. All original, built from
// simple shapes in code (no asset files). Item ids match game/progression.py.
import * as THREE from "../vendor/three/three.module.min.js";

const TAU = Math.PI * 2;
export const BODY_H = 1.75;

// Shared geometry and materials, made on first use.
const cache = new Map();
function once(key, make) {
  if (!cache.has(key)) cache.set(key, make());
  return cache.get(key);
}
const std = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.45, ...extra });
const mat = (key, color, extra) => once(`m:${key}`, () => std(color, extra));
const GOLD = () => mat("gold", 0xffcc33, { metalness: 0.85, roughness: 0.25 });

function mesh(geo, material, cast = true) {
  const m = new THREE.Mesh(geo, material);
  m.castShadow = cast;
  return m;
}

function shapeGeo(key, draw, depth = 0.08) {
  return once(`s:${key}`, () => {
    const s = new THREE.Shape();
    draw(s);
    const g = new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: true, bevelSize: 0.02, bevelThickness: 0.02, bevelSegments: 2 });
    g.center();
    return g;
  });
}

const starGeo = (r = 0.2) => shapeGeo(`star${r}`, (s) => {
  for (let i = 0; i < 10; i++) {
    const a = -Math.PI / 2 + (i * Math.PI) / 5, rr = i % 2 ? r * 0.45 : r;
    if (i) s.lineTo(Math.cos(a) * rr, Math.sin(a) * rr); else s.moveTo(Math.cos(a) * rr, Math.sin(a) * rr);
  }
});
const heartGeo = () => shapeGeo("heart", (s) => {
  s.moveTo(0, -0.18);
  s.bezierCurveTo(-0.3, 0.02, -0.16, 0.24, 0, 0.1);
  s.bezierCurveTo(0.16, 0.24, 0.3, 0.02, 0, -0.18);
});
const boltGeo = () => shapeGeo("bolt", (s) => {
  s.moveTo(0.05, 0.24); s.lineTo(-0.12, -0.02); s.lineTo(0, -0.02); s.lineTo(-0.06, -0.24);
  s.lineTo(0.13, 0.04); s.lineTo(0.01, 0.04); s.closePath();
});
const moonGeo = () => shapeGeo("moon", (s) => {
  s.absarc(0, 0, 0.18, Math.PI * 0.35, Math.PI * 1.65, false);
  s.absarc(0.08, 0, 0.14, Math.PI * 1.5, Math.PI * 0.5, true);
});

// ---------------------------------------------------------------- hats

/** Each returns {g: Object3D placed relative to the body's base, hidesAntenna}. */
const HATS = {
  party_hat() {
    const g = new THREE.Group();
    const tex = once("t:party", () => stripeTex("#ff5fa2", "#ffd23f"));
    const cone = mesh(once("g:partycone", () => new THREE.ConeGeometry(0.3, 0.62, 24, 1, true)),
      once("m:party", () => new THREE.MeshStandardMaterial({ map: tex, side: THREE.DoubleSide, roughness: 0.5 })));
    cone.position.y = 0.31;
    const pom = mesh(once("g:pom", () => new THREE.SphereGeometry(0.09, 12, 8)), mat("white", 0xffffff));
    pom.position.y = 0.64;
    g.add(cone, pom);
    g.position.y = BODY_H - 0.14;
    g.rotation.z = 0.12;
    return { g, hidesAntenna: true };
  },
  beanie() {
    const g = new THREE.Group();
    const dome = mesh(once("g:beanie", () => new THREE.SphereGeometry(0.56, 24, 12, 0, TAU, 0, Math.PI / 2)), mat("beanie", 0x3f8cff));
    dome.scale.y = 0.75;
    const rim = mesh(once("g:beanierim", () => new THREE.TorusGeometry(0.55, 0.08, 10, 28)), mat("beanierim", 0x2b6bd6));
    rim.rotation.x = Math.PI / 2;
    g.add(dome, rim);
    g.position.y = BODY_H - 0.32;
    return { g, hidesAntenna: false };
  },
  top_hat() {
    const g = new THREE.Group();
    const black = mat("tophat", 0x231a33, { roughness: 0.35 });
    const crown = mesh(once("g:topcrown", () => new THREE.CylinderGeometry(0.33, 0.35, 0.6, 24)), black);
    crown.position.y = 0.32;
    const brim = mesh(once("g:topbrim", () => new THREE.CylinderGeometry(0.58, 0.58, 0.05, 28)), black);
    const band = mesh(once("g:topband", () => new THREE.CylinderGeometry(0.355, 0.355, 0.1, 24)), mat("band", 0xff5757));
    band.position.y = 0.1;
    g.add(crown, brim, band);
    g.position.y = BODY_H - 0.12;
    g.rotation.z = -0.08;
    return { g, hidesAntenna: true };
  },
  propeller() {
    const g = new THREE.Group();
    const cap = mesh(once("g:propcap", () => new THREE.SphereGeometry(0.5, 24, 10, 0, TAU, 0, Math.PI / 2)), mat("propcap", 0xff8c42));
    cap.scale.y = 0.6;
    const stem = mesh(once("g:propstem", () => new THREE.CylinderGeometry(0.03, 0.03, 0.22, 8)), mat("grey", 0x9aa3b5));
    stem.position.y = 0.38;
    const blades = new THREE.Group();
    for (let i = 0; i < 2; i++) {
      const b = mesh(once("g:blade", () => new THREE.BoxGeometry(0.62, 0.02, 0.1)), mat(i ? "bladeA" : "bladeB", i ? 0x40d9ff : 0xffd23f));
      b.rotation.y = i * Math.PI / 2;
      blades.add(b);
    }
    blades.position.y = 0.5;
    blades.userData.spin = 12;
    g.add(cap, stem, blades);
    g.position.y = BODY_H - 0.24;
    return { g, hidesAntenna: true, spinner: blades };
  },
  chef() {
    const g = new THREE.Group();
    const white = mat("chef", 0xfdfdfd, { roughness: 0.7 });
    const band = mesh(once("g:chefband", () => new THREE.CylinderGeometry(0.36, 0.38, 0.26, 24)), white);
    band.position.y = 0.12;
    g.add(band);
    for (let i = 0; i < 5; i++) {
      const puff = mesh(once("g:puff", () => new THREE.SphereGeometry(0.2, 14, 10)), white);
      const a = (i / 5) * TAU;
      puff.position.set(Math.cos(a) * 0.2, 0.38, Math.sin(a) * 0.2);
      g.add(puff);
    }
    const top = mesh(once("g:puff", () => new THREE.SphereGeometry(0.2, 14, 10)), white);
    top.position.y = 0.48;
    g.add(top);
    g.position.y = BODY_H - 0.16;
    return { g, hidesAntenna: true };
  },
  viking() {
    const g = new THREE.Group();
    const helm = mesh(once("g:helm", () => new THREE.SphereGeometry(0.58, 24, 12, 0, TAU, 0, Math.PI / 2)), mat("steel", 0xb8c2d6, { metalness: 0.7, roughness: 0.3 }));
    helm.scale.y = 0.7;
    const band = mesh(once("g:helmband", () => new THREE.TorusGeometry(0.57, 0.05, 8, 28)), GOLD());
    band.rotation.x = Math.PI / 2;
    g.add(helm, band);
    for (const side of [-1, 1]) {
      const horn = mesh(once("g:horn", () => new THREE.ConeGeometry(0.1, 0.5, 12)), mat("horn", 0xfff3d6));
      horn.position.set(side * 0.55, 0.28, 0);
      horn.rotation.z = -side * 0.9;
      g.add(horn);
    }
    g.position.y = BODY_H - 0.38;
    return { g, hidesAntenna: false };
  },
  flower_crown() {
    const g = new THREE.Group();
    const ring = mesh(once("g:vine", () => new THREE.TorusGeometry(0.42, 0.04, 8, 28)), mat("vine", 0x3ddc97));
    ring.rotation.x = Math.PI / 2;
    g.add(ring);
    const colors = [0xff5fa2, 0xffd23f, 0xb47cff, 0xffffff];
    for (let i = 0; i < 8; i++) {
      const f = mesh(once("g:bloom", () => new THREE.SphereGeometry(0.08, 10, 8)), mat(`bloom${i % 4}`, colors[i % 4]));
      const a = (i / 8) * TAU;
      f.position.set(Math.cos(a) * 0.42, 0.03, Math.sin(a) * 0.42);
      g.add(f);
    }
    g.position.y = BODY_H - 0.24;
    return { g, hidesAntenna: false };
  },
  halo() {
    const g = new THREE.Group();
    const ring = mesh(once("g:halo", () => new THREE.TorusGeometry(0.32, 0.05, 10, 32)),
      mat("haloMat", 0xfff1a8, { emissive: 0xffd23f, emissiveIntensity: 0.9 }), false);
    ring.rotation.x = Math.PI / 2;
    g.add(ring);
    g.position.y = BODY_H + 0.78;
    g.userData.bob = true;
    return { g, hidesAntenna: false };
  },
  cowboy() {
    const g = new THREE.Group();
    const tan = mat("tan", 0xc8894a, { roughness: 0.7 });
    const brim = mesh(once("g:cowbrim", () => new THREE.CylinderGeometry(0.78, 0.78, 0.05, 32)), tan);
    brim.scale.z = 0.85;
    const crown = mesh(once("g:cowcrown", () => new THREE.CylinderGeometry(0.3, 0.38, 0.38, 20)), tan);
    crown.position.y = 0.2;
    const band = mesh(once("g:cowband", () => new THREE.CylinderGeometry(0.37, 0.385, 0.08, 20)), mat("cowband", 0x5b3a1e));
    band.position.y = 0.06;
    g.add(brim, crown, band);
    g.position.y = BODY_H - 0.16;
    g.rotation.x = 0.08;
    return { g, hidesAntenna: true };
  },
  cone() {
    const g = new THREE.Group();
    const tex = once("t:cone", () => stripeTex("#ff7a1a", "#ffffff", 4));
    const c = mesh(once("g:trafficcone", () => new THREE.ConeGeometry(0.34, 0.8, 24)),
      once("m:cone", () => new THREE.MeshStandardMaterial({ map: tex, roughness: 0.5 })));
    c.position.y = 0.4;
    const base = mesh(once("g:conebase", () => new THREE.BoxGeometry(0.72, 0.06, 0.72)), mat("conebase", 0xff7a1a));
    g.add(c, base);
    g.position.y = BODY_H - 0.14;
    g.rotation.z = 0.15;
    return { g, hidesAntenna: true };
  },
};

// ---------------------------------------------------------------- patterns

function canvasTex(w, h, paint) {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  paint(c.getContext("2d"), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 4;
  return t;
}

function stripeTex(a, b, n = 6) {
  return canvasTex(64, 128, (g, w, h) => {
    for (let i = 0; i < n * 2; i++) {
      g.fillStyle = i % 2 ? b : a;
      g.fillRect(0, (i * h) / (n * 2), w, h / (n * 2) + 1);
    }
  });
}

const shade = (hex, k) => {
  const c = new THREE.Color(hex);
  return `#${(k > 0 ? c.lerp(new THREE.Color(0xffffff), k) : c.multiplyScalar(1 + k)).getHexString()}`;
};

/** Painters for each body pattern: the character's colour plus a lighter/darker accent. */
const PATTERNS = {
  stripes: (g, w, h, base) => {
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    g.fillStyle = shade(base, 0.5);
    for (let i = 0; i < 8; i++) g.fillRect(0, (i * h) / 8, w, h / 18);
  },
  spots: (g, w, h, base) => {
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    g.fillStyle = shade(base, 0.6);
    for (let r = 0; r < 6; r++) for (let c = 0; c < 8; c++) {
      g.beginPath();
      g.arc(((c + (r % 2) * 0.5) * w) / 8, ((r + 0.5) * h) / 6, w / 34, 0, TAU);
      g.fill();
    }
  },
  stars: (g, w, h, base) => {
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    g.fillStyle = "#fff6c2";
    g.font = `${w / 10}px sans-serif`;
    g.textAlign = "center";
    for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) g.fillText("★", ((c + (r % 2) * 0.5) * w) / 6, ((r + 0.7) * h) / 5);
  },
  zigzag: (g, w, h, base) => {
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    g.strokeStyle = shade(base, -0.35);
    g.lineWidth = w / 40;
    for (let r = 0; r < 5; r++) {
      g.beginPath();
      for (let i = 0; i <= 16; i++) g.lineTo((i * w) / 16, ((r + 0.5) * h) / 5 + (i % 2 ? 1 : -1) * h / 28);
      g.stroke();
    }
  },
  checker: (g, w, h, base) => {
    for (let r = 0; r < 8; r++) for (let c = 0; c < 8; c++) {
      g.fillStyle = (r + c) % 2 ? base : shade(base, 0.55);
      g.fillRect((c * w) / 8, (r * h) / 8, w / 8 + 1, h / 8 + 1);
    }
  },
  galaxy: (g, w, h, base) => {
    const grd = g.createLinearGradient(0, 0, 0, h);
    grd.addColorStop(0, "#1b0f45");
    grd.addColorStop(0.5, shade(base, -0.45));
    grd.addColorStop(1, "#1b0f45");
    g.fillStyle = grd; g.fillRect(0, 0, w, h);
    let seed = 7;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    for (let i = 0; i < 90; i++) {
      g.fillStyle = `rgba(255,255,255,${0.4 + rnd() * 0.6})`;
      g.fillRect(rnd() * w, rnd() * h, 1 + rnd() * 2, 1 + rnd() * 2);
    }
  },
  swirl: (g, w, h, base) => {
    g.fillStyle = "#ffffff"; g.fillRect(0, 0, w, h);
    g.fillStyle = base;
    for (let i = 0; i < 6; i++) {
      g.beginPath();
      g.moveTo((i * w) / 6, 0);
      g.lineTo((i * w) / 6 + w / 12, 0);
      g.lineTo((i * w) / 6 + w / 12 + w / 3, h);
      g.lineTo((i * w) / 6 + w / 3, h);
      g.fill();
    }
  },
};

/** A body material for this colour and pattern (shared between characters). */
export function patternMaterial(color, pattern) {
  return once(`pat:${pattern}:${color}`, () => {
    const tex = canvasTex(256, 256, (g, w, h) => PATTERNS[pattern](g, w, h, color));
    tex.repeat.set(2, 1);
    return new THREE.MeshPhysicalMaterial({ map: tex, roughness: 0.38, clearcoat: 0.7, clearcoatRoughness: 0.25 });
  });
}

// ---------------------------------------------------------------- antenna tips

const TIPS = {
  star_tip: () => mesh(starGeo(0.2), mat("tipstar", 0xffe066, { emissive: 0xffb000, emissiveIntensity: 0.5 })),
  heart_tip: () => mesh(heartGeo(), mat("tipheart", 0xff4d7a, { emissive: 0xff2050, emissiveIntensity: 0.35 })),
  flower_tip() {
    const g = new THREE.Group();
    for (let i = 0; i < 5; i++) {
      const p = mesh(once("g:petal", () => new THREE.SphereGeometry(0.08, 10, 8)), mat("petal", 0xff8fc7));
      const a = (i / 5) * TAU;
      p.position.set(Math.cos(a) * 0.1, Math.sin(a) * 0.1, 0);
      g.add(p);
    }
    g.add(mesh(once("g:pistil", () => new THREE.SphereGeometry(0.07, 10, 8)), mat("pistil", 0xffd23f)));
    return g;
  },
  bolt_tip: () => mesh(boltGeo(), mat("tipbolt", 0xffe14d, { emissive: 0xffc400, emissiveIntensity: 0.6 })),
  gem_tip: () => mesh(once("g:gem", () => new THREE.OctahedronGeometry(0.16)), mat("gem", 0x5ef2ff, { metalness: 0.2, roughness: 0.05, emissive: 0x1aa6c4, emissiveIntensity: 0.4 })),
  moon_tip: () => mesh(moonGeo(), mat("moon", 0xfff3b0, { emissive: 0xffd86b, emissiveIntensity: 0.55 })),
};

// ---------------------------------------------------------------- accessories

const ACCESSORIES = {
  glasses() {
    const g = new THREE.Group();
    const frame = mat("frame", 0x231a33);
    for (const side of [-1, 1]) {
      const r = mesh(once("g:lens", () => new THREE.TorusGeometry(0.17, 0.03, 8, 24)), frame, false);
      r.position.set(side * 0.27, 1.18, -0.86);
      g.add(r);
    }
    const bridge = mesh(once("g:bridge", () => new THREE.BoxGeometry(0.2, 0.03, 0.03)), frame, false);
    bridge.position.set(0, 1.2, -0.87);
    g.add(bridge);
    return g;
  },
  monocle() {
    const g = new THREE.Group();
    const r = mesh(once("g:lens", () => new THREE.TorusGeometry(0.17, 0.03, 8, 24)), GOLD(), false);
    r.position.set(0.27, 1.18, -0.86);
    const chain = mesh(once("g:chain", () => new THREE.CylinderGeometry(0.01, 0.01, 0.5, 6)), GOLD(), false);
    chain.position.set(0.42, 0.95, -0.8);
    chain.rotation.z = 0.4;
    g.add(r, chain);
    return g;
  },
  bow_tie() {
    const g = new THREE.Group();
    const m = mat("bow", 0xff3b6b);
    for (const side of [-1, 1]) {
      const w = mesh(once("g:bowwing", () => new THREE.ConeGeometry(0.13, 0.24, 4)), m, false);
      w.rotation.z = side * Math.PI / 2;
      w.position.set(side * 0.13, 0, 0);
      g.add(w);
    }
    g.add(mesh(once("g:knot", () => new THREE.SphereGeometry(0.06, 10, 8)), m, false));
    g.position.set(0, 0.6, -0.86);
    return g;
  },
  scarf() {
    const g = new THREE.Group();
    const m = mat("scarf", 0xff5757, { roughness: 0.8 });
    const ring = mesh(once("g:scarf", () => new THREE.TorusGeometry(0.8, 0.12, 10, 32)), m);
    ring.rotation.x = Math.PI / 2;
    ring.scale.set(1, 1, 0.8);
    const tail = mesh(once("g:scarftail", () => new THREE.BoxGeometry(0.2, 0.55, 0.08)), m);
    tail.position.set(0.35, -0.25, -0.78);
    tail.rotation.z = 0.2;
    g.add(ring, tail);
    g.position.y = 0.72;
    return g;
  },
  headphones() {
    const g = new THREE.Group();
    const band = mesh(once("g:hpband", () => new THREE.TorusGeometry(0.78, 0.05, 8, 24, Math.PI)), mat("hp", 0x2a2440));
    band.position.y = 0.95;
    g.add(band);
    for (const side of [-1, 1]) {
      const cup = mesh(once("g:hpcup", () => new THREE.CylinderGeometry(0.2, 0.2, 0.14, 18)), mat("hpcup", 0x40d9ff));
      cup.rotation.z = Math.PI / 2;
      cup.position.set(side * 0.82, 0.95, 0);
      g.add(cup);
    }
    return g;
  },
  cape() {
    const g = new THREE.Group();
    const cape = mesh(once("g:cape", () => {
      const geo = new THREE.PlaneGeometry(1.3, 1.3, 6, 6);
      const p = geo.attributes.position;
      for (let i = 0; i < p.count; i++) p.setZ(i, Math.pow(p.getX(i), 2) * 0.35);
      geo.computeVertexNormals();
      return geo;
    }), mat("cape", 0xb5172f, { side: THREE.DoubleSide, roughness: 0.7 }));
    cape.position.set(0, 0.75, 0.82);
    cape.rotation.x = 0.18;
    g.add(cape);
    g.userData.cape = cape;
    return g;
  },
  backpack() {
    const g = new THREE.Group();
    const pack = mesh(once("g:pack", () => new THREE.CapsuleGeometry(0.32, 0.3, 4, 12)), mat("pack", 0x3ddc97));
    pack.scale.z = 0.6;
    pack.position.set(0, 0.85, 0.82);
    const flap = mesh(once("g:flap", () => new THREE.BoxGeometry(0.5, 0.18, 0.1)), mat("flap", 0x26a874));
    flap.position.set(0, 1.08, 1.0);
    g.add(pack, flap);
    return g;
  },
};

// ---------------------------------------------------------------- dressing

/**
 * Put a look ({hat, pattern, tip, accessory}) on a character built by
 * render3d's buildCharacter. ``color`` is its body colour.
 */
export function dressCharacter(c, look, color) {
  if (!look) return;
  c.look = look;
  c.extras = [];
  const hat = look.hat && HATS[look.hat]?.();
  if (hat) {
    c.pivot.add(hat.g);
    c.hat = hat.g;
    if (hat.hidesAntenna) c.antenna.visible = false;
    if (hat.spinner) c.extras.push((dt) => { hat.spinner.rotation.y += dt * 12; });
    if (hat.g.userData.bob) {
      const y0 = hat.g.position.y;
      c.extras.push((dt, t) => { hat.g.position.y = y0 + Math.sin(t * 2.2) * 0.05; hat.g.rotation.y = t * 0.6; });
    }
  }
  if (look.pattern && PATTERNS[look.pattern]) {
    c.body.material = patternMaterial(color, look.pattern);
  }
  const tip = look.tip && TIPS[look.tip]?.();
  if (tip) {
    c.tip.visible = false;
    tip.position.copy(c.tip.position);
    c.antenna.add(tip);
    c.extras.push((dt, t) => { tip.rotation.y = t * 1.6; });
  }
  const acc = look.accessory && ACCESSORIES[look.accessory]?.();
  if (acc) {
    c.pivot.add(acc);
    const cape = acc.userData.cape;
    if (cape) c.extras.push((dt, t, speed) => { cape.rotation.x = 0.18 + Math.min(1, speed / 230) * 0.7 + Math.sin(t * 6) * 0.05; });
  }
}

/** Per-frame touches (spinning propellers, bobbing halos, flapping capes). */
export function updateCosmetics(c, dt, t, speed = 0) {
  if (c.extras) for (const f of c.extras) f(dt, t, speed);
}

// ---------------------------------------------------------------- poses

/** Hold a victory pose (after animateCharacter has set the usual pose). t: seconds into it. */
export function poseCharacter(c, pose, t) {
  const [al, ar] = c.arms;
  c.tumble.rotation.set(0, 0, 0);
  c.tumble.quaternion.identity();
  switch (pose) {
    case "spin_pose":
      c.root.rotation.y += t * 6;
      al.rotation.set(0, 0, -1.4);
      ar.rotation.set(0, 0, 1.4);
      c.pivot.position.y = Math.abs(Math.sin(t * 6)) * 0.1;
      break;
    case "flex_pose":
      al.rotation.set(0, 0, -2.4 + Math.sin(t * 5) * 0.15);
      ar.rotation.set(0, 0, 2.4 - Math.sin(t * 5) * 0.15);
      c.pivot.scale.set(1.05, 0.98 + Math.sin(t * 5) * 0.03, 1.05);
      break;
    case "dance_pose": {
      const s = Math.sin(t * 7);
      c.tumble.rotation.z = s * 0.2;
      al.rotation.set(0, 0, -1.2 - s * 0.9);
      ar.rotation.set(0, 0, 1.2 - s * 0.9);
      c.pivot.position.y = Math.abs(Math.cos(t * 7)) * 0.15;
      break;
    }
    case "flip_pose": {
      const k = (t % 2.2) / 0.9;
      if (k < 1) {
        c.tumble.rotation.x = -k * TAU;
        c.pivot.position.y = Math.sin(k * Math.PI) * 1.1;
      }
      al.rotation.set(0, 0, -2.6);
      ar.rotation.set(0, 0, 2.6);
      break;
    }
    case "bow_pose": {
      const k = Math.min(1, (t % 3) / 0.6);
      c.tumble.rotation.x = -0.75 * Math.sin(k * Math.PI);
      al.rotation.set(0.4, 0, -0.5);
      ar.rotation.set(-1.2, 0, 0.9);
      break;
    }
    default: // wave_pose
      al.rotation.set(0, 0, -0.35);
      ar.rotation.set(0, 0, 2.5 + Math.sin(t * 9) * 0.45);
      c.pivot.position.y = Math.abs(Math.sin(t * 4.5)) * 0.06;
  }
}

// ---------------------------------------------------------------- emotes

const EMOTE_GLYPHS = {
  wave: "\u{1F44B}", cheer: "\u{1F389}", laugh: "\u{1F602}", cry: "\u{1F62D}", heart: "\u{1F496}",
  angry: "\u{1F624}", dizzy: "\u{1F635}", gg: "GG", shrug: "\u{1F937}",
};

function bubbleTexture(id) {
  return once(`emote:${id}`, () => canvasTex(128, 128, (g, w, h) => {
    g.fillStyle = "rgba(255,255,255,0.95)";
    g.beginPath();
    g.arc(w / 2, h / 2 - 6, 50, 0, TAU);
    g.fill();
    g.beginPath();
    g.moveTo(w / 2 - 12, h - 26); g.lineTo(w / 2 + 12, h - 26); g.lineTo(w / 2, h - 6);
    g.fill();
    const glyph = EMOTE_GLYPHS[id] || "?";
    g.font = glyph.length <= 2 && /[A-Z]/.test(glyph) ? "700 52px Fredoka, sans-serif" : "60px sans-serif";
    g.fillStyle = "#6c3bff";
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillText(glyph, w / 2, h / 2 - 4);
  }));
}

/** Pop an emote bubble over a character for a couple of seconds. */
export function showEmote(c, id, now) {
  if (!c.emote) {
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ depthTest: false, transparent: true }));
    sprite.renderOrder = 11;
    c.root.add(sprite);
    c.emote = { sprite, id: null, start: 0 };
  }
  c.emote.sprite.material.map = bubbleTexture(id);
  c.emote.sprite.material.needsUpdate = true;
  c.emote.id = id;
  c.emote.start = now;
}

export const EMOTE_TIME = 2.4;

/** Animate an active emote: the bubble pops in and floats; the body reacts. */
export function updateEmote(c, now) {
  const e = c.emote;
  c.pivot.rotation.z = 0;
  if (!e || !e.id) return;
  const t = now - e.start;
  if (t > EMOTE_TIME) { e.sprite.visible = false; e.id = null; return; }
  e.sprite.visible = true;
  const pop = t < 0.18 ? t / 0.18 : t > EMOTE_TIME - 0.25 ? (EMOTE_TIME - t) / 0.25 : 1;
  const s = 1.3 * Math.max(0.01, pop) * (1 + Math.sin(Math.min(1, t / 0.3) * Math.PI) * 0.15);
  e.sprite.scale.set(s, s, 1);
  e.sprite.position.y = BODY_H + (c.tag ? 2.45 : 0.45) + t * 0.12;
  const [al, ar] = c.arms;
  if (e.id === "wave") ar.rotation.set(0, 0, 2.5 + Math.sin(t * 12) * 0.5);
  else if (e.id === "cheer" || e.id === "gg") { al.rotation.set(0, 0, -2.7); ar.rotation.set(0, 0, 2.7); c.pivot.position.y += Math.abs(Math.sin(t * 8)) * 0.25; }
  else if (e.id === "laugh") c.pivot.rotation.z = Math.sin(t * 20) * 0.06;
  else if (e.id === "cry") { al.rotation.set(-2.2, 0, -0.6); ar.rotation.set(-2.2, 0, 0.6); }
  else if (e.id === "angry") c.pivot.position.y += Math.abs(Math.sin(t * 16)) * 0.08;
  else if (e.id === "dizzy") c.pivot.rotation.z = Math.sin(t * 6) * 0.15;
  else if (e.id === "shrug") { al.rotation.set(0, 0, -1.2); ar.rotation.set(0, 0, 1.2); }
  else if (e.id === "heart") c.pivot.scale.multiplyScalar(1 + Math.sin(t * 10) * 0.04);
}
