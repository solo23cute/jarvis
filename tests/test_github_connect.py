import base64
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import github_connect as gh


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener_for(routes, seen):
    def opener(req, timeout=30):
        seen.append((req.get_method(), req.full_url,
                     req.data.decode() if req.data else ""))
        for key, payload in routes.items():
            if key in req.full_url:
                return FakeResp(json.dumps(payload).encode())
        raise AssertionError("unexpected " + req.full_url)
    return opener


class GitHubConnectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["HOME"] = self.tmp

    def test_remember_once_and_forget(self):
        gh.save_connection("tok-secret-123", "solo23cute")
        status = gh.connection_status()
        self.assertEqual(status, {"connected": True, "login": "solo23cute"})
        self.assertNotIn("tok-secret-123", json.dumps(status))
        self.assertEqual(gh.load_connection()["token"], "tok-secret-123")
        self.assertTrue(gh.forget_connection())
        self.assertFalse(gh.connection_status()["connected"])

    def test_repos_files_branch_commit_pr_actions(self):
        seen = []
        routes = {
            "/user/repos": [{"full_name": "solo23cute/jarvis", "private": False,
                             "default_branch": "main", "updated_at": "x"}],
            "/contents/README.md": {"type": "file", "sha": "abc",
                                    "content": base64.b64encode(b"hi").decode()},
            "/git/ref/heads/main": {"object": {"sha": "deadbeef"}},
            "/git/refs": {"ref": "refs/heads/jarvis-fix"},
            "/pulls": {"number": 16, "html_url": "https://github.com/x/pull/16"},
            "/actions/runs": {"workflow_runs": [
                {"name": "CI", "status": "completed", "conclusion": "success",
                 "head_branch": "main", "html_url": "u"}]},
        }
        c = gh.GitHubClient("tok", opener=opener_for(routes, seen))
        self.assertEqual(c.list_repos()[0]["full_name"], "solo23cute/jarvis")
        self.assertEqual(c.read_file("solo23cute/jarvis", "README.md")["text"], "hi")
        self.assertEqual(c.create_branch("solo23cute/jarvis", "jarvis-fix")["sha"],
                         "deadbeef")
        out = c.commit_file("solo23cute/jarvis", "jarvis-fix", "README.md",
                            "hello", "msg", sha="abc")
        self.assertEqual(out["branch"], "jarvis-fix")
        self.assertEqual(c.open_pull_request("solo23cute/jarvis", "jarvis-fix")["number"], 16)
        self.assertEqual(c.actions_status("solo23cute/jarvis")[0]["conclusion"], "success")

    def test_merge_and_delete_ask_first(self):
        c = gh.GitHubClient("tok", opener=opener_for({}, []))
        with self.assertRaises(gh.NeedsConfirmation):
            c.merge_pull_request("solo23cute/jarvis", 16)
        with self.assertRaises(gh.NeedsConfirmation):
            c.delete_file("solo23cute/jarvis", "main", "x.txt", "sha")
        self.assertTrue(gh.is_risky("merge"))
        self.assertTrue(gh.is_risky("delete"))

    def test_bad_repo_and_path_refused(self):
        c = gh.GitHubClient("tok", opener=opener_for({}, []))
        with self.assertRaises(gh.GitHubError):
            c.list_files("not-a-repo")
        with self.assertRaises(gh.GitHubError):
            c.read_file("solo23cute/jarvis", "../secret")

    def test_device_flow(self):
        seen = []
        routes = {"login/device/code": {"device_code": "dc", "user_code": "ABCD-1234",
                                        "verification_uri": "https://github.com/login/device",
                                        "interval": 5, "expires_in": 900},
                  "login/oauth/access_token": {"error": "authorization_pending"}}
        start = gh.device_flow_start("client123", opener=opener_for(routes, seen))
        self.assertEqual(start["user_code"], "ABCD-1234")
        self.assertEqual(gh.device_flow_poll("client123", "dc",
                                             opener=opener_for(routes, seen)), "")


if __name__ == "__main__":
    unittest.main()
