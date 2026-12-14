package io.github.saycm.huyaplus;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.Binder;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Parcel;
import android.os.RemoteException;

/** A bound module service owns root; the Huya process only controls its own game session. */
final class RootGameSession {
    interface Listener {
        void display(int id);
        void failed(GameStartResult reason);
        void closed();
    }

    private static final String TOKEN = "io.github.saycm.huyaplus.game";
    private final Context context;
    private final Listener listener;
    private final Handler main = new Handler(Looper.getMainLooper());
    private IBinder service;
    private String action;
    private int width, height, density, displayId;
    private boolean started, bound, stopping, closed, sentGo;
    private boolean releaseConfirmed = true;
    private final IBinder.DeathRecipient death = () -> main.post(this::disconnected);
    private final Binder callback = new Binder() {
        @Override protected boolean onTransact(int code, Parcel data, Parcel reply, int flags) throws RemoteException {
            data.enforceInterface(TOKEN);
            if (code == 1) {
                int id = data.readInt();
                main.post(() -> {
                    if (closed || stopping) return;
                    if (id <= 0 || displayId != 0 && displayId != id) { fail(GameStartResult.DISPLAY_UNAVAILABLE); return; }
                    if (displayId == 0) { displayId = id; listener.display(id); }
                });
            } else if (code == 2) main.post(() -> { releaseConfirmed = true; finish(); });
            else if (code == 3) {
                String name = data.readString();
                main.post(() -> {
                    if (closed || stopping) return;
                    GameStartResult reason = GameStartResult.ROOT_UNAVAILABLE;
                    if ("LAUNCH_DENIED".equals(name)) reason = GameStartResult.LAUNCH_DENIED;
                    else if ("START_FAILED".equals(name)) reason = GameStartResult.START_FAILED;
                    else if ("ROUTE_INVALID".equals(name)) reason = GameStartResult.ROUTE_INVALID;
                    listener.failed(reason);
                    stop();
                });
            } else return super.onTransact(code, data, reply, flags);
            if (reply != null) reply.writeNoException();
            return true;
        }
    };
    private final ServiceConnection connection = new ServiceConnection() {
        @Override public void onServiceConnected(ComponentName name, IBinder binder) {
            if (closed || stopping) return;
            service = binder;
            try {
                binder.linkToDeath(death, 0);
                releaseConfirmed = false;
                request(1);
            } catch (RemoteException | RuntimeException failure) { disconnected(); }
        }
        @Override public void onServiceDisconnected(ComponentName name) { disconnected(); }
        @Override public void onBindingDied(ComponentName name) { disconnected(); }
        @Override public void onNullBinding(ComponentName name) { disconnected(); }
    };

    RootGameSession(Context context, Listener listener) {
        this.context = context.getApplicationContext();
        this.listener = listener;
    }

    void start(String action, int width, int height, int density) {
        if (started || closed) return;
        started = true;
        this.action = action;
        this.width = width;
        this.height = height;
        this.density = density;
        try {
            bound = context.bindService(new Intent().setComponent(new ComponentName(
                    "io.github.saycm.huyaplus", "io.github.saycm.huyaplus.TrustedGameService")),
                    connection, Context.BIND_AUTO_CREATE);
            if (!bound) fail(GameStartResult.SERVICE_UNAVAILABLE);
        } catch (RuntimeException failure) { fail(GameStartResult.SERVICE_UNAVAILABLE); }
    }

    void go() {
        if (closed || stopping || sentGo || displayId == 0 || service == null) return;
        sentGo = true;
        try { request(2); }
        catch (RemoteException | RuntimeException failure) { disconnected(); }
    }

    void stop() {
        if (closed || stopping) return;
        stopping = true;
        if (service == null) { finish(); return; }
        try { request(3); }
        catch (RemoteException | RuntimeException failure) { finish(); }
    }

    boolean releaseConfirmed() { return releaseConfirmed; }

    private void request(int code) throws RemoteException {
        Parcel data = Parcel.obtain(), reply = Parcel.obtain();
        try {
            data.writeInterfaceToken(TOKEN);
            data.writeStrongBinder(callback);
            if (code == 1) {
                data.writeInt(width); data.writeInt(height); data.writeInt(density); data.writeString(action);
            }
            if (!service.transact(code, data, reply, 0)) throw new IllegalStateException("unsupported game service");
            reply.readException();
        } finally { data.recycle(); reply.recycle(); }
    }

    private void fail(GameStartResult reason) {
        if (closed || stopping) return;
        listener.failed(reason);
        stop();
    }

    private void disconnected() {
        if (closed) return;
        if (!stopping) listener.failed(GameStartResult.SERVICE_UNAVAILABLE);
        finish();
    }

    private void finish() {
        if (closed) return;
        closed = true;
        if (service != null) {
            try { service.unlinkToDeath(death, 0); }
            catch (RuntimeException ignored) { }
            service = null;
        }
        if (bound) {
            bound = false;
            try { context.unbindService(connection); }
            catch (RuntimeException ignored) { }
        }
        listener.closed();
    }
}
