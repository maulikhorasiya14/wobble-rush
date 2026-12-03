// Progression in the menus: level and XP bar, the Locker (cosmetics and
// emotes), Challenges, XP gained after rounds and shows, the level-up card and
// the emote bar. The server decides all XP and unlocks (game/progression.py);
// this only shows them.
const $ = (id) => document.getElementById(id);

const TABS = [
  ["hat", "Hats"], ["pattern", "Patterns"], ["tip", "Antenna"], ["accessory", "Extras"], ["pose", "Victory"], ["emote", "Emotes"],
];

export class ProgressUI {
  /** ui: {app, api, showScreen, drawPreview, sfx, celebrate(), sendEmote(id)} */
  constructor(ui) {
    this.ui = ui;
    this.tab = "hat";
    this.pickedEmote = null;
    this.levelQueue = [];
    $("btn-locker").addEventListener("click", () => this.openLocker());
    $("btn-challenges").addEventListener("click", () => this.openChallenges());
    $("btn-levelup").addEventListener("click", () => this._nextLevelUp());
  }

  get app() { return this.ui.app; }
  t(key, fallback, vars) { return this.ui.t ? this.ui.t(key, fallback, vars) : fallback; }
  itemName(c) { return this.t(`item.${c.id}`, c.name); }
  get catalog() { return this.app.data.cosmetics; }
  item(id) { return this.catalog.items.find((c) => c.id === id); }

  /** The look other players see (only items you own). */
  look(profile = this.app.profile) {
    const owned = new Set(profile.owned || []);
    const out = {};
    for (const slot of this.catalog.slots) {
      const id = profile.equipped?.[slot];
      out[slot] = id && owned.has(id) ? id : null;
    }
    return out;
  }

  // ------------------------------------------------------------ menu

  refresh() {
    const p = this.app.profile;
    const L = p.level || { level: 1, into: 0, need: 100 };
    $("lvl-num").textContent = L.level;
    $("xp-fill").style.width = L.need ? `${Math.round((L.into / L.need) * 100)}%` : "100%";
    $("xp-text").textContent = L.need ? `${L.into} / ${L.need} XP` : this.t("xp.max", "Max level!");
    const open = [...(p.board?.daily || []), ...(p.board?.weekly || [])].filter((c) => !c.done).length;
    $("ch-count").textContent = open;
    $("ch-count").classList.toggle("hidden", !open);
    this.renderEmoteBar();
  }

  // ------------------------------------------------------------ locker

