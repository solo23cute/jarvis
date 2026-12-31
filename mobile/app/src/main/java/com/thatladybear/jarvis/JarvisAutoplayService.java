package com.thatladybear.jarvis;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.MotionEvent;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Random;
import java.util.Set;

/**
 * Jarvis game autoplay for SINGLE-PLAYER / offline games only.
 * - Runs only after the user turns this service on in Android Accessibility settings
 *   and starts a session in Jarvis with a chosen length (1 minute to 2 hours).
 * - Learns each game: visible words, buttons that changed the screen, safe tap spots.
 *   Profiles persist per package in SharedPreferences.
 * - A red STOP button overlays the game for the whole session.
 * - Refuses online / multiplayer / ranked / competitive play (no cheating), and never
 *   taps buy / pay / delete / login / password controls.
 */
public class JarvisAutoplayService extends AccessibilityService {
    static JarvisAutoplayService instance;

    private static final Set<String> BLOCKED_WORDS = new HashSet<>(Arrays.asList(
            "buy", "pay", "purchase", "checkout", "delete", "login", "log in", "sign in",
            "password", "subscribe", "premium", "gem pack", "coin pack", "uninstall"));
    private static final Set<String> ONLINE_WORDS = new HashSet<>(Arrays.asList(
            "multiplayer", "ranked", "leaderboard match", "pvp", "battle royale",
            "play online", "online match", "versus players", "competitive"));
    private static final String[] GOOD_WORDS = {
            "play", "start", "next", "continue", "level", "go", "tap to", "collect",
            "claim free", "ok", "yes", "retry", "again", "resume", "begin"};

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Random random = new Random();
    private WindowManager wm;
    private Button stopButton;
    private boolean running = false;
    private long endAt = 0;
    private String style = "active";
    private String currentPackage = "";
    private String lastScreenWords = "";
    private int taps = 0, learnedButtons = 0;
    private final List<String> sessionNotes = new ArrayList<>();
    /* ----- Jarvis Agent: games first, apps too (Mika-style, original code) ----- */
    private LinearLayout capsule;
    private TextView capsuleStatus;
    private boolean capsuleExpanded = false;
    private boolean agentRunning = false;
    private String agentGoal = "";
    private final List<String> agentSteps = new ArrayList<>();
    private int agentStepIndex = 0, agentMaxSteps = 20;
    private boolean agentApprovedRisky = false;
    private static final String[] BLOCKED_PACKAGES = {
            "bank", "paypal", "venmo", "cashapp", "cash.app", "chase", "wellsfargo",
            "capitalone", "bankofamerica", "citi", "usbank", "pnc", "tdbank",
            "coinbase", "robinhood", "wallet", "authenticator"};
    private static final String[] RISKY_WORDS = {
            "buy", "pay", "purchase", "checkout", "send", "delete", "login",
            "log in", "sign in", "password", "subscribe", "transfer", "confirm order",
            "place order", "complete order", "confirm purchase", "buy now", "pay now", "order now"};

    @Override public void onServiceConnected() { instance = this; wm = (WindowManager) getSystemService(WINDOW_SERVICE); }
    @Override public void onInterrupt() { stopSession("Autoplay interrupted."); }
    @Override public boolean onUnbind(Intent intent) { stopSession("Autoplay permission turned off."); hideCapsule(); instance = null; return super.onUnbind(intent); }
    @Override public void onAccessibilityEvent(AccessibilityEvent event) {
        if (event != null && event.getPackageName() != null)
            currentPackage = event.getPackageName().toString();
    }

    static boolean isReady() { return instance != null; }
    static String status() {
        if (instance == null) return "Permission needed: tap “Turn on permission”, then turn on Jarvis Autoplay in Accessibility settings.";
        return instance.running ? "Autoplay running. Tap STOP on screen to end it."
                : "Permission on. Autoplay ready — pick a game and a length, then Start.";
    }

    /** Called from MainActivity after the user confirms in Jarvis. */
    String startSession(String gameName, int minutes, String playStyle) {
        if (running) return "Autoplay is already running. Tap STOP first.";
        final int sessionMinutes = Math.max(1, Math.min(minutes, 120));
        minutes = sessionMinutes;
        style = playStyle == null ? "active" : playStyle;
        running = true; taps = 0; learnedButtons = 0; sessionNotes.clear();
        endAt = System.currentTimeMillis() + minutes * 60000L;
        showStopButton();
        handler.postDelayed(this::step, 2500);
        handler.postDelayed(() -> { if (running) stopSession("Autoplay finished (" + sessionMinutes + " minutes). Learned " + learnedButtons + " buttons, " + taps + " taps."); },
                sessionMinutes * 60000L);
        return "Autoplay started for " + gameName + " (" + minutes + " min, " + style + "). STOP button is on screen.";
    }

