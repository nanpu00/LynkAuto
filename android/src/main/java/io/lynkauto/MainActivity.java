package io.lynkauto;

import android.app.*;
import android.content.Intent;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.time.*;
import java.util.*;
import org.json.*;

public class MainActivity extends Activity {
  private static final String[] THEMES = {"原主题", "雾白蓝", "石墨橙", "松林绿"};
  private static final String[] COLORS = {"默认", "蓝", "橙", "绿", "紫"};
  private static final int[] LIGHT_ACCENTS = {0, 0xff145dc8, 0xffad4600, 0xff146544, 0xff733ac1};
  private static final int[] DARK_ACCENTS = {0, 0xff80b7ff, 0xffff993c, 0xff74e2ab, 0xffcaa2ff};
  private int theme, emphasis;
  private int BG, TEXT, MUTED, ACCENT, CHIP, card, onAccent, bottom, middle;

  private void loadAppearance() {
    android.content.SharedPreferences prefs = getSharedPreferences("appearance", MODE_PRIVATE);
    theme = prefs.getInt("theme", 0);
    emphasis = prefs.getInt("accent", 0);
    if (theme < 0 || theme >= THEMES.length) theme = 0;
    if (emphasis < 0 || emphasis >= COLORS.length) emphasis = 0;
    switch (theme) {
      case 1:
        BG = 0xfff1f6fd; TEXT = 0xff10294f; MUTED = 0xff465e80;
        ACCENT = 0xff115dd7; CHIP = 0xffdeebff; card = 0xffffffff;
        break;
      case 2:
        BG = 0xff101113; TEXT = 0xfffafafa; MUTED = 0xffbec0c6;
        ACCENT = 0xffff912b; CHIP = 0xff38393d; card = 0xff1d1e21;
        break;
      case 3:
        BG = 0xfff1efe5; TEXT = 0xff16372c; MUTED = 0xff496456;
        ACCENT = 0xff1b6349; CHIP = 0xffdce8d9; card = 0xfffcfaf2;
        break;
      default:
        BG = 0xff94b4df; TEXT = 0xff10233f; MUTED = 0xff354d6c;
        ACCENT = 0xff164d99; CHIP = 0x3090acdf; card = 0x94ffffff;
    }
    if (emphasis != 0) ACCENT = (theme == 2 ? DARK_ACCENTS : LIGHT_ACCENTS)[emphasis];
    onAccent = theme == 2 ? BG : 0xffffffff;
    bottom = theme == 0 ? 0xffadc5e5 : BG;
    middle = theme == 0 ? 0xffd9e6f6 : BG;
  }

  private void changeAppearance(int style, int accent) {
    if (busy || (theme == style && emphasis == accent)) return;
    getSharedPreferences("appearance", MODE_PRIVATE).edit()
        .putInt("theme", style).putInt("accent", accent).apply();
    buildWindow();
    render();
  }

  private LinearLayout page;
  private GlassDock nav;
  private ScrollView scroll;
  private JSONObject data = new JSONObject();
  private boolean busy;
  private int tab;
  private String note = "";

  @Override
  public void onCreate(Bundle saved) {
    super.onCreate(saved);
    if (saved != null) tab = saved.getInt("tab");
    buildWindow();
  }

