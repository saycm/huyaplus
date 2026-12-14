package io.github.saycm.huyaplus;

import android.app.Activity;
import android.graphics.Bitmap;
import android.graphics.BitmapShader;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.LinearGradient;
import android.graphics.Matrix;
import android.graphics.Outline;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.RuntimeShader;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.os.Build;
import android.view.View;

/** The dashboard's own backdrop is sampled by each lens; text stays outside the effect. */
final class DashboardGlass {
    static void apply(Activity activity) {
        View root = activity.findViewById(R.id.status_card);
        Backdrop backdrop = new Backdrop();
        root.setBackground(backdrop);
        root.setClipToOutline(true);
        View button = activity.findViewById(R.id.action_authorize_root);
        float density = root.getResources().getDisplayMetrics().density;
        backdrop.radius = 24 * density;
        Surface surface = new Surface(button, root, backdrop, 24 * density);
        button.setBackground(surface);
        root.addOnLayoutChangeListener((view, left, top, right, bottom, oldLeft, oldTop, oldRight, oldBottom) ->
                surface.invalidateSelf());
    }

    private static final class Backdrop extends Drawable {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        private final RectF area = new RectF();
        private Bitmap image;
        private float radius;

        @Override public void getOutline(Outline outline) { outline.setRoundRect(getBounds(), radius); }

        @Override protected void onBoundsChange(android.graphics.Rect bounds) {
            int width = bounds.width(), height = bounds.height();
            if (width <= 0 || height <= 0) return;
            image = Bitmap.createBitmap((width + 1) / 2, (height + 1) / 2, Bitmap.Config.ARGB_8888);
            Canvas canvas = new Canvas(image);
            canvas.scale(0.5f, 0.5f);
            paint.setShader(new LinearGradient(0, 0, width, height,
                    new int[] { 0xFFFFE699, 0xFFFFCD50, 0xFFFFAE2A }, null, Shader.TileMode.CLAMP));
            canvas.drawRect(0, 0, width, height, paint);
            glow(canvas, width * 0.8f, height * 0.3f, height * 0.48f, 0xA6FFF6BA);
            Path ribbon = new Path();
            ribbon.moveTo(width * 1.15f, -height * 0.12f);
            ribbon.cubicTo(width * 0.36f, height * 0.24f, width * 0.94f, height * 0.74f,
                    width * 0.1f, height * 1.2f);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(width * 0.23f);
            paint.setShader(new LinearGradient(0, 0, width, height,
                    new int[] { 0x00FFFFFF, 0x36FFFFFF, 0x30FF8C00 }, null, Shader.TileMode.CLAMP));
            canvas.drawPath(ribbon, paint);
            paint.setStyle(Paint.Style.FILL);
            paint.setShader(null);
        }

        private void glow(Canvas canvas, float x, float y, float radius, int color) {
            paint.setShader(new RadialGradient(x, y, radius,
                    new int[] { color, color & 0x00FFFFFF }, null, Shader.TileMode.CLAMP));
            canvas.drawCircle(x, y, radius, paint);
        }

        @Override public void draw(Canvas canvas) {
            if (image == null) return;
            area.set(getBounds());
            paint.setShader(null);
            canvas.drawBitmap(image, null, area, paint);
        }

        @Override public void setAlpha(int alpha) { paint.setAlpha(alpha); }
        @Override public void setColorFilter(ColorFilter filter) { paint.setColorFilter(filter); }
        @Override public int getOpacity() { return PixelFormat.OPAQUE; }
    }

    private static final class Surface extends Drawable {
        private final View view, root;
        private final Backdrop backdrop;
        private final float radius, density;
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        private final RectF area = new RectF();
        private final Matrix matrix = new Matrix();
        private final int[] location = new int[2], origin = new int[2];
        private Bitmap image;
        private BitmapShader sample;
        private Shader lens, shine, wash;

        Surface(View view, View root, Backdrop backdrop, float radius) {
            this.view = view;
            this.root = root;
            this.backdrop = backdrop;
            this.radius = radius;
            density = view.getResources().getDisplayMetrics().density;
        }

        @Override protected void onBoundsChange(android.graphics.Rect bounds) {
            lens = null;
            wash = new LinearGradient(0, 0, 0, Math.max(1, bounds.height()),
                    0x44FFFFFF, 0x0CFFFFFF, Shader.TileMode.CLAMP);
            shine = new LinearGradient(0, 0, bounds.width(), bounds.height(),
                    new int[] { 0xF2FFFFFF, 0x35FFFFFF, 0x08FFFFFF, 0xAEFFFFFF },
                    new float[] { 0, 0.35f, 0.65f, 1 }, Shader.TileMode.CLAMP);
        }

