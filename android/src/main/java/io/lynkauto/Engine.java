package io.lynkauto;

import android.content.Context;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONObject;

final class Engine {
  // Both UI and background jobs update the same session and state files.
  static final ExecutorService queue = Executors.newSingleThreadExecutor();

  static JSONObject request(Context context, String action, String content) throws Exception {
    if (!Python.isStarted()) Python.start(new AndroidPlatform(context.getApplicationContext()));
    String result =
        Python.getInstance()
            .getModule("mobile")
            .callAttr("dispatch", context.getNoBackupFilesDir().getAbsolutePath(), action, content)
            .toString();
    return new JSONObject(result);
  }
}
