"""Start Jarvis when you log in. Optional: nothing is installed until you run `install`.

    python service.py install     adds Jarvis to your login items
    python service.py uninstall   removes it
    python service.py status      shows what is installed

Windows: a script in your Startup folder. macOS: a LaunchAgent. Linux: a systemd user service.
Jarvis starts the voice listener and the web app. The web app listens on this PC only, unless you
set JARVIS_SERVICE_LAN=1 before installing (then phones on your Wi-Fi can connect with your token).
"""
import os
import platform
import subprocess
import sys
from pathlib import Path

from config import DATA_ROOT

FROZEN = getattr(sys, "frozen", False)
HERE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
SCRIPT_DIR = DATA_ROOT if FROZEN else HERE
PY = sys.executable
LAN = os.environ.get("JARVIS_SERVICE_LAN") == "1"
SERVER_ARGS = " --lan" if LAN else ""


def write_scripts():
    system = platform.system()
    SCRIPT_DIR.mkdir(parents=True, exist_ok=True)
    if FROZEN:
        # The one-file exe runs both the voice assistant and the web app by itself.
        if system == "Windows":
            script = SCRIPT_DIR / "start_jarvis.bat"
            script.write_text(
                "@echo off\r\n"
                f'cd /d "{HERE}"\r\n'
                f'start "" /min "{PY}"\r\n', encoding="utf-8")
        else:
            script = SCRIPT_DIR / "start_jarvis.sh"
            script.write_text(
                "#!/bin/sh\n"
                f'cd "{HERE}"\n'
                f'"{PY}" &\n', encoding="utf-8")
            script.chmod(0o755)
        return script
    if system == "Windows":
        script = HERE / "start_jarvis.bat"
        script.write_text(
            "@echo off\r\n"
            f'cd /d "{HERE}"\r\n'
            f'start "" /min "{PY}" server.py{SERVER_ARGS}\r\n'
            f'"{PY}" main.py\r\n', encoding="utf-8")
    else:
        script = HERE / "start_jarvis.sh"
        script.write_text(
            "#!/bin/sh\n"
            f'cd "{HERE}"\n'
            f'"{PY}" server.py{SERVER_ARGS} &\n'
            f'exec "{PY}" main.py\n', encoding="utf-8")
        script.chmod(0o755)
    return script


def install():
    script = write_scripts()
    system = platform.system()
    if system == "Windows":
        startup = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup"
        startup.mkdir(parents=True, exist_ok=True)
        target = startup / "start_jarvis.bat"
        target.write_text(script.read_text(encoding="utf-8"), encoding="utf-8")
        return f"Added {target}. Jarvis starts when you sign in to Windows."
    if system == "Darwin":
        agents = Path.home() / "Library/LaunchAgents"
        agents.mkdir(parents=True, exist_ok=True)
        plist = agents / "com.jarvis.assistant.plist"
        plist.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            '<plist version="1.0"><dict>\n'
            '<key>Label</key><string>com.jarvis.assistant</string>\n'
            f'<key>ProgramArguments</key><array><string>/bin/sh</string><string>{script}</string></array>\n'
            '<key>RunAtLoad</key><true/>\n'
            '</dict></plist>\n', encoding="utf-8")
        subprocess.run(["launchctl", "unload", str(plist)], capture_output=True)
        subprocess.run(["launchctl", "load", str(plist)], check=False)
        return f"Installed {plist}. Jarvis starts when you log in."
    unit_dir = Path.home() / ".config/systemd/user"
    unit_dir.mkdir(parents=True, exist_ok=True)
    unit = unit_dir / "jarvis.service"
    unit.write_text(
        "[Unit]\nDescription=Jarvis assistant\n\n[Service]\n"
        f"ExecStart=/bin/sh {script}\nRestart=on-failure\n\n[Install]\nWantedBy=default.target\n",
        encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
    subprocess.run(["systemctl", "--user", "enable", "--now", "jarvis"], check=False)
    return f"Installed {unit} and enabled it with systemd."


def uninstall():
    system = platform.system()
    if system == "Windows":
        target = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/start_jarvis.bat"
        target.unlink(missing_ok=True)
        return "Removed the Windows startup script."
    if system == "Darwin":
        plist = Path.home() / "Library/LaunchAgents/com.jarvis.assistant.plist"
        subprocess.run(["launchctl", "unload", str(plist)], capture_output=True)
        plist.unlink(missing_ok=True)
        return "Removed the macOS LaunchAgent."
    subprocess.run(["systemctl", "--user", "disable", "--now", "jarvis"], check=False)
    (Path.home() / ".config/systemd/user/jarvis.service").unlink(missing_ok=True)
    return "Removed the systemd service."


def status():
    system = platform.system()
    if system == "Windows":
        target = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/start_jarvis.bat"
        return f"Installed: {target.exists()}"
    if system == "Darwin":
        return f"Installed: {(Path.home() / 'Library/LaunchAgents/com.jarvis.assistant.plist').exists()}"
    return f"Installed: {(Path.home() / '.config/systemd/user/jarvis.service').exists()}"


if __name__ == "__main__":
    commands = {"install": install, "uninstall": uninstall, "status": status}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        print(__doc__)
    else:
        print(commands[sys.argv[1]]())
