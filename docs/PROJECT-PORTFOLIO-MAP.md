# Project portfolio and repository consolidation map

**Audit date:** 2026-12-27  
**Purpose:** identify canonical working repositories, likely copies, separate companion apps, recovered ZIP contents, and work that should flow into Jarvis without deleting or flattening the original projects.

## Preservation rules

- Jarvis is the central assistant and shared capability hub. It does not replace the standalone games, creator apps, or store.
- Keep every original repository and its releases until the owner approves an archive or deletion after a verified migration.
- Similar names are not proof of duplicate code. Compare file/blob history and unique features before consolidating.
- A copied feature can be ported into Jarvis while the source app remains installable and independently maintained.
- A prerelease APK is labelled as a prerelease; no debug build is represented as stable.
- Never merge protected/DO NOT MERGE PRs or publish a release without explicit approval.

## Canonical repositories and their roles

| Product | Canonical working repository | Keep separate? | Jarvis integration target |
|---|---|---:|---|
| Jarvis | solo23cute/jarvis | Central app | Main assistant, PC/mobile control, brain router, GitHub/project repair, Craft Anything, Wingman |
| Lil Bear AI Studio / AI Lady Bear Studio | solo23cute/Lil-Bear-AI-Studio | Yes | Lilbear brain, Re-engineer front door, Studio personality and creator workflow |
| RemakeCraft | solo23cute/RemakeCraft | Yes | Re-craft analysis, feature blueprint and fresh original app generation |
| PolyForge 3D | solo23cute/PolyForge-3D | Yes | Model import, cutout, recolor, texture and export skills |
| Clicker AI Buddy | solo23cute/clicker | Yes, source retained | Timers, research, knowledge base, MCP, named agents, suggestions, streamer coach, Bluetooth repair, desktop modes |
| Candy Rush | solo23cute/Candy-Rush-mobile-game- | Yes | Game-specific creation, diagnostics, level design and build workflow |
| Puffle Rush | solo23cute/Puffle-Rush-Game | Yes | Game-specific creation, stage/catalog diagnostics and build workflow |
| SpriteHollow | solo23cute/SpriteHollow | Yes | Game-specific creation, collection/Care Codex diagnostics and build workflow |
| Armyverse / Omniverse | solo23cute/omniverse | Yes | World-design, project inspection and build/test coordination |
| Super Bear Rush | solo23cute/Super-Bear-Rush | Yes | Godot project inspection, asset/model validation and build/test coordination |
| Bear Den Store | solo23cute/Bear-Den-Store | Yes | Verified project catalog, release/download destinations and status labels |

Web companions remain separate distribution targets: Candy-Rush-web, SpriteHollow-web, and Super-Bear-Rush-web. They are not automatically duplicates of their Android/desktop source projects.

## Repository-copy findings

### SpriteHollow

- SpriteHollow is the active main repository: 1,604 tracked tree entries at the audit snapshot, pushed 2026-12-27.
- sprite-hollow and The-Sprite-Hollow-Mobile-Game-V.30.00 are **exact duplicates** at the inspected main-branch snapshot: 45 files each, all 45 paths and blob SHAs identical.
- The-Sprite-Hollows-Virtual-Pet-Moblie-Game is not an exact duplicate. It has 328 files; 141 paths overlap with the active SpriteHollow tree, of which 56 blob SHAs match and 85 differ; it also has 187 unique paths. Preserve and reconcile its unique work before any archive decision.
- The-Sprite-Hollow-V.3.4.5.V55, sprite-collect-and-care-and-merge-and-level-up-mobile, and sprite-collect-and-care-and-merge-and-level-up-mobile-game have empty trees in the repository listing. Mid-Sprite-Hollow is a one-KB stub. Keep as historical references until the owner decides otherwise.
- SpriteHollow-web is a distinct playable web distribution and stays separate. Super-Bear-Rush-web was an empty scaffold at the audit snapshot; Candy-Rush-web is a small separate web deployment repo.

### Puffle Rush

- Puffle-Rush-Game remains the release/canonical reference: the published release snapshot found was v1.40, while newer source work has progressed beyond the published release; verify the exact source version at the next release gate.
- puffle-rush, Puffle-Rush2, puuffe, puffle-rush-endless-runner-features, and stunning-sniffle are additional candidates. The main tree and the puffle-rush / Puffle-Rush2 trees have no identical file paths in the sampled tree comparison, so they are **not proven duplicates**. Compare feature lists, assets, releases, and commit history before moving anything.
- puffle-rush-endless-runner-features was empty at the repository metadata snapshot. puuffe is a separate Kotlin repo and stunning-sniffle is an additional endless-runner candidate; neither is proven identical to the main Puffle Rush repository. Do not mistake an empty repository for a completed feature port.

### Candy Rush

- Candy-Rush-mobile-game- is the canonical Kotlin/Android game repository and current source of truth.
- Candy-RUSH is an earlier JavaScript/Android implementation. Only two paths overlap in the tree comparison and both have different blob SHAs. Treat it as an earlier implementation/reference, not an exact duplicate to delete.
- Candy-Rush-web is a separate web target.

### Other repositories