    void stopSession(String message) {
        if (!running && stopButton == null) return;
        running = false;
        handler.removeCallbacksAndMessages(null);
        hideStopButton();
        saveProfile(message);
        notifyJarvis(message);
    }

    private void step() {
        if (!running) return;
        if (System.currentTimeMillis() >= endAt) { stopSession("Autoplay session complete."); return; }
        AccessibilityNodeInfo root = getRootInActiveWindow();
        List<AccessibilityNodeInfo> nodes = new ArrayList<>();
        String words = collect(root, nodes).toLowerCase(Locale.ROOT);

        for (String bad : ONLINE_WORDS) {
            if (words.contains(bad)) {
                stopSession("Stopped: this looks like online/competitive play (“" + bad + "”). Jarvis only autoplays single-player games — no cheating.");
                return;
            }
        }
        boolean changed = !words.equals(lastScreenWords);
        if (changed && !lastScreenWords.isEmpty()) learnedButtons++;
        lastScreenWords = words;
        if (!currentPackage.isEmpty()) sessionNotes.add(currentPackage);

        AccessibilityNodeInfo target = chooseTarget(nodes);
        if (target != null) {
            android.graphics.Rect r = new android.graphics.Rect();
            target.getBoundsInScreen(r);
            tap(r.centerX(), r.centerY());
            CharSequence label = target.getText() != null ? target.getText() : target.getContentDescription();
            if (label != null) rememberButton(label.toString());
        } else if (!"gentle".equals(style)) {
            // Explore: tap / swipe in the play area, away from edges and the STOP button.
            int w = getResources().getDisplayMetrics().widthPixels;
            int h = getResources().getDisplayMetrics().heightPixels;
            if (random.nextInt(3) == 0) swipe(w / 2, (int) (h * 0.7), w / 2 + (random.nextBoolean() ? 220 : -220), (int) (h * 0.55));
            else tap((int) (w * (0.25 + random.nextFloat() * 0.5)), (int) (h * (0.35 + random.nextFloat() * 0.4)));
        }
        setCapsuleStatus("Playing · " + taps + " taps · ■ to stop");
        long delay = "learn".equals(style) ? 3500 : 1600 + random.nextInt(1400);
        handler.postDelayed(this::step, delay);
    }

    private String collect(AccessibilityNodeInfo node, List<AccessibilityNodeInfo> out) {
        if (node == null || node.isPassword()) return "";
        StringBuilder sb = new StringBuilder();
        CharSequence text = node.getText();
        CharSequence desc = node.getContentDescription();
        if (text != null) sb.append(text).append(' ');
        if (desc != null) sb.append(desc).append(' ');
        if (node.isClickable() && node.isEnabled()) out.add(node);
        for (int i = 0; i < node.getChildCount(); i++) sb.append(collect(node.getChild(i), out));
        return sb.toString();
    }

    private AccessibilityNodeInfo chooseTarget(List<AccessibilityNodeInfo> nodes) {
        AccessibilityNodeInfo best = null; int bestScore = -1;
        Set<String> known = knownButtons();
        for (AccessibilityNodeInfo n : nodes) {
            CharSequence cs = n.getText() != null ? n.getText() : n.getContentDescription();
            if (cs == null) continue;
            String label = cs.toString().toLowerCase(Locale.ROOT).trim();
            if (label.isEmpty()) continue;
            boolean blocked = false;
            for (String b : BLOCKED_WORDS) if (label.contains(b)) { blocked = true; break; }
            if (blocked) continue;
            int score = 0;
            for (String g : GOOD_WORDS) if (label.contains(g)) score += 3;
            if (known.contains(label)) score += 2; // learned: this button worked before
            if (score > bestScore) { bestScore = score; best = n; }
        }
        return bestScore > 0 ? best : null;
    }

    private void tap(int x, int y) {
        taps++;
        Path p = new Path(); p.moveTo(x, y);
        GestureDescription g = new GestureDescription.Builder()
                .addStroke(new GestureDescription.StrokeDescription(p, 0, 90)).build();
        dispatchGesture(g, null, null);
    }
    private void swipe(int x1, int y1, int x2, int y2) {
        taps++;
        Path p = new Path(); p.moveTo(x1, y1); p.lineTo(x2, y2);
        GestureDescription g = new GestureDescription.Builder()
                .addStroke(new GestureDescription.StrokeDescription(p, 0, 260)).build();
        dispatchGesture(g, null, null);
    }

