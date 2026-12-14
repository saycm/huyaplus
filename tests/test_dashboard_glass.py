"""Exercise dashboard lens geometry when cards resize without resizing the backdrop."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK


SOURCES = {
    "android/os/Build.java": """
package android.os;
public class Build {public static class VERSION {public static int SDK_INT=33;}}
""",
    "android/util/DisplayMetrics.java": """
package android.util;
public class DisplayMetrics {public float density=1;}
""",
    "android/content/res/Resources.java": """
package android.content.res;
public class Resources {
 public android.util.DisplayMetrics getDisplayMetrics(){return new android.util.DisplayMetrics();}
}
""",
    "android/view/View.java": """
package android.view;
public class View {
 public static final int SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR=16;
 public android.content.res.Resources getResources(){return new android.content.res.Resources();}
 public int getPaddingLeft(){return 0;} public int getPaddingTop(){return 0;}
 public int getPaddingRight(){return 0;} public int getPaddingBottom(){return 0;}
 public void setBackgroundTintList(android.content.res.ColorStateList colors){}
 public void setBackground(android.graphics.drawable.Drawable background){}
 public void setPadding(int left,int top,int right,int bottom){}
 public void setElevation(float elevation){} public boolean isClickable(){return false;}
 public void setStateListAnimator(android.animation.StateListAnimator animator){}
 public void setClipToOutline(boolean clip){}
 public interface OnTouchListener {boolean onTouch(View view,MotionEvent event);}
 public void setOnTouchListener(OnTouchListener listener){}
 public ViewPropertyAnimator animate(){return null;}
 public ViewTreeObserver getViewTreeObserver(){return null;}
 public interface OnLayoutChangeListener {
  void onLayoutChange(View view,int left,int top,int right,int bottom,int oldLeft,int oldTop,int oldRight,int oldBottom);
 }
 public void addOnLayoutChangeListener(OnLayoutChangeListener listener){}
 public void setSystemUiVisibility(int visibility){} public int getSystemUiVisibility(){return 0;}
 public void getLocationInWindow(int[] location){location[0]=0;location[1]=0;}
 public boolean isPressed(){return false;} public boolean isFocused(){return false;}
}
""",
    "android/graphics/Rect.java": """
package android.graphics;
public class Rect {
 public int left,top,right,bottom;
 public Rect(int left,int top,int right,int bottom){this.left=left;this.top=top;this.right=right;this.bottom=bottom;}
 public int width(){return right-left;} public int height(){return bottom-top;}
}
""",
    "android/graphics/RectF.java": """
package android.graphics;
public class RectF {
 private float left,top,right,bottom;
 public void set(Rect bounds){left=bounds.left;top=bounds.top;right=bounds.right;bottom=bounds.bottom;}
 public float width(){return right-left;} public float height(){return bottom-top;}
 public boolean isEmpty(){return width()<=0||height()<=0;}
 public void inset(float horizontal,float vertical){left+=horizontal;right-=horizontal;top+=vertical;bottom-=vertical;}
}
""",
    "android/graphics/drawable/Drawable.java": """
package android.graphics.drawable;
import android.graphics.*;
public abstract class Drawable {
 private Rect bounds=new Rect(0,0,0,0);
 public void setBounds(int left,int top,int right,int bottom){bounds=new Rect(left,top,right,bottom);onBoundsChange(bounds);}
 public Rect getBounds(){return bounds;} protected void onBoundsChange(Rect bounds){}
 public abstract void draw(Canvas canvas); public abstract void setAlpha(int alpha);
 public abstract void setColorFilter(ColorFilter filter); public abstract int getOpacity();
 public void getOutline(Outline outline){} public boolean isStateful(){return false;}
 protected boolean onStateChange(int[] state){return false;} public void invalidateSelf(){}
}
""",
    "android/graphics/Shader.java": """
package android.graphics;
public class Shader {public enum TileMode {CLAMP} public void setLocalMatrix(Matrix matrix){}}
""",
    "android/graphics/RuntimeShader.java": """
package android.graphics;
public class RuntimeShader extends Shader {
 public final java.util.Map<String,float[]> uniforms=new java.util.HashMap<>();
 public RuntimeShader(String source){
  if(android.os.Build.VERSION.SDK_INT<33)throw new AssertionError("RuntimeShader used on an older Android version");
 }
 public void setInputShader(String name,Shader shader){}
 public void setFloatUniform(String name,float... values){uniforms.put(name,values);}
}
""",
    "android/graphics/Bitmap.java": """
package android.graphics;
public class Bitmap {
 public enum Config {ARGB_8888}
 public static Bitmap createBitmap(int width,int height,Config config){return new Bitmap();}
}
""",
    "android/graphics/BitmapShader.java": """
package android.graphics;
public class BitmapShader extends Shader {public BitmapShader(Bitmap image,TileMode horizontal,TileMode vertical){}}
""",
    "android/graphics/LinearGradient.java": """
package android.graphics;
public class LinearGradient extends Shader {
 public LinearGradient(float startX,float startY,float endX,float endY,int[] colors,float[] positions,TileMode tile){}
 public LinearGradient(float startX,float startY,float endX,float endY,int startColor,int endColor,TileMode tile){}
}
""",
    "android/graphics/RadialGradient.java": """
package android.graphics;
public class RadialGradient extends Shader {
 public RadialGradient(float centerX,float centerY,float radius,int[] colors,float[] stops,TileMode tile){}
}
""",
    "android/graphics/Matrix.java": """
