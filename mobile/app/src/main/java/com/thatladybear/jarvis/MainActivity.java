package com.thatladybear.jarvis;

import android.Manifest;
import android.app.Activity;
import android.app.AlarmManager;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.hardware.camera2.CameraManager;
import android.net.Uri;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Vibrator;
import android.provider.AlarmClock;
import android.provider.CallLog;
import android.provider.Settings;
import android.speech.RecognizerIntent;
import android.speech.tts.TextToSpeech;
import android.view.KeyEvent;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Jarvis Mobile: Bear Red/Black HUD (bundled asset) + native phone bridge. No dependencies. */
public class MainActivity extends Activity {
    private WebView web;
    private TextToSpeech tts;
    private boolean torchOn = false;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(0xFF050000);
        web = new WebView(this);
        web.setLayoutParams(new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        web.setBackgroundColor(0xFF050000);
        root.addView(web);
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(true);
        web.setWebViewClient(new WebViewClient());
        web.addJavascriptInterface(new Bridge(), "JarvisNative");

        tts = new TextToSpeech(this, status -> {
            if (status == TextToSpeech.SUCCESS) tts.setLanguage(Locale.getDefault());
        });
        askPermissions();
        // Always-listen (v1.5.0): resume the wake-word service if Solo's
        // toggle is on, and handle a wake-word hand-off that opened us.
        WakeWordService.startIfEnabled(this);
        if (getIntent() != null && getIntent().getStringExtra("wake_word") != null) {
            // Give the bundled page a moment to load before calling into it.
            new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(
                    () -> js("window.jarvisWakeWord&&jarvisWakeWord()"), 1200);
        }
        String gameFile = getIntent() == null ? null : getIntent().getStringExtra("game_file");
        if (gameFile != null && new java.io.File(gameFile).exists()) {
            web.loadUrl("file://" + gameFile);
        } else {
            web.loadUrl("file:///android_asset/index.html");
        }
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (intent == null) return;
        String gameFile = intent.getStringExtra("game_file");
        if (gameFile != null && new java.io.File(gameFile).exists()) {
            web.loadUrl("file://" + gameFile);
            return;
        }
        if (intent.getStringExtra("screen_read") != null)
            js("window.readScreenAloud&&readScreenAloud()");
        if (intent.getStringExtra("screen_point") != null)
            js("window.pointAtScreen&&pointAtScreen()");
        if (intent.getStringExtra("screen_do") != null)
            js("window.doWhatScreenSays&&doWhatScreenSays()");
        String screenText = intent.getStringExtra("screen_text");
        if (screenText != null) js("window.jarvisScreenText&&jarvisScreenText(" + q(screenText)
                + "," + q(String.valueOf(intent.getStringExtra("screen_package"))) + ")");
        String agentEvent = intent.getStringExtra("agent_event");
        if (agentEvent != null) js("window.jarvisAgentEvent&&jarvisAgentEvent(" + q(agentEvent) + ")");
        if (intent.getStringExtra("voice") != null) js("window.jarvisCapsuleTalk&&jarvisCapsuleTalk()");
        if (intent.getStringExtra("wake_word") != null)
            js("window.jarvisWakeWord&&jarvisWakeWord()");
        String event = intent.getStringExtra("autoplay_event");
        if (event != null) js("window.jarvisAutoplayEvent&&jarvisAutoplayEvent(" + q(event) + ")");
    }

