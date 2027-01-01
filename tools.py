"""Tools Jarvis can use: create projects, write code, make games/art/levels, run commands, push to GitHub.

Everything stays inside config.WORKSPACE. Nothing here needs a paid API.
"""
import json
import random
import re
import shlex
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from config import BASE_DIR, BUILDS_DIR, REQUIRE_COMMAND_APPROVAL, WORKSPACE

WORKSPACE.mkdir(parents=True, exist_ok=True)

# Set by main.py so tools can ask you yes/no (by voice or keyboard).
confirm_callback = None


def _slug(name):
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip()).strip("-").lower()
    if not slug:
        raise ValueError("Project name is empty after cleaning.")
    return slug


def _project_dir(project):
    path = (WORKSPACE / _slug(project)).resolve()
    if WORKSPACE not in path.parents and path != WORKSPACE:
        raise ValueError("Project path escapes the workspace.")
    if not path.exists():
        raise FileNotFoundError(f"No project called '{project}'. Use list_projects to see them.")
    return path


def _safe_file(project, rel):
    base = _project_dir(project)
    target = (base / rel).resolve()
    if base not in target.parents:
        raise ValueError("File path must stay inside the project folder.")
    return target


def _ask(question):
    if confirm_callback is None:
        return False
    return bool(confirm_callback(question))


# ---------------------------------------------------------------- projects

def list_projects():
    """List all projects in the workspace."""
    names = sorted(p.name for p in WORKSPACE.iterdir() if p.is_dir() and (p / "project.json").exists())
    return "Projects: " + (", ".join(names) if names else "none yet.")


def new_project(name, kind="python", description=""):
    """Create a project. kind: blank, python, game, art, levels."""
    folder = WORKSPACE / _slug(name)
    if folder.exists():
        return f"A project called '{folder.name}' already exists."
    folder.mkdir(parents=True)
    meta = {"name": folder.name, "kind": kind, "description": description,
            "created": datetime.now().isoformat(timespec="seconds")}
    (folder / "project.json").write_text(json.dumps(meta, indent=2))
    (folder / "README.md").write_text(f"# {folder.name}\n\n{description}\n")
    if kind == "game":
        make_game(folder.name, title=folder.name)
    return f"Created project '{folder.name}' ({kind})."


