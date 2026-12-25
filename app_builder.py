"""App builder: describe an app -> real Android project -> real APK -> store.

The last mile of the Studio / RemakeCraft chain, in Jarvis's own Python:

  * Describe it: a plain-words description becomes a feature blueprint
    (reengineer.analyze_project), or the newest saved blueprint from
    Re-engineer / Re-craft is used.
  * Build the project: recraft.generate_project writes a fresh, original
    Android project from the blueprint, and this module adds the standard
    GitHub Actions build workflow Solo's projects use, plus a description
    checklist that verifies the generated screens against the blueprint
    before anything is called done.
  * Build the APK: publish_app_build pushes the project to a repo under
    Solo's GitHub account through Jarvis's existing GitHub connect
    (github_connect — the sign-in Solo already made; no new key storage),
    which triggers the workflow. app_build_status reports the run in
    plain words and, once it passes, the release APK's download link.
  * Send to my Store: send_to_bear_den_store adds the finished app to
    catalog.json in solo23cute/Bear-Den-Games-Store. The store app reads
    that file live from GitHub, so the entry appears without rebuilding
    the store app. It only ever sends when Solo says yes.

Safety, same as everywhere else in Solo's projects: the project is built
EXACTLY from the blueprint Solo described (checklist verified, nothing
substituted); payments are NEVER generated — a blueprint that mentions
payments stops the build and asks Solo; deconstruction stays limited to
apps Solo owns or is licensed to study (that rule lives in recraft /
reengineer); creating a repo and sending to the store ask first.
"""
import json
import os

import github_connect
import recraft
import reengineer
from config import ASSISTANT_DIR

STORE_REPO = "solo23cute/Bear-Den-Games-Store"
STORE_CATALOG_PATH = "catalog.json"
WORKFLOW_PATH = ".github/workflows/build-apk.yml"
WORKFLOW_NAME = "Build Android APK"
RELEASE_TAG = "v1.0"
META_FILE = "APP-BUILD.json"

# Set by tools.py so the tools can ask Solo yes/no (voice or keyboard).
confirm_callback = None


def _ask(question):
    if confirm_callback is None:
        return False
    return bool(confirm_callback(question))


# ---------------------------------------------------------------- workflow

def build_workflow_yaml():
    """The standard Android build workflow Solo's projects use.

    Same shape as the Bear Den Store's own workflow (checkout, Temurin 17,
    Gradle 8.9, assembleDebug, upload the APK), plus one extra step: the
    finished APK is published as the v1.0 GitHub release, so the store
    entry gets one steady download link.
    """
    return (
        "name: " + WORKFLOW_NAME + "\n"
        "on: [push, workflow_dispatch]\n"
        "permissions:\n"
        "  contents: write\n"
        "jobs:\n"
        "  build:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - uses: actions/checkout@v4\n"
        "      - uses: actions/setup-java@v4\n"
        "        with: {distribution: temurin, java-version: '17'}\n"
        "      - uses: actions/setup-gradle@v4\n"
        "        with: {gradle-version: '8.9'}\n"
        "      - run: gradle assembleDebug --stacktrace\n"
        "      - uses: actions/upload-artifact@v4\n"
        "        with: {name: app-debug-apk, path: app/build/outputs/apk/debug/*.apk}\n"
        "      - name: Publish the APK as the " + RELEASE_TAG + " release\n"
        "        if: github.ref == 'refs/heads/main'\n"
        "        env:\n"
        "          GH_TOKEN: ${{ github.token }}\n"
        "        run: |\n"
        "          APK_NAME=\"${GITHUB_REPOSITORY##*/}.apk\"\n"
        "          cp app/build/outputs/apk/debug/app-debug.apk \"$APK_NAME\"\n"
        "          gh release create " + RELEASE_TAG + " \"$APK_NAME\" --title \"" + RELEASE_TAG + "\""
        " --notes \"Built by Jarvis from Solo's description.\" || gh release upload "
        + RELEASE_TAG + " \"$APK_NAME\" --clobber\n"
    )


# --------------------------------------------------------------- checklist

# Feature-name prefix -> the screen kind recraft.plan_screens builds for it.
# Mirrors plan_screens so the checklist checks the same promise the
# generator makes; a feature with no mapping is reported NOT covered.
_FEATURE_SCREENS = (
    (("Stories", "Navigation"), "List"),
    (("Media",), "Player"),
    (("Reading",), "Reader"),
    (("Messaging",), "Chat"),
    (("User accounts",), "Profile"),
    (("Games",), "Game"),
    (("Notifications",), "Reminders"),
    (("Local data",), "Notes"),
    (("Maps",), "Notes"),
)


