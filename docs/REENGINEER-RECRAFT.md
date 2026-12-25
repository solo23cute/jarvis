# Re-engineer + Re-craft — what was ported, and how

Two of Solo's other projects now live inside Jarvis, the same way the
Clicker talents did (see [MERGED-FROM-CLICKER.md](MERGED-FROM-CLICKER.md)):

- **Re-engineer** — from **Lil-Bear AI Studio** (`lib/reengineer.ts`):
  paste a file list and/or describe an app in plain words, and get a
  plain-words blueprint: the screens it likely has, which of 18 feature
  types it uses (each explained in simple words, with the evidence that
  gave it away), the data it keeps, how a person moves through it, and a
  6-step plan to rebuild it fresh. Fully offline, no AI brain needed.
- **Re-craft** — from **RemakeCraft** (the Kotlin Android app): take one
  of Solo's own APKs (or a source ZIP) apart into the same kind of
  blueprint — real manifest details, permissions, components, and feature
  signals found in the code — then generate a **brand-new, original**
  Android project (new package `com.recraft.<app>`, new code, new art)
  with working local screens for each feature area found, in one of six
  themes. **Bear Red & Black** is the default, matching Jarvis.

Both write the same blueprint shape (the RemakeCraft feature blueprint),
so a blueprint from either tool can feed the other.

## Files

| File | What it is |
|---|---|
| `reengineer.py` | The AI Studio analyser in Python: file-list parsing, screen/feature/data detection (all 18 feature rules with their simple-words explanations), flow lines, the rebuild plan, the shared blueprint dict + report printer, and the `reengineer` tool (actions `analyze`, `report`). Blueprints save to `assistant/reengineer/` (`JARVIS_REENGINEER_DIR` overrides). |
| `axml.py` | The binary-XML (AXML) manifest parser and DEX string reader — a faithful Python port of RemakeCraft's `AxmlParser.kt` and `DexStrings`: little-endian reads, UTF-8/UTF-16 string pools, typed attribute values (strings, ints, hex, booleans, references), element tree, and the bounded DEX `string_ids` scan. |
| `recraft.py` | APK + source-ZIP deconstruction (`inspect_apk`, `inspect_source_zip`), the screen planner, the six themes, the Kotlin project generator (settings/build files, manifest, resources, one `MainActivity.kt` with a working local screen per planned area), and the `recraft` tool (actions `inspect`, `build`, `themes`). Projects + ZIPs land in `assistant/recraft/` (`JARVIS_RECRAFT_DIR` overrides). |
| `gui.py` | New **🛠 App maker** row under the GitHub row: **🔍 Take it apart** (name + plain-words description → blueprint in chat) and **♻️ Re-craft an app** (pick an `.apk`/`.zip` → blueprint in chat → offered a fresh build: name + theme). |
| `tools.py` | Registers both tools with the brain (voice/chat too): "take apart the app…" / "re-craft this APK…". |
| `tests/test_reengineer_recraft.py` | Unit tests (see the honesty note below). |

## The rules that came with them (unchanged)

- **Only apps Solo owns or is licensed to study.** The GUI row, the tool
  descriptions and the generated READMEs all say so. The output is a
  *feature blueprint* — what the app does — never its code, art, text or
  assets.
- **Payments are never generated.** A detected payments feature becomes a
  plain note ("manual setup only"); anything server-shaped (accounts,
  cloud sync, chat) becomes a local, offline equivalent, exactly as
  RemakeCraft does. Banking/payment apps stay blocked by Jarvis's normal
  safety, and anything that would buy, pay, delete or log in still asks
  first.
- **No DRM, signature or license-check bypass, ever.** Nothing here reads
  or stores passwords or tokens.
- The DEX scan is bounded on purpose (120,000 strings / 2M characters),
  same as the Kotlin original — it looks for feature *signals*, it does
  not dump an app's code.

## Deliberate adaptations (not bugs)

- The AI Studio original saved "starter project" files as empty
  placeholders for its web editor; here the analyse step saves the
  blueprint plus a short build note per screen, and **re-craft's
  generator is what writes real starter projects**.
- RemakeCraft on Android inspected APKs shared into the app; here the
  input is a file path (GUI picker, or the `recraft` tool from chat).
- The generated Settings screen's wording says the app was "re-crafted
  with Jarvis's RemakeCraft tools" instead of the Android app's line.
- Storage follows Jarvis's existing layout (`assistant/…` next to the
  other tools' data) instead of Android app storage.

## Tests — written, not run (honest note)

`tests/test_reengineer_recraft.py` covers the analyser (detection,
payments warning, blueprint shape), the report/JSON round-trip, the
manifest parser against a **synthetic binary manifest built byte by
byte** in the test, the DEX reader, APK + source-ZIP inspection, screen
planning, and project generation into a temp folder. The jarvis repo has
no test CI and these were **not executed** while writing this PR — run
them once before merging:

```
python -m unittest tests.test_reengineer_recraft
```

Known pre-existing failures on `main`, unrelated to this PR (from the
PR #18 test run): the hologram-ball orb-frame test, the quick-commands
"open" allowlist test, and the themes orb-red test.
