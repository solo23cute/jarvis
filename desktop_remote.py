"""Remote control of this computer from the Jarvis phone app (a PC clicker).

The phone shows a small live copy of the PC screen and sends taps, keys and typed text.
It uses only free tools: Pillow (screen grab) and pyautogui (mouse and keyboard).
No data leaves your own network. Every call needs the Jarvis token.
"""
import base64
import io
import threading
import time

_act_lock = threading.Lock()
_last_grab = {"t": 0.0, "w": 0, "q": 0, "img": "", "sw": 0, "sh": 0, "w_out": 0, "h_out": 0}
_MIN_GAP = 0.15  # seconds between real screen grabs, so a fast phone never floods the PC

# Allowed keys from the phone. Anything else is refused.
_ACTIONS = {
    "enter": ("press", ["enter"]), "esc": ("press", ["esc"]), "tab": ("press", ["tab"]),
    "space": ("press", ["space"]), "backspace": ("press", ["backspace"]), "delete": ("press", ["delete"]),
    "up": ("press", ["up"]), "down": ("press", ["down"]), "left": ("press", ["left"]), "right": ("press", ["right"]),
    "home": ("press", ["home"]), "end": ("press", ["end"]), "pageup": ("press", ["pageup"]),
    "pagedown": ("press", ["pagedown"]), "f5": ("press", ["f5"]), "win": ("press", ["win"]),
    "ctrl+a": ("hotkey", ["ctrl", "a"]), "ctrl+c": ("hotkey", ["ctrl", "c"]), "ctrl+v": ("hotkey", ["ctrl", "v"]),
    "ctrl+x": ("hotkey", ["ctrl", "x"]), "ctrl+z": ("hotkey", ["ctrl", "z"]), "ctrl+s": ("hotkey", ["ctrl", "s"]),
    "ctrl+t": ("hotkey", ["ctrl", "t"]), "ctrl+w": ("hotkey", ["ctrl", "w"]),
    "ctrl+shift+t": ("hotkey", ["ctrl", "shift", "t"]), "alt+tab": ("hotkey", ["alt", "tab"]),
    "alt+f4": ("hotkey", ["alt", "f4"]), "ctrl+minus": ("hotkey", ["ctrl", "-"]), "ctrl+plus": ("hotkey", ["ctrl", "+"]),
    "ctrl+f": ("hotkey", ["ctrl", "f"]), "ctrl+r": ("hotkey", ["ctrl", "r"]), "ctrl+l": ("hotkey", ["ctrl", "l"]),
    "ctrl+tab": ("hotkey", ["ctrl", "tab"]), "shift+tab": ("hotkey", ["shift", "tab"]),
    "alt+left": ("hotkey", ["alt", "left"]), "alt+right": ("hotkey", ["alt", "right"]), "f11": ("press", ["f11"]),
}


def _gui():
    try:
        import pyautogui
    except Exception as exc:  # ImportError or no display
        raise RuntimeError("Mouse and keyboard control on the PC needs pyautogui. Run on the PC: pip install pyautogui") from exc
    pyautogui.FAILSAFE = True  # move the real mouse to a screen corner to stop at once
    return pyautogui


def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _err(message):
    return {"ok": False, "error": message}


def info():
    data = {"ok": True, "name": "", "screen_w": 0, "screen_h": 0, "click": False, "note": ""}
    try:
        import socket
        data["name"] = socket.gethostname()
    except OSError:
        pass
    try:
        gui = _gui()
        w, h = gui.size()
        data["screen_w"], data["screen_h"], data["click"] = int(w), int(h), True
    except Exception as exc:
        data["note"] = str(exc)
    return data


