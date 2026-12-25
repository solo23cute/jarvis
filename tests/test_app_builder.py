"""Tests for the app builder (build_app -> publish -> APK -> Bear Den Store).

Covers: the build workflow file, description -> project generation
(deterministic, checklist verified), the payments stop-and-ask gate, the
store entry shape and catalog upsert, and the GitHub chain (publish,
status, store send) against a fake GitHub client — no real network, no
real account. The publish and store-send tools must ask Solo first.

Run:
    python -m unittest tests.test_app_builder
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app_builder
import github_connect
import recraft


# ------------------------------------------------------------------- fakes

class FakeClient:
    """Just enough of github_connect.GitHubClient for the app-builder chain."""

    def __init__(self):
        self.repos = []
        self.files = {}          # (repo, path) -> {"sha", "text"}
        self.runs = []
        self.release = None
        self.created_repos = []
        self.fail_workflow = False

    def whoami(self):
        return "solo23cute"

    def list_repos(self):
        return [{"full_name": r} for r in self.repos]

    def read_file(self, repo, path, ref=""):
        key = (repo, path)
        if key not in self.files:
            raise github_connect.GitHubError("Not found.")
        return self.files[key]

    def commit_file(self, repo, branch, path, text, message, sha=""):
        if self.fail_workflow and path == app_builder.WORKFLOW_PATH:
            raise github_connect.GitHubError(
                "GitHub sign-in was refused. (403 workflow scope)")
        self.files[(repo, path)] = {"sha": "sha:" + path, "text": text}
        return {"path": path, "branch": branch, "commit": "c0ffee"}

    def actions_status(self, repo):
        return self.runs

    def _request(self, method, path, body=None, absolute_url=None, form=False):
        if method == "POST" and path == "/user/repos":
            full = "solo23cute/" + body["name"]
            self.repos.append(full)
            self.created_repos.append(body["name"])
            return {}
        if method == "GET" and "/releases/tags/" in path:
            if self.release is None:
                raise github_connect.GitHubError("Not found.")
            return self.release
        raise AssertionError("Unexpected request: %s %s" % (method, path))


class AppBuilderCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self._old_assistant = app_builder.ASSISTANT_DIR
        self._old_recraft_assistant = recraft.ASSISTANT_DIR
        self._old_confirm = app_builder.confirm_callback
        self._old_client = app_builder._client
        app_builder.ASSISTANT_DIR = Path(self.tmp.name) / "assistant"
        recraft.ASSISTANT_DIR = Path(self.tmp.name) / "assistant"
        app_builder.confirm_callback = lambda question: True
        self.fake = FakeClient()
        app_builder._client = lambda: self.fake
        self.out_root = os.path.join(self.tmp.name, "recraft-out")

    def tearDown(self):
        app_builder.ASSISTANT_DIR = self._old_assistant
        recraft.ASSISTANT_DIR = self._old_recraft_assistant
        app_builder.confirm_callback = self._old_confirm
        app_builder._client = self._old_client

    def build_pet_app(self):
        return app_builder.build_app(
            name="Pet Pal",
            description=("a pet care app with a list of my pets, reminders "
                         "for feeding time, and notes that save on the phone"),
            out_root=self.out_root)


# -------------------------------------------------------------------- tests

class WorkflowTests(AppBuilderCase):
    def test_workflow_is_deterministic_and_standard(self):
        one, two = app_builder.build_workflow_yaml(), app_builder.build_workflow_yaml()
        self.assertEqual(one, two)
        for needle in ("actions/checkout@v4", "actions/setup-java@v4",
                       "java-version: '17'", "gradle-version: '8.9'",
                       "gradle assembleDebug", "actions/upload-artifact@v4",
                       "gh release create v1.0"):
            self.assertIn(needle, one)


class GenerationTests(AppBuilderCase):
    def test_description_builds_project_with_workflow(self):
        result = self.build_pet_app()
        self.assertIn("Built the Android project for 'Pet Pal'", result)
        self.assertIn("Description checklist", result)
        last = app_builder._load_last_build()
        folder = last["folder"]
        for rel in ("settings.gradle.kts", "app/build.gradle.kts",
                    "app/src/main/AndroidManifest.xml",
                    app_builder.WORKFLOW_PATH, app_builder.META_FILE,
                    "BLUEPRINT.json"):
            self.assertTrue(os.path.isfile(os.path.join(folder, *rel.split("/"))), rel)
        workflow = Path(folder, *app_builder.WORKFLOW_PATH.split("/")).read_text()
        self.assertEqual(workflow, app_builder.build_workflow_yaml())

    def test_generation_is_deterministic(self):
        self.build_pet_app()
        first = app_builder._load_last_build()["folder"]
        self.build_pet_app()
        second = app_builder._load_last_build()["folder"]
        self.assertNotEqual(first, second)
        for rel in ("settings.gradle.kts", "app/build.gradle.kts",
                    app_builder.WORKFLOW_PATH, "BLUEPRINT.json"):
            a = Path(first, *rel.split("/")).read_text(encoding="utf-8")
            b = Path(second, *rel.split("/")).read_text(encoding="utf-8")
            self.assertEqual(a, b, rel)

    def test_payments_stop_the_build(self):
        result = app_builder.build_app(
            name="Paid Pets",
            description="a pet app with subscription payments through Stripe",
            out_root=self.out_root)
        self.assertTrue(result.startswith("Stop — payments"), result)
        self.assertFalse(os.path.exists(os.path.join(self.out_root, "projects")))


class ChecklistTests(AppBuilderCase):
    def test_checklist_covers_mapped_and_flags_unmapped(self):
        bp = {"features": [{"name": "Local data saving"},
                           {"name": "Notifications"},
                           {"name": "Camera capture"}]}
        screens = recraft.plan_screens(bp)
        lines, all_covered = app_builder.verify_checklist(bp, screens)
        text = "\n".join(lines)
        self.assertIn("Built: Local data saving (the Notes screen).", text)
        self.assertIn("Built: Notifications (the Reminders screen).", text)
        self.assertIn("NOT covered: Camera capture", text)
        self.assertFalse(all_covered)


class StoreEntryTests(AppBuilderCase):
    def test_entry_shape_matches_catalog(self):
        entry = app_builder.store_entry(
            "Pet Pal", "solo23cute/pet-pal",
            "https://github.com/solo23cute/pet-pal/releases/download/v1.0/pet-pal.apk",
            description="Pet care.")
        self.assertEqual(set(entry), {"id", "name", "emoji", "category",
                                      "status", "price", "desc", "repo",
                                      "download", "web", "version", "android"})
        self.assertEqual(entry["price"], "FREE")
        self.assertEqual(entry["status"], "Playable")
        self.assertEqual(entry["id"], "pet-pal")

    def test_upsert_replaces_same_id_and_keeps_others(self):
        catalog = {"store": "The Bear Den Store",
                   "games": [{"id": "pet-pal", "name": "Old"},
                             {"id": "candy-rush", "name": "Candy Rush"}]}
        entry = app_builder.store_entry("Pet Pal", "solo23cute/pet-pal", "u")
        updated = app_builder.upsert_catalog(catalog, entry)
        ids = [g["id"] for g in updated["games"]]
        self.assertEqual(ids, ["candy-rush", "pet-pal"])
        self.assertEqual(updated["games"][1]["name"], "Pet Pal")
        self.assertEqual(len(catalog["games"]), 2)  # original untouched


class PublishTests(AppBuilderCase):
    def test_publish_asks_first(self):
        app_builder.confirm_callback = lambda question: False
        self.build_pet_app()
        result = app_builder.publish_app_build()
        self.assertIn("did not push", result)
        self.assertEqual(self.fake.created_repos, [])
        self.assertEqual(self.fake.files, {})

    def test_publish_pushes_project_and_workflow(self):
        self.build_pet_app()
        result = app_builder.publish_app_build()
        self.assertIn("solo23cute/pet-pal", result)
        self.assertIn("building the APK now", result)
        self.assertEqual(self.fake.created_repos, ["pet-pal"])
        repo = "solo23cute/pet-pal"
        self.assertIn((repo, app_builder.WORKFLOW_PATH), self.fake.files)
        self.assertIn((repo, "app/build.gradle.kts"), self.fake.files)
        self.assertEqual(app_builder._load_last_build()["repo"], repo)

    def test_publish_reports_workflow_refusal_honestly(self):
        self.fake.fail_workflow = True
        self.build_pet_app()
        result = app_builder.publish_app_build()
        self.assertIn("would not take the build workflow file", result)
        self.assertIn("Nothing is building yet", result)


class StatusAndStoreTests(AppBuilderCase):
    APK_URL = ("https://github.com/solo23cute/pet-pal/releases/download/"
               "v1.0/pet-pal.apk")

    def _published(self):
        self.build_pet_app()
        app_builder.publish_app_build()
        self.fake.runs = [{"name": app_builder.WORKFLOW_NAME,
                           "status": "completed", "conclusion": "success",
                           "branch": "main", "url": "https://example/run/1"}]
        self.fake.release = {"assets": [{"name": "pet-pal.apk",
                                         "browser_download_url": self.APK_URL}]}

    def test_status_reports_ready_apk(self):
        self._published()
        result = app_builder.app_build_status()
        self.assertIn("is ready: " + self.APK_URL, result)

    def test_status_still_building(self):
        self.build_pet_app()
        app_builder.publish_app_build()
        self.fake.runs = [{"name": app_builder.WORKFLOW_NAME,
                           "status": "in_progress", "conclusion": "",
                           "branch": "main", "url": "https://example/run/1"}]
        self.assertIn("still building", app_builder.app_build_status())

    def test_store_send_refuses_without_apk(self):
        self.build_pet_app()
        app_builder.publish_app_build()
        result = app_builder.send_to_bear_den_store()
        self.assertIn("no finished APK", result)
        self.assertNotIn((app_builder.STORE_REPO, "catalog.json"), self.fake.files)

    def test_store_send_adds_catalog_entry(self):
        self._published()
        self.fake.files[(app_builder.STORE_REPO, "catalog.json")] = {
            "sha": "cat1",
            "text": json.dumps({"store": "The Bear Den Store",
                                "games": [{"id": "candy-rush",
                                           "name": "Candy Rush"}]}),
        }
        result = app_builder.send_to_bear_den_store()
        self.assertIn("is in the Bear Den Store now", result)
        committed = self.fake.files[(app_builder.STORE_REPO, "catalog.json")]["text"]
        catalog = json.loads(committed)
        ids = [g["id"] for g in catalog["games"]]
        self.assertEqual(ids, ["candy-rush", "pet-pal"])
        entry = catalog["games"][1]
        self.assertEqual(entry["download"], self.APK_URL)
        self.assertEqual(entry["price"], "FREE")

    def test_store_send_asks_first(self):
        self._published()
        app_builder.confirm_callback = lambda question: False
        result = app_builder.send_to_bear_den_store()
        self.assertIn("did not send", result)
        self.assertNotIn((app_builder.STORE_REPO, "catalog.json"), self.fake.files)


class RegistrationTests(AppBuilderCase):
    def test_tools_registered_for_both_brains(self):
        import tools
        for name in ("build_app", "publish_app_build", "app_build_status",
                     "send_to_bear_den_store"):
            self.assertIn(name, tools.TOOLS)
        self.assertIsNotNone(app_builder.confirm_callback)


if __name__ == "__main__":
    unittest.main()
