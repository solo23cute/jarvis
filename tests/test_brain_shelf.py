"""Tests for the brain shelf: brain_shelf.py.

Covers the catalog (plain-words labels, conservative fit check for
the Galaxy A17), per-persona picks and their persistence, and the
download flow — exercised with a fake opener serving known bytes,
never the network. State is isolated with JARVIS_BRAIN_SHELF /
JARVIS_BRAIN_SHELF_DIR into a temp folder.
"""
import io
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TMP = tempfile.mkdtemp(prefix="jarvis-brain-shelf-")
_SAVED = {k: os.environ.get(k)
          for k in ("JARVIS_BRAIN_SHELF", "JARVIS_BRAIN_SHELF_DIR")}
os.environ["JARVIS_BRAIN_SHELF"] = str(Path(_TMP) / "shelf.json")
os.environ["JARVIS_BRAIN_SHELF_DIR"] = str(Path(_TMP) / "brains")

import brain_shelf  # noqa: E402


def tearDownModule():
    for key, value in _SAVED.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


class CatalogTests(unittest.TestCase):
    def test_catalog_shape(self):
        entries = brain_shelf.catalog()
        self.assertEqual(len(entries), 5)
        ids = [e["id"] for e in entries]
        self.assertEqual(len(set(ids)), 5)
        for e in entries:
            self.assertTrue(e["label"])
            self.assertTrue(e["blurb"])
            self.assertGreater(e["size_gb"], 0)
            self.assertIn(e["repo"], brain_shelf.download_url(e))

    def test_fit_check_is_conservative(self):
        self.assertEqual(brain_shelf.fits_phone(
            brain_shelf.entry("clever-bear")), "fits")
        self.assertEqual(brain_shelf.fits_phone(
            brain_shelf.entry("big-bear")), "tight")
        # A roomier phone fits the big brain: the check is about size,
        # not a hidden ban.
        self.assertEqual(brain_shelf.fits_phone(
            brain_shelf.entry("big-bear"), ram_gb=8.0), "fits")


class PickTests(unittest.TestCase):
    def setUp(self):
        path = brain_shelf.settings_path()
        if path.exists():
            path.unlink()

    def test_pick_and_persist(self):
        brain_shelf.set_pick("sage", "steady-bear")
        self.assertEqual(brain_shelf.pick_for("sage")["id"], "steady-bear")
        self.assertEqual(brain_shelf.picks(), {"sage": "steady-bear"})
        brain_shelf.set_pick("wren", "swift-cub")
        self.assertEqual(brain_shelf.pick_for("wren")["name"], "Qwen2.5 0.5B")
        self.assertIsNone(brain_shelf.pick_for("nona"))

    def test_unknown_brain_is_refused_plainly(self):
        with self.assertRaises(brain_shelf.BrainShelfError):
            brain_shelf.set_pick("sage", "mega-brain-9000")
        self.assertEqual(brain_shelf.picks(), {})

    def test_pick_tool(self):
        out = brain_shelf.brain_shelf_pick(persona="nona", model="quick-bear")
        self.assertIn("Nona", out)
        self.assertIn("Llama 3.2 1B", out)
        bad = brain_shelf.brain_shelf_pick(persona="nona", model="nope")
        self.assertIn("no brain called", bad)


class DownloadTests(unittest.TestCase):
    """The download flow, with the catalog size shrunk so a small fake
    payload counts as the whole brain."""

    def setUp(self):
        self.entry = brain_shelf.entry("swift-cub")
        self.real_size = self.entry["size_gb"]
        self.entry["size_gb"] = 1024 / (1024 ** 3)  # 1 KB, in GB
        self.payload = b"fake-gguf-bytes" * 128  # 1920 bytes > 1 KB

    def tearDown(self):
        self.entry["size_gb"] = self.real_size

    def test_download_streams_and_lands(self):
        seen = {}

        def opener(url):
            seen["url"] = url
            return io.BytesIO(self.payload)

        path = brain_shelf.download("swift-cub", opener=opener)
        self.assertEqual(path.read_bytes(), self.payload)
        self.assertIn("huggingface.co", seen["url"])
        self.assertTrue(brain_shelf.is_downloaded(self.entry))
        # Second call is a no-op: the opener is never touched.
        again = brain_shelf.download(
            "swift-cub", opener=lambda url: 1 / 0)
        self.assertEqual(again, path)

    def test_failed_download_saves_nothing(self):
        def opener(url):
            raise urllib.error.URLError("no route")

        with self.assertRaises(brain_shelf.BrainShelfError):
            brain_shelf.download("quick-bear", opener=opener)
        folder = brain_shelf.models_dir()
        leftovers = [p.name for p in folder.glob("*quick*")] \
            if folder.exists() else []
        self.assertEqual(leftovers, [])

    def test_list_tool_is_honest_about_the_runtime(self):
        text = brain_shelf.brain_shelf_list()
        self.assertIn("swift-cub", text)
        self.assertIn("no pick is claimed to be thinking", text)


if __name__ == "__main__":
    unittest.main()
