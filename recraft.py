"""Re-craft: take an app apart, then build a fresh one in Solo's style.

Ported from RemakeCraft (solo23cute/RemakeCraft) — see
docs/REENGINEER-RECRAFT.md. Two halves:

  * Deconstruction: an APK file, or a source ZIP for an app Solo owns /
    is licensed to reuse, becomes a *feature blueprint* (screens, flow,
    feature areas, data signals). It reads the manifest (axml.py), the
    file inventory and code *strings* only. It never decompiles code into
    source, never copies assets out, never reads another installed app's
    private data, and never bypasses DRM, signature or licence checks.

  * Generation: the blueprint plus Solo's choices (new app name, theme)
    becomes a FRESH, original Android project — new package
    com.recraft.<app>, working local screens per feature area — written
    to the assistant data folder as a folder and a ZIP. Server-side
    features become local, offline equivalents; payments are NEVER
    generated, and camera is a documented manual follow-up.

Only re-craft apps you own or are licensed to study.
"""
import json
import os
import re
import time
import zipfile

import axml
from config import ASSISTANT_DIR
from reengineer import (FEATURE_VOCABULARY, LIBRARY_VOCABULARY,
                        blueprint_from_json, blueprint_report,
                        empty_blueprint, screen_kind)

MAX_ENTRY_BYTES = 64 * 1024 * 1024
MAX_DEX_STRINGS = 120_000
DEX_TEXT_CAP = 2_000_000


def _read_bounded(zf, name, max_bytes):
    """Read one zip entry, or None when it is bigger than max_bytes."""
    try:
        with zf.open(name) as fh:
            data = fh.read(max_bytes + 1)
    except (KeyError, RuntimeError, zipfile.BadZipFile):
        return None
    return data if len(data) <= max_bytes else None


def _add_feature(features, name, evidence):
    if not any(f["name"] == name for f in features):
        features.append({"name": name, "evidence": evidence})


def _resolve_name(pkg, name):
    if name.startswith(".") and pkg:
        return pkg + name
    if "." not in name and pkg:
        return pkg + "." + name
    return name


def _to_long(value):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _to_int(value):
    result = _to_long(value)
    return result if result is not None else None


# --------------------------------------------------------------------- APK

