"""Level layouts, physics tuning and the show format.

Python is the source of truth for all game data. The browser fetches it from
``/api/levels`` and runs the moment-to-moment simulation with these numbers.

Coordinates are in world pixels. On race courses the start is at the bottom
(large ``y``) and the finish line is near ``y = 0``.
"""
from __future__ import annotations

from .courses import FINAL_RACES, RACES

PHYSICS = {
    "radius": 16,          # character body radius
    "max_speed": 230,      # running speed (px/s)
    "ground_accel": 1600,  # how quickly you reach running speed
    "air_accel": 700,      # steering while airborne
    "ground_friction": 9.0,
    "gravity": 1200,
    "jump_speed": 380,     # initial upward speed of a jump
    "dive_speed": 420,     # forward burst of a dive
    "dive_hop": 150,       # small upward boost when diving
    "dive_recover": 0.4,   # seconds lying on the ground after a dive
    "slide_friction": 12.0,  # how quickly a dive slide stops
    "bar_height": 24,      # spinning bars only hit you below this height
    "fall_time": 0.9,      # seconds of falling before respawn / elimination
    "coyote_time": 0.08,   # grace period to still jump just after running off an edge
    # Grabbing (hold the grab key next to someone) and shoving (tap it).
    "grab_reach": 26,      # how far past touching you can grab (px)
    "grab_hold": 1.6,      # longest you can hold on
    "grab_cooldown": 1.0,  # wait after letting go before grabbing again (0.5 s after a miss)
    "grab_immune": 1.2,    # someone just let go of can't be grabbed again for this long
    "grab_slow": 0.55,     # the grabber's running speed while holding
    "held_slow": 0.3,      # the held player's speed
    "shove_tap": 0.25,     # let go sooner than this and it's a shove
    "shove_speed": 340,    # how hard a shove pushes (px/s)
    "struggle": 2,         # jump presses that break free
}

PLAYER_COUNT = 12

# The classic 3-round show (a race, Tile Panic, the final). Random shows are
# built by ``make_show`` from the pool of rounds further down.
SHOW = [
    {"level": "spin_sprint", "qualify": 8},
    {"level": "tile_panic", "qualify": 4},
    {"level": "spin_arena", "qualify": 1},
]

# Twelve colours that are easy to tell apart (no two pinks or two yellows).
PALETTE_NAMES = {
    "#ff5fa2": "Pink", "#5b8cff": "Blue", "#ffd23f": "Yellow", "#3ddc97": "Green",
    "#ff8c42": "Orange", "#b47cff": "Purple", "#40d9ff": "Sky", "#ff5757": "Red",
    "#a3e635": "Lime", "#8d6e63": "Cocoa", "#94a3b8": "Grey", "#f5f5f4": "Snow",
}
PALETTE = list(PALETTE_NAMES)

# Computer players get everyday-sounding player names (made up, not real people),
# so a room topped up with bots still feels lively; menus mark them subtly.
BOT_NAMES = [
    "MochiMax", "PixelPip", "SunnyRae", "Kiko22", "BlueBean", "TaroToss", "LunaLoop", "ZedZoom",
    "NovaK", "RemyRun", "JunoJumps", "Aria88", "MiloMoo", "PabloB", "SashaSkip", "KenjiDash",
    "IvyHop", "TheoTumble", "NiaNoodle", "OmarOops",
]


def rect(x: float, y: float, w: float, h: float) -> dict:
    return {"x": x, "y": y, "w": w, "h": h}