def write_file(project, path, content):
    """Write a text/code file inside a project. Creates folders as needed."""
    target = _safe_file(project, path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Wrote {path} ({len(content)} characters)."


def read_file(project, path):
    """Read a text file from a project."""
    target = _safe_file(project, path)
    if not target.exists():
        return f"{path} does not exist."
    return target.read_text(encoding="utf-8", errors="replace")[:6000]


def list_files(project):
    """List files in a project."""
    base = _project_dir(project)
    files = [str(p.relative_to(base)) for p in base.rglob("*") if p.is_file() and ".git" not in p.parts]
    return "\n".join(sorted(files)) or "No files yet."


# ---------------------------------------------------------------- commands

def run_command(project, command):
    """Run a shell command inside a project (asks you to approve first)."""
    base = _project_dir(project)
    if REQUIRE_COMMAND_APPROVAL and not _ask(f"Run this in {base.name}: {command}?"):
        return "You declined, so I did not run it."
    result = subprocess.run(shlex.split(command), cwd=base, capture_output=True,
                            text=True, timeout=120)
    out = (result.stdout + result.stderr).strip()
    return f"Exit code {result.returncode}\n{out[-3000:]}"


def git_commit(project, message):
    """Initialise git if needed and commit all changes in a project."""
    base = _project_dir(project)
    if not shutil.which("git"):
        return "Git is not installed. Install it from https://git-scm.com"
    if not (base / ".git").exists():
        subprocess.run(["git", "init", "-b", "main"], cwd=base, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=base, check=True, capture_output=True)
    commit = subprocess.run(["git", "-c", "user.name=Jarvis", "-c", "user.email=jarvis@localhost",
                             "commit", "-m", message], cwd=base, capture_output=True, text=True)
    return commit.stdout.strip() or commit.stderr.strip()


def github_push(project, private=True):
    """Create a GitHub repo for the project and push it. Uses the free GitHub CLI (gh)."""
    base = _project_dir(project)
    if not shutil.which("gh"):
        return "The GitHub CLI (gh) is not installed. Get it free at https://cli.github.com then run 'gh auth login'."
    git_commit(project, "Update from Jarvis")
    if not _ask(f"Create a {'private' if private else 'public'} GitHub repo named '{base.name}' and push?"):
        return "Okay, I did not push to GitHub."
    visibility = "--private" if private else "--public"
    result = subprocess.run(["gh", "repo", "create", base.name, visibility, "--source", str(base),
                             "--remote", "origin", "--push"], capture_output=True, text=True)
    return (result.stdout + result.stderr).strip()[-1500:]


def _gh_ok():
    if not shutil.which("gh"):
        return "The GitHub CLI (gh) is not installed. Get it free at https://cli.github.com then run 'gh auth login'."
    return ""


def github_list_repos(limit=30):
    """List the user's GitHub repositories. Needs the free GitHub CLI (gh), logged in."""
    problem = _gh_ok()
    if problem:
        return problem
    result = subprocess.run(["gh", "repo", "list", "--limit", str(min(100, max(1, int(limit)))),
                             "--json", "nameWithOwner,description,visibility,updatedAt"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        return (result.stderr or result.stdout).strip()[-800:] or "Could not list repositories."
    try:
        repos = json.loads(result.stdout or "[]")
    except ValueError:
        return "GitHub sent an answer I could not read."
    if not repos:
        return "No GitHub repositories found for this account."
    lines = [f"- {r.get('nameWithOwner')} ({r.get('visibility', 'unknown')}): {r.get('description') or 'no description'}" for r in repos]
    return "Your GitHub repositories:\n" + "\n".join(lines)


def github_repos_json(limit=60):
    """Your GitHub repositories as a list (for the phone app). Uses the free GitHub CLI on this PC."""
    problem = _gh_ok()
    if problem:
        return {"ok": False, "error": problem}
    result = subprocess.run(["gh", "repo", "list", "--limit", str(min(100, max(1, int(limit)))),
                             "--json", "nameWithOwner,description,visibility,updatedAt"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        return {"ok": False, "error": (result.stderr or result.stdout).strip()[-500:] or "Could not list repositories."}
    try:
        repos = json.loads(result.stdout or "[]")
    except ValueError:
        return {"ok": False, "error": "GitHub sent an answer I could not read."}
    return {"ok": True, "repos": repos}


def _gh_repo_dir(repo):
    """Find or clone owner/name into the workspace. Returns (folder, error). Uses git and gh only."""
    text = str(repo or "").strip().rstrip("/")
    if text.startswith("https://github.com/"):
        text = text[len("https://github.com/"):]
    elif text.startswith("git@github.com:"):
        text = text[len("git@github.com:"):]
    if text.endswith(".git"):
        text = text[:-4]
    parts = text.split("/")
    if len(parts) != 2 or not all(parts):
        return None, "Give the repository as owner/name, for example solo23cute/jarvis."
    dest_name = _slug(parts[1])
    dest = (WORKSPACE / dest_name).resolve()
    if WORKSPACE not in dest.parents:
        return None, "That folder name is not allowed."
    if (dest / ".git").exists():
        if shutil.which("git"):
            subprocess.run(["git", "pull", "--ff-only"], cwd=dest, capture_output=True, text=True, timeout=120)
        return dest, ""
    if not shutil.which("gh") and not shutil.which("git"):
        return None, "Git and the GitHub CLI are not installed on this PC. Install git from https://git-scm.com and gh from https://cli.github.com."
    if dest.exists() and any(dest.iterdir()):
        dest = (WORKSPACE / (dest_name + "-repo")).resolve()
        if WORKSPACE not in dest.parents:
            return None, "That folder name is not allowed."
        if dest.exists() and any(dest.iterdir()) and not (dest / ".git").exists():
            return None, f"A folder called '{dest_name}' exists and is not a GitHub repo."
    if shutil.which("gh"):
        result = subprocess.run(["gh", "repo", "clone", text, str(dest)], capture_output=True, text=True)
    else:
        result = subprocess.run(["git", "clone", f"https://github.com/{text}.git", str(dest)], capture_output=True, text=True)
    if result.returncode != 0:
        return None, (result.stderr or result.stdout).strip()[-500:] or "Clone failed."
    return dest, ""


def _repo_relative(base, path):
    clean = str(path or "").replace("\\", "/").strip().lstrip("/")
    if not clean:
        raise ValueError("Give a file name, for example index.html.")
    target = (base / clean).resolve()
    if base.resolve() not in target.parents:
        raise ValueError("That file path is not allowed.")
    if ".git" in target.relative_to(base.resolve()).parts:
        raise ValueError("That file path is not allowed.")
    return clean, target


def github_files(repo):
    """Files in one of your GitHub repos. Clones it on this PC the first time. No key or API key in the phone app."""
    base, err = _gh_repo_dir(repo)
    if err:
        return {"ok": False, "error": err}
    if not shutil.which("git"):
        return {"ok": False, "error": "Git is not installed on this PC. Install it from https://git-scm.com"}
    ls = subprocess.run(["git", "ls-files"], cwd=base, capture_output=True, text=True)
    files = [line for line in ls.stdout.splitlines() if line.strip()][:400]
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=base, capture_output=True, text=True).stdout.strip() or "main"
    full = subprocess.run(["git", "remote", "get-url", "origin"], cwd=base, capture_output=True, text=True).stdout.strip()
    full = full.replace("https://github.com/", "").replace(".git", "").strip("/")
    if not full:
        full = str(repo).strip().strip("/")
    return {"ok": True, "full": full, "branch": branch, "files": files}


def github_read(repo, path):
    """Read one text file from one of your GitHub repos on this PC."""
    base, err = _gh_repo_dir(repo)
    if err:
        return {"ok": False, "error": err}
    try:
        clean, target = _repo_relative(base, path)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    if not target.exists() or not target.is_file():
        return {"ok": False, "error": f"File {clean} is not in this repo."}
    if target.stat().st_size > 400000:
        return {"ok": False, "error": f"{clean} is too big to edit here."}
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
    full = str(repo).strip().strip("/")
    return {"ok": True, "full": full, "path": clean, "text": text}


def github_write(repo, path, text, message="Update from Jarvis"):
    """Save a file in one of your GitHub repos, commit it and push it from this PC (git only)."""
    base, err = _gh_repo_dir(repo)
    if err:
        return {"ok": False, "error": err}
    try:
        clean, target = _repo_relative(base, path)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(str(text or ""), encoding="utf-8")
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
    if not shutil.which("git"):
        return {"ok": False, "error": "Git is not installed on this PC. Install it from https://git-scm.com"}
    subprocess.run(["git", "add", "--", clean], cwd=base, capture_output=True, text=True)
    note = str(message or "Update from Jarvis")[:200]
    subprocess.run(["git", "-c", "user.name=Jarvis", "-c", "user.email=jarvis@localhost", "commit", "-m", note], cwd=base, capture_output=True, text=True)
    push = subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=base, capture_output=True, text=True)
    if push.returncode != 0:
        return {"ok": False, "error": (push.stderr or push.stdout).strip()[-500:] or "Push failed. Check that git can push to GitHub on this PC (gh auth login)."}
    full = str(repo).strip().strip("/")
    remote = subprocess.run(["git", "remote", "get-url", "origin"], cwd=base, capture_output=True, text=True).stdout.strip()
    parsed = remote.replace("https://github.com/", "").replace(".git", "").strip("/")
    if parsed and "/" in parsed:
        full = parsed
    return {"ok": True, "full": full, "path": clean, "url": f"https://github.com/{full}/blob/{subprocess.run(['git', 'branch', '--show-current'], cwd=base, capture_output=True, text=True).stdout.strip() or 'main'}/{clean}"}


def github_create_repo(name, private=False):
    """Make a new GitHub repo for your account from this PC with the free GitHub CLI."""
    problem = _gh_ok()
    if problem:
        return {"ok": False, "error": problem}
    slug = _slug(name)
    vis = "--private" if private else "--public"
    subprocess.run(["gh", "repo", "create", slug, vis, "--add-readme", "--description", "Made with Jarvis"], capture_output=True, text=True)
    listing = github_repos_json(100)
    if not listing.get("ok"):
        return {"ok": False, "error": listing.get("error", "Could not create the repo.")}
    full = ""
    for r in listing.get("repos", []):
        if str(r.get("nameWithOwner", "")).lower().endswith("/" + slug):
            full = r.get("nameWithOwner")
            break
    if not full:
        return {"ok": False, "error": ("Could not create the repo. " + str(listing.get("error", ""))).strip()}
    return {"ok": True, "full": full, "url": f"https://github.com/{full}"}


def github_clone(repo, name=""):
    """Download (clone) one of your GitHub repositories into the Jarvis workspace so you can work on it. repo: 'owner/name' or a github.com URL."""
    repo = str(repo).strip().rstrip("/")
    if repo.startswith("https://github.com/"):
        repo = repo[len("https://github.com/"):]
    elif repo.startswith("git@github.com:"):
        repo = repo[len("git@github.com:"):]
    if repo.endswith(".git"):
        repo = repo[:-4]
    parts = repo.split("/")
    if len(parts) != 2 or not all(parts):
        return "Give the repository as owner/name, for example solo23cute/jarvis."
    dest_name = _slug(name or parts[1])
    dest = (WORKSPACE / dest_name).resolve()
    if WORKSPACE not in dest.parents:
        return "That folder name is not allowed."
    if (dest / ".git").exists():
        return f"'{dest_name}' is already in your workspace. Use github_pull to get the newest code."
    if dest.exists() and any(dest.iterdir()):
        return f"A folder called '{dest_name}' already exists and is not a Git repository."
    url = f"https://github.com/{repo}.git"
    if shutil.which("gh"):
        result = subprocess.run(["gh", "repo", "clone", repo, str(dest)], capture_output=True, text=True)
    elif shutil.which("git"):
        result = subprocess.run(["git", "clone", url, str(dest)], capture_output=True, text=True)
    else:
        return "Git is not installed. Install it from https://git-scm.com"
    if result.returncode != 0:
        return (result.stderr or result.stdout).strip()[-800:] or "Clone failed."
    if not (dest / "project.json").exists():
        (dest / "project.json").write_text(json.dumps({"name": dest_name, "kind": "repo", "description": f"Cloned from {repo}"}), encoding="utf-8")
    files = [p.relative_to(dest) for p in sorted(dest.rglob("*")) if p.is_file() and ".git" not in p.relative_to(dest).parts][:40]
    return f"Cloned {repo} into {dest_name}. Read files with read_file, edit with write_file, commit with git_commit and push with git_push. Files: " + ", ".join(str(f) for f in files)


def github_pull(project):
    """Get the newest code for a project from GitHub (git pull)."""
    base = _project_dir(project)
    if not shutil.which("git"):
        return "Git is not installed."
    result = subprocess.run(["git", "pull", "--ff-only"], cwd=base, capture_output=True, text=True)
    if result.returncode != 0:
        return (result.stderr or result.stdout).strip()[-800:] or "Pull failed."
    return (result.stdout or "Already up to date.").strip()[-800:]


def github_publish(project, private=True, description=""):
    """Publish a project to GitHub from the phone or PC: commit, push, and create the repo if it does not exist yet. No approval dialog, so it works from the phone."""
    base = _project_dir(project)
    problem = _gh_ok()
    if not (base / ".git").exists():
        if problem:
            return problem
        git_commit(project, "Initial commit from Jarvis")
        visibility = "--private" if private else "--public"
        args = ["gh", "repo", "create", base.name, visibility, "--source", str(base), "--remote", "origin", "--push"]
        if description:
            args += ["--description", str(description)[:300]]
        result = subprocess.run(args, cwd=base, capture_output=True, text=True)
        if result.returncode != 0:
            return ((result.stderr or result.stdout).strip()[-800:] or "Could not create the GitHub repo.")
        return f"Published {base.name} to GitHub as a {'private' if private else 'public'} repo. " + (result.stdout or "").strip()[-300:]
    commit = git_commit(project, "Update from Jarvis")
    if not shutil.which("git"):
        return "Git is not installed."
    has_origin = subprocess.run(["git", "remote"], cwd=base, capture_output=True, text=True).stdout.find("origin") >= 0
    if not has_origin:
        if problem:
            return problem
        visibility = "--private" if private else "--public"
        args = ["gh", "repo", "create", base.name, visibility, "--source", str(base), "--remote", "origin", "--push"]
        if description:
            args += ["--description", str(description)[:300]]
        result = subprocess.run(args, cwd=base, capture_output=True, text=True)
        if result.returncode != 0:
            return ((result.stderr or result.stdout).strip()[-800:] or "Could not create the GitHub repo.")
        return f"Published {base.name} to GitHub. " + (result.stdout or "").strip()[-300:]
    result = subprocess.run(["git", "push", "-u", "origin", "HEAD"], cwd=base, capture_output=True, text=True)
    if result.returncode != 0:
        return ((result.stderr or result.stdout).strip()[-800:] or "Push failed.") + f"\nCommit: {commit[-300:]}"
    return f"Published the latest {base.name} to GitHub. " + (result.stderr or result.stdout).strip()[-300:]


def git_push(project, message="Update from Jarvis"):
    """Commit all changes in a project and push them to its GitHub repository. The repo must already exist (use github_clone or github_push first)."""
    base = _project_dir(project)
    if not shutil.which("git"):
        return "Git is not installed."
    if not (base / ".git").exists():
        return f"'{base.name}' is not a Git repository. Use github_push to create one."
    import subprocess as _sp
    commit = git_commit(project, message)
    if "nothing to commit" in commit.lower() or "working tree clean" in commit.lower():
        pass
    result = _sp.run(["git", "push"], cwd=base, capture_output=True, text=True)
    if result.returncode != 0:
        return ((result.stderr or result.stdout).strip()[-800:] or "Push failed.") + f"\nCommit: {commit[-300:]}"
    return f"Committed and pushed {base.name}. " + (result.stderr or result.stdout).strip()[-400:]


# ---------------------------------------------------------------- creative tools

GAME_TEMPLATE = '''"""{title}: a starter game made by Jarvis. Needs: pip install pygame"""
import pygame

WIDTH, HEIGHT = 800, 600
FPS = 60

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("{title}")
clock = pygame.time.Clock()

player = pygame.Rect(WIDTH // 2, HEIGHT // 2, 40, 40)
SPEED = 5

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT] or keys[pygame.K_a]:
        player.x -= SPEED
    if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
        player.x += SPEED
    if keys[pygame.K_UP] or keys[pygame.K_w]:
        player.y -= SPEED
    if keys[pygame.K_DOWN] or keys[pygame.K_s]:
        player.y += SPEED
    player.clamp_ip(screen.get_rect())

    screen.fill((20, 24, 36))
    pygame.draw.rect(screen, (255, 200, 60), player)
    pygame.display.flip()
    clock.tick(FPS)

pygame.quit()
'''


def make_game(project, title=""):
    """Write a playable pygame starter (player movement window) into a project."""
    base = _project_dir(project)
    (base / "main.py").write_text(GAME_TEMPLATE.format(title=title or base.name), encoding="utf-8")
    (base / "requirements.txt").write_text("pygame\n")
    return "Wrote main.py (pygame starter) and requirements.txt. Run: pip install -r requirements.txt && python main.py"


def make_level(project, name="level1", width=24, height=16, seed=None):
    """Generate a procedural tile-map level as JSON plus an ASCII preview."""
    base = _project_dir(project)
    rng = random.Random(seed)
    grid = [["#" if x in (0, width - 1) or y in (0, height - 1) else "." for x in range(width)]
            for y in range(height)]
    for _ in range(width * height // 12):  # scatter platforms and walls
        x, y = rng.randint(2, width - 3), rng.randint(2, height - 3)
        for dx in range(rng.randint(2, 5)):
            if x + dx < width - 1:
                grid[y][x + dx] = "#"
    grid[height - 2][1] = "S"  # start
    grid[height - 2][width - 2] = "E"  # exit
    for _ in range(4):
        x, y = rng.randint(2, width - 3), rng.randint(2, height - 3)
        if grid[y][x] == ".":
            grid[y][x] = "C"  # coins
    preview = "\n".join("".join(row) for row in grid)
    data = {"name": name, "width": width, "height": height, "legend": {
        "#": "solid", "S": "start", "E": "exit", "C": "coin", ".": "empty"},
        "tiles": ["".join(row) for row in grid]}
    (base / "levels").mkdir(exist_ok=True)
    (base / "levels" / f"{name}.json").write_text(json.dumps(data, indent=2))
    return f"Saved levels/{name}.json\n{preview}"


def make_art(project, name="art", width=32, height=32, seed=None):
    """Generate a procedural pixel-art style PNG (needs Pillow, which is free)."""
    try:
        from PIL import Image
    except ImportError:
        return "Pillow is not installed. Run: pip install pillow"
    base = _project_dir(project)
    rng = random.Random(seed)
    palette = [tuple(rng.randint(40, 255) for _ in range(3)) for _ in range(5)]
    img = Image.new("RGB", (width, height))
    px = img.load()
    for y in range(height):
        for x in range(width // 2 + width % 2):
            color = rng.choice(palette) if rng.random() > 0.35 else (20, 20, 30)
            px[x, y] = color
            px[width - 1 - x, y] = color  # mirror for a symmetric sprite
    (base / "art").mkdir(exist_ok=True)
    out = base / "art" / f"{name}.png"
    img.resize((width * 8, height * 8), Image.NEAREST).save(out)
    return f"Saved art/{name}.png ({width}x{height} pixels, scaled up 8x)."


def combine_projects(names, new_name):
    """Merge several projects into one new app folder. Each project goes into its own subfolder."""
    target = WORKSPACE / _slug(new_name)
    if target.exists():
        return f"A project called '{target.name}' already exists."
    target.mkdir(parents=True)
    modules = []
    for project in names:
        source = _project_dir(project)
        dest = target / "modules" / source.name
        shutil.copytree(source, dest, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        modules.append(source.name)
    launcher = ["\"\"\"Combined app built by Jarvis from: " + ", ".join(modules) + "\"\"\"",
                "import importlib.util", "from pathlib import Path", "",
                "MODULES = " + repr(modules), "",
                "def run_module(name):",
                "    main = Path(__file__).parent / 'modules' / name / 'main.py'",
                "    if not main.exists():",
                "        print(f'{name} has no main.py yet.')",
                "        return",
                "    spec = importlib.util.spec_from_file_location(name, main)",
                "    module = importlib.util.module_from_spec(spec)",
                "    spec.loader.exec_module(module)",
                "",
                "if __name__ == '__main__':",
                "    for i, name in enumerate(MODULES, 1):",
                "        print(f'{i}. {name}')",
                "    choice = int(input('Pick one: ')) - 1",
                "    run_module(MODULES[choice])"]
    (target / "app.py").write_text("\n".join(launcher) + "\n", encoding="utf-8")
    (target / "project.json").write_text(json.dumps(
        {"name": target.name, "kind": "app", "modules": modules}, indent=2))
    (target / "README.md").write_text(f"# {target.name}\n\nCombined from: {', '.join(modules)}\n"
                                      "Run with: python app.py\n")
    return f"Combined {len(modules)} projects into '{target.name}'. Run app.py to launch the picker."


# ---------------------------------------------------------------- design and streaming

SOCIAL_SIZES = {
    "youtube_thumbnail": (1280, 720),
    "instagram_square": (1080, 1080),
    "instagram_story": (1080, 1920),
    "tiktok_vertical": (1080, 1920),
    "twitch_offline_banner": (1920, 1080),
    "x_header": (1500, 500),
}

OVERLAY_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{title} overlay</title>
<style>
  html, body {{ margin: 0; background: transparent; width: 1920px; height: 1080px; overflow: hidden;
    font-family: system-ui, sans-serif; color: #fff; }}
  .live {{ position: absolute; top: 40px; left: 40px; background: #e11d48; padding: 10px 22px;
    border-radius: 10px; font-weight: 700; font-size: 34px; }}
  .timer {{ position: absolute; top: 40px; left: 190px; background: rgba(0,0,0,.6); padding: 10px 22px;
    border-radius: 10px; font-size: 34px; }}
  .lower {{ position: absolute; left: 40px; bottom: 40px; background: rgba(10,14,24,.85); padding: 18px 30px;
    border-left: 8px solid #3b82f6; border-radius: 8px; font-size: 44px; font-weight: 600; }}
</style></head><body>
<div class="live">LIVE</div><div class="timer" id="timer">00:00:00</div>
<div class="lower">{title}</div>
<script>
  const start = Date.now();
  const p = n => String(n).padStart(2, '0');
  setInterval(() => {{
    const s = Math.floor((Date.now() - start) / 1000);
    document.getElementById('timer').textContent = p(Math.floor(s / 3600)) + ':' + p(Math.floor(s / 60) % 60) + ':' + p(s % 60);
  }}, 1000);
</script></body></html>
"""


def _font(size):
    from PIL import ImageFont
    for name in ("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # very old Pillow
        return ImageFont.load_default()


def _gradient(draw, w, h, c1, c2):
    for y in range(h):
        t = y / max(h - 1, 1)
        draw.line([(0, y), (w, y)], fill=tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3)))


def make_social_graphic(project, name, text, platform="youtube_thumbnail", seed=None):
    """Design a social graphic: bold centred text on a gradient. platform: youtube_thumbnail, instagram_square, instagram_story, tiktok_vertical, twitch_offline_banner, x_header."""
    from PIL import Image, ImageDraw
    if platform not in SOCIAL_SIZES:
        return "Platform options: " + ", ".join(SOCIAL_SIZES)
    base = _project_dir(project)
    w, h = SOCIAL_SIZES[platform]
    rng = random.Random(seed)
    c1 = tuple(rng.randint(20, 160) for _ in range(3))
    c2 = tuple(rng.randint(60, 230) for _ in range(3))
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    _gradient(draw, w, h, c1, c2)
    size = max(28, h // 7)
    font = _font(size)
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=font) <= w * 0.85:
            line = trial
        else:
            lines.append(line)
            line = word
    lines.append(line)
    spacing = int(size * 1.15)
    y = (h - spacing * len(lines)) // 2
    for ln in lines:
        tw = draw.textlength(ln, font=font)
        draw.text(((w - tw) / 2, y), ln, font=font, fill=(255, 255, 255),
                  stroke_width=max(2, h // 200), stroke_fill=(0, 0, 0))
        y += spacing
    out_dir = base / "graphics"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{_slug(name)}-{platform}.png"
    img.save(out)
    return f"Saved graphics/{out.name} ({w}x{h})."


def make_logo(project, name, initials, seed=None):
    """Design a simple circular monogram logo (PNG) from one to three initials."""
    from PIL import Image, ImageDraw
    base = _project_dir(project)
    rng = random.Random(seed)
    accent = tuple(rng.randint(60, 255) for _ in range(3))
    size = 1024
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((32, 32, size - 32, size - 32), fill=(16, 20, 32, 255), outline=accent + (255,), width=36)
    draw.text((size / 2, size / 2), initials[:3].upper(), font=_font(360),
              fill=accent + (255,), anchor="mm")
    (base / "graphics").mkdir(exist_ok=True)
    out = base / "graphics" / f"{_slug(name)}-logo.png"
    img.save(out)
    return f"Saved graphics/{out.name}."


def make_palette(project, base_hex, name="palette"):
    """Build a colour palette (complementary, analogous, triadic, dark, light) from a base hex colour."""
    import colorsys
    base = _project_dir(project)
    digits = base_hex.lstrip("#")
    if len(digits) != 6:
        return "Give a 6-digit hex colour like #3a86ff."
    r, g, b = (int(digits[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hue, light, sat = colorsys.rgb_to_hls(r, g, b)

    def hx(hue_shift, lightness=light, saturation=sat):
        rr, gg, bb = colorsys.hls_to_rgb(hue_shift % 1, lightness, saturation)
        return "#%02x%02x%02x" % (round(rr * 255), round(gg * 255), round(bb * 255))

    palette = {
        "base": "#" + digits.lower(),
        "complementary": hx(hue + 0.5),
        "analogous": [hx(hue - 0.08), hx(hue + 0.08)],
        "triadic": [hx(hue + 1 / 3), hx(hue + 2 / 3)],
        "dark_background": hx(hue, 0.10, sat),
        "light_text": hx(hue, 0.95, sat * 0.5),
    }
    (base / "design").mkdir(exist_ok=True)
    out = base / "design" / f"{_slug(name)}.json"
    out.write_text(json.dumps(palette, indent=2))
    return f"Saved design/{out.name}: " + json.dumps(palette)


def make_stream_overlay(project, name="overlay", title="Live now"):
    """Write a 1920x1080 stream overlay (LIVE badge, timer, lower-third). Add it in OBS as a Browser Source."""
    import html as html_lib
    base = _project_dir(project)
    (base / "overlays").mkdir(exist_ok=True)
    out = base / "overlays" / f"{_slug(name)}.html"
    out.write_text(OVERLAY_HTML.format(title=html_lib.escape(title)), encoding="utf-8")
    return (f"Saved overlays/{out.name}. In OBS: add a Browser Source, tick 'Local file', "
            "pick this file, and set width 1920, height 1080.")


def read_knowledge(topic):
    """Read Jarvis's built-in guide on a topic. Topics: streaming, design."""
    folder = BASE_DIR / "knowledge"
    path = folder / f"{_slug(topic)}.md"
    if not path.exists():
        return "No guide for that. Topics: " + ", ".join(p.stem for p in sorted(folder.glob("*.md")))
    return path.read_text(encoding="utf-8")[:6000]


# ---------------------------------------------------------------- level and game design

def _generate_level(width, height, style, rng):
    grid = [["#"] * width for _ in range(height)]
    rooms = []
    for _ in range(max(3, width * height // 80)):
        rw, rh = rng.randint(3, 6), rng.randint(3, 5)
        rx, ry = rng.randint(1, width - rw - 2), rng.randint(1, height - rh - 2)
        rooms.append((rx, ry, rw, rh))
        for y in range(ry, ry + rh):
            for x in range(rx, rx + rw):
                grid[y][x] = "."
    centers = [(rx + rw // 2, ry + rh // 2) for rx, ry, rw, rh in rooms]
    for (x1, y1), (x2, y2) in zip(centers, centers[1:]):  # corridors join rooms in order
        for x in range(min(x1, x2), max(x1, x2) + 1):
            grid[y1][x] = "."
        for y in range(min(y1, y2), max(y1, y2) + 1):
            grid[y][x2] = "."
    for i, (rx, ry, rw, rh) in enumerate(rooms):  # style decoration
        if style == "topdown" and rw >= 5 and rng.random() < 0.5:
            grid[ry + 1][rx + 1] = "#"  # a pillar in the corner
        if style == "platformer" and 0 < i < len(rooms) - 1 and rw >= 4:
            for x in range(rx + 1, rx + 3):
                grid[ry + rh - 2][x] = "#"  # a ledge
    sx, sy = centers[0]
    ex, ey = centers[-1]
    grid[sy][sx] = "S"
    grid[ey][ex] = "E"
    free = [(x, y) for y in range(height) for x in range(width) if grid[y][x] == "."]
    for x, y in rng.sample(free, min(6, len(free))):
        grid[y][x] = "C"
    return ["".join(row) for row in grid], (sx, sy), (ex, ey)


def _reachable(tiles, start, goal):
    from collections import deque
    h, w = len(tiles), len(tiles[0])
    seen, queue = {start}, deque([start])
    while queue:
        x, y = queue.popleft()
        if (x, y) == goal:
            return True
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen and tiles[ny][nx] != "#":
                seen.add((nx, ny))
                queue.append((nx, ny))
    return False


def design_level(project, name="level1", style="topdown", width=24, height=16, seed=None):
    """Design a level that is checked to be playable. style: topdown or platformer. Size: width 12-60, height 10-40."""
    base = _project_dir(project)
    if style not in ("topdown", "platformer"):
        return "style must be topdown or platformer."
    if not (12 <= width <= 60 and 10 <= height <= 40):
        return "Keep width between 12 and 60 and height between 10 and 40."
    rng = random.Random(seed)
    for _ in range(30):
        tiles, start, goal = _generate_level(width, height, style, rng)
        if _reachable(tiles, start, goal):
            break
    else:
        return "Could not make a playable layout. Try a bigger size or a different seed."
    data = {"name": _slug(name), "style": style, "width": width, "height": height,
            "legend": {"#": "solid", "S": "start", "E": "exit", "C": "coin", ".": "empty"},
            "tiles": tiles}
    (base / "levels").mkdir(exist_ok=True)
    out = base / "levels" / f"{_slug(name)}.json"
    out.write_text(json.dumps(data, indent=2))
    return f"Saved levels/{out.name}. Start can reach the exit.\n" + "\n".join(tiles)


WEB_GAME = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<title>__TITLE__</title>
<style>
html,body{margin:0;height:100%;background:#0b0f19;color:#e8eef9;font-family:system-ui,sans-serif;overflow:hidden;touch-action:none;user-select:none}
#hud{position:fixed;top:8px;left:12px;right:12px;display:flex;justify-content:space-between;font-size:16px;z-index:2}
canvas{display:block;width:100vw;height:100vh}
#pad{position:fixed;bottom:14px;left:0;right:0;display:flex;justify-content:center;z-index:2}
#pad .group{display:grid;grid-template-columns:repeat(3,64px);grid-template-rows:repeat(3,64px);gap:6px}
button.k{background:rgba(255,255,255,.14);color:#fff;border:1px solid rgba(255,255,255,.3);border-radius:14px;font-size:22px}
#msg{position:fixed;inset:0;display:none;align-items:center;justify-content:center;flex-direction:column;background:rgba(0,0,0,.65);font-size:26px;z-index:3;gap:14px}
#msg button{font-size:20px;padding:12px 22px;border-radius:12px;border:0;background:#3b82f6;color:#fff}
</style></head><body>
<div id="hud"><span id="lvl"></span><span id="coins"></span></div>
<canvas id="c"></canvas>
<div id="pad"><div class="group">
  <span></span><button class="k" data-d="0,-1">&#9650;</button><span></span>
  <button class="k" data-d="-1,0">&#9664;</button><span></span><button class="k" data-d="1,0">&#9654;</button>
  <span></span><button class="k" data-d="0,1">&#9660;</button><span></span>
</div></div>
<div id="msg"><div id="msgText"></div><button id="next">Continue</button></div>
<script>
const LEVELS = __LEVELS__;
const dpr = window.devicePixelRatio || 1;
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');
let level = 0, grid = [], W = 0, H = 0, px = 0, py = 0, coins = 0, total = 0;

function load(i) {
  const L = LEVELS[i];
  grid = L.tiles.map(r => r.split(''));
  H = grid.length; W = grid[0].length; coins = 0; total = 0;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const c = grid[y][x];
    if (c === 'S') { px = x; py = y; }
    if (c === 'C') total++;
  }
  document.getElementById('lvl').textContent = 'Level ' + (i + 1) + ' / ' + LEVELS.length;
  updateHud(); draw();
}
function updateHud() { document.getElementById('coins').textContent = 'Coins ' + coins + ' / ' + total; }
function msgOpen() { return document.getElementById('msg').style.display === 'flex'; }
function move(dx, dy) {
  if (msgOpen()) return;
  const nx = px + dx, ny = py + dy;
  if (nx < 0 || ny < 0 || nx >= W || ny >= H) return;
  const c = grid[ny][nx];
  if (c === '#') return;
  px = nx; py = ny;
  if (c === 'C') { coins++; grid[ny][nx] = '.'; updateHud(); }
  if (c === 'E') finish();
  draw();
}
function finish() {
  const last = level === LEVELS.length - 1;
  document.getElementById('msgText').textContent = last ? 'You beat the game! Coins ' + coins + ' / ' + total : 'Level cleared!';
  document.getElementById('next').textContent = last ? 'Play again' : 'Next level';
  document.getElementById('msg').style.display = 'flex';
}
document.getElementById('next').onclick = () => {
  document.getElementById('msg').style.display = 'none';
  level = (level + 1) % LEVELS.length;
  load(level);
};
const KEYS = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0],
               w: [0, -1], s: [0, 1], a: [-1, 0], d: [1, 0] };
addEventListener('keydown', e => { const m = KEYS[e.key]; if (m) { e.preventDefault(); move(m[0], m[1]); } });
document.querySelectorAll('button.k').forEach(b => {
  const [dx, dy] = b.dataset.d.split(',').map(Number);
  let timer = null;
  const go = () => move(dx, dy);
  b.addEventListener('pointerdown', e => { e.preventDefault(); go(); timer = setInterval(go, 160); });
  ['pointerup', 'pointerleave', 'pointercancel'].forEach(ev =>
    b.addEventListener(ev, () => { clearInterval(timer); timer = null; }));
});
function draw() {
  const CW = canvas.width, CH = canvas.height;
  const top = 40 * dpr, bottom = 170 * dpr;
  const ts = Math.max(4, Math.floor(Math.min(CW / W, (CH - top - bottom) / H)));
  const ox = Math.floor((CW - ts * W) / 2), oy = top + Math.floor((CH - top - bottom - ts * H) / 2);
  ctx.fillStyle = '#0b0f19'; ctx.fillRect(0, 0, CW, CH);
  const colors = { '#': '#2a3650', '.': '#111827', S: '#22c55e', E: '#a855f7' };
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const c = grid[y][x];
    ctx.fillStyle = colors[c] || '#111827';
    ctx.fillRect(ox + x * ts + 1, oy + y * ts + 1, ts - 2, ts - 2);
    if (c === 'C') {
      ctx.fillStyle = '#fbbf24'; ctx.beginPath();
      ctx.arc(ox + x * ts + ts / 2, oy + y * ts + ts / 2, ts / 5, 0, Math.PI * 2); ctx.fill();
    }
  }
  ctx.fillStyle = '#3b82f6';
  ctx.fillRect(ox + px * ts + ts * 0.15, oy + py * ts + ts * 0.15, ts * 0.7, ts * 0.7);
}
function resize() { canvas.width = innerWidth * dpr; canvas.height = innerHeight * dpr; draw(); }
addEventListener('resize', resize);
resize();
load(0);
</script></body></html>
"""


def make_web_game(project, title="", genre="topdown"):
    """Build a phone/PC browser game (touch controls, works as an APK too). genre: topdown (uses levels), platformer, runner, shooter, openworld or 3d."""
    import html as html_lib
    import games
    base = _project_dir(project)
    genre = (genre or "topdown").strip().lower()
    if genre not in games.GENRES:
        return "genre must be one of: " + ", ".join(games.GENRES) + "."
    if genre != "topdown":
        page = games.make_page(genre, title or base.name)
        (base / "play").mkdir(exist_ok=True)
        (base / "play" / "index.html").write_text(page, encoding="utf-8")
        return (f"Built play/index.html: a {genre} game. Open it from My games in the Jarvis app "
                "(Play), or tap Install APK to put it on the phone.")
    levels_dir = base / "levels"
    files = sorted(levels_dir.glob("*.json")) if levels_dir.exists() else []
    if not files:
        return "No levels yet. Design one with design_level first, or pick another genre: " + ", ".join(g for g in games.GENRES if g != "topdown") + "."
    levels = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    payload = json.dumps([{"name": lv["name"], "tiles": lv["tiles"]} for lv in levels]).replace("</", "<\\/")
    page = WEB_GAME.replace("__TITLE__", html_lib.escape(title or base.name)).replace("__LEVELS__", payload)
    (base / "play").mkdir(exist_ok=True)
    (base / "play" / "index.html").write_text(page, encoding="utf-8")
    return (f"Built play/index.html with {len(levels)} level(s). Open the game from the Games list "
            "in the Jarvis app on your phone or PC.")


def export_build(project):
    """Zip a whole project into ~/jarvis_builds so you can copy it to your computer or phone."""
    base = _project_dir(project)
    out_dir = BUILDS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    archive = shutil.make_archive(str(out_dir / base.name), "zip", root_dir=WORKSPACE, base_dir=base.name)
    return f"Built {archive}"


def open_in_editor(project):
    """Open a project folder in VS Code, so you can see and edit the files Jarvis writes."""
    base = _project_dir(project)
    code = shutil.which("code")
    if not code:
        return ("VS Code's 'code' command was not found. In VS Code, press Ctrl+Shift+P, then choose "
                "'Shell Command: Install code command in PATH', and try again.")
    subprocess.Popen([code, str(base)])
    return f"Opened {base.name} in VS Code."


# ---------------------------------------------------------------- offline craft apps
def _craft_page(kind, title):
    """One small, complete HTML app page for the PC offline craft builder."""
    css = ("*{box-sizing:border-box}body{margin:0;min-height:100vh;font-family:system-ui,Arial,sans-serif;"
           "background:#0b0f19;color:#e8eef9;display:flex;flex-direction:column;align-items:center;"
           "justify-content:center;padding:18px}main{width:100%;max-width:420px;background:#121a2b;"
           "border:1px solid #24304a;border-radius:18px;padding:18px}h1{font-size:20px;margin:0 0 12px}"
           "button{cursor:pointer;border:0;border-radius:10px;padding:10px 12px;font-size:15px;"
           "background:#6366f1;color:#fff;font-weight:600}input{width:100%;padding:10px;border-radius:10px;"
           "border:1px solid #2d3a55;background:#0b0f19;color:#e8eef9;font-size:15px}.row{display:flex;"
           "gap:8px;margin:8px 0}.row input{flex:1}.list div{display:flex;justify-content:space-between;"
           "align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid #24304a}.list button{background:#334155;"
           "padding:6px 9px;font-size:13px}.keys{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}"
           ".keys button{background:#1e293b;font-size:18px;padding:14px 0}.keys .op{background:#6366f1}"
           ".keys .eq{background:#22c55e}#disp{text-align:right;font-size:28px;padding:12px;background:#0b0f19;"
           "border-radius:10px;margin-bottom:10px;overflow:hidden}#big{font-size:46px;text-align:center;"
           "font-variant-numeric:tabular-nums;margin:8px 0}p{line-height:1.5;color:#cbd5e1}")
    store = ('<script>var K="jarvis_craft_list";function load(){try{return JSON.parse(localStorage.getItem(K)||"[]")}'
             'catch(e){return[]}}function save(x){try{localStorage.setItem(K,JSON.stringify(x))}catch(e){}}</script>')
    if kind == "calculator":
        keys = [("C", "C", "op"), ("(", "("), (")", ")"), ("÷", "/", "op"),
                ("7", "7"), ("8", "8"), ("9", "9"), ("×", "*", "op"),
                ("4", "4"), ("5", "5"), ("6", "6"), ("−", "-", "op"),
                ("1", "1"), ("2", "2"), ("3", "3"), ("+", "+", "op"),
                ("0", "0"), (".", "."), ("⌫", "del", "op"), ("=", "=", "eq")]
        buttons = "".join('<button class="%s" data-v="%s">%s</button>' % (k[2] if len(k) > 2 else "", k[1], k[0]) for k in keys)
        body = ('<h1>' + title + '</h1><div id="disp">0</div><div class="keys">' + buttons + '</div>'
                '<script>var d=document.getElementById("disp"),e="";function show(){d.textContent=e||"0"}'
                'function press(v){if(v==="C"){e=""}else if(v==="del"){e=e.slice(0,-1)}'
                'else if(v==="="){try{if(!/^[0-9+\\-*/(). ]+$/.test(e))throw 0;'
                'var r=Function("return ("+e+")")();if(r===undefined||!isFinite(r))throw 0;'
                'e=String(Math.round(r*1e10)/1e10)}catch(x){e="Error"}}'
                'else{if(e==="Error")e="";e+=v}show()}'
                'document.querySelectorAll("[data-v]").forEach(function(b){b.onclick=function(){press(b.dataset.v)}});'
                'show();</script>')
    elif kind == "notes":
        body = ('<h1>' + title + '</h1><div class="row"><input id="n" placeholder="Write a note...">'
                '<button id="s">Add</button></div><div id="list" class="list"></div>' + store +
                '<script>var n=document.getElementById("n"),l=document.getElementById("list");'
                'function draw(){l.innerHTML="";load().forEach(function(t,i){var r=document.createElement("div");'
                'var s=document.createElement("span");s.textContent=t;var b=document.createElement("button");'
                'b.textContent="X";b.onclick=function(){var a=load();a.splice(i,1);save(a);draw()};'
                'r.appendChild(s);r.appendChild(b);l.appendChild(r)})}'
                'document.getElementById("s").onclick=function(){var v=n.value.trim();if(!v)return;'
                'var a=load();a.unshift(v);save(a.slice(0,100));n.value="";draw()};draw();</script>')
    elif kind == "todo":
        body = ('<h1>' + title + '</h1><div class="row"><input id="t" placeholder="Add a task...">'
                '<button id="a">Add</button></div><div id="list" class="list"></div>' + store +
                '<script>var l=document.getElementById("list");function draw(){l.innerHTML="";'
                'load().forEach(function(it,i){var r=document.createElement("div");var b=document.createElement("button");'
                'b.textContent=it.done?"Done":"Open";b.onclick=function(){var x=load();x[i].done=!x[i].done;save(x);draw()};'
                'var s=document.createElement("span");s.textContent=it.t;'
                's.style.textDecoration=it.done?"line-through":"none";'
                'var d=document.createElement("button");d.textContent="X";'
                'd.onclick=function(){var x=load();x.splice(i,1);save(x);draw()};'
                'r.appendChild(b);r.appendChild(s);r.appendChild(d);l.appendChild(r)})}'
                'document.getElementById("a").onclick=function(){var v=document.getElementById("t").value.trim();'
                'if(!v)return;var x=load();x.push({t:v,done:false});save(x);'
                'document.getElementById("t").value="";draw()};draw();</script>')
    elif kind == "stopwatch":
        body = ('<h1>' + title + '</h1><div id="big">00:00.0</div><div class="row">'
                '<button id="go">Start</button><button id="rs" class="op">Reset</button></div>'
                '<script>var t0=0,acc=0,timer=null,el=document.getElementById("big");'
                'function fmt(ms){var m=Math.floor(ms/60000),s=Math.floor(ms/1000)%60,d=Math.floor(ms/100)%10;'
                'return (m<10?"0":"")+m+":"+(s<10?"0":"")+s+"."+d}'
                'function draw(){el.textContent=fmt(acc+(timer?Date.now()-t0:0))}'
                'document.getElementById("go").onclick=function(){if(timer){acc+=Date.now()-t0;clearInterval(timer);timer=null;'
                'this.textContent="Start"}else{t0=Date.now();timer=setInterval(draw,100);this.textContent="Stop"}draw()};'
                'document.getElementById("rs").onclick=function(){clearInterval(timer);timer=null;acc=0;'
                'document.getElementById("go").textContent="Start";draw()};draw();</script>')
    elif kind == "quiz":
        body = ('<h1>' + title + '</h1><p id="q">Question</p><div class="row"><input id="ans" inputmode="numeric" '
                'placeholder="Your answer"><button id="go">Check</button></div><p id="msg"></p>'
                '<script>var a,b,score=0,left=5;function next(){a=1+Math.floor(Math.random()*9);'
                'b=1+Math.floor(Math.random()*9);document.getElementById("q").textContent='
                '"What is "+a+" x "+b+" ? ("+left+" left)";document.getElementById("ans").value=""}'
                'document.getElementById("go").onclick=function(){var v=Number(document.getElementById("ans").value);'
                'var m=document.getElementById("msg");if(v===a*b){score++;m.textContent="Correct. Score: "+score}'
                'else m.textContent="Not quite. The answer is "+(a*b)+". Score: "+score;left--;'
                'if(left>0){next()}else{document.getElementById("q").textContent="Quiz done. Final score: "+score+" of 5";'
                'this.disabled=true}};next();</script>')
    else:
        body = ('<h1>' + title + '</h1><p>Welcome to ' + title + '. This simple page was built by Jarvis on your PC '
                'with no internet.</p><p>You can edit this page in the project folder: play/index.html.</p>'
                '<div class="row"><button onclick="alert(\'Thanks for visiting ' + title.replace("'", "") + '!\')">Contact us</button></div>')
    page = ('<!DOCTYPE html>\n<html><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>' + title + '</title><style>' + css + '</style></head><body><main>' + body + '</main></body></html>\n')
    return page


def craft_app(idea, name=""):
    """Build a small offline HTML app on this PC: calculator, notes, to-do list, stopwatch, quiz or a simple web page. Example: craft_app('calculator')."""
    import html as html_lib
    idea = str(idea or "").strip()
    low = idea.lower()
    if "calculator" in low or re.search(r"\bcalc\b", low):
        kind, label = "calculator", "Calculator"
    elif "stopwatch" in low or "timer" in low:
        kind, label = "stopwatch", "Stopwatch"
    elif "quiz" in low:
        kind, label = "quiz", "Quiz"
    elif "to-do" in low or "todo" in low or "task list" in low:
        kind, label = "todo", "To-Do List"
    elif "note" in low:
        kind, label = "notes", "Notes"
    elif re.search(r"\b(website|web page|webpage|landing page|site|page)\b", low):
        kind, label = "page", "Web Page"
        match = re.search(r"\bfor\s+(.+)$", idea, re.I)
        if match:
            label = match.group(1).strip(" .!?").title()[:40] or label
    else:
        return ("I can build these small apps offline on the PC: calculator, notes, to-do list, stopwatch, quiz "
                "or a simple web page. Ask for one of those, or connect the internet for bigger apps.")
    title = str(name).strip() or label
    slug = _slug(title)
    base = WORKSPACE / slug
    counter = 1
    while base.exists() and not (base / "project.json").exists():
        counter += 1
        base = WORKSPACE / (slug + "-" + str(counter))
    if not base.exists():
        base.mkdir(parents=True)
        meta = {"name": base.name, "kind": "app", "description": "Small offline app built from: " + idea,
                "created": datetime.now().isoformat(timespec="seconds")}
        (base / "project.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        (base / "README.md").write_text("# " + title + "\n\nSmall offline app built by Jarvis on the PC with no internet.\n",
                                         encoding="utf-8")
    page = _craft_page(kind, html_lib.escape(title))
    (base / "play").mkdir(exist_ok=True)
    (base / "play" / "index.html").write_text(page, encoding="utf-8")
    return ("Built " + title + " in project '" + base.name + "': play/index.html. Open it in your browser "
            "or from My games in the Jarvis phone app.")


# ---------------------------------------------------------------- windows

def _gw():
    try:
        import pygetwindow
    except ImportError as exc:
        raise RuntimeError("Window control needs pygetwindow. Run: pip install pygetwindow") from exc
    return pygetwindow


def _find_window(title):
    matches = [w for w in _gw().getAllWindows() if w.title.strip() and title.lower() in w.title.lower()]
    if not matches:
        raise ValueError(f"No open window matches '{title}'. Use list_windows to see what is open.")
    return matches[0]


def list_windows():
    """List the open windows with their titles, positions, and sizes."""
    rows = []
    for w in _gw().getAllWindows():
        if not w.title.strip():
            continue
        state = " (minimized)" if w.isMinimized else ""
        rows.append(f"{w.title} at ({w.left}, {w.top}), {w.width}x{w.height}{state}")
    return "\n".join(rows) or "No windows are open."


def focus_window(title):
    """Bring a window to the front. title can be part of the window's title."""
    w = _find_window(title)
    if w.isMinimized:
        w.restore()
    w.activate()
    return f"Focused '{w.title}'."


def window_action(title, action):
    """Change a window by part of its title. action: minimize, maximize, restore, or close (asks you first)."""
    w = _find_window(title)
    if action == "minimize":
        w.minimize()
    elif action == "maximize":
        w.maximize()
    elif action == "restore":
        w.restore()
    elif action == "close":
        if not _ask(f"Close '{w.title}'? Any unsaved work in it will be lost."):
            return f"Okay, I left '{w.title}' open."
        w.close()
    else:
        return "action must be minimize, maximize, restore, or close."
    return f"{action} done for '{w.title}'."


def snap_window(title, side):
    """Snap a window to the left or right half of the screen. side: left or right."""
    import pyautogui
    w = _find_window(title)
    if w.isMaximized:
        w.restore()
    screen_w, screen_h = pyautogui.size()
    half = screen_w // 2
    x = 0 if side == "left" else half
    if side not in ("left", "right"):
        return "side must be left or right."
    w.moveTo(x, 0)
    w.resizeTo(half, screen_h)
    return f"Snapped '{w.title}' to the {side} half."


# ---------------------------------------------------------------- registry

TOOLS = {
    "list_projects": list_projects,
    "new_project": new_project,
    "write_file": write_file,
    "read_file": read_file,
    "list_files": list_files,
    "run_command": run_command,
    "git_commit": git_commit,
    "github_push": github_push,
    "github_list_repos": github_list_repos,
    "github_repos_json": github_repos_json,
    "github_files": github_files,
    "github_read": github_read,
    "github_write": github_write,
    "github_create_repo": github_create_repo,
    "github_clone": github_clone,
    "github_pull": github_pull,
    "github_publish": github_publish,
    "git_push": git_push,
    "make_game": make_game,
    "make_level": make_level,
    "make_art": make_art,
    "combine_projects": combine_projects,
    "make_social_graphic": make_social_graphic,
    "make_logo": make_logo,
    "make_palette": make_palette,
    "make_stream_overlay": make_stream_overlay,
    "read_knowledge": read_knowledge,
    "design_level": design_level,
    "make_web_game": make_web_game,
    "craft_app": craft_app,
    "export_build": export_build,
    "open_in_editor": open_in_editor,
    "list_windows": list_windows,
    "focus_window": focus_window,
    "window_action": window_action,
    "snap_window": snap_window,
}

# Personal assistant, PC control, smart home and plugin tools.
import assistant  # noqa: E402
import coding_help  # noqa: E402
import level_designer  # noqa: E402
import integrations  # noqa: E402
import phone  # noqa: E402
import system_control  # noqa: E402

# Merged from Clicker — AI Buddy (see docs/MERGED-FROM-CLICKER.md).
import bluetooth_audio  # noqa: E402
import desktop_agent  # noqa: E402
import knowledge_base  # noqa: E402
import mcp_tools  # noqa: E402
import named_agents  # noqa: E402
import research  # noqa: E402
import streamer_coach  # noqa: E402
import suggestions  # noqa: E402
import timers  # noqa: E402

# Unified screen/desktop operation and WhisperFlow-style dictation.
import computer_use  # noqa: E402
import open_source_ecosystem  # noqa: E402
import model_profiles  # noqa: E402

# HeyClicky-style extras (see docs/HEYCLICKY-EXTRAS.md).
import buddy_draw  # noqa: E402
import routines  # noqa: E402
import walkthrough  # noqa: E402

# Household sound alerts: doorbell / smoke alarm / knocking / crying /
# barking, recognised on-device and spoken aloud (see docs/SOUND-ALERTS.md).
import sound_alerts  # noqa: E402

# Deep Thought: plan -> draft -> self-check -> answer, on the brains' own
# local engines (see docs/DEEP-THOUGHT.md).
import deep_thought  # noqa: E402

# Notifications read aloud: the phone posts notifications here, Jarvis
# queues them under Solo's rules and speaks them in his own voice, with
# voice replies (see docs/NOTIFICATIONS-ALOUD.md). Off by default.
import notifications_aloud  # noqa: E402

# Google read-aloud: calendar and email read aloud, READ-ONLY scopes
# only (see docs/GOOGLE-READ.md). Credentials live in ~/.jarvis, never
# in this repo.
import google_read  # noqa: E402

# OBS voice control: drive OBS Studio by voice over its built-in
# WebSocket server (see docs/OBS-VOICE.md).
import obs_control  # noqa: E402

# Live screen watch: look at the screen only when Solo asks, or inside a
# watch session Solo started and can stop (see docs/SCREEN-WATCH.md).
import screen_watch  # noqa: E402

# Designer upgrade: picture-first levels, concept art, 3D model forge,
# idea-to-game (see docs/DESIGNER-UPGRADE.md).
import concept_art  # noqa: E402
import designer_upgrade  # noqa: E402
import idea_to_game  # noqa: E402
import model_forge  # noqa: E402

# PolyForge engine: blueprint modelling, skin recolors, the build-my-game
# pipeline and the Godot pack (see docs/POLYFORGE-ENGINE.md).
import engine_pipeline  # noqa: E402
import godot_pack  # noqa: E402
import polyforge  # noqa: E402
import skin_recolor  # noqa: E402

for _module in (assistant, coding_help, level_designer, system_control, integrations, phone,
                timers, research, knowledge_base, mcp_tools, named_agents, suggestions,
                streamer_coach, bluetooth_audio, desktop_agent, computer_use, open_source_ecosystem, model_profiles,
                buddy_draw, routines, walkthrough, deep_thought, notifications_aloud, google_read, obs_control, screen_watch,
                concept_art, designer_upgrade, idea_to_game, model_forge,
                polyforge, skin_recolor, godot_pack, engine_pipeline,
                sound_alerts):
    TOOLS.update(_module.TOOLS)
TOOLS.update(integrations.load_plugins())

# Re-engineer + Re-craft, ported from Lil-Bear AI Studio and RemakeCraft
# (see docs/REENGINEER-RECRAFT.md).
import recraft  # noqa: E402
import reengineer  # noqa: E402
import craft_anything  # noqa: E402

for _module in (recraft, reengineer, craft_anything):
    TOOLS.update(_module.TOOLS)

# Specialist brains: original domain-specific brains using Jarvis's shared engine.
import specialist_brains  # noqa: E402

TOOLS.update(specialist_brains.TOOLS)

# Second brain: Lilbear, from Lil-Bear AI Studio (see docs/SECOND-BRAIN.md).
# Ask her a question, switch the active brain, or ask both brains. Jarvis's
# own brain stays the default; Lilbear is chosen, never forced.
import lilbear_brain  # noqa: E402
import creative_brain  # noqa: E402

TOOLS.update(lilbear_brain.TOOLS)
TOOLS.update(creative_brain.TOOLS)

# Personas: alternate characters (Jarvis / Ultron / Friday / ...) layered
# on the shared brain engine, each with its own prompt, voice, memory
# partition and effort settings (see docs/PERSONAS.md).
import personas  # noqa: E402

TOOLS.update(personas.TOOLS)

# Learning memory: remembers Solo, her picks and her projects between
# sessions, and learns lessons from her corrections (see
# docs/LEARNING-MEMORY.md). Local files in ~/.jarvis/memory/.
import learning_memory  # noqa: E402

TOOLS.update(learning_memory.TOOLS)

# App builder: describe it -> blueprint -> Android project -> real APK via
# GitHub Actions -> Bear Den Store (see docs/APP-BUILDER.md). Both brains
# can drive it; repo creation and the store send ask Solo first.
import app_builder  # noqa: E402

app_builder.confirm_callback = lambda question: _ask(question)
TOOLS.update(app_builder.TOOLS)

# Knowledge pack: rule-computed holidays and world events, teach-me lessons
# (languages, tech, game design) and game-master how-to-play guides that feed
# the mobile autoplay and the PC agent under Solo's safety rules
# (see docs/KNOWLEDGE-PACK.md).
import knowledge  # noqa: E402

knowledge.confirm_callback = lambda question: _ask(question)
TOOLS.update(knowledge.TOOLS)
# Everyday extras: calculator, unit conversions, dice, jokes, fun facts and
# quick games, added after surveying other open-source Jarvis projects
# (see docs/GAP-FILL.md).
import handy_tools  # noqa: E402
import quick_games  # noqa: E402

for _module in (handy_tools, quick_games):
    TOOLS.update(_module.TOOLS)

# UI styles: one registry of looks for the whole interface, with
# persona-linked skins (see docs/UI-STYLES.md). Guarded: a styles
# problem must never cost Jarvis his other tools.
try:
    import ui_styles  # noqa: E402

    TOOLS.update(ui_styles.TOOLS)
except Exception:
    pass

# Brain connector: any OpenAI-compatible local model server (Ollama /
# LM Studio on this computer) plugs in as a brain, with a per-persona
# model choice (see docs/BRAIN-CONNECTOR.md). Off by default; no keys
# exist in its design. Guarded like UI styles: a connector problem must
# never cost Jarvis his other tools.
try:
    import brain_connector  # noqa: E402

    TOOLS.update(brain_connector.TOOLS)
except Exception:
    pass

# Jarvis's own brain: the local model server on this PC, auto-detected
# (see own_brain.py and docs/OWN-BRAIN.md). It is the default brain
# whenever it is awake; the built-in brains remain the fallback.
# Guarded like the connector: an own-brain problem must never cost
# Jarvis his other tools.
try:
    import own_brain  # noqa: E402

    TOOLS.update(own_brain.TOOLS)
except Exception:
    pass

# Voice delivery: voices that can act — per-persona emotion dial, rate
# and pitch, and performed beats in spoken lines (see
# docs/VOICE-DELIVERY.md). Guarded like the brain connector: a delivery
# problem must never cost Jarvis his other tools, and voice.speak
# itself falls back to flat delivery when this module is unavailable.
try:
    import voice_delivery  # noqa: E402

    TOOLS.update(voice_delivery.TOOLS)
except Exception:
    pass

# Brain shelf: small downloadable phone brains with plain-words labels
# and per-persona picks (see docs/BRAIN-SHELF.md). Guarded like the
# pieces above.
try:
    import brain_shelf  # noqa: E402

    TOOLS.update(brain_shelf.TOOLS)
except Exception:
    pass

# Speech server: one OpenAI-shaped ears+mouth service for the whole
# house (see docs/SPEECH-SERVER.md). Guarded like the pieces above;
# its endpoints answer honestly when no engine is installed.
try:
    import speech_server  # noqa: E402

    TOOLS.update(speech_server.TOOLS)
except Exception:
    pass

# Memory engine: facts extracted from conversation, stored per persona
# under the learning memory (see docs/MEMORY-ENGINE.md). Its lessons
# from corrections always win over anything the engine extracted.
import memory_engine  # noqa: E402

TOOLS.update(memory_engine.TOOLS)

# Brain layers (see docs/BRAIN-LAYERS.md): the hardware-aware model
# picker (layer 1, Intelligence) and the learning loop (layer 5,
# Learning) that mines local usage traces and only ever *suggests*
# lessons — applying one is Solo's word, through the learning memory.
import learning_loop  # noqa: E402
import model_picker  # noqa: E402

TOOLS.update(model_picker.TOOLS)
TOOLS.update(learning_loop.TOOLS)

# Switcher: the one visible place to switch brain, persona and look
# (see switcher.py). Guarded like the pieces above: a switcher
# problem must never cost Jarvis his other tools.
try:
    import switcher  # noqa: E402

    TOOLS.update(switcher.TOOLS)
except Exception:
    pass

# My Computer: storage, GPU, CPU/RAM and the read-only email check
# (see computer_check.py). Guarded the same way.
try:
    import computer_check  # noqa: E402

    TOOLS.update(computer_check.TOOLS)
except Exception:
    pass

try:
    import call_on_finish  # noqa: E402

    TOOLS.update(call_on_finish.TOOLS)
except Exception:
    pass

try:
    import engine_view  # noqa: E402

    TOOLS.update(engine_view.TOOLS)
except Exception:
    pass


def tool_help():
    lines = []
    import inspect
    for name, fn in TOOLS.items():
        sig = str(inspect.signature(fn))
        doc_lines = (fn.__doc__ or "").strip().splitlines()
        doc = doc_lines[0] if doc_lines else ""
        lines.append(f"- {name}{sig}: {doc}")
    return "\n".join(lines)


def run_tool(name, args):
    fn = TOOLS.get(name)
    if fn is None:
        return f"Unknown tool '{name}'."
    try:
        return str(fn(**args))
    except TypeError as exc:
        return f"Bad arguments for {name}: {exc}"
    except Exception as exc:  # report errors back to the brain so it can recover
        return f"Error in {name}: {exc}"

