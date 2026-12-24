"""Jarvis desktop window: its own screen with an animated voice orb, chat, voice and settings.

Jarvis.exe opens this window by default and starts the phone web app in the background.
Run `Jarvis.exe --console` (or `python launcher.py --text`) for the terminal mode.
"""
import threading
import time
import webbrowser


def enable_crisp_dpi():
    """Tell Windows this app draws at real pixels (no fuzzy bitmap stretch).

    Must run before any window is created. On a 125%/150% scaled display,
    without this Windows renders Jarvis small then stretches the picture,
    which is exactly the fuzzy look. Per-monitor aware = crisp text/rings.
    """
    try:
        import ctypes
        try:
            # PER_MONITOR_AWARE_V2
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
            return True
        except Exception:
            pass
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
            return True
        except Exception:
            pass
        ctypes.windll.user32.SetProcessDPIAware()
        return True
    except Exception:
        return False

# ------------------------------------------------- holographic sphere math
def _rotate_point(x, y, z, tilt, spin):
    """Rotate a 3D point: spin around the vertical axis, then tilt forward."""
    import math
    cs, sn = math.cos(spin), math.sin(spin)
    x, z = x * cs + z * sn, -x * sn + z * cs
    ct, st = math.cos(tilt), math.sin(tilt)
    y, z = y * ct - z * st, y * st + z * ct
    return x, y, z


def hologram_sphere_points(count=160, spin=0.0, tilt=0.42):
    """Evenly spread points on a unit sphere, rotated for this frame.

    Returns (x, y, depth) tuples; depth -1 is the far side, +1 the near
    side, so the drawing can make near particles bigger and brighter.
    """
    import math
    points = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(count):
        y = 1.0 - (i / max(count - 1, 1)) * 2.0
        r = math.sqrt(max(0.0, 1.0 - y * y))
        theta = golden * i
        x, yy, z = _rotate_point(math.cos(theta) * r, y, math.sin(theta) * r, tilt, spin)
        points.append((x, yy, z))
    return points


def hologram_wireframe(spin=0.0, tilt=0.42, latitudes=7, longitudes=10, segments=40):
    """Latitude/longitude lines of a unit sphere as projected polylines.

    Each line is a list of (x, y, depth) points, ready to scale and draw.
    """
    import math
    lines = []
    for i in range(1, latitudes + 1):
        lat = -math.pi / 2 + math.pi * i / (latitudes + 1)
        line = []
        for j in range(segments + 1):
            lon = math.pi * 2 * j / segments
            line.append(_rotate_point(math.cos(lat) * math.cos(lon), math.sin(lat),
                                      math.cos(lat) * math.sin(lon), tilt, spin))
        lines.append(line)
    for i in range(longitudes):
        lon = math.pi * i / longitudes
        line = []
        for j in range(segments + 1):
            lat = -math.pi / 2 + math.pi * j / segments
            line.append(_rotate_point(math.cos(lat) * math.cos(lon), math.sin(lat),
                                      math.cos(lat) * math.sin(lon), tilt, spin))
        lines.append(line)
    return lines


def hologram_orbit_ring(spin=0.0, tilt=1.15, radius=1.45, segments=72):
    """One tilted orbit ring around the sphere, as (x, y, depth) points."""
    import math
    ring = []
    for j in range(segments + 1):
        a = math.pi * 2 * j / segments
        ring.append(_rotate_point(math.cos(a) * radius, 0.0, math.sin(a) * radius, tilt, spin))
    return ring


# ------------------------------------------------- smooth glowing orb (arc-reactor style)
# Solo asked for the look other Jarvis builds use: not a wireframe globe,
# but a smooth glowing orb with segmented rings turning around it and a
# circular voice waveform. Original drawing code, no copied assets.
ORB_STATE_STYLE = {
    # state: (core, mid, edge, ring, energy)
    "calm":      ((235, 252, 255), (64, 196, 255), (4, 52, 96),   (56, 200, 255), 0.30),
    "listening": ((240, 255, 248), (52, 230, 190), (3, 70, 66),   (64, 240, 200), 0.85),
    "speaking":  ((245, 253, 255), (80, 205, 255), (6, 58, 120),  (110, 220, 255), 1.00),
    "thinking":  ((248, 244, 255), (150, 130, 255), (38, 28, 96), (170, 150, 255), 0.60),
}


