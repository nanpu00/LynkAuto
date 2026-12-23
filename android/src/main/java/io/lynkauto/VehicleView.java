package io.lynkauto;

import android.content.Context;
import android.webkit.*;
import java.io.IOException;

/** Only user-initiated local navigation can request vehicle reads. */
final class VehicleView extends WebView {
  private static final String ORIGIN = "https://vehicle.invalid/";
  private boolean opened, ready;

  VehicleView(MainActivity context) {
    super(context);
    setBackgroundColor(MainActivity.BG);
    getSettings().setAllowFileAccess(false);
    getSettings().setAllowContentAccess(false);
    getSettings().setDomStorageEnabled(true);
    getSettings().setJavaScriptEnabled(true);
    setWebViewClient(new WebViewClient() {
      @Override public void onPageFinished(WebView view, String url) {
        if ((ORIGIN + "index.html").equals(url) && !context.isDestroyed()) {
          ready = true;
          context.refreshVehicle();
        }
      }

      @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest r) {
        String url = r.getUrl().toString();
        if (r.isForMainFrame() && r.hasGesture() && (ORIGIN + "index.html").equals(view.getUrl())
            && url.matches("https://vehicle[.]invalid/action/(check|connect|disconnect|[0-9a-f]{32})")) {
          context.vehicleAction(r.getUrl().getLastPathSegment());
        }
        return true;
      }

      @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest r) {
        String url = r.getUrl().toString();
        if (url.matches("https://vehicle[.]invalid/(index[.]html|three[.]min[.]js|model[.]js|panel[.]js|style[.]css)")) {
          String name = r.getUrl().getLastPathSegment();
          String type = name.endsWith(".html") ? "text/html" :
              name.endsWith(".css") ? "text/css" : "application/javascript";
          try {
            return new WebResourceResponse(type, "UTF-8", context.getAssets().open("car/" + name));
          } catch (IOException ignored) {}
        }
        return new WebResourceResponse("text/plain", "UTF-8", null);
      }
    });
  }

  boolean isReady() { return ready; }

  void open() {
    if (!opened) loadUrl(ORIGIN + "index.html");
    opened = true;
  }
}