def inspect_apk(path):
    """Deconstruct an APK file into a feature blueprint."""
    manifest_bytes = None
    dex_files = []
    abis = []
    ext_counts = {}
    entry_count = 0
    signed = False
    has_assets = False

    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir():
                continue
            entry_count += 1
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
            if ext and len(ext) <= 5:
                ext_counts[ext] = ext_counts.get(ext, 0) + 1
            if name == "AndroidManifest.xml":
                manifest_bytes = _read_bounded(zf, info.filename, 8 * 1024 * 1024)
            elif re.fullmatch(r"classes\d*\.dex", name):
                data = _read_bounded(zf, info.filename, MAX_ENTRY_BYTES)
                if data is not None:
                    dex_files.append((name, data))
            elif name.startswith("lib/"):
                parts = name.split("/")
                if len(parts) > 1 and parts[1] not in abis:
                    abis.append(parts[1])
            elif name.startswith("assets/"):
                has_assets = True
            elif name.startswith("META-INF/") and name.endswith((".RSA", ".DSA", ".EC")):
                signed = True

    label = pkg = version_name = None
    version_code = min_sdk = target_sdk = None
    permissions = []
    components = []

    root = axml.parse_manifest(manifest_bytes) if manifest_bytes else None
    if root is not None and root.name == "manifest":
        pkg = root.attr("package")
        version_name = root.attr("versionName")
        version_code = _to_long(root.attr("versionCode"))
        sdk_els = root.find_all("uses-sdk")
        if sdk_els:
            min_sdk = _to_int(sdk_els[0].attr("minSdkVersion"))
            target_sdk = _to_int(sdk_els[0].attr("targetSdkVersion"))
        for p in root.find_all("uses-permission"):
            pname = p.attr("name")
            if pname and pname not in permissions:
                permissions.append(pname)
        apps = root.find_all("application")
        if apps:
            app = apps[0]
            raw_label = app.attr("label")
            label = raw_label if raw_label and not raw_label.startswith("@") else None
            for kind in ("activity", "activity-alias", "service", "receiver", "provider"):
                for el in app.find_all(kind):
                    cname = el.attr("name")
                    if not cname:
                        continue
                    actions = []
                    for a in el.find_all("action"):
                        aname = a.attr("name")
                        if aname:
                            actions.append(aname)
                    raw_exported = el.attr("exported")
                    exported = None if raw_exported is None else raw_exported.lower() == "true"
                    components.append({
                        "name": _resolve_name(pkg, cname),
                        "kind": "activity" if kind == "activity-alias" else kind,
                        "exported": exported, "actions": actions,
                    })

    # DEX string scan: class names + vocabulary signals. Strings only.
    class_names = []
    seen_classes = set()
    dex_parts = []
    dex_len = 0
    dex_string_total = 0
    for _dex_name, dex in dex_files:
        strings = axml.read_dex_strings(dex, MAX_DEX_STRINGS)
        dex_string_total += len(strings)
        for s in strings:
            if len(s) > 3 and s.startswith("L") and s.endswith(";") and "/" in s:
                simple = s[1:-1].rsplit("/", 1)[-1]
                if simple and "$" not in simple and simple not in seen_classes:
                    seen_classes.add(simple)
                    class_names.append(simple)
                if dex_len < DEX_TEXT_CAP:
                    dex_parts.append(s.lower() + "\n")
                    dex_len += len(s) + 1
            elif 4 <= len(s) <= 120 and dex_len < DEX_TEXT_CAP:
                dex_parts.append(s.lower() + "\n")
                dex_len += len(s) + 1
    hay = "".join(dex_parts)

    features = []
    for feature, needles in FEATURE_VOCABULARY.items():
        hit = next((n for n in needles if n in hay), None)
        if hit is not None:
            features.append({"name": feature,
                             "evidence": "code strings mention '%s'" % hit})
    if any("CAMERA" in p for p in permissions):
        _add_feature(features, "Camera and image capture", "CAMERA permission")
    if any("LOCATION" in p for p in permissions):
        _add_feature(features, "Maps and location", "location permission")
    if any("NOTIFICATION" in p or "SCHEDULE_EXACT_ALARM" in p for p in permissions):
        _add_feature(features, "Notifications and reminders", "notification permission")
    if any("RECORD_AUDIO" in p for p in permissions):
        _add_feature(features, "Media playback", "microphone/audio permission")

    libraries = [label_name for label_name, needle in LIBRARY_VOCABULARY.items()
                 if needle in hay]

    data_signals = []
    if "androidx/room" in hay or "roomdatabase" in hay:
        data_signals.append("Room/SQLite database")
    if "sharedpreferences" in hay:
        data_signals.append("SharedPreferences key-value store")
    if "datastore" in hay:
        data_signals.append("DataStore preferences")
    if "okhttp" in hay or "retrofit2" in hay:
        data_signals.append("HTTP networking (remote API)")
    if "com/google/firebase" in hay:
        data_signals.append("Firebase cloud backend")
    if has_assets:
        data_signals.append("Bundled assets folder")

    screens = []
    for c in components:
        if c["kind"] != "activity":
            continue
        simple = c["name"].rsplit(".", 1)[-1]
        base = simple[:-len("Activity")] if simple.endswith("Activity") else simple
        screens.append({"name": base or simple, "kind": screen_kind(simple),
                        "evidence": "manifest activity"})
    excluded = {"Activity", "Fragment", "Screen", "AppCompatActivity",
                "ComponentActivity", "FragmentActivity"}
    added = 0
    for cn in class_names:
        if added >= 60:
            break
        if not cn.endswith(("Activity", "Fragment", "Screen")) or cn in excluded:
            continue
        base = cn
        for suffix in ("Activity", "Fragment", "Screen"):
            if base.endswith(suffix):
                base = base[:-len(suffix)]
        base = base or cn
        if not any(s["name"] == base for s in screens):
            screens.append({"name": base, "kind": screen_kind(cn),
                            "evidence": "code class name"})
            added += 1

    assets = ["%d files in package" % entry_count]
    if dex_files:
        assets.append("%d DEX code file(s), %d strings scanned"
                      % (len(dex_files), dex_string_total))
    if abis:
        assets.append("Native libraries for: " + ", ".join(abis))
    for ext, count in sorted(ext_counts.items(), key=lambda kv: -kv[1])[:6]:
        assets.append("%d × .%s files" % (count, ext))
    assets.append("APK signature present (not verified or altered)" if signed
                  else "No signature block found")

    notes = [
        "Blueprint is inferred from the manifest, file inventory and code strings — it describes features and flow, not the original source code.",
        "The re-craft is a fresh, original implementation. No code, art, text or assets are copied out of the APK.",
        "Server-side features of the original (accounts, feeds, payments) cannot be recreated from an APK alone; the re-craft uses local, offline equivalents.",
        "Only re-craft apps you own or are licensed to study. RemakeCraft does not bypass DRM, signature or licence checks.",
    ]
    if root is None:
        notes.append("The binary manifest could not be parsed, so package details are limited.")

    bp = empty_blueprint("APK", os.path.basename(path))
    bp.update({"appLabel": label, "packageName": pkg,
               "versionName": version_name, "versionCode": version_code,
               "minSdk": min_sdk, "targetSdk": target_sdk,
               "permissions": permissions, "components": components,
               "screens": screens, "features": features,
               "dataSignals": data_signals, "libraries": libraries,
               "assetSummary": assets, "notes": notes})
    return bp


# -------------------------------------------------------------- source ZIP

_CLASS_RE = re.compile(r"class\s+([A-Za-z0-9_]*(Activity|Fragment|Screen|ViewModel|Service))")
_DEP_RE = re.compile(r"(implementation|api|kapt|ksp)\s*\(?\s*[\"']([^\"']+)")
_UI_PATTERNS = [("Compose UI", "setContent"), ("Recycler/list UI", "RecyclerView"),
                ("Web content", "WebView"), ("Custom drawing/game canvas", "Canvas"),
                ("Jetpack navigation", "NavHost"), ("Background work", "WorkManager"),
                ("Dependency injection", "HiltAndroidApp")]