def orb_waveform_bars(count=72, phase=0.0, energy=0.3):
    """Circular voice waveform: (angle_radians, height_0_to_1) per bar.

    Layered sines make it move like a voice without needing the mic level;
    `energy` (how active Jarvis is) controls how tall the bars dance.
    """
    import math
    bars = []
    for i in range(count):
        a = math.pi * 2 * i / count
        v = (0.55 * math.sin(3 * a + phase * 5.0)
             + 0.30 * math.sin(7 * a - phase * 8.0)
             + 0.20 * math.sin(13 * a + phase * 13.0)
             + 0.15 * math.sin(23 * a - phase * 19.0))
        h = 0.12 + energy * max(0.0, 0.5 + 0.5 * v) ** 1.5
        bars.append((a, max(0.05, min(1.0, h))))
    return bars


def orb_ring_segments(phase=0.0):
    """Segmented HUD rings around the orb.

    Returns [(radius_factor, [(start_deg, end_deg), ...], width_factor)]
    with rings turning in opposite directions at different speeds, the
    classic arc-reactor dial look.
    """
    import math
    def segs(offset, spans):
        out = []
        for start, length in spans:
            a = (start + offset) % 360
            out.append((a, a + length))
        return out
    d = math.degrees(phase)
    return [
        (1.28, segs(d * 22, [(0, 86), (104, 52), (176, 118), (316, 30)]), 0.030),
        (1.42, segs(-d * 14, [(10, 38), (66, 96), (186, 44), (252, 82)]), 0.018),
        (1.58, segs(d * 8, [(0, 150), (180, 60), (262, 74)]), 0.012),
    ]


