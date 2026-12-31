# Craft Anything

Craft Anything is Jarvis's single entry point for the existing Lil Bear Studio Re-engineer and RemakeCraft Re-craft engines.

- `action="analyze"`: turn an app/game description or source file list into a feature blueprint.
- `action="inspect"`: inspect an APK or source ZIP that the user owns or is licensed to study.
- `action="build"`: generate a fresh, original project from the saved blueprint or a supplied APK/ZIP.
- `action="themes"`: list the shared Re-craft themes.

The adapter delegates to `reengineer.py` and `recraft.py`; it does not fork their parsers or generator. Existing Re-engineer, Re-craft, and app-builder tools remain available.

Generated projects are original implementations, not copies of proprietary code, artwork, text, branding, or assets. Payments are never generated. A generated project still needs a real build and tests before it can be called ready.
