package com.freebuff.jarvis;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Path;
import android.graphics.Rect;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.DisplayMetrics;
import android.view.Display;
import android.widget.Toast;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;

import java.util.ArrayList;
import java.util.LinkedHashSet;

/**
 * Lets Jarvis drive the phone: tap, swipe, tap by text, read the screen text, Back/Home/Recents,
 * type text, open apps and see the screen. It can also answer a ringing call when the user turns
 * on Auto-answer. The user turns this on once in Android Settings > Accessibility > Jarvis.
 */
public class JarvisAccessibilityService extends AccessibilityService {
    static volatile JarvisAccessibilityService instance;
    static volatile boolean autoAnswer = false;
    private static final String[] ANSWER_WORDS = {"answer", "answer call", "accept", "accept call", "pick up"};
    private static final String[] PLAY_BUTTONS = {"tap to play", "tap to start", "play now", "start game",
            "play", "start", "continue", "resume", "ok", "okay", "got it", "next", "skip", "claim",
            "accept", "allow", "no thanks", "not now", "maybe later", "close", "later"};
    private static final String[] REWARD_BUTTONS = {"claim all", "collect all", "claim reward", "claim now",
            "claim", "collect reward", "collect", "get reward", "redeem", "check in", "daily reward",
            "daily", "bonus", "spin", "watch ad", "open chest", "open pack", "open box", "award",
            "reward", "earn", "get"};
    private final Handler playHandler = new Handler(Looper.getMainLooper());
    private volatile boolean gamePlaying = false;
    private volatile boolean rewardMode = false;
    private final java.util.ArrayList<String> rewardPkgs = new java.util.ArrayList<>();
    private final java.util.ArrayList<String> rewardLabels = new java.util.ArrayList<>();
    private int rewardIndex = 0;
    private long rewardPerAppMs = 25000L;
    private volatile String playPkg = "";
    private volatile String playLabel = "";
    private volatile String lastPackage = "";
    private long playEndsAt = 0L;
    private int playStep = 0;
    private final Runnable playRunnable = new Runnable() {
        @Override
        public void run() {
            playStep();
        }
    };