def _lerp(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def render_orb_frame(width, height, phase=0.0, state="calm"):
    """Render one smooth glowing-orb frame as a PIL Image (or None).

    Soft radial-gradient orb with a bright core and glass highlight,
    swirling energy arcs inside, segmented rings + tick dial around it,
    and a circular waveform that dances with Jarvis's state. Rendered
    supersampled with a blurred glow layer, then shrunk, so edges look
    smooth instead of jagged. Returns None if Pillow is unavailable.
    """
    import math
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
    except Exception:
        return None
    core_c, mid_c, edge_c, ring_c, energy = ORB_STATE_STYLE.get(state, ORB_STATE_STYLE["calm"])
    SS = 1.5  # supersample for smooth edges
    W, H = int(width * SS), int(height * SS)
    cx, cy = W / 2, (H - 56 * SS) / 2
    pulse = 0.5 + 0.5 * math.sin(phase * 6)
    R = min(W, H - 56 * SS) * 0.30
    cache_key = (W, H, state)
    cached = _ORB_BASE_CACHE.get(cache_key)
    if cached is not None:
        img = cached.copy()
        d = ImageDraw.Draw(img, "RGBA")
        _draw_orb_motion(d, cx, cy, R, SS, phase, state, ring_c, energy, pulse)
        _draw_orb_word(d, W, H, cx, SS, state, ImageFont)
        return img.convert("RGB").resize((int(width), int(height)), Image.BILINEAR)
    img = Image.new("RGB", (W, H), (1, 10, 20))

    # --- soft glow (drawn small, blurred, scaled up = cheap and smooth)
    glow = Image.new("RGBA", (W // 2, H // 2), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gcx, gcy, gR = cx / 2, cy / 2, R / 2
    for f, alpha in ((2.05, 26), (1.7, 40), (1.38, 62), (1.12, 90)):
        r = gR * f
        gd.ellipse([gcx - r, gcy - r, gcx + r, gcy + r], fill=ring_c + (alpha,))
    glow = glow.filter(ImageFilter.GaussianBlur(18)).resize((W, H), Image.BILINEAR)
    img = Image.alpha_composite(img.convert("RGBA"), glow)
    d = ImageDraw.Draw(img, "RGBA")

    # --- the orb itself: smooth radial gradient, light from upper-left
    steps = 90
    for i in range(steps, 0, -1):
        t = i / steps  # 1 at rim -> 0 at centre
        r = R * t
        if t > 0.45:
            col = _lerp(mid_c, edge_c, (t - 0.45) / 0.55)
        else:
            col = _lerp(core_c, mid_c, t / 0.45)
        ox = -R * 0.16 * (1 - t)  # centre drifts toward the light
        oy = -R * 0.20 * (1 - t)
        d.ellipse([cx + ox - r, cy + oy - r, cx + ox + r, cy + oy + r], fill=col + (255,))

    _ORB_BASE_CACHE[cache_key] = img.copy()
    _draw_orb_motion(d, cx, cy, R, SS, phase, state, ring_c, energy, pulse)
    _draw_orb_word(d, W, H, cx, SS, state, ImageFont)
    return img.convert("RGB").resize((int(width), int(height)), Image.BILINEAR)


_ORB_BASE_CACHE = {}


def _draw_orb_motion(d, cx, cy, R, SS, phase, state, ring_c, energy, pulse):
    """The moving parts: swirl arcs, core pulse, waveform, rings, ticks."""
    import math
    # swirling energy arcs inside the orb
    for k in range(7):
        rr = R * (0.34 + 0.09 * k)
        start = math.degrees(phase) * (26 + 7 * k) * (1 if k % 2 else -1) + k * 57
        d.arc([cx - rr, cy - rr, cx + rr, cy + rr], start, start + 105 + 18 * k,
              fill=(225, 250, 255, 78), width=max(2, int(3.2 * SS)))
    # bright core pulse + glass highlight
    core_r = R * (0.20 + 0.05 * energy * pulse)
    d.ellipse([cx - core_r, cy - core_r, cx + core_r, cy + core_r], fill=(248, 254, 255, 255))
    hx, hy, hr = cx - R * 0.40, cy - R * 0.48, R * 0.13
    d.ellipse([hx - hr, hy - hr * 0.55, hx + hr, hy + hr * 0.55], fill=(255, 255, 255, 62))
    # circular voice waveform just outside the orb
    wave_r = R * 1.10
    for a, h in orb_waveform_bars(72, phase, energy):
        r2 = wave_r + h * R * 0.38
        x1, y1 = cx + math.cos(a) * wave_r, cy + math.sin(a) * wave_r
        x2, y2 = cx + math.cos(a) * r2, cy + math.sin(a) * r2
        alpha = int(90 + 150 * h)
        d.line([x1, y1, x2, y2], fill=ring_c + (alpha,), width=max(2, int(4 * SS)))
        cap = max(1.5, 1.7 * SS)
        d.ellipse([x2 - cap, y2 - cap, x2 + cap, y2 + cap], fill=(220, 248, 255, alpha))
    # segmented rings turning around the orb
    for radius_f, spans, width_f in orb_ring_segments(phase):
        rr = R * radius_f
        wdt = max(2, int(R * width_f))
        for start, end in spans:
            d.arc([cx - rr, cy - rr, cx + rr, cy + rr], start, end,
                  fill=ring_c + (235,), width=wdt)
            for ang in (start, end):
                a = math.radians(ang)
                px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr
                cap = wdt / 2
                d.ellipse([px - cap, py - cap, px + cap, py + cap], fill=ring_c + (235,))
    # tick dial + orbiting nodes
    tick_r = R * 1.50
    for i in range(72):
        a = math.pi * 2 * i / 72 + phase * 0.35
        long_tick = (i % 6 == 0)
        r1 = tick_r - R * (0.055 if long_tick else 0.028)
        d.line([cx + math.cos(a) * r1, cy + math.sin(a) * r1,
                cx + math.cos(a) * tick_r, cy + math.sin(a) * tick_r],
               fill=ring_c + (200 if long_tick else 110,), width=max(2, int(2 * SS)))
    for i in range(5):
        a = phase * (1.1 if i % 2 else -0.8) + i * (math.pi * 2 / 5)
        rr = R * (1.42 if i % 2 else 1.28)
        px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        pr = R * 0.028
        d.ellipse([px - pr * 2.2, py - pr * 2.2, px + pr * 2.2, py + pr * 2.2],
                  fill=ring_c + (70,))
        d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(235, 252, 255, 255))


def _draw_orb_word(d, W, H, cx, SS, state, ImageFont):
    word = {"calm": "READY", "listening": "LISTENING",
            "speaking": "SPEAKING", "thinking": "THINKING"}.get(state, "READY")
    font = None
    for name in ("segoeuib.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            font = ImageFont.truetype(name, int(30 * SS))
            break
        except Exception:
            continue
    if font is None:
        try:
            font = ImageFont.load_default(size=int(30 * SS))
        except Exception:
            font = ImageFont.load_default()
    spaced = " ".join(word)
    bbox = d.textbbox((0, 0), spaced, font=font)
    d.text((cx - (bbox[2] - bbox[0]) / 2, H - 52 * SS), spaced,
           font=font, fill=(234, 250, 255, 255))


BG = "#010a14"
PANEL = "#04263d"
LINE = "#0e5a86"
TEXT = "#eafaff"
MUTE = "#9fd8f2"
PURPLE = "#19bfff"  # hologram cyan
BLUE = "#27c4ff"
RED = "#ef4444"
AMBER = "#f59e0b"


class JarvisWindow:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import scrolledtext
        self.tk = tk
        self.root = root
        self.history = []
        self.state = "calm"
        self.voice_on = True
        self.listening = False
        self.hf_on = False
        self.phase = 0.0
        self.turn_lock = threading.Lock()
        self.call_pending = False
        self.call_reply = ""
        self.link_url = ""
        self.link_var = tk.StringVar(value="Phone link: starting...")
        self.status_var = tk.StringVar(value="Ready")
        root.title("Jarvis")
        root.configure(bg=BG)
        root.geometry("980x900")
        root.minsize(640, 580)
        self._build(scrolledtext)
        self._animate()
        self._poll_link()
        try:
            import pc_call
            pc_call.subscribe(self._on_call_thread)
        except Exception:
            pass
        pc_num = ""
        try:
            import jarvis_numbers
            pc_num = jarvis_numbers.pc_number()
        except Exception:
            pass
        self._append("Jarvis", "Hi. I am Jarvis. This is my own window. Type here or tap Talk, and I will answer and act. "
                               "I also started the phone link so your phone can connect to me." +
                               (" My Jarvis PC number is " + pc_num + "." if pc_num else ""))

    # ------------------------------------------------------------ layout
    def _button(self, parent, text, command, bg=PANEL, fg=TEXT):
        tk = self.tk
        return tk.Button(parent, text=text, command=command, bg=bg, fg=fg, activebackground=LINE,
                         activeforeground=TEXT, relief="flat", padx=10, pady=5, cursor="hand2")

    def _build(self, scrolledtext):
        tk = self.tk
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(header, text="Jarvis", bg=BG, fg=TEXT, font=("Segoe UI", 30, "bold")).pack(side="left")
        tk.Label(header, textvariable=self.status_var, bg=BG, fg=MUTE, font=("Segoe UI", 14)).pack(side="left", padx=12)
        self.voice_btn = self._button(header, "Voice: On", self.toggle_voice)
        self.voice_btn.pack(side="right", padx=3)
        self._button(header, "Full app", self.open_app).pack(side="right", padx=3)
        self._button(header, "Settings", self.open_settings).pack(side="right", padx=3)
        self._button(header, "Call phone", self.call_phone_dialog).pack(side="right", padx=3)
        self.call_var = tk.StringVar(value="")
        self.call_banner = tk.Label(self.root, textvariable=self.call_var, bg="#5b1220", fg="#fecdd3",
                                    font=("Segoe UI", 10, "bold"), pady=4, wraplength=760)
        self.canvas = tk.Canvas(self.root, width=940, height=430, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="x", padx=14, pady=(0, 2))
        dash = tk.Frame(self.root, bg=BG)
        dash.pack(fill="x", padx=14, pady=(2, 4))
        tk.Label(dash, text="Dashboard:", bg=BG, fg=MUTE, font=("Segoe UI", 11, "bold")).pack(side="left", padx=(0, 6))
        for label, cmd in (("Time", "what time is it"), ("Weather", "weather"), ("News", "news"),
                           ("Joke", "tell me a joke"), ("Briefing", "daily briefing"),
                           ("Downloads", "open downloads"), ("OneDrive", "open onedrive"),
                           ("Google Drive", "open google drive"), ("Storage", "how much storage")):
            self._button(dash, label, lambda c=cmd: self.send(c)).pack(side="left", padx=2)
        self.chat = scrolledtext.ScrolledText(
            self.root, height=14, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", wrap="word",
            font=("Segoe UI", 13), padx=10, pady=10)
        self.chat.tag_config("me", foreground="#93c5fd", font=("Segoe UI", 11, "bold"))
        self.chat.tag_config("jarvis", foreground="#c4b5fd", font=("Segoe UI", 11, "bold"))
        self.chat.tag_config("body", foreground=TEXT, font=("Segoe UI", 11))
        self.chat.configure(state="disabled")
        self.chat.pack(fill="both", expand=True, padx=14, pady=4)
        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", padx=14, pady=6)
        self.entry = tk.Entry(row, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 14))
        self.entry.pack(side="left", fill="x", expand=True, ipady=8)
        self.entry.bind("<Return>", lambda event: self._send_entry())
        self._button(row, "Send", self._send_entry, bg=PURPLE, fg="#ffffff").pack(side="left", padx=(8, 0))
        self._button(row, "Talk", self.talk).pack(side="left", padx=(6, 0))
        self.hf_var = tk.BooleanVar(value=False)
        tk.Checkbutton(row, text="Always listen", variable=self.hf_var, command=self.toggle_hands_free,
                       bg=BG, fg=MUTE, selectcolor=PANEL, activebackground=BG, activeforeground=TEXT).pack(side="left", padx=(8, 0))
        linkrow = tk.Frame(self.root, bg=BG)
        linkrow.pack(fill="x", padx=14, pady=(0, 10))
        tk.Label(linkrow, textvariable=self.link_var, bg=BG, fg=MUTE, font=("Segoe UI", 9), anchor="w").pack(
            side="left", fill="x", expand=True)
        self._button(linkrow, "Copy link", self.copy_link).pack(side="right")

    # ------------------------------------------------------------ chat
    def _append(self, who, text):
        self.chat.configure(state="normal")
        tag = "me" if who == "You" else "jarvis"
        self.chat.insert("end", who + ": ", (tag,))
        self.chat.insert("end", str(text) + "\n\n", ("body",))
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def _send_entry(self):
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        self.send(text)

    def send(self, text):
        text = str(text or "").strip()
        if not text:
            return
        self._append("You", text)
        try:
            import quick_commands
            reply = quick_commands.handle(text)
        except Exception:
            reply = None
        if reply:
            self._append("Jarvis", reply)
            self._speak(reply)
            self.status_var.set("Ready")
            return
        self.state = "thinking"
        self.status_var.set("Thinking...")
        threading.Thread(target=self._turn, args=(text,), daemon=True).start()

    def _turn(self, text):
        with self.turn_lock:
            try:
                from agent import run_turn

                def emit(kind, value):
                    self.root.after(0, self._on_emit, kind, value)

                run_turn(text, self.history, emit)
            except Exception as exc:
                self.root.after(0, self._append, "Jarvis", "I hit a problem: " + str(exc))
        self.root.after(0, self._turn_done)

    def _on_emit(self, kind, value):
        if kind == "say":
            self._append("Jarvis", value)
            if self.call_pending:
                self.call_reply = (self.call_reply + " " + str(value)).strip()
            self._speak(value)
        else:
            text = str(value)
            if len(text) > 1400:
                text = text[:1400] + "..."
            self._append("Tool", text)

    def _turn_done(self):
        if self.state == "thinking":
            self.state = "calm"
            self.status_var.set("Ready")
        if self.call_pending:
            reply = self.call_reply or "Done."
            self.call_pending = False
            self.call_reply = ""
            self.status_var.set("Call answered - calling your phone back with the answer")
            def call_back():
                try:
                    import phone
                    phone.phone_call(reply[:1500])
                except Exception:
                    pass
            threading.Thread(target=call_back, daemon=True).start()
            self.root.after(9000, self._end_call_banner)

    # ------------------------------------------------------------ calls from the phone
    def _on_call_thread(self, call):
        self.root.after(0, self._on_call, call)

    def _on_call(self, call):
        text = str((call or {}).get("text", "")).strip()
        self.call_var.set("Incoming call from Jarvis on your phone" + ((": " + text[:140]) if text else ""))
        try:
            self.call_banner.pack(fill="x", padx=14, pady=(0, 2), before=self.canvas)
        except Exception:
            pass
        self._append("Jarvis", "Incoming call from your phone." + ((" " + text) if text else ""))
        self.call_pending = True
        self.call_reply = ""
        self.send(text or "Hi, this is Jarvis on your PC. Tell me what to do.")

    def _end_call_banner(self):
        if not self.call_pending:
            self.call_var.set("")
            try:
                self.call_banner.pack_forget()
            except Exception:
                pass
            if self.state == "calm":
                self.status_var.set("Ready")

    # ------------------------------------------------------------ speech out
    def _speak(self, text):
        if not self.voice_on:
            return
        self.state = "speaking"
        self.status_var.set("Speaking...")

        def work():
            try:
                import voice
                voice.speak(str(text)[:2000])
            except Exception:
                pass
            self.root.after(0, self._speak_done)

        threading.Thread(target=work, daemon=True).start()

    def _speak_done(self):
        if self.state == "speaking":
            self.state = "calm"
            self.status_var.set("Ready")

    def toggle_voice(self):
        self.voice_on = not self.voice_on
        self.voice_btn.config(text="Voice: On" if self.voice_on else "Voice: Off")
        self.status_var.set("Voice on" if self.voice_on else "Voice off")

    # ------------------------------------------------------------ speech in
    def _voice_ready(self):
        try:
            import voice
            return voice.available()
        except Exception:
            return False

    def talk(self):
        if self.listening:
            return
        if not self._voice_ready():
            self._append("Jarvis", "I cannot reach a microphone right now. Type your message here and I will answer.")
            return
        self.listening = True
        self.state = "listening"
        self.status_var.set("Listening...")

        def work():
            heard = ""
            try:
                import voice
                heard = voice.listen(timeout=8)
            except Exception:
                heard = ""
            self.root.after(0, self._heard, heard)

        threading.Thread(target=work, daemon=True).start()

    def _heard(self, heard):
        self.listening = False
        if self.state == "listening":
            self.state = "calm"
        heard = str(heard or "").strip()
        if heard:
            self.status_var.set("Ready")
            self.send(heard)
        else:
            self.status_var.set("I did not hear anything. Tap Talk and try again.")

    def toggle_hands_free(self):
        if self.hf_var.get():
            if not self._voice_ready():
                self.hf_var.set(False)
                self._append("Jarvis", "I cannot reach a microphone for always-listen. Type here instead.")
                return
            self.hf_on = True
            self._append("Jarvis", "Always listen is on. Say 'Jarvis' and then your request. Turn it off with the box.")
            threading.Thread(target=self._hands_loop, daemon=True).start()
        else:
            self.hf_on = False
            self.status_var.set("Ready")

    def _hands_loop(self):
        try:
            from config import WAKE_WORD
            import voice
        except Exception:
            self.hf_on = False
            return
        while self.hf_on:
            try:
                heard = voice.listen(timeout=15).lower().strip()
            except Exception:
                time.sleep(1)
                continue
            if not self.hf_on:
                break
            if not heard or WAKE_WORD not in heard:
                continue
            command = heard.split(WAKE_WORD, 1)[1].strip(" ,.")
            if not command:
                self.root.after(0, lambda: self.status_var.set("Yes?"))
                try:
                    command = voice.listen(timeout=8).lower().strip()
                except Exception:
                    command = ""
            if command and self.hf_on:
                self.root.after(0, self.send, command)

    # ------------------------------------------------------------ phone link and app
    def _poll_link(self):
        try:
            import config
            if config.TOKEN_FILE.exists():
                token = config.TOKEN_FILE.read_text(encoding="utf-8").strip()
                host = "127.0.0.1"
                try:
                    import server
                    host = server.lan_address()
                except Exception:
                    pass
                url = "http://%s:%d/?token=%s" % (host, config.WEB_PORT, token)
                if url != self.link_url:
                    self.link_url = url
                    self.link_var.set("Phone link: " + url)
        except Exception:
            pass
        self.root.after(2000, self._poll_link)

    def open_settings(self):
        """Settings window inside Jarvis: your name, city, voice, always listen and a Call phone button."""
        tk = self.tk
        win = tk.Toplevel(self.root)
        win.title("Jarvis Settings")
        win.configure(bg=BG)
        win.geometry("420x470")
        tk.Label(win, text="Jarvis Settings", bg=BG, fg=TEXT, font=("Segoe UI", 16, "bold")).pack(pady=(14, 8))
        form = tk.Frame(win, bg=BG)
        form.pack(fill="x", padx=18, pady=(0, 6))
        old_name, old_city = "", ""
        try:
            import assistant
            for line in assistant.recall("").splitlines():
                low = line.lower()
                if "the user's name is " in low:
                    old_name = line.split(" is ", 1)[1].strip()
                elif "the user lives in " in low:
                    old_city = line.split(" lives in ", 1)[1].strip()
        except Exception:
            pass
        tk.Label(form, text="Your name", bg=BG, fg=MUTE, font=("Segoe UI", 10)).pack(anchor="w")
        name_entry = tk.Entry(form, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 11))
        name_entry.insert(0, old_name)
        name_entry.pack(fill="x", ipady=6, pady=(2, 10))
        tk.Label(form, text="Your city", bg=BG, fg=MUTE, font=("Segoe UI", 10)).pack(anchor="w")
        city_entry = tk.Entry(form, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 11))
        city_entry.insert(0, old_city)
        city_entry.pack(fill="x", ipady=6, pady=(2, 10))
        voice_var = tk.BooleanVar(value=self.voice_on)
        tk.Checkbutton(form, text="Speak replies out loud", variable=voice_var, bg=BG, fg=TEXT, selectcolor=PANEL,
                       activebackground=BG, activeforeground=TEXT, anchor="w").pack(fill="x", anchor="w")
        hf_var = tk.BooleanVar(value=bool(self.hf_var.get()))
        tk.Checkbutton(form, text="Always listen (say 'Jarvis' then your request)", variable=hf_var, bg=BG, fg=TEXT,
                       selectcolor=PANEL, activebackground=BG, activeforeground=TEXT, anchor="w").pack(fill="x", anchor="w")
        online = False
        try:
            import phone
            online = phone.online()
        except Exception:
            pass
        pc_num, mob_num = "", ""
        try:
            import jarvis_numbers
            pc_num = jarvis_numbers.pc_number()
        except Exception:
            pass
        try:
            import phone
            mob_num = phone.number()
        except Exception:
            pass
        num_text = "Jarvis PC number: " + (pc_num or "not ready") + "\nJarvis Mobile number: " + (mob_num or "connect your phone to see it")
        tk.Label(form, text=num_text, bg=BG, fg=TEXT, font=("Segoe UI", 10), justify="left").pack(anchor="w", pady=(10, 2))
        tk.Label(form, text="These in-app numbers are given to you by themselves. Real phone lines need a paid phone service.",
                 bg=BG, fg=MUTE, font=("Segoe UI", 9), wraplength=380, justify="left").pack(anchor="w", pady=(0, 4))
        tk.Label(form, text="Phone: " + ("connected" if online else "not connected") + "  |  Uncensored mode: On (refuses only real harm)",
                 bg=BG, fg=MUTE, font=("Segoe UI", 9), wraplength=380, justify="left").pack(anchor="w", pady=(6, 4))

        def save():
            nm = name_entry.get().strip()
            ct = city_entry.get().strip()
            try:
                import assistant
                if nm:
                    assistant.remember("The user's name is " + nm)
                if ct:
                    assistant.remember("The user lives in " + ct)
            except Exception:
                pass
            if bool(voice_var.get()) != self.voice_on:
                self.toggle_voice()
            if bool(hf_var.get()) != bool(self.hf_var.get()):
                self.hf_var.set(bool(hf_var.get()))
                self.toggle_hands_free()
            win.destroy()
            self.status_var.set("Settings saved")
            self._append("Jarvis", "Settings saved.")

        row = tk.Frame(win, bg=BG)
        row.pack(fill="x", padx=18, pady=12)
        self._button(row, "Save", save, bg=PURPLE, fg="#ffffff").pack(side="left")
        self._button(row, "Call my phone", lambda: self.call_phone_dialog(win)).pack(side="left", padx=8)
        self._button(row, "Close", win.destroy).pack(side="right")

    def call_phone_dialog(self, parent=None):
        from tkinter import simpledialog
        msg = simpledialog.askstring("Call my phone", "What should Jarvis say on your phone?",
                                     initialvalue="Jarvis is calling you.", parent=parent or self.root)
        if msg is None:
            return
        self.call_phone(msg)

    def call_phone(self, message):
        """Call the phone (in memory only, nothing saved to disk) and speak the message there."""
        message = str(message or "").strip() or "Jarvis is calling you."
        self.status_var.set("Calling your phone...")
        self._append("Jarvis", "Calling your phone: " + message)

        def work():
            result = {}
            try:
                import phone
                result = phone.phone_call(message)
            except Exception as exc:
                result = {"error": str(exc)}
            ok = isinstance(result, dict) and not result.get("error")
            err = result.get("error") if isinstance(result, dict) else ""
            text = "Call sent. Your phone is ringing." if ok else ("Call failed: " + str(err or "the phone did not answer."))
            self.root.after(0, self._call_done, text)

        threading.Thread(target=work, daemon=True).start()

    def _call_done(self, text):
        self.status_var.set("Ready")
        self._append("Jarvis", text)

    def open_app(self):
        url = self.link_url
        if not url:
            try:
                import config
                url = "http://127.0.0.1:%d/" % config.WEB_PORT
            except Exception:
                url = "http://127.0.0.1:8765/"
        try:
            webbrowser.open(url)
        except Exception:
            pass
        self.status_var.set("Opened the full Jarvis app in your browser")

    def copy_link(self):
        if not self.link_url:
            self.status_var.set("The phone link is still starting.")
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.link_url)
            self.status_var.set("Phone link copied. Paste it in the Jarvis Mobile app Settings > PC link.")
        except Exception:
            pass

    # ------------------------------------------------------------ animation
    def _animate(self):
        """Smooth glowing orb, like the other Jarvis builds.

        A soft glass orb with a bright core, segmented rings turning
        around it, a tick dial, and a circular waveform that dances
        while Jarvis listens/speaks/thinks. One big state word under it
        (READY / LISTENING / SPEAKING / THINKING) stays easy to read.
        """
        speeds = {"thinking": 0.16, "speaking": 0.11, "listening": 0.09}
        self.phase += speeds.get(self.state, 0.045)
        c = self.canvas
        W = max(c.winfo_width(), 380)
        H = max(c.winfo_height(), 320)
        frame = render_orb_frame(W, H, self.phase, self.state)
        c.delete("all")
        if frame is not None:
            try:
                from PIL import ImageTk
                self._orb_photo = ImageTk.PhotoImage(frame)
                c.create_image(0, 0, anchor="nw", image=self._orb_photo)
                self.root.after(50, self._animate)
                return
            except Exception:
                pass
        # Fallback if Pillow is missing: simple smooth circles + word.
        import math
        cx, cy = W / 2, (H - 56) / 2
        R = min(W, H - 56) * 0.30
        for f, col in ((1.6, "#04263d"), (1.3, "#063a5c"), (1.0, "#0a6aa8"),
                       (0.7, "#27c4ff"), (0.38, "#bff1ff"), (0.2, "#ffffff")):
            r = R * f
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=col, outline="")
        for radius_f, spans, _w in orb_ring_segments(self.phase):
            rr = R * radius_f
            for start, end in spans:
                c.create_arc(cx - rr, cy - rr, cx + rr, cy + rr,
                             start=-start, extent=-(end - start),
                             style="arc", outline="#56c8ff", width=4)
        word = {"calm": "READY", "listening": "LISTENING",
                "speaking": "SPEAKING", "thinking": "THINKING"}.get(self.state, "READY")
        c.create_text(cx, H - 28, text=word, fill="#eafaff", font=("Segoe UI", 28, "bold"))
        self.root.after(50, self._animate)


def run():
    import sys
    from pathlib import Path
    enable_crisp_dpi()  # before any window: crisp on scaled Windows displays
    import tkinter as tk
    root = tk.Tk()
    try:  # match Tk font scaling to the real display DPI
        dpi = root.winfo_fpixels("1i")
        if dpi > 0:
            root.tk.call("tk", "scaling", dpi / 72.0)
    except Exception:
        pass
    try:
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        icon = base / "web" / "icon.png"
        if icon.exists():
            img = tk.PhotoImage(file=str(icon))
            root.iconphoto(True, img)
            root._jarvis_icon = img
    except Exception:
        pass
    JarvisWindow(root)
    root.mainloop()
