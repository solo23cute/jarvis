package com.freebuff.jarvis;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentUris;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Vibrator;
import android.provider.CalendarContract;
import android.provider.ContactsContract;
import android.provider.MediaStore;
import android.provider.Settings;
import android.telephony.SmsManager;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.TimeZone;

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
            o.put("version", "2.1");
            o.put("sdk", Build.VERSION.SDK_INT);
            o.put("accessibility", JarvisAccessibilityService.ready());
            o.put("canInstall", canInstall());
            o.put("autoAnswer", autoAnswerOn());
            o.put("calendar", hasPerm("android.permission.READ_CALENDAR") && hasPerm("android.permission.WRITE_CALENDAR"));
            o.put("contacts", hasPerm("android.permission.READ_CONTACTS"));
            o.put("sms", hasPerm("android.permission.SEND_SMS") && hasPerm("android.permission.READ_SMS"));
        } catch (Exception ignored) {
        }
        return o.toString();
    }

    /** Find Jarvis on the same network: listen for PC announcements on UDP 8767 and probe 8766. Returns the PC link as JSON, or "". */
    @JavascriptInterface
    public String discoverPc(int timeoutMs) {
        java.net.DatagramSocket ds = null;
        try {
            byte[] msg = "JARVIS_DISCOVER".getBytes("UTF-8");
            java.util.Set<java.net.InetAddress> targets = new java.util.HashSet<java.net.InetAddress>();
            targets.add(java.net.InetAddress.getByName("255.255.255.255"));
            try { targets.add(java.net.InetAddress.getByName("127.0.0.1")); } catch (Exception ignored) {}
            java.util.Enumeration<java.net.NetworkInterface> nis = java.net.NetworkInterface.getNetworkInterfaces();
            if (nis != null) {
                while (nis.hasMoreElements()) {
                    java.net.NetworkInterface ni = nis.nextElement();
                    if (!ni.isUp() || ni.isLoopback()) continue;
                    for (java.net.InterfaceAddress ia : ni.getInterfaceAddresses()) {
                        java.net.InetAddress b = ia.getBroadcast();
                        if (b != null) targets.add(b);
                    }
                }
            }
            // Listen on 8767 for the PC's announcements, and send a probe from the same port to 8766.
            try {
                ds = new java.net.DatagramSocket(null);
                ds.setReuseAddress(true);
                ds.bind(new java.net.InetSocketAddress(8767));
            } catch (Exception bindErr) {
                ds = new java.net.DatagramSocket();
            }
            ds.setBroadcast(true);
            for (java.net.InetAddress target : targets) {
                try {
                    java.net.DatagramPacket out = new java.net.DatagramPacket(msg, msg.length, target, 8766);
                    ds.send(out);
                } catch (Exception ignored) {}
            }
            long end = System.currentTimeMillis() + Math.max(600, Math.min(7000, timeoutMs));
            long lastProbe = System.currentTimeMillis();
            while (System.currentTimeMillis() < end) {
                byte[] buf = new byte[1500];
                java.net.DatagramPacket in = new java.net.DatagramPacket(buf, buf.length);
                ds.setSoTimeout(Math.max(50, (int) Math.min(700, end - System.currentTimeMillis())));
                try {
                    ds.receive(in);
                } catch (java.net.SocketTimeoutException te) {
                    // Try a probe again every second while waiting for an announcement.
                    if (System.currentTimeMillis() - lastProbe > 900) {
                        lastProbe = System.currentTimeMillis();
                        for (java.net.InetAddress target : targets) {
                            try {
                                java.net.DatagramPacket out = new java.net.DatagramPacket(msg, msg.length, target, 8766);
                                ds.send(out);
                            } catch (Exception ignored) {}
                        }
                    }
                    continue;
                }
                String text = new String(in.getData(), 0, in.getLength(), "UTF-8");
                if (!text.contains("jarvis")) continue;
                try {
                    JSONObject info = new JSONObject(text);
                    info.put("host", in.getAddress().getHostAddress());
                    info.put("url", "http://" + in.getAddress().getHostAddress() + ":" + info.optInt("port", 8765) + "/?token=" + info.optString("token", ""));
                    return info.toString();
                } catch (Exception e) {
                    return text;
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (ds != null) {
                try { ds.close(); } catch (Exception ignored) {}
            }
        }
        return "";
    }

    /** Play the phone's real ringtone for an incoming call from Jarvis (about 6 seconds). */
    @JavascriptInterface
    public void ring() {
        try {
            final android.media.Ringtone r = android.media.RingtoneManager.getRingtone(activity,
                    android.media.RingtoneManager.getDefaultUri(android.media.RingtoneManager.TYPE_RINGTONE));
            if (r == null) return;
            r.play();
            new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(new Runnable() {
                @Override
                public void run() {
                    try { r.stop(); } catch (Exception ignored) {}
                }
            }, 6000);
        } catch (Exception ignored) {
        }
    }

    /** Wake the PC on the same Wi-Fi with a Wake-on-LAN magic packet sent to the given MAC address. */
    @JavascriptInterface
    public boolean wakePc(String mac) {
        try {
            String hex = mac == null ? "" : mac.replaceAll("[^0-9A-Fa-f]", "");
            if (hex.length() != 12) return false;
            byte[] hw = new byte[6];
            for (int i = 0; i < 6; i++) {
                hw[i] = (byte) Integer.parseInt(hex.substring(i * 2, i * 2 + 2), 16);
            }
            byte[] packet = new byte[102];
            for (int i = 0; i < 6; i++) packet[i] = (byte) 0xFF;
            for (int i = 1; i < 17; i++) System.arraycopy(hw, 0, packet, i * 6, 6);
            java.util.List<java.net.InetAddress> targets = new java.util.ArrayList<>();
            targets.add(java.net.InetAddress.getByName("255.255.255.255"));
            java.util.Enumeration<java.net.NetworkInterface> nis = java.net.NetworkInterface.getNetworkInterfaces();
            if (nis != null) {
                while (nis.hasMoreElements()) {
                    java.net.NetworkInterface ni = nis.nextElement();
                    try {
                        if (!ni.isUp() || ni.isLoopback()) continue;
                        for (java.net.InterfaceAddress ia : ni.getInterfaceAddresses()) {
                            java.net.InetAddress b = ia.getBroadcast();
                            if (b != null) targets.add(b);
                        }
                    } catch (Exception ignored) {
                    }
                }
            }
            java.net.DatagramSocket socket = new java.net.DatagramSocket();
            socket.setBroadcast(true);
            for (java.net.InetAddress target : targets) {
                for (int port : new int[]{9, 7}) {
                    try {
                        socket.send(new java.net.DatagramPacket(packet, packet.length, target, port));
                    } catch (Exception ignored) {
                    }
                }
            }
            socket.close();
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    /** App name, version and build number from this APK, for example "Jarvis Mobile v3.4 (build 7)". */
    @JavascriptInterface
    public String appVersion() {
        try {
            android.content.pm.PackageInfo pi = activity.getPackageManager().getPackageInfo(activity.getPackageName(), 0);
            String label = String.valueOf(activity.getApplicationInfo().loadLabel(activity.getPackageManager()));
            String name = pi.versionName == null ? "" : pi.versionName;
            return label + " v" + name + " (build " + pi.versionCode + ")";
        } catch (Exception e) {
            return "Jarvis Mobile";
        }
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
                                // Noise floor (Solo, 2027-01-02): when
                                // the recognizer reports a confidence
                                // score and it is very low, the "speech"
                                // was room noise — drop it instead of
                                // letting it become a chat turn.
                                float[] conf = results.getFloatArray(SpeechRecognizer.CONFIDENCE_SCORES);
                                if (conf != null && conf.length > 0 && conf[0] < 0.30f) {
                                    js("window.jarvisSpeech && window.jarvisSpeech('', '', false)");
                                    return;
                                }
                                js("window.jarvisSpeech && window.jarvisSpeech(" + JSONObject.quote(text) + ", '', true)");
                            }
                        });
                    }
                    Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "en-US");
                    intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
                    intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
                    // Patient endpointing (Solo, 2027-01-02): she may
                    // pause mid-thought. 3.0s of silence ends a turn,
                    // 2.5s marks "possibly complete" — up from
                    // 1.5s/1.2s, which cut her off mid-sentence.
                    intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 3000L);
                    intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 2500L);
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

    // ------------------------------------------------------------ installed games: let Jarvis play one for you

    /** Game apps installed on this phone as JSON: [{label, package}]. */
    @JavascriptInterface
    public String listGames() {
        JSONArray out = new JSONArray();
        try {
            PackageManager pm = activity.getPackageManager();
            Intent main = new Intent(Intent.ACTION_MAIN, null);
            main.addCategory(Intent.CATEGORY_LAUNCHER);
            List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
            final List<String[]> rows = new ArrayList<>();
            String me = activity.getPackageName();
            for (ResolveInfo r : apps) {
                String label = r.loadLabel(pm).toString().trim();
                String pkg = r.activityInfo.packageName;
                if (label.isEmpty() || pkg.equals(me)) continue;
                String low = (label + " " + pkg).toLowerCase(Locale.US);
                boolean isGame = false;
                try {
                    if (Build.VERSION.SDK_INT >= 26 && pm.getApplicationInfo(pkg, 0).category == android.content.pm.ApplicationInfo.CATEGORY_GAME) isGame = true;
                } catch (Exception ignored) {
                }
                if (!isGame && (low.contains("game") || low.contains("clash") || low.contains("royale")
                        || low.contains("minecraft") || low.contains("roblox") || low.contains("puzzle")
                        || low.contains("candy") || low.contains("saga") || low.contains("chess")
                        || low.contains("racing") || low.contains("shooter") || low.contains("among us")
                        || low.contains("pokemon") || low.contains("brawl") || low.contains("fortnite")
                        || low.contains("subway") || low.contains("temple run") || low.contains("sudoku")
                        || low.contains("solitaire") || low.contains("wordscape") || low.contains("runner"))) isGame = true;
                if (isGame) rows.add(new String[]{label, pkg});
            }
            Collections.sort(rows, new Comparator<String[]>() {
                @Override
                public int compare(String[] a, String[] b) {
                    return a[0].compareToIgnoreCase(b[0]);
                }
            });
            for (int i = 0; i < rows.size() && i < 80; i++) {
                JSONObject o = new JSONObject();
                o.put("label", rows.get(i)[0]);
                o.put("package", rows.get(i)[1]);
                out.put(o);
            }
        } catch (Exception ignored) {
        }
        return out.toString();
    }

    /** Open an installed game app and let Jarvis play it for a number of seconds. Needs phone control on. */
    @JavascriptInterface
    public boolean playGame(String name, int seconds) {
        final JarvisAccessibilityService service = JarvisAccessibilityService.instance;
        if (service == null) return false;
        try {
            PackageManager pm = activity.getPackageManager();
            String wanted = name == null ? "" : name.trim().toLowerCase(Locale.US);
            if (wanted.isEmpty()) return false;
            Intent main = new Intent(Intent.ACTION_MAIN, null);
            main.addCategory(Intent.CATEGORY_LAUNCHER);
            List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
            ResolveInfo best = null;
            String bestLabel = "";
            String me = activity.getPackageName();
            for (ResolveInfo r : apps) {
                String label = r.loadLabel(pm).toString().trim();
                String pkg = r.activityInfo.packageName;
                if (pkg.equals(me)) continue;
                String ll = label.toLowerCase(Locale.US), pl = pkg.toLowerCase(Locale.US);
                if (ll.equals(wanted) || pl.equals(wanted)) { best = r; bestLabel = label; break; }
                if (best == null && (ll.contains(wanted) || pl.contains(wanted))) { best = r; bestLabel = label; }
            }
            if (best == null) return false;
            int secs = Math.max(10, Math.min(180, seconds <= 0 ? 45 : seconds));
            String pkg = best.activityInfo.packageName;
            service.startPlaying(pkg, bestLabel, secs);
            Intent launch = new Intent(Intent.ACTION_MAIN);
            launch.addCategory(Intent.CATEGORY_LAUNCHER);
            launch.setClassName(pkg, best.activityInfo.name);
            launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            activity.startActivity(launch);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    @JavascriptInterface
    public void stopPlayGame() {
        JarvisAccessibilityService service = JarvisAccessibilityService.instance;
        if (service != null) service.stopPlaying(true);
    }

    // ------------------------------------------------------------ award and reward apps: claim and play

    private List<String[]> collectRewardApps() {
        List<String[]> rows = new ArrayList<>();
        try {
            PackageManager pm = activity.getPackageManager();
            Intent main = new Intent(Intent.ACTION_MAIN, null);
            main.addCategory(Intent.CATEGORY_LAUNCHER);
            List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
            String me = activity.getPackageName();
            for (ResolveInfo r : apps) {
                String label = r.loadLabel(pm).toString().trim();
                String pkg = r.activityInfo.packageName;
                if (label.isEmpty() || pkg.equals(me)) continue;
                String low = (label + " " + pkg).toLowerCase(Locale.US);
                boolean isReward = low.contains("reward") || low.contains("award") || low.contains("mistplay")
                        || low.contains("freecash") || low.contains("swagbucks") || low.contains("inboxdollars")
                        || low.contains("featurepoints") || low.contains("gamehag") || low.contains("playtest")
                        || low.contains("play points") || low.contains("survey") || low.contains("opinion")
                        || low.contains("offerwall") || low.contains("payout") || low.contains("lucky")
                        || low.contains("scratch") || low.contains("cashout") || low.contains("cashout")
                        || low.contains("cash'em") || low.contains("cash em") || low.contains("cashmama")
                        || low.contains("cash giraffe") || low.contains("bingo cash") || low.contains("solitaire cash")
                        || low.contains("win real") || low.contains("cash rewards") || low.contains("reward app");
                if (isReward) rows.add(new String[]{label, pkg});
            }
            Collections.sort(rows, new Comparator<String[]>() {
                @Override
                public int compare(String[] a, String[] b) {
                    return a[0].compareToIgnoreCase(b[0]);
                }
            });
        } catch (Exception ignored) {
        }
        return rows;
    }

    /** Award and reward apps found on this phone as JSON: [{label, package}]. */
    @JavascriptInterface
    public String listRewardApps() {
        JSONArray out = new JSONArray();
        List<String[]> rows = collectRewardApps();
        for (int i = 0; i < rows.size() && i < 40; i++) {
            try {
                JSONObject o = new JSONObject();
                o.put("label", rows.get(i)[0]);
                o.put("package", rows.get(i)[1]);
                out.put(o);
            } catch (Exception ignored) {
            }
        }
        return out.toString();
    }

    /** Open one app, tap claim buttons and play its game for a set time. Needs phone control on. */
    @JavascriptInterface
    public boolean startReward(String name, int seconds) {
        final JarvisAccessibilityService service = JarvisAccessibilityService.instance;
        if (service == null) return false;
        try {
            String wanted = name == null ? "" : name.trim().toLowerCase(Locale.US);
            if (wanted.isEmpty()) return false;
            PackageManager pm = activity.getPackageManager();
            Intent main = new Intent(Intent.ACTION_MAIN, null);
            main.addCategory(Intent.CATEGORY_LAUNCHER);
            List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
            ResolveInfo best = null;
            String bestLabel = "";
            String me = activity.getPackageName();
            for (ResolveInfo r : apps) {
                String label = r.loadLabel(pm).toString().trim();
                String pkg = r.activityInfo.packageName;
                if (pkg.equals(me)) continue;
                String ll = label.toLowerCase(Locale.US), pl = pkg.toLowerCase(Locale.US);
                if (ll.equals(wanted) || pl.equals(wanted)) { best = r; bestLabel = label; break; }
                if (best == null && (ll.contains(wanted) || pl.contains(wanted))) { best = r; bestLabel = label; }
            }
            if (best == null) return false;
            int secs = Math.max(10, Math.min(180, seconds <= 0 ? 30 : seconds));
            service.startReward(best.activityInfo.packageName, bestLabel, secs);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    /** Go through all award or reward apps found on this phone. Returns how many were queued. */
    @JavascriptInterface
    public int startAllRewards(int secondsEach) {
        final JarvisAccessibilityService service = JarvisAccessibilityService.instance;
        if (service == null) return 0;
        List<String[]> rows = collectRewardApps();
        if (rows.isEmpty()) return 0;
        int n = Math.min(4, rows.size());
        String[] pkgs = new String[n];
        String[] labels = new String[n];
        for (int i = 0; i < n; i++) {
            labels[i] = rows.get(i)[0];
            pkgs[i] = rows.get(i)[1];
        }
        int secs = Math.max(10, Math.min(90, secondsEach <= 0 ? 25 : secondsEach));
        service.startRewardQueue(pkgs, labels, secs);
        return n;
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
            if (kind.equals("taptext")) {
                return service.tapText(a == null ? "" : a);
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
    // ------------------------------------------------------------ apps, screen text, calendar, contacts, texts, calls, power

    private boolean hasPerm(String perm) {
        if (Build.VERSION.SDK_INT < 23) return true;
        try {
            return activity.checkSelfPermission(perm) == PackageManager.PERMISSION_GRANTED;
        } catch (Exception e) {
            return false;
        }
    }

    /** Ask for a phone permission once. Returns true when it is already allowed. */
    private boolean ensurePerm(final String perm) {
        if (hasPerm(perm)) return true;
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                try {
                    activity.requestPermissions(new String[]{perm}, 7);
                } catch (Exception ignored) {
                }
            }
        });
        return false;
    }

    /** All apps on the phone as JSON: [{label, package}]. */
    @JavascriptInterface
    public String listApps() {
        JSONArray out = new JSONArray();
        try {
            PackageManager pm = activity.getPackageManager();
            Intent main = new Intent(Intent.ACTION_MAIN, null);
            main.addCategory(Intent.CATEGORY_LAUNCHER);
            List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
            final List<String[]> rows = new ArrayList<>();
            for (ResolveInfo r : apps) {
                String label = r.loadLabel(pm).toString().trim();
                String pkg = r.activityInfo.packageName;
                if (!label.isEmpty()) rows.add(new String[]{label, pkg});
            }
            Collections.sort(rows, new Comparator<String[]>() {
                @Override
                public int compare(String[] a, String[] b) {
                    return a[0].compareToIgnoreCase(b[0]);
                }
            });
            for (int i = 0; i < rows.size() && i < 300; i++) {
                JSONObject o = new JSONObject();
                o.put("label", rows.get(i)[0]);
                o.put("package", rows.get(i)[1]);
                out.put(o);
            }
        } catch (Exception ignored) {
        }
        return out.toString();
    }

    /** Read the words on the phone screen right now. Needs phone control on. */
    @JavascriptInterface
    public String screenText() {
        JarvisAccessibilityService service = JarvisAccessibilityService.instance;
        if (service == null) return "";
        try {
            return service.screenText();
        } catch (Exception e) {
            return "";
        }
    }

    /** Tap the button or word on the phone screen (for example "Send" or "Login"). */
    @JavascriptInterface
    public boolean tapText(String text) {
        JarvisAccessibilityService service = JarvisAccessibilityService.instance;
        if (service == null) return false;
        try {
            return service.tapText(text);
        } catch (Exception e) {
            return false;
        }
    }

    /** Upcoming phone calendar events as JSON: [{title, begin, end, allDay, where}]. */
    @JavascriptInterface
    public String calendarUpcoming(int days) {
        JSONArray out = new JSONArray();
        if (!ensurePerm("android.permission.READ_CALENDAR")) return out.toString();
        Cursor c = null;
        try {
            long now = System.currentTimeMillis();
            long until = now + Math.max(1, Math.min(365, days)) * 86400000L;
            Uri.Builder b = CalendarContract.Instances.CONTENT_URI.buildUpon();
            ContentUris.appendId(b, now);
            ContentUris.appendId(b, until);
            String[] cols = {CalendarContract.Instances.TITLE, CalendarContract.Instances.BEGIN, CalendarContract.Instances.END,
                    CalendarContract.Instances.ALL_DAY, CalendarContract.Instances.EVENT_LOCATION};
            c = activity.getContentResolver().query(b.build(), cols, null, null, "begin ASC");
            if (c != null) {
                while (c.moveToNext() && out.length() < 80) {
                    JSONObject o = new JSONObject();
                    o.put("title", c.getString(0) == null ? "Event" : c.getString(0));
                    o.put("begin", c.getLong(1));
                    o.put("end", c.getLong(2));
                    o.put("allDay", c.getInt(3) == 1);
                    o.put("where", c.getString(4) == null ? "" : c.getString(4));
                    out.put(o);
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (c != null) c.close();
        }
        return out.toString();
    }

    /** Add an event to the phone calendar. Returns JSON {ok, error?}. */
    @JavascriptInterface
    public String calendarAdd(String title, long startMs, long endMs, String where) {
        JSONObject out = new JSONObject();
        try {
            if (!ensurePerm("android.permission.READ_CALENDAR") || !ensurePerm("android.permission.WRITE_CALENDAR")) {
                out.put("ok", false);
                out.put("error", "Allow calendar access for Jarvis, then ask again.");
                return out.toString();
            }
            long calId = -1;
            Cursor c = null;
            try {
                c = activity.getContentResolver().query(CalendarContract.Calendars.CONTENT_URI,
                        new String[]{CalendarContract.Calendars._ID, CalendarContract.Calendars.CALENDAR_ACCESS_LEVEL, CalendarContract.Calendars.VISIBLE},
                        null, null, null);
                if (c != null) {
                    while (c.moveToNext()) {
                        int level = c.getInt(1);
                        if (level >= CalendarContract.Calendars.CAL_ACCESS_CONTRIBUTOR && c.getInt(2) == 1) {
                            calId = c.getLong(0);
                            break;
                        }
                    }
                }
            } finally {
                if (c != null) c.close();
            }
            if (calId < 0) {
                // No calendar account on the phone yet: make a free local "Jarvis" calendar.
                Uri calUri = CalendarContract.Calendars.CONTENT_URI.buildUpon()
                        .appendQueryParameter(CalendarContract.CALLER_IS_SYNCADAPTER, "true")
                        .appendQueryParameter(CalendarContract.Calendars.ACCOUNT_NAME, "Jarvis")
                        .appendQueryParameter(CalendarContract.Calendars.ACCOUNT_TYPE, "LOCAL")
                        .build();
                ContentValues cv = new ContentValues();
                cv.put(CalendarContract.Calendars.ACCOUNT_NAME, "Jarvis");
                cv.put(CalendarContract.Calendars.ACCOUNT_TYPE, "LOCAL");
                cv.put(CalendarContract.Calendars.NAME, "Jarvis");
                cv.put(CalendarContract.Calendars.CALENDAR_DISPLAY_NAME, "Jarvis");
                cv.put(CalendarContract.Calendars.CALENDAR_COLOR, 0xFF8B5CF6);
                cv.put(CalendarContract.Calendars.CALENDAR_ACCESS_LEVEL, CalendarContract.Calendars.CAL_ACCESS_OWNER);
                cv.put(CalendarContract.Calendars.OWNER_ACCOUNT, "Jarvis");
                cv.put(CalendarContract.Calendars.VISIBLE, 1);
                cv.put(CalendarContract.Calendars.SYNC_EVENTS, 0);
                Uri made = activity.getContentResolver().insert(calUri, cv);
                if (made != null) calId = ContentUris.parseId(made);
            }
            if (calId < 0) {
                out.put("ok", false);
                out.put("error", "No calendar on this phone can take events.");
                return out.toString();
            }
            long end = endMs > startMs ? endMs : startMs + 3600000L;
            ContentValues ev = new ContentValues();
            ev.put(CalendarContract.Events.CALENDAR_ID, calId);
            ev.put(CalendarContract.Events.TITLE, title == null || title.isEmpty() ? "Jarvis event" : title);
            ev.put(CalendarContract.Events.DTSTART, startMs);
            ev.put(CalendarContract.Events.DTEND, end);
            ev.put(CalendarContract.Events.EVENT_TIMEZONE, TimeZone.getDefault().getID());
            if (where != null && !where.isEmpty()) ev.put(CalendarContract.Events.EVENT_LOCATION, where);
            ev.put(CalendarContract.Events.HAS_ALARM, 1);
            Uri added = activity.getContentResolver().insert(CalendarContract.Events.CONTENT_URI, ev);
            if (added == null) {
                out.put("ok", false);
                out.put("error", "Could not save the event.");
                return out.toString();
            }
            long eventId = ContentUris.parseId(added);
            try {
                ContentValues rem = new ContentValues();
                rem.put(CalendarContract.Reminders.EVENT_ID, eventId);
                rem.put(CalendarContract.Reminders.MINUTES, 10);
                rem.put(CalendarContract.Reminders.METHOD, CalendarContract.Reminders.METHOD_ALERT);
                activity.getContentResolver().insert(CalendarContract.Reminders.CONTENT_URI, rem);
            } catch (Exception ignored) {
            }
            out.put("ok", true);
            out.put("id", eventId);
        } catch (Exception e) {
            try {
                out.put("ok", false);
                out.put("error", String.valueOf(e.getMessage()));
            } catch (Exception ignored) {
            }
        }
        return out.toString();
    }

    /** Find a contact's phone number by name. Returns JSON {ok, name, number} or {ok:false}. */
    @JavascriptInterface
    public String contactsFind(String name) {
        JSONObject out = new JSONObject();
        try {
            if (!ensurePerm("android.permission.READ_CONTACTS")) {
                out.put("ok", false);
                out.put("error", "Allow contacts for Jarvis, then ask again.");
                return out.toString();
            }
            String q = name == null ? "" : name.trim();
            if (q.isEmpty()) { out.put("ok", false); return out.toString(); }
            Cursor c = activity.getContentResolver().query(ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                    new String[]{ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, ContactsContract.CommonDataKinds.Phone.NUMBER},
                    ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " LIKE ?", new String[]{"%" + q + "%"},
                    ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " ASC");
            try {
                if (c != null && c.moveToFirst()) {
                    out.put("ok", true);
                    out.put("name", c.getString(0));
                    out.put("number", c.getString(1));
                } else {
                    out.put("ok", false);
                }
            } finally {
                if (c != null) c.close();
            }
        } catch (Exception e) {
            try { out.put("ok", false); } catch (Exception ignored) {}
        }
        return out.toString();
    }

    /** Send a text message from the phone. Returns JSON {ok, error?}. */
    @JavascriptInterface
    public String sendSms(String number, String text) {
        JSONObject out = new JSONObject();
        try {
            if (!ensurePerm("android.permission.SEND_SMS")) {
                out.put("ok", false);
                out.put("error", "Allow texts (SMS) for Jarvis, then ask again.");
                return out.toString();
            }
            String num = number == null ? "" : number.trim();
            String body = text == null ? "" : text;
            if (num.isEmpty() || body.isEmpty()) { out.put("ok", false); out.put("error", "Need a number and a message."); return out.toString(); }
            SmsManager sm = SmsManager.getDefault();
            ArrayList<String> parts = sm.divideMessage(body);
            if (parts.size() > 1) sm.sendMultipartTextMessage(num, null, parts, null, null);
            else sm.sendTextMessage(num, null, body, null, null);
            out.put("ok", true);
        } catch (Exception e) {
            try {
                out.put("ok", false);
                out.put("error", String.valueOf(e.getMessage()));
            } catch (Exception ignored) {}
        }
        return out.toString();
    }

    /** Read recent text messages in the inbox as JSON [{from, body, date}]. */
    @JavascriptInterface
    public String readSms(String who, int limit) {
        JSONArray out = new JSONArray();
        if (!ensurePerm("android.permission.READ_SMS")) return out.toString();
        Cursor c = null;
        try {
            int n = Math.max(1, Math.min(20, limit <= 0 ? 5 : limit));
            String digits = "";
            if (who != null && !who.trim().isEmpty()) {
                try {
                    JSONObject ct = new JSONObject(contactsFind(who));
                    if (ct.optBoolean("ok")) digits = ct.optString("number", "").replaceAll("[^0-9]", "");
                } catch (Exception ignored) {}
                if (digits.isEmpty()) digits = who.replaceAll("[^0-9]", "");
            }
            c = activity.getContentResolver().query(Uri.parse("content://sms/inbox"),
                    new String[]{"address", "body", "date"}, null, null, "date DESC");
            if (c != null) {
                while (c.moveToNext() && out.length() < n) {
                    String addr = c.getString(0) == null ? "" : c.getString(0);
                    if (!digits.isEmpty()) {
                        String ad = addr.replaceAll("[^0-9]", "");
                        String tail = digits.length() > 7 ? digits.substring(digits.length() - 7) : digits;
                        if (!ad.endsWith(tail)) continue;
                    }
                    JSONObject o = new JSONObject();
                    o.put("from", addr);
                    o.put("body", c.getString(1) == null ? "" : c.getString(1));
                    o.put("date", c.getLong(2));
                    out.put(o);
                }
            }
        } catch (Exception ignored) {
        } finally {
            if (c != null) c.close();
        }
        return out.toString();
    }

    /** Turn auto-answer on or off. When on, Jarvis taps Answer on a ringing call (best effort). */
    @JavascriptInterface
    public boolean setAutoAnswer(boolean on) {
        try {
            activity.getSharedPreferences("jarvis", Context.MODE_PRIVATE).edit().putBoolean("auto_answer", on).apply();
            JarvisAccessibilityService.autoAnswer = on;
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    @JavascriptInterface
    public boolean autoAnswerOn() {
        try {
            return activity.getSharedPreferences("jarvis", Context.MODE_PRIVATE).getBoolean("auto_answer", false);
        } catch (Exception e) {
            return false;
        }
    }

    /** Answer a ringing call now (best effort). */
    @JavascriptInterface
    public boolean answerNow() {
        JarvisAccessibilityService service = JarvisAccessibilityService.instance;
        if (service == null) return false;
        try {
            return service.tryAnswer();
        } catch (Exception e) {
            return false;
        }
    }

    /** Lock the phone, or open the power menu where you can tap Restart or Power off. */
    @JavascriptInterface
    public String powerAction(String mode) {
        JSONObject out = new JSONObject();
        try {
            JarvisAccessibilityService service = JarvisAccessibilityService.instance;
            if (service == null) {
                out.put("ok", false);
                out.put("error", "Turn on phone control in the Phone panel first.");
                return out.toString();
            }
            String m = mode == null ? "power" : mode.toLowerCase(Locale.US);
            if (m.equals("lock")) {
                out.put("ok", service.key("lock"));
                out.put("mode", "lock");
            } else {
                boolean ok = service.key("power");
                out.put("ok", ok);
                out.put("mode", "menu");
                if (!ok) out.put("error", "The power menu needs Android 12 or newer.");
            }
        } catch (Exception e) {
            try { out.put("ok", false); } catch (Exception ignored) {}
        }
        return out.toString();
    }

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
