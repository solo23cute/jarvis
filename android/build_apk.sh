#!/usr/bin/env bash
# Build dist/Jarvis.apk from android/app without Android Studio or Gradle.
# Needs: JDK 17+, Android SDK cmdline-tools (sdkmanager), platforms;android-34, build-tools;34.0.0, Pillow.
# Set ANDROID_HOME and JAVA_HOME first, for example:
#   export JAVA_HOME=/path/to/jdk-17 ANDROID_HOME=/path/to/android-sdk
#   bash android/build_apk.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="$ROOT/android/app/src/main"
BUILD="$ROOT/android/build"
OUT="$ROOT/dist"
SDK="${ANDROID_HOME:?Set ANDROID_HOME to your Android SDK folder}"
BT="$SDK/build-tools/34.0.0"
PLATFORM="$SDK/platforms/android-34/android.jar"
KEYSTORE="$ROOT/android/jarvis-release.keystore"
KS_PASS="jarvis123"

PYTHON="${PYTHON:-python3}"
rm -rf "$BUILD" && mkdir -p "$BUILD/classes" "$BUILD/dex" "$OUT"

# 1. App icon from web/icon.png
mkdir -p "$APP/res/mipmap-mdpi" "$APP/res/mipmap-hdpi" "$APP/res/mipmap-xhdpi" "$APP/res/mipmap-xxhdpi" "$APP/res/mipmap-xxxhdpi"
"$PYTHON" - "$ROOT/web/icon.png" "$APP/res" <<'PY'
import sys
from PIL import Image
src = Image.open(sys.argv[1]).convert("RGBA")
for name, size in {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}.items():
    src.resize((size, size), Image.LANCZOS).save(f"{sys.argv[2]}/mipmap-{name}/ic_launcher.png")
PY

# 2. Compile Java
"$JAVA_HOME/bin/javac" --release 8 -cp "$PLATFORM" -d "$BUILD/classes" \
  "$APP/java/com/freebuff/jarvis/MainActivity.java"
"$BT/d8" --lib "$PLATFORM" --output "$BUILD/dex" $(find "$BUILD/classes" -name '*.class')

# 3. Compile and link resources
"$BT/aapt2" compile --dir "$APP/res" -o "$BUILD/res.zip"
"$BT/aapt2" link -I "$PLATFORM" --manifest "$APP/AndroidManifest.xml" \
  -R "$BUILD/res.zip" --auto-add-overlay --java "$BUILD/gen" -o "$BUILD/unsigned.apk"

# 4. Add the code and align
(cd "$BUILD/dex" && zip -q "$BUILD/unsigned.apk" classes.dex)
"$BT/zipalign" -f 4 "$BUILD/unsigned.apk" "$BUILD/aligned.apk"

# 5. Sign (creates a local signing key once; keep it to install future updates)
if [ ! -f "$KEYSTORE" ]; then
  "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$KEYSTORE" -alias jarvis -keyalg RSA -keysize 2048 \
    -validity 10000 -storepass "$KS_PASS" -keypass "$KS_PASS" \
    -dname "CN=Jarvis, OU=Personal, O=Jarvis, L=Local, C=US"
fi
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-key-alias jarvis \
  --ks-pass "pass:$KS_PASS" --key-pass "pass:$KS_PASS" \
  --out "$OUT/Jarvis.apk" "$BUILD/aligned.apk"
"$BT/apksigner" verify "$OUT/Jarvis.apk"
echo "Built $OUT/Jarvis.apk"