PRACTICE = {
    "id": "practice",
    "name": "Practice Run",
    "type": "race",
    "description": "A guided course that teaches every move you need.",
    "goal": "Follow the tips and reach the finish line.",
    "par_time": 40,
    "camera": "follow",
    "bounds": {"w": 720, "h": 2600},
    "theme": {"sky": ["#58c7ff", "#e8fbff"], "sea": "#3fc6ff",
              "void": ["#123a5e", "#071a2e"], "floorA": "#d6f5ff", "floorB": "#c2ecff",
              "side": "#5a9ec4", "bar": "#ff8c42", "bar2": "#ffffff", "env": "sky"},
    "floors": [
        rect(160, 2200, 400, 400),
        rect(160, 1800, 400, 320),   # 80 px gap before this: a normal jump clears it
        rect(160, 800, 400, 830),    # 170 px gap before this: needs jump + dive
    ],
    "spawn": rect(340, 2480, 40, 40),
    "finish_y": 950,
    "checkpoints": [
        {"y": 2100, "spawn_y": 2080, "x": 360, "spread": 60},
        {"y": 1610, "spawn_y": 1590, "x": 360, "spread": 60},
    ],
    "spinners": [
        {"x": 360, "y": 1960, "arm": 200, "arms": 2, "speed": 1.2, "thick": 16, "hub": 18},
    ],
    "sliders": [
        {"x": 360, "y": 1500, "w": 180, "h": 28, "amp": 120, "speed": 1.4, "phase": 0},
        {"x": 360, "y": 1400, "w": 180, "h": 28, "amp": 120, "speed": 1.4, "phase": 3.1},
    ],
    "bumpers": [
        {"x": 250, "y": 1220, "r": 30}, {"x": 470, "y": 1220, "r": 30}, {"x": 360, "y": 1090, "r": 30},
    ],
    "tips": [
        {"y0": 2300, "y1": 2700, "text": "Move with WASD and look around with the mouse (click the game to capture it). Run to the finish!",
         "text_2d": "Move with WASD or the arrow keys. Run to the finish!",
         "text_touch": "Drag your left thumb to move, and drag on the right side to look around. Run to the finish!"},
        {"y0": 2150, "y1": 2300, "text": "Gap ahead! Press SPACE to jump across it.",
         "text_touch": "Gap ahead! Tap JUMP to jump across it."},
        {"y0": 2040, "y1": 2150, "text": "Checkpoint! If you fall from here on, you respawn at this line."},
        {"y0": 1870, "y1": 2040, "text": "Spinning bar! JUMP just before it reaches you to hop over it."},
        {"y0": 1780, "y1": 1870, "text": "Huge gap! JUMP, then press SHIFT in mid-air to DIVE and fly further.",
         "text_touch": "Huge gap! Tap JUMP, then tap DIVE in mid-air to fly further."},
        {"y0": 1450, "y1": 1630, "text": "Moving walls shove you around. Wait for an opening, then go!"},
        {"y0": 1150, "y1": 1450, "text": "Bumpers bounce you away. Steer around them."},
        {"y0": 800, "y1": 1150, "text": "Cross the FINISH line to complete the tutorial!"},
    ],
    "waypoints": [{"x": 360, "y": 900, "spread": 60}],
}

TILE_PANIC = {
    "id": "tile_panic",
    "name": "Tile Panic",
    "type": "tiles",
    "description": "Every tile you step on crumbles a moment later. Keep moving, "
                   "jump over holes and don't fall through.",
    "goal": "Be one of the last players standing.",
    "time_limit": 120,
    "camera": "chase",  # third-person camera behind the player, like the race
    "bounds": {"w": 1560, "h": 1480},
    "theme": {"sky": ["#6fd0ff", "#f4ffe8"], "sea": "#7be06a",
              "void": ["#1b3a2e", "#07140f"], "floorA": "#b8f5d0", "floorB": "#9be8bd",
              "side": "#3f9a6a", "crack": "#ffb347", "bar": "#ff5757", "bar2": "#ffffff", "env": "tropical"},
    # Hexagonal tiles (pointy-top, offset rows) trimmed to a round arena.
    # Same 172-tile layout as before, with every tile twice as big.
    "tiles": {"shape": "hex", "x": 0, "y": 0, "cols": 15, "rows": 17, "pitch": 100, "size": 94,
              "radius": 690, "crack_time": 0.75, "auto_crack_after": 35, "auto_crack_every": 0.4,
              # Player assist: tiles YOU step on take longer to drop.
              "human_crack_time": 1.4},
    # Player assist: falling through gives you another go this many times.
    "human_lives": 2,
    # Computer players here are deliberately clumsy: low skill, slower, and they
    # sometimes zone out on a tile until it drops from under them.
    "bot_skill_max": 0.2,
    "bot_pace": 0.72,
    "bot_dawdle": 0.2,
}

SPIN_ARENA = {
    "id": "spin_arena",
    "name": "Spin Arena",
    "type": "arena",
    "description": "A giant sweeping beam spins faster and faster while the arena "
                   "shrinks. Jump the beam and stay on the platform.",
    "goal": "Be the last one standing to win the crown!",
    "camera": "fit",
    "bounds": {"w": 800, "h": 800},
    "theme": {"sky": ["#ff9a6b", "#ffe7b0"], "sea": "#b46bff",
              "void": ["#3a1b1b", "#140707"], "floorA": "#ffe8b8", "floorB": "#ffd98a",
              "side": "#c48a3f", "bar": "#5b8cff", "bar2": "#ffffff", "env": "candy"},
    "arena": {"x": 400, "y": 400, "r": 330, "min_r": 140, "shrink_after": 30, "shrink_rate": 5},
    "spinners": [
        {"x": 400, "y": 400, "arm": 336, "arms": 2, "speed": 0.9, "ramp": 0.035,
         "max_speed": 2.4, "thick": 16, "hub": 26, "follow_arena": True,
         "extra_arms_after": 60},
    ],
}

