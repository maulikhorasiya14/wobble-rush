# Wobble Rush: Player Guide

Welcome! This guide teaches you everything you need to win your first crown.
If you just want to jump in, read **Quick start** and **Controls**, then play the
in-game **Tutorial**. It takes about a minute.

---

## 1. Quick start

1. Start the game (see the README for one-time setup):
   ```bash
   source .venv/bin/activate
   python run.py
   ```
2. Your browser opens **http://127.0.0.1:5000**. If it doesn't, open that address yourself.
3. On the main menu, type your **name** and pick a **colour** for your character.
4. Click **PLAY**. The first time you do this, the game offers the **tutorial**.
   We strongly recommend taking it.

Everything runs on your own computer. No internet connection or account is needed.
To play with friends, press **Multiplayer** instead (see section 3b).

---

## 2. Controls

| Key                          | Action                                                   |
|------------------------------|----------------------------------------------------------|
| `W` `A` `S` `D` or arrow keys | Move (you can move diagonally)                         |
| `Space`                      | Jump                                                     |
| `Shift` or `E`               | Dive: a fast forward lunge. Works on the ground or in mid-air |
| `Q` or left click            | Grab: hold next to someone in front of you to hold on (you both slow down); tap to shove them |
| `Space` while held           | Wriggle: two jumps break free from someone holding you   |
| `1` `2` `3` `4`              | Emotes (pick them in the Locker)                         |
| `T` then a number            | Quick chat in multiplayer (preset lines)                 |
| `Esc` or `P`                 | Pause (Resume / Quit to menu). On a round card: quit the show |
| `Space` or `Enter`           | Confirm on round intro and result screens               |

**Camera (3D view)**

The camera orbits freely around your character, all the way round (360°):

| Input | What it does |
|-------|--------------|
| Move the mouse left / right | Swing the camera around your character |
| Move the mouse up / down | Tilt the camera higher or lower |
| Mouse wheel | Zoom in / out |
| Click the game | Capture the mouse for camera control (happens automatically when a round starts) |
| `Esc` | Release the mouse and pause |

Movement is relative to the camera: `W` always runs away from the camera (into the
screen), `S` toward it, `A` / `D` to the camera's left and right. If you'd rather not
capture the mouse, hold a mouse button and drag to turn the camera instead. In the
classic 2D view the camera is fixed.

**Phones and tablets**

