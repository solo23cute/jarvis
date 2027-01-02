# Embedded-Brain Workflow Changes — apply via the GitHub web editor

Workflow files cannot be pushed through the connector (403), so these
three edits to `.github/workflows/build-exe.yml` are applied by hand in
the GitHub web editor, exactly as the Preview 3/4 fixes were. They make
the packaged exe carry Jarvis's brain inside it: the build downloads
the bundled model, packs it into the exe, and publishes the result as
Preview 5.

The model: `qwen2.5-1.5b-instruct-q4_k_m.gguf` from the official
`Qwen/Qwen2.5-1.5B-Instruct-GGUF` repo on Hugging Face (the brain
shelf's vetted "steady-bear", Apache-2.0, ~1.0 GB). The app side of
this change already landed on `feat/jarvis-embedded-brain`
(`config.BUNDLED_MODEL_PATH` = `bundled_model/qwen2.5-1.5b-instruct-q4_k_m.gguf`).

## Edit 1 — new step immediately BEFORE `- name: Build Jarvis.exe`

Insert this step between the "Install packages" step and the
"Build Jarvis.exe" step:

```yaml
      - name: Download the bundled brain model (inside Jarvis)
        shell: pwsh
        run: |
          New-Item -ItemType Directory -Force bundled_model | Out-Null
          curl.exe -L --fail -o bundled_model\qwen2.5-1.5b-instruct-q4_k_m.gguf https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf
          $size = (Get-Item bundled_model\qwen2.5-1.5b-instruct-q4_k_m.gguf).Length
          Write-Host "Bundled brain model size: $size bytes"
          if ($size -lt 900MB) { throw "Bundled brain model download looks truncated ($size bytes); refusing to build a brainless Jarvis." }
```

Why the size check: a truncated or error-page download must fail the
build loudly rather than ship a Jarvis whose brain is missing.

## Edit 2 — PyInstaller `--add-data` gains the bundled model

In the "Build Jarvis.exe" step, the line:

```
          --add-data "web;web" --add-data "knowledge;knowledge" --add-data "android;android" --add-data "personas;personas"
```

becomes:

```
          --add-data "web;web" --add-data "knowledge;knowledge" --add-data "android;android" --add-data "personas;personas" --add-data "bundled_model;bundled_model"
```

## Edit 3 — publish Preview 5

In the "Publish clearly labeled unsigned desktop preview" step:

```
          gh release create v5.3-preview.4 dist/Jarvis.exe dist/Jarvis-Mac.zip Jarvis-Mobile-QR.png Jarvis-Mobile-QR.svg --title "Jarvis v5.3 Preview 4 (unsigned desktop)"
```

becomes:

```
          gh release create v5.3-preview.5 dist/Jarvis.exe dist/Jarvis-Mac.zip Jarvis-Mobile-QR.png Jarvis-Mobile-QR.svg --title "Jarvis v5.3 Preview 5 (unsigned desktop)"
```

(The `--notes` text and `--prerelease` flag stay exactly as they are.
The pull-request guard on the step — `github.event_name !=
'pull_request'` — must stay exactly as is.)

## After the edit

Commit directly to `main` with a message like "Bundle Jarvis's brain
in the exe; publish Preview 5". The push triggers a fresh
"Build Windows exe and update release" run on main; when it succeeds,
the "Jarvis v5.3 Preview 5" release holds the new Jarvis.exe (expect
roughly 1.1 GB now — the ~104 MB exe plus the ~1.0 GB brain inside).
That is the copy Solo installs and tests: own window, audible voice,
brain/persona/look switching, and — new in Preview 5 — a working
built-in brain with no download prompt anywhere.
