package com.freebuff.jarvis;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Vibrator;
import android.provider.MediaStore;
import android.provider.Settings;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * Phone-side powers for the Jarvis web page (window.JarvisPhone):
 * talk (text to speech), listen (speech to text), save files, install game APKs,
 * send phone notifications, and drive the phone through the accessibility service.
 */
public class PhoneBridge {
    private final Activity activity;
    private final WebView web;
    private TextToSpeech tts;
    private boolean ttsReady = false;
    private String pendingSpeech = null;
    private SpeechRecognizer recognizer;
    private boolean listening = false;

    PhoneBridge(Activity activity, WebView web) {
        this.activity = activity;
        this.web = web;
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                tts = new TextToSpeech(activity, new TextToSpeech.OnInitListener() {
                    @Override
                    public void onInit(int status) {
                        if (status == TextToSpeech.SUCCESS) {
                            ttsReady = true;
                            tts.setLanguage(Locale.US);
                            if (pendingSpeech != null) {
                                tts.speak(pendingSpeech, TextToSpeech.QUEUE_FLUSH, null, "jarvis");
                                pendingSpeech = null;
                            }
                        }
                    }
                });
            }
        });
    }

    private void js(final String code) {
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                web.evaluateJavascript(code, null);
            }
        });
    }

    @JavascriptInterface
    public String info() {
        JSONObject o = new JSONObject();
        try {
            o.put("bridge", true);
            o.put("version", "2.0");
            o.put("sdk", Build.VERSION.SDK_INT);
            o.put("accessibility", JarvisAccessibilityService.ready());
            o.put("canInstall", canInstall());
        } catch (Exception ignored) {
        }
        return o.toString();
    }

    // ------------------------------------------------------------ voice

    @JavascriptInterface
    public void speak(String text) {
        speakTuned(text, 1.0, 1.0);
    }

    /** Speak with a voice color: pitch and rate follow the emotion of the reply. */
    @JavascriptInterface
    public void speakTuned(String text, double pitch, double rate) {
        if (text == null || text.trim().isEmpty()) return;
        if (ttsReady) {
            tts.setPitch((float) Math.max(0.5, Math.min(2.0, pitch)));
            tts.setSpeechRate((float) Math.max(0.5, Math.min(2.0, rate)));
            tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "jarvis");
        } else {
            pendingSpeech = text;
        }
    }

    /**
     * Simple HTTP request for the built-in page (no browser CORS limits).
     * Returns JSON: {status, body, error?}. status 0 means the request failed.
     */
    @JavascriptInterface
    public String httpRequest(String method, String url, String headersJson, String body) {
        return httpCall(method, url, headersJson, body, 30000, false).toString();
    }

    /**
     * Like httpRequest, but with its own timeout and with the rate-limit headers the free AI
     * services send (Retry-After and how many requests are left today).
     */
    @JavascriptInterface
    public String httpFetch(String method, String url, String headersJson, String body, int timeoutMs) {
        return httpCall(method, url, headersJson, body, timeoutMs, true).toString();
    }

    private JSONObject httpCall(String method, String url, String headersJson, String body, int timeoutMs, boolean withHeaders) {
        JSONObject out = new JSONObject();
        java.net.HttpURLConnection conn = null;
        try {
            conn = (java.net.HttpURLConnection) new java.net.URL(url).openConnection();
            conn.setRequestMethod(method == null || method.isEmpty() ? "GET" : method.toUpperCase(Locale.US));
            conn.setConnectTimeout(8000);
            conn.setReadTimeout(Math.max(2000, Math.min(120000, timeoutMs)));
            if (headersJson != null && !headersJson.isEmpty()) {
                JSONObject headers = new JSONObject(headersJson);
                java.util.Iterator<String> it = headers.keys();
                while (it.hasNext()) {
                    String key = it.next();
                    conn.setRequestProperty(key, headers.getString(key));
                }
            }
            if (body != null && !body.isEmpty() && !"GET".equalsIgnoreCase(method)) {
                conn.setDoOutput(true);
                byte[] bytes = body.getBytes("UTF-8");
                conn.setFixedLengthStreamingMode(bytes.length);
                OutputStream os = conn.getOutputStream();
                os.write(bytes);
                os.close();
            }
            int status = conn.getResponseCode();
            InputStream is = status >= 400 ? conn.getErrorStream() : conn.getInputStream();
            String text = "";
            if (is != null) {
                java.io.ByteArrayOutputStream buf = new java.io.ByteArrayOutputStream();
                byte[] chunk = new byte[8192];
                int n;
                while ((n = is.read(chunk)) > 0) buf.write(chunk, 0, n);
                is.close();
                text = buf.toString("UTF-8");
            }
            out.put("status", status);
            out.put("body", text);
            if (withHeaders) {
                String retryAfter = conn.getHeaderField("Retry-After");
                String remaining = conn.getHeaderField("X-RateLimit-Remaining-Requests");
                if (retryAfter != null) out.put("retryAfter", retryAfter);
                if (remaining != null) out.put("remaining", remaining);
            }
        } catch (Exception e) {
            try {
                out.put("status", 0);
                out.put("body", "");
                out.put("error", String.valueOf(e.getMessage()));
            } catch (Exception ignored) {
            }
        } finally {
            if (conn != null) conn.disconnect();
        }
        return out;
    }

    @JavascriptInterface
    public void stopSpeaking() {
        if (ttsReady) tts.stop();
    }

    @JavascriptInterface
    public void listen() {
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                if (!SpeechRecognizer.isRecognitionAvailable(activity)) {
                    js("window.jarvisSpeech && window.jarvisSpeech('', 'Speech recognition is not available on this phone. Install or enable Google speech services.', false)");
                    return;
                }
                try {
                    if (recognizer == null) {
                        recognizer = SpeechRecognizer.createSpeechRecognizer(activity);
                        recognizer.setRecognitionListener(new android.speech.RecognitionListener() {
                            @Override public void onReadyForSpeech(android.os.Bundle params) { }
                            @Override public void onBeginningOfSpeech() { }
                            @Override public void onRmsChanged(float rmsdB) { }
                            @Override public void onBufferReceived(byte[] buffer) { }
                            @Override public void onEndOfSpeech() { }
                            @Override public void onPartialResults(android.os.Bundle partialResults) {
                                if (partialResults == null) return;
                                ArrayList<String> part = partialResults.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                                String heard = (part != null && !part.isEmpty()) ? part.get(0) : "";
                                if (heard != null && !heard.isEmpty()) {
                                    js("window.jarvisHeard && window.jarvisHeard(" + JSONObject.quote(heard) + ")");
                                }
                            }
                            @Override public void onEvent(int eventType, android.os.Bundle params) { }
                            @Override public void onError(int error) {
                                listening = false;
                                // Only real mic problems stop hands-free listening. Silence and "no match"
                                // are normal: the page starts listening again by itself.
                                String msg = "";
                                if (error == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) {
                                    msg = "Microphone permission is off. Allow the microphone for Jarvis in Android settings.";
                                } else if (error == SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED || error == SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE) {
                                    msg = "Speech recognition is not available on this phone. Install or enable Google speech services.";
                                }
                                js("window.jarvisSpeech && window.jarvisSpeech('', " + JSONObject.quote(msg) + ", false)");
                            }
                            @Override public void onResults(android.os.Bundle results) {
                                listening = false;
                                ArrayList<String> list = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                                String text = (list != null && !list.isEmpty()) ? list.get(0) : "";
                                js("window.jarvisSpeech && window.jarvisSpeech(" + JSONObject.quote(text) + ", '', true)");
                            }
                        });
                    }
                    Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "en-US");
                    intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
                    intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
                    intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 1500L);
                    intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 1200L);
                    listening = true;
                    recognizer.startListening(intent);
                } catch (Exception e) {
                    listening = false;
                    js("window.jarvisSpeech && window.jarvisSpeech('', " + JSONObject.quote("Mic error: " + e.getMessage()) + ", false)");
                }
            }
        });
    }

    @JavascriptInterface
    public void stopListening() {
        if (recognizer != null && listening) {
            activity.runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    try {
                        recognizer.stopListening();
                    } catch (Exception ignored) {
                    }
                }
            });
            listening = false;
        }
    }

    // ------------------------------------------------------------ files and installs

    private boolean canInstall() {
        if (Build.VERSION.SDK_INT >= 26) {
            return activity.getPackageManager().canRequestPackageInstalls();
        }
        return true;
    }

    /** Open Android's "install unknown apps" switch for Jarvis. */
    @JavascriptInterface
    public void openInstallSettings() {
        try {
            Intent intent;
            if (Build.VERSION.SDK_INT >= 26) {
                intent = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + activity.getPackageName()));
            } else {
                intent = new Intent(Settings.ACTION_SECURITY_SETTINGS);
            }
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            activity.startActivity(intent);
        } catch (Exception ignored) {
        }
    }

    /** Open a phone settings page: bluetooth, wifi, sound, display, battery, location, data, apps, storage, airplane, accessibility or settings. */
    @JavascriptInterface
    public boolean openSettings(String kind) {
        try {
            String k = kind == null ? "" : kind.trim().toLowerCase(Locale.US);
            String action;
            switch (k) {
                case "bluetooth": action = Settings.ACTION_BLUETOOTH_SETTINGS; break;
                case "wifi": case "wi-fi": action = Settings.ACTION_WIFI_SETTINGS; break;
                case "sound": case "volume": action = Settings.ACTION_SOUND_SETTINGS; break;
                case "display": case "brightness": action = Settings.ACTION_DISPLAY_SETTINGS; break;
                case "battery": action = Settings.ACTION_BATTERY_SAVER_SETTINGS; break;
                case "location": case "gps": action = Settings.ACTION_LOCATION_SOURCE_SETTINGS; break;
                case "data": case "mobile data": action = Settings.ACTION_DATA_USAGE_SETTINGS; break;
                case "apps": case "applications": action = Settings.ACTION_APPLICATION_SETTINGS; break;
                case "storage": action = Settings.ACTION_INTERNAL_STORAGE_SETTINGS; break;
                case "airplane": case "flight mode": action = Settings.ACTION_AIRPLANE_MODE_SETTINGS; break;
                case "accessibility": action = Settings.ACTION_ACCESSIBILITY_SETTINGS; break;
                case "home": case "settings": default: action = Settings.ACTION_SETTINGS; break;
            }
            Intent intent = new Intent(action);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            activity.startActivity(intent);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    @JavascriptInterface
    public void openAccessibilitySettings() {
        try {
            Intent intent = new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            activity.startActivity(intent);
        } catch (Exception ignored) {
        }
    }

    /** Save a base64 file into the phone's Download/Jarvis folder. Returns true on success. */
    @JavascriptInterface
    public boolean saveFile(String name, String base64, String mime) {
        try {
            byte[] data = android.util.Base64.decode(base64, android.util.Base64.DEFAULT);
            String safe = safeName(name);
            if (Build.VERSION.SDK_INT >= 29) {
                android.content.ContentValues values = new android.content.ContentValues();
                values.put(MediaStore.MediaColumns.DISPLAY_NAME, safe);
                values.put(MediaStore.MediaColumns.MIME_TYPE, mime == null || mime.isEmpty() ? "application/octet-stream" : mime);
                values.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/Jarvis");
                Uri uri = activity.getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
                if (uri == null) return false;
                OutputStream out = activity.getContentResolver().openOutputStream(uri);
                out.write(data);
                out.close();
                return true;
            }
            File dir = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "Jarvis");
            if (!dir.exists()) dir.mkdirs();
            File file = new File(dir, safe);
            FileOutputStream out = new FileOutputStream(file);
            out.write(data);
            out.close();
            android.media.MediaScannerConnection.scanFile(activity, new String[]{file.getAbsolutePath()}, null, null);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    private static String safeName(String name) {
        if (name == null) return "file.bin";
        String s = name.replaceAll("[^A-Za-z0-9._-]", "_");
        if (s.startsWith(".")) s = "_" + s;
        return s.isEmpty() ? "file.bin" : s;
    }

    /**
     * Write a base64 APK into the app's private folder and open the Android installer.
     * The user must allow "install unknown apps" for Jarvis once.
     */
    @JavascriptInterface
    public boolean installApk(String name, String base64) {
        try {
            byte[] data = android.util.Base64.decode(base64, android.util.Base64.DEFAULT);
            File dir = new File(activity.getCacheDir(), "apk");
            if (!dir.exists()) dir.mkdirs();
            File file = new File(dir, safeName(name));
            FileOutputStream out = new FileOutputStream(file);
            out.write(data);
            out.close();
            Uri uri = Uri.parse("content://" + JarvisFilesProvider.AUTHORITY + "/" + file.getName());
            Intent intent = new Intent(Intent.ACTION_VIEW);
            intent.setDataAndType(uri, "application/vnd.android.package-archive");
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            if (!canInstall() && Build.VERSION.SDK_INT >= 26) {
                openInstallSettings();
                js("window.jarvisToast && window.jarvisToast('Allow installs for Jarvis, then tap Install APK again.')");
                return false;
            }
            activity.startActivity(intent);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    // ------------------------------------------------------------ notifications and small helpers

    @JavascriptInterface
    public void notify(String title, String text) {
        try {
            NotificationManager nm = (NotificationManager) activity.getSystemService(Context.NOTIFICATION_SERVICE);
            String channel = "jarvis";
            if (Build.VERSION.SDK_INT >= 26) {
                nm.createNotificationChannel(new NotificationChannel(channel, "Jarvis reminders", NotificationManager.IMPORTANCE_HIGH));
            }
            Notification.Builder b;
            if (Build.VERSION.SDK_INT >= 26) {
                b = new Notification.Builder(activity, channel);
            } else {
                b = new Notification.Builder(activity);
            }
            b.setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle(title == null ? "Jarvis" : title)
                    .setContentText(text == null ? "" : text)
                    .setAutoCancel(true);
            nm.notify((int) (System.currentTimeMillis() % 100000), b.build());
        } catch (Exception ignored) {
        }
    }

    @JavascriptInterface
    public void vibrate(int ms) {
        try {
            Vibrator v = (Vibrator) activity.getSystemService(Context.VIBRATOR_SERVICE);
            if (v != null) v.vibrate(Math.max(10, Math.min(ms, 2000)));
        } catch (Exception ignored) {
        }
    }

    @JavascriptInterface
    public void setClipboard(String text) {
        try {
            ClipboardManager cm = (ClipboardManager) activity.getSystemService(Context.CLIPBOARD_SERVICE);
            cm.setPrimaryClip(ClipData.newPlainText("Jarvis", text == null ? "" : text));
        } catch (Exception ignored) {
        }
    }

    @JavascriptInterface
    public String getClipboard() {
        try {
            ClipboardManager cm = (ClipboardManager) activity.getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm.hasPrimaryClip() && cm.getPrimaryClip().getItemCount() > 0) {
                CharSequence text = cm.getPrimaryClip().getItemAt(0).coerceToText(activity);
                return text == null ? "" : text.toString();
            }
        } catch (Exception ignored) {
        }
        return "";
    }

    @JavascriptInterface
    public void openUrl(String url) {
        try {
            Intent intent = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            activity.startActivity(intent);
        } catch (Exception ignored) {
        }
    }

    @JavascriptInterface
    public boolean openApp(String name) {
        try {
            PackageManager pm = activity.getPackageManager();
            String wanted = name == null ? "" : name.trim().toLowerCase(Locale.US);
            if (wanted.isEmpty()) return false;
            if (wanted.contains(".")) {
                Intent launch = pm.getLaunchIntentForPackage(wanted);
                if (launch != null) {
                    launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    activity.startActivity(launch);
                    return true;
                }
            }
            Intent main = new Intent(Intent.ACTION_MAIN, null);
            main.addCategory(Intent.CATEGORY_LAUNCHER);
            List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
            ResolveInfo best = null;
            for (ResolveInfo r : apps) {
                String label = r.loadLabel(pm).toString().toLowerCase(Locale.US);
                if (label.equals(wanted)) { best = r; break; }
                if (best == null && label.contains(wanted)) best = r;
            }
            if (best == null) return false;
            Intent launch = new Intent(Intent.ACTION_MAIN);
            launch.addCategory(Intent.CATEGORY_LAUNCHER);
            launch.setClassName(best.activityInfo.packageName, best.activityInfo.name);
            launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            activity.startActivity(launch);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    // ------------------------------------------------------------ drive the phone (accessibility service)

    @JavascriptInterface
    public boolean driveAction(String action, String a, String b, String c) {
        final JarvisAccessibilityService service = JarvisAccessibilityService.instance;
        if (service == null) return false;
        try {
            String kind = action == null ? "" : action.toLowerCase(Locale.US);
            if (kind.equals("tap")) {
                return service.tap((int) Double.parseDouble(a), (int) Double.parseDouble(b));
            }
            if (kind.equals("swipe")) {
                int ms = (c == null || c.isEmpty()) ? 300 : (int) Double.parseDouble(c);
                String[] p1 = a.split(",");
                String[] p2 = b.split(",");
                return service.swipe((int) Double.parseDouble(p1[0].trim()), (int) Double.parseDouble(p1[1].trim()),
                        (int) Double.parseDouble(p2[0].trim()), (int) Double.parseDouble(p2[1].trim()), ms);
            }
            if (kind.equals("key")) {
                return service.key(a == null ? "back" : a);
            }
            if (kind.equals("type")) {
                return service.typeText(a == null ? "" : a);
            }
        } catch (Exception ignored) {
        }
        return false;
    }

    @JavascriptInterface
    public void driveScreenshot() {
        final JarvisAccessibilityService service = JarvisAccessibilityService.instance;
        if (service == null) {
            js("window.jarvisShot && window.jarvisShot(null)");
            return;
        }
        service.screenshot(new JarvisAccessibilityService.ShotCallback() {
            @Override
            public void done(String base64Jpeg) {
                js("window.jarvisShot && window.jarvisShot(" + (base64Jpeg == null ? "null" : JSONObject.quote(base64Jpeg)) + ")");
            }
        });
    }

    /** Phone details as JSON: model, maker, Android version, battery level, screen size, permissions state. */
    @JavascriptInterface
    public String deviceInfo() {
        JSONObject o = new JSONObject();
        try {
            o.put("maker", Build.MANUFACTURER);
            o.put("model", Build.MODEL);
            o.put("android", Build.VERSION.RELEASE);
            o.put("sdk", Build.VERSION.SDK_INT);
            o.put("screen", screenSize());
            o.put("accessibility", JarvisAccessibilityService.ready());
            o.put("canInstall", canInstall());
            android.os.BatteryManager bm = (android.os.BatteryManager) activity.getSystemService(Context.BATTERY_SERVICE);
            if (bm != null) {
                int level = bm.getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY);
                if (level >= 0) o.put("battery", level);
                if (Build.VERSION.SDK_INT >= 26) o.put("charging", bm.isCharging());
            }
        } catch (Exception ignored) {
        }
        return o.toString();
    }

    /** Screen size in pixels: "width,height". */
    @JavascriptInterface
    public String screenSize() {
        android.util.DisplayMetrics dm = activity.getResources().getDisplayMetrics();
        return dm.widthPixels + "," + dm.heightPixels;
    }

    void destroy() {
        try {
            if (tts != null) tts.shutdown();
            if (recognizer != null) recognizer.destroy();
        } catch (Exception ignored) {
        }
    }
}