# ---------------------------------------------------------------- more races
# Original race courses built from the same pieces, each adding one new
# obstacle type:
#   zones:      conveyor belts / slippery ice / switching gusts of wind
#   pads:       bounce pads that launch you across a gap
#   rollers:    big balls that roll down the course toward you
#   pendulums:  hammers swinging side to side
#   movers:     moving platforms you ride and jump between

METEOR_MEADOW = {
    "id": "meteor_meadow",
    "name": "Meteor Meadow",
    "type": "tiles",
    "description": "Glowing targets light up on the meadow, then meteors smash those "
                   "tiles away. Watch the sky and keep off the targets!",
    "goal": "Stay on the meadow until enough players have fallen.",
    "time_limit": 120,
    "camera": "chase",
    "bounds": {"w": 810, "h": 810},
    "theme": {"sky": ["#ffb36b", "#fff1d6"], "sea": "#5eead4", "void": ["#1b3a2e", "#07140f"],
              "floorA": "#d9f99d", "floorB": "#bef264", "side": "#65a30d", "crack": "#ff5757",
              "bar": "#ff5757", "bar2": "#ffffff", "env": "tropical"},
    "tiles": {"x": 0, "y": 0, "cols": 9, "rows": 9, "pitch": 90, "size": 84,
              "touch_crumble": False, "crack_time": 1.8, "auto_crack_after": 9999, "auto_crack_every": 1,
              "meteors": {"start": 3.0, "every": 2.4, "every_min": 0.8, "ramp": 0.025,
                          "radius": 120, "warn": 1.8, "max_count": 3}},
    "human_lives": 1,
}

BLIZZARD_BLUFF = {
    "id": "blizzard_bluff",
    "name": "Blizzard Bluff",
    "type": "survival",
    "description": "A snowy clifftop in a blizzard. Gusts keep changing direction and "
                   "snowballs roll across. Don't get blown off the edge!",
    "goal": "Stay on the bluff until enough players have fallen.",
    "time_limit": 90,
    "camera": "fit",
    "bounds": {"w": 800, "h": 800},
    # A pale winter sky (not a dark void) with snow blowing on the gusts.
    "theme": {"sky": ["#9cc9ff", "#f4fbff"], "sea": "#7fd6ff", "void": ["#e4f1ff", "#a8c7ea"], "snow": True, "env": "snow",
              "floorA": "#f2fbff", "floorB": "#dff2ff", "side": "#7aa9cc", "bar": "#5b8cff", "bar2": "#ffffff"},
    "arena": {"x": 400, "y": 400, "r": 340, "min_r": 200, "shrink_after": 40, "shrink_rate": 2.5},
    "zones": [{"type": "gust", **rect(0, 0, 800, 800), "base": 70, "ramp": 2.0, "max": 190,
               "period": 5.0, "calm": 1.0, "phase": 0.0}],
    "rollers": [{"x0": 170, "x1": 630, "y0": 40, "y1": 780, "r": 32, "speed": 190, "every": 2.0}],
    "human_lives": 1,
}

CANNON_CLASH = {
    "id": "cannon_clash",
    "name": "Cannon Clash",
    "type": "arena",
    "description": "Cannons around the edge fire giant balls across a shrinking arena, "
                   "faster and faster. Dodge, jump and stay on!",
    "goal": "Be the last one standing to win the crown!",
    "camera": "fit",
    "bounds": {"w": 800, "h": 800},
    "theme": {"sky": ["#ff8f6b", "#ffe3c4"], "sea": "#1fb5d9", "void": ["#3a1b1b", "#140707"],
              "floorA": "#fff1c4", "floorB": "#ffe08a", "side": "#c48a3f", "bar": "#5b8cff", "bar2": "#ffffff",
              "env": "water"},
    "arena": {"x": 400, "y": 400, "r": 330, "min_r": 150, "shrink_after": 35, "shrink_rate": 4},
    "cannons": [
        {"angle": a, "dist": 390, "every": 4.8, "speed": 250, "r": 30, "spread": 160, "phase": 2.0 + i * 0.8,
         "push": 0.55}
        for i, a in enumerate((0, 60, 120, 180, 240, 300))
    ],
    "cannon_ramp": 0.01,
}