    @Override
    public void onServiceConnected() {
        instance = this;
        try {
            autoAnswer = getSharedPreferences("jarvis", Context.MODE_PRIVATE).getBoolean("auto_answer", false);
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onDestroy() {
        stopPlayingNow(false, "");
        instance = null;
        super.onDestroy();
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        if (event == null) return;
        try {
            if (event.getPackageName() != null) lastPackage = event.getPackageName().toString();
        } catch (Exception ignored) {
        }
        if (!autoAnswer) return;
        try {
            int type = event.getEventType();
            if (type != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED && type != AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED) return;
            CharSequence pkg = event.getPackageName();
            String p = pkg == null ? "" : pkg.toString().toLowerCase();
            // Only act inside phone / dialer screens, so we never tap "Answer" in another app.
            if (!(p.contains("dialer") || p.contains("incall") || p.contains("telecom") || p.contains("phone"))) return;
            tryAnswer();
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onInterrupt() {
    }

    static boolean ready() {
        return instance != null;
    }

    boolean tap(int x, int y) {
        Path path = new Path();
        path.moveTo(x, y);
        GestureDescription.StrokeDescription stroke = new GestureDescription.StrokeDescription(path, 0, 60);
        return dispatchGesture(new GestureDescription.Builder().addStroke(stroke).build(), null, null);
    }

    boolean swipe(int x1, int y1, int x2, int y2, int ms) {
        Path path = new Path();
        path.moveTo(x1, y1);
        path.lineTo(x2, y2);
        int duration = Math.max(50, ms);
        GestureDescription.StrokeDescription stroke = new GestureDescription.StrokeDescription(path, 0, duration);
        return dispatchGesture(new GestureDescription.Builder().addStroke(stroke).build(), null, null);
    }

    boolean key(String name) {
        int action;
        switch (name.toLowerCase()) {
            case "home": action = GLOBAL_ACTION_HOME; break;
            case "recents": action = GLOBAL_ACTION_RECENTS; break;
            case "notifications": action = GLOBAL_ACTION_NOTIFICATIONS; break;
            case "quick_settings": action = GLOBAL_ACTION_QUICK_SETTINGS; break;
            case "lock":
                if (Build.VERSION.SDK_INT < 28) return false;
                action = GLOBAL_ACTION_LOCK_SCREEN; break;
            case "power":
                if (Build.VERSION.SDK_INT < 31) return false;
                action = GLOBAL_ACTION_POWER_DIALOG; break;
            default: action = GLOBAL_ACTION_BACK; break;
        }
        return performGlobalAction(action);
    }

    /** Find a visible node whose text or label matches, and click it (or tap its center). */
    boolean tapText(String text) {
        String q = text == null ? "" : text.trim().toLowerCase();
        if (q.isEmpty()) return false;
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return false;
        AccessibilityNodeInfo node = findNode(root, q, true);
        if (node == null) node = findNode(root, q, false);
        if (node == null) return false;
        AccessibilityNodeInfo cur = node;
        while (cur != null) {
            if (cur.isClickable() && cur.performAction(AccessibilityNodeInfo.ACTION_CLICK)) return true;
            cur = cur.getParent();
        }
        Rect r = new Rect();
        node.getBoundsInScreen(r);
        if (r.width() <= 0 || r.height() <= 0) return false;
        return tap(r.centerX(), r.centerY());
    }

    /** Answer a ringing call by tapping the Answer button. Best effort: labels differ by phone maker. */
    boolean tryAnswer() {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return false;
        for (String word : ANSWER_WORDS) {
            AccessibilityNodeInfo node = findNode(root, word, true);
            if (node == null) continue;
            AccessibilityNodeInfo cur = node;
            while (cur != null) {
                if (cur.isClickable() && cur.performAction(AccessibilityNodeInfo.ACTION_CLICK)) return true;
                cur = cur.getParent();
            }
            Rect r = new Rect();
            node.getBoundsInScreen(r);
            if (r.width() > 0 && r.height() > 0) return tap(r.centerX(), r.centerY());
        }
        return false;
    }

    private AccessibilityNodeInfo findNode(AccessibilityNodeInfo node, String q, boolean exact) {
        if (node == null) return null;
        CharSequence t = node.getText();
        CharSequence d = node.getContentDescription();
        String a = t == null ? "" : t.toString().trim().toLowerCase();
        String b = d == null ? "" : d.toString().trim().toLowerCase();
        if (exact) {
            if (a.equals(q) || b.equals(q)) return node;
        } else {
            if ((!a.isEmpty() && a.contains(q)) || (!b.isEmpty() && b.contains(q))) return node;
        }
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo found = findNode(node.getChild(i), q, exact);
            if (found != null) return found;
        }
        return null;
    }

    /** All visible words on the screen, so Jarvis can read what you see. */
    String screenText() {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return "";
        LinkedHashSet<String> words = new LinkedHashSet<>();
        collectText(root, words, 0);
        StringBuilder sb = new StringBuilder();
        for (String w : words) {
            if (sb.length() + w.length() > 1800) break;
            if (sb.length() > 0) sb.append(" | ");
            sb.append(w);
        }
        return sb.toString();
    }

    private void collectText(AccessibilityNodeInfo node, LinkedHashSet<String> out, int depth) {
        if (node == null || depth > 40 || out.size() > 160) return;
        CharSequence t = node.getText();
        CharSequence d = node.getContentDescription();
        if (t != null && t.toString().trim().length() > 0) out.add(t.toString().trim());
        if (d != null && d.toString().trim().length() > 0) out.add(d.toString().trim());
        for (int i = 0; i < node.getChildCount(); i++) collectText(node.getChild(i), out, depth + 1);
    }

    boolean typeText(String text) {
        AccessibilityNodeInfo node = findFocus(AccessibilityNodeInfo.FOCUS_INPUT);
        if (node == null) {
            // Try the first editable field on screen.
            AccessibilityNodeInfo root = getRootInActiveWindow();
            if (root != null) node = findEditable(root);
        }
        if (node == null) return false;
        Bundle args = new Bundle();
        args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text);
        return node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args);
    }

    private AccessibilityNodeInfo findEditable(AccessibilityNodeInfo node) {
        if (node == null) return null;
        if (node.isEditable()) return node;
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo found = findEditable(node.getChild(i));
            if (found != null) return found;
        }
        return null;
    }

    // ------------------------------------------------------------ play a game for the user

    /** Start playing the game with this package for a set number of seconds. */
    void startPlaying(final String pkg, final String label, final int seconds) {
        playHandler.post(new Runnable() {
            @Override
            public void run() {
                rewardMode = false;
                rewardPkgs.clear();
                rewardLabels.clear();
                rewardIndex = 0;
                gamePlaying = true;
                playPkg = pkg == null ? "" : pkg;
                playLabel = label == null ? "" : label;
                playStep = 0;
                playEndsAt = System.currentTimeMillis() + Math.max(10, Math.min(180, seconds)) * 1000L;
                playHandler.removeCallbacks(playRunnable);
                toast("Jarvis is playing " + (playLabel.isEmpty() ? "your game" : playLabel) + ". Open Jarvis and say stop playing to stop.");
                playHandler.postDelayed(playRunnable, 1900);
            }
        });
    }

