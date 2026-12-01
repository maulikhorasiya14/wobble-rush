// Player input: keyboard, mouse, the on-screen touch controls (touch.js) and
// gamepads. Jump and dive presses are buffered briefly so a press just before
// landing still counts.
/** Default keys for each action (players can change them in Settings → Controls). */
export const DEFAULT_KEYS = {
  up: ["KeyW", "ArrowUp"], down: ["KeyS", "ArrowDown"], left: ["KeyA", "ArrowLeft"], right: ["KeyD", "ArrowRight"],
  jump: ["Space"], dive: ["ShiftLeft", "KeyE"],
  grab: ["KeyQ"],   // hold to grab, tap to shove (also the left mouse button in play)
};
export const ACTIONS = Object.keys(DEFAULT_KEYS);
const DIRS = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] };
// The two Shift, Ctrl and Alt keys count as one.
const SAME = { ShiftRight: "ShiftLeft", ControlRight: "ControlLeft", AltRight: "AltLeft" };
const norm = (code) => SAME[code] || code;

/** A key's name for buttons and hints ("W", "Space", "Left Shift", "↑"). */
export function keyName(code) {
  if (!code) return "";
  const named = { Space: "Space", ShiftLeft: "Shift", ControlLeft: "Ctrl", AltLeft: "Alt", Enter: "Enter", Tab: "Tab",
    ArrowUp: "\u2191", ArrowDown: "\u2193", ArrowLeft: "\u2190", ArrowRight: "\u2192", Backquote: "`", Minus: "-", Equal: "=",
    BracketLeft: "[", BracketRight: "]", Semicolon: ";", Quote: "'", Comma: ",", Period: ".", Slash: "/", Backslash: "\\" };
  if (named[code]) return named[code];
  if (/^Key[A-Z]$/.test(code)) return code.slice(3);
  if (/^Digit\d$/.test(code)) return code.slice(5);
  if (/^Numpad/.test(code)) return `Num ${code.slice(6)}`;
  return code;
}
const BUFFER = 0.1;

// Gamepad (standard mapping): A jumps, B or X dives, Y or RT grabs, Start pauses,
// the left stick or d-pad moves, the right stick looks around, LB / RB switch who you watch.
const PAD_DEAD = 0.2;
const PAD_LOOK = 900;          // camera "mouse pixels" per second at full tilt
const PAD = { A: 0, B: 1, X: 2, Y: 3, LB: 4, RB: 5, RT: 7, START: 9, UP: 12, DOWN: 13, LEFT: 14, RIGHT: 15 };
const FAKE_EVENT = { preventDefault() {}, repeat: false, target: null };

function deadzone(v) {
  return Math.abs(v) < PAD_DEAD ? 0 : Math.sign(v) * (Math.abs(v) - PAD_DEAD) / (1 - PAD_DEAD);
}

export class Input {
  constructor() {
    this.down = new Set();
    this.jumpT = 0;
    this.diveT = 0;
    this.enabled = false;
    this.onKey = null; // optional (code) => void for menus
    this.intent = { mx: 0, my: 0, jump: false, dive: false, grab: false, usedJump: false, usedDive: false };
    this.setBindings(DEFAULT_KEYS);
    this.mouseGrab = false;    // left button held while the mouse is captured
    this.touchGrab = false;    // the on-screen GRAB button
    this.padGrab = false;
    this.stick = [0, 0];       // touch joystick, -1..1 on each axis
    this.pad = [0, 0];         // gamepad left stick / d-pad
    this.padDown = [];         // gamepad buttons held last frame

    window.addEventListener("keydown", (e) => {
      // Typing in a text box (your name, a room code) shouldn't move you; sliders
      // and tick boxes in Settings still let Esc close the screen.
      if (e.target instanceof HTMLInputElement && !["range", "checkbox"].includes(e.target.type)) return;
      if (this.onKey) this.onKey(e.code, e);
      if (!this.enabled) return;
      const action = this.actionOf.get(norm(e.code));
      if (action) e.preventDefault();
      if (e.repeat) return;
      this.down.add(norm(e.code));
      if (action === "jump") this.jumpT = BUFFER;
      if (action === "dive") this.diveT = BUFFER;
    });
    window.addEventListener("keyup", (e) => this.down.delete(norm(e.code)));

    // Mouse look: counts while the mouse is captured (pointer lock) or while
    // dragging with a button held down.
    this.lookX = 0;
    this.lookY = 0;
    this.wheel = 0;
    window.addEventListener("mousemove", (e) => {
      if (!this.enabled) return;
      if (document.pointerLockElement || e.buttons) {
        this.lookX += e.movementX || 0;
        this.lookY += e.movementY || 0;
      }
    });
    window.addEventListener("wheel", (e) => { if (this.enabled) this.wheel += e.deltaY; }, { passive: true });
    window.addEventListener("mousedown", (e) => { if (e.button === 0 && this.enabled && document.pointerLockElement) this.mouseGrab = true; });
    window.addEventListener("mouseup", (e) => { if (e.button === 0) this.mouseGrab = false; });
    window.addEventListener("blur", () => { this.down.clear(); this.mouseGrab = this.touchGrab = false; });
  }

