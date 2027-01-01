"""My Computer: Jarvis knowing the machine he lives on.

Solo's ask, 2027-01-01: Jarvis should be able to check her mail,
check her storage, check her GPU — know her computer, help her, and
fix what needs doing. This module is the knowing part, in one place:

- storage: free/total space for Jarvis's data drive and the home
  drive (shutil.disk_usage, the same source system_control uses);
- GPU: name and video memory from nvidia-smi when an NVIDIA card is
  present, a Windows video-controller name when it is not, and an
  honest "could not read a GPU" when neither answers — never an
  invented card;
- CPU / RAM: cores and total memory, through model_picker's machine
  profile (the same numbers the brain picker tiers by);
- email: the newest inbox lines through google_read's existing
  read-only Gmail path — connected state and latest senders/subjects
  when connected, the honest setup state when it is not. Read-only,
  like everything in google_read: nothing is sent, deleted or
  changed here either.

Surfaced three ways: the web app's PC panel (server.py
/api/computer), chat tools (below), and plain text via report().
Nothing here fixes anything by itself — it reports, so Jarvis (and
Solo) can see what needs doing; the fixing tools already exist
(system_control and friends).

Free and local only. Original implementation.
"""
import os
import platform
import shutil
import subprocess


def _gb(num_bytes):
    return round(num_bytes / (1024 ** 3), 1)


def _storage():
    """Disk rows for Jarvis's data drive and the home drive."""
    rows = []
    seen = set()
    try:
        from config import DATA_ROOT
        candidates = [("Jarvis data", str(DATA_ROOT)),
                      ("Home", os.path.expanduser("~"))]
    except Exception:
        candidates = [("Home", os.path.expanduser("~"))]
    for label, path in candidates:
        try:
            usage = shutil.disk_usage(path)
        except OSError:
            continue
        key = (usage.total, path[:3].lower())
        if key in seen and label != "Jarvis data":
            continue
        seen.add(key)
        rows.append({
            "label": label, "path": path,
            "total_gb": _gb(usage.total), "free_gb": _gb(usage.free),
            "used_pct": round(100.0 * (usage.total - usage.free)
                              / usage.total, 1) if usage.total else None,
        })
    return rows


