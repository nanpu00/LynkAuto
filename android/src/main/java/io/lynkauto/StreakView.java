package io.lynkauto;

import android.content.Context;
import android.graphics.*;
import android.view.View;

/** The dial fills every two weeks. The number always shows the total streak. */
final class StreakView extends View {
  private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
  private final int days;
  private final int progress;
  private final String hint;
  private final int theme, text, accent, track;

  StreakView(Context context, int theme, int text, int accent, int track, int streak) {
    super(context);
    this.theme = theme;
    this.text = text;
    this.accent = accent;
    this.track = track;
    if (theme == 3) setBackgroundResource(R.drawable.forest);
    days = Math.max(0, streak);
    progress = days == 0 ? 0 : (days - 1) % 14 + 1;
    hint =
        streak < 0
            ? "连接账号后同步"
            : days == 0
                ? "今天开始签到"
                : progress == 14
                    ? "已连续签到 " + days / 7 + " 周"
                    : "再签 " + (14 - progress) + " 天，满 " + (days / 14 + 1) * 2 + " 周";
    setContentDescription("连续签到 " + days + " 天，" + hint);
  }

  @Override
  protected void onMeasure(int widthSpec, int heightSpec) {
    int width = MeasureSpec.getSize(widthSpec);
    int cap = Math.round(300 * getResources().getDisplayMetrics().density);
    setMeasuredDimension(width, Math.min(cap, Math.round(width * 0.67f)));
  }

  @Override
  protected void onDraw(Canvas canvas) {
    super.onDraw(canvas);
    float scale = getHeight() / 235f;
    canvas.translate(getWidth() / 2f, 0);
    canvas.scale(scale, scale);
    if (theme == 2 || theme == 3) {
      drawLandscape(canvas, getWidth() / scale);
      return;
    }
    paint.setStyle(Paint.Style.STROKE);
    paint.setStrokeWidth(7);
    paint.setStrokeCap(Paint.Cap.ROUND);
    if (theme == 1) {
      paint.setColor(track);
      canvas.drawCircle(0, 119, 105, paint);
      paint.setColor(accent);
      canvas.drawArc(-105, 14, 105, 224, -90, 360f * progress / 14, false, paint);
    } else {
      int dial = accent == 0xff164d99 ? 0xff22579f : accent;
      paint.setColor(0x38ffffff);
      canvas.drawArc(-96, 28, 96, 220, 166, 208, false, paint);
      paint.setColor(dial);
      if (progress > 0) canvas.drawArc(-96, 28, 96, 220, 166, 208 * progress / 14f, false, paint);
      paint.setStrokeWidth(1.5f);
      paint.setStrokeCap(Paint.Cap.BUTT);
      for (int i = 0; i <= 42; i++) {
        canvas.save();
        canvas.rotate(-104 + i * 208f / 42, 0, 124);
        paint.setColor(i <= progress * 3 ? dial : 0x66ffffff);
        canvas.drawLine(0, 41, 0, i % 3 == 0 ? 49 : 45, paint);
        canvas.restore();
      }
    }
    paint.setStyle(Paint.Style.FILL);
    paint.setColor(text);
    paint.setTextAlign(Paint.Align.CENTER);
    paint.setTypeface(Typeface.DEFAULT_BOLD);
    paint.setTextSize(13);
    canvas.drawText("连续签到", 0, 81, paint);
    paint.setTypeface(Typeface.create("sans-serif-black", Typeface.ITALIC));
    if (theme == 1) paint.setColor(accent);
    String number = String.valueOf(days);
    paint.setTextSize(number.length() < 3 ? 64 : number.length() == 3 ? 52 : 41);
    float edge = paint.measureText(number) / 2;
    canvas.drawText(number, -5, 143, paint);
    paint.setTypeface(Typeface.DEFAULT);
    paint.setTextSize(14);
    canvas.drawText("天", edge + 9, 143, paint);
    paint.setColor(text);
    paint.setTextSize(12);
    canvas.drawText(hint, 0, 174, paint);
  }

  private void drawLandscape(Canvas c, float width) {
    boolean sport = theme == 2;
    float left = -width / 2 + 23;
    if (sport) {
      paint.setColor(0xff292b30);
      for (float x = left; x < -left; x += 24) c.drawLine(x, 19, x, 212, paint);
      for (float y = 19; y < 212; y += 24) c.drawLine(left, y, -left, y, paint);
      float step = -left * 2 / 14;
      c.save();
      c.translate(left + 6, 160);
      c.skew(-0.38f, 0);
      for (int i = 0; i < 14; i++) {
        paint.setColor(i < progress ? accent : track);
        c.drawRect(i * step, 0, (i + 1) * step - 3, 16, paint);
      }
      c.restore();
    }
    paint.setColor(sport ? accent : text);
    paint.setTypeface(Typeface.DEFAULT_BOLD);
    paint.setTextSize(16);
    c.drawText("连续签到", left, 43, paint);
    paint.setTypeface(sport ? Typeface.create("sans-serif-black", Typeface.ITALIC) : Typeface.SERIF);
    paint.setTextSize(days < 100 ? 92 : days < 1000 ? 72 : 54);
    String number = Integer.toString(days);
    paint.setColor(sport ? text : accent);
    c.drawText(number, left, 132, paint);
    float edge = left + paint.measureText(number);
    paint.setColor(accent);
    paint.setTextSize(20);
    c.drawText("天", edge + 10, 132, paint);
    paint.setTypeface(Typeface.DEFAULT);
    paint.setTextSize(13);
    paint.setColor(text);
    c.drawText(hint, left, sport ? 210 : 166, paint);
  }
}