Hold your device sideways (the game asks you to if it's upright). During a round,
on-screen controls appear:

| Touch | What it does |
|-------|--------------|
| Left thumb: put it down anywhere on the left half and drag | Move. The further you drag, the faster you run |
| Right thumb: drag anywhere on the right half | Swing the camera around |
| **JUMP** / **DIVE** buttons (bottom right) | Jump and dive |
| **II** (top right) | Pause (in multiplayer: the room menu) |
| Full-screen button (top right) | Hide the browser bars for a bigger picture (not on iPhones, whose browsers don't allow it) |
| ◀ ▶ (bottom, while watching in multiplayer) | Switch who the camera follows |

Menus work by tapping. Touching the screen brings the controls up and pressing a key
hides them again, so a tablet with a keyboard or a touchscreen laptop works either
way. On a slower phone, set **Settings → Quality** to Low.

**Gamepads**

Connect a controller (Xbox, PlayStation or any "standard" gamepad) and press a
button. Left stick or d-pad: move. Right stick: camera. **A** / Cross: jump (and
Ready / Continue on round cards). **B** or **X** / Circle or Square: dive.
**Start**: pause. **LB** / **RB**: switch who you watch in multiplayer.

**Movement tips**

- You keep a bit of momentum in the air, and you can steer gently while airborne.
- A **dive** launches you forward but leaves you lying on the ground for a moment
  afterwards. Use it to gain distance, not all the time.
- **Jump + Dive** is your longest move. Jump, then press `Shift` near the top of the
  jump to fly much further than a jump alone.
- Pressing `Space` a split second before you land still counts, so you can chain hops.
- Ran off an edge by accident? You still have a split second to jump after leaving the
  floor.

---

## 3. How a show works

On the main menu, pick how many rounds you want: **3, 4 or 5**. Each show then picks
its rounds at random, like a TV game show running order. Every round has slots it
can appear in:

| Slot | Rounds |
|------|--------|
| **Round 1** (opener) | Spin Sprint, Conveyor Canyon, Bounce Bay, Hammer Hall, Piston Pass, Lagoon Leap, Tidal Run |
| **Middle rounds** | Any opener race, plus Turntable Trail, Frosty Slopes, Drift Lifts, Gusty Gorge, Neon Nexus and Sky Spires; the survival rounds Tile Panic, Meteor Meadow, Blizzard Bluff, Pattern Panic and Bounce Blitz; and the party rounds Ribbon Rumble, Star Scramble, Goal Rush, Color Claim and Color Recall. A show has at most one survival round and one party round (two of each in a 5-round show). Team rounds only come up while at least 6 players are left. |
| **Final** | Spin Arena, Cannon Clash, Pinball Pit, Crackle Pond or Crown Summit, picked at random |

No round repeats within a show.

You start with 11 computer players (12 in total). After each round, the players who
didn't qualify are knocked out:

| Show length | Players left after each round |
|-------------|-------------------------------|
| 3 rounds    | 8 → 4 → 1 winner              |
| 4 rounds    | 9 → 6 → 3 → 1 winner          |
| 5 rounds    | 10 → 8 → 6 → 3 → 1 winner     |

During a round, the counter at the top shows how many spots are taken (races, e.g.
"3/8 · Spots taken"; it changes to "You qualified!" once you finish), how many players
are left (survival), or the score (party rounds). The row of icons under it shows every contestant,
and a feed on the left announces who qualifies or gets knocked out.

If you're eliminated, the show ends and your score is saved. Win the final to earn a
**crown**. Before each round, an intro card explains the goal and shows your personal
best on that round. A **3-2-1-GO!** countdown starts the action.

---

## 3a. Levels, the Locker and challenges

Every round earns **XP**: for playing, qualifying, finishing in the top five of a
race, surviving, and the crown. Reaching the final and your first crown of the day
add a bonus. XP raises your **level** (up to 50), and levels unlock cosmetics:
hats, body patterns, antenna tips, extras like glasses or a cape, victory poses
and emotes. Wear them in the **Locker** (menu, under your name).

**Challenges** (menu → Challenges): three daily and three weekly goals, such as
"Qualify from 2 races" or "Reach 4 finals". Finishing one adds its XP at once;
weekly challenges also give a cosmetic you can't get any other way.

The server checks every round before it counts (see Fair play below), so XP and
unlocks can't be faked.

**Fair play.** The game checks that every move and result is possible: teleports,
speed hacks, floating over gaps or impossible finish times are rejected. A round
that fails the checks still plays out but earns nothing.

## 3b. Multiplayer: play with friends

**Quick Play** (menu → QUICK PLAY): you're matched into an open public show with
other players online. It starts within about 15 seconds, bots fill any empty
spots, and when it ends the next one starts by itself. If you're knocked out
early, **Find a new show** takes you straight into another.

**Playing with friends** (menu → FRIENDS): create a room and share its 4-letter
code or the **invite link**. The host picks the rounds and can remove players.
Anyone can mute a player's chat and emotes from the player list.

Up to **20 people** can play the same show.

1. One person runs the game (`python run.py`); everyone opens the game in their browser.
2. Press **Multiplayer**, type your name and press **Create room**. You get a
   **4-letter room code** and become the host.
3. Friends press **Multiplayer**, type the code and press **Join**.
4. The host picks the number of rounds (1–5) and whether to fill empty spots with
   **bots** ("Fill to 12" — the default — "Fill to 20" or "Off"), then presses **Start show**.

A show needs at least one more player than it has rounds (2 players: 1 round,
3 players: 2 rounds, and so on), so someone is knocked out every round. How many
qualify scales with the number of players, for example with 20 players:

| Show length | Players left after each round |
|-------------|-------------------------------|
| 3 rounds    | 20 → 13 → 7 → 1 winner        |
| 5 rounds    | 20 → 17 → 13 → 10 → 5 → 1 winner |

Good to know:

- Rounds start by themselves after a short intro, and the game **never pauses** in
  multiplayer. `Esc` opens a menu (to leave the room) while the round keeps going.
- Finished the race or knocked out? You can **keep watching**. Press `←` / `→` to
  switch who the camera follows.
- Your own character always responds instantly; other players are shown a split
  second behind so they move smoothly. The host's browser runs the bots and
  obstacles in the background, so the host can even switch tabs. If the host
  leaves, the next player becomes host and the current round restarts.
- People who join while a show is running watch it and play in the next one.
- Everyone's score, crowns and personal bests are saved to their **own** profile.

---

## 4. The rounds

### Races: how they work

Run from the start to the **FINISH** arch, far off in the distance: every race is a
long course (around 9,000–10,500 px, two to three minutes for the field) made of
**10–14 sections** in a row, so you can't see the finish from the start. As you reach
each part, a label under the counter tells you where you are, e.g.
"Section 7 of 14 · Zig-zag platforms". The bar on the right edge shows everyone's
progress (your dot has a white ring and the label YOU); the small notches on its left
mark where each section begins.

**Checkpoints** are the blue dashed lines with flags, one at (almost) every section.
If you fall off, you drop back in at the last checkpoint you crossed, so a fall only
costs you that section. Once you qualify, the game fast-forwards until the other spots
are filled.

Before each race, the intro card shows the whole course as a strip of sections. Every
race has its own signature sections and no section repeats within a race. Browse them
all on the main menu under **Rounds**.

Sections you'll meet:

| Section | What to do |
|---|---|
| Spinner field | Jump a spinning bar just before it reaches you, or slip between them. |
| Island hops | Running jumps across gaps; some islands are narrow. |
| Sliding walls | Walls sweep side to side; too tall to jump, so wait for an opening. |
| Bumper maze | Pink bumpers bounce you away hard; weave between them. |
| Spinner bridge | A narrow bridge with two fast spinners. Stay central and time your jumps. |
| Zig-zag platforms | Platforms step left and right; jump where they overlap. |
| Stepping stones | Rows of small stones; hop straight up the line where they overlap. |
| Split path | Choose: a narrow shortcut plank swept by hammers on the left (quick if you time it), or a safer road with sliding blocks and bumpers on the right. |
| Bounce pads / Bounce chain | Gaps too wide to jump: step on a glowing pad and fly across, sometimes pad after pad. |
| Conveyor lanes / Cross belts / Express bridge | Belts carry you forward, back or sideways. |
| Belt bridges | Three narrow belt bridges: fast but blocked, backward (a trap), or slow and safe. |
| Snowball slope | Slippery ice with snowballs rolling down at you. |
| Hammer walk / Giant hammers | Swinging hammers over a walkway or a wide hall. |
| Drifting lifts | Moving platforms over the sea: wait until the next one lines up, then jump. |
| Wind path / Windy islands | Gusts switch on and off; lean into them or wait. |
| Turntables | Spinning discs carry you round; aim ahead of where you want to go. |
| Piston corridor / Pop-up blocks / Piston plaza | Pistons punch from the walls and blocks rise from the floor; read the rhythm. |
| Mystery doors | Rows of "?" doors: fakes burst open when you run into them, real ones stop you. A door someone has bumped shows a red X. The layout changes every round. |
| Trust tiles | Only one hidden path of tiles holds you; fakes crack and drop. Safe tiles glow green once someone has stood on them, so watch where others go! |
| Crumble bridge | Every tile drops a moment after you step on it (and grows back later): keep moving. |
| Tilting platforms | They rock toward wherever players stand and slide you downhill. Stay near the middle. |
| Log hurdles | Logs roll down the course at you: jump each one as it arrives. |
| Cannon alley | Cannons on both sides fire balls across a narrow path. |
| Shifting gates | Walls with one gap that slides side to side: run through when it lines up. |
| Spinner forest / Giant sweeper | A grid of small spinners, or one huge bar sweeping the whole width. |
| Hammer hops / Belt islands / Twister discs | Island hops with a hammer, a sideways belt, or a spinner riding a turntable. |
| Hammer carousel / Hammer bridge | Hammer heads swung round on long arms from a central post. Watch the head coming round and slip past behind it. |
| Vanishing floor / Blink hops | Glassy platforms that flicker, then vanish for a moment and come back. When one starts flashing, step onto a steady one. |
| Bumper carousel / Bumper islands | Rings of bumpers turning round a post: wait for a gap, then go. On the islands they can bounce you into the sea! |
| Big bouncers | Giant balls bounce along the course. Their shadow on the floor grows as they come down: run underneath while they're high. |
| Balance beams | Three narrow beams over the sea with rotating hammers between them. Pick a beam, stay in the middle of it, and time the hammers. |

### The races

Every race is set in its own world, with its own scenery and signature sections:

| World | Looks like |
|-------|------------|
| Tropical | Palm-tree islands floating over a turquoise sea, green mountains |
| Snow | Snowy peaks, floating ice islands with pine trees, falling snow |
| Candy | Lollipops, donuts and gumdrops, pink and purple seas |
| Sky | High above the clouds, with hot-air balloons and floating islands |
| Water | Out at sea among sailing boats, buoys and sandy islands |
| Future | A high-tech city skyline, glowing pylons and holo rings |
| Neon | A night arena with glowing pillars, wireframe hills and a neon sunset |

- **Spin Sprint** (tropical): spinners of every kind, rotating hammers, a spinner
  bridge, rocking platforms, a giant sweeper and rolling logs.
- **Conveyor Canyon** (future): conveyor belts. Pick the lane whose arrows point
  toward the finish, cross a **vanishing glass floor**, then pick the right belt bridge.
- **Bounce Bay** (water): gaps far too wide to jump. Run onto a glowing **bounce pad**
  and it throws you across. You can't steer mid-flight, so line up first.
- **Frosty Slopes** (snow): **ice** makes you slide, snowballs roll down at you and
  **giant snowballs** bounce along the course.
- **Hammer Hall** (candy): hammers everywhere, plus **balance beams** and a hammer
  bridge. Wait for a hammer to pass, then run.
- **Drift Lifts** (tropical sunset): **moving platforms** over the sea. Wait at the
  edge until the next one slides in front of you, then jump.
- **Gusty Gorge** (sky): **gusts of wind** switch on and off. Lean into the wind or
  wait for it to stop.
- **Turntable Trail** (candy): **spinning discs** carry you round, gumballs bounce
  across and a **bumper carousel** turns between mystery doors.
- **Piston Pass** (future): **pistons** punch out of the walls and blocks pop up out
  of the floor. Watch the rhythm and slip through the gaps.
- **Neon Nexus** (neon): bumper carousels, a flickering floor, blinking platforms,
  rotating hammers and spinners under a neon sunset.
- **Sky Spires** (sky): balance beams, blinking platforms, cloud lifts, bounce pads
  and giant hammers high above the clouds.
- **Lagoon Leap** (water): bouncing beach balls, sideways currents, a hammer
  carousel, a buoy maze and driftwood rolling down the jetty.
- **Tidal Run** (water): **the tide comes in!** A few seconds after the start the sea
  rises up the course behind you, and anyone it catches is out. A fall near the back
  can end your race, so keep up with the pack.

### More survival rounds

- **Pattern Panic** (neon): every few seconds a pattern lights up on the dance floor
  (stripes, a checkerboard, rings, corners) and those tiles drop away a moment later,
  then come back. Read the pattern and step onto a dark tile. You have **1 extra life**.
- **Bounce Blitz** (candy): giant gumballs bounce all over an arena that slowly shrinks.
  Watch the shadows: run underneath while a ball is up, and never be where it lands.
  You have **1 extra life**.

- **Meteor Meadow**: red target circles light up on the meadow, and a glowing meteor
  smashes those tiles away about 2 seconds later. Step off any red tiles. Strikes
  get more frequent over time. You have **1 extra life**.
- **Blizzard Bluff**: gusts that change direction every few seconds (watch the
  arrows on the snow) and snowballs rolling across the bluff. Lean into the wind,
  stay away from the edge. You have **1 extra life**.

### More finals

- **Cannon Clash**: six cannons around the arena fire giant balls across it, faster
  and faster, while the arena shrinks. Dodge or jump them.
- **Pinball Pit**: super-bouncy bumpers fling you hard, and two spinning bars speed
  up over time. The arena shrinks. Last one standing wins.
- **Crackle Pond**: a frozen pond of thin ice. A tile cracks the first time someone
  steps on it and breaks the second time, and the ice is slippery. Plan a path over
  fresh tiles. Last one standing wins.
- **Crown Summit**: a final race. The toughest sections of the show are stacked into
  one long climb with a crown floating over the finish. The first player to grab it
  wins the show.

### Party rounds

Party rounds come up in the middle of a show (at most one, or two in a 5-round show).
There's no personal best for these rounds.

- **Ribbon Rumble** (tag): some players start with a ribbon tail. Run into a player
  who has one, or dive at them, to snatch it. Whoever holds a tail when the time runs
  out qualifies. The counter shows **★ TAIL** while you hold one and **GRAB!** while
  you don't.
- **Star Scramble**: stars pop up all over the sky islands. Run through them to collect
  them. Gold stars on the outer islands are worth 3. The first players to 10 stars
  qualify. The counter shows your own stars.
- **Goal Rush** (team): two teams and one giant ball. Push it, or dive into it, to get
  it into the other team's goal. The team with fewer goals when time runs out is
  knocked out. If it's level at full time, the next goal wins (**golden goal**).
- **Color Claim** (team): every tile you run over turns your team's colour. Paint as
  much as you can and repaint the other teams' tiles. Depending on the number of
  players there are 2 to 4 teams. The team with the fewest tiles at the end is out.
- **Color Recall**: the floor tiles flash bright colours, then go blank. A colour is
  called out (its name appears on screen), and a moment later every tile that wasn't
  that colour drops away. Remember where it was! You have **1 extra life**.

Team rounds only come up while at least 6 players are left. The counter shows each
team's score and which team you're on.

### Tile Panic (survival)

A round arena of large hexagonal tiles. **Every tile you touch starts to crumble**: it
turns orange, shakes and drops away. Tiles you step on last about **1.4 seconds**;
the computer players' tiles drop after 0.75 seconds.

**You have 2 extra lives** in this round (the hearts next to the counter). Fall
through and you drop back in on a safe tile; fall a third time and you're out.

- Keep hopping from tile to tile: the one under you is always crumbling.
- Each tile is wide, so start moving as soon as you land.
- Holes can be **jumped**. Make sure the tile you land on isn't already orange.
- Head for areas with lots of untouched tiles, away from other players.
- After 35 seconds, random tiles begin to crumble on their own.

### Spin Arena (final)

A round platform with one huge beam sweeping around it.

- **Jump the beam** each time it comes round. Watch its shadow and jump just before it
  reaches you.
- The beam **speeds up** over time, and after a minute it grows two extra arms.
- After 30 seconds the **arena shrinks**. Its edge turns red at its smallest size.
- Getting hit knocks you a long way. If you're near the edge, that usually means a fall.
- Be the **last one standing** to win the crown!

---

## 5. Obstacles at a glance

| Obstacle            | Looks like                                   | What to do                                  |
|---------------------|----------------------------------------------|---------------------------------------------|
| Spinning bar        | Striped bar turning around a purple hub     | Jump over it as it arrives. The hub is solid |
| Sliding wall        | Tall blue block moving side to side          | Wait for the gap, then go. Can't be jumped |
| Bumper              | Pink round pillar                            | Avoid it, or use the bounce on purpose      |
| Gap / void          | Empty space between platforms               | Jump (or jump + dive for big gaps)          |
| Crumbling tile      | Orange, shaking tile                        | Step off now                                |
| Checkpoint          | Blue dashed line with flags                 | Cross it to save your respawn point        |
| Conveyor belt       | Purple strip with moving yellow arrows       | Go with it, or push hard against it        |
| Ice                 | Shiny pale-blue floor                        | Make small, early turns; you'll slide      |
| Bounce pad          | Glowing green pad with an arrow              | Step on it to be launched across a gap     |
| Hammer              | Striped ball swinging on a rope              | Wait for it to swing past                  |
| Snowball            | Big white ball rolling toward you            | Sidestep it                                |
| Moving platform     | Yellow-edged slab sliding side to side       | Jump when it lines up                      |
| Wind                | Fans, white streaks, faint arrows            | Lean into it or wait for it to stop        |
| Spinning disc       | Striped turntable with a yellow centre       | It carries you round; aim ahead            |
| Piston              | Yellow-and-navy striped block from a wall    | Pass while it's pulled back                |
| Pop-up block        | Orange striped block rising from a dark slot | Go through a lane while it's down          |
| Meteor target       | Red pulsing ring, red tiles                  | Get off the red tiles, fast                |
| Cannon              | Navy cannon on the arena's edge              | Watch where it aims; dodge the ball        |
| Rotating hammer     | Striped drum on an arm turning round a post  | Slip past just after a head goes by        |
| Vanishing platform  | Glassy coloured panel; flashes before it goes | Get off when it flashes; it comes back     |
| Bumper carousel     | Bumpers circling a centre bumper             | Wait for a gap in the ring                 |
| Giant bouncing ball | Huge striped ball with a shadow below it     | Run under it while the shadow is small     |
| Balance beam        | Narrow plank over the sea                    | Stay in the middle; watch for hammers      |
| Finish line         | Checkered strip under a yellow FINISH arch  | Cross it!                                    |

When you're stunned (little stars spin around your head), you can't move for a moment.

---

## 6. The tutorial

**Main menu → Tutorial** (also offered automatically the first time you click
**PLAY**).

It's a short practice course with no rivals. Tip boxes at the top of the screen teach
each move as you reach it:

1. Moving
2. Jumping a gap
3. Checkpoints and respawning
4. Jumping a spinning bar
5. Jump + Dive across a huge gap
6. Sliding walls
7. Bumpers
8. Crossing the finish

You can restart it any time from the pause menu, and your best tutorial time is saved
too.

---

## 7. Score and personal bests

Your progress is saved **on the game server**, linked to your browser. To carry it
to another device, open Settings → Account → **Get recovery code**, then type the
code on the other device (Settings → Account → Use a code). Games saved by older
versions in `data/save.json` are brought over automatically.

**Score per show**

| Result                                  | Points                                        |
|-----------------------------------------|-----------------------------------------------|
| Qualify from the race                   | 100 + placement bonus + speed bonus           |
| Placement bonus (race)                  | 15 × (8 − your place + 1); 1st place = 120     |
| Speed bonus (race)                      | 3 for every second under 60s                   |
| Qualify from a survival or party round  | 150 + 1 per second played                      |
| Win the final                           | 650 + 1 per second played (Crown Summit: scored like a race) |
| Eliminated in a race                    | 20                                            |
| Eliminated in a survival or party round | 1 per second played                            |

**Personal bests tracked**

- Best show score
- Furthest round reached (or "Won the final")
- Crowns won, shows played, rounds qualified
- Fastest time on every race (only when you qualify) and on the tutorial
- Longest survival time on every survival round and final (party rounds have no personal best)

New records are highlighted on the result screen. See them all under
**Main menu → Personal bests**. The **Reset progress** button there clears stats and
records but keeps your name, colour and tutorial status.

---

## 8. Strategy tips

- **Race**: the middle lane between the first two spinners is often the fastest line.
- **Race**: on the bridge, a missed jump costs more time than waiting half a second.
- **Tiles**: count your steps. Each tile buys you about a second.
- **Final**: stand about halfway out. Near the hub the beam is slow but hard to jump
  cleanly. Near the edge one hit means a fall.
- **Dives** can knock rivals over. Use them carefully, because you're stuck on the
  ground afterwards.

---

## 9. Troubleshooting

| Problem                                   | Fix                                                                 |
|-------------------------------------------|---------------------------------------------------------------------|
| "Could not reach the game server"         | Make sure `python run.py` is still running in your terminal.        |
| Browser didn't open                        | Open http://127.0.0.1:5000 yourself.                               |
| Port 5000 already in use                   | Stop the other program, or start with `WOBBLE_PORT=5001 python run.py`. |
| "No room with code ..."                    | Check the 4 letters. Rooms close when everyone has left. |
| Multiplayer feels laggy                     | The host's computer runs the round: a host on a fast computer and a good connection works best. |
| Keys don't respond                          | Click on the game once so the browser window has focus.            |
| Game paused by itself                      | It pauses when the window loses focus. Press `Esc` to resume. (Multiplayer never pauses.) |
| A screen seems stuck                        | The game recovers from errors by itself and returns to the menu if needed. If it still looks stuck, make sure you're running the latest version (`git pull`), restart `python run.py`, then reload the page. |
| Want a clean start                          | Delete `data/save.json` (or use **Reset progress**).                |
| Game runs slowly or looks blurry           | It lowers its resolution automatically to stay smooth. On older computers, click **Graphics** on the main menu to switch to the classic 2D view. |
| Screen is blank / 3D won't start            | Your browser may have WebGL turned off. The game switches to 2D automatically; updating the browser or graphics drivers enables 3D. |