_NAV_PATTERNS = [("Bottom navigation", "BottomNavigation"), ("Navigation graph", "NavGraph"),
                 ("Fragment transactions", "FragmentTransaction"), ("Deep links", "deepLink")]
_TEXT_SUFFIXES = (".kt", ".java", ".xml", ".gradle", ".gradle.kts")


def inspect_source_zip(path):
    """Deconstruct a source ZIP (an app Solo owns) into a blueprint."""
    total = 0
    manifest_found = False
    dependencies = []
    screen_names = []
    hits = {}
    data_signals = []
    ui_signals = []
    scanned = 0

    with zipfile.ZipFile(path) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir() or name.startswith("/") or ".." in name.split("/"):
                continue
            total += 1
            if name.endswith("AndroidManifest.xml"):
                manifest_found = True
            if not name.endswith(_TEXT_SUFFIXES) or scanned >= 20 * 1024 * 1024:
                continue
            data = _read_bounded(zf, info.filename, 2 * 1024 * 1024)
            if data is None:
                continue
            scanned += len(data)
            source = data.decode("utf-8", "replace")
            lower = source.lower()
            for feature, needles in FEATURE_VOCABULARY.items():
                c = sum(1 for n in needles if n in lower)
                if c > 0:
                    hits[feature] = hits.get(feature, 0) + c
            if name.endswith((".kt", ".java")):
                for m in _CLASS_RE.finditer(source):
                    if m.group(1) not in screen_names:
                        screen_names.append(m.group(1))
                if "roomdatabase" in lower:
                    _append_unique(data_signals, "Room/SQLite database")
                if "sharedpreferences" in lower:
                    _append_unique(data_signals, "SharedPreferences key-value store")
                if "datastore" in lower:
                    _append_unique(data_signals, "DataStore preferences")
                for label_name, token in _UI_PATTERNS + _NAV_PATTERNS:
                    if token.lower() in lower:
                        _append_unique(ui_signals, label_name)
            if name.endswith((".gradle", ".gradle.kts")):
                for m in _DEP_RE.finditer(source):
                    if m.group(2) not in dependencies:
                        dependencies.append(m.group(2))

    features = [{"name": feature, "evidence": "source pattern matches ×%d" % count}
                for feature, count in sorted(hits.items(), key=lambda kv: -kv[1])]
    screens = []
    for cn in screen_names[:40]:
        base = cn
        for suffix in ("Activity", "Fragment", "Screen"):
            if base.endswith(suffix):
                base = base[:-len(suffix)]
        screens.append({"name": base or cn, "kind": screen_kind(cn),
                        "evidence": "source class"})
    libraries = []
    for dep in dependencies[:20]:
        group = dep.split(":", 1)[0]
        if group not in libraries:
            libraries.append(group)
    assets = ["%d files in source archive" % total,
              "Android manifest present: %s" % ("true" if manifest_found else "false"),
              "Dependencies declared: %d" % len(dependencies)]
    if ui_signals:
        assets.append("UI/architecture signals: " + " · ".join(ui_signals))

    bp = empty_blueprint("SOURCE", os.path.basename(path))
    bp.update({"screens": screens, "features": features,
               "dataSignals": data_signals, "libraries": libraries,
               "assetSummary": assets,
               "notes": [
                   "Blueprint is inferred by static, heuristic source analysis; it does not execute the project or prove behaviour.",
                   "The re-craft writes fresh original code from this blueprint — it does not copy the imported source.",
                   "Check the project's licence before re-crafting; keep required notices in your own project.",
               ]})
    return bp


def _append_unique(items, value):
    if value not in items:
        items.append(value)


# --------------------------------------------------------------- generation

# The six RemakeCraft themes: key, label, bg, panel, accent, text, muted.
THEMES = [
    {"key": "bear", "label": "Bear Red & Black", "bg": (14, 10, 12), "panel": (38, 24, 28), "accent": (214, 48, 64), "text": (250, 244, 240), "muted": (196, 164, 168)},
    {"key": "ocean", "label": "Ocean Blue", "bg": (10, 22, 38), "panel": (20, 44, 68), "accent": (56, 168, 224), "text": (240, 248, 255), "muted": (150, 180, 205)},
    {"key": "forest", "label": "Forest Green", "bg": (12, 24, 16), "panel": (24, 46, 32), "accent": (84, 190, 110), "text": (242, 250, 244), "muted": (160, 195, 168)},
    {"key": "sunset", "label": "Sunset Orange", "bg": (28, 16, 10), "panel": (52, 32, 20), "accent": (240, 140, 52), "text": (255, 246, 238), "muted": (205, 170, 145)},
    {"key": "purple", "label": "Purple Den", "bg": (20, 12, 32), "panel": (40, 26, 60), "accent": (156, 104, 232), "text": (248, 244, 255), "muted": (180, 164, 205)},
    {"key": "mono", "label": "Mono", "bg": (16, 16, 18), "panel": (36, 36, 40), "accent": (200, 200, 205), "text": (245, 245, 247), "muted": (165, 165, 172)},
]


def get_theme(key):
    for t in THEMES:
        if t["key"] == key:
            return t
    return THEMES[0]


