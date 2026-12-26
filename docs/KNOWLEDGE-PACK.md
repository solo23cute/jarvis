# Knowledge Pack

One new module — `knowledge.py` — wired into Jarvis's tool registry in
`tools.py` the same way as the other packs (its `TOOLS` dict is merged in, and
`knowledge.confirm_callback` is pointed at the same yes/no asker the app
builder uses). It adds 11 tools, all free, all working offline except where
noted. Every tool has a real docstring — the registry's `tool_help()` reads
the first docstring line of every tool, and a docstring-less tool once
crashed Jarvis at startup; a test in `tests/test_knowledge_pack.py` now
guards that for this pack.

## 1. Holidays + events

Tools: `holiday_today(day="")`, `upcoming_holidays(days=60)`,
`world_events(days=90)`.

Every date is **computed from calendar rules for whatever year is asked** —
nothing is a hardcoded list for one year:

- Fixed dates: Christmas, New Year's Day, Valentine's Day, Halloween,
  Independence Day, Juneteenth, Veterans Day, Canada Day, Bastille Day,
  Mexican Independence Day, Boxing Day, Guy Fawkes Night, Earth Day, and more.
- "Nth weekday" rules: Thanksgiving (4th Thursday of November), MLK Day,
  Presidents' Day, Mother's Day, Father's Day, Labor Day, Memorial Day
  (last Monday of May), Oktoberfest's start.
- Easter-based dates from the Anonymous Gregorian computus: Easter Sunday,
  Good Friday, Easter Monday, Ash Wednesday, Mardi Gras.
- World/calendar events in `world_events`: solstices and equinoxes (Meeus
  polynomial approximation, good to about a day), US daylight-saving start
  and end (rule-based), and the fixed annual meteor-shower peaks.

`world_events` also appends today's top headlines from the **existing**
`news` tool (Google News RSS, free, needs internet). If the fetch fails it
says so and still returns the scheduled events.

**Honest limits**

- Lunar-calendar holidays — Ramadan/Eid, Diwali, Chinese New Year, Hanukkah,
  Passover — follow lunar/Hebrew calendars and are **not** rule-computed
  here. The tools say so and point at the news/web tools for exact dates.
- Jarvis knows *scheduled* things (holidays, seasons, announced annual
  events). It cannot know news that has not happened yet; live headlines are
  only as fresh as the news feed.
- Solstice/equinox times are approximations (within about a day).

## 2. Teach-me

Tools: `list_lessons()`, `teach(topic, step=0)`,
`game_design_ideas(game="general")`.

Lessons are step lists written to be read aloud slowly, one idea per step.
`teach` hands out one step at a time (`step=0` starts; pass 2, 3, … for the
next), so the brain/screen-buddy flow can show or say each step and wait for
Solo's "next" — the same one-step-at-a-time shape as the walkthrough tool.

Included lessons:

- **Languages (starters):** `spanish_basics`, `french_basics`,
  `japanese_basics` — greetings, polite words, numbers 1–10, "my name is…",
  with say-it-like-this pronunciations. These are beginner first lessons,
  not courses.
- **Tech in plain words:** `how_computers_work`, `how_the_internet_works`,
  `what_is_ai` (including "AI can sound confident and still be wrong"),
  `how_a_game_runs` (the input → update → draw loop, and why choppy music
  means the machine is straining).
- **Game & level design:** `game_design_basics` (core loop, teach-by-play,
  fair difficulty, scope) and `level_design_basics`, which draws on design
  traditions from around the world — Japan's four-beat kishōtenketsu level
  structure, Disney's landmark "weenies", German euro-game elegance —
  restated as original guidance that agrees with `knowledge/level_design.md`.
- **Ideas for your games:** `ideas_for_your_games` teaches the method, and
  `game_design_ideas(game)` returns original, ready-to-use suggestion lists
  for `armyverse`, `puffle_rush`, `candy_rush`, `super_bear_rush`,
  `spritehollow`, or `general`. Suggestions are ideas and feature types
  only — always original implementation, never copied names, art, maps or
  code from other games.

