"""Tests for the Re-engineer + Re-craft tools (feat/reengineer-recraft).

Covers: the AI Studio analyser (file-list parsing, screen/feature/data
detection, the payments stop-and-ask line), the shared blueprint report and
JSON round-trip, the binary-XML manifest parser against a synthetic
manifest built byte by byte, the DEX string reader, APK and source-ZIP
deconstruction, screen planning, and project generation into a temp
folder (themes, package name, payments never generated).

NOTE: written for this PR but not run yet — the jarvis repo has no test
CI. Run once before merging:
    python -m unittest tests.test_reengineer_recraft
"""
import json
import os
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import axml
import recraft
import reengineer


# ------------------------------------------------------- synthetic fixtures

STRINGS = [
    "manifest", "package", "com.example.test", "versionCode", "versionName",
    "1.0", "uses-sdk", "minSdkVersion", "targetSdkVersion", "uses-permission",
    "name", "android.permission.CAMERA", "application", "label", "Test App",
    "activity", ".MainActivity", "exported", "intent-filter", "action",
    "android.intent.action.MAIN",
]
S = {name: i for i, name in enumerate(STRINGS)}


def _string_pool(strings):
    data = b""
    offsets = []
    for s in strings:
        offsets.append(len(data))
        encoded = s.encode("utf-16-le")
        data += struct.pack("<H", len(s)) + encoded + b"\x00\x00"
    header_size = 28
    strings_start = header_size + 4 * len(strings)
    size = strings_start + len(data)
    out = struct.pack("<HHI", 0x0001, header_size, size)
    out += struct.pack("<IIIII", len(strings), 0, 0, strings_start, 0)
    for off in offsets:
        out += struct.pack("<I", off)
    return out + data


def _start_element(name_idx, attrs):
    body = struct.pack("<II", 0, 0xFFFFFFFF)  # lineNumber, comment
    body += struct.pack("<I", 0xFFFFFFFF)     # ns
    body += struct.pack("<I", name_idx)
    body += struct.pack("<HHHHHH", 20, 20, len(attrs), 0, 0, 0)
    for name_idx_a, raw_idx, data_type, data in attrs:
        body += struct.pack("<III", 0xFFFFFFFF, name_idx_a, raw_idx)
        body += struct.pack("<HBBI", 8, 0, data_type, data)
    return struct.pack("<HHI", 0x0102, 36, 8 + len(body)) + body


def _end_element(name_idx):
    body = struct.pack("<II", 0, 0xFFFFFFFF)
    body += struct.pack("<II", 0xFFFFFFFF, name_idx)
    return struct.pack("<HHI", 0x0103, 24, 8 + len(body)) + body


def build_manifest():
    """A minimal binary AndroidManifest.xml for com.example.test."""
    chunks = b""
    chunks += _start_element(S["manifest"], [
        (S["package"], S["com.example.test"], 0x03, S["com.example.test"]),
        (S["versionCode"], 0xFFFFFFFF, 0x10, 7),
        (S["versionName"], S["1.0"], 0x03, S["1.0"]),
    ])
    chunks += _start_element(S["uses-sdk"], [
        (S["minSdkVersion"], 0xFFFFFFFF, 0x10, 24),
        (S["targetSdkVersion"], 0xFFFFFFFF, 0x10, 35),
    ])
    chunks += _end_element(S["uses-sdk"])
    chunks += _start_element(S["uses-permission"], [
        (S["name"], S["android.permission.CAMERA"], 0x03, S["android.permission.CAMERA"]),
    ])
    chunks += _end_element(S["uses-permission"])
    chunks += _start_element(S["application"], [
        (S["label"], S["Test App"], 0x03, S["Test App"]),
    ])
    chunks += _start_element(S["activity"], [
        (S["name"], S[".MainActivity"], 0x03, S[".MainActivity"]),
        (S["exported"], 0xFFFFFFFF, 0x12, 1),
    ])
    chunks += _start_element(S["intent-filter"], [])
    chunks += _start_element(S["action"], [
        (S["name"], S["android.intent.action.MAIN"], 0x03, S["android.intent.action.MAIN"]),
    ])
    chunks += _end_element(S["action"])
    chunks += _end_element(S["intent-filter"])
    chunks += _end_element(S["activity"])
    chunks += _end_element(S["application"])
    chunks += _end_element(S["manifest"])
    pool = _string_pool(STRINGS)
    total = 8 + len(pool) + len(chunks)
    return struct.pack("<HHI", 0x0003, 8, total) + pool + chunks


def build_dex(strings):
    header = bytearray(0x70)
    ids_off = 0x70
    data_off = ids_off + 4 * len(strings)
    struct.pack_into("<I", header, 0x38, len(strings))
    struct.pack_into("<I", header, 0x3C, ids_off)
    ids = b""
    data = b""
    for s in strings:
        ids += struct.pack("<I", data_off + len(data))
        raw = s.encode("utf-8")
        data += bytes([len(s)]) + raw + b"\x00"  # uleb128 length (< 128 here)
    return bytes(header) + ids + data