    /** Open one award or reward app, claim what is visible and play its game for a set time. */
    void startReward(final String pkg, final String label, final int seconds) {
        playHandler.post(new Runnable() {
            @Override
            public void run() {
                rewardMode = true;
                rewardPkgs.clear();
                rewardLabels.clear();
                rewardPkgs.add(pkg == null ? "" : pkg);
                rewardLabels.add(label == null ? "" : label);
                rewardIndex = 0;
                rewardPerAppMs = Math.max(10, Math.min(180, seconds)) * 1000L;
                gamePlaying = true;
                startRewardCurrent(true);
            }
        });
    }

    /** Go through several award or reward apps one by one. */
    void startRewardQueue(final String[] pkgs, final String[] labels, final int secondsEach) {
        playHandler.post(new Runnable() {
            @Override
            public void run() {
                rewardMode = true;
                rewardPkgs.clear();
                rewardLabels.clear();
                if (pkgs != null) {
                    for (int i = 0; i < pkgs.length; i++) {
                        if (pkgs[i] == null || pkgs[i].isEmpty()) continue;
                        rewardPkgs.add(pkgs[i]);
                        rewardLabels.add(labels != null && i < labels.length && labels[i] != null ? labels[i] : pkgs[i]);
                    }
                }
                if (rewardPkgs.isEmpty()) {
                    gamePlaying = false;
                    return;
                }
                rewardIndex = 0;
                rewardPerAppMs = Math.max(10, Math.min(90, secondsEach)) * 1000L;
                gamePlaying = true;
                startRewardCurrent(true);
            }
        });
    }

    private void launchPkg(String pkg) {
        try {
            Intent i = getPackageManager().getLaunchIntentForPackage(pkg);
            if (i != null) {
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(i);
            }
        } catch (Exception ignored) {
        }
    }

    private void startRewardCurrent(boolean showToast) {
        if (!gamePlaying) return;
        if (rewardIndex >= rewardPkgs.size()) {
            stopPlayingNow(true, "I finished with the award apps.");
            return;
        }
        playPkg = rewardPkgs.get(rewardIndex);
        playLabel = rewardLabels.get(rewardIndex);
        playStep = 0;
        playEndsAt = System.currentTimeMillis() + rewardPerAppMs;
        playHandler.removeCallbacks(playRunnable);
        if (showToast) {
            String mode = rewardMode ? "Claiming awards in " : "Jarvis is playing ";
            toast(mode + (playLabel.isEmpty() ? "your app" : playLabel) + " for about " + (rewardPerAppMs / 1000) + " seconds. Say stop playing to stop.");
        }
        playHandler.postDelayed(playRunnable, rewardMode ? 2100 : 1900);
        if (rewardMode) launchPkg(playPkg);
    }

    void stopPlaying(final boolean tell) {
        playHandler.post(new Runnable() {
            @Override
            public void run() {
                stopPlayingNow(tell, "I stopped playing.");
            }
        });
    }

    boolean playingNow() {
        return gamePlaying;
    }

    private void stopPlayingNow(boolean tell, String msg) {
        boolean was = gamePlaying;
        gamePlaying = false;
        playHandler.removeCallbacks(playRunnable);
        if (was && tell) toast(msg);
    }

    private void toast(final String msg) {
        try {
            Toast.makeText(getApplicationContext(), msg, Toast.LENGTH_SHORT).show();
        } catch (Exception ignored) {
        }
    }

    private boolean leftGame(String p) {
        String lp = p == null ? "" : p.toLowerCase();
        if (lp.isEmpty() || playPkg.isEmpty() || lp.equals(playPkg)) return false;
        return lp.contains("launcher") || lp.contains(".home") || lp.contains("freebuff.jarvis")
                || lp.contains("settings") || lp.contains("systemui");
    }

    private boolean tapWords(AccessibilityNodeInfo root, String[] words) {
        for (String word : words) {
            AccessibilityNodeInfo node = findNode(root, word, word.length() <= 3);
            if (node == null && word.length() > 3) node = findNode(root, word, false);
            if (node == null) continue;
            AccessibilityNodeInfo cur = node;
            while (cur != null) {
                if (cur.isClickable() && cur.performAction(AccessibilityNodeInfo.ACTION_CLICK)) return true;
                cur = cur.getParent();
            }
            Rect r = new Rect();
            node.getBoundsInScreen(r);
            if (r.width() > 0 && r.height() > 0) return tap(r.centerX(), r.centerY());
        }
        return false;
    }