def safe_slug(value):
    slug = re.sub(r"[^a-z0-9]+", "-", str(value or "").lower()).strip("-")[:32].strip("-")
    return slug or "generated-app"


def humanize(name):
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(name or "")).replace("_", " ").strip()
    return spaced or "Screen"


def plan_screens(bp):
    """Decide which screens the re-crafted app gets, from the blueprint."""
    out = []

    def add(kind, title):
        if len(out) >= 9:
            return
        if kind != "Notes" and any(s["kind"] == kind for s in out):
            return
        # Stable semantic IDs survive insertion/reordering of unrelated
        # screens, so navigation and saved references do not drift.
        screen_id = kind.lower()
        if any(existing["id"] == screen_id for existing in out):
            screen_id += "_" + safe_slug(title).replace("-", "_")
        out.append({"id": screen_id, "title": title, "kind": kind})

    add("Home", "Home")
    for s in bp.get("screens", []):
        kind = s.get("kind")
        if kind in ("List", "Detail"):
            add("List", "Browse")
        elif kind == "Player":
            add("Player", "Player")
        elif kind == "Reader":
            add("Reader", "Reader")
        elif kind == "Chat":
            add("Chat", "Chat")
        elif kind == "Profile":
            add("Profile", "Profile")
        elif kind == "Game":
            add("Game", "Play")
        elif kind in ("Settings", "Home"):
            pass
        else:
            add("Other", humanize(s.get("name", "")))
    feature_names = [f.get("name", "") for f in bp.get("features", [])]

    def any_start(*prefixes):
        return any(n.startswith(prefixes) for n in feature_names)

    if any_start("Stories", "Navigation"):
        add("List", "Browse")
    if any_start("Media"):
        add("Player", "Player")
    if any_start("Reading"):
        add("Reader", "Reader")
    if any_start("Messaging"):
        add("Chat", "Chat")
    if any_start("User accounts"):
        add("Profile", "Profile")
    if any_start("Games"):
        add("Game", "Play")
    if any_start("Notifications"):
        add("Reminders", "Reminders")
    if any_start("Local data"):
        add("Notes", "My Notes")
    if any_start("Maps"):
        add("Notes", "My Places")
    if len(out) == 1:
        add("List", "Browse")
    add("Settings", "Settings")
    return out


def _xml_escape(value):
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;"))


def _quote(value):
    """Kotlin JSONObject.quote equivalent for generated Kotlin sources."""
    return json.dumps(str(value), ensure_ascii=False)


def _rgb(c):
    return "Color.rgb(%d, %d, %d)" % (c[0], c[1], c[2])


def _readme(app_name, bp, theme):
    lines = ["# " + app_name, "",
             "Re-crafted by Jarvis (RemakeCraft tools) from a feature blueprint of %s (%s)."
             % (bp.get("sourceName"), bp.get("sourceKind")),
             "Theme: %s. This is a fresh, original implementation — no code, text, art or assets were copied from the analysed app."
             % theme["label"],
             "", "## What the re-craft includes"]
    for s in plan_screens(bp):
        lines.append("- %s screen (%s)" % (s["title"], s["kind"]))
    lines += ["", "## Honest limits",
              "- Server-side features of the original (accounts, live feeds, sync) are local, offline equivalents here."]
    if any(f["name"].startswith("Payments") for f in bp.get("features", [])):
        lines.append("- Payments/purchases were detected but NOT generated. Add your own payment provider and compliance checks if you need them.")
    if any(f["name"].startswith("Camera") for f in bp.get("features", [])):
        lines.append("- Camera capture was detected but not generated in v1; it needs on-device testing before it can be trusted.")
    lines += ["- Feature areas are inferred heuristically from the blueprint; review BLUEPRINT.md and adjust.",
              "", "## Build",
              "Open in Android Studio or run: gradle assembleDebug",
              "You can also send this project ZIP to the RemakeCraft 'Build Generated Android App' GitHub Actions workflow to compile an APK."]
    return "\n".join(lines) + "\n"


