package io.github.saycm.huyaplus;

import android.app.Service;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.pm.ServiceInfo;
import android.content.Intent;
import android.os.Binder;
import android.os.Build;
import android.os.IBinder;
import android.os.Parcel;
import android.os.RemoteException;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.util.Base64;

/** The module UID owns su; the caller can request only a validated Huya game. */
public class TrustedGameService extends Service {
    private static final String TOKEN = "io.github.saycm.huyaplus.game";
    private static final String CHANNEL = "trusted_game";
    private static final int NOTIFICATION_ID = 1001;
    private Session session;
    private boolean destroyed;

    @Override public void onCreate() {
        super.onCreate();
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel channel = new NotificationChannel(CHANNEL, "虎牙后台任务",
                    NotificationManager.IMPORTANCE_LOW);
            getSystemService(NotificationManager.class).createNotificationChannel(channel);
        }
        Notification.Builder builder = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(this, CHANNEL) : new Notification.Builder(this);
        builder.setSmallIcon(android.R.drawable.stat_notify_sync_noanim)
                .setContentTitle("虎牙 Plus").setContentText("后台任务运行中")
                .setOngoing(true).setCategory(Notification.CATEGORY_SERVICE);
        startForeground(NOTIFICATION_ID, builder.build(), ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
    }

    private final Binder binder = new Binder() {
        @Override protected boolean onTransact(int code, Parcel data, Parcel reply, int flags)
                throws RemoteException {
            if (code == INTERFACE_TRANSACTION) {
                if (reply != null) reply.writeString(TOKEN);
                return true;
            }
            if (code < 1 || code > 3) return super.onTransact(code, data, reply, flags);
            data.enforceInterface(TOKEN);
            verifyCaller();
            IBinder owner = data.readStrongBinder();
            if (owner == null) throw new IllegalArgumentException("Callback required");
            if (code == 1) {
                int width = data.readInt(), height = data.readInt(), density = data.readInt();
                String action = data.readString();
                if (width < 1 || height < 1 || width > 4096 || height > 4096
                        || (width > 1080 || height > 1080) && !NativeVideoRoute.valid(action)
                        || density < 1 || density > 1000 || action == null || action.length() > 8192
                        || !NativeVideoRoute.valid(action) && !NativeFreeGiftRoute.valid(action)) {
                    throw new IllegalArgumentException("Invalid background request");
                }
                start(owner, width, height, density, action);
            } else {
                Session active;
                synchronized (TrustedGameService.this) {
                    active = session;
                    if (active != null && !active.owner.equals(owner)) {
                        throw new SecurityException("Session owner required");
                    }
                }
                if (active != null) {
                    if (code == 2) active.go();
                    else active.stop();
                }
            }
            if (reply != null) reply.writeNoException();
            return true;
        }
    };

    @Override public IBinder onBind(Intent intent) { return binder; }

    private void verifyCaller() {
        int uid = Binder.getCallingUid();
        if (uid == 0 || uid == android.os.Process.myUid()) return;
        String[] packages = getPackageManager().getPackagesForUid(uid);
        if (packages != null) {
            for (String name : packages) if ("com.duowan.kiwi".equals(name)) return;
        }
        throw new SecurityException("Huya caller required");
    }

    private void start(IBinder owner, int width, int height, int density, String action)
            throws RemoteException {
        Session next;
        synchronized (this) {
            if (destroyed) throw new IllegalStateException("Service stopped");
            if (session != null) throw new IllegalStateException("Game session busy");
            next = new Session(owner, width, height, density, action);
            owner.linkToDeath(next, 0);
            session = next;
        }
        new Thread(next::run, "HuyaTrustedGameIO").start();
    }

    @Override public void onDestroy() {
        Session active;
        synchronized (this) { destroyed = true; active = session; }
        if (active != null) active.stop();
        super.onDestroy();
    }

    private final class Session implements IBinder.DeathRecipient {
        final IBinder owner;
        final int width, height, density;
        final String action;
        private BufferedWriter input;
        private boolean stopped, displayReady, goSent, failed;

        Session(IBinder owner, int width, int height, int density, String action) {
            this.owner = owner; this.width = width; this.height = height;
            this.density = density; this.action = action;
        }

        @Override public void binderDied() { stop(); }

        synchronized void go() {
            if (stopped || !displayReady || goSent || input == null) return;
            goSent = true;
            write("START " + Base64.getEncoder().encodeToString(action.getBytes(StandardCharsets.UTF_8)));
        }

        synchronized void stop() {
            if (stopped) return;
            stopped = true;
            write("STOP");
            if (input != null) try { input.close(); } catch (IOException ignored) {}
        }

