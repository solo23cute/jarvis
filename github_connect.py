"""Jarvis GitHub connect (desktop PC + shared rules for mobile).

One tap, Solo connects ONCE, Jarvis remembers. The only way in is the
GitHub device flow: tap Connect GitHub, type the short code GitHub shows,
approve. Solo never pastes a token and never pastes a client id -- the
OAuth App client id is public (not a secret), so it ships inside Jarvis
as config.GITHUB_CLIENT_ID (mobile: GH_CLIENT_ID in the app page). It is
empty until the free OAuth App is registered once; see
docs/GITHUB-CONNECT.md. Until then Connect GitHub shows a friendly
"not set up yet" message.

Token storage: Windows DPAPI (tied to Solo's Windows login) when available,
otherwise a 0600 file in ~/.jarvis/. The token is never logged or shown;
status only ever reports the GitHub login name.

Work Jarvis can do: list Solo's repos, browse/open files, create a branch,
edit + commit a file, open a pull request, check Actions status.
Merge and delete are RISKY: callers must ask Solo first (confirm=True),
the client refuses without it.
"""
import base64
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
DEVICE_CODE_URL = "https://github.com/login/device/code"
DEVICE_TOKEN_URL = "https://github.com/login/oauth/access_token"
RISKY_ACTIONS = ("merge", "delete")

NOT_SET_UP = ("GitHub sign-in is not set up yet. Jarvis needs its free "
              "GitHub app registered one time first (docs/GITHUB-CONNECT.md). "
              "No token needed, and you never paste anything.")


def bundled_client_id():
    """The public OAuth App client id shipped in config.py ('' until set up)."""
    try:
        import config
        return (config.GITHUB_CLIENT_ID or "").strip()
    except Exception:
        return ""


def signin_ready():
    return bool(bundled_client_id())
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_BRANCH_RE = re.compile(r"^[A-Za-z0-9_./-]+$")


class GitHubError(Exception):
    pass


class NeedsConfirmation(GitHubError):
    pass


def _store_dir():
    d = os.path.join(os.path.expanduser("~"), ".jarvis")
    os.makedirs(d, exist_ok=True)
    return d


def _store_path():
    return os.path.join(_store_dir(), "github.json")