def _gpu():
    """The graphics card: {name, vram_gb, used_gb} or an honest note."""
    nvidia = shutil.which("nvidia-smi")
    if nvidia:
        try:
            out = subprocess.run(
                [nvidia, "--query-gpu=name,memory.total,memory.used",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5)
            line = (out.stdout or "").strip().splitlines()
            if out.returncode == 0 and line:
                parts = [p.strip() for p in line[0].split(",")]
                if len(parts) >= 3:
                    total_mb = float(parts[1])
                    used_mb = float(parts[2])
                    return {"name": parts[0],
                            "vram_gb": round(total_mb / 1024, 1),
                            "used_gb": round(used_mb / 1024, 1),
                            "source": "nvidia-smi"}
        except Exception:
            pass
    if platform.system() == "Windows":
        ps = shutil.which("powershell.exe") or shutil.which("powershell")
        if ps:
            try:
                out = subprocess.run(
                    [ps, "-NoProfile", "-Command",
                     "Get-CimInstance Win32_VideoController | "
                     "Select-Object -First 1 -ExpandProperty Name"],
                    capture_output=True, text=True, timeout=8)
                name = (out.stdout or "").strip()
                if out.returncode == 0 and name:
                    return {"name": name, "vram_gb": None, "used_gb": None,
                            "source": "windows",
                            "note": "Windows reports the card's name but "
                                    "not a trustworthy memory size."}
            except Exception:
                pass
    return {"name": "", "vram_gb": None, "used_gb": None, "source": "",
            "note": "No GPU could be read on this computer (no "
                    "nvidia-smi, no Windows video query). Jarvis "
                    "will not guess a card he cannot see."}


def _cpu_ram():
    row = {"cores": os.cpu_count() or 1,
           "machine": platform.machine(),
           "processor": platform.processor() or platform.machine(),
           "ram_gb": None, "tier": ""}
    try:
        import model_picker
        profile = model_picker.machine_profile()
        row["ram_gb"] = profile["ram_gb"]
        row["tier"] = profile["tier"]
        row["cores"] = profile["cpus"]
    except Exception:
        pass
    return row


def _email(count=5):
    """Inbox check through google_read's read-only Gmail path."""
    try:
        import google_read
        reader = google_read.get_reader()
        state = reader.status()
    except Exception as exc:
        return {"state": "error", "connected": False, "emails": [],
                "note": "Email could not be checked: %s" % exc}
    if state != "ready":
        note = {"needs_setup": "Google reading is not set up yet, so "
                                "Jarvis cannot check email. The one-time "
                                "setup is in google_read_status.",
                "needs_connect": "Google reading is set up but not "
                                 "connected yet — the one-time consent "
                                 "still needs Solo's tap."}.get(
                                     state, "Email state: %s." % state)
        return {"state": state, "connected": False, "emails": [],
                "note": note}
    try:
        emails, problem = reader.latest_emails(count=count)
    except Exception as exc:
        return {"state": state, "connected": True, "emails": [],
                "note": "Connected, but the inbox could not be read: %s" % exc}
    if problem:
        return {"state": state, "connected": True, "emails": [],
                "note": "Connected, but the inbox could not be read: %s"
                        % problem}
    unread = sum(1 for e in emails if e.get("unread"))
    return {"state": state, "connected": True, "emails": emails,
            "unread_in_latest": unread,
            "note": "Showing the %d newest emails; %d of them unread."
                    % (len(emails), unread)}


def status(email_count=5):
    """The whole My Computer picture, as one JSON-safe dict."""
    return {
        "computer": "%s %s (%s)" % (platform.system(),
                                    platform.release(),
                                    platform.machine()),
        "cpu_ram": _cpu_ram(),
        "storage": _storage(),
        "gpu": _gpu(),
        "email": _email(email_count),
    }


def report(email_count=5):
    """The My Computer picture in plain words, for chat and the HUD."""
    info = status(email_count)
    cpu = info["cpu_ram"]
    lines = ["Your computer: %s." % info["computer"],
             "CPU: %s, %d cores. RAM: %s."
             % (cpu["processor"], cpu["cores"],
                ("about %.0f GB" % cpu["ram_gb"]) if cpu["ram_gb"]
                else "could not be read")]
    for row in info["storage"]:
        lines.append("Storage (%s, %s): %.1f GB free of %.1f GB "
                     "(%.0f%% used)."
                     % (row["label"], row["path"], row["free_gb"],
                        row["total_gb"], row["used_pct"] or 0))
    gpu = info["gpu"]
    if gpu["name"]:
        line = "GPU: %s" % gpu["name"]
        if gpu["vram_gb"]:
            line += " — %.1f GB of video memory, %.1f GB in use" % (
                gpu["vram_gb"], gpu["used_gb"] or 0)
        lines.append(line + ".")
        if gpu.get("note"):
            lines.append(gpu["note"])
    else:
        lines.append("GPU: %s" % gpu["note"])
    mail = info["email"]
    if mail["connected"] and mail["emails"]:
        lines.append("Email: connected. Newest first:")
        for e in mail["emails"]:
            lines.append("- %s — %s%s"
                         % (e.get("from") or "Unknown sender",
                            e.get("subject") or "(no subject)",
                            " (unread)" if e.get("unread") else ""))
    else:
        lines.append("Email: %s" % mail["note"])
    return "\n".join(lines)


# --------------------------------------------------------------------- tools

def computer_check():
    """Check this computer for Solo: storage space, the graphics card (GPU) and its video memory, CPU and RAM, in plain words."""
    return report(email_count=0)


def computer_email_check(count=5):
    """Check Solo's email through Jarvis's read-only Google connection: whether it is connected, and the newest emails (sender and subject, unread marked). Read-only — nothing is sent, deleted or changed."""
    mail = _email(count)
    if not mail["connected"]:
        return "Email: %s" % mail["note"]
    if not mail["emails"]:
        return "Email: connected, and the inbox read came back empty."
    lines = ["Email: connected. %s" % mail["note"]]
    for e in mail["emails"]:
        lines.append("- %s — %s%s"
                     % (e.get("from") or "Unknown sender",
                        e.get("subject") or "(no subject)",
                        " (unread)" if e.get("unread") else ""))
    return "\n".join(lines)


TOOLS = {
    "computer_check": computer_check,
    "computer_email_check": computer_email_check,
}