PINBALL_PIT = {
    "id": "pinball_pit",
    "name": "Pinball Pit",
    "type": "arena",
    "description": "Super-bouncy bumpers and two spinning bars that keep speeding up, "
                   "on an arena that shrinks. Last one standing wins!",
    "goal": "Be the last one standing to win the crown!",
    "camera": "fit",
    "bounds": {"w": 800, "h": 800},
    "theme": {"sky": ["#140b4a", "#ff6fd8"], "sea": "#2a0f5e", "void": ["#25163f", "#0d0618"],
              "floorA": "#8f7bff", "floorB": "#7a64f0", "side": "#2a1b6e", "bar": "#40d9ff", "bar2": "#ffffff",
              "env": "neon"},
    "arena": {"x": 400, "y": 400, "r": 330, "min_r": 160, "shrink_after": 30, "shrink_rate": 4},
    "spinners": [
        {"x": 290, "y": 400, "arm": 110, "arms": 2, "speed": 1.2, "ramp": 0.02, "max_speed": 3.0, "thick": 16, "hub": 20},
        {"x": 510, "y": 400, "arm": 110, "arms": 2, "speed": -1.2, "ramp": 0.02, "max_speed": 3.0, "thick": 16, "hub": 20},
    ],
    "bumpers": [{"x": x, "y": y, "r": 32, "power": 640}
                for x, y in ((400, 230), (400, 570), (230, 240), (570, 240), (230, 560), (570, 560))],
}

# ---------------------------------------------------------------- more survival rounds

PATTERN_PANIC = {
    "id": "pattern_panic",
    "name": "Pattern Panic",
    "type": "tiles",
    "description": "A neon dance floor. Every few seconds a pattern lights up (stripes, a checkerboard, "
                   "rings, corners) and those tiles drop away a moment later, then come back. "
                   "Read the pattern and step onto a dark tile!",
    "goal": "Stay on the floor until enough players have fallen.",
    "time_limit": 100,
    "camera": "chase",
    "bounds": {"w": 810, "h": 810},
    "theme": {"sky": ["#140b4a", "#ff6fd8"], "sea": "#2a0f5e", "void": ["#25163f", "#0d0618"],
              "floorA": "#6a55e0", "floorB": "#5843c4", "side": "#2a1b6e", "crack": "#ff4fd8",
              "bar": "#40d9ff", "bar2": "#ffffff", "env": "neon"},
    "tiles": {"x": 0, "y": 0, "cols": 9, "rows": 9, "pitch": 90, "size": 84,
              "touch_crumble": False, "crack_time": 1.3, "auto_crack_after": 9999, "auto_crack_every": 1,
              "regrow": 2.4,
              "patterns": {"start": 3.0, "every": 3.6, "every_min": 1.8, "ramp": 0.03,
                           "warn": 1.35, "warn_min": 0.7}},
    "human_lives": 1,
}

BOUNCE_BLITZ = {
    "id": "bounce_blitz",
    "name": "Bounce Blitz",
    "type": "survival",
    "description": "Giant gumballs bounce all over a candy arena that slowly shrinks. Watch the "
                   "shadows: run underneath while a ball is up, and never be where it lands.",
    "goal": "Stay on the arena until enough players have fallen.",
    "time_limit": 85,
    "camera": "fit",
    "bounds": {"w": 800, "h": 800},
    "theme": {"sky": ["#ff9ad5", "#fff1f8"], "sea": "#ff8fd0", "void": ["#3a1b3a", "#140714"],
              "floorA": "#ffe0f0", "floorB": "#ffcce6", "side": "#c4588f", "bar": "#5b8cff", "bar2": "#ffffff",
              "env": "candy"},
    "arena": {"x": 400, "y": 400, "r": 350, "min_r": 210, "shrink_after": 30, "shrink_rate": 2.5},
    "bouncers": [
        {"x": 400, "y": 400, "amp": 220, "speed": 0.36 + 0.05 * i, "phase": i * 1.6, "ay": 220,
         "speedY": 0.31 + 0.04 * i, "phaseY": i * 2.1, "r": 46, "hop": 1.6 + 0.15 * (i % 3),
         "hphase": i * 0.41, "height": 240, "color": c}
        for i, c in enumerate(("#ff5fa2", "#5b8cff", "#ffd23f", "#3ddc97"))
    ],
    "human_lives": 1,
}

# ---------------------------------------------------------------- hunt rounds

