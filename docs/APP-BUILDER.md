# App builder — describe it, build the real APK, send it to the store

Solo asked for the whole Studio / RemakeCraft chain inside Jarvis too, so
Jarvis can do exactly what those apps do:

1. **Describe it** → a feature blueprint (already here: `reengineer`).
2. **Re-craft skills** → a fresh, original Android project from the
   blueprint (already here: `recraft`, PR #21).
3. **Actually build the project** → a real APK comes out (**new**).
4. **Send to my Store** → the finished build joins the Bear Den Store
   (**new**).

Steps 3 and 4 live in `app_builder.py`. The PolyForge engine (PR #22) is
the *game* pipeline — describe a game, get a playable game. This is the
*app* pipeline: described or re-crafted apps become Android projects that
GitHub compiles into APKs.

## The tools (both brains can use them)

| Tool | What it does |
|---|---|
| `build_app` | From a description (or the newest saved blueprint), generate the Android project, add the GitHub Actions build workflow, and verify the description checklist against the blueprint. |
| `publish_app_build` | Ask Solo, then create the app's own repo under Solo's GitHub account and push the project through Jarvis's existing GitHub connect. The push starts the build. |
| `app_build_status` | Plain-words build status; when the run passes, the release APK's download link. |
| `send_to_bear_den_store` | Ask Solo, then add the finished app to the Bear Den Store catalog — only when a real APK release exists. |

The phone app reaches these the same way it reaches every tool (through
the PC server), and Lilbear can drive them too — they are ordinary entries
in `tools.TOOLS`, which both brains share.

## How the APK gets built

The generated project carries `.github/workflows/build-apk.yml` — the
standard workflow Solo's projects use (checkout, Temurin 17, Gradle 8.9,
`gradle assembleDebug`, upload the APK), plus a last step that publishes
the APK as the repo's **v1.0 GitHub release**. That gives the store entry
one steady download link:
`https://github.com/solo23cute/<app>/releases/download/v1.0/<app>.apk`.

GitHub access is Jarvis's existing GitHub connect (`github_connect.py`) —
the sign-in Solo already made inside Jarvis. No new key, no new storage.

## How the store send works

The Bear Den Store app reads its catalog **live** from
`catalog.json` in `solo23cute/Bear-Den-Games-Store` (it fetches
`raw.githubusercontent.com/solo23cute/Bear-Den-Games-Store/main/catalog.json`,
with a bundled copy as fallback). So sending to the store = one commit
that adds or replaces the app's entry in that file. The store app itself
does **not** need rebuilding for the entry to appear; it shows up the
next time the store loads its list.

## Safety rules (same as everywhere in Solo's projects)

- The project is built **exactly** from the described blueprint. The
  checklist in `build_app`'s answer names every feature and whether it
  got its screen; anything not covered is said out loud, never hidden.
- **Payments are never generated.** If a blueprint mentions payments,
  `build_app` stops, builds nothing, and asks Solo.
- Deconstruction stays limited to apps Solo owns or is licensed to study
  (the `recraft` / `reengineer` rule).
- Creating the GitHub repo and sending to the store **ask Solo first**
  (the shared confirm prompt). Nothing is sent automatically.
- No guardrail-free mode, no credential vaults — nothing new is stored; the
  build rides on the GitHub connection Solo already made.

## Honest limits

- GitHub only accepts a workflow file from a sign-in that has the
  **workflow permission**. If Solo's GitHub token was made without it,
  `publish_app_build` pushes everything else, says plainly that the
  workflow file was refused and nothing is building yet, and Solo adds
  the permission and says publish again.
- A repo's first build only starts once the project is pushed; the
  release APK appears when that run finishes. `app_build_status` never
  claims an APK exists before the release is really there.
- The generated app is the Re-craft generator's honest output: local,
  offline screens per feature area. Server-side features of an original
  app stay local equivalents, exactly as Re-craft already documents.
- Merging this PR and running a real build still needs Solo's taps, in
  order: PR #24 (second brain) → the mobile in-app brain PR → this PR →
  then the Build Windows exe rerun so the PC program includes it all.
