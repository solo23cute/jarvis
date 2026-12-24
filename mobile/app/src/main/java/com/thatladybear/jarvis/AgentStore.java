package com.thatladybear.jarvis;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;

/** Jarvis Agent memory on-device only: task history, learned skills, scheduled tasks, blocked apps.
 *  No model keys are ever stored here. Original implementation, feature-inspired only. */
final class AgentStore {
    private AgentStore() {}
    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("jarvis_agent", Context.MODE_PRIVATE);
    }
    private static JSONArray arr(Context c, String key) {
        try { return new JSONArray(prefs(c).getString(key, "[]")); }
        catch (Exception e) { return new JSONArray(); }
    }
    private static void put(Context c, String key, JSONArray a) {
        prefs(c).edit().putString(key, a.toString()).apply();
    }
    static void addHistory(Context c, String kind, String title, String detail) {
        try {
            JSONArray a = arr(c, "history");
            JSONObject o = new JSONObject();
            o.put("at", System.currentTimeMillis()); o.put("kind", kind);
            o.put("title", title); o.put("detail", detail);
            JSONArray out = new JSONArray(); out.put(o);
            for (int i = 0; i < a.length() && i < 79; i++) out.put(a.opt(i));
            put(c, "history", out);
        } catch (Exception ignored) { }
    }
    /** A finished session/task becomes a reusable skill (what worked, where). */
    static void addSkill(Context c, String name, String detail) {
        try {
            JSONArray a = arr(c, "skills");
            for (int i = 0; i < a.length(); i++) {
                JSONObject o = a.optJSONObject(i);
                if (o != null && name.equals(o.optString("name"))) {
                    o.put("detail", detail); o.put("uses", o.optInt("uses") + 1);
                    o.put("at", System.currentTimeMillis()); put(c, "skills", a); return;
                }
            }
            JSONObject o = new JSONObject();
            o.put("name", name); o.put("detail", detail); o.put("uses", 1);
            o.put("at", System.currentTimeMillis());
            JSONArray out = new JSONArray(); out.put(o);
            for (int i = 0; i < a.length() && i < 59; i++) out.put(a.opt(i));
            put(c, "skills", out);
        } catch (Exception ignored) { }
    }
    static void saveScheduled(Context c, JSONObject task) {
        try {
            JSONArray a = arr(c, "scheduled");
            JSONArray out = new JSONArray(); out.put(task);
            for (int i = 0; i < a.length(); i++) {
                JSONObject o = a.optJSONObject(i);
                if (o != null && !task.optString("id").equals(o.optString("id"))) out.put(o);
            }
            put(c, "scheduled", out);
        } catch (Exception ignored) { }
    }
    static JSONObject scheduledById(Context c, String id) {
        JSONArray a = arr(c, "scheduled");
        for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.optJSONObject(i);
            if (o != null && id.equals(o.optString("id"))) return o;
        }
        return null;
    }
    static String allJson(Context c) {
        try {
            JSONObject o = new JSONObject();
            o.put("history", arr(c, "history"));
            o.put("skills", arr(c, "skills"));
            o.put("scheduled", arr(c, "scheduled"));
            o.put("blockedApps", prefs(c).getString("blocked_apps", ""));
            return o.toString();
        } catch (Exception e) { return "{}"; }
    }
    static void setBlockedApps(Context c, String csv) {
        prefs(c).edit().putString("blocked_apps", csv == null ? "" : csv).apply();
    }
    static String blockedApps(Context c) { return prefs(c).getString("blocked_apps", ""); }
}
