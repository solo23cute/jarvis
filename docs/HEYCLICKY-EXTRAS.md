# HeyClicky-style extras

On 2026-12-25, Solo asked for the HeyClicky-style extras Jarvis did not have
yet: guided step-by-step walkthroughs, bigger on-screen drawings, and
voice-set routines. (HeyClicky is a commercial product; only the feature
ideas were taken — every line here is original Jarvis code, in Jarvis's own
structure: flat modules with a `TOOLS` dict, registered in `tools.py`.)

This work sits on top of PR #17 (`feat/merge-clicker`) and was written
entirely through the GitHub API — the code in this PR has **not been run
yet**, because the repo has no test workflow in CI (the only workflow,
`build-exe.yml`, runs by hand). The tests in
`tests/test_heyclicky_extras.py` are written and ready; they need one local
run (`python -m unittest tests.test_heyclicky_extras`) before this PR
merges. The 3 known pre-existing failures on main (`test_hologram_ball`
orb frame, `test_quick_commands` open allowlist, `test_themes` orb red)
are unrelated to this change.

## What was added

| # | Feature | Where it lives | How Solo uses it |
|---|---------|----------------|------------------|
| 1 | Guided walkthroughs | `walkthrough.py` (new `walkthrough` tool) + a "🧭 Walk me through" button beside Teach/point in `gui.py` | "Jarvis, walk me through changing my OBS bitrate." Jarvis speaks one step at a time, draws the buddy's circle + numbered marker on that step's target, and moves on when Solo clicks / the screen clearly changes, or when Solo says "next". "Back", "repeat" and "stop" work any time. |
| 2 | Bigger buddy drawings | `buddy_draw.py` (new `buddy_draw` tool) | Circle and arrow (as before), plus freehand **sketch strokes**, **numbered step markers**, and **picture cards** (a small card pinned near a spot: icon + title + a few words), all in the buddy's red/black style, shown in one transparent overlay. |
| 3 | Voice routines | `routines.py` (new `routine` tool) + scheduler started in `main.py` next to the reminder watcher | "Jarvis, every Tuesday at five, check my stream schedule." Saved to `routines.json` in the assistant data folder, fired on schedule through the normal request handler. List/delete by voice too ("what routines do I have", "delete the Tuesday routine" → `routine` tool). |

### Walkthrough details and honest limits

- Steps come from the brain (passed in as `steps`, one per line,
  `instruction :: target words`) or from the local vision model looking at
  the screen (`jarvis_vision.ask_screen` with a step-planning question).
  If neither works, the walkthrough honestly falls back to a single
  voice-guided step and says so.
- Finding a target uses the same OCR as Teach mode (pytesseract). No OCR,
  or the words are not on screen → no marker; Solo just says "next".
- "Solo did the step" detection is best-effort: a mouse click (pynput) or
  a visible screen change (a tiny downscaled picture is compared, needing
  a real change, so clocks and cursors do not trigger it). After two
  minutes detection quietly becomes voice-only; after ten minutes on one
  step the walkthrough stops and says why.
- **Banking and payment screens are never walked through** — the same
  rule as read-my-screen. If the task, or the screen mid-walkthrough,
  mentions a bank or a payment, the walkthrough stops and explains.

### Routine details and the safety gate

- Phrasing: "every Tuesday at five", "every weekday at 8:30 am", "every
  day at 17:45", "water the plants every morning at 7". A bare hour like
  "at five" is read as **PM**; "morning" means AM, "evening"/"night" PM.
  The confirmation always reads the schedule back in words ("every
  Tuesday at 5:00 PM") so a mis-hearing can be deleted and re-added.
- **Ask-first, always:** a routine whose action mentions buying, paying,
  deleting, logging in or passwords never runs by itself. When it comes
  due, Jarvis asks out loud on the PC; no approval → skipped for that
  slot, announced, and marked `skipped_needs_approval`. This matches the
  desktop agent's risky-step rule and the mobile agent's scheduled-task
  rule ("Scheduled tasks never do risky steps" — here they ask instead,
  because the PC has Solo nearby; they still never run unapproved).

## Mobile compatibility (assessment only — no mobile code in this PR)

Jarvis Mobile (`mobile/`, pure Java, Android 7–16) already has a floating
capsule (accessibility overlay), Ask-screen (reads the visible words on
demand), step-limited app tasks with ask-before buy/pay/send/delete/login
and banking/payment apps blocked, scheduled/conditional agent sessions,
and reminders with notifications. Against that:

| Feature | On mobile? | What it would take |
|---------|-----------|-------------------|
| Voice routines | **Carries over best — but still a separate build.** The phone already has scheduling (daily/once sessions, conditions like charging) and notifications, and the ask-first + banking/payment blocks already exist for app tasks. A mobile routines feature means porting the parser/scheduler to Java and firing actions through the phone's own command handler. Nothing about the desktop code runs on the phone as-is. |
| Guided walkthroughs | **Possible, as its own mobile build.** The ingredients exist: the capsule overlay can draw a highlight, accessibility gives the visible words and their screen bounds (better than desktop OCR), accessibility events can detect Solo's tap (the "next step" signal), and TTS can speak one step at a time. It needs a new Java walkthrough mode in the capsule; the desktop Python state machine is a design reference, not reusable code. |
| Bigger drawings | **Mostly does not translate.** The cursor buddy itself has no phone equivalent — a phone has no mouse cursor; the floating capsule is the phone's buddy. Circles/markers could be drawn inside the capsule's overlay window, but freehand sketching and picture cards drawn *over other apps* would need new overlay work and extra permissions, and are not planned. |
| Cursor buddy (existing desktop feature) | **Does not translate** — no cursor on a phone. The capsule already fills this role on mobile. |

Bottom line: routines are the natural first mobile follow-up; walkthroughs
are feasible on top of the capsule; the drawing kit stays a desktop
feature. Solo decides if and when any of that mobile work happens.

## Not in this PR

- The Chrome/browser extension for signed-in tabs (deferred in PR #17 as
  well — a separate decision for Solo).
- Any change to `mobile/` or to `.github/workflows/` (the GitHub App
  cannot write workflow files).
- The guardrail-free mode and the password vault (deliberately never ported,
  same as PR #17).
