package io.github.saycm.huyaplus;

import android.app.ActivityOptions;
import android.content.Context;
import android.content.Intent;
import android.graphics.PixelFormat;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Bundle;
import android.os.Looper;
import android.os.Process;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Base64;

/** Fixed root entry point. Its private display is destroyed instead of moving tasks to display 0. */
public final class TrustedGameHelper {
    private VirtualDisplay display;
    private ImageReader reader;
    private HandlerThread frames;
    private volatile boolean started;
    private boolean closed;
    private Thread deadline;

    public static void main(String[] args) {
        TrustedGameHelper helper = new TrustedGameHelper();
        try { helper.run(args); }
        catch (SecurityException failure) { protocol("HUYA_FAILED " + GameStartResult.LAUNCH_DENIED.name()); }
        catch (Throwable failure) { protocol("HUYA_FAILED " + GameStartResult.START_FAILED.name()); }
        finally {
            try { helper.close(); }
            finally { System.exit(0); }
        }
    }

    private void run(String[] args) throws Exception {
        if (Process.myUid() != 0 && Process.myUid() != 1000) {
            protocol("HUYA_FAILED " + GameStartResult.ROOT_UNAVAILABLE.name());
            return;
        }
        if (args.length != 4) throw new IllegalArgumentException("Invalid display dimensions");
        int width = Integer.parseInt(args[0]), height = Integer.parseInt(args[1]), density = Integer.parseInt(args[2]);
        int userId = Integer.parseInt(args[3]);
        if (width < 1 || width > 4096 || height < 1 || height > 4096 || density < 1 || density > 1000)
            throw new IllegalArgumentException("Invalid display dimensions");
        if (userId < 0 || userId > Integer.MAX_VALUE / 100000)
            throw new IllegalArgumentException("Invalid module user");
        deadline = new Thread(() -> {
            try {
                Thread.sleep(20_000);
                if (!started) {
                    protocol("HUYA_FAILED " + GameStartResult.START_TIMEOUT.name());
                    try { close(); } finally { System.exit(0); }
                }
                Thread.sleep(300_000 - 20_000);
                try { close(); } finally { System.exit(0); }
            } catch (InterruptedException ignored) { Thread.currentThread().interrupt(); }
        }, "HuyaTrustedLifetime");
        deadline.setDaemon(true);
        deadline.start();
        Class<?> runtime = Class.forName("dalvik.system.VMRuntime");
        Object vm = runtime.getDeclaredMethod("getRuntime").invoke(null);
        runtime.getDeclaredMethod("setHiddenApiExemptions", String[].class).invoke(vm, (Object) new String[]{"L"});
        Looper.prepareMainLooper();
        Class<?> activityThread = Class.forName("android.app.ActivityThread");
        Object thread = activityThread.getDeclaredMethod("systemMain").invoke(null);
        Context context = (Context) activityThread.getDeclaredMethod("getSystemContext").invoke(thread);
        frames = new HandlerThread("HuyaTrustedFrames");
        frames.start();
        reader = frameReader(width, height);
        reader.setOnImageAvailableListener(source -> {
            try (Image image = source.acquireLatestImage()) { /* Drain actual rendered frames. */ }
            catch (IllegalStateException ignored) { /* Reader was closed during shutdown. */ }
        }, new Handler(frames.getLooper()));
        DisplayManager manager = (DisplayManager) context.getSystemService(Context.DISPLAY_SERVICE);
        // OWN_CONTENT_ONLY | PRESENTATION | TRUSTED | DESTROY_CONTENT_ON_REMOVAL. No PUBLIC flag.
        display = manager.createVirtualDisplay("HuyaTrustedBackgroundGame", width, height, density,
                reader.getSurface(), 8 | 2 | 1024 | 256);
        if (display == null) {
            protocol("HUYA_FAILED " + GameStartResult.DISPLAY_UNAVAILABLE.name());
            return;
        }
        protocol("HUYA_DISPLAY " + display.getDisplay().getDisplayId());
        try (BufferedReader input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8))) {
            String line;
            while ((line = command(input)) != null) {
                if ("STOP".equals(line)) return;
                if (!line.startsWith("START ") || started) throw new IllegalArgumentException("Invalid helper command");
                String action = new String(Base64.getDecoder().decode(line.substring(6)), StandardCharsets.UTF_8);
                boolean video = NativeVideoRoute.valid(action);
                boolean freeGift = NativeFreeGiftRoute.valid(action);
                if (action.length() > 8192 || !video && !freeGift && (Process.myUid() == 1000
                        || NativeGameRoute.gameKey(action).isEmpty()))
                    throw new IllegalArgumentException("Invalid native route");
                Intent intent = video ? NativeVideoRoute.intent(action)
                        : freeGift ? NativeFreeGiftRoute.intent(action) : NativeGameRoute.intent(action);
                intent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_MULTIPLE_TASK);
                ActivityOptions options = ActivityOptions.makeBasic();
                options.setLaunchDisplayId(display.getDisplay().getDisplayId());
                started = true;
                startActivity(intent, options.toBundle(), userId);
                protocol("HUYA_STARTED");
            }
        } finally { deadline.interrupt(); }
    }

    private static ImageReader frameReader(int width, int height) {
        int frameWidth = Math.max(1, (width + 1) / 2);
        int frameHeight = Math.max(1, (height + 1) / 2);
        return ImageReader.newInstance(frameWidth, frameHeight, PixelFormat.RGBA_8888, 1);
    }

    private static void startActivity(Intent intent, Bundle options, int userId) throws Exception {
        // Match am start: systemMain's application thread is not an AMS-registered app caller.
        Class<?> manager = Class.forName("android.app.ActivityTaskManager");
        Object service = manager.getDeclaredMethod("getService").invoke(null);
        Class<?> api = Class.forName("android.app.IActivityTaskManager");
        Method start;
        Object[] arguments;
        String callingPackage = Process.myUid() == 1000 ? "android" : "com.android.shell";
        try {
            start = api.getMethod("startActivityAsUser",
                    Class.forName("android.app.IApplicationThread"), String.class, String.class,
                    Intent.class, String.class, IBinder.class, String.class, int.class, int.class,
                    Class.forName("android.app.ProfilerInfo"), Bundle.class, int.class);
            arguments = new Object[]{null, callingPackage, null, intent, null, null, null,
                    0, 0, null, options, userId};
        } catch (NoSuchMethodException legacy) {
            start = api.getMethod("startActivityAsUser",
                    Class.forName("android.app.IApplicationThread"), String.class,
                    Intent.class, String.class, IBinder.class, String.class, int.class, int.class,
                    Class.forName("android.app.ProfilerInfo"), Bundle.class, int.class);
            arguments = new Object[]{null, callingPackage, intent, null, null, null,
                    0, 0, null, options, userId};
        }
        try {
            int result = (Integer) start.invoke(service, arguments);
            if (result < 0 || result > 3) throw new SecurityException("Root activity launch rejected");
        } catch (InvocationTargetException failure) {
            if (failure.getCause() instanceof SecurityException) throw (SecurityException) failure.getCause();
            throw failure;
        }
    }

    private static String command(BufferedReader input) throws Exception {
        StringBuilder line = new StringBuilder();
        int ch;
        while ((ch = input.read()) != -1 && ch != '\n') {
            if (line.length() >= 16_384) throw new IllegalArgumentException("Helper command too long");
            line.append((char) ch);
        }
        return ch == -1 && line.length() == 0 ? null : line.toString();
    }

    private synchronized void close() {
        if (closed) return;
        closed = true;
        if (deadline != null) deadline.interrupt();
        if (display != null) { display.release(); display = null; }
        if (reader != null) { reader.close(); reader = null; }
        if (frames != null) { frames.quitSafely(); frames = null; }
        protocol("HUYA_CLOSED");
    }

    private static void protocol(String message) { System.out.println(message); System.out.flush(); }
}