  private void buildWindow() {
    loadAppearance();
    scroll = new ScrollView(this);
    getWindow().setStatusBarColor(BG);
    getWindow().setNavigationBarColor(bottom);
    getWindow().getDecorView().setSystemUiVisibility(
        theme == 2 ? 0 : View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
    scroll.setClipToPadding(false);
    FrameLayout root = new FrameLayout(this);
    root.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
        new int[] {BG, middle, bottom}));
    root.setOnApplyWindowInsetsListener(
        (v, i) -> {
          v.setPadding(
              i.getSystemWindowInsetLeft(),
              i.getSystemWindowInsetTop(),
              i.getSystemWindowInsetRight(),
              i.getSystemWindowInsetBottom());
          return i.consumeSystemWindowInsets();
        });
    page = new LinearLayout(this);
    page.setOrientation(LinearLayout.VERTICAL);
    page.setPadding(dp(18), dp(16), dp(18), dp(116));
    scroll.addView(page);
    root.addView(scroll, -1, -1);
    View fade = new View(this);
    fade.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
        new int[] {bottom & 0xffffff, bottom & 0xcbffffff, bottom}));
    root.addView(fade, new FrameLayout.LayoutParams(-1, dp(100), Gravity.BOTTOM));
    nav = new GlassDock();
    nav.setGravity(Gravity.CENTER);
    nav.setPadding(dp(5), dp(4), dp(5), dp(4));
    nav.setBackground(theme == 0 ? glass(38, 0xf5f6fbff, 0xe4cce3ff) : shape(card, 38));
    nav.setElevation(dp(9));
    FrameLayout.LayoutParams dock = new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM);
    dock.setMargins(dp(16),0,dp(16),dp(12));
    root.addView(nav, dock);
    setContentView(root);
  }

  @Override
  protected void onResume() {
    super.onResume();
    if (!busy) request("local", null);
  }

  @Override
  protected void onSaveInstanceState(Bundle state) {
    state.putInt("tab", tab);
    super.onSaveInstanceState(state);
  }

  private int dp(int n) {
    return Math.round(n * getResources().getDisplayMetrics().density);
  }

  private GradientDrawable glass(int radius, int top, int bottom) {
    GradientDrawable d = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
        new int[] {top, bottom});
    d.setCornerRadius(dp(theme == 2 ? Math.min(8, radius) : radius));
    d.setStroke(Math.max(1, dp(1)), 0xaaffffff);
    return d;
  }

  private GradientDrawable shape(int color, int radius) {
    GradientDrawable d = new GradientDrawable();
    d.setColor(color);
    d.setCornerRadius(dp(theme == 2 ? Math.min(8, radius) : radius));
    return d;
  }

  private LinearLayout group(LinearLayout parent, boolean horizontal, boolean isCard) {
    LinearLayout box = new LinearLayout(this);
    box.setOrientation(horizontal ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
    box.setGravity(Gravity.CENTER_VERTICAL);
    LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, -2);
    if (isCard) {
      p.topMargin = dp(14);
      box.setBackground(theme == 0 ? glass(24, card, 0x58f0f7ff) : shape(card, 22));
      box.setPadding(dp(16), dp(12), dp(16), dp(14));
    }
    parent.addView(box, p);
    return box;
  }

  private TextView label(LinearLayout parent, String text, int size, int color) {
    TextView v = new TextView(this);
    v.setText(text);
    v.setTextColor(color);
    v.setTextSize(size);
    if (size >= 18) v.setTypeface(Typeface.DEFAULT_BOLD);
    v.setPadding(0, dp(4), 0, dp(4));
    boolean row = parent.getOrientation() == LinearLayout.HORIZONTAL;
    parent.addView(v, new LinearLayout.LayoutParams(row ? 0 : -1, -2, row ? 1 : 0));
    return v;
  }

  private void button(LinearLayout parent, String title, boolean primary, Runnable run) {
    Button b = new Button(this);
    b.setAllCaps(false);
    b.setText(title);
    b.setTextSize(14);
    b.setTextColor(primary ? onAccent : TEXT);
    b.setBackground(shape(primary ? ACCENT : CHIP, 14));
    b.setPadding(dp(6), 0, dp(6), 0);
    b.setEnabled(!busy);
    b.setAlpha(busy ? 0.55f : 1);
    b.setOnClickListener(v -> run.run());
    boolean row = parent.getOrientation() == LinearLayout.HORIZONTAL;
    LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(row ? 0 : -1, dp(48), row ? 1 : 0);
    p.topMargin = dp(8);
    if (row && parent.getChildCount() > 0) p.leftMargin = dp(8);
    parent.addView(b, p);
  }

  private void switchTab(int t) {
    tab = t;
    note = "";
    render();
    scroll.scrollTo(0, 0);
  }

  private ImageView icon(LinearLayout parent, int id, int size, int tint) {
    ImageView image = new ImageView(this);
    image.setImageResource(id);
    if (tint != 0) image.setColorFilter(tint);
    parent.addView(image, dp(size), dp(size));
    return image;
  }

  private final class GlassDock extends LinearLayout {
    private final GradientDrawable lens = theme == 0 ? glass(30, 0x8098bcec, 0x4584ade3) : shape(CHIP, 30);
    private float position = -1;
    private int target = -1;
    private android.animation.ValueAnimator slide;

    GlassDock() {
      super(MainActivity.this);
      setWillNotDraw(false);
    }

    void select(int index) {
      if (index == target) return;
      target = index;
      if (slide != null) slide.cancel();
      if (position < 0 || getWidth() == 0 || !android.animation.ValueAnimator.areAnimatorsEnabled()) {
        position = index;
        invalidate();
        return;
      }
      slide = android.animation.ValueAnimator.ofFloat(position, index);
      slide.setDuration(260);
      slide.setInterpolator(new android.view.animation.PathInterpolator(.2f, .8f, .25f, 1));
      slide.addUpdateListener(a -> {
        position = (float) a.getAnimatedValue();
        invalidate();
      });
      slide.start();
    }

    @Override protected void onDraw(android.graphics.Canvas canvas) {
      super.onDraw(canvas);
      if (getChildCount() == 0 || position < 0) return;
      float width = (getWidth() - getPaddingLeft() - getPaddingRight()) / (float) getChildCount();
      float slot = getLayoutDirection() == LAYOUT_DIRECTION_RTL ? getChildCount()-1-position : position;
      int left = getPaddingLeft() + Math.round(slot * width);
      int stretch = (int) Math.round(dp(5) * Math.abs(Math.sin(Math.PI * position)));
      lens.setBounds(left-stretch, getPaddingTop(), left+Math.round(width)+stretch,
          getHeight()-getPaddingBottom());
      lens.draw(canvas);
    }
  }

  private void navigation() {
    nav.removeAllViews();
    String[] names = {"今日", "日历", "设置"};
    int[] icons = {R.drawable.ic_home, R.drawable.ic_cal, R.drawable.ic_settings};
    for (int i = 0; i < names.length; i++) {
      int selected = i;
      int color = selected == tab ? ACCENT : MUTED;
      TextView item = label(nav, names[i], 12, color);
      android.graphics.drawable.Drawable image = getDrawable(icons[i]).mutate();
      image.setTint(color);
      item.setCompoundDrawablesWithIntrinsicBounds(null, image, null, null);
      item.setGravity(Gravity.CENTER);
      item.setCompoundDrawablePadding(dp(3));
      item.setMinHeight(dp(54));
      if (selected == tab) {
        nav.select(i);
        item.setTypeface(Typeface.DEFAULT_BOLD);
      }
      item.setSelected(selected == tab);
      item.setFocusable(true);
      item.setOnClickListener(v -> switchTab(selected));
    }
  }

  private boolean connected() {
    return data.optBoolean("bound") && data.optBoolean("keys");
  }

  private void render() {
    page.removeAllViews();
    navigation();
    LinearLayout header = group(page, true, false);
    icon(header, R.drawable.icon, 36, 0);
    TextView name = label(header, new String[] {"LynkAuto", "签到日历", "设置"}[tab], 22, TEXT);
    name.setPadding(dp(10), 0, 0, 0);
    if (connected() && tab != 2) {
      ImageView refresh = icon(header, R.drawable.ic_reload, 48, TEXT);
      refresh.setPadding(dp(13), dp(13), dp(13), dp(13));
      refresh.setContentDescription("刷新账号");
      refresh.setEnabled(!busy);
      refresh.setOnClickListener(v -> request("refresh", null));
    }
    if (busy || !note.isEmpty()) label(page, busy ? "正在处理…" : note, 14, ACCENT);
    if (busy && data.length() == 0) return;
    if (tab == 2) settings();
    else if (tab == 1 && connected()) calendar();
    else dashboard();
  }

  private void dashboard() {
    JSONObject account = data.optJSONObject("account");
    if (account == null) account = new JSONObject();
    LinearLayout meter = group(page, false, true);
    meter.setPadding(0, 0, 0, 0);
    meter.setClipToOutline(true);
    meter.addView(new StreakView(this, theme, TEXT, ACCENT, CHIP, connected() ? account.optInt("streak") : -1), -1, -2);
    if (!connected()) {
      LinearLayout info = group(page, false, true);
      label(info, "连接你的领克账号", 20, TEXT);
      label(info, "导入授权密钥和账号会话后，即可查看签到记录并设置每日任务。", 15, MUTED);
      button(info, "开始配置", true, () -> switchTab(2));
      return;
    }
    LinearLayout stats = group(meter, true, false);
    stats.setMinimumHeight(dp(68));
    for (String field : new String[] {"points", "energy"}) {
      boolean points = field.equals("points");
      LinearLayout block = group(stats, true, false);
      block.setLayoutParams(new LinearLayout.LayoutParams(0, -2, 1));
      block.setGravity(Gravity.CENTER);
      icon(block, points ? R.drawable.ic_points : R.drawable.ic_bolt, 18, ACCENT);
      TextView title = label(block, points ? " 积分  " : " 能量体  ", 13, MUTED);
      title.setLayoutParams(new LinearLayout.LayoutParams(-2, -2));
      String value = account.optString(field, "—");
      if (value.matches("[0-9]{1,15}"))
        value = String.format(Locale.US, "%,d", Long.parseLong(value));
      TextView number = label(block, value, value.length() > 6 ? 16 : 21, TEXT);
      number.setLayoutParams(new LinearLayout.LayoutParams(-2, -2));
      number.setMaxWidth(dp(91));
      if (points) {
        View divider = new View(this);
        divider.setBackgroundColor(CHIP);
        stats.addView(divider, dp(1), dp(30));
      }
    }
    LinearLayout tasks = group(page, false, true);
    int count = (done("sign") ? 1 : 0) + (done("share") ? 1 : 0);
    LinearLayout head = group(tasks, true, false);
    label(head, "今日任务", 18, TEXT).setLayoutParams(new LinearLayout.LayoutParams(-2, -2));
    label(head, "   " + count + " / 2", 14, MUTED);
    for (String key : new String[] {"sign", "share"}) {
      boolean sign = key.equals("sign");
      if (!sign) {
        View line = new View(this);
        line.setBackgroundColor(CHIP);
        tasks.addView(line, -1, dp(1));
      }
      LinearLayout row = group(tasks, true, false);
      row.setMinimumHeight(dp(62));
      boolean ok = done(key);
      ImageView symbol =
          icon(row, ok || sign ? R.drawable.ic_check : R.drawable.ic_share, 32, ok ? ACCENT : TEXT);
      symbol.setPadding(dp(7), dp(7), dp(7), dp(7));
      symbol.setBackground(shape(ok ? (theme == 0 ? 0x40679be0 : CHIP) : CHIP, 16));
      label(row, sign ? "  每日签到" : "  分享热爱", 15, TEXT);
      if (ok) {
        String time = data.optString(key + "_time");
        TextView result = label(row, time.isEmpty() ? "已完成" : time + " 已完成", 14, MUTED);
        result.setGravity(Gravity.END);
      } else {
        String action = "failed".equals(data.optString(key)) ? "重试" : "立即";
        button(row, action + (sign ? "签到" : "分享"), true, () -> request(key, null));
        View btn = row.getChildAt(row.getChildCount() - 1);
        btn.setLayoutParams(new LinearLayout.LayoutParams(dp(98), dp(46)));
      }
    }

    LinearLayout recent = group(page, true, false);
    recent.setPadding(0, dp(10), 0, 0);
    recent.setMinimumHeight(dp(58));
    label(recent, "最近 7 天", 18, TEXT);
    label(recent, "日历", 14, MUTED).setGravity(Gravity.END);
    icon(recent, R.drawable.ic_right, 17, MUTED);
    recent.setOnClickListener(v -> switchTab(1));
    LinearLayout week = group(page, true, false);
    Set<String> signed = dates("recent");
    LocalDate now = LocalDate.now();
    for (int i = 6; i >= 0; i--) day(week, now.minusDays(i), signed);
  }

  private boolean done(String task) {
    return "success".equals(data.optString(task));
  }

  private Set<String> dates(String key) {
    Set<String> days = new HashSet<>();
    JSONArray signed = data.optJSONArray(key);
    if (signed != null) for (int i = 0; i < signed.length(); i++) days.add(signed.optString(i));
    if (done("sign")) days.add(LocalDate.now().toString());
    return days;
  }

  private void day(LinearLayout row, LocalDate date, Set<String> signed) {
    boolean today = date != null && date.equals(LocalDate.now());
    boolean ok = date != null && signed.contains(date.toString());
    FrameLayout cell = new FrameLayout(this);
    row.addView(cell, new LinearLayout.LayoutParams(0, dp(43), 1));
    if (date == null) return;
    TextView d = new TextView(this);
    d.setGravity(Gravity.CENTER);
    d.setTextSize(14);
    d.setText(String.valueOf(date.getDayOfMonth()));
    d.setTextColor(ok ? today ? onAccent : ACCENT : MUTED);
    d.setContentDescription(date + (ok ? " 已签到" : ""));
    GradientDrawable bg = shape(ok ? today ? ACCENT : (theme == 0 ? 0x40679be0 : CHIP) : 0, 20);
    if (today && !ok) bg.setStroke(dp(2), ACCENT);
    else if (!ok
        && date.isBefore(LocalDate.now())
        && data.optBoolean("calendar_known")
        && date.getMonth() == LocalDate.now().getMonth()) bg.setStroke(dp(1), MUTED, dp(3), dp(3));
    d.setBackground(bg);
    int size = Math.min(dp(36), (getResources().getDisplayMetrics().widthPixels - dp(84)) / 7);
    cell.addView(d, new FrameLayout.LayoutParams(size, size, Gravity.CENTER));
  }

  private void calendar() {
    LocalDate now = LocalDate.now();
    Set<String> signed = dates("signed");
    LinearLayout panel = group(page, false, true);
    label(panel, now.getYear() + " 年 " + now.getMonthValue() + " 月", 19, TEXT);
    label(
        panel,
        data.optBoolean("calendar_known") ? "本月已签 " + signed.size() + " 天" : "暂无月度记录，请刷新",
        14,
        MUTED);
    LinearLayout weekdays = group(panel, true, false);
    for (String name : new String[] {"一", "二", "三", "四", "五", "六", "日"})
      label(weekdays, name, 13, MUTED).setGravity(Gravity.CENTER);
    int offset = now.withDayOfMonth(1).getDayOfWeek().getValue() - 1;
    for (int w = 0; w * 7 < offset + now.lengthOfMonth(); w++) {
      LinearLayout row = group(panel, true, false);
      for (int i = 0; i < 7; i++) {
        int n = w * 7 + i - offset + 1;
        day(row, n > 0 && n <= now.lengthOfMonth() ? now.withDayOfMonth(n) : null, signed);
      }
    }
    label(panel, "有底色表示已签到，虚线框表示漏签", 13, MUTED);
    label(panel, "上次同步  " + data.optString("updated", "—"), 13, MUTED);
  }

  private void settings() {
    LinearLayout appearance = group(page, false, true);
    label(appearance, "外观与主题", 19, TEXT);
    for (int i = 0; i < THEMES.length; i += 2) {
      LinearLayout row = group(appearance, true, false);
      row.setBaselineAligned(false);
      row.setGravity(Gravity.TOP);
      for (int j = i; j < i + 2; j++) {
        int index = j;
        button(row, (index == theme ? "✓ " : "") + THEMES[index], index == theme,
            () -> changeAppearance(index, 0));
        Button option = (Button) row.getChildAt(j - i);
        int[] samples = {0xffbad2ef, 0xffe1edff, 0xff242529, 0xffe4ecda};
        int[] inks = {0xff164d99, 0xff115dd7, 0xffff912b, 0xff1b6349};
        GradientDrawable swatch = shape(samples[index], 14);
        if (index == theme) swatch.setStroke(dp(2), inks[index]);
        option.setBackground(swatch);
        option.setTextColor(inks[index]);
        option.setSelected(index == theme);
      }
    }
    button(appearance, "强调色   " + COLORS[emphasis] + "   ›", false, () ->
        new AlertDialog.Builder(this).setTitle("强调色")
            .setSingleChoiceItems(COLORS, emphasis, (dialog, index) -> {
              dialog.dismiss();
              changeAppearance(theme, index);
            }).show());

    LinearLayout box = group(page, false, true);
    JSONObject account = data.optJSONObject("account");
    String name = account == null ? "" : account.optString("name");
    label(box, name.isEmpty() ? "本机账号" : name, 19, TEXT);
    if (connected()) label(box, "上次同步  " + data.optString("updated", "—"), 14, MUTED);
    label(box, "文件仅保存在应用私有目录。导入会话时会联网验证。", 14, MUTED);
    button(
        box,
        data.optBoolean("keys") ? "更换密钥" : "1   导入 secrets.json",
        !data.optBoolean("keys"),
        () -> pick(1));
    button(
        box,
        data.optBoolean("bound") ? "切换账号" : "2   导入 session.json",
        data.optBoolean("keys"),
        () -> pick(2));
    button(box, "离线自检", false, () -> request("test", null));
    if (data.optBoolean("keys") || data.optBoolean("bound")) {
      button(
          box,
          "清除本机数据",
          false,
          () ->
              new AlertDialog.Builder(this)
                  .setTitle("清除本机数据？")
                  .setMessage("关闭每日计划，移除本机保存的密钥、会话和记录。导入的原文件会保留。")
                  .setNegativeButton("取消", null)
                  .setPositiveButton(
                      "清除",
                      (d, i) -> {
                        DailyJob.schedule(this, -1);
                        request("clear", null);
                      })
                  .show());
    }
    LinearLayout plan = group(page, false, true);
    int time = DailyJob.prefs(this).getInt("time", -1);
    label(plan, "每日计划", 19, TEXT);
    if (!data.optString("last").isEmpty()) label(plan, data.optString("last"), 13, MUTED);
    label(
        plan,
        time < 0 ? "未启用" : String.format(Locale.ROOT, "每天 %02d:%02d 起", time / 60, time % 60),
        16,
        ACCENT);
    label(plan, "联网后依次执行签到、分享。系统省电或网络限制可能延后执行。", 14, MUTED);
    if (DailyJob.prefs(this).getBoolean("error", false)) label(plan, "上次后台任务异常，请重新设置。", 14, TEXT);
    button(
        plan,
        time < 0 ? "设置时间并启用" : "调整时间",
        true,
        () -> {
          if (!data.optBoolean("bound")) {
            Toast.makeText(this, "请先连接账号", Toast.LENGTH_SHORT).show();
            return;
          }
          new TimePickerDialog(
                  this,
                  (v, h, m) -> schedule(h * 60 + m),
                  time < 0 ? 9 : time / 60,
                  time < 0 ? 0 : time % 60,
                  true)
              .show();
        });
    if (time >= 0) button(plan, "关闭计划", false, () -> schedule(-1));
  }

  private void schedule(int minutes) {
    try {
      DailyJob.schedule(this, minutes);
      DailyJob.prefs(this).edit().remove("error").apply();
      note = "计划已更新";
      if (minutes >= 0
          && android.os.Build.VERSION.SDK_INT >= 33
          && checkSelfPermission("android.permission.POST_NOTIFICATIONS")
              != android.content.pm.PackageManager.PERMISSION_GRANTED)
        requestPermissions(new String[] {"android.permission.POST_NOTIFICATIONS"}, 3);
    } catch (RuntimeException e) {
      note = "无法更新系统任务";
    }
    render();
  }

  private void pick(int code) {
    startActivityForResult(
        new Intent(Intent.ACTION_OPEN_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType("*/*")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION),
        code);
  }

  @Override
  protected void onActivityResult(int code, int result, Intent intent) {
    super.onActivityResult(code, result, intent);
    if (result == RESULT_OK && intent != null && intent.getData() != null)
      request(code == 1 ? "keys" : "session", intent.getData());
  }

  private String read(Uri uri) throws IOException {
    if (uri == null) return "";
    if (!"content".equals(uri.getScheme())) throw new IOException();
    try (InputStream input = getContentResolver().openInputStream(uri)) {
      ByteArrayOutputStream out = new ByteArrayOutputStream();
      byte[] buf = new byte[4096];
      int n;
      while ((n = input.read(buf)) != -1) {
        if (out.size() + n > 65536) throw new IOException();
        out.write(buf, 0, n);
      }
      return out.toString("UTF-8");
    }
  }

  private void request(String action, Uri file) {
    busy = true;
    render();
    Engine.queue.execute(
        () -> {
          try {
            JSONObject result = Engine.request(this, action, read(file));
            runOnUiThread(
                () -> {
                  if (isDestroyed()) return;
                  data = result;
                  busy = false;
                  note = data.optString("message");
                  if (action.equals("session") && note.equals("账号已同步")) tab = 0;
                  render();
                });
          } catch (Exception e) {
            runOnUiThread(
                () -> {
                  busy = false;
                  note = e instanceof IOException ? "无法读取文件，请选择 64 KB 以内的 JSON" : "启动或执行失败，请重新打开应用";
                  render();
                });
          }
        });
  }
}
