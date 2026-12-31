package com.thatladybear.jarvis;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;

import java.util.ArrayList;
import java.util.Locale;

/**
 * Always-on "Hey Jarvis" wake-word listening (v1.5.0).
 *
 * How it works, honestly: Android has no free built-in offline wake-word
 * engine in this no-dependencies app, so this service runs the system
 * SpeechRecognizer in a continuous loop — listen, and on every result,
 * error, or end-of-speech, start listening again after a short pause.
 * Partial and final results are checked for the words "hey jarvis".
 * Depending on the phone, the system recognizer may use the network and
 * may pause on some devices; it is NOT a dedicated low-power wake-word
 * chip. That is why it is a foreground service with a visible
 * notification, a clear on/off toggle, and a real battery cost.
 *
 * The user's on/off choice is stored in SharedPreferences ("jarvis_wake")
 * and is the single source of truth: BootReceiver and MainActivity only
 * start this service when the toggle is ON and mic permission is granted.
 */
public class WakeWordService extends Service implements RecognitionListener {
    public static final String PREFS = "jarvis_wake";
    public static final String KEY_ENABLED = "enabled";
    public static final String ACTION_STOP = "com.thatladybear.jarvis.action.STOP_WAKE_WORD";
    public static final String CHANNEL_ID = "jarvis_wake";
    private static final int NOTIFICATION_ID = 4242;
    private static final long RESTART_DELAY_MS = 1200;
    /** After a wake word fires, stay quiet this long so the in-app Talk
        recognizer can use the microphone without fighting this service. */
    private static final long HANDOFF_PAUSE_MS = 9000;

    public static volatile boolean running = false;

    private final Handler main = new Handler(Looper.getMainLooper());
    private SpeechRecognizer recognizer;
    private boolean listening = false;
    private boolean destroyed = false;
    private long pausedUntil = 0;

    /* ----- shared on/off state (toggle truth) ----- */
    public static boolean isEnabled(Context ctx) {
        return ctx.getSharedPreferences(PREFS, MODE_PRIVATE).getBoolean(KEY_ENABLED, false);
    }
    public static void setEnabled(Context ctx, boolean on) {
        SharedPreferences p = ctx.getSharedPreferences(PREFS, MODE_PRIVATE);
        p.edit().putBoolean(KEY_ENABLED, on).apply();
    }
    public static boolean hasMicPermission(Context ctx) {
        return ctx.checkSelfPermission(Manifest.permission.RECORD_AUDIO)
                == PackageManager.PERMISSION_GRANTED;
    }
    /** Start listening if (and only if) the toggle is on + mic allowed. */
    public static boolean startIfEnabled(Context ctx) {
        if (!isEnabled(ctx) || !hasMicPermission(ctx)) return false;
        Intent i = new Intent(ctx, WakeWordService.class);
        if (Build.VERSION.SDK_INT >= 26) ctx.startForegroundService(i);
        else ctx.startService(i);
        return true;
    }
    public static void start(Context ctx) {
        Intent i = new Intent(ctx, WakeWordService.class);
        if (Build.VERSION.SDK_INT >= 26) ctx.startForegroundService(i);
        else ctx.startService(i);
    }
    public static void stop(Context ctx) {
        ctx.stopService(new Intent(ctx, WakeWordService.class));
    }
    /** Status string for the app UI: on / off / needs-permission. */
    public static String status(Context ctx) {
        if (!isEnabled(ctx)) return "off";
        if (!hasMicPermission(ctx)) return "needs-permission";
        return running ? "on" : "starting";
    }