    /** Tap common start, continue, claim and pop-up buttons by reading the screen. */
    private boolean tapPlayButton() {
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return false;
        if (rewardMode && tapWords(root, REWARD_BUTTONS)) return true;
        return tapWords(root, PLAY_BUTTONS);
    }

    private void playStep() {
        if (!gamePlaying) return;
        if (System.currentTimeMillis() >= playEndsAt) {
            if (rewardMode && rewardIndex + 1 < rewardPkgs.size()) {
                rewardIndex++;
                startRewardCurrent(true);
                return;
            }
            stopPlayingNow(true, rewardMode ? "I finished with the award apps." : "I finished playing. Tap the game when you want it again.");
            return;
        }
        try {
            String pkg = lastPackage == null ? "" : lastPackage;
            AccessibilityNodeInfo root = getRootInActiveWindow();
            String rootPkg = "";
            if (root != null && root.getPackageName() != null) rootPkg = root.getPackageName().toString();
            if (playStep > 5 && (leftGame(pkg) || leftGame(rootPkg))) {
                stopPlayingNow(true, rewardMode ? "I stopped claiming because you left the app." : "I stopped playing because you left the game.");
                return;
            }
            if (!tapPlayButton()) playMove();
        } catch (Exception ignored) {
        }
        playStep++;
        if (gamePlaying) playHandler.postDelayed(playRunnable, 850);
    }

    /** Simple play moves: taps around the play area and some swipes. */
    private void playMove() {
        DisplayMetrics dm = getResources().getDisplayMetrics();
        int w = dm.widthPixels, h = dm.heightPixels;
        int[][] spots = {{50, 60}, {32, 68}, {68, 68}, {50, 45}, {25, 58}, {75, 58}, {50, 74}, {40, 55}, {60, 55}};
        int[] s = spots[Math.abs(playStep) % spots.length];
        int mode = Math.abs(playStep) % 7;
        if (mode == 5) swipe((int) (w * 0.78), (int) (h * 0.72), (int) (w * 0.22), (int) (h * 0.55), 200);
        else if (mode == 6) swipe((int) (w * 0.22), (int) (h * 0.55), (int) (w * 0.78), (int) (h * 0.72), 200);
        else if (mode == 3) swipe((int) (w * 0.5), (int) (h * 0.72), (int) (w * 0.5), (int) (h * 0.38), 180);
        else tap(w * s[0] / 100, h * s[1] / 100);
    }

    /** Screenshot of the phone screen as a small JPEG in base64, or null. Needs Android 11+. */
    void screenshot(final ShotCallback callback) {
        if (Build.VERSION.SDK_INT < 30) {
            callback.done(null);
            return;
        }
        try {
            takeScreenshot(Display.DEFAULT_DISPLAY, getMainExecutor(), new TakeScreenshotCallback() {
                @Override
                public void onSuccess(ScreenshotResult result) {
                    Bitmap bmp = null;
                    try {
                        Bitmap hw = Bitmap.wrapHardwareBuffer(result.getHardwareBuffer(), result.getColorSpace());
                        if (hw == null) { callback.done(null); return; }
                        bmp = hw.copy(Bitmap.Config.ARGB_8888, false);
                        hw.recycle();
                        // Shrink to keep the upload small.
                        int w = bmp.getWidth(), h = bmp.getHeight();
                        int max = 1024;
                        if (w > max || h > max) {
                            float scale = Math.min((float) max / w, (float) max / h);
                            Bitmap small = Bitmap.createScaledBitmap(bmp, Math.max(1, (int) (w * scale)), Math.max(1, (int) (h * scale)), true);
                            bmp.recycle();
                            bmp = small;
                        }
                        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
                        bmp.compress(Bitmap.CompressFormat.JPEG, 80, out);
                        callback.done(android.util.Base64.encodeToString(out.toByteArray(), android.util.Base64.NO_WRAP));
                    } catch (Exception e) {
                        callback.done(null);
                    } finally {
                        if (bmp != null && !bmp.isRecycled()) bmp.recycle();
                    }
                    result.getHardwareBuffer().close();
                }

                @Override
                public void onFailure(int errorCode) {
                    callback.done(null);
                }
            });
        } catch (Exception e) {
            callback.done(null);
        }
    }

    interface ShotCallback {
        void done(String base64Jpeg);
    }
}