def generate_project(bp, app_name, theme_key="bear", brief="", out_root=None):
    """Write a fresh Android project for the blueprint.

    Returns (project_folder, zip_path, screen_plans). Mirrors
    RecraftGenerator.create: same files, same screens, same limits.
    """
    theme = get_theme(theme_key)
    slug = safe_slug(app_name)
    package_name = "com.recraft." + slug.replace("-", "_")
    package_path = package_name.replace(".", "/")
    base = out_root or recraft_dir()
    projects_dir = os.path.join(base, "projects")
    root = os.path.join(projects_dir, "%s-%d" % (slug, int(time.time() * 1000)))
    source_dir = os.path.join(root, "app", "src", "main", "java", *package_path.split("/"))
    res_dir = os.path.join(root, "app", "src", "main", "res", "values")
    os.makedirs(source_dir, exist_ok=True)
    os.makedirs(res_dir, exist_ok=True)

    def write(rel_path, text):
        path = os.path.join(root, *rel_path.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    write("settings.gradle.kts",
          "pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }\n"
          "dependencyResolutionManagement {\n"
          "    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)\n"
          "    repositories { google(); mavenCentral() }\n"
          "}\n"
          "rootProject.name = " + _quote(app_name) + "\n"
          "include(\":app\")\n")
    write("build.gradle.kts",
          "plugins {\n"
          "    id(\"com.android.application\") version \"8.7.3\" apply false\n"
          "    id(\"org.jetbrains.kotlin.android\") version \"2.0.21\" apply false\n"
          "}\n")
    write("gradle.properties",
          "org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8\n"
          "android.useAndroidX=true\nkotlin.code.style=official\n")
    write("app/build.gradle.kts",
          "plugins {\n"
          "    id(\"com.android.application\")\n"
          "    id(\"org.jetbrains.kotlin.android\")\n"
          "}\n"
          "android {\n"
          "    namespace = \"" + package_name + "\"\n"
          "    compileSdk = 35\n"
          "    defaultConfig {\n"
          "        applicationId = \"" + package_name + "\"\n"
          "        minSdk = 24\n"
          "        targetSdk = 35\n"
          "        versionCode = 1\n"
          "        versionName = \"1.0\"\n"
          "    }\n"
          "    compileOptions {\n"
          "        sourceCompatibility = JavaVersion.VERSION_17\n"
          "        targetCompatibility = JavaVersion.VERSION_17\n"
          "    }\n"
          "    kotlinOptions { jvmTarget = \"17\" }\n"
          "}\n")
    write("app/src/main/AndroidManifest.xml",
          "<manifest xmlns:android=\"http://schemas.android.com/apk/res/android\">\n"
          "    <application android:theme=\"@android:style/Theme.Material.NoActionBar\"\n"
          "        android:label=\"" + _xml_escape(app_name) + "\" android:allowBackup=\"true\">\n"
          "        <activity android:name=\".MainActivity\" android:exported=\"true\">\n"
          "            <intent-filter>\n"
          "                <action android:name=\"android.intent.action.MAIN\" />\n"
          "                <category android:name=\"android.intent.category.LAUNCHER\" />\n"
          "            </intent-filter>\n"
          "        </activity>\n"
          "    </application>\n"
          "</manifest>\n")
    write("app/src/main/res/values/strings.xml",
          "<resources><string name=\"app_name\">" + _xml_escape(app_name) + "</string></resources>\n")
    write("app/src/main/java/" + package_path + "/MainActivity.kt",
          _main_activity_source(package_name, app_name, brief, bp, theme))
    write("BLUEPRINT.json", json.dumps(bp, indent=2) + "\n")
    write("README.md", _readme(app_name, bp, theme))
    write("BLUEPRINT.md", blueprint_report(bp))

    zip_path = os.path.join(projects_dir, slug + "-recraft-project.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for dirpath, _dirnames, filenames in os.walk(root):
            for filename in sorted(filenames):
                full = os.path.join(dirpath, filename)
                arc = os.path.relpath(full, root).replace(os.sep, "/")
                zf.write(full, arc)
    return root, zip_path, plan_screens(bp)


def _screen_function(kind, title_q, desc_q, features_q):
    """One generated Kotlin screen implementation (RecraftGenerator)."""
    L = []
    if kind == "Home":
        L.append("    private fun screenHome(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(" + title_q + "))")
        L.append("        page.addView(body(" + desc_q + "))")
        L.append("        page.addView(body(\"Feature areas in this re-craft: \" + " + features_q + "))")
        L.append("        page.addView(body(\"Use the bar at the top to explore each screen. Everything is stored on this device only.\"))")
        L.append("    }")
    elif kind == "List":
        L.append("    private fun screenList(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        val detail = body(\"Tap an item to see its details here.\")")
        L.append("        val items = listOf(\"First entry\", \"Second entry\", \"Third entry\", \"Fourth entry\", \"Fifth entry\")")
        L.append("        for (item in items) {")
        L.append("            page.addView(btn(item) { detail.text = item + \" — a placeholder entry. Replace these with your own content in the project source.\" })")
        L.append("        }")
        L.append("        page.addView(detail)")
        L.append("    }")
    elif kind == "Reader":
        L.append("    private fun screenReader(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        page.addView(body(\"Chapter One — A New Start\\n\\nThe little workshop smelled of paint and rain. On the table lay a blank notebook, waiting for the first brave line. This is original sample text written for your re-crafted app; swap in your own chapters.\"))")
        L.append("        val bar = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply { max = 100; progress = prefs.getInt(\"reader_progress\", 10) }")
        L.append("        page.addView(bar)")
        L.append("        page.addView(btn(\"Keep reading\") { bar.progress = minOf(100, bar.progress + 10); prefs.edit().putInt(\"reader_progress\", bar.progress).apply() })")
        L.append("        val bm = btn(if (prefs.getBoolean(\"reader_bookmark\", false)) \"Bookmarked ✓\" else \"Bookmark this page\") {")
        L.append("            val now = !prefs.getBoolean(\"reader_bookmark\", false)")
        L.append("            prefs.edit().putBoolean(\"reader_bookmark\", now).apply()")
        L.append("            show(current)")
        L.append("        }")
        L.append("        page.addView(bm)")
        L.append("    }")
    elif kind == "Player":
        L.append("    private fun screenPlayer(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        page.addView(body(\"A simple local player shell. Add your own audio or video files and wire them here; nothing is streamed from the original app.\"))")
        L.append("        val bar = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply { max = 100; progress = 0 }")
        L.append("        page.addView(bar)")
        L.append("        val handler = Handler(Looper.getMainLooper())")
        L.append("        var playing = false")
        L.append("        lateinit var tick: Runnable")
        L.append("        tick = Runnable { if (playing) { bar.progress = (bar.progress + 2) % 101; handler.postDelayed(tick, 200) } }")
        L.append("        page.addView(btn(\"Play / Pause\") { playing = !playing; if (playing) handler.post(tick) else handler.removeCallbacks(tick) })")
        L.append("    }")
    elif kind == "Chat":
        L.append("    private fun screenChat(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        val log = body(prefs.getString(\"chat_log\", \"Welcome! This is a local demo chat — messages stay on your device.\") ?: \"\")")
        L.append("        page.addView(log)")
        L.append("        val input = EditText(this).apply { hint = \"Type a message\"; setTextColor(ink); setHintTextColor(muted) }")
        L.append("        page.addView(input)")
        L.append("        page.addView(btn(\"Send\") {")
        L.append("            val msg = input.text.toString().trim()")
        L.append("            if (msg.isNotEmpty()) {")
        L.append("                val next = (log.text.toString() + \"\\nYou: \" + msg + \"\\nBuddy: Got it! (local demo reply)\")")
        L.append("                log.text = next")
        L.append("                prefs.edit().putString(\"chat_log\", next).apply()")
        L.append("                input.text.clear()")
        L.append("            }")
        L.append("        })")
        L.append("    }")
    elif kind == "Profile":
        L.append("    private fun screenProfile(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        page.addView(body(\"This profile lives only on your device — the re-craft has no account server.\"))")
        L.append("        val name = EditText(this).apply { hint = \"Your display name\"; setText(prefs.getString(\"profile_name\", \"\")); setTextColor(ink); setHintTextColor(muted) }")
        L.append("        page.addView(name)")
        L.append("        page.addView(btn(\"Save profile\") { prefs.edit().putString(\"profile_name\", name.text.toString()).apply(); Toast.makeText(this, \"Saved\", Toast.LENGTH_SHORT).show() })")
        L.append("    }")
    elif kind == "Game":
        L.append("    private fun screenGame(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        var score = 0")
        L.append("        val label = body(\"Score: 0 · Best: \" + prefs.getInt(\"game_best\", 0))")
        L.append("        page.addView(label)")
        L.append("        page.addView(body(\"Tap the star as fast as you can for 10 seconds!\"))")
        L.append("        val star = btn(\"★ TAP ★\") { score++; label.text = \"Score: \" + score + \" · Best: \" + prefs.getInt(\"game_best\", 0) }")
        L.append("        page.addView(star)")
        L.append("        page.addView(btn(\"Finish round\") {")
        L.append("            if (score > prefs.getInt(\"game_best\", 0)) prefs.edit().putInt(\"game_best\", score).apply()")
        L.append("            Toast.makeText(this, \"Round over! Score: \" + score, Toast.LENGTH_LONG).show()")
        L.append("            score = 0")
        L.append("            label.text = \"Score: 0 · Best: \" + prefs.getInt(\"game_best\", 0)")
        L.append("        })")
        L.append("    }")
    elif kind == "Reminders":
        L.append("    private fun screenReminders(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        val items = loadList(\"reminders\")")
        L.append("        if (items.isEmpty()) page.addView(body(\"No reminders yet. Add your first one below.\"))")
        L.append("        for (item in items) page.addView(body(\"• \" + item))")
        L.append("        val input = EditText(this).apply { hint = \"Reminder text\"; setTextColor(ink); setHintTextColor(muted) }")
        L.append("        page.addView(input)")
        L.append("        page.addView(btn(\"Add reminder\") { val t = input.text.toString().trim(); if (t.isNotEmpty()) { items.add(t); saveList(\"reminders\", items); show(current) } })")
        L.append("        if (items.isNotEmpty()) page.addView(btn(\"Clear all\") { saveList(\"reminders\", emptyList()); show(current) })")
        L.append("        page.addView(body(\"Note: reminders are stored in the app; background alarm scheduling is a manual follow-up in the project README.\"))")
        L.append("    }")
    elif kind == "Notes":
        L.append("    private fun screenNotes(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        val key = \"notes_\" + title")
        L.append("        val items = loadList(key)")
        L.append("        if (items.isEmpty()) page.addView(body(\"Nothing saved yet — add the first entry below.\"))")
        L.append("        for (item in items) page.addView(body(\"• \" + item))")
        L.append("        val input = EditText(this).apply { hint = \"New entry\"; setTextColor(ink); setHintTextColor(muted) }")
        L.append("        page.addView(input)")
        L.append("        page.addView(btn(\"Add\") { val t = input.text.toString().trim(); if (t.isNotEmpty()) { items.add(t); saveList(key, items); show(current) } })")
        L.append("        if (items.isNotEmpty()) page.addView(btn(\"Clear all\") { saveList(key, emptyList()); show(current) })")
        L.append("    }")
    elif kind == "Settings":
        L.append("    private fun screenSettings(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        page.addView(body(" + title_q + " + \" — re-crafted with Jarvis's RemakeCraft tools. All data stays on this device.\"))")
        L.append("        page.addView(btn(\"Erase my in-app data\") { prefs.edit().clear().apply(); Toast.makeText(this, \"Erased\", Toast.LENGTH_SHORT).show(); show(current) })")
        L.append("    }")
    else:  # Other
        L.append("    private fun screenOther(page: LinearLayout, title: String) {")
        L.append("        page.addView(h1(title))")
        L.append("        page.addView(body(\"This screen area was detected in the blueprint and is ready for your own content. Edit it in the project source to build it out.\"))")
        L.append("    }")
    L.append("")
    return L


def _main_activity_source(pkg, app_name, brief, bp, theme):
    """The generated MainActivity.kt (port of RecraftGenerator's)."""
    screens = plan_screens(bp)
    title_q = _quote(app_name)
    desc_q = _quote(brief if brief else "A fresh app re-crafted in your style.")
    if bp.get("features"):
        features_text = ", ".join(f["name"] for f in bp["features"])
    else:
        features_text = "No specific feature areas were detected."
    features_q = _quote(features_text)

    L = []
    L.append("package " + pkg)
    L.append("")
    for imp in ("android.app.Activity", "android.graphics.Color", "android.os.Bundle",
                "android.os.Handler", "android.os.Looper", "android.view.Gravity",
                "android.widget.Button", "android.widget.EditText",
                "android.widget.HorizontalScrollView", "android.widget.LinearLayout",
                "android.widget.ProgressBar", "android.widget.ScrollView",
                "android.widget.TextView", "android.widget.Toast"):
        L.append("import " + imp)
    L.append("")
    L.append("// Fresh, original code generated by Jarvis's RemakeCraft tools from a feature blueprint.")
    L.append("// It recreates feature AREAS in the user's own style; it contains no")
    L.append("// code, text or assets copied from the analysed app.")
    L.append("class MainActivity : Activity() {")
    L.append("    private val bg = " + _rgb(theme["bg"]))
    L.append("    private val panel = " + _rgb(theme["panel"]))
    L.append("    private val accent = " + _rgb(theme["accent"]))
    L.append("    private val ink = " + _rgb(theme["text"]))
    L.append("    private val muted = " + _rgb(theme["muted"]))
    L.append("    private val prefs by lazy { getSharedPreferences(\"recraft_store\", MODE_PRIVATE) }")
    L.append("    private lateinit var content: LinearLayout")
    L.append("    private var current = \"home\"")
    L.append("    private val screens = listOf(")
    for s in screens:
        L.append("        Triple(\"%s\", %s, \"%s\")," % (s["id"], _quote(s["title"]), s["kind"]))
    L.append("    )")
    L.append("")
    L.append("    override fun onCreate(savedInstanceState: Bundle?) {")
    L.append("        super.onCreate(savedInstanceState)")
    L.append("        window.statusBarColor = bg")
    L.append("        window.navigationBarColor = bg")
    L.append("        show(screens.first().first)")
    L.append("    }")
    L.append("")
    L.append("    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()")
    L.append("    private fun h1(s: String) = TextView(this).apply { text = s; textSize = 26f; setTextColor(ink); setPadding(0, dp(6), 0, dp(10)) }")
    L.append("    private fun body(s: String) = TextView(this).apply { text = s; textSize = 15f; setTextColor(muted); setPadding(0, dp(4), 0, dp(8)) }")
    L.append("    private fun btn(label: String, f: () -> Unit) = Button(this).apply { text = label; setOnClickListener { f() } }")
    L.append("    private fun saveList(key: String, items: List<String>) { prefs.edit().putString(key, items.joinToString(\"\\u0001\")).apply() }")
    L.append("    private fun loadList(key: String): MutableList<String> {")
    L.append("        val raw = prefs.getString(key, \"\") ?: \"\"")
    L.append("        return if (raw.isEmpty()) mutableListOf() else raw.split(\"\\u0001\").toMutableList()")
    L.append("    }")
    L.append("")
    L.append("    private fun show(id: String) {")
    L.append("        current = id")
    L.append("        val rootLayout = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(bg) }")
    L.append("        val nav = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; setPadding(dp(8), dp(8), dp(8), dp(8)); setBackgroundColor(panel) }")
    L.append("        for ((sid, label, _) in screens) {")
    L.append("            val b = Button(this).apply { text = label; if (sid == id) setTextColor(accent) }")
    L.append("            b.setOnClickListener { show(sid) }")
    L.append("            nav.addView(b)")
    L.append("        }")
    L.append("        rootLayout.addView(HorizontalScrollView(this).apply { addView(nav) })")
    L.append("        content = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(18), dp(14), dp(18), dp(18)) }")
    L.append("        rootLayout.addView(ScrollView(this).apply { addView(content) }, LinearLayout.LayoutParams(-1, -1))")
    L.append("        setContentView(rootLayout)")
    L.append("        val selected = screens.first { it.first == id }")
    L.append("        when (selected.third) {")
    kinds = []
    for s in screens:
        if s["kind"] not in kinds:
            kinds.append(s["kind"])
    for kind in kinds:
        L.append("            \"%s\" -> screen%s(content, selected.second)" % (kind, kind))
    L.append("            else -> screenOther(content, selected.second)")
    L.append("        }")
    L.append("    }")
    L.append("")
    for kind in kinds:
        L += _screen_function(kind, title_q, desc_q, features_q)
    if "Other" not in kinds:
        L += _screen_function("Other", title_q, desc_q, features_q)
    L.append("}")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ storage

def recraft_dir():
    override = (os.environ.get("JARVIS_RECRAFT_DIR") or "").strip()
    if override:
        return override
    return str(ASSISTANT_DIR / "recraft")


def save_last_blueprint(bp):
    folder = os.path.join(recraft_dir(), "last-blueprint")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "BLUEPRINT.json"), "w", encoding="utf-8") as fh:
        json.dump(bp, fh, indent=2)
        fh.write("\n")
    with open(os.path.join(folder, "BLUEPRINT.md"), "w", encoding="utf-8") as fh:
        fh.write(blueprint_report(bp))
    return folder


