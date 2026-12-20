#!/usr/bin/env bash
# Build dist/Jarvis.apk (the Jarvis phone app) and android/arcade-template.apk (the game shell
# that Jarvis uses to build a game APK for your phone) without Android Studio or Gradle.
# Needs: JDK 17+, Android SDK cmdline-tools (sdkmanager), platforms;android-34, build-tools;34.0.0, Pillow.
# Set ANDROID_HOME and JAVA_HOME first, for example:
#   export JAVA_HOME=/path/to/jdk-17 ANDROID_HOME=/path/to/android-sdk
#   bash android/build_apk.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/android/build"
OUT="$ROOT/dist"
SDK="${ANDROID_HOME:?Set ANDROID_HOME to your Android SDK folder}"
BT="$SDK/build-tools/34.0.0"
PLATFORM="$SDK/platforms/android-34/android.jar"
KEYSTORE="$ROOT/android/jarvis-release.keystore"
KS_PASS="jarvis123"

PYTHON="${PYTHON:-python3}"
rm -rf "$BUILD" && mkdir -p "$BUILD" "$OUT"

# Make app icons from web/icon.png
make_icons() {
  local res="$1"
  mkdir -p "$res/mipmap-mdpi" "$res/mipmap-hdpi" "$res/mipmap-xhdpi" "$res/mipmap-xxhdpi" "$res/mipmap-xxxhdpi"
  "$PYTHON" - "$ROOT/web/icon.png" "$res" <<'PY'
import os, sys
from PIL import Image
src = Image.open(sys.argv[1]).convert("RGBA")
res = sys.argv[2]
sizes = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
for name, size in sizes.items():
    folder = f"{res}/mipmap-{name}"
    icon = src.resize((size, size), Image.LANCZOS)
    icon.save(f"{folder}/ic_launcher.png")
    icon.save(f"{folder}/ic_launcher_round.png")
    # Adaptive icon foreground (Android 8+): transparent 108 canvas with the icon in the safe zone.
    canvas = Image.new("RGBA", (108, 108), (0, 0, 0, 0))
    fg = src.resize((70, 70), Image.LANCZOS)
    canvas.alpha_composite(fg, (19, 19))
    canvas.resize((size, size), Image.LANCZOS).save(f"{folder}/ic_launcher_foreground.png")
anydpi = f"{res}/mipmap-anydpi-v26"
os.makedirs(anydpi, exist_ok=True)
adaptive = '''<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background"/>
    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
</adaptive-icon>
'''
for fn in ("ic_launcher.xml", "ic_launcher_round.xml"):
    open(f"{anydpi}/{fn}", "w").write(adaptive)
os.makedirs(f"{res}/values", exist_ok=True)
open(f"{res}/values/colors.xml", "w").write('<?xml version="1.0" encoding="utf-8"?>\n<resources><color name="ic_launcher_background">#07090D</color></resources>\n')
PY
}

# compile_app <source dir> <work name> <extra aapt2 link args...>
# Sets LINKED to the unsigned apk path.
compile_app() {
  local src="$1" name="$2"
  shift 2
  local work="$BUILD/$name"
  rm -rf "$work" && mkdir -p "$work/classes" "$work/dex" "$work/res_gen"
  "$JAVA_HOME/bin/javac" --release 8 -cp "$PLATFORM" -d "$work/classes" $(find "$src/java" -name '*.java')
  "$BT/d8" --lib "$PLATFORM" --output "$work/dex" $(find "$work/classes" -name '*.class')
  "$BT/aapt2" compile --dir "$src/res" -o "$work/res.zip"
  "$BT/aapt2" link -I "$PLATFORM" --manifest "$src/AndroidManifest.xml" \
    -R "$work/res.zip" --auto-add-overlay --java "$work/gen" -o "$work/unsigned.apk" "$@"
  (cd "$work/dex" && zip -q "$work/unsigned.apk" classes.dex)
  "$BT/zipalign" -f 4 "$work/unsigned.apk" "$work/aligned.apk"
  LINKED="$work/aligned.apk"
}

# 1. Game shell template -> android/arcade-template.apk (signed later by apk_builder.py and by the phone app)
ARCADE="$ROOT/android/arcade/src/main"
make_icons "$ARCADE/res"
compile_app "$ARCADE" "arcade" -A "$ARCADE/assets"
cp "$LINKED" "$ROOT/android/arcade-template.apk"
echo "Built $ROOT/android/arcade-template.apk"

# 2. Bundle the guides and the game shell into web/*.js so the phone app can work with no PC
"$PYTHON" - "$ROOT" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
guides = {p.stem: p.read_text() for p in sorted((root / "knowledge").glob("*.md"))}
(root / "web" / "knowledge.js").write_text("/* Jarvis guides bundled for the phone brain. */\nwindow.JARVIS_KNOWLEDGE = " + json.dumps(guides) + ";\n")
PY
"$PYTHON" "$ROOT/apk_builder.py" --phone-data

# 3. Jarvis phone app -> dist/Jarvis.apk
APP="$ROOT/android/app/src/main"
make_icons "$APP/res"
compile_app "$APP" "jarvis" -A "$ROOT/web"
if [ ! -f "$KEYSTORE" ]; then
  "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$KEYSTORE" -alias jarvis -keyalg RSA -keysize 2048 \
    -validity 10000 -storepass "$KS_PASS" -keypass "$KS_PASS" \
    -dname "CN=Jarvis, OU=Personal, O=Jarvis, L=Local, C=US"
fi
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-key-alias jarvis \
  --ks-pass "pass:$KS_PASS" --key-pass "pass:$KS_PASS" \
  --out "$OUT/Jarvis.apk" "$LINKED"
"$BT/apksigner" verify "$OUT/Jarvis.apk"
echo "Built $OUT/Jarvis.apk"