RIBBON_RUMBLE = {
    "id": "ribbon_rumble",
    "name": "Ribbon Rumble",
    "type": "hunt",
    "game": "tag",
    "description": "Some players start with a ribbon tail. Run into a player with a tail (or dive "
                   "at them) to snatch it. Whoever holds a tail when time runs out qualifies.",
    "goal": "Hold a tail when the time runs out.",
    "time_limit": 70,
    "timed": True,
    "camera": "chase",
    "bounds": {"w": 840, "h": 840},
    "theme": {"sky": ["#ffb36b", "#fff1d6"], "sea": "#2fd4c8", "void": ["#1b3a2e", "#07140f"],
              "floorA": "#fff0c2", "floorB": "#ffe39a", "side": "#e09a4a", "bar": "#ff5fa2", "bar2": "#ffffff",
              "env": "tropical"},
    "arena": {"x": 420, "y": 420, "r": 380, "min_r": 380, "shrink_after": 9999, "shrink_rate": 0},
    "bumpers": [{"x": 420 + dx, "y": 420 + dy, "r": 30} for dx, dy in ((-170, 0), (170, 0), (0, -170), (0, 170))],
    "spinners": [{"x": 420, "y": 420, "arm": 110, "arms": 2, "speed": 1.2, "thick": 14, "hub": 22}],
    "respawn": True,
}

STAR_SCRAMBLE = {
    "id": "star_scramble",
    "name": "Star Scramble",
    "type": "hunt",
    "game": "stars",
    "description": "Stars pop up all over the sky islands. Run through them to collect them; gold "
                   "stars on the outer islands are worth 3. The first players to 10 stars qualify.",
    "goal": "Collect 10 stars.",
    "time_limit": 120,
    "camera": "chase",
    "bounds": {"w": 1000, "h": 1000},
    "theme": {"sky": ["#2f8fff", "#cfe9ff"], "sea": "#7cc8ff", "void": ["#123a5e", "#071a2e"],
              "floorA": "#fff3c4", "floorB": "#ffe48a", "side": "#d9a441", "bar": "#b47cff", "bar2": "#ffffff",
              "env": "sky"},
    "floors": [
        rect(300, 300, 400, 400),                                   # the central plaza
        rect(400, 20, 200, 200), rect(400, 780, 200, 200),          # outer islands
        rect(20, 400, 200, 200), rect(780, 400, 200, 200),
        rect(465, 210, 70, 100), rect(465, 690, 70, 100),           # bridges
        rect(210, 465, 100, 70), rect(690, 465, 100, 70),
    ],
    "spinners": [{"x": 500, "y": 500, "arm": 150, "arms": 2, "speed": 1.1, "thick": 14, "hub": 20}],
    "bumpers": [{"x": x, "y": y, "r": 26} for x, y in ((360, 360), (640, 360), (360, 640), (640, 640))],
    "stars": {"target": 10, "start": 10, "max": 10, "every": 0.7, "gold": 0.25, "islands": [1, 2, 3, 4]},
    "respawn": True,
    "respawn_points": [{"x": 500, "y": 400}, {"x": 400, "y": 500}, {"x": 600, "y": 500}, {"x": 500, "y": 600}],
}

# ---------------------------------------------------------------- team rounds
# Players are split into teams (shown by a coloured ring under each one). The
# team in last place is knocked out; everyone else goes through.

TEAM_COLORS = ["#ff5757", "#5b8cff", "#ffd23f", "#3ddc97"]
TEAM_NAMES = ["Red", "Blue", "Yellow", "Green"]


def _walls(*rects):
    """Fixed walls (sliders that don't move): (centre x, centre y, w, h)."""
    return [{"x": x, "y": y, "w": w, "h": h, "amp": 0, "speed": 0, "phase": 0, "wall": True} for x, y, w, h in rects]


GOAL_RUSH = {
    "id": "goal_rush",
    "name": "Goal Rush",
    "type": "team",
    "game": "ball",
    "description": "Two teams, one giant ball. Push it (or dive into it) into the other team's goal. "
                   "The team with fewer goals when time runs out is knocked out.",
    "goal": "Score more goals than the other team.",
    "time_limit": 100,
    "timed": True,
    "teams": 2,
    "camera": "chase",
    "bounds": {"w": 1200, "h": 760},
    "theme": {"sky": ["#4fc3ff", "#eafcff"], "sea": "#1fc8e8", "void": ["#123a5e", "#071a2e"],
              "floorA": "#b8f5a0", "floorB": "#a2e88a", "side": "#4f9a3f", "bar": "#ff5757", "bar2": "#ffffff",
              "env": "water"},
    "floors": [rect(100, 80, 1000, 600), rect(20, 230, 80, 300), rect(1100, 230, 80, 300)],
    "sliders": _walls((600, 68, 1048, 24), (600, 692, 1048, 24),
                      (88, 155, 24, 150), (88, 605, 24, 150), (1112, 155, 24, 150), (1112, 605, 24, 150),
                      (8, 380, 24, 324), (1192, 380, 24, 324),
                      (54, 218, 92, 24), (54, 542, 92, 24), (1146, 218, 92, 24), (1146, 542, 92, 24)),
    # The field is very gently bowl-shaped (`bowl`): the ball drifts back off the side walls.
    "ball": {"x": 600, "y": 380, "r": 50, "friction": 0.55, "goal_x": [100, 1100], "mouth": [230, 530], "bowl": 0.9},
    "team_spawns": [rect(160, 160, 300, 440), rect(740, 160, 300, 440)],
    "respawn": True,
}

