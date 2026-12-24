package com.thatladybear.jarvis;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.Build;

import org.json.JSONObject;

/** Fires a scheduled Jarvis task (game session first-class, app task too).
 *  Conditions (charging / battery level) are checked at fire time; if unmet the
 *  task is skipped and logged — never forced. If the accessibility permission is
 *  off, Solo just gets a notification to tap. */
public class AgentTaskReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        String id = intent.getStringExtra("task_id");
        JSONObject task = id == null ? null : AgentStore.scheduledById(context, id);
        if (task == null) return;
        String title = task.optString("title", "Jarvis task");
        String condition = task.optString("condition", "any");

        if (!conditionMet(context, condition)) {
            AgentStore.addHistory(context, "scheduled", title,
                    "Skipped: condition not met (" + condition + ").");
            notify(context, "Jarvis task skipped", title + " — condition not met (" + condition + ").");
        } else if (JarvisAutoplayService.isReady()) {
            String kind = task.optString("kind", "game");
            if ("game".equals(kind)) {
                JarvisAutoplayService.instance.startSession(
                        task.optString("target", title),
                        Math.max(1, Math.min(task.optInt("minutes", 15), 120)),
                        task.optString("style", "active"));
                AgentStore.addHistory(context, "scheduled", title, "Game session started.");
            } else {
                JarvisAutoplayService.instance.runAgentTask(title,
                        task.optString("steps", "[]"), task.optInt("maxSteps", 20), false);
            }
        } else {
            AgentStore.addHistory(context, "scheduled", title,
                    "Due, but Jarvis permission is off — tap the notification to run it.");
            notify(context, "Jarvis task due", title + " — turn on Jarvis permission or run it in the app.");
        }
        if ("daily".equals(task.optString("repeat"))) {
            schedule(context, task, System.currentTimeMillis() + 24L * 3600 * 1000);
        }
    }

    static boolean conditionMet(Context context, String condition) {
        if (condition == null || condition.isEmpty() || "any".equals(condition)) return true;
        Intent battery = context.registerReceiver(null,
                new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        if (battery == null) return true;
        int status = battery.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
        boolean charging = status == BatteryManager.BATTERY_STATUS_CHARGING
                || status == BatteryManager.BATTERY_STATUS_FULL;
        int level = battery.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
        int scale = battery.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
        int pct = scale > 0 ? level * 100 / scale : level;
        if ("charging".equals(condition)) return charging;
        if (condition.startsWith("battery>=")) {
            try { return pct >= Integer.parseInt(condition.substring(9).trim()); }
            catch (Exception e) { return true; }
        }
        return true;
    }

    static void schedule(Context context, JSONObject task, long when) {
        Intent i = new Intent(context, AgentTaskReceiver.class)
                .putExtra("task_id", task.optString("id"));
        PendingIntent pi = PendingIntent.getBroadcast(context,
                task.optString("id").hashCode(), i,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        AlarmManager am = (AlarmManager) context.getSystemService(Context.ALARM_SERVICE);
        if (am != null) am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, when, pi);
    }

    private void notify(Context context, String title, String text) {
        NotificationManager nm = (NotificationManager)
                context.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel(
                    "jarvis", "Jarvis reminders", NotificationManager.IMPORTANCE_HIGH));
        }
        Intent open = new Intent(context, MainActivity.class);
        PendingIntent pi = PendingIntent.getActivity(context, 0, open,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(context, "jarvis")
                : new Notification.Builder(context);
        b.setContentTitle(title).setContentText(text)
         .setSmallIcon(android.R.drawable.ic_dialog_info)
         .setContentIntent(pi).setAutoCancel(true);
        nm.notify((int) (System.currentTimeMillis() % Integer.MAX_VALUE), b.build());
    }
}
