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
  private static final int LIME = 0xffc0fa58;

  public StreakView(Context context) {
    this(context, -1);
  }

  StreakView(Context context, int streak) {
    super(context);
    setBackgroundResource(R.drawable.dusk);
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
    paint.setStyle(Paint.Style.STROKE);
    paint.setStrokeWidth(7);
    paint.setStrokeCap(Paint.Cap.ROUND);
    paint.setColor(0x38ffffff);
    canvas.drawArc(-96, 28, 96, 220, 166, 208, false, paint);
    paint.setColor(LIME);
    if (progress > 0) canvas.drawArc(-96, 28, 96, 220, 166, 208 * progress / 14f, false, paint);
    paint.setStrokeWidth(1.5f);
    paint.setStrokeCap(Paint.Cap.BUTT);
    for (int i = 0; i <= 42; i++) {
      canvas.save();
      canvas.rotate(-104 + i * 208f / 42, 0, 124);
      paint.setColor(i <= progress * 3 ? LIME : 0x66ffffff);
      canvas.drawLine(0, 41, 0, i % 3 == 0 ? 49 : 45, paint);
      canvas.restore();
    }
    paint.setStyle(Paint.Style.FILL);
    paint.setColor(Color.WHITE);
    paint.setTextAlign(Paint.Align.CENTER);
    paint.setTypeface(Typeface.DEFAULT_BOLD);
    paint.setTextSize(13);
    canvas.drawText("连续签到", 0, 81, paint);
    paint.setTypeface(Typeface.create("sans-serif-black", Typeface.ITALIC));
    String number = String.valueOf(days);
    paint.setTextSize(number.length() < 3 ? 64 : number.length() == 3 ? 52 : 41);
    float edge = paint.measureText(number) / 2;
    canvas.drawText(number, -5, 143, paint);
    paint.setTypeface(Typeface.DEFAULT);
    paint.setTextSize(14);
    canvas.drawText("天", edge + 9, 143, paint);
    paint.setTextSize(12);
    canvas.drawText(hint, 0, 174, paint);
  }
}