DEX_STRINGS = ["Lcom/example/PlayerActivity;",
               "Landroid/media/MediaPlayer;",
               "Lcom/example/ChatFragment;"]


def build_apk(folder):
    path = os.path.join(folder, "sample.apk")
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("AndroidManifest.xml", build_manifest())
        zf.writestr("classes.dex", build_dex(DEX_STRINGS))
        zf.writestr("res/drawable/icon.png", b"\x89PNG")
    return path


# ------------------------------------------------------------------- tests

class ReengineerAnalyseTests(unittest.TestCase):
    FILES = ("src/screens/HomeScreen.tsx\n"
             "src/screens/ChatScreen.tsx\n"
             "src/models/User.ts\n"
             "- lib/payments/stripe.ts\n"
             "Some prose line that is not a file")

    def test_parse_file_list(self):
        files = reengineer.parse_file_list(self.FILES)
        self.assertIn("src/screens/ChatScreen.tsx", files)
        self.assertIn("lib/payments/stripe.ts", files)
        self.assertNotIn("Some prose line that is not a file", files)

    def test_detect_screens(self):
        screens = reengineer.detect_screens(reengineer.parse_file_list(self.FILES))
        self.assertIn("Home Screen", screens)
        self.assertIn("Chat Screen", screens)

    def test_detect_features_and_payments_warning(self):
        analysis = reengineer.analyze_project(
            "Chatter", self.FILES, "people message each other and pay with stripe")
        ids = [f["id"] for f in analysis["features"]]
        self.assertIn("chat", ids)
        self.assertIn("payments", ids)
        self.assertTrue(any("ask Solo" in step for step in analysis["plan"]))
        self.assertIn("Chatter", analysis["summary"])

    def test_blueprint_shape(self):
        analysis = reengineer.analyze_project("Chatter", self.FILES, "")
        bp = analysis["blueprint"]
        self.assertEqual(bp["sourceKind"], "DESCRIPTION")
        self.assertTrue(all("kind" in s and "evidence" in s for s in bp["screens"]))
        paths = [f["path"] for f in analysis["starterFiles"]]
        self.assertTrue(any(p.endswith("blueprint.json") for p in paths))
        self.assertTrue(any(p.endswith("README.md") for p in paths))

    def test_tool_saves_blueprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["JARVIS_REENGINEER_DIR"] = tmp
            try:
                msg = reengineer.reengineer(
                    action="analyze", name="Chatter",
                    file_list=self.FILES, description="a chat app")
                self.assertIn("Blueprint saved", msg)
                self.assertTrue(os.path.isfile(os.path.join(tmp, "BLUEPRINT.json")))
                bp = reengineer.load_last_blueprint()
                self.assertEqual(bp["appLabel"], "Chatter")
            finally:
                del os.environ["JARVIS_REENGINEER_DIR"]

    def test_tool_needs_input(self):
        msg = reengineer.reengineer(action="analyze")
        self.assertIn("file list", msg)


class BlueprintReportTests(unittest.TestCase):
    def test_report_and_round_trip(self):
        bp = reengineer.empty_blueprint("APK", "x.apk")
        bp.update({"appLabel": "Test App", "packageName": "com.example.test",
                   "versionName": "1.0", "versionCode": 7,
                   "minSdk": 24, "targetSdk": 35,
                   "permissions": ["android.permission.CAMERA"],
                   "screens": [{"name": "Main", "kind": "Home",
                                "evidence": "manifest activity"}],
                   "features": [{"name": "Media playback", "evidence": "x"}],
                   "notes": ["a note"]})
        report = reengineer.blueprint_report(bp)
        self.assertIn("REMAKECRAFT FEATURE BLUEPRINT", report)
        self.assertIn("SCREENS (1)", report)
        self.assertIn("• CAMERA", report)  # android.permission. prefix stripped
        back = reengineer.blueprint_from_json(json.loads(json.dumps(bp)))
        self.assertEqual(back["packageName"], "com.example.test")
        self.assertEqual(back["versionCode"], 7)
        self.assertEqual(back["screens"][0]["name"], "Main")


class AxmlTests(unittest.TestCase):
    def test_parse_manifest(self):
        root = axml.parse_manifest(build_manifest())
        self.assertIsNotNone(root)
        self.assertEqual(root.name, "manifest")
        self.assertEqual(root.attr("package"), "com.example.test")
        self.assertEqual(root.attr("versionCode"), "7")   # TYPE_INT_DEC
        self.assertEqual(root.attr("versionName"), "1.0")  # TYPE_STRING
        sdk = root.find_all("uses-sdk")[0]
        self.assertEqual(sdk.attr("minSdkVersion"), "24")
        self.assertEqual(sdk.attr("targetSdkVersion"), "35")
        activity = root.find_all("activity")[0]
        self.assertEqual(activity.attr("exported"), "true")  # TYPE_INT_BOOLEAN
        action = root.find_all("action")[0]
        self.assertEqual(action.attr("name"), "android.intent.action.MAIN")

    def test_parse_manifest_rejects_junk(self):
        self.assertIsNone(axml.parse_manifest(b"not a manifest at all"))
        self.assertIsNone(axml.parse_manifest(b""))

    def test_dex_strings(self):
        strings = axml.read_dex_strings(build_dex(DEX_STRINGS), 1000)
        self.assertEqual(strings, DEX_STRINGS)
        self.assertEqual(axml.read_dex_strings(b"tiny", 10), [])


