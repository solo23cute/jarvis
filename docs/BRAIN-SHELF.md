# Brain shelf — a phone brain Solo picks and downloads

Solo's Jarvis-others research (2026-12-30, top-5 #3) named the
friendliest proven shape for closing the phone's oldest gap — its
offline brain only does fixed commands — as PocketPal AI's (MIT):
a **model catalog that fits a brain to your phone**, and personas
("Pals") that each carry their own pick. Re-engineered here in
original code; Solo approved the build on 2026-12-31.

## The shelf

Five small free GGUF brains (Q4_K_M), each labelled in plain words,
sized against a **4 GB** Galaxy A17 — the smallest A17 variant, so a
brain marked "fits" fits hers whichever she has. A model may use at
most ~55% of that in the fit check; the biggest brain is listed
honestly as **tight**, never hidden.

| Shelf name | Brain | Label | ~Size | Fit |
|---|---|---|---|---|
| swift-cub | Qwen2.5 0.5B | Tiny and quick | 0.4 GB | fits |
| quick-bear | Llama 3.2 1B | Fast and light | 0.8 GB | fits |
| steady-bear | Qwen2.5 1.5B | A step smarter, still light | 1.0 GB | fits |
| clever-bear | Qwen2.5 3B | Smarter — bigger download | 1.9 GB | fits |
| big-bear | Phi-3.5 mini 3.8B | Smartest — tight on this phone | 2.4 GB | tight |

Downloads are free, once, from the models' own Hugging Face repos —
no account, no key.

## What is real

- **The catalog** — identical data in `brain_shelf.py` (PC) and in
  the mobile app's brain core (`BRAIN_SHELF` in `index.html`), so
  the shelf is the same shelf everywhere.
- **Per-persona picks** — on the PC in `~/.jarvis/brain_shelf.json`
  (override: `JARVIS_BRAIN_SHELF`); on the phone in the app store
  (`store.brainShelf.picks`), set from the **Brain Shelf** section
  of the Agent tab, one pick per brain (Jarvis / Lilbear).
- **The download** — `brain_shelf.download()` streams a brain into
  `~/.jarvis/phone_brains/` (override: `JARVIS_BRAIN_SHELF_DIR`)
  with a free-space check first, the same pattern `get_model.py`
  uses for the PC brain. On the phone, the Download button asks the
  app's native side to fetch the file; when the app build can't,
  the page says so plainly instead of pretending.

## What is not real yet — on the record

**The on-device inference runtime.** The Android app has no
llama.cpp-style runtime wired in, so a downloaded brain file is
*ready* for one but nothing runs it on the phone today. The shelf
never claims a pick is "thinking": the status text on both sides
says the built-in smarts still answer. Wiring the runtime is a
separate later build; this one is the shelf — catalog, picks, fit,
download, honest status.

A persona's shelf pick is its **phone** brain. On the PC the same
persona keeps thinking through the brain connector / built-in
brains; the shelf never rewrites PC settings.

## Tools

- `brain_shelf_list` — the shelf, downloads, picks, and the honest
  runtime note.
- `brain_shelf_pick` — save a persona's pick.
- `brain_shelf_download` — fetch a brain to the PC, ready to copy
  to the phone.

Tests: `python -m pytest tests/test_brain_shelf.py` and the shelf
coverage in `mobile/tests/shelf.test.js`.
