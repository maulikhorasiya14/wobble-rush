// Player input: keyboard, mouse, the on-screen touch controls (touch.js) and
// gamepads. Jump and dive presses are buffered briefly so a press just before
// landing still counts.
const MOVE = {
  ArrowUp: [0, -1], KeyW: [0, -1],
  ArrowDown: [0, 1], KeyS: [0, 1],
  ArrowLeft: [-1, 0], KeyA: [-1, 0],
  ArrowRight: [1, 0], KeyD: [1, 0],
};
const JUMP = new Set(["Space"]);
const DIVE = new Set(["ShiftLeft", "ShiftRight", "KeyE"]);
const GRAB = new Set(["KeyQ"]);           // hold to grab, tap to shove (also the left mouse button in play)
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
      if (MOVE[e.code] || JUMP.has(e.code) || DIVE.has(e.code) || GRAB.has(e.code)) e.preventDefault();
      if (e.repeat) return;
      this.down.add(e.code);
      if (JUMP.has(e.code)) this.jumpT = BUFFER;
      if (DIVE.has(e.code)) this.diveT = BUFFER;
    });
    window.addEventListener("keyup", (e) => this.down.delete(e.code));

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
    for (const code of this.down) {
      const m = MOVE[code];
      if (m) { mx += m[0]; my += m[1]; }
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
    it.grab = this.mouseGrab || this.touchGrab || this.padGrab || [...GRAB].some((c) => this.down.has(c));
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