class RecraftInspectTests(unittest.TestCase):
    def test_inspect_apk(self):
        with tempfile.TemporaryDirectory() as tmp:
            bp = recraft.inspect_apk(build_apk(tmp))
        self.assertEqual(bp["sourceKind"], "APK")
        self.assertEqual(bp["packageName"], "com.example.test")
        self.assertEqual(bp["versionCode"], 7)
        self.assertEqual(bp["minSdk"], 24)
        self.assertEqual(bp["targetSdk"], 35)
        self.assertEqual(bp["appLabel"], "Test App")
        self.assertIn("android.permission.CAMERA", bp["permissions"])
        feature_names = [f["name"] for f in bp["features"]]
        self.assertIn("Camera and image capture", feature_names)  # permission hint
        self.assertIn("Media playback", feature_names)            # DEX strings
        screen_names = [s["name"] for s in bp["screens"]]
        self.assertIn("Player", screen_names)
        self.assertIn("Main", screen_names)
        launchers = reengineer.launcher_activities(bp)
        self.assertEqual(len(launchers), 1)
        self.assertEqual(launchers[0]["name"], "com.example.test.MainActivity")
        self.assertTrue(launchers[0]["exported"])

    def test_inspect_source_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "src.zip")
            with zipfile.ZipFile(path, "w") as zf:
                zf.writestr("app/src/main/java/com/x/PlayerActivity.kt",
                            "class PlayerActivity { val p = ExoPlayer() }")
                zf.writestr("app/build.gradle.kts",
                            'dependencies { implementation("com.squareup.okhttp3:okhttp:4.12.0") }')
                zf.writestr("app/src/main/AndroidManifest.xml", "<manifest/>")
            bp = recraft.inspect_source_zip(path)
        self.assertEqual(bp["sourceKind"], "SOURCE")
        # The .kt source lowercased contains "exoplayer" (in "ExoPlayer()").
        self.assertIn("Media playback", [f["name"] for f in bp["features"]])
        self.assertIn("Player", [s["name"] for s in bp["screens"]])
        self.assertIn("com.squareup.okhttp3", bp["libraries"])


class RecraftGenerateTests(unittest.TestCase):
    def _bp(self):
        bp = reengineer.empty_blueprint("APK", "sample.apk")
        bp["screens"] = [{"name": "Player", "kind": "Player",
                          "evidence": "manifest activity"}]
        bp["features"] = [
            {"name": "Media playback", "evidence": "x"},
            {"name": "Payments or purchases (manual setup only)", "evidence": "y"},
        ]
        return bp

    def test_plan_screens(self):
        plans = recraft.plan_screens(self._bp())
        kinds = [p["kind"] for p in plans]
        self.assertEqual(kinds[0], "Home")
        self.assertIn("Player", kinds)
        self.assertIn("Settings", kinds)
        self.assertLessEqual(len(plans), 9)

    def test_generate_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, zip_path, plans = recraft.generate_project(
                self._bp(), "Test App", "bear", "", out_root=tmp)
            main_kt = os.path.join(
                folder, "app", "src", "main", "java",
                "com", "recraft", "test_app", "MainActivity.kt")
            self.assertTrue(os.path.isfile(main_kt))
            text = Path(main_kt).read_text(encoding="utf-8")
            self.assertIn("package com.recraft.test_app", text)
            self.assertIn("Color.rgb(214, 48, 64)", text)  # Bear accent
            self.assertIn('"player"', text)  # planned Player screen id
            readme = Path(folder, "README.md").read_text(encoding="utf-8")
            self.assertIn("NOT generated", readme)  # payments
            self.assertTrue(os.path.isfile(os.path.join(folder, "BLUEPRINT.json")))
            self.assertTrue(os.path.isfile(zip_path))
            with zipfile.ZipFile(zip_path) as zf:
                self.assertIn("BLUEPRINT.json", zf.namelist())

    def test_tool_themes_and_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["JARVIS_RECRAFT_DIR"] = tmp
            try:
                self.assertIn("Bear Red & Black", recraft.recraft(action="themes"))
                apk = build_apk(tmp)
                msg = recraft.recraft(action="build", path=apk, name="Bear Player")
                self.assertIn("Re-crafted 'Bear Player'", msg)
                self.assertIn("com.recraft.bear_player", msg)
            finally:
                del os.environ["JARVIS_RECRAFT_DIR"]

    def test_tool_inspect_missing_file(self):
        msg = recraft.recraft(action="inspect", path="/no/such/file.apk")
        self.assertIn("cannot find", msg)


if __name__ == "__main__":
    unittest.main()