COLOR_CLAIM = {
    "id": "color_claim",
    "name": "Color Claim",
    "type": "team",
    "game": "paint",
    "description": "Every tile you run over turns your team's colour. Paint as much of the floor as you "
                   "can and repaint the others' tiles. The team with the fewest tiles at the end is out.",
    "goal": "Paint more of the floor than at least one other team.",
    "time_limit": 60,
    "timed": True,
    "camera": "chase",
    "bounds": {"w": 900, "h": 900},
    "theme": {"sky": ["#38b6ff", "#d9f6ff"], "sea": "#2fd4c8", "void": ["#1b3a2e", "#07140f"],
              "floorA": "#f4f4f4", "floorB": "#e8e8e8", "side": "#9a9aa8", "crack": "#ffb347",
              "bar": "#b47cff", "bar2": "#ffffff", "env": "tropical"},
    "tiles": {"x": 0, "y": 0, "cols": 10, "rows": 10, "pitch": 90, "size": 86,
              "touch_crumble": False, "crack_time": 1, "auto_crack_after": 9999, "auto_crack_every": 1, "paint": True},
    "spinners": [{"x": 270, "y": 450, "arm": 130, "arms": 2, "speed": 1.0, "thick": 14, "hub": 18},
                 {"x": 630, "y": 450, "arm": 130, "arms": 2, "speed": -1.0, "thick": 14, "hub": 18}],
    "team_spawns": [rect(40, 40, 200, 200), rect(660, 660, 200, 200), rect(660, 40, 200, 200), rect(40, 660, 200, 200)],
    "respawn": True,
}

# ---------------------------------------------------------------- logic round

COLOR_RECALL = {
    "id": "color_recall",
    "name": "Color Recall",
    "type": "logic",
    "game": "recall",
    "description": "The floor tiles flash bright colours, then go blank. A colour is called out, and "
                   "a moment later every tile that wasn't that colour drops away. Remember where it was!",
    "goal": "Remember the colours and stay on the floor.",
    "time_limit": 150,
    "camera": "chase",
    "bounds": {"w": 760, "h": 760},
    "theme": {"sky": ["#7f6bff", "#ffe6fb"], "sea": "#b47cff", "void": ["#25163f", "#0d0618"],
              "floorA": "#f7f3ff", "floorB": "#ece4ff", "side": "#8a6cc9", "crack": "#ffb347",
              "bar": "#ffd23f", "bar2": "#ffffff", "env": "candy"},
    "tiles": {"x": 0, "y": 0, "cols": 8, "rows": 8, "pitch": 95, "size": 89,
              "touch_crumble": False, "crack_time": 1, "auto_crack_after": 9999, "auto_crack_every": 1},
    "recall": {"colors": ["#ff5fa2", "#5b8cff", "#ffd23f", "#3ddc97", "#ff8c42", "#b47cff"],
               "names": ["Pink", "Blue", "Yellow", "Green", "Orange", "Purple"],
               "start": 1.0, "show": 5.0, "show_min": 2.4, "blank": 2.2, "call": 2.6, "drop": 2.6, "back": 1.2},
    "human_lives": 1,
}

# ---------------------------------------------------------------- final

CRACKLE_POND = {
    "id": "crackle_pond",
    "name": "Crackle Pond",
    "type": "tiles",
    "description": "A frozen pond of thin ice. The first time you step on a tile it cracks; step onto "
                   "a cracked tile again and it breaks. And it's slippery! Plan your path.",
    "goal": "Be the last one standing to win the crown!",
    "time_limit": 180,
    "camera": "chase",
    "bounds": {"w": 1220, "h": 1100},
    "theme": {"sky": ["#7cc8ff", "#f4fbff"], "sea": "#5fb8e8", "void": ["#e4f1ff", "#a8c7ea"], "snow": True,
              "floorA": "#e8f7ff", "floorB": "#d2efff", "side": "#7aa9cc", "crack": "#5b8cff",
              "bar": "#5b8cff", "bar2": "#ffffff", "env": "snow"},
    "tiles": {"shape": "hex", "x": 0, "y": 0, "cols": 12, "rows": 13, "pitch": 100, "size": 94,
              "radius": 540, "touch_crumble": False, "crack_time": 0.4, "auto_crack_after": 9999,
              "auto_crack_every": 1, "wear": {"auto_after": 45, "auto_every": 0.45}},
    "zones": [{"type": "ice", "x": 0, "y": 0, "w": 1220, "h": 1100}],
}