    private void askPermissions() {
        List<String> need = new ArrayList<>();
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
            need.add(Manifest.permission.RECORD_AUDIO);
        if (Build.VERSION.SDK_INT >= 33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            need.add(Manifest.permission.POST_NOTIFICATIONS);
        if (!need.isEmpty()) requestPermissions(need.toArray(new String[0]), 7);
    }

    private void js(String code) { runOnUiThread(() -> web.evaluateJavascript(code, null)); }
    private static String q(String v) { return "'" + v.replace("\\", "\\\\").replace("'", "\\'").replace("\n", " ") + "'"; }

    public class Bridge {
        @JavascriptInterface public void speak(String text) {
            if (tts != null) tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "jarvis");
        }
        @JavascriptInterface public void stopSpeaking() { if (tts != null) tts.stop(); }
        /** Original voice-style presets via pitch/rate only — no actor voice cloning. */
        @JavascriptInterface public void setVoiceStyle(float pitch, float rate) {
            if (tts == null) return;
            tts.setPitch(Math.max(0.5f, Math.min(pitch, 2.0f)));
            tts.setSpeechRate(Math.max(0.5f, Math.min(rate, 1.6f)));
        }

        /* ----- always-on "Hey Jarvis" wake word (v1.5.0) ----- */
        /** Truthful status for the UI toggle: on / starting / off / needs-permission. */
        @JavascriptInterface public String wakeWordStatus() {
            return WakeWordService.status(MainActivity.this);
        }
        /** Turn always-listen on/off. The stored toggle is the truth;
            the service only runs while it is on and mic permission holds. */
        @JavascriptInterface public String setWakeWord(boolean on) {
            WakeWordService.setEnabled(MainActivity.this, on);
            if (!on) {
                WakeWordService.stop(MainActivity.this);
                return "off";
            }
            if (!WakeWordService.hasMicPermission(MainActivity.this)) {
                runOnUiThread(() -> requestPermissions(
                        new String[]{Manifest.permission.RECORD_AUDIO}, 45));
                return "needs-permission";
            }
            WakeWordService.start(MainActivity.this);
            return "on";
        }

        @JavascriptInterface public void listen() {
            runOnUiThread(() -> {
                Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                i.putExtra(RecognizerIntent.EXTRA_PROMPT, "Talk to Jarvis");
                try { startActivityForResult(i, 42); }
                catch (Exception e) { js("window.jarvisHeard&&jarvisHeard('')"); toast("No speech recognizer on this device"); }
            });
        }

        @JavascriptInterface public void openUrl(String url) {
            try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url))); }
            catch (Exception e) { toast("Could not open that link"); }
        }

        @JavascriptInterface public String openApp(String name) {
            String wanted = name.toLowerCase(Locale.ROOT).trim();
            Intent main = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
            for (ResolveInfo info : getPackageManager().queryIntentActivities(main, 0)) {
                String label = String.valueOf(info.loadLabel(getPackageManager()));
                if (label.toLowerCase(Locale.ROOT).contains(wanted)) {
                    Intent launch = getPackageManager().getLaunchIntentForPackage(info.activityInfo.packageName);
                    if (launch != null) { startActivity(launch); return label; }
                }
            }
            return "";
        }

        @JavascriptInterface public void dial(String number) {
            try { startActivity(new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(number)))); }
            catch (Exception e) { toast("Could not open the dialer"); }
        }
        @JavascriptInterface public void smsDraft(String body) {
            Intent i = new Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:"));
            i.putExtra("sms_body", body);
            try { startActivity(i); } catch (Exception e) { toast("No messaging app found"); }
        }
        @JavascriptInterface public void emailDraft(String subject, String body) {
            Intent i = new Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:"));
            i.putExtra(Intent.EXTRA_SUBJECT, subject);
            i.putExtra(Intent.EXTRA_TEXT, body);
            try { startActivity(i); } catch (Exception e) { toast("No email app found"); }
        }
        @JavascriptInterface public void maps(String query) {
            openUrl("https://www.google.com/maps/search/" + Uri.encode(query));
        }
        @JavascriptInterface public void share(String text) {
            Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain");
            i.putExtra(Intent.EXTRA_TEXT, text);
            startActivity(Intent.createChooser(i, "Share with"));
        }
        @JavascriptInterface public void copy(String text) {
            ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Jarvis", text));
            toast("Copied");
        }
        @JavascriptInterface public void setAlarm(int hour, int minute, String label) {
            Intent i = new Intent(AlarmClock.ACTION_SET_ALARM)
                    .putExtra(AlarmClock.EXTRA_HOUR, hour)
                    .putExtra(AlarmClock.EXTRA_MINUTES, minute)
                    .putExtra(AlarmClock.EXTRA_MESSAGE, label)
                    .putExtra(AlarmClock.EXTRA_SKIP_UI, false);
            try { startActivity(i); } catch (Exception e) { toast("No clock app found"); }
        }
        @JavascriptInterface public void remindInMinutes(int minutes, String label) {
            long when = System.currentTimeMillis() + Math.max(1, minutes) * 60000L;
            Intent i = new Intent(MainActivity.this, ReminderReceiver.class).putExtra("label", label);
            PendingIntent pi = PendingIntent.getBroadcast(MainActivity.this,
                    (int) (when % Integer.MAX_VALUE), i,
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            AlarmManager am = (AlarmManager) getSystemService(ALARM_SERVICE);
            if (am != null) am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, when, pi);
            ensureChannel();
        }
        @JavascriptInterface public String battery() {
            BatteryManager bm = (BatteryManager) getSystemService(BATTERY_SERVICE);
            int level = bm == null ? -1 : bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
            return level < 0 ? "unknown" : level + "%";
        }
        @JavascriptInterface public String deviceInfo() {
            return Build.MANUFACTURER + " " + Build.MODEL + ", Android " + Build.VERSION.RELEASE
                    + " (API " + Build.VERSION.SDK_INT + ")";
        }
        @JavascriptInterface public String torch() {
            try {
                CameraManager cm = (CameraManager) getSystemService(CAMERA_SERVICE);
                String id = cm.getCameraIdList()[0];
                torchOn = !torchOn;
                cm.setTorchMode(id, torchOn);
                return torchOn ? "on" : "off";
            } catch (Exception e) { return "unavailable"; }
        }
        @JavascriptInterface public void vibrate(int ms) {
            Vibrator v = (Vibrator) getSystemService(VIBRATOR_SERVICE);
            if (v != null) v.vibrate(Math.max(10, Math.min(ms, 2000)));
        }
        @JavascriptInterface public void openSettings(String which) {
            String action;
            switch (which == null ? "" : which.toLowerCase(Locale.ROOT)) {
                case "wifi": action = Settings.ACTION_WIFI_SETTINGS; break;
                case "bluetooth": action = Settings.ACTION_BLUETOOTH_SETTINGS; break;
                case "sound": action = Settings.ACTION_SOUND_SETTINGS; break;
                case "battery": action = Settings.ACTION_BATTERY_SAVER_SETTINGS; break;
                case "display": action = Settings.ACTION_DISPLAY_SETTINGS; break;
                case "apps": action = Settings.ACTION_APPLICATION_SETTINGS; break;
                case "location": action = Settings.ACTION_LOCATION_SOURCE_SETTINGS; break;
                default: action = Settings.ACTION_SETTINGS;
            }
            try { startActivity(new Intent(action)); } catch (Exception e) { toast("Could not open Settings"); }
        }
        /* ----- game autoplay (accessibility service, user permission) ----- */
        @JavascriptInterface public void openAccessibilitySettings() {
            try { startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)); }
            catch (Exception e) { toast("Could not open Accessibility settings"); }
            toast("Turn on Jarvis Autoplay, then come back");
        }
        @JavascriptInterface public String autoplayStatus() { return JarvisAutoplayService.status(); }
        @JavascriptInterface public String startAutoplay(String gameName, int minutes, String style) {
            if (!JarvisAutoplayService.isReady())
                return "Permission needed first: tap “Turn on permission” and turn on Jarvis Autoplay.";
            String opened = openApp(gameName);
            String result = JarvisAutoplayService.instance.startSession(gameName, minutes, style);
            return (opened.isEmpty() ? "Open the game yourself, then Jarvis will play. " : "Opening " + opened + ". ") + result;
        }
        @JavascriptInterface public String stopAutoplay() {
            if (JarvisAutoplayService.instance != null)
                JarvisAutoplayService.instance.stopSession("Autoplay stopped.");
            return "Autoplay stopped.";
        }


        /* ----- Jarvis Agent: games first, apps too ----- */
        @JavascriptInterface public String showCapsule() {
            if (!JarvisAutoplayService.isReady())
                return "Permission needed first: turn on Jarvis in Accessibility settings, then the capsule can float over your games.";
            JarvisAutoplayService.instance.showCapsule();
            return "Capsule on screen. Tap 🐻 Jarvis to open Ask screen / hold-to-talk. ■ STOP always works.";
        }
        @JavascriptInterface public String hideCapsule() {
            if (JarvisAutoplayService.instance != null) JarvisAutoplayService.instance.hideCapsule();
            return "Capsule hidden.";
        }
        @JavascriptInterface public String askScreen() {
            if (!JarvisAutoplayService.isReady()) return "";
            if (JarvisAutoplayService.instance.isBlockedPackage(
                    JarvisAutoplayService.instance.screenPackage())) return "BLOCKED_APP";
            return JarvisAutoplayService.instance.screenText();
        }
        @JavascriptInterface public String annotateScreen(String label) {
            if (!JarvisAutoplayService.isReady())
                return "Permission needed first: turn on Jarvis in Accessibility settings.";
            return JarvisAutoplayService.instance.annotate(label);
        }
        @JavascriptInterface public String typeOnScreen(String text) {
            if (!JarvisAutoplayService.isReady())
                return "Permission needed first: turn on Jarvis in Accessibility settings.";
            return JarvisAutoplayService.instance.typeText(text);
        }
        @JavascriptInterface public String navigateScreen(String where) {
            if (!JarvisAutoplayService.isReady())
                return "Permission needed first: turn on Jarvis in Accessibility settings.";
            return JarvisAutoplayService.instance.navigate(where);
        }
        @JavascriptInterface public String agentStatus() {
            return JarvisAutoplayService.isReady() ? JarvisAutoplayService.instance.agentStatus()
                    : "Permission needed: turn on Jarvis in Accessibility settings.";
        }
        @JavascriptInterface public String runAgentTask(String goal, String stepsJson,
                                                       int maxSteps, boolean approvedRisky) {
            if (!JarvisAutoplayService.isReady())
                return "Permission needed first: turn on Jarvis in Accessibility settings.";
            return JarvisAutoplayService.instance.runAgentTask(goal, stepsJson, maxSteps, approvedRisky);
        }
        @JavascriptInterface public String stopAgent() {
            if (JarvisAutoplayService.instance != null) {
                JarvisAutoplayService.instance.stopAgentTask("Stopped by you.");
                JarvisAutoplayService.instance.stopSession("Stopped by you.");
            }
            return "Stopped.";
        }
        @JavascriptInterface public String agentData() { return AgentStore.allJson(MainActivity.this); }

        // ---- GitHub connect: token encrypted with AndroidKeyStore, remembered once ----
        private android.content.SharedPreferences ghPrefs() {
            return getSharedPreferences("jarvis_github", MODE_PRIVATE);
        }
        private javax.crypto.SecretKey ghKey() throws Exception {
            java.security.KeyStore ks = java.security.KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            if (!ks.containsAlias("jarvis_github_key")) {
                android.security.keystore.KeyGenParameterSpec spec =
                    new android.security.keystore.KeyGenParameterSpec.Builder(
                        "jarvis_github_key",
                        android.security.keystore.KeyProperties.PURPOSE_ENCRYPT
                        | android.security.keystore.KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(android.security.keystore.KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(android.security.keystore.KeyProperties.ENCRYPTION_PADDING_NONE)
                    .build();
                javax.crypto.KeyGenerator kg = javax.crypto.KeyGenerator.getInstance(
                    android.security.keystore.KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
                kg.init(spec); kg.generateKey();
            }
            return ((java.security.KeyStore.SecretKeyEntry) ks.getEntry("jarvis_github_key", null)).getSecretKey();
        }
        /** Save Solo's GitHub token encrypted on this device only. Returns login. */
        @JavascriptInterface public String ghSaveToken(String token, String login) {
            try {
                javax.crypto.Cipher c = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding");
                c.init(javax.crypto.Cipher.ENCRYPT_MODE, ghKey());
                byte[] enc = c.doFinal(token.trim().getBytes("UTF-8"));
                ghPrefs().edit()
                    .putString("enc", android.util.Base64.encodeToString(enc, android.util.Base64.NO_WRAP))
                    .putString("iv", android.util.Base64.encodeToString(c.getIV(), android.util.Base64.NO_WRAP))
                    .putString("login", login == null ? "" : login)
                    .apply();
                return login == null ? "" : login;
            } catch (Exception e) { return ""; }
        }
        /** Decrypted token for the GitHub screen only; never logged or shown. */
        @JavascriptInterface public String ghLoadToken() {
            try {
                String enc = ghPrefs().getString("enc", "");
                String iv = ghPrefs().getString("iv", "");
                if (enc.isEmpty() || iv.isEmpty()) return "";
                javax.crypto.Cipher c = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding");
                c.init(javax.crypto.Cipher.DECRYPT_MODE, ghKey(),
                    new javax.crypto.spec.GCMParameterSpec(128,
                        android.util.Base64.decode(iv, android.util.Base64.NO_WRAP)));
                return new String(c.doFinal(
                    android.util.Base64.decode(enc, android.util.Base64.NO_WRAP)), "UTF-8");
            } catch (Exception e) { return ""; }
        }
        @JavascriptInterface public String ghLogin() { return ghPrefs().getString("login", ""); }
        @JavascriptInterface public void ghForget() { ghPrefs().edit().clear().apply(); }
        @JavascriptInterface public void setBlockedApps(String csv) {
            AgentStore.setBlockedApps(MainActivity.this, csv);
        }
        @JavascriptInterface public String scheduleAgentTask(String taskJson, long whenMillis) {
            try {
                org.json.JSONObject task = new org.json.JSONObject(taskJson);
                AgentStore.saveScheduled(MainActivity.this, task);
                AgentTaskReceiver.schedule(MainActivity.this, task,
                        Math.max(whenMillis, System.currentTimeMillis() + 60000));
                AgentStore.addHistory(MainActivity.this, "scheduled",
                        task.optString("title", "Jarvis task"), "Scheduled.");
                return "Scheduled: " + task.optString("title", "Jarvis task");
            } catch (Exception e) { return "Could not schedule that."; }
        }
        @JavascriptInterface public void pickFileText() {
            runOnUiThread(() -> {
                Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT)
                        .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                try { startActivityForResult(i, 43); }
                catch (Exception e) { toast("No file picker found"); }
            });
        }
        @JavascriptInterface public String callLogSummary() {
            if (checkSelfPermission(Manifest.permission.READ_CALL_LOG)
                    != PackageManager.PERMISSION_GRANTED) {
                runOnUiThread(() -> requestPermissions(
                        new String[]{Manifest.permission.READ_CALL_LOG}, 44));
                return "PERMISSION_NEEDED";
            }
            int incoming = 0, outgoing = 0, missed = 0; long talkSeconds = 0;
            StringBuilder recent = new StringBuilder();
            try (android.database.Cursor c = getContentResolver().query(
                    CallLog.Calls.CONTENT_URI,
                    new String[]{CallLog.Calls.TYPE, CallLog.Calls.DURATION, CallLog.Calls.CACHED_NAME},
                    null, null, CallLog.Calls.DATE + " DESC")) {
                int n = 0;
                while (c != null && c.moveToNext() && n < 100) {
                    n++;
                    int type = c.getInt(0); long dur = c.getLong(1);
                    if (type == CallLog.Calls.INCOMING_TYPE) incoming++;
                    else if (type == CallLog.Calls.OUTGOING_TYPE) outgoing++;
                    else if (type == CallLog.Calls.MISSED_TYPE) missed++;
                    talkSeconds += dur;
                    if (recent.length() < 300) {
                        String name = c.getString(2);
                        recent.append(name == null || name.isEmpty() ? "Unknown" : name)
                              .append(" (").append(type == CallLog.Calls.MISSED_TYPE ? "missed"
                                      : dur + "s").append("); ");
                    }
                }
            } catch (Exception e) { return "Could not read the call log."; }
            return "Last calls: " + incoming + " incoming, " + outgoing + " outgoing, "
                    + missed + " missed. Talk time about " + (talkSeconds / 60) + " minutes. Recent: " + recent;
        }

        /** Read a bundled text asset (real-human character kit for created
            games). Only human/ kit files, size-capped. */
        @JavascriptInterface public String readAsset(String path) {
            try {
                if (path == null || !path.startsWith("human/") || path.contains("..")) return "";
                java.io.InputStream in = getAssets().open(path);
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
                byte[] buf = new byte[65536]; int n, total = 0;
                while ((n = in.read(buf)) > 0) { total += n; if (total > 3000000) return ""; out.write(buf, 0, n); }
                in.close();
                return out.toString("UTF-8");
            } catch (Exception e) { return ""; }
        }

        /* ----- phone-to-computer link: auto-discovery + Allow pairing -----
           The phone finds the PC by itself on the same WiFi (UDP probe on
           8766 + PC announcements on 8767). No IP typing, no codes. Result
           returns via window.jarvisPcResult(requestId, jsonText). */
        @JavascriptInterface public void discoverPc(final String requestId) {
            new Thread(() -> {
                String found = null;
                java.net.DatagramSocket probe = null, listen = null;
                try {
                    // Listen for the PC's own announcements (port 8767).
                    listen = new java.net.DatagramSocket(null);
                    listen.setReuseAddress(true);
                    listen.bind(new java.net.InetSocketAddress(8767));
                    listen.setSoTimeout(400);
                    // Probe socket: ask on 8766, the PC answers this socket.
                    probe = new java.net.DatagramSocket();
                    probe.setBroadcast(true);
                    probe.setSoTimeout(400);
                    byte[] magic = "JARVIS_DISCOVER".getBytes("UTF-8");
                    java.net.DatagramPacket ask = new java.net.DatagramPacket(
                        magic, magic.length,
                        java.net.InetAddress.getByName("255.255.255.255"), 8766);
                    long deadline = System.currentTimeMillis() + 6000;
                    long lastAsk = 0;
                    byte[] buf = new byte[1024];
                    while (found == null && System.currentTimeMillis() < deadline) {
                        if (System.currentTimeMillis() - lastAsk > 1200) {
                            lastAsk = System.currentTimeMillis();
                            try { probe.send(ask); } catch (Exception ignored) { }
                        }
                        for (java.net.DatagramSocket sock
                                : new java.net.DatagramSocket[]{probe, listen}) {
                            try {
                                java.net.DatagramPacket pkt =
                                    new java.net.DatagramPacket(buf, buf.length);
                                sock.receive(pkt);
                                String text = new String(pkt.getData(), pkt.getOffset(),
                                    pkt.getLength(), "UTF-8");
                                org.json.JSONObject j = new org.json.JSONObject(text);
                                if ("jarvis".equals(j.optString("app"))
                                        && j.optBoolean("phoneLink")) {
                                    String ip = pkt.getAddress().getHostAddress();
                                    if (isPrivateLanIp(ip)) {
                                        found = "{\"ok\":true,\"ip\":\"" + ip
                                            + "\",\"name\":\""
                                            + j.optString("name", "PC").replace("\"", "'")
                                            + "\",\"port\":" + j.optInt("port", 8765) + "}";
                                    }
                                }
                            } catch (java.net.SocketTimeoutException ignored) { }
                              catch (Exception ignored) { }
                        }
                    }
                } catch (Exception ignored) { }
                try { if (probe != null) probe.close(); } catch (Exception ignored) { }
                try { if (listen != null) listen.close(); } catch (Exception ignored) { }
                final String result = found != null ? found
                    : "{\"ok\":false,\"error\":\"No computer found.\"}";
                js("window.jarvisPcResult&&jarvisPcResult(" + q(requestId) + "," + q(result) + ")");
            }).start();
        }

        /** POST/GET to Jarvis on the computer. Only private LAN addresses and
            only /api/phone-link/* and /api/tablet/* paths are allowed; result
            returns via window.jarvisPcResult(requestId, jsonText). No cloud. */
        @JavascriptInterface public void pcRequest(final String requestId, final String ip,
                                                   final String path, final String session,
                                                   final String bodyJson) {
            new Thread(() -> {
                String out;
                try {
                    if (!isPrivateLanIp(ip)) throw new Exception(
                        "That is not a home WiFi address. Jarvis on your computer must be on the same WiFi.");
                    String pathOnly = path == null ? "" : path.split("\\?")[0];
                    if (!(pathOnly.startsWith("/api/tablet/")
                            || pathOnly.startsWith("/api/phone-link/")))
                        throw new Exception("Bad computer-link path.");
                    java.net.URL url = new java.net.URL("http://" + ip.trim() + ":8765" + path);
                    java.net.HttpURLConnection c =
                        (java.net.HttpURLConnection) url.openConnection();
                    c.setConnectTimeout(5000); c.setReadTimeout(15000);
                    if (session != null && !session.isEmpty())
                        c.setRequestProperty("X-Jarvis-Session", session);
                    if (bodyJson != null && !bodyJson.isEmpty()) {
                        c.setRequestMethod("POST");
                        c.setDoOutput(true);
                        c.setRequestProperty("Content-Type", "application/json");
                        java.io.OutputStream os = c.getOutputStream();
                        os.write(bodyJson.getBytes("UTF-8")); os.close();
                    }
                    java.io.InputStream in = c.getResponseCode() >= 400
                        ? c.getErrorStream() : c.getInputStream();
                    StringBuilder sb = new StringBuilder();
                    if (in != null) {
                        java.io.BufferedReader r = new java.io.BufferedReader(
                            new java.io.InputStreamReader(in, "UTF-8"));
                        String line; while ((line = r.readLine()) != null) sb.append(line);
                    }
                    out = sb.length() > 0 ? sb.toString()
                        : "{\"ok\":false,\"error\":\"No answer from your computer.\"}";
                } catch (Exception e) {
                    out = "{\"ok\":false,\"error\":\"Could not reach Jarvis on your computer. "
                        + "Same WiFi? Jarvis open on the computer?\"}";
                }
                final String result = out;
                js("window.jarvisPcResult&&jarvisPcResult(" + q(requestId) + "," + q(result) + ")");
            }).start();
        }
        /* ----- engine delivery: download a built game's APK from the paired
           computer and open Android's own install prompt. The download rides
           the phone session; Android's Install tap always stays Solo's. ----- */
        @JavascriptInterface public void pcDownloadApk(final String requestId, final String ip,
                                                       final String project, final String session) {
            new Thread(() -> {
                String out;
                try {
                    if (!isPrivateLanIp(ip)) throw new Exception(
                        "That is not a home WiFi address. Use the IP shown on your computer.");
                    String slug = project == null ? "" : project.replaceAll("[^A-Za-z0-9._-]", "-");
                    java.net.URL url = new java.net.URL("http://" + ip.trim()
                        + ":8765/api/tablet/apk?project=" + java.net.URLEncoder.encode(slug, "UTF-8"));
                    java.net.HttpURLConnection c =
                        (java.net.HttpURLConnection) url.openConnection();
                    c.setConnectTimeout(5000); c.setReadTimeout(60000);
                    if (session != null && !session.isEmpty())
                        c.setRequestProperty("X-Jarvis-Session", session);
                    int code = c.getResponseCode();
                    if (code >= 400) throw new Exception("computer said no " + code);
                    java.io.File dir = new java.io.File(getExternalFilesDir(null), "JarvisGames");
                    if (!dir.exists()) dir.mkdirs();
                    java.io.File f = new java.io.File(dir, slug + ".apk");
                    try (java.io.InputStream in = c.getInputStream();
                         java.io.FileOutputStream fos = new java.io.FileOutputStream(f)) {
                        byte[] buf = new byte[65536]; int r;
                        while ((r = in.read(buf)) > 0) fos.write(buf, 0, r);
                    }
                    if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
                        out = "{\"ok\":false,\"needsInstallPermission\":true,\"file\":\""
                            + f.getName() + "\",\"error\":\"The game is on your phone. "
                            + "Allow installs for Jarvis once, then tap Get my game again.\"}";
                    } else {
                        android.net.Uri uri = android.net.Uri.parse(
                            "content://com.thatladybear.jarvis.apkprovider/" + f.getName());
                        Intent i = new Intent(Intent.ACTION_VIEW);
                        i.setDataAndType(uri, "application/vnd.android.package-archive");
                        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION
                            | Intent.FLAG_ACTIVITY_NEW_TASK);
                        startActivity(i);
                        out = "{\"ok\":true,\"file\":\"" + f.getName()
                            + "\",\"bytes\":" + f.length() + "}";
                    }
                } catch (Exception e) {
                    out = "{\"ok\":false,\"error\":\"Could not get the game from your "
                        + "computer. Same WiFi? Jarvis open on the computer? Game built first?\"}";
                }
                final String result = out;
                js("window.jarvisPcResult&&jarvisPcResult(" + q(requestId) + "," + q(result) + ")");
            }).start();
        }

        private boolean isPrivateLanIp(String ip) {
            if (ip == null) return false;
            String[] parts = ip.trim().split("\\.");
            if (parts.length != 4) return false;
            int[] n = new int[4];
            try { for (int i = 0; i < 4; i++) { n[i] = Integer.parseInt(parts[i]);
                    if (n[i] < 0 || n[i] > 255) return false; } }
            catch (Exception e) { return false; }
            return n[0] == 10 || n[0] == 127
                || (n[0] == 192 && n[1] == 168)
                || (n[0] == 172 && n[1] >= 16 && n[1] <= 31)
                || (n[0] == 169 && n[1] == 254);
        }

        /* ----- created games: export + install with permission prompt ----- */
        @JavascriptInterface public String exportGameFile(String fileName, String html) {
            try {
                java.io.File dir = new java.io.File(getExternalFilesDir(null), "JarvisGames");
                if (!dir.exists()) dir.mkdirs();
                java.io.File f = new java.io.File(dir, fileName.replaceAll("[^A-Za-z0-9._-]", "-"));
                java.io.FileOutputStream out = new java.io.FileOutputStream(f);
                out.write(html.getBytes("UTF-8")); out.close();
                return f.getAbsolutePath();
            } catch (Exception e) { return ""; }
        }
        @JavascriptInterface public void requestInstallPermission() {
            if (Build.VERSION.SDK_INT >= 26 && !getPackageManager().canRequestPackageInstalls()) {
                Intent i = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                        Uri.parse("package:" + getPackageName()));
                try { startActivity(i); } catch (Exception e) { toast("Could not open install settings"); }
            } else toast("Installs already allowed for Jarvis");
        }
        @JavascriptInterface public String installCreatedGame(String name, String html) {
            try {
                String slug = name.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9]+", "-");
                java.io.File dir = new java.io.File(getFilesDir(), "games");
                if (!dir.exists()) dir.mkdirs();
                java.io.File f = new java.io.File(dir, slug + ".html");
                java.io.FileOutputStream out = new java.io.FileOutputStream(f);
                out.write(html.getBytes("UTF-8")); out.close();

                Intent open = new Intent(MainActivity.this, MainActivity.class)
                        .setAction(Intent.ACTION_VIEW)
                        .putExtra("game_file", f.getAbsolutePath())
                        .putExtra("game_name", name);
                if (Build.VERSION.SDK_INT >= 26) {
                    android.content.pm.ShortcutManager sm =
                            (android.content.pm.ShortcutManager) getSystemService(SHORTCUT_SERVICE);
                    if (sm != null && sm.isRequestPinShortcutSupported()) {
                        android.content.pm.ShortcutInfo info =
                                new android.content.pm.ShortcutInfo.Builder(MainActivity.this, "game-" + slug)
                                        .setShortLabel(name)
                                        .setLongLabel(name + " — Bear Den game")
                                        .setIcon(android.graphics.drawable.Icon.createWithResource(
                                                MainActivity.this, android.R.drawable.sym_def_app_icon))
                                        .setIntent(open)
                                        .build();
                        sm.requestPinShortcut(info, null);
                        return "Saved. Android is asking to pin “" + name + "” to your home screen — tap Add.";
                    }
                }
                return "Saved inside Jarvis. Open it any time from your Bear Den Store.";
            } catch (Exception e) { return "Install failed: " + e.getMessage(); }
        }
    }

    private void ensureChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
            if (nm != null) nm.createNotificationChannel(new NotificationChannel(
                    "jarvis", "Jarvis reminders", NotificationManager.IMPORTANCE_HIGH));
        }
    }
    private void toast(String msg) { runOnUiThread(() -> Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()); }

    @Override public void onRequestPermissionsResult(int request, String[] perms, int[] grants) {
        super.onRequestPermissionsResult(request, perms, grants);
        // If Solo just granted the mic for always-listen, start it now and
        // refresh the toggle so the UI shows the true state.
        if (WakeWordService.isEnabled(this) && WakeWordService.hasMicPermission(this)) {
            WakeWordService.start(this);
            js("window.jarvisWakeStatus&&jarvisWakeStatus()");
        }
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request == 42) {
            String heard = "";
            if (result == RESULT_OK && data != null) {
                ArrayList<String> list = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
                if (list != null && !list.isEmpty()) heard = list.get(0);
            }
            js("window.jarvisHeard&&jarvisHeard(" + q(heard) + ")");
        }
        if (request == 43 && result == RESULT_OK && data != null && data.getData() != null)
            handlePickedFile(data);
    }

    private void handlePickedFile(Intent data) {
        new Thread(() -> {
            String text = "";
            try (java.io.InputStream in = getContentResolver().openInputStream(data.getData())) {
                byte[] buf = new byte[200000]; int read = 0, r;
                while (in != null && (r = in.read(buf, read, buf.length - read)) > 0) {
                    read += r; if (read >= buf.length) break;
                }
                text = new String(buf, 0, read, "UTF-8");
            } catch (Exception ignored) { }
            final String out = text;
            js("window.jarvisFileText&&jarvisFileText(" + q(out) + ")");
        }).start();
    }

    @Override public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && web != null && web.canGoBack()) { web.goBack(); return true; }
        return super.onKeyDown(keyCode, event);
    }

    @Override protected void onDestroy() {
        if (tts != null) { tts.stop(); tts.shutdown(); }
        super.onDestroy();
    }
}