def load_last_blueprint():
    """The newest blueprint from Re-craft or Re-engineer, or None."""
    path = os.path.join(recraft_dir(), "last-blueprint", "BLUEPRINT.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return blueprint_from_json(json.load(fh))
    except (OSError, ValueError):
        pass
    import reengineer
    return reengineer.load_last_blueprint()


def _inspect_path(path):
    """Inspect an .apk / .zip path; returns (blueprint, error_message)."""
    if not path:
        return None, "Give me the path of an APK file, or a source ZIP of an app you own."
    if not os.path.isfile(path):
        return None, "I cannot find that file: " + str(path)
    lower = str(path).lower()
    try:
        if lower.endswith(".apk"):
            return inspect_apk(path), ""
        if lower.endswith(".zip"):
            return inspect_source_zip(path), ""
    except zipfile.BadZipFile:
        return None, "That file is not a readable ZIP/APK archive: " + str(path)
    return None, "I can only take apart .apk files and source .zip files."


# -------------------------------------------------------------------- tool

def execute_recraft(args):
    action = str(args.get("action") or "inspect").strip().lower()
    if action == "themes":
        return "Re-craft themes:\n" + "\n".join(
            "- %s — %s" % (t["key"], t["label"]) for t in THEMES)
    if action == "inspect":
        bp, error = _inspect_path(str(args.get("path") or ""))
        if error:
            return error
        save_last_blueprint(bp)
        return (blueprint_report(bp)
                + "\nBlueprint saved. To build a fresh app from it, say "
                  "re-craft with action build, a new name, and a theme "
                  "(default: bear — Bear Red & Black).\n"
                  "Reminder: only re-craft apps you own or are licensed to study.")
    if action == "build":
        bp = None
        if str(args.get("path") or "").strip():
            bp, error = _inspect_path(str(args.get("path") or ""))
            if error:
                return error
            save_last_blueprint(bp)
        if bp is None:
            bp = load_last_blueprint()
        if bp is None:
            return ("No blueprint yet. First inspect an APK or source ZIP "
                    "(action inspect), or take an app apart with the "
                    "reengineer tool.")
        app_name = (str(args.get("name") or "").strip()
                    or bp.get("appLabel") or "Re-crafted App")
        theme = get_theme(str(args.get("theme") or "bear").strip().lower())
        brief = str(args.get("brief") or "")
        folder, zip_path, screens = generate_project(bp, app_name, theme["key"], brief)
        out = ["Re-crafted '%s' (theme: %s)." % (app_name, theme["label"]),
               "Package: com.recraft." + safe_slug(app_name).replace("-", "_"),
               "Screens: " + ", ".join("%s (%s)" % (s["title"], s["kind"]) for s in screens),
               "Project folder: " + folder,
               "Project ZIP: " + zip_path,
               "Open the folder in Android Studio, or run: gradle assembleDebug",
               "",
               "Honest limits: server-side features of the original are "
               "local, offline equivalents here."]
        if any(f["name"].startswith("Payments") for f in bp.get("features", [])):
            out.append("Payments were detected but NOT generated — never. "
                       "Add your own payment provider only with Solo's say-so.")
        if any(f["name"].startswith("Camera") for f in bp.get("features", [])):
            out.append("Camera capture was detected but not generated in v1; "
                       "it is a documented manual follow-up in the project README.")
        out.append("Reminder: only re-craft apps you own or are licensed to study.")
        return "\n".join(out)
    return "Unknown recraft action. Use inspect, build or themes."


def recraft(action="inspect", path="", name="", theme="bear", brief=""):
    """Re-craft an app. action: inspect (path to an .apk or source .zip -> feature blueprint), build (path optional if a blueprint was saved; name = new app name, theme = bear/ocean/forest/sunset/purple/mono, brief = style notes), themes (list themes). Only for apps Solo owns or is licensed to study; payments are never generated."""
    return execute_recraft({"action": action, "path": path, "name": name,
                            "theme": theme, "brief": brief})


TOOLS = {
    "recraft": recraft,
}