# The races are built section by section in courses.py.
LEVELS = {lvl["id"]: lvl for lvl in (*RACES, *FINAL_RACES, PRACTICE, TILE_PANIC, SPIN_ARENA,
                                     METEOR_MEADOW, BLIZZARD_BLUFF, CANNON_CLASH, PINBALL_PIT,
                                     PATTERN_PANIC, BOUNCE_BLITZ, RIBBON_RUMBLE, STAR_SCRAMBLE,
                                     GOAL_RUSH, COLOR_CLAIM, COLOR_RECALL, CRACKLE_POND)}

# What kind of round each is, as shown on the intro card.
for _lvl in LEVELS.values():
    if _lvl["type"] == "team":
        _lvl.setdefault("team_colors", TEAM_COLORS)
        _lvl.setdefault("team_names", TEAM_NAMES)
    _lvl.setdefault("category", {"race": "race", "hunt": "hunt", "team": "team", "logic": "logic"}
                    .get(_lvl["type"], "survival"))

# ---------------------------------------------------------------- shows
# Where each round can appear in a show, like a TV game show running order:
#   opener - round 1 (races everyone can get going on)
#   middle - rounds between the opener and the final (harder races, survival)
#   final  - the last round, always last one standing
SLOTS = {
    "spin_sprint": ["opener", "middle"],
    "conveyor_canyon": ["opener", "middle"],
    "bounce_bay": ["opener", "middle"],
    "hammer_hall": ["opener", "middle"],
    "turntable_trail": ["middle"],  # too punishing as a first round
    "piston_pass": ["opener", "middle"],
    "lagoon_leap": ["opener", "middle"],
    "stairway_scramble": ["middle"],   # climbing courses: not as a first round
    "tower_trek": ["middle"],
    "neon_nexus": ["middle"],
    "tidal_run": ["opener", "middle"],
    "pattern_panic": ["middle"],
    "bounce_blitz": ["middle"],
    "ribbon_rumble": ["middle"],
    "star_scramble": ["middle"],
    "goal_rush": ["middle"],
    "color_claim": ["middle"],
    "color_recall": ["middle"],
    "crown_summit": ["final"],
    "crackle_pond": ["final"],
    "sky_spires": ["middle"],
    "frosty_slopes": ["middle"],
    "drift_lifts": ["middle"],
    "gusty_gorge": ["middle"],
    "tile_panic": ["middle"],
    "meteor_meadow": ["middle"],
    "blizzard_bluff": ["middle"],
    "spin_arena": ["final"],
    "cannon_clash": ["final"],
    "pinball_pit": ["final"],
}
for _id, _slots in SLOTS.items():
    LEVELS[_id]["slots"] = _slots

POOL = {
    slot: [lid for lid, slots in SLOTS.items() if slot in slots] for slot in ("opener", "middle", "final")
}
POOL["race"] = [lid for lid in SLOTS if LEVELS[lid]["type"] == "race" and "final" not in SLOTS[lid]]
POOL["survival"] = [lid for lid in SLOTS if LEVELS[lid]["type"] in ("tiles", "survival") and "final" not in SLOTS[lid]]
# Party rounds: hunt, team and logic games (team games need enough players for teams).
POOL["party"] = [lid for lid in SLOTS if LEVELS[lid]["type"] in ("hunt", "team", "logic") and "middle" in SLOTS[lid]]
TEAM_MIN_PLAYERS = 6
# How many players qualify from each round, for each show length.
QUALIFY_BY_LENGTH = {3: [8, 4, 1], 4: [9, 6, 3, 1], 5: [10, 8, 6, 3, 1]}
ROUND_OPTIONS = sorted(QUALIFY_BY_LENGTH)
DEFAULT_ROUNDS = 3

# Multiplayer rooms: up to MAX_ROOM_PLAYERS people share one code. Small groups
# can play shorter shows (a show needs at least rounds + 1 players so someone
# is knocked out every round).
MAX_ROOM_PLAYERS = 20
MP_ROUND_OPTIONS = [1, 2, 3, 4, 5]
MP_BOT_OPTIONS = [0, 12, 20]  # 0 = people only, otherwise fill up with bots to this many


