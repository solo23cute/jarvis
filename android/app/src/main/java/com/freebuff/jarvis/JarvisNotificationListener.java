package com.freebuff.jarvis;

import android.app.Notification;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;

import org.json.JSONObject;

import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Forwards the phone's notifications to the Jarvis PC server, where
 * Jarvis queues them under Solo's rules and reads them aloud
 * (see notifications_aloud.py / docs/NOTIFICATIONS-ALOUD.md).
 *
 * Android only lets an app see other apps' notifications through a
 * NotificationListenerService, and only after the user grants
 * "Notification access" to Jarvis in Android Settings. Until that
 * grant, this service simply never runs — nothing is collected.
 *
 * The destination is the same PC address the app already uses for the
 * phone bridge (SharedPreferences "jarvis" / "server_url", of the form
 * http://192.168.1.20:8765/?token=...). Each notification is POSTed to
 * /api/phone/notifications with that token. Everything stays on the
 * home Wi-Fi; nothing goes anywhere else.
 *
 * HONEST LIMIT: this forwards notifications TO the PC. It does not yet
 * deliver voice replies back into a conversation — pressing another
 * app's notification Reply action from here is not wired up, and the
 * PC side says so plainly when a reply cannot be delivered.
 */
public class JarvisNotificationListener extends NotificationListenerService {

    private final ExecutorService io = Executors.newSingleThreadExecutor();

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        if (sbn == null) return;
        // Skip our own app's notifications and ongoing/quiet system ones.
        if (getPackageName().equals(sbn.getPackageName())) return;
        Notification n = sbn.getNotification();
        if (n == null) return;
        if ((n.flags & Notification.FLAG_ONGOING_EVENT) != 0) return;

        Bundle extras = n.extras != null ? n.extras : new Bundle();
        String title = charSeq(extras.getCharSequence(Notification.EXTRA_TITLE));
        String text = charSeq(extras.getCharSequence(Notification.EXTRA_BIG_TEXT));
        if (text.isEmpty()) text = charSeq(extras.getCharSequence(Notification.EXTRA_TEXT));
        if (title.isEmpty() && text.isEmpty()) return;

        boolean isMessage = Notification.CATEGORY_MESSAGE.equals(n.category);
        boolean canReply = false;
        if (n.actions != null) {
            for (Notification.Action a : n.actions) {
                if (a != null && a.getRemoteInputs() != null && a.getRemoteInputs().length > 0) {
                    canReply = true;
                    break;
                }
            }
        }

        final JSONObject body = new JSONObject();
        try {
            body.put("app", sbn.getPackageName());
            body.put("app_name", appLabel(sbn.getPackageName()));
            body.put("title", title);
            body.put("text", text);
            body.put("sender", isMessage ? title : "");
            body.put("kind", isMessage ? "message" : "notification");
            body.put("key", sbn.getKey());
            body.put("can_reply", canReply);
            body.put("when", sbn.getPostTime());
        } catch (Exception ignored) {
            return;
        }
        io.execute(() -> post(body));
    }

    private void post(JSONObject body) {
        SharedPreferences prefs = getSharedPreferences("jarvis", Context.MODE_PRIVATE);
        String saved = prefs.getString("server_url", "");
        if (saved == null || saved.isEmpty()) return;  // PC not set up in the app yet
        HttpURLConnection conn = null;
        try {
            URL base = new URL(saved);
            StringBuilder endpoint = new StringBuilder();
            endpoint.append(base.getProtocol()).append("://").append(base.getAuthority());
            endpoint.append("/api/phone/notifications");
            if (base.getQuery() != null && !base.getQuery().isEmpty()) {
                endpoint.append("?").append(base.getQuery());  // carries the token
            }
            conn = (HttpURLConnection) new URL(endpoint.toString()).openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(5000);
            conn.setReadTimeout(5000);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/json");
            byte[] bytes = body.toString().getBytes(StandardCharsets.UTF_8);
            try (OutputStream out = conn.getOutputStream()) {
                out.write(bytes);
            }
            conn.getResponseCode();  // fire and forget: a missed PC is not an error worth retrying
        } catch (Exception ignored) {
            // PC off or off-network: the notification is simply not forwarded.
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private String appLabel(String pkg) {
        try {
            PackageManager pm = getPackageManager();
            ApplicationInfo info = pm.getApplicationInfo(pkg, 0);
            CharSequence label = pm.getApplicationLabel(info);
            return label != null ? label.toString() : pkg;
        } catch (Exception e) {
            return pkg;
        }
    }

    private static String charSeq(CharSequence cs) {
        return cs == null ? "" : cs.toString().trim();
    }
}
