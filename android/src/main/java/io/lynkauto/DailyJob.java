package io.lynkauto;

import android.app.*;
import android.app.job.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import java.time.*;

public class DailyJob extends JobService {
  static SharedPreferences prefs(Context c) {
    return c.getSharedPreferences("daily", MODE_PRIVATE);
  }

  static void schedule(Context c, int minutes) {
    JobScheduler scheduler = c.getSystemService(JobScheduler.class);
    if (minutes < 0) {
      scheduler.cancel(1);
      scheduler.cancel(2);
    } else {
      ZonedDateTime now = ZonedDateTime.now();
      ZonedDateTime next = now.with(LocalTime.of(minutes / 60, minutes % 60));
      if (!next.isAfter(now)) next = next.plusDays(1);
      int id = (int) (next.toLocalDate().toEpochDay() % 2) + 1;
      JobInfo job =
          new JobInfo.Builder(id, new ComponentName(c, DailyJob.class))
              .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
              .setMinimumLatency(Duration.between(now, next).toMillis())
              .setPersisted(true)
              .build();
      if (scheduler.schedule(job) != JobScheduler.RESULT_SUCCESS)
        throw new IllegalStateException("系统未接受任务");
      scheduler.cancel(3 - id);
    }
    prefs(c).edit().putInt("time", minutes).apply();
  }

  private void notifyResult(String text) {
    if (Build.VERSION.SDK_INT >= 33
        && checkSelfPermission("android.permission.POST_NOTIFICATIONS")
            != PackageManager.PERMISSION_GRANTED) return;
    NotificationManager manager = getSystemService(NotificationManager.class);
    String channel = "daily";
    manager.createNotificationChannel(
        new NotificationChannel(channel, "每日任务", NotificationManager.IMPORTANCE_DEFAULT));
    PendingIntent open =
        PendingIntent.getActivity(
            this,
            0,
            new Intent(this, MainActivity.class),
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    manager.notify(
        1,
        new Notification.Builder(this, channel)
            .setSmallIcon(android.R.drawable.ic_popup_reminder)
            .setContentTitle("领克自动助手")
            .setContentText(text)
            .setContentIntent(open)
            .setAutoCancel(true)
            .build());
  }

  private JobParameters active;

  @Override
  public boolean onStartJob(JobParameters params) {
    active = params;
    Engine.queue.execute(
        () -> {
          try {
            if (prefs(this).getInt("time", -1) >= 0)
              notifyResult(Engine.request(this, "all", "").optString("message"));
          } catch (Exception e) {
            prefs(this).edit().putBoolean("error", true).apply();
          }
          new Handler(Looper.getMainLooper())
              .post(
                  () -> {
                    if (active != params) return;
                    active = null;
                    jobFinished(params, false);
                    try {
                      schedule(this, prefs(this).getInt("time", -1));
                    } catch (RuntimeException e) {
                      prefs(this).edit().putInt("time", -1).putBoolean("error", true).apply();
                    }
                  });
        });
    return true;
  }

  @Override
  public boolean onStopJob(JobParameters params) {
    active = null;
    return true;
  }
}