def screen(max_w=720, quality=55):
    """Grab the PC screen and return a small JPEG as a data URL."""
    try:
        max_w = max(320, min(1280, int(_num(max_w, 720))))
        quality = max(25, min(85, int(_num(quality, 55))))
    except (TypeError, ValueError):
        max_w, quality = 720, 55
    with _act_lock:
        now = time.time()
        last = _last_grab
        if last["img"] and last["w"] == max_w and last["q"] == quality and now - last["t"] < _MIN_GAP:
            shot = last
        else:
            try:
                from PIL import ImageGrab
                raw = ImageGrab.grab()
            except Exception:
                try:
                    raw = _gui().screenshot()
                except Exception:
                    return _err("Screen view is not ready on the PC. Install pillow on the PC and run the Jarvis PC app on a desktop with a screen (Windows, macOS, or Linux with a display).")
            try:
                sw, sh = raw.size
                if sw > max_w:
                    raw = raw.resize((max_w, max(1, int(sh * max_w / sw))))
                out = io.BytesIO()
                raw.convert("RGB").save(out, "JPEG", quality=quality, optimize=True)
                img = "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")
                shot = {"t": now, "w": max_w, "q": quality, "img": img, "sw": int(sw), "sh": int(sh),
                        "w_out": raw.size[0], "h_out": raw.size[1]}
            except Exception:
                return _err("Could not turn the PC screen into an image.")
            _last_grab.update(shot)
    return {"ok": True, "img": shot["img"], "w": shot["w_out"], "h": shot["h_out"],
            "screen_w": shot["sw"], "screen_h": shot["sh"]}


def _point(gui, x, y):
    sw, sh = gui.size()
    x = min(1.0, max(0.0, _num(x, 0.0)))
    y = min(1.0, max(0.0, _num(y, 0.0)))
    return int(round(x * (sw - 1))), int(round(y * (sh - 1)))


def click(x, y, button="left", clicks=1):
    try:
        gui = _gui()
        button = button if button in ("left", "right", "middle") else "left"
        try:
            clicks = max(1, min(3, int(_num(clicks, 1))))
        except (TypeError, ValueError):
            clicks = 1
        with _act_lock:
            px, py = _point(gui, x, y)
            gui.click(px, py, button=button, clicks=clicks)
        return {"ok": True, "x": px, "y": py}
    except Exception as exc:
        return _err(str(exc) or "Could not click on the PC.")


def move(x, y):
    try:
        gui = _gui()
        with _act_lock:
            px, py = _point(gui, x, y)
            gui.moveTo(px, py)
        return {"ok": True, "x": px, "y": py}
    except Exception as exc:
        return _err(str(exc) or "Could not move the PC mouse.")


def drag(x1, y1, x2, y2):
    """Hold the left mouse button, move to a second point and let go."""
    try:
        gui = _gui()
        with _act_lock:
            ax, ay = _point(gui, x1, y1)
            bx, by = _point(gui, x2, y2)
            gui.moveTo(ax, ay)
            gui.mouseDown()
            gui.moveTo(bx, by, duration=0.35)
            gui.mouseUp()
        return {"ok": True, "from": [ax, ay], "to": [bx, by]}
    except Exception as exc:
        return _err(str(exc) or "Could not drag on the PC.")


def scroll(dy):
    try:
        gui = _gui()
        try:
            steps = max(-20, min(20, int(_num(dy, 0))))
        except (TypeError, ValueError):
            steps = 0
        if not steps:
            return _err("Nothing to scroll.")
        with _act_lock:
            gui.scroll(steps)
        return {"ok": True, "dy": steps}
    except Exception as exc:
        return _err(str(exc) or "Could not scroll on the PC.")


def type_text(text):
    try:
        text = str(text or "")
        if not text:
            return _err("Nothing to type.")
        if len(text) > 2000:
            return _err("That text is too long. Type it in smaller parts.")
        gui = _gui()
        with _act_lock:
            if all(ord(c) < 128 for c in text):
                gui.write(text, interval=0.004)
            else:
                # pyautogui.write cannot type characters like emoji or non-Latin letters.
                try:
                    import pyperclip
                except Exception as exc:
                    raise RuntimeError("Text with non-English letters needs pyperclip on the PC. Run on the PC: pip install pyperclip") from exc
                pyperclip.copy(text)
                time.sleep(0.05)
                gui.hotkey("ctrl", "v")
        return {"ok": True, "len": len(text)}
    except Exception as exc:
        return _err(str(exc) or "Could not type on the PC.")


def key(name):
    try:
        spec = _ACTIONS.get(str(name or "").strip().lower())
        if not spec:
            return _err("That key is not allowed.")
        gui = _gui()
        kind, keys = spec
        with _act_lock:
            if kind == "hotkey":
                gui.hotkey(*keys)
            else:
                gui.press(keys[0])
        return {"ok": True, "key": name}
    except Exception as exc:
        return _err(str(exc) or "Could not send that key to the PC.")