    /* ----- learning profiles (per game package) ----- */
    private SharedPreferences prefs() { return getSharedPreferences("jarvis_autoplay", Context.MODE_PRIVATE); }
    private String profileKey() { return "profile_" + (currentPackage.isEmpty() ? "unknown" : currentPackage); }
    private Set<String> knownButtons() {
        Set<String> set = new HashSet<>();
        try {
            JSONObject o = new JSONObject(prefs().getString(profileKey(), "{}"));
            JSONArray a = o.optJSONArray("buttons");
            if (a != null) for (int i = 0; i < a.length(); i++) set.add(a.optString(i));
        } catch (Exception ignored) { }
        return set;
    }
    private void rememberButton(String label) {
        try {
            JSONObject o = new JSONObject(prefs().getString(profileKey(), "{}"));
            JSONArray a = o.optJSONArray("buttons");
            if (a == null) a = new JSONArray();
            String clean = label.toLowerCase(Locale.ROOT).trim();
            boolean exists = false;
            for (int i = 0; i < a.length(); i++) if (clean.equals(a.optString(i))) exists = true;
            if (!exists && a.length() < 60) a.put(clean);
            o.put("buttons", a);
            prefs().edit().putString(profileKey(), o.toString()).apply();
        } catch (Exception ignored) { }
    }
    private void saveProfile(String message) {
        try {
            JSONObject o = new JSONObject(prefs().getString(profileKey(), "{}"));
            o.put("sessions", o.optInt("sessions") + 1);
            o.put("totalTaps", o.optInt("totalTaps") + taps);
            o.put("lastNote", message);
            AgentStore.addHistory(this, "game", "Autoplay: " + profileKey().replace("profile_", ""), message);
            AgentStore.addSkill(this, "Play " + profileKey().replace("profile_", ""),
                    "Buttons that worked: " + knownButtons() + ". Sessions: " + o.optInt("sessions")
                    + ", total taps: " + o.optInt("totalTaps") + ".");
            prefs().edit().putString(profileKey(), o.toString()).apply();
        } catch (Exception ignored) { }
    }
    private void notifyJarvis(String message) {
        Intent i = new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP)
                .putExtra("autoplay_event", message);
        try { startActivity(i); } catch (Exception ignored) { }
    }

    /* ----- always-visible STOP control ----- */
    private void showStopButton() {
        if (stopButton != null || wm == null) return;
        stopButton = new Button(this);
        stopButton.setText("■ STOP");
        stopButton.setTextColor(Color.WHITE);
        stopButton.setBackgroundColor(0xFFB00000);
        stopButton.setOnClickListener(v -> stopSession("Autoplay stopped by you. Learned " + learnedButtons + " buttons, " + taps + " taps."));
        int type = Build.VERSION.SDK_INT >= 26
                ? WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;
        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
                type, WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT);
        lp.gravity = Gravity.TOP | Gravity.END;
        lp.x = 16; lp.y = 90;
        try { wm.addView(stopButton, lp); } catch (Exception ignored) { stopButton = null; }
    }
    private void hideStopButton() {
        if (stopButton != null && wm != null) {
            try { wm.removeView(stopButton); } catch (Exception ignored) { }
            stopButton = null;
        }
    }

    /* ================= Jarvis Agent (games first, apps too) =================
       Floating capsule over games/apps, ask-about-this-screen (visible text only,
       no hidden screen capture), hold-to-talk, step-limited app tasks, blocked
       banking/payment apps, ask-before buy/pay/send/delete/login. */
    boolean isBlockedPackage(String pkg) {
        if (pkg == null) return false;
        String p = pkg.toLowerCase(Locale.ROOT);
        for (String b : BLOCKED_PACKAGES) if (p.contains(b)) return true;
        for (String b : AgentStore.blockedApps(this).split(",")) {
            String t = b.trim().toLowerCase(Locale.ROOT);
            if (!t.isEmpty() && p.contains(t)) return true;
        }
        return false;
    }

    /** Visible words on the current screen (accessibility text only). */
    String screenText() {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        List<AccessibilityNodeInfo> nodes = new ArrayList<>();
        String words = collect(root, nodes).trim();
        if (words.length() > 4000) words = words.substring(0, 4000);
        return words;
    }
    String screenPackage() { return currentPackage; }

    void showCapsule() {
        if (capsule != null || wm == null) { setCapsuleStatus(capsuleStatus == null ? "Jarvis ready" : capsuleStatus.getText().toString()); return; }
        capsule = new LinearLayout(this);
        capsule.setOrientation(LinearLayout.HORIZONTAL);
        capsule.setBackgroundColor(0xE6120202);
        capsule.setPadding(10, 8, 10, 8);
        Button bear = capsuleButton("🐻 Jarvis");
        bear.setOnClickListener(v -> { capsuleExpanded = !capsuleExpanded; refreshCapsule(); });
        capsule.addView(bear);
        capsuleStatus = new TextView(this);
        capsuleStatus.setText("Ready");
        capsuleStatus.setTextColor(0xFFFFE9E6);
        capsuleStatus.setPadding(8, 10, 8, 10);
        capsule.addView(capsuleStatus);
        Button ask = capsuleButton("Ask screen");
        ask.setOnClickListener(v -> askAboutScreen());
        ask.setTag("extra"); capsule.addView(ask);
        Button read = capsuleButton("🔊 Read");
        read.setOnClickListener(v -> openJarvis("screen_read", "1"));
        read.setTag("extra"); capsule.addView(read);
        Button doit = capsuleButton("✅ Do it");
        doit.setOnClickListener(v -> openJarvis("screen_do", "1"));
        doit.setTag("extra"); capsule.addView(doit);
        Button point = capsuleButton("👉 Point");
        point.setOnClickListener(v -> openJarvis("screen_point", "1"));
        point.setTag("extra"); capsule.addView(point);
        Button talk = capsuleButton("🎙 Hold");
        talk.setTag("extra");
        talk.setOnTouchListener((v, e) -> {
            if (e.getAction() == MotionEvent.ACTION_DOWN) setCapsuleStatus("Listening… release to send");
            if (e.getAction() == MotionEvent.ACTION_UP) openJarvis("voice", "1");
            return true;
        });
        capsule.addView(talk);
        Button stop = capsuleButton("■ STOP");
        stop.setBackgroundColor(0xFFB00000);
        stop.setOnClickListener(v -> { stopAgentTask("Stopped by you."); stopSession("Stopped by you from the capsule."); });
        capsule.addView(stop);
        refreshCapsule();
        int type = Build.VERSION.SDK_INT >= 26
                ? WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;
        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
                type, WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT);
        lp.gravity = Gravity.TOP | Gravity.START;
        lp.x = 12; lp.y = 90;
        try { wm.addView(capsule, lp); } catch (Exception ignored) { capsule = null; }
    }
    private Button capsuleButton(String label) {
        Button b = new Button(this);
        b.setText(label); b.setTextColor(Color.WHITE);
        b.setBackgroundColor(0xFF7A1010);
        return b;
    }
    private void refreshCapsule() {
        if (capsule == null) return;
        for (int i = 0; i < capsule.getChildCount(); i++) {
            View v = capsule.getChildAt(i);
            if ("extra".equals(v.getTag())) v.setVisibility(capsuleExpanded ? View.VISIBLE : View.GONE);
        }
    }
    void hideCapsule() {
        if (capsule != null && wm != null) {
            try { wm.removeView(capsule); } catch (Exception ignored) { }
            capsule = null; capsuleStatus = null;
        }
    }
    void setCapsuleStatus(String text) {
        if (capsuleStatus != null) capsuleStatus.setText(text);
    }
    private void askAboutScreen() {
        if (isBlockedPackage(currentPackage)) {
            setCapsuleStatus("Blocked app — Jarvis won't read this screen.");
            return;
        }
        String text = screenText();
        Intent i = new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP)
                .putExtra("screen_text", text)
                .putExtra("screen_package", currentPackage);
        try { startActivity(i); } catch (Exception ignored) { }
    }
    private void openJarvis(String key, String value) {
        Intent i = new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP)
                .putExtra(key, value);
        try { startActivity(i); } catch (Exception ignored) { }
    }

    /** Step-limited app task: tap the named buttons in order. Games use autoplay;
        this is the secondary app-operation path with the same safety gates. */
    String runAgentTask(String goal, String stepsJson, int maxSteps, boolean approvedRisky) {
        if (agentRunning || running) return "Jarvis is already working. Tap ■ STOP first.";
        agentSteps.clear();
        try {
            JSONArray a = new JSONArray(stepsJson == null ? "[]" : stepsJson);
            for (int i = 0; i < a.length(); i++) agentSteps.add(a.optString(i));
        } catch (Exception e) { return "Could not read those steps."; }
        if (agentSteps.isEmpty()) return "Give Jarvis at least one button to tap, like: Search, then Play.";
        agentGoal = goal == null ? "App task" : goal;
        agentMaxSteps = Math.max(1, Math.min(maxSteps, 30));
        agentApprovedRisky = approvedRisky;
        agentStepIndex = 0; agentRunning = true;
        showCapsule();
        setCapsuleStatus("Working: " + agentGoal);
        handler.postDelayed(this::agentStep, 1500);
        return "Working on: " + agentGoal + " (" + agentSteps.size() + " steps, limit "
                + agentMaxSteps + "). ■ STOP is on screen.";
    }
    private void agentStep() {
        if (!agentRunning) return;
        if (agentStepIndex >= agentSteps.size() || agentStepIndex >= agentMaxSteps) {
            finishAgentTask(agentStepIndex >= agentSteps.size()
                    ? "Done: " + agentGoal + " (" + agentStepIndex + " steps)."
                    : "Stopped at the step limit (" + agentMaxSteps + ") for: " + agentGoal);
            return;
        }
        if (isBlockedPackage(currentPackage)) {
            finishAgentTask("Stopped: " + currentPackage
                    + " is a blocked banking/payment app. Jarvis never operates those.");
            return;
        }
        String wanted = agentSteps.get(agentStepIndex).toLowerCase(Locale.ROOT).trim();
        boolean risky = false;
        for (String r : RISKY_WORDS) if (wanted.contains(r)) risky = true;
        if (risky && !agentApprovedRisky) {
            finishAgentTask("Paused before “" + agentSteps.get(agentStepIndex)
                    + "” — Jarvis asks before buy/pay/send/delete/login. Approve it in Jarvis to continue.");
            return;
        }
        AccessibilityNodeInfo root = getRootInActiveWindow();
        List<AccessibilityNodeInfo> nodes = new ArrayList<>();
        collect(root, nodes);
        AccessibilityNodeInfo found = null;
        for (AccessibilityNodeInfo n : nodes) {
            CharSequence cs = n.getText() != null ? n.getText() : n.getContentDescription();
            if (cs != null && cs.toString().toLowerCase(Locale.ROOT).contains(wanted)) { found = n; break; }
        }
        if (found == null) {
            finishAgentTask("Stopped: could not find a “" + agentSteps.get(agentStepIndex)
                    + "” button on this screen. Steps done: " + agentStepIndex + ".");
            return;
        }
        android.graphics.Rect r = new android.graphics.Rect();
        found.getBoundsInScreen(r);
        tap(r.centerX(), r.centerY());
        agentStepIndex++;
        setCapsuleStatus("Step " + agentStepIndex + "/" + agentSteps.size() + ": " + agentGoal);
        handler.postDelayed(this::agentStep, 1400);
    }
    private void finishAgentTask(String message) {
        agentRunning = false;
        setCapsuleStatus(message.length() > 42 ? message.substring(0, 42) + "…" : message);
        AgentStore.addHistory(this, "app", agentGoal, message);
        if (message.startsWith("Done:"))
            AgentStore.addSkill(this, agentGoal, "Steps that worked: " + agentSteps);
        Intent i = new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP)
                .putExtra("agent_event", message);
        try { startActivity(i); } catch (Exception ignored) { }
    }
    void stopAgentTask(String message) {
        if (!agentRunning) return;
        agentRunning = false;
        AgentStore.addHistory(this, "app", agentGoal, message);
        setCapsuleStatus(message);
    }
    /* ----- screen buddy: point/circle/arrow annotations, type, navigate.
       Screenshot/reading only when Solo asks; sensitive taps ask first in
       the Jarvis UI; blocked banking/payment apps are never operated. ----- */
    private android.view.View annotationView;
    String annotate(String label) {
        if (isBlockedPackage(currentPackage))
            return "Blocked app — Jarvis will not point at or operate this screen.";
        AccessibilityNodeInfo root = getRootInActiveWindow();
        List<AccessibilityNodeInfo> nodes = new ArrayList<>();
        collect(root, nodes);
        String wanted = (label == null ? "" : label).toLowerCase(Locale.ROOT).trim();
        AccessibilityNodeInfo found = null;
        for (AccessibilityNodeInfo n : nodes) {
            CharSequence cs = n.getText() != null ? n.getText() : n.getContentDescription();
            if (cs != null && cs.toString().toLowerCase(Locale.ROOT).contains(wanted)) { found = n; break; }
        }
        if (found == null) return "I cannot find \u201c" + label + "\u201d on this screen, Solo.";
        android.graphics.Rect r = new android.graphics.Rect();
        found.getBoundsInScreen(r);
        showAnnotation(r, label);
        setCapsuleStatus("👉 " + label);
        return "Pointing at \u201c" + label + "\u201d — see the red circle and arrow, Solo.";
    }
    private void showAnnotation(final android.graphics.Rect target, final String label) {
        hideAnnotation();
        annotationView = new android.view.View(this) {
            @Override protected void onDraw(android.graphics.Canvas c) {
                super.onDraw(c);
                android.graphics.Paint ring = new android.graphics.Paint();
                ring.setStyle(android.graphics.Paint.Style.STROKE);
                ring.setStrokeWidth(10f); ring.setColor(0xFFFF2A2A); ring.setAntiAlias(true);
                c.drawRoundRect(new android.graphics.RectF(target.left - 14, target.top - 14,
                        target.right + 14, target.bottom + 14), 36f, 36f, ring);
                android.graphics.Paint arrow = new android.graphics.Paint();
                arrow.setStrokeWidth(12f); arrow.setColor(0xFFFF2A2A); arrow.setAntiAlias(true);
                float ax = Math.max(30, target.left - 130), ay = Math.max(60, target.top - 130);
                c.drawLine(ax, ay, target.left - 18, target.top - 18, arrow);
                c.drawLine(target.left - 18, target.top - 18, target.left - 62, target.top - 24, arrow);
                c.drawLine(target.left - 18, target.top - 18, target.left - 24, target.top - 62, arrow);
                android.graphics.Paint text = new android.graphics.Paint();
                text.setColor(0xFFFFFFFF); text.setTextSize(44f); text.setAntiAlias(true);
                text.setShadowLayer(6f, 0, 0, 0xFF000000);
                c.drawText("🐻 " + label, ax, Math.max(48, ay - 16), text);
            }
        };
        int type = Build.VERSION.SDK_INT >= 26
                ? WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;
        WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT,
                type, WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                        | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE,
                PixelFormat.TRANSLUCENT);
        try { wm.addView(annotationView, lp); } catch (Exception ignored) { annotationView = null; }
        handler.postDelayed(this::hideAnnotation, 6000);
    }
    void hideAnnotation() {
        if (annotationView != null && wm != null) {
            try { wm.removeView(annotationView); } catch (Exception ignored) { }
            annotationView = null;
        }
    }
    /** Dictation: type into the focused text field (never passwords). */
    String typeText(String text) {
        if (isBlockedPackage(currentPackage))
            return "Blocked app — Jarvis will not type here.";
        AccessibilityNodeInfo root = getRootInActiveWindow();
        AccessibilityNodeInfo focused = root == null ? null
                : root.findFocus(AccessibilityNodeInfo.FOCUS_INPUT);
        if (focused == null) return "Tap a text box first, Solo, then tell Jarvis what to type.";
        if (focused.isPassword()) return "That is a password box — Jarvis never types passwords.";
        android.os.Bundle args = new android.os.Bundle();
        args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,
                text == null ? "" : text);
        boolean ok = focused.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args);
        return ok ? "Typed it for you, Solo." : "I could not type in that box, Solo.";
    }
    String navigate(String where) {
        String w = (where == null ? "" : where).toLowerCase(Locale.ROOT);
        int action = w.contains("back") ? GLOBAL_ACTION_BACK
                : w.contains("recent") ? GLOBAL_ACTION_RECENTS
                : w.contains("notification") ? GLOBAL_ACTION_NOTIFICATIONS
                : GLOBAL_ACTION_HOME;
        return performGlobalAction(action) ? "Done, Solo." : "I could not do that, Solo.";
    }

    String agentStatus() {
        if (running) return "Playing a game now (" + taps + " taps). ■ STOP on screen ends it.";
        if (agentRunning) return "Working: " + agentGoal + " — step " + agentStepIndex + "/" + agentSteps.size() + ".";
        return "Agent ready. Capsule " + (capsule == null ? "hidden" : "on screen")
                + ". Games first; apps too. Blocked: banking/payment apps.";
    }
}
