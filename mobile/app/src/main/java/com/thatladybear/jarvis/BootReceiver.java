package com.thatladybear.jarvis;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * Resumes "Hey Jarvis" always-listen after a reboot — but ONLY when
 * Solo's in-app always-listen toggle is still ON and microphone
 * permission is still granted. If the toggle is off, nothing starts.
 */
public class BootReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        if (intent == null || !Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        WakeWordService.startIfEnabled(context);
    }
}
