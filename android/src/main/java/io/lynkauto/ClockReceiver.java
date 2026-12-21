package io.lynkauto;

import android.content.*;

public class ClockReceiver extends BroadcastReceiver {
  @Override
  public void onReceive(Context context, Intent intent) {
    String action = intent.getAction();
    if (!Intent.ACTION_TIME_CHANGED.equals(action)
        && !Intent.ACTION_TIMEZONE_CHANGED.equals(action)) return;
    int minutes = DailyJob.prefs(context).getInt("time", -1);
    if (minutes >= 0) {
      try {
        DailyJob.schedule(context, minutes);
      } catch (RuntimeException e) {
        DailyJob.prefs(context).edit().putBoolean("error", true).apply();
      }
    }
  }
}
