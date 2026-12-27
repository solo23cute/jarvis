# Jarvis Knowledge, Creative Studio and Companion Expansion

These additions extend Jarvis without replacing its current UI, voice, identity or existing brains. Integrate capabilities through adapters; do not combine unrelated applications into one monolith.

## Dictation ecosystem
- YazSes (MSKazemi/yazses): offline-first push-to-talk voice typing on Windows/macOS/Linux using faster-whisper; meeting transcription and speaker labels.
- OpenWhispr (i-kosh/openopenwhispr): cross-platform cursor insertion, local Whisper/Parakeet and optional cloud models.
- VocaLinux (VocaHQ/vocalinux): offline Linux dictation with whisper.cpp/Vosk on X11 and Wayland.
- Reuse Jarvis's Vosk, faster-whisper, Windows Speech and SpeechRecognition support first.

Target adapter contract: availability, language/model choice, streaming partials, final transcript, timestamps, optional speaker labels, cancellation, explicit local/cloud status. Separate capture from transcription and text insertion. Never silently upload audio. Provide punctuation, custom vocabulary, optional cleanup, correction/undo and app-focus safeguards.

## 3D modeling and level design ecosystem
- Blender: artistic meshes, sculpting, UVs, rigging, animation, rendering and Geometry Nodes; glTF/GLB, OBJ, FBX, STL.
- FreeCAD: parametric CAD and engineering parts/assemblies; STEP, IGES, STL.
- OpenSCAD: script-defined parametric solids and CSG; SCAD, STL, OFF.
- Blockbench: voxel/low-poly game assets and texture painting; BBModel, glTF/GLB, OBJ.
- Godot: scene assembly, gameplay, playable levels and validation.
- TrenchBroom: 3D brush blockouts and level geometry.
- Godot Map Builder: brush editing inside Godot 4 and scene baking.
- Material Maker: procedural PBR material graphs.
- Tiled and LDtk: 2D tilemaps, entities and structured level data; TMX/JSON.

Jarvis should teach workflows, detect installed apps, launch only with approval, and help prepare/import/export assets. Keep apps optional; do not silently download huge installers. Respect each project's license and attribution.

## Worldwide holidays
world_calendar.py uses Nager.Date Community API v4 for annual country public holidays and subdivision codes. The worldwide next-7-days aggregation uses the still-supported v3 endpoint because v4 removed NextPublicHolidaysWorldwide; v3 is scheduled to reach end of life on 2027-01-31, so replace this adapter before then. Results cache locally for 24 hours and cached data can be used offline. Public, bank, school, authorities, optional and observance are distinct types where returned. Country and first-level subdivision coverage is not every city festival or religious observance; display source and uncertainty. Never infer a user's religion or subscribe them to observances without asking.

## Conversation and memory
Jarvis already has local conversation architecture and named agents with separate histories/memories. Extend it rather than duplicate it: searchable conversation history, project-linked recall, user-controlled retention/export/correction/deletion, and separate memories for Jarvis/Lil Bear/Ultron/Nexus. Support small talk, jokes, fun facts, encouragement and empathetic listening. Do not claim perfect recall or literal omniscience; search trusted references when unsure.

## Boundaries and verification
Keep Jarvis's existing interface as default; optional UI presets do not overwrite it. Require approval before opening apps, running generated scripts, installing tools, pushing repositories or uploading recordings. Tests cover pure helper behavior only; microphone capture, OS insertion, app launch, 3D import/export and live holiday API need platform tests. No claim of full integration until those pass.