## 3. Game master — how-to-play guides

Tools: `list_game_guides()`, `how_to_play(game, step=0, device="")`.

Each guide is structured data — goal, phone controls, PC controls, numbered
steps, tips — so the teach-me/screen-buddy flow can show one step at a time
on whichever screen Solo is using (`device="phone"` or `"pc"` trims the
controls to that screen).

Specific guides: **Fortnite** (Battle Royale), **Fall Guys**, **LEGO games**
(Star Wars / Harry Potter / Marvel / City style), **Injustice 2**, plus
Solo's own **Puffle Rush**, **Candy Rush**, **SpriteHollow** and
**Super Bear Rush**. Genre guides: shooter, racing, fighting, puzzle,
platformer (and Fall Guys doubles as the party-platformer guide).

## 4. Play-for-you wiring

Tools: `autoplay_plan(game, minutes=30, style="active")`,
`play_game_for_me(game, minutes=30, style="active")`, `play_on_pc(game)`.

The guides carry a `mode` (`single_player`, `online`, `both`, `varies`),
and that mode is the safety switch. Solo's standing rules are enforced in
`knowledge.py` **and** in the mobile service itself:

- **Permission first, every time.** `play_game_for_me` and `play_on_pc` ask
  through `confirm_callback` before doing anything; no callback or a "no"
  means nothing starts (the plan is still shown).
- **Single-player only.** Guides marked online (Fortnite, Fall Guys) or
  "varies" are refused, plainly. Injustice 2 ("both") is allowed for its
  single-player parts only (story/towers/arcade), with that warning in the
  plan. The Android service independently stops itself if an
  online/multiplayer/ranked screen appears.
- **1 minute to 2 hours.** Minutes are clamped to 1–120 here, matching the
  service's own clamp; the plan says when it clamped.
- **STOP the whole time.** The mobile service floats a red STOP button over
  the game for the whole session; on PC the desktop agent stops with ESC or
  "stop the agent".
- **Never buy/pay/delete/login.** Those words are blocked in the plan's
  tap list and in the service's own blocked-word list.
- **Per-game learning.** The service keeps a separate learned profile per
  game package (buttons that worked, safe tap spots); the plan feeds it the
  guide's safe-button words and steps as its starting knowledge.

### Mobile flow (what actually happens)

1. Solo asks Jarvis to play a game. `play_game_for_me` checks the guide's
   mode, clamps the length, and asks permission out loud.
2. On "yes" it returns the session plan and the start steps: open Jarvis on
   the phone → Games tab (Autoplay) → pick the game, set the minutes → Start
   autoplay. `JarvisAutoplayService.startSession` then runs the session,
   learning the game as it goes, STOP button on screen.

**Honest limit:** the session itself is started inside the phone app,
because Android only lets an accessibility service run after Solo turns it
on in Settings and confirms in the app — there is no existing PC→phone
channel that starts a session remotely, and this pack does not fake one.
What the PC side adds is the guide knowledge, the safety gate, and the
permission ask.

### PC flow (what actually happens)

`play_on_pc` builds a task from the guide's steps (plus the never-buy /
never-online rules) and hands it to the existing desktop agent
(`desktop_agent.start_background`), which plays by looking at the screen
with the vision model, one small action at a time, with its own risky-click
checks and modes (including guide mode, which never clicks).

**Honest limits:** the PC agent is a helper, not a pro player — it needs the
game window visible, it plays slowly, and fast or precise games may beat
it. There is no per-game learning profile on PC (that lives in the mobile
service), and the same single-player refusal applies.

## Tests

`tests/test_knowledge_pack.py` — 23 tests: holiday computation across years
(Thanksgiving/Easter/MLK/Mother's Day/Memorial Day/DST for 2024–2030),
lesson and guide data integrity, the teach/how-to-play step flows, the
play-for-you safety rules (online refusal, permission gate, minute
clamping, single-player-parts rule for Injustice 2), and the
every-tool-has-a-docstring guard. Run with
`python -m pytest tests/test_knowledge_pack.py`.
