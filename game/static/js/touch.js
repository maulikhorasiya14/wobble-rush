// On-screen controls for phones and tablets: a floating joystick on the left half
// of the screen, Jump and Dive buttons on the right, and dragging anywhere else on
// the right half swings the camera. It feeds the same Input object as the keyboard.
//
// The controls show while a touch device is in play. Using a keyboard hides them
// and touching the screen brings them back, so a touchscreen laptop or a tablet
// with a keyboard works either way.

const STICK_RADIUS = 56;      // px the knob can travel from the centre
const LOOK_SCALE = 1.6;       // a finger drag turns the camera a bit more than a mouse

export function isTouchFirst() {
  return matchMedia("(pointer: coarse)").matches;
}

export class TouchControls {
  /**
   * @param {import("./input.js").Input} input
   * @param {{ pause: () => void, watch: (dir: number) => void }} actions
   */
  constructor(input, actions) {
    this.input = input;
    this.actions = actions;
    this.touchMode = isTouchFirst();
    this.stickId = null;
    this.lookId = null;
    this.visible = false;

    const root = document.createElement("div");
    root.id = "touch";
    root.className = "hidden";
    root.innerHTML = `
      <div class="t-stick hidden"><div class="t-knob"></div></div>
      <button class="t-btn t-jump" aria-label="Jump">JUMP</button>
      <button class="t-btn t-dive" aria-label="Dive">DIVE</button>
      <button class="t-btn t-grab" aria-label="Grab (hold) or shove (tap)">GRAB</button>
      <div class="t-top">
        <button class="t-small t-full" aria-label="Full screen">&#x26F6;</button>
        <button class="t-small t-pause" aria-label="Pause">II</button>
      </div>
      <div class="t-watch hidden">
        <button class="t-small" data-dir="-1" aria-label="Watch previous player">&#9664;</button>
        <span>Watching</span>
        <button class="t-small" data-dir="1" aria-label="Watch next player">&#9654;</button>
      </div>`;
    document.body.appendChild(root);
    this.root = root;
    this.stick = root.querySelector(".t-stick");
    this.knob = root.querySelector(".t-knob");
    this.watchBar = root.querySelector(".t-watch");
    this.fullBtn = root.querySelector(".t-full");

    // Buttons react on touchstart (no 300 ms click delay, works while the
    // other thumb is on the joystick).
    const press = (sel, fn) => root.querySelector(sel).addEventListener("touchstart", (e) => {
      e.preventDefault();
      e.stopPropagation();
      fn();
    }, { passive: false });
    press(".t-jump", () => input.pressJump());
    press(".t-dive", () => input.pressDive());
    press(".t-pause", () => actions.pause());
    // Grab is held: on while the finger stays on the button.
    const grab = root.querySelector(".t-grab");
    press(".t-grab", () => { input.setGrab(true); grab.classList.add("held"); });
    const ungrab = (e) => { e.preventDefault(); input.setGrab(false); grab.classList.remove("held"); };
    grab.addEventListener("touchend", ungrab);
    grab.addEventListener("touchcancel", ungrab);
    press(".t-full", () => toggleFullscreen());
    for (const b of root.querySelectorAll(".t-watch button")) {
      b.addEventListener("touchstart", (e) => {
        e.preventDefault();
        e.stopPropagation();
        actions.watch(Number(b.dataset.dir));
      }, { passive: false });
    }
    if (!document.fullscreenEnabled) this.fullBtn.classList.add("hidden");

    root.addEventListener("touchstart", (e) => this._start(e), { passive: false });
    root.addEventListener("touchmove", (e) => this._move(e), { passive: false });
    root.addEventListener("touchend", (e) => this._end(e));
    root.addEventListener("touchcancel", (e) => this._end(e));

    // Any touch anywhere switches to touch mode; a key press during play leaves it.
    window.addEventListener("touchstart", () => { this.touchMode = true; }, { passive: true, capture: true });
    window.addEventListener("keydown", (e) => {
      if (this.visible && !(e.target instanceof HTMLInputElement)) this.touchMode = false;
    });
    window.addEventListener("blur", () => this._release());
  }