def verify_checklist(bp, screens):
    """Check a generated project against its blueprint, in plain words.

    Returns (lines, all_covered). Every blueprint feature is either tied
    to a generated screen or named as not covered — nothing is quietly
    swapped or dropped.
    """
    kinds = {s.get("kind") for s in screens}
    lines = []
    all_covered = True
    for feature in bp.get("features", []):
        name = str(feature.get("name", "")).strip()
        if not name:
            continue
        kind = ""
        for prefixes, screen_kind in _FEATURE_SCREENS:
            if name.startswith(prefixes):
                kind = screen_kind
                break
        if kind and kind in kinds:
            lines.append("Built: %s (the %s screen)." % (name, kind))
        elif kind:
            lines.append("NOT covered: %s — the %s screen was not generated."
                         % (name, kind))
            all_covered = False
        else:
            lines.append("NOT covered: %s — no screen is generated for this "
                         "feature yet." % name)
            all_covered = False
    screen_titles = ", ".join(s.get("title", "") for s in screens)
    lines.append("Screens built: %s." % (screen_titles or "none"))
    return lines, all_covered


def _has_payments(bp):
    return any(str(f.get("name", "")).startswith("Payments")
               for f in bp.get("features", []))


# ------------------------------------------------------------------- state

def _state_dir():
    folder = os.path.join(str(ASSISTANT_DIR), "app_builder")
    os.makedirs(folder, exist_ok=True)
    return folder


def _save_last_build(meta):
    with open(os.path.join(_state_dir(), "last-build.json"), "w",
              encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)


def _load_last_build():
    path = os.path.join(_state_dir(), "last-build.json")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _read_meta(folder):
    path = os.path.join(folder, META_FILE)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


# ------------------------------------------------------------- build (local)