    @Override public void onCreate() {
        super.onCreate();
        running = true;
        ensureChannel();
        startForegroundWithNotification();
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            // No recognizer on this device: say so in the notification and stop.
            notifyText("Always listen is unavailable: no speech recognizer on this phone.");
            stopSelf();
            return;
        }
        scheduleListen(300);
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACTION_STOP.equals(intent.getAction())) {
            setEnabled(this, false);
            stopSelf();
            return START_NOT_STICKY;
        }
        if (!isEnabled(this) || !hasMicPermission(this)) { stopSelf(); return START_NOT_STICKY; }
        startForegroundWithNotification();
        scheduleListen(300);
        return START_STICKY;
    }

    private void startForegroundWithNotification() {
        Notification n = buildNotification("Listening for \u201CHey Jarvis\u201D\u2026");
        if (Build.VERSION.SDK_INT >= 34) {
            startForeground(NOTIFICATION_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
        } else {
            startForeground(NOTIFICATION_ID, n);
        }
    }

    private Notification buildNotification(String text) {
        Intent open = new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent openPi = PendingIntent.getActivity(this, 1, open,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Intent stop = new Intent(this, WakeWordService.class).setAction(ACTION_STOP);
        PendingIntent stopPi = PendingIntent.getService(this, 2, stop,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);
        return b.setContentTitle("Jarvis is listening")
                .setContentText(text)
                .setSmallIcon(android.R.drawable.ic_btn_speak_now)
                .setContentIntent(openPi)
                .setOngoing(true)
                .addAction(android.R.drawable.ic_menu_close_clear_cancel, "Turn off", stopPi)
                .build();
    }

    private void notifyText(String text) {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (nm != null) nm.notify(NOTIFICATION_ID, buildNotification(text));
    }

    private void ensureChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
            if (nm != null) nm.createNotificationChannel(new NotificationChannel(
                    CHANNEL_ID, "Jarvis always listen", NotificationManager.IMPORTANCE_LOW));
        }
    }

    /* ----- the continuous recognizer loop ----- */
    private void scheduleListen(long delayMs) {
        if (destroyed) return;
        main.removeCallbacks(this::startListening);
        main.postDelayed(this::startListening, delayMs);
    }

    private void startListening() {
        if (destroyed || listening) return;
        if (!isEnabled(this) || !hasMicPermission(this)) { stopSelf(); return; }
        long wait = pausedUntil - System.currentTimeMillis();
        if (wait > 0) { scheduleListen(wait); return; }
        try {
            if (recognizer == null) {
                recognizer = SpeechRecognizer.createSpeechRecognizer(this);
                recognizer.setRecognitionListener(this);
            }
            Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                    RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            i.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
            i.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3);
            i.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 1500L);
            listening = true;
            recognizer.startListening(i);
        } catch (Exception e) {
            listening = false;
            scheduleListen(RESTART_DELAY_MS);
        }
    }

    private void stopRecognizer() {
        listening = false;
        if (recognizer != null) {
            try { recognizer.stopListening(); } catch (Exception ignored) { }
            try { recognizer.destroy(); } catch (Exception ignored) { }
            recognizer = null;
        }
    }

    static boolean isWakePhrase(String heard) {
        if (heard == null) return false;
        String t = heard.toLowerCase(Locale.ROOT).replaceAll("[^a-z ]", " ").replaceAll(" +", " ").trim();
        return t.contains("hey jarvis") || t.contains("heyjarvis")
                || (t.startsWith("jarvis") && t.length() <= 12);
    }

    private void onWakeWordHeard() {
        // Hand off into the app's existing voice interaction: open
        // MainActivity, which calls window.jarvisWakeWord() -> Talk.
        pausedUntil = System.currentTimeMillis() + HANDOFF_PAUSE_MS;
        stopRecognizer();
        Intent open = new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP
                        | Intent.FLAG_ACTIVITY_CLEAR_TOP)
                .putExtra("wake_word", "hey_jarvis");
        try { startActivity(open); } catch (Exception ignored) { }
        scheduleListen(HANDOFF_PAUSE_MS);
    }

    /* ----- RecognitionListener: every exit path restarts the loop ----- */
    @Override public void onResults(Bundle results) {
        listening = false;
        if (checkResults(results)) { return; }
        scheduleListen(RESTART_DELAY_MS);
    }
    @Override public void onPartialResults(Bundle partial) {
        if (checkResults(partial)) return;
    }
    private boolean checkResults(Bundle b) {
        if (b == null) return false;
        ArrayList<String> list = b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        if (list == null) return false;
        for (String s : list) {
            if (isWakePhrase(s)) { onWakeWordHeard(); return true; }
        }
        return false;
    }
    @Override public void onError(int error) {
        listening = false;
        // ERROR_NO_MATCH / ERROR_SPEECH_TIMEOUT are normal in a quiet room;
        // everything just restarts. A short backoff avoids a hot spin loop.
        long delay = (error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY
                || error == SpeechRecognizer.ERROR_CLIENT) ? 2500 : RESTART_DELAY_MS;
        stopRecognizer();
        scheduleListen(delay);
    }
    @Override public void onEndOfSpeech() { listening = false; scheduleListen(RESTART_DELAY_MS); }
    @Override public void onReadyForSpeech(Bundle params) { }
    @Override public void onBeginningOfSpeech() { }
    @Override public void onRmsChanged(float rmsdB) { }
    @Override public void onBufferReceived(byte[] buffer) { }
    @Override public void onEvent(int eventType, Bundle params) { }

    @Override public void onDestroy() {
        destroyed = true;
        running = false;
        main.removeCallbacksAndMessages(null);
        stopRecognizer();
        super.onDestroy();
    }

    @Override public IBinder onBind(Intent intent) { return null; }
}