        @Override public void draw(Canvas canvas) {
            area.set(getBounds());
            if (area.isEmpty()) return;
            if (image != backdrop.image && backdrop.image != null) {
                image = backdrop.image;
                sample = new BitmapShader(image, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP);
                matrix.setScale(2, 2);
                sample.setLocalMatrix(matrix);
                lens = null;
            }
            if (sample != null) {
                if (lens == null && Build.VERSION.SDK_INT >= 33) {
                    lens = Lens.create(sample, area.width(), area.height(),
                            Math.min(radius, area.height() / 2), density);
                }
                view.getLocationInWindow(location);
                root.getLocationInWindow(origin);
                float x = location[0] - origin[0], y = location[1] - origin[1];
                if (lens != null && Build.VERSION.SDK_INT >= 33) {
                    Lens.position(lens, x, y);
                    paint.setShader(lens);
                } else {
                    matrix.setScale(2, 2);
                    matrix.postTranslate(-x, -y);
                    sample.setLocalMatrix(matrix);
                    paint.setShader(sample);
                }
                canvas.drawRoundRect(area, radius, radius, paint);
            }
            paint.setShader(null);
            paint.setColor(0x85FFFFFF);
            canvas.drawRoundRect(area, radius, radius, paint);
            paint.setShader(wash);
            canvas.drawRoundRect(area, radius, radius, paint);
            if (view.isPressed() || view.isFocused()) {
                paint.setShader(null);
                paint.setColor(0x35FFFFFF);
                canvas.drawRoundRect(area, radius, radius, paint);
            }
            paint.setColor(0xFFFFFFFF);
            paint.setShader(shine);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(1.2f * density);
            area.inset(0.7f * density, 0.7f * density);
            canvas.drawRoundRect(area, radius, radius, paint);
            paint.setShader(null);
            paint.setColor(0x147B5B29);
            paint.setStrokeWidth(0.6f * density);
            area.inset(1.1f * density, 1.1f * density);
            canvas.drawRoundRect(area, radius, radius, paint);
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(0xFFFFFFFF);
        }

        @Override public void getOutline(Outline outline) { outline.setRoundRect(getBounds(), radius); }
        @Override public boolean isStateful() { return true; }
        @Override protected boolean onStateChange(int[] state) { invalidateSelf(); return true; }
        @Override public void setAlpha(int alpha) { }
        @Override public void setColorFilter(ColorFilter filter) { }
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    }

    /** Isolated so Android 10–12 never load the Android 13 shader API. */
    private static final class Lens {
        private static final String SOURCE =
                "uniform shader backdrop; uniform float2 size; uniform float2 origin;"
                + "uniform float radius; uniform float density;"
                + "half4 main(float2 p) {"
                + " float2 c = p - size * 0.5;"
                + " float2 q = abs(c) - (size * 0.5 - radius);"
                + " float2 corner = max(q, 0.0);"
                + " float distance = length(corner) + min(max(q.x, q.y), 0.0) - radius;"
                + " float2 n = length(corner) > 0.001 ? normalize(corner) * sign(c)"
                + "   : (q.x > q.y ? float2(sign(c.x), 0) : float2(0, sign(c.y)));"
                + " float rim = 1.0 - smoothstep(0.0, 12.0 * density, -distance);"
                + " float2 uv = p + origin - n * rim * rim * 9.0 * density;"
                + " half4 color = backdrop.eval(uv) * 0.4;"
                + " color += backdrop.eval(uv + float2(2.0, 0) * density) * 0.15;"
                + " color += backdrop.eval(uv - float2(2.0, 0) * density) * 0.15;"
                + " color += backdrop.eval(uv + float2(0, 2.0) * density) * 0.15;"
                + " color += backdrop.eval(uv - float2(0, 2.0) * density) * 0.15;"
                + " float light = dot(n, normalize(float2(-0.6, -0.8)));"
                + " color.rgb += half3(light * rim * 0.10);"
                + " return half4(clamp(color.rgb, 0.0, 1.0), 1); }";

        static Shader create(Shader backdrop, float width, float height, float radius, float density) {
            RuntimeShader shader = new RuntimeShader(SOURCE);
            shader.setInputShader("backdrop", backdrop);
            shader.setFloatUniform("size", width, height);
            shader.setFloatUniform("radius", radius);
            shader.setFloatUniform("density", density);
            return shader;
        }

        static void position(Shader shader, float x, float y) {
            ((RuntimeShader) shader).setFloatUniform("origin", x, y);
        }
    }
}