- storyverse-ai-android is an empty repository at the inspected snapshot. Muse described it as a Pocket-FM-style audio story app and the owner placed it on the back burner. Keep the idea on the roadmap; do not claim a working app exists.
- UV-texture-app is a separate small texture-tool repository. Review its useful texture workflows against PolyForge before deciding whether it is a standalone tool or a reusable component.
- omniverse is the Armyverse repository. Its current repository description identifies a browser-based HTML Canvas/JavaScript project; validate the actual branch/source before claiming the Godot migration is complete.
- clicker remains the source repository for the Clicker AI Buddy feature port. Its useful capabilities are documented in Jarvis's MERGED-FROM-CLICKER.md; keep the original repo until parity and provenance checks pass.


## Complete repository inventory at the audit snapshot

The authenticated account listing returned 29 repositories. They are accounted for below; this is a status map, not an instruction to delete any.

- **Main apps/games/tools:** jarvis, Lil-Bear-AI-Studio, RemakeCraft, PolyForge-3D, clicker, Bear-Den-Store, Candy-Rush-mobile-game-, Puffle-Rush-Game, SpriteHollow, Super-Bear-Rush, omniverse, UV-texture-app, storyverse-ai-android.
- **Web companions/deployments:** SpriteHollow-web, Candy-Rush-web, Super-Bear-Rush-web.
- **SpriteHollow historical/candidate repositories:** sprite-hollow, The-Sprite-Hollow-Mobile-Game-V.30.00, The-Sprite-Hollow-V.3.4.5.V55, The-Sprite-Hollows-Virtual-Pet-Moblie-Game, Mid-Sprite-Hollow, sprite-collect-and-care-and-merge-and-level-up-mobile-game, sprite-collect-and-care-and-merge-and-level-up-mobile.
- **Puffle Rush historical/candidate repositories:** puffle-rush, Puffle-Rush2, puuffe, puffle-rush-endless-runner-features, stunning-sniffle.
- **Earlier Candy implementation:** Candy-RUSH.

## Recovered ZIP evidence

- Super_Bear_Rush_Development_Plan.zip and Super-Bear-Rush-project.zip contain the same 74 common files with identical SHA-256 hashes. The Development Plan ZIP adds exactly three files: DEVELOPMENT_COMPLETION_PLAN.md, IMPLEMENTATION_STATUS.md, and tests/validate_project_assets.py. The plan ZIP is therefore the more complete archive; do not maintain two divergent copies.
- The Super Bear Rush archive is a Godot 4.4.1 proof slice, not a completed full game. Its README explicitly says the primitive bear is a proof model and that the full game still needs a properly modelled/rigged bear and animation clips. The completion plan keeps the original 2D Super Bear Run APK untouched while folding its content into the new 3D game's scope.
- Super Bear recovery ZIPs contain the original small APK, recovered character/collectible catalogs, strings, and reconciliation reports. These are recovery evidence and must be reconciled with stable IDs; they are not proof of a finished 3D release.
- your_files.zip contains historical APKs for Armyverse, Bear Den Games Store v1.3.0, Jarvis Mobile, RemakeCraft and Super Bear Run, plus a nested Puffle level-design image ZIP. Verify release age, package identity and signing before offering these old APKs as current downloads.
- Candy-Rush-world-art-mechanics-upgrade.zip contains a large Kotlin/Android source snapshot, renderer/engine source, game catalog, save/audio systems, GLB models, textures, and design roadmap. It also contains an encrypted keystore artifact; do not assume it is a usable or safe signing credential.
- lil-bear-foundation.zip is a separate **development scaffold** for a private single-user Android/web personal assistant (Expo client + FastAPI service). Its README explicitly says authentication, database persistence, model access, integrations, background workers, voice and deployment are planned, not completed. Its Meta AI capability parity file is a checklist, not implemented functionality. Do not conflate it with the Lil-Bear AI Studio repository or list it as a released app.
- The Muse export is a TXT transcript rather than a separate Recraft ZIP; the Recraft discussion is contained inside the Muse export.

## Bear Den Store state

- Store PR #1 adds the published RemakeCraft v0.3.0 debug/prerelease APK and PolyForge 3D v1.1.6 prerelease APK as clearly labelled previews; it also lists Clicker AI Buddy v3.5.11's verified APK/EXE/Chrome-extension assets.
- Lil Bear / AI Lady Bear Studio remains listed as development-only because no public release APK was found. StoryVerse AI is labelled planned/no build, and UV Texture Tool is labelled development/no release.
- The store's existing Puffle Rush, Candy Rush and SpriteHollow release cards remain linked to published releases. Super Bear Rush and Armyverse remain development/playtest entries. Jarvis remains withheld pending the signing/security review.
- PR #1 is draft and not merged/deployed.

## Jarvis integration and remaining validation

- Jarvis PR #31 now contains Craft Anything, the Wingman paired-control bridge, the PC screen helper/approval flow, and three selectable brain profiles: Jarvis, Lilbear and Ultron. (The paid OpenAI Live speech-to-speech piece was removed by owner decision \u2014 free local voice only.)
- Ultron is a strategic role/persona using Jarvis's configured model transport and tool registry, not a separate trained model or provider account.
- PC desktop vision uses Jarvis's local screenshot/vision path. The current phone screen-read feature shares accessibility text after consent, not continuous screenshots.
- Validate that Re-engineer/Re-craft, PolyForge model tools, APK build, Send to Store, GitHub inspection, CI log diagnosis, and project repair operate end-to-end—not just that the menu or tool exists.
- No repositories, signing credentials, releases, or user data are deleted/rotated/overwritten by this audit.