        private void write(String command) {
            if (input == null) return;
            try { input.write(command); input.write('\n'); input.flush(); }
            catch (IOException ignored) { stopped = true; }
        }

        private ProcessBuilder helperProcess(String command) {
            // MIUI requires the system caller identity for owned video and web activity displays.
            return (NativeVideoRoute.valid(action) || NativeFreeGiftRoute.valid(action)
                    ? new ProcessBuilder("su", "1000", "-c", command)
                    : new ProcessBuilder("su", "-c", command)).redirectErrorStream(true);
        }

        void run() {
            java.lang.Process process = null;
            Thread startup = null;
            try {
                if (!RootAccess.verify(TrustedGameService.this)) {
                    fail(GameStartResult.ROOT_UNAVAILABLE);
                    return;
                }
                synchronized (this) { if (stopped) return; }
                String apk = getApplicationInfo().sourceDir.replace("'", "'\\''");
                String command = "CLASSPATH='" + apk + "' exec /system/bin/app_process /system/bin "
                        + "io.github.saycm.huyaplus.TrustedGameHelper " + width + " " + height + " " + density
                        + " " + (android.os.Process.myUid() / 100000);
                process = helperProcess(command).start();
                final java.lang.Process running = process;
                synchronized (this) {
                    input = new BufferedWriter(new OutputStreamWriter(process.getOutputStream(), StandardCharsets.UTF_8));
                    if (stopped) { write("STOP"); input.close(); }
                }
                startup = new Thread(() -> {
                    try {
                        Thread.sleep(20_000);
                        boolean cancelled;
                        synchronized (Session.this) {
                            if (displayReady) return;
                            cancelled = stopped;
                        }
                        if (!cancelled) fail(GameStartResult.ROOT_UNAVAILABLE);
                        stop();
                        // Before a display exists, a blocked/ungranted su must not remain pending.
                        running.destroy();
                    } catch (InterruptedException ignored) { Thread.currentThread().interrupt(); }
                }, "HuyaTrustedStartupDeadline");
                startup.setDaemon(true);
                startup.start();
                try (BufferedReader output = new BufferedReader(new InputStreamReader(
                        process.getInputStream(), StandardCharsets.UTF_8))) {
                    String line;
                    while ((line = output.readLine()) != null) {
                        if (line.startsWith("HUYA_DISPLAY ")) {
                            int display;
                            try { display = Integer.parseInt(line.substring(13)); }
                            catch (NumberFormatException ignored) { continue; }
                            boolean notify;
                            synchronized (this) {
                                notify = display > 0 && !displayReady && !stopped;
                                if (notify) displayReady = true;
                            }
                            if (notify) callback(1, display, null);
                        } else if (line.startsWith("HUYA_FAILED ")) {
                            try { fail(GameStartResult.valueOf(line.substring(12))); }
                            catch (IllegalArgumentException ignored) { fail(GameStartResult.START_FAILED); }
                        }
                    }
                }
                process.waitFor();
                boolean missing;
                synchronized (this) { missing = !displayReady && !stopped && !failed; }
                if (missing) fail(GameStartResult.ROOT_UNAVAILABLE);
            } catch (IOException | SecurityException failure) {
                fail(GameStartResult.ROOT_UNAVAILABLE);
            } catch (InterruptedException failure) {
                Thread.currentThread().interrupt();
                stop();
            } finally {
                stop();
                // Do not claim release while the helper is still alive.
                if (process != null) {
                    boolean interrupted = false;
                    for (;;) {
                        try { process.waitFor(); break; }
                        catch (InterruptedException ignored) { interrupted = true; }
                    }
                    if (interrupted) Thread.currentThread().interrupt();
                }
                if (startup != null) startup.interrupt();
                owner.unlinkToDeath(this, 0);
                synchronized (TrustedGameService.this) {
                    if (session == this) session = null;
                }
                callback(2, 0, null);
            }
        }

        void fail(GameStartResult result) {
            synchronized (this) { if (failed) return; failed = true; }
            callback(3, 0, result.name());
        }

        void callback(int code, int display, String result) {
            Parcel data = Parcel.obtain(), reply = Parcel.obtain();
            try {
                data.writeInterfaceToken(TOKEN);
                if (code == 1) data.writeInt(display);
                if (code == 3) data.writeString(result);
                owner.transact(code, data, reply, 0);
                reply.readException();
            } catch (RemoteException | RuntimeException failure) { stop(); }
            finally { data.recycle(); reply.recycle(); }
        }
    }
}
