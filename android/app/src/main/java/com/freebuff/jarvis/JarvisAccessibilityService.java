package com.freebuff.jarvis;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Path;
import android.graphics.Rect;
import android.os.Build;
import android.os.Bundle;
import android.view.Display;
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
        instance = null;
        super.onDestroy();
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        if (!autoAnswer || event == null) return;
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
