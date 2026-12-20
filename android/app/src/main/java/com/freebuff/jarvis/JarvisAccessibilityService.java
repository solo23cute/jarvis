package com.freebuff.jarvis;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.graphics.Bitmap;
import android.graphics.Path;
import android.graphics.Rect;
import android.os.Build;
import android.os.Bundle;
import android.view.Display;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;

/**
 * Lets Jarvis drive the phone: tap, swipe, Back/Home/Recents, type text, open apps and see the screen.
 * The user turns this on once in Android Settings > Accessibility > Jarvis.
 */
public class JarvisAccessibilityService extends AccessibilityService {
    static volatile JarvisAccessibilityService instance;

    @Override
    public void onServiceConnected() {
        instance = this;
    }

    @Override
    public void onDestroy() {
        instance = null;
        super.onDestroy();
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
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
            default: action = GLOBAL_ACTION_BACK; break;
        }
        return performGlobalAction(action);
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