# ---- token storage: DPAPI on Windows, 0600 file elsewhere ----
def _dpapi(data, protect=True):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buf = ctypes.create_string_buffer(data, len(data))
    src = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    dst = Blob()
    fn = (ctypes.windll.crypt32.CryptProtectData if protect
          else ctypes.windll.crypt32.CryptUnprotectData)
    if not fn(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(dst)):
        raise GitHubError("Windows could not protect the GitHub sign-in.")
    try:
        return ctypes.string_at(dst.pbData, dst.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(dst.pbData)


def save_connection(token, login, client_id=""):
    token = (token or "").strip()
    if not token:
        raise GitHubError("No GitHub token to save.")
    record = {"login": login or "", "client_id": client_id or ""}
    try:
        record["token_dpapi"] = base64.b64encode(
            _dpapi(token.encode("utf-8"))).decode("ascii")
    except Exception:
        record["token"] = token  # non-Windows fallback, file is 0600
    path = _store_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(record, f)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return {"login": record["login"], "remembered": True}


def load_connection():
    try:
        with open(_store_path(), encoding="utf-8") as f:
            record = json.load(f)
    except Exception:
        return None
    token = ""
    if record.get("token_dpapi"):
        try:
            token = _dpapi(base64.b64decode(record["token_dpapi"]),
                           protect=False).decode("utf-8")
        except Exception:
            return None
    else:
        token = record.get("token", "")
    if not token:
        return None
    return {"token": token, "login": record.get("login", ""),
            "client_id": record.get("client_id", "")}


def forget_connection():
    try:
        os.remove(_store_path())
        return True
    except OSError:
        return False


def connection_status():
    conn = load_connection()
    if not conn:
        return {"connected": False, "login": ""}
    return {"connected": True, "login": conn["login"]}


def is_risky(action):
    return str(action).lower() in RISKY_ACTIONS


def _check_repo(repo):
    if not _REPO_RE.match(repo or "") or ".." in repo:
        raise GitHubError("Repo must look like owner/name, e.g. solo23cute/jarvis.")
    return repo


def _check_branch(branch):
    if not _BRANCH_RE.match(branch or "") or ".." in branch or branch.startswith("/"):
        raise GitHubError("That branch name is not allowed.")
    return branch


def _check_path(path):
    path = (path or "").strip().lstrip("/")
    if ".." in path.split("/"):
        raise GitHubError("That file path is not allowed.")
    return path


class GitHubClient:
    """Small GitHub REST client. `opener` is injectable for tests."""

    def __init__(self, token, opener=None):
        if not (token or "").strip():
            raise GitHubError("Connect GitHub first.")
        self._token = token.strip()
        self._opener = opener or urllib.request.urlopen

    @classmethod
    def from_saved(cls, opener=None):
        conn = load_connection()
        if not conn:
            raise GitHubError("GitHub is not connected yet. Tap Connect GitHub.")
        return cls(conn["token"], opener=opener)

    def _request(self, method, path, body=None, absolute_url=None, form=False):
        url = absolute_url or (API + path)
        data = None
        headers = {"Accept": "application/vnd.github+json",
                   "User-Agent": "Jarvis-Solo",
                   "X-GitHub-Api-Version": "2022-11-28"}
        if not absolute_url:
            headers["Authorization"] = "Bearer " + self._token
        if body is not None:
            if form:
                data = urllib.parse.urlencode(body).encode("utf-8")
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            else:
                data = json.dumps(body).encode("utf-8")
                headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self._opener(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = json.loads(e.read().decode("utf-8", "replace")).get("message", "")
            except Exception:
                pass
            if e.code in (401, 403):
                raise GitHubError("GitHub sign-in was refused. Connect again "
                                  "with a fresh token. " + detail)
            raise GitHubError("GitHub said no (%s). %s" % (e.code, detail))
        except Exception as e:
            raise GitHubError("Could not reach GitHub: " + str(e))
        return json.loads(raw) if raw.strip() else {}

    # ---- connect ----
    def whoami(self):
        me = self._request("GET", "/user")
        return me.get("login", "")

    def connect_and_remember(self, client_id=""):
        login = self.whoami()
        save_connection(self._token, login,
                        client_id=client_id or bundled_client_id())
        return {"connected": True, "login": login, "remembered": True}

    # ---- repos / files ----
    def list_repos(self):
        repos = self._request(
            "GET", "/user/repos?per_page=100&sort=updated&affiliation=owner")
        return [{"full_name": r["full_name"], "private": bool(r.get("private")),
                 "default_branch": r.get("default_branch", "main"),
                 "updated_at": r.get("updated_at", "")} for r in repos]

    def list_files(self, repo, path="", ref=""):
        _check_repo(repo)
        path = _check_path(path)
        q = ("?ref=" + urllib.parse.quote(ref)) if ref else ""
        out = self._request("GET", "/repos/%s/contents/%s%s" % (
            repo, urllib.parse.quote(path), q))
        if isinstance(out, dict):
            out = [out]
        return [{"name": e["name"], "path": e["path"], "type": e["type"],
                 "size": e.get("size", 0), "sha": e.get("sha", "")} for e in out]

    def read_file(self, repo, path, ref=""):
        _check_repo(repo)
        path = _check_path(path)
        q = ("?ref=" + urllib.parse.quote(ref)) if ref else ""
        out = self._request("GET", "/repos/%s/contents/%s%s" % (
            repo, urllib.parse.quote(path), q))
        if out.get("type") != "file":
            raise GitHubError("That is a folder, not a file.")
        text = base64.b64decode(out.get("content", "")).decode("utf-8", "replace")
        return {"path": path, "sha": out.get("sha", ""), "text": text}

    # ---- branch / commit / PR ----
    def create_branch(self, repo, branch, from_branch="main"):
        _check_repo(repo)
        _check_branch(branch)
        _check_branch(from_branch)
        ref = self._request("GET", "/repos/%s/git/ref/heads/%s" % (repo, from_branch))
        sha = ref["object"]["sha"]
        self._request("POST", "/repos/%s/git/refs" % repo,
                      {"ref": "refs/heads/" + branch, "sha": sha})
        return {"branch": branch, "from": from_branch, "sha": sha}

    def commit_file(self, repo, branch, path, text, message, sha=""):
        _check_repo(repo)
        _check_branch(branch)
        path = _check_path(path)
        if not path:
            raise GitHubError("Pick a file to commit.")
        body = {"message": message or ("Jarvis update " + path),
                "content": base64.b64encode(text.encode("utf-8")).decode("ascii"),
                "branch": branch}
        if sha:
            body["sha"] = sha
        out = self._request("PUT", "/repos/%s/contents/%s" % (
            repo, urllib.parse.quote(path)), body)
        return {"path": path, "branch": branch,
                "commit": (out.get("commit") or {}).get("sha", "")}

    def open_pull_request(self, repo, branch, base="main", title="", body=""):
        _check_repo(repo)
        _check_branch(branch)
        _check_branch(base)
        out = self._request("POST", "/repos/%s/pulls" % repo,
                            {"title": title or ("Jarvis: " + branch),
                             "head": branch, "base": base, "body": body or ""})
        return {"number": out.get("number"), "url": out.get("html_url", "")}

    def list_pull_requests(self, repo):
        _check_repo(repo)
        out = self._request("GET", "/repos/%s/pulls?state=open&per_page=30" % repo)
        return [{"number": p["number"], "title": p["title"],
                 "branch": p["head"]["ref"], "url": p["html_url"]} for p in out]

    # ---- Actions ----
    def actions_status(self, repo):
        _check_repo(repo)
        out = self._request("GET", "/repos/%s/actions/runs?per_page=10" % repo)
        return [{"name": r.get("name", ""), "status": r.get("status", ""),
                 "conclusion": r.get("conclusion") or "",
                 "branch": r.get("head_branch", ""),
                 "url": r.get("html_url", "")}
                for r in out.get("workflow_runs", [])]

    # ---- risky: ask Solo first, always ----
    def merge_pull_request(self, repo, number, confirm=False):
        if not confirm:
            raise NeedsConfirmation(
                "Merging PR #%s in %s is risky. Ask Solo first." % (number, repo))
        _check_repo(repo)
        out = self._request("PUT", "/repos/%s/pulls/%s/merge" % (repo, int(number)), {})
        return {"merged": bool(out.get("merged")), "message": out.get("message", "")}

    def delete_file(self, repo, branch, path, sha, confirm=False):
        if not confirm:
            raise NeedsConfirmation(
                "Deleting %s in %s is risky. Ask Solo first." % (path, repo))
        _check_repo(repo)
        _check_branch(branch)
        path = _check_path(path)
        self._request("DELETE", "/repos/%s/contents/%s" % (
            repo, urllib.parse.quote(path)),
            {"message": "Jarvis delete " + path, "sha": sha, "branch": branch})
        return {"deleted": path, "branch": branch}


# ---- device flow: one tap, the bundled public client id does the rest ----
def device_flow_start(client_id="", opener=None):
    client_id = (client_id or "").strip() or bundled_client_id()
    if not client_id:
        raise GitHubError(NOT_SET_UP)
    client = GitHubClient("device-flow", opener=opener)
    out = client._request("POST", "", {"client_id": client_id,
                                       "scope": "repo workflow"},
                          absolute_url=DEVICE_CODE_URL, form=True)
    if "device_code" not in out:
        raise GitHubError("GitHub did not start device sign-in: " +
                          str(out.get("error_description") or out.get("error") or out))
    return {"device_code": out["device_code"], "user_code": out["user_code"],
            "verification_uri": out.get("verification_uri",
                                        "https://github.com/login/device"),
            "interval": int(out.get("interval", 5)),
            "expires_in": int(out.get("expires_in", 900))}


def device_flow_poll(client_id, device_code, opener=None):
    """Returns token string, '' while waiting, raises on denial/expiry.

    Pass client_id="" (or None) to use the bundled public client id."""
    client_id = (client_id or "").strip() or bundled_client_id()
    if not client_id:
        raise GitHubError(NOT_SET_UP)
    client = GitHubClient("device-flow", opener=opener)
    out = client._request("POST", "", {
        "client_id": client_id, "device_code": device_code,
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code"},
        absolute_url=DEVICE_TOKEN_URL, form=True)
    if out.get("access_token"):
        return out["access_token"]
    err = out.get("error", "")
    if err in ("authorization_pending", "slow_down"):
        return ""
    raise GitHubError("GitHub device sign-in stopped: " +
                      str(out.get("error_description") or err or out))


SETUP_STEPS = (
    "Connect GitHub once, Solo:\n"
    "1. Tap Connect GitHub in Jarvis.\n"
    "2. GitHub shows a short code. Type it on the GitHub page that opens, "
    "and approve. That is all -- no token, no pasting.\n"
    "3. Jarvis remembers you on this device. You only do this one time.\n"
    "4. Tap My repos, pick one, browse files, make a branch, edit, commit, "
    "open a PR. Jarvis asks before merge or delete, always."
)