package android.graphics;
public class Matrix {public void setScale(float horizontal,float vertical){} public boolean postTranslate(float horizontal,float vertical){return true;}}
""",
    "android/graphics/Paint.java": """
package android.graphics;
public class Paint {
 public static final int ANTI_ALIAS_FLAG=1,FILTER_BITMAP_FLAG=2;
 public enum Style {FILL,STROKE}
 public Paint(int flags){} public void setShader(Shader shader){} public void setColor(int color){}
 public void setStyle(Style style){} public void setStrokeWidth(float width){}
 public void setAlpha(int alpha){} public void setColorFilter(ColorFilter filter){}
}
""",
    "android/graphics/Path.java": """
package android.graphics;
public class Path {
 public void moveTo(float horizontal,float vertical){}
 public void cubicTo(float firstX,float firstY,float secondX,float secondY,float endX,float endY){}
}
""",
    "android/graphics/Canvas.java": """
package android.graphics;
public class Canvas {
 public Canvas(){} public Canvas(Bitmap image){} public void scale(float horizontal,float vertical){}
 public void drawRect(float left,float top,float right,float bottom,Paint paint){}
 public void drawCircle(float centerX,float centerY,float radius,Paint paint){}
 public void drawPath(Path path,Paint paint){} public void drawBitmap(Bitmap image,Rect source,RectF target,Paint paint){}
 public void drawRoundRect(RectF bounds,float horizontal,float vertical,Paint paint){}
}
""",
    "io/github/saycm/huyaplus/R.java": """
package io.github.saycm.huyaplus;
public class R {public static class id {
 public static final int status_card=1,launcher_card=2,app_card=3,guide_card=4,community_channel_row=5,
  community_discussion_row=6,dashboard_version=7,action_authorize_root=8,action_app=9,
  switch_hide_launcher_icon=10,dashboard_scroll=11;
}}
""",
    "io/github/saycm/huyaplus/DashboardGlassProbe.java": """
package io.github.saycm.huyaplus;
import android.graphics.*;
import android.graphics.drawable.Drawable;
import android.view.View;
import java.lang.reflect.*;
public class DashboardGlassProbe {
 static void check(boolean condition,String message){if(!condition)throw new AssertionError(message);}
 public static void main(String[] args)throws Exception {
  android.os.Build.VERSION.SDK_INT=Integer.parseInt(args[0]);
  Class<?> backdropType=Class.forName("io.github.saycm.huyaplus.DashboardGlass$Backdrop");
  Constructor<?> backdropConstructor=backdropType.getDeclaredConstructor();backdropConstructor.setAccessible(true);
  Drawable backdrop=(Drawable)backdropConstructor.newInstance();
  Class<?> surfaceType=Class.forName("io.github.saycm.huyaplus.DashboardGlass$Surface");
  Constructor<?> surfaceConstructor=surfaceType.getDeclaredConstructor(View.class,View.class,backdropType,float.class);
  surfaceConstructor.setAccessible(true);
  Drawable surface=(Drawable)surfaceConstructor.newInstance(new View(),new View(),backdrop,30f);
  Field lens=surfaceType.getDeclaredField("lens");lens.setAccessible(true);
  Canvas canvas=new Canvas();surface.setBounds(0,0,180,80);surface.draw(canvas);
  check(lens.get(surface)==null,"An uninitialized backdrop must not create a lens");
  backdrop.setBounds(0,0,400,600);surface.draw(canvas);
  if(android.os.Build.VERSION.SDK_INT>=33)verify((RuntimeShader)lens.get(surface),180,80,30);
  surface.setBounds(0,0,240,40);surface.draw(canvas);
  if(android.os.Build.VERSION.SDK_INT>=33)verify((RuntimeShader)lens.get(surface),240,40,20);
  backdrop.setBounds(0,0,500,800);surface.draw(canvas);
  if(android.os.Build.VERSION.SDK_INT>=33)verify((RuntimeShader)lens.get(surface),240,40,20);
  else check(lens.get(surface)==null,"Older Android versions must keep using the bitmap fallback");
 }
 static void verify(RuntimeShader lens,float width,float height,float radius){
  float[] size=lens.uniforms.get("size");
  check(size[0]==width&&size[1]==height,"Lens uses stale card size: "+size[0]+"x"+size[1]);
  check(lens.uniforms.get("radius")[0]==radius,"Lens corner radius must fit the current height");
 }
}
""",
}


class DashboardGlassTest(unittest.TestCase):
    def test_lens_tracks_card_bounds_and_keeps_older_android_fallback(self):
        with tempfile.TemporaryDirectory(prefix="huya-dashboard-") as folder:
            work = Path(folder)
            sources = []
            for name, content in SOURCES.items():
                path = work / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
                sources.append(path)
            android = SDK / "platforms/android-36/android.jar"
            classes = work / "classes"
            module = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/DashboardGlass.java"
            result = subprocess.run(
                [JDK / "bin" / ("javac" + EXE), "-encoding", "UTF-8", "-cp", android,
                 "-d", classes, *sources, module], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for version in (33, 32, 29):
                with self.subTest(android=version):
                    result = subprocess.run(
                        [JDK / "bin" / ("java" + EXE), "-cp", os.pathsep.join(map(str, (classes, android))),
                         "io.github.saycm.huyaplus.DashboardGlassProbe", str(version)],
                        capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
