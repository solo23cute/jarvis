"""Jarvis standalone PC app — runs on its own, NO browser tab.

Double-click Jarvis.exe (built from this file) and Jarvis opens as its own
native window with every feature: Call, cursor buddy, teach/drive, dictation,
read-screen, human game creator, phone link (auto-discovery + Allow tap,
remembered pairing).
The phone-link server runs quietly in the background for Jarvis Mobile;
no web page is opened. Optional: system tray (pystray), start-with-Windows,
global Ctrl+Alt+J hotkey (keyboard) — each degrades gracefully if missing.
"""
import os
import sys
import threading


def start_tablet_server():
    """Background phone-link server (for Jarvis Mobile). No browser."""
    try:
        import server
        sys.argv = [sys.argv[0], "--lan"]
        threading.Thread(target=server.main, daemon=True).start()
        return True
    except Exception:
        return False


def autostart_command():
    if getattr(sys, "frozen", False):
        return '"%s"' % sys.executable
    return '"%s" "%s"' % (sys.executable, os.path.abspath(__file__))


def set_autostart(enabled):
    """Start Jarvis when Windows starts (per-user, no admin needed)."""
    if os.name != "nt":
        return "Autostart is for Windows, Solo."
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run",
                             0, winreg.KEY_SET_VALUE)
        if enabled:
            winreg.SetValueEx(key, "Jarvis", 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, "Jarvis")
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return ("Jarvis will start with Windows now, Solo." if enabled
                else "Jarvis will not start with Windows, Solo.")
    except Exception as exc:
        return "Autostart could not be changed: %s" % exc


def autostart_enabled():
    if os.name != "nt":
        return False
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run")
        winreg.QueryValueEx(key, "Jarvis")
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


def start_tray(root, window):
    """System-tray icon (red/black bear dot). Optional pystray+Pillow."""
    try:
        import pystray
        from PIL import Image, ImageDraw
        img = Image.new("RGBA", (64, 64), (10, 2, 2, 255))
        d = ImageDraw.Draw(img)
        d.ellipse([10, 10, 54, 54], outline=(255, 42, 42), width=6)
        d.ellipse([26, 26, 38, 38], fill=(255, 42, 42))
        def show(icon=None, item=None):
            root.after(0, lambda: (root.deiconify(), root.lift()))
        def ask(icon=None, item=None):
            root.after(0, window.hotkey_ask)
        def quit_app(icon=None, item=None):
            try:
                icon.stop()
            except Exception:
                pass
            root.after(0, root.destroy)
        icon = pystray.Icon("Jarvis", img, "Jarvis — Bear Den",
                            menu=pystray.Menu(
                                pystray.MenuItem("Open Jarvis", show, default=True),
                                pystray.MenuItem("Ask Jarvis (Ctrl+Alt+J)", ask),
                                pystray.MenuItem("Quit", quit_app)))
        threading.Thread(target=icon.run, daemon=True).start()
        return icon
    except Exception:
        return None


def start_global_hotkey(window):
    """Global Ctrl+Alt+J even when Jarvis is minimized (optional keyboard)."""
    try:
        import keyboard
        keyboard.add_hotkey("ctrl+alt+j",
                            lambda: window.root.after(0, window.hotkey_ask))
        return True
    except Exception:
        return False


def main():
    start_tablet_server()
    import gui
    gui.enable_crisp_dpi()
    import tkinter as tk
    root = tk.Tk()
    root.title("Jarvis — Bear Den")
    try:
        dpi = root.winfo_fpixels("1i")
        if dpi > 0:
            root.tk.call("tk", "scaling", dpi / 72.0)
    except Exception:
        pass
    window = gui.JarvisWindow(root)
    tray = start_tray(root, window)
    if tray is not None:
        root.protocol("WM_DELETE_WINDOW", root.withdraw)  # close = tray
    start_global_hotkey(window)
    root.mainloop()


if __name__ == "__main__":
    main()
