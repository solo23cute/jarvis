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
        """Fully holographic animated ball: a real rotating 3D sphere.

        Wireframe latitude/longitude lines and glowing particles wrap a
        full sphere that spins in 3D (far side dim, near side bright),
        with tilted orbit rings circling it, a bright core, and a scan
        sweep. It pulses while listening/speaking, spins faster while
        thinking, and shows one big state word (READY / LISTENING /
        SPEAKING / THINKING) so it is easy to read at a glance.
        """
        import math
        speeds = {"thinking": 0.16, "speaking": 0.11, "listening": 0.09}
        self.phase += speeds.get(self.state, 0.045)
        c = self.canvas
        c.delete("all")
        W = max(c.winfo_width(), 380)
        H = max(c.winfo_height(), 320)
        cx, cy = W / 2, (H - 56) / 2
        S = max(0.7, min(W, H - 56) / 340.0)  # hologram scale, grows with window
        pulse = 0.5 + 0.5 * math.sin(self.phase * 6)
        energy = {"listening": 0.8, "speaking": 1.0, "thinking": 0.55}.get(self.state, 0.3)
        R = (106 + energy * 9 * pulse) * S  # sphere radius
        spin = self.phase
        tilt = 0.42 + 0.10 * math.sin(self.phase * 0.7)  # gentle wobble

        def project(x, y, z, scale=R):
            persp = 1.0 + 0.16 * z  # near side a little bigger: 3D feel
            return cx + x * scale * persp, cy + y * scale * persp

        # soft glow halo behind the ball
        for r, col in ((R * 1.55, "#02182b"), (R * 1.32, "#04263d"), (R * 1.12, "#063a5c")):
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=col, outline="")
        # orbit rings behind the sphere first (far half), front half later
        rings = [(spin * 1.4, 1.15, 1.42, "#27c4ff", 4), (-spin * 1.1, 1.95, 1.58, "#19bfff", 3),
                 (spin * 0.8, 0.55, 1.74, "#0e7fb8", 2)]
        ring_pts = []
        for rspin, rtilt, rr, col, width in rings:
            pts = [project(x, y, z) + (z,) for x, y, z in hologram_orbit_ring(rspin, rtilt, rr)]
            ring_pts.append((pts, col, max(2, int(width * S))))
            for (x1, y1, z1), (x2, y2, z2) in zip(pts, pts[1:]):
                if z1 + z2 < 0:
                    c.create_line(x1, y1, x2, y2, fill=col, width=max(2, int(width * S)))
        # sphere body: translucent-looking layered disc + rim
        c.create_oval(cx - R, cy - R, cx + R, cy + R, fill="#04334f", outline="#27c4ff",
                      width=max(2, int(3 * S)))
        c.create_oval(cx - R * 0.82, cy - R * 0.82, cx + R * 0.82, cy + R * 0.82,
                      fill="#064a73", outline="")
        c.create_oval(cx - R * 0.55, cy - R * 0.55, cx + R * 0.55, cy + R * 0.55,
                      fill="#0a6aa8", outline="")
        # wireframe: far side dim teal, near side bright cyan
        for line in hologram_wireframe(spin, tilt):
            pts = [project(x, y, z) + (z,) for x, y, z in line]
            for (x1, y1, z1), (x2, y2, z2) in zip(pts, pts[1:]):
                near = z1 + z2 >= 0
                c.create_line(x1, y1, x2, y2,
                              fill="#7fe3ff" if near else "#0e5a86",
                              width=max(2, int((2.4 if near else 1.6) * S)))
        # glowing particles riding the sphere surface
        for x, y, z in hologram_sphere_points(170, spin * 1.0, tilt):
            px, py = project(x, y, z)
            pr = max(1.2, (1.6 + 2.6 * (z + 1) / 2) * S)
            col = "#eafaff" if z > 0.45 else "#9fe8ff" if z > -0.2 else "#1288bd"
            c.create_oval(px - pr, py - pr, px + pr, py + pr, fill=col, outline="")
        # bright core with pulse
        core = (14 + energy * 8 * pulse) * S
        c.create_oval(cx - core * 1.9, cy - core * 1.9, cx + core * 1.9, cy + core * 1.9,
                      fill="#27c4ff", outline="")
        c.create_oval(cx - core, cy - core, cx + core, cy + core,
                      fill="#eafaff", outline="#bff1ff", width=max(2, int(3 * S)))
        # hologram scan sweep travelling down the ball
        scan_y = cy - R + ((self.phase * 0.55) % 1.0) * 2 * R
        half = math.sqrt(max(0.0, R * R - (scan_y - cy) ** 2))
        if half > 4:
            c.create_line(cx - half, scan_y, cx + half, scan_y, fill="#bff1ff",
                          width=max(2, int(2.5 * S)))
        # orbit rings: near half in front of the ball
        for pts, col, width in ring_pts:
            for (x1, y1, z1), (x2, y2, z2) in zip(pts, pts[1:]):
                if z1 + z2 >= 0:
                    c.create_line(x1, y1, x2, y2, fill=col, width=width)
        # sparkles orbiting outside the ball
        for i in range(18):
            a = self.phase * (1.6 if i % 2 else -1.1) + i * (math.pi * 2 / 18)
            rr = R * (1.55 + (i % 3) * 0.16)
            px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.62
            pr = max(2.0, 3.4 * S)
            c.create_oval(px - pr, py - pr, px + pr, py + pr, fill="#bff1ff", outline="")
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