  openLocker() {
    this.renderLocker();
    this.ui.showScreen("locker");
    const tick = () => {
      if (this.app.screen !== "locker") return;
      const p = this.app.profile;
      this.ui.drawPreview($("locker-preview"), p.color, false, this.look(), this.tab === "pose" ? p.equipped.pose : null, this._emoteNow);
      this._emoteNow = null;
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  renderLocker() {
    const p = this.app.profile;
    const owned = new Set(p.owned || []);
    const level = p.level?.level || 1;
    $("locker-level").textContent = this.t("locker.level", "Level {level} · {owned} of {total} unlocked",
      { level, owned: owned.size, total: this.catalog.items.length });
    const tabs = $("locker-tabs");
    tabs.innerHTML = "";
    for (const [kind, label] of TABS) {
      const b = document.createElement("button");
      b.textContent = this.t(`locker.tab.${kind}`, label);
      b.classList.toggle("active", kind === this.tab);
      b.addEventListener("click", () => { this.tab = kind; this.pickedEmote = null; this.renderLocker(); });
      tabs.append(b);
    }
    const grid = $("locker-grid");
    grid.innerHTML = "";
    const isEmote = this.tab === "emote";
    $("emote-slots").classList.toggle("hidden", !isEmote);
    if (isEmote) this._renderEmoteSlots(owned);
    // "Nothing" first for slots you can leave empty.
    if (!isEmote && this.tab !== "pose") grid.append(this._tile({ id: "none", name: this.t("locker.none", "None"), icon: "✕", unlock: {} }, true, p.equipped[this.tab] == null));
    for (const c of this.catalog.items.filter((it) => it.kind === this.tab)) {
      const have = owned.has(c.id);
      const worn = isEmote ? (p.emotes || []).includes(c.id) : p.equipped[this.tab] === c.id;
      grid.append(this._tile(c, have, worn));
    }
    $("locker-note").textContent = isEmote
      ? "Pick an emote, then a slot. Press 1-4 in a round, the lobby or on result cards (on touch screens, tap the emote buttons)."
      : this.tab === "pose" ? "Your victory pose plays when you win a crown." : "";
  }

  _tile(c, have, worn) {
    const b = document.createElement("button");
    b.className = `locker-tile${have ? "" : " locked"}${worn ? " worn" : ""}${this.pickedEmote === c.id ? " picked" : ""}`;
    const icon = document.createElement("span");
    icon.className = "icon";
    icon.textContent = c.icon;
    const name = document.createElement("b");
    name.textContent = c.id === "none" ? c.name : this.itemName(c);
    const how = document.createElement("small");
    how.textContent = have ? (worn ? this.t("locker.equipped", "Equipped") : "")
      : c.unlock.level ? this.t("locker.atLevel", "Level {n}", { n: c.unlock.level }) : this.t("locker.weekly", "Weekly challenge");
    b.append(icon, name, how);
    b.disabled = !have;
    b.addEventListener("click", () => this._pick(c.id === "none" ? { ...c, id: null } : c));
    return b;
  }

  async _pick(c) {
    if (this.tab === "emote") {
      this.pickedEmote = c.id;
      this._emoteNow = c.id;
      this.renderLocker();
      return;
    }
    try {
      this.app.profile = await this.ui.api.equip(this.tab, c.id);
      this.ui.sfx.jump?.();
      this.renderLocker();
      this.ui.onProfile?.();
    } catch (err) { this.ui.showError(err.message); }
  }

  _renderEmoteSlots(owned) {
    const box = $("emote-slots");
    box.innerHTML = "";
    const slots = [...(this.app.profile.emotes || [null, null, null, null])];
    slots.forEach((id, i) => {
      const b = document.createElement("button");
      b.className = "emote-slot";
      const it = id && this.item(id);
      b.innerHTML = `<kbd>${i + 1}</kbd>`;
      const span = document.createElement("span");
      span.textContent = it ? it.icon : "+";
      b.append(span);
      b.title = it ? it.name : "Empty";
      b.addEventListener("click", async () => {
        const next = slots.map((s) => (s === this.pickedEmote ? null : s));
        next[i] = this.pickedEmote && owned.has(this.pickedEmote) ? this.pickedEmote : null;
        try {
          this.app.profile = await this.ui.api.setEmotes(next);
          this.pickedEmote = null;
          this.renderLocker();
          this.refresh();
        } catch (err) { this.ui.showError(err.message); }
      });
      box.append(b);
    });
  }

  // ------------------------------------------------------------ challenges

  openChallenges() {
    const board = this.app.profile.board || { daily: [], weekly: [], resets_in: {} };
    const fill = (list, items) => {
      list.innerHTML = "";
      for (const c of items) {
        const li = document.createElement("li");
        li.className = c.done ? "done" : "";
        const text = document.createElement("span");
        text.textContent = this.t(`ch.${c.id}`, c.text, { goal: c.goal });
        const bar = document.createElement("div");
        bar.className = "xpbar";
        const i = document.createElement("i");
        i.style.width = `${Math.round((c.progress / c.goal) * 100)}%`;
        bar.append(i);
        const reward = document.createElement("small");
        const item = c.item && this.item(c.item);
        reward.textContent = `${c.done ? "✓ " : `${c.progress}/${c.goal} · `}+${c.xp} XP${item ? ` + ${item.icon} ${this.itemName(item)}` : ""}`;
        li.append(text, bar, reward);
        list.append(li);
      }
    };
    fill($("ch-daily"), board.daily);
    fill($("ch-weekly"), board.weekly);
    const fmt = (s) => (s > 86400 ? `${Math.floor(s / 86400)}d ${Math.floor((s % 86400) / 3600)}h` : `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`);
    $("ch-daily-reset").textContent = board.resets_in?.daily ? `· new in ${fmt(board.resets_in.daily)}` : "";
    $("ch-weekly-reset").textContent = board.resets_in?.weekly ? `· new in ${fmt(board.resets_in.weekly)}` : "";
    this.ui.showScreen("challenges");
  }

  // ------------------------------------------------------------ XP gained

  /** Show what a round or show earned (summary from the server) in ``box``. */
  showGain(box, xp) {
    if (!xp) { box.classList.add("hidden"); return; }
    box.innerHTML = "";
    const head = document.createElement("div");
    head.className = "xp-head";
    head.textContent = `+${xp.xp} XP`;
    const lines = document.createElement("ul");
    for (const [label, n] of xp.lines) {
      const li = document.createElement("li");
      li.textContent = `${label} `;
      const b = document.createElement("b");
      b.textContent = `+${n}`;
      li.append(b);
      lines.append(li);
    }
    const bar = document.createElement("div");
    bar.className = "xpbar";
    const fill = document.createElement("i");
    const from = xp.before.need ? xp.before.into / xp.before.need : 1;
    const to = xp.after.need ? xp.after.into / xp.after.need : 1;
    fill.style.width = `${Math.round(from * 100)}%`;
    bar.append(fill);
    const lvl = document.createElement("small");
    lvl.textContent = `Level ${xp.after.level}${xp.after.need ? ` · ${xp.after.into}/${xp.after.need}` : ""}`;
    box.append(head, lines, bar, lvl);
    box.classList.remove("hidden");
    // Fill the bar (to the end and round again on a level up).
    requestAnimationFrame(() => {
      fill.style.transition = "width 0.9s ease";
      fill.style.width = xp.level_up ? "100%" : `${Math.round(to * 100)}%`;
      if (xp.level_up) {
        setTimeout(() => { fill.style.transition = "none"; fill.style.width = "0%"; }, 950);
        setTimeout(() => { fill.style.transition = "width 0.6s ease"; fill.style.width = `${Math.round(to * 100)}%`; }, 1000);
      }
    });
    for (const c of xp.challenges || []) this.ui.showInfo(`Challenge complete: ${c.text} (+${c.xp} XP)`);
    if (xp.level_up || (xp.unlocks || []).length) this.levelUp(xp);
  }

  /** The level-up card, with what was unlocked. */
  levelUp(xp) {
    this.levelQueue.push(xp);
    if (this.levelQueue.length === 1) this._showLevelUp();
  }

  _showLevelUp() {
    const xp = this.levelQueue[0];
    if (!xp) return;
    $("levelup-num").textContent = xp.level_up ? this.t("locker.atLevel", "Level {n}", { n: xp.after.level }) : this.t("levelup.unlock", "New unlock!");
    const list = $("levelup-unlocks");
    list.innerHTML = "";
    for (const u of xp.unlocks || []) {
      const li = document.createElement("li");
      li.textContent = `${u.icon} ${this.itemName(u)}`;
      list.append(li);
    }
    $("levelup").classList.remove("hidden");
    this.ui.celebrate?.();
    this.ui.sfx.levelUp?.();
  }

  _nextLevelUp() {
    this.levelQueue.shift();
    $("levelup").classList.add("hidden");
    if (this.levelQueue.length) setTimeout(() => this._showLevelUp(), 250);
  }

  // ------------------------------------------------------------ emotes

  /** Emote ids on keys 1-4. */
  emoteSlots() {
    return this.app.profile.emotes || ["wave", "cheer", "laugh", null];
  }

  /** A row of emote buttons for the lobby and result screens (and touch screens in play). */
  renderEmoteBar() {
    const bar = $("emote-bar");
    bar.innerHTML = "";
    this.emoteSlots().forEach((id, i) => {
      if (!id) return;
      const it = this.item(id);
      const b = document.createElement("button");
      b.title = `${it?.name || id} (${i + 1})`;
      b.textContent = it?.icon || "?";
      b.addEventListener("click", (e) => { e.currentTarget.blur(); this.ui.sendEmote(id); });
      bar.append(b);
    });
    if (this.ui.toggleChat) {
      const chat = document.createElement("button");
      chat.className = "chat-toggle";
      chat.title = "Quick chat (T)";
      chat.textContent = "\u{1F4AC}";
      chat.addEventListener("click", (e) => { e.currentTarget.blur(); this.ui.toggleChat(); });
      bar.append(chat);
    }
  }
}
