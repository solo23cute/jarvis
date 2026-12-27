# Craft Anything in Jarvis

Craft Anything is the single front door for the existing Re-engineer and Re-craft engines.

## What it does
1. Analyze an app concept, a source file list, an APK, or a source ZIP.
2. Build a feature blueprint covering screens, functionality, data, and flows.
3. Save the shared blueprint so it can move between Re-engineer and Re-craft.
4. Generate a fresh Android starter project in a selected Jarvis theme.
5. Produce a project folder and ZIP for review/building.

## Jarvis tool

Use `craft_anything` with:
- `action="analyze"`: provide `name`, `description`, and/or `file_list`.
- `action="inspect"`: provide `path` to an APK or source ZIP.
- `action="build"`: use the saved blueprint or provide a new `path`; set `name`, `theme`, and optional `brief`.
- `action="themes"`: list available themes.

Example:
```python
craft_anything(
    action="analyze",
    name="My New App",
    description="A private organizer with projects, reminders, and photo notes."
)
craft_anything(action="build", name="My New App", theme="bear")
```

## Boundaries
- Only analyze apps the user owns or is licensed to study.
- This produces an original feature-level rebuild, not a proprietary source-code clone.
- Server-side services are not magically recreated; integrations need their own credentials and implementation.
- Payment processing is never generated. Camera support and other platform-specific capabilities may be reported as follow-up work.
- Generated projects must be reviewed, built, and tested before distribution. No build or release is implied by a generated ZIP.

This adapter deliberately delegates to `reengineer.py` and `recraft.py`; it does not fork their parsers or generator.