  /** Called every frame: show the controls only while they can be used. */
  update({ playing, canMove, watching }) {
    const show = this.touchMode && playing;
    if (show !== this.visible) {
      this.visible = show;
      this.root.classList.toggle("hidden", !show);
      document.body.classList.toggle("touch-play", show);
      if (!show) this._release();
    }
    // Knocked out or finished: no stick or buttons, but you can still look and watch.
    if (this.root.classList.contains("no-move") === !!canMove) {
      this.root.classList.toggle("no-move", !canMove);
      if (!canMove) this._release();
    }
    this.watchBar.classList.toggle("hidden", !watching);
    if (document.fullscreenEnabled) this.fullBtn.classList.toggle("hidden", !!document.fullscreenElement);
  }

  _start(e) {
    e.preventDefault();
    const half = innerWidth / 2;
    for (const t of e.changedTouches) {
      if (t.clientX < half && this.stickId === null && !this.root.classList.contains("no-move")) {
        this.stickId = t.identifier;
        this.ox = t.clientX;
        this.oy = t.clientY;
        this.stick.style.left = `${t.clientX}px`;
        this.stick.style.top = `${t.clientY}px`;
        this.stick.classList.remove("hidden");
        this._setStick(0, 0);
      } else if (t.clientX >= half && this.lookId === null) {
        this.lookId = t.identifier;
        this.lx = t.clientX;
        this.ly = t.clientY;
      }
    }
  }

  _move(e) {
    e.preventDefault();
    for (const t of e.changedTouches) {
      if (t.identifier === this.stickId) {
        let dx = t.clientX - this.ox, dy = t.clientY - this.oy;
        const d = Math.hypot(dx, dy);
        if (d > STICK_RADIUS) {
          // Drag past the edge: the stick follows your thumb.
          this.ox += (dx / d) * (d - STICK_RADIUS);
          this.oy += (dy / d) * (d - STICK_RADIUS);
          this.stick.style.left = `${this.ox}px`;
          this.stick.style.top = `${this.oy}px`;
          dx = t.clientX - this.ox;
          dy = t.clientY - this.oy;
        }
        this._setStick(dx, dy);
      } else if (t.identifier === this.lookId) {
        this.input.addLook((t.clientX - this.lx) * LOOK_SCALE, (t.clientY - this.ly) * LOOK_SCALE);
        this.lx = t.clientX;
        this.ly = t.clientY;
      }
    }
  }

  _end(e) {
    for (const t of e.changedTouches) {
      if (t.identifier === this.stickId) {
        this.stickId = null;
        this.stick.classList.add("hidden");
        this.input.setStick(0, 0);
      } else if (t.identifier === this.lookId) {
        this.lookId = null;
      }
    }
  }

  _setStick(dx, dy) {
    this.knob.style.transform = `translate(${dx}px, ${dy}px)`;
    // A small dead zone so resting a thumb doesn't creep.
    const d = Math.hypot(dx, dy) / STICK_RADIUS;
    const k = d < 0.15 ? 0 : Math.min(1, (d - 0.15) / 0.75) / Math.max(d, 1e-6);
    this.input.setStick((dx / STICK_RADIUS) * k, (dy / STICK_RADIUS) * k);
  }

  _release() {
    this.stickId = this.lookId = null;
    this.stick.classList.add("hidden");
    this.input.setStick(0, 0);
  }
}

/** Full screen hides the browser bars, which matters a lot on a phone. */
export function toggleFullscreen() {
  if (document.fullscreenElement) { document.exitFullscreen?.(); return; }
  const p = document.documentElement.requestFullscreen?.({ navigationUI: "hide" });
  if (p && p.then) {
    p.then(() => screen.orientation?.lock?.("landscape").catch(() => {})).catch(() => {});
  }
}