def qualify_counts(rounds: int, players: int) -> list[int]:
    """How many qualify from each round when ``players`` start the show.

    Scales the 12-player table to any group size, always knocks at least one
    player out per round and leaves exactly one winner in the final.
    """
    if rounds < 1 or rounds > max(MP_ROUND_OPTIONS):
        raise ValueError(f"rounds must be one of {MP_ROUND_OPTIONS}")
    if players < rounds + 1:
        raise ValueError(f"a {rounds}-round show needs at least {rounds + 1} players")
    base = QUALIFY_BY_LENGTH.get(rounds) or {1: [1], 2: [6, 1]}[rounds]
    counts = []
    for i, q in enumerate(base):
        want = round(players * q / PLAYER_COUNT)
        lo, hi = rounds - i, players - 1 - i  # room for the rounds still to come
        counts.append(max(lo, min(hi, want)))
    counts[-1] = 1
    for i in range(1, rounds):
        counts[i] = min(counts[i], counts[i - 1] - 1)
    return counts


def jump_distance(physics: dict = PHYSICS) -> float:
    """Horizontal distance covered by a running jump."""
    airtime = 2 * physics["jump_speed"] / physics["gravity"]
    return physics["max_speed"] * airtime


def dive_jump_distance(physics: dict = PHYSICS) -> float:
    """Distance covered by jumping, then diving at the top of the jump."""
    g = physics["gravity"]
    up = physics["jump_speed"] / g
    peak = physics["jump_speed"] ** 2 / (2 * g)
    hop = physics["dive_hop"]
    down = (hop + (hop ** 2 + 2 * g * peak) ** 0.5) / g
    return physics["max_speed"] * up + physics["dive_speed"] * down


def make_show(rounds: int, rng=None, players: int | None = None) -> list[dict]:
    """A random show: an opener, random middle rounds, then a random final.

    No round repeats. The middle mixes races, survival rounds and party rounds
    (hunt, team and logic games): at most one survival and one party round, or
    two of each in a 5-round show. Team games only come up while there are
    enough players left to make teams. ``players`` (multiplayer) scales how
    many qualify per round and allows 1- and 2-round shows.
    """
    import random
    rng = rng or random.Random()
    if players is None:
        if rounds not in QUALIFY_BY_LENGTH:
            raise ValueError(f"rounds must be one of {ROUND_OPTIONS}")
        qualify = QUALIFY_BY_LENGTH[rounds]
    else:
        qualify = qualify_counts(rounds, players)
    if rounds == 1:
        return [{"level": rng.choice(POOL["final"]), "qualify": 1}]
    opener = rng.choice(POOL["opener"])
    races = [lid for lid in POOL["middle"] if lid in POOL["race"] and lid != opener]
    survivals = [lid for lid in POOL["middle"] if lid in POOL["survival"]]
    party = list(POOL["party"])
    rng.shuffle(races)
    rng.shuffle(survivals)
    rng.shuffle(party)
    caps = {"survival": 2 if rounds >= 5 else 1, "party": 2 if rounds >= 5 else 1}
    middle = []
    for i in range(rounds - 2):
        entering = qualify[i]   # players left at the start of this middle round
        fits = [lid for lid in party if LEVELS[lid]["type"] != "team" or entering >= TEAM_MIN_PLAYERS]
        roll = rng.random()
        if fits and caps["party"] and roll < 0.35:
            pick = fits[0]
            party.remove(pick)
            caps["party"] -= 1
        elif survivals and caps["survival"] and roll < 0.65:
            pick = survivals.pop()
            caps["survival"] -= 1
        else:
            pick = races.pop()
        middle.append(pick)
    plan = [opener, *middle, rng.choice(POOL["final"])]
    return [{"level": lvl, "qualify": q} for lvl, q in zip(plan, qualify)]


def game_data() -> dict:
    """Everything the browser needs to run the game."""
    from . import progression
    return {
        "physics": PHYSICS,
        "levels": LEVELS,
        "show": SHOW,
        "round_options": ROUND_OPTIONS,
        "default_rounds": DEFAULT_ROUNDS,
        "pool": POOL,
        "players": PLAYER_COUNT,
        "palette": PALETTE,
        "palette_names": PALETTE_NAMES,
        "bot_names": BOT_NAMES,
        "tutorial_level": "practice",
        "team_colors": TEAM_COLORS,
        "cosmetics": progression.catalog(),
        "team_names": TEAM_NAMES,
        "multiplayer": {
            "max_players": MAX_ROOM_PLAYERS,
            "round_options": MP_ROUND_OPTIONS,
            "bot_options": MP_BOT_OPTIONS,
        },
    }