  /** Use these keys: {action: [code, code?]}. */
  setBindings(keys) {
    this.keys = {};
    this.actionOf = new Map();
    for (const a of ACTIONS) {
      this.keys[a] = (keys?.[a] || DEFAULT_KEYS[a]).filter(Boolean).map(norm).slice(0, 2);
      for (const c of this.keys[a]) this.actionOf.set(c, a);
    }
  }

  held(action) {
    return this.keys[action].some((c) => this.down.has(c));
  }

  // ---- touch controls (touch.js) ----
  setStick(x, y) { this.stick = [x, y]; }
  pressJump() { if (this.enabled) this.jumpT = BUFFER; }
  pressDive() { if (this.enabled) this.diveT = BUFFER; }
  setGrab(on) { this.touchGrab = !!on && this.enabled; }
  addLook(dx, dy) {
    if (!this.enabled) return;
    this.lookX += dx;
    this.lookY += dy;
  }

  /**
   * Read the first connected gamepad. Call once per frame, in menus too: A and
   * Start act like Space and Esc there, so the round cards work from the sofa.
   */
  poll(dt) {
    const pads = navigator.getGamepads ? navigator.getGamepads() : [];
    const gp = [...pads].find((p) => p && p.connected);
    if (!gp) { this.pad = [0, 0]; this.padDown = []; this.padGrab = false; return; }
    const held = (i) => !!gp.buttons[i]?.pressed;
    const pressed = (i) => held(i) && !this.padDown[i];
    const key = (code) => this.onKey?.(code, FAKE_EVENT);

    let x = deadzone(gp.axes[0] || 0), y = deadzone(gp.axes[1] || 0);
    if (held(PAD.LEFT)) x = -1;
    if (held(PAD.RIGHT)) x = 1;
    if (held(PAD.UP)) y = -1;
    if (held(PAD.DOWN)) y = 1;
    this.pad = [x, y];

    if (this.enabled) {
      if (pressed(PAD.A)) this.jumpT = BUFFER;
      if (pressed(PAD.B) || pressed(PAD.X)) this.diveT = BUFFER;
      this.padGrab = held(PAD.Y) || held(PAD.RT);
      this.lookX += deadzone(gp.axes[2] || 0) * PAD_LOOK * dt;
      this.lookY += deadzone(gp.axes[3] || 0) * PAD_LOOK * dt;
    } else if (pressed(PAD.A)) {
      key("Space");
    }
    if (pressed(PAD.START)) key("Escape");
    if (pressed(PAD.LB) || (!this.enabled && pressed(PAD.LEFT))) key("ArrowLeft");
    if (pressed(PAD.RB) || (!this.enabled && pressed(PAD.RIGHT))) key("ArrowRight");
    this.padDown = gp.buttons.map((b) => b.pressed);
  }

  /** Movement + actions for one simulation step. */
  step(dt) {
    let mx = 0, my = 0;
    for (const [dir, [dx, dy]] of Object.entries(DIRS)) {
      if (this.held(dir)) { mx += dx; my += dy; }
    }
    const it = this.intent;
    if (it.usedJump) this.jumpT = 0;
    if (it.usedDive) this.diveT = 0;
    it.usedJump = it.usedDive = false;
    if (mx || my) {
      it.mx = Math.sign(mx);
      it.my = Math.sign(my);
    } else {
      // Analog: how far the stick is pushed sets how fast you run.
      const [ax, ay] = this.stick[0] || this.stick[1] ? this.stick : this.pad;
      it.mx = ax;
      it.my = ay;
    }
    it.jump = this.jumpT > 0;
    it.dive = this.diveT > 0 && !it.jump;
    it.grab = this.mouseGrab || this.touchGrab || this.padGrab || this.held("grab");
    this.jumpT = Math.max(0, this.jumpT - dt);
    this.diveT = Math.max(0, this.diveT - dt);
    return it;
  }

  /** Mouse movement and wheel since the last call: [dx, dy, wheel]. */
  takeLook() {
    const out = [this.lookX, this.lookY, this.wheel];
    this.lookX = this.lookY = this.wheel = 0;
    return out;
  }

  reset() {
    this.down.clear();
    this.stick = [0, 0];
    this.jumpT = this.diveT = 0;
    this.lookX = this.lookY = this.wheel = 0;
    this.mouseGrab = this.touchGrab = this.padGrab = false;
  }
}