def build_app(name="", description="", theme="bear", brief="", out_root=None):
    """Build a real Android app project from a description or the newest blueprint, with the GitHub Actions workflow inside, ready to publish. Payments are never generated: if the blueprint mentions payments, this stops and asks Solo instead."""
    app_name = str(name or "").strip()
    bp = None
    if str(description or "").strip():
        analysis = reengineer.analyze_project(app_name, "", str(description))
        bp = analysis["blueprint"]
        if not app_name:
            app_name = analysis["appName"]
        recraft.save_last_blueprint(bp)
    else:
        bp = recraft.load_last_blueprint()
        if bp is None:
            return ("No blueprint yet. Describe the app (build_app with a "
                    "description), or take one apart first with the "
                    "reengineer or recraft tools.")
        if not app_name:
            app_name = str(bp.get("appLabel") or "Re-crafted App")
    if _has_payments(bp):
        return ("Stop — payments showed up in this app's blueprint. Payments "
                "are never generated, so I did not build anything. If you "
                "want this app without payments, say so and I will build "
                "that version; payment features are set up by you, by hand, "
                "only when you say so.")
    theme_key = recraft.get_theme(str(theme or "bear").strip().lower())["key"]
    folder, zip_path, screens = recraft.generate_project(
        bp, app_name, theme_key, str(brief or ""), out_root=out_root)
    workflow_file = os.path.join(folder, *WORKFLOW_PATH.split("/"))
    os.makedirs(os.path.dirname(workflow_file), exist_ok=True)
    with open(workflow_file, "w", encoding="utf-8") as fh:
        fh.write(build_workflow_yaml())
    slug = recraft.safe_slug(app_name)
    meta = {"app_name": app_name, "slug": slug,
            "package": "com.recraft." + slug.replace("-", "_"),
            "theme": theme_key, "folder": folder, "zip": zip_path,
            "repo": "", "description": str(description or "")}
    with open(os.path.join(folder, META_FILE), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    _save_last_build(meta)
    lines, all_covered = verify_checklist(bp, screens)
    out = ["Built the Android project for '%s' (theme: %s)."
           % (app_name, theme_key),
           "Package: " + meta["package"],
           "Project folder: " + folder,
           "",
           "Description checklist — the app was built from your blueprint, "
           "nothing swapped in:"]
    out += ["- " + line for line in lines]
    if all_covered:
        out.append("Every feature in the blueprint has a screen in the "
                   "project.")
    else:
        out.append("Some features above are NOT covered yet — the project "
                   "is honest about that; it is not called done for those.")
    out.append("")
    out.append("Next step: publish_app_build pushes this project to your "
               "GitHub, and GitHub builds the real APK. Then "
               "app_build_status watches it, and send_to_bear_den_store "
               "can put it in the Bear Den Store.")
    return "\n".join(out)


# ------------------------------------------------------------ GitHub chain

def _client():
    return github_connect.GitHubClient.from_saved()


def _project_files(folder):
    """All text files of a generated project, repo-relative, sorted."""
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        for filename in sorted(filenames):
            full = os.path.join(dirpath, filename)
            rel = os.path.relpath(full, folder).replace(os.sep, "/")
            out.append(rel)
    return sorted(out)


def _commit_file(client, repo, branch, path, text, message):
    sha = ""
    try:
        sha = client.read_file(repo, path, ref=branch).get("sha", "")
    except github_connect.GitHubError:
        sha = ""
    return client.commit_file(repo, branch, path, text, message, sha=sha)


def publish_app_build(folder=""):
    """Push a built app project to its own GitHub repo (asks first), which starts the APK build. Uses the GitHub sign-in Jarvis already has."""
    meta = _read_meta(str(folder)) if str(folder or "").strip() else None
    if meta is None:
        last = _load_last_build()
        if last:
            meta = _read_meta(last.get("folder", "")) or last
    if not meta or not meta.get("folder") or not os.path.isdir(meta["folder"]):
        return ("No built app project to publish. Build one first with "
                "build_app.")
    folder = meta["folder"]
    slug = meta["slug"]
    if not _ask("Create the GitHub repo '%s' under your account (public, "
                "like your other game repos) and push '%s' so GitHub can "
                "build the APK?" % (slug, meta["app_name"])):
        return "Okay, I did not push anything to GitHub."
    try:
        client = _client()
        login = client.whoami()
    except github_connect.GitHubError as exc:
        return "GitHub is not connected for Jarvis: %s" % exc
    repo = "%s/%s" % (login, slug)
    try:
        existing = {r["full_name"].lower() for r in client.list_repos()}
        if repo.lower() not in existing:
            client._request("POST", "/user/repos",
                            {"name": slug, "private": False, "auto_init": True,
                             "description": "Built by Jarvis from Solo's "
                                            "description."})
    except github_connect.GitHubError as exc:
        return "Could not get the repo ready: %s" % exc
    workflow_ok = True
    pushed = 0
    for rel in _project_files(folder):
        path = os.path.join(folder, *rel.split("/"))
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            continue
        try:
            _commit_file(client, repo, "main", rel, text,
                         "Jarvis app build: " + meta["app_name"])
            pushed += 1
        except github_connect.GitHubError as exc:
            if rel == WORKFLOW_PATH:
                workflow_ok = False
                workflow_error = str(exc)
            else:
                return ("Pushing %s failed: %s" % (rel, exc))
    meta["repo"] = repo
    with open(os.path.join(folder, META_FILE), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    _save_last_build(meta)
    actions_url = "https://github.com/%s/actions" % repo
    if not workflow_ok:
        return ("Pushed %d files to %s, BUT GitHub would not take the "
                "build workflow file (%s). That file is what makes GitHub "
                "build the APK, and GitHub only accepts it when your "
                "sign-in has the workflow permission. Nothing is building "
                "yet. Add that permission to the GitHub connection, then "
                "say publish again. Repo: https://github.com/%s"
                % (pushed, repo, workflow_error, repo))
    return ("Pushed %d files to %s. The push starts the '%s' workflow, so "
            "GitHub is building the APK now. Watch it here: %s — or ask me "
            "with app_build_status." % (pushed, repo, WORKFLOW_NAME,
                                        actions_url))


def _release_apk(client, repo):
    """(download_url, tag) of the release APK, or (None, '') if not built."""
    try:
        out = client._request("GET", "/repos/%s/releases/tags/%s"
                              % (repo, RELEASE_TAG))
    except github_connect.GitHubError:
        return None, ""
    wanted = repo.split("/")[-1] + ".apk"
    for asset in out.get("assets", []):
        if asset.get("name") == wanted:
            return asset.get("browser_download_url", ""), RELEASE_TAG
    return None, ""


def app_build_status(repo=""):
    """Plain-words status of the newest APK build for an app Jarvis published, with the APK download link once it is ready."""
    repo = str(repo or "").strip()
    if not repo:
        last = _load_last_build()
        repo = (last or {}).get("repo", "")
    if not repo:
        return ("No app build to check yet. Build one with build_app, then "
                "publish it with publish_app_build.")
    try:
        client = _client()
        runs = client.actions_status(repo)
    except github_connect.GitHubError as exc:
        return "Could not check the build: %s" % exc
    run = next((r for r in runs if r.get("name") == WORKFLOW_NAME), None)
    if run is None:
        return ("No '%s' run has started for %s yet. If you just pushed, "
                "give it a moment and ask again." % (WORKFLOW_NAME, repo))
    url = run.get("url", "")
    if run.get("status") != "completed":
        return ("The APK for %s is still building (status: %s). Run page: %s"
                % (repo, run.get("status", "working"), url))
    if run.get("conclusion") != "success":
        return ("The APK build for %s did not pass (result: %s). The run "
                "page shows which step failed: %s"
                % (repo, run.get("conclusion") or "unknown", url))
    apk_url, _tag = _release_apk(client, repo)
    if not apk_url:
        return ("The build for %s passed, but the %s release APK is not "
                "there yet. Give it a moment and ask again. Run page: %s"
                % (repo, RELEASE_TAG, url))
    return ("The APK for %s is ready: %s\nSay 'send it to my store' and I "
            "will ask you, then add it to the Bear Den Store."
            % (repo, apk_url))


# ------------------------------------------------------------- Bear Den Store

def store_entry(app_name, repo, apk_url, description="", category="App",
                emoji=""):
    """One Bear Den Store catalog entry, in the catalog's own shape."""
    if not emoji:
        emoji = {"Game": "🎮", "App": "🐻"}.get(category, "🐻")
    return {
        "id": recraft.safe_slug(app_name),
        "name": app_name,
        "emoji": emoji,
        "category": category,
        "status": "Playable",
        "price": "FREE",
        "desc": description or ("Built by Jarvis from Solo's description."),
        "repo": "https://github.com/" + repo,
        "download": apk_url,
        "web": "https://github.com/" + repo,
        "version": RELEASE_TAG,
        "android": "7.0+",
    }


def upsert_catalog(catalog, entry):
    """Insert or replace a store entry by id. Returns the new catalog."""
    games = [g for g in catalog.get("games", []) if g.get("id") != entry["id"]]
    games.append(entry)
    out = dict(catalog)
    out["games"] = games
    return out


def send_to_bear_den_store(name="", repo=""):
    """Add a finished, built app to the Bear Den Store catalog (asks first). Only works once the APK release exists."""
    last = _load_last_build() or {}
    repo = str(repo or "").strip() or last.get("repo", "")
    app_name = str(name or "").strip() or last.get("app_name", "")
    if not repo or not app_name:
        return ("I do not know which app to send. Build and publish one "
                "first (build_app, then publish_app_build).")
    try:
        client = _client()
        apk_url, _tag = _release_apk(client, repo)
    except github_connect.GitHubError as exc:
        return "Could not check for the finished APK: %s" % exc
    if not apk_url:
        return ("There is no finished APK for %s yet, so there is nothing "
                "to send to the store. Check app_build_status first — the "
                "store only lists apps that really built." % repo)
    if not _ask("Add '%s' to the Bear Den Store, free, with its APK "
                "download link?" % app_name):
        return "Okay, I did not send anything to the store."
    meta = _read_meta(last.get("folder", "")) or {}
    category = "App"
    bp = recraft.load_last_blueprint() or {}
    if any(str(f.get("name", "")).startswith("Games")
           for f in bp.get("features", [])):
        category = "Game"
    entry = store_entry(app_name, repo, apk_url,
                        description=meta.get("description", ""),
                        category=category)
    try:
        current = client.read_file(STORE_REPO, STORE_CATALOG_PATH, ref="main")
        catalog = json.loads(current.get("text", "{}"))
        updated = upsert_catalog(catalog, entry)
        client.commit_file(STORE_REPO, "main", STORE_CATALOG_PATH,
                           json.dumps(updated, indent=2) + "\n",
                           "Add %s to the Bear Den Store (from Jarvis)"
                           % app_name,
                           sha=current.get("sha", ""))
    except github_connect.GitHubError as exc:
        return "Sending to the store failed: %s" % exc
    except ValueError:
        return ("The store catalog on GitHub is not readable right now, so "
                "I did not change it.")
    return ("Done — '%s' is in the Bear Den Store now, free, with its APK "
            "download link. The store app reads its list live from GitHub, "
            "so it shows up next time the store loads the list — the store "
            "app itself does not need rebuilding." % app_name)


TOOLS = {
    "build_app": build_app,
    "publish_app_build": publish_app_build,
    "app_build_status": app_build_status,
    "send_to_bear_den_store": send_to_bear_den_store,
}
