package io.github.saycm.huyaplus;

import java.lang.reflect.Executable;
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;

import io.github.libxposed.api.XposedModule;

/** Owns the hooks and resources installed by one feature. */
final class HookRuntime {
    private final XposedModule api;
    private final Consumer<Throwable> report;
    private final Map<String, Scope> active = new HashMap<>();
    private final ThreadLocal<Scope> installing = new ThreadLocal<>();
    private final ThreadLocal<Scope> invoking = new ThreadLocal<>();

    HookRuntime(XposedModule api, Consumer<Throwable> report) {
        this.api = api;
        this.report = report;
    }

    synchronized void register(String feature, boolean enabled, Runnable install) {
        Scope previous = active.get(feature);
        if (enabled && previous != null) return;
        if (!enabled) {
            if (previous != null) previous.close();
            active.remove(feature);
            HookStatus.record(feature, HookStatus.DISABLED, "本次启动时功能开关关闭");
            return;
        }
        Scope scope = new Scope(feature);
        HookStatus.begin(feature);
        Scope outer = installing.get();
        installing.set(scope);
        boolean aborted = false;
        try { install.run(); }
        catch (Throwable failure) {
            aborted = true;
            scope.failure(failure);
            scope.close();
            report.accept(failure);
        } finally { restore(installing, outer); }
        if (!aborted && scope.registered > 0) active.put(feature, scope);
        else scope.close();
        int count = aborted ? 0 : scope.registered;
        String state = count == 0 ? HookStatus.FAILED
                : scope.failed == 0 ? HookStatus.REGISTERED : HookStatus.PARTIAL;
        String reason = "已注册 " + count + " 个接口";
        if (!scope.reason.isEmpty()) reason += "；" + scope.reason;
        else if (count == 0) reason += "；未找到可注册的宿主接口";
        HookStatus.record(feature, state, reason);
    }

    boolean optional(Runnable install) {
        Scope parent = installing.get();
        if (parent == null) throw new IllegalStateException("No feature installation");
        Scope child = new Scope(parent.feature);
        installing.set(child);
        try {
            install.run();
            if (child.failed != 0) {
                child.close();
                parent.failed += child.failed;
                parent.reason = child.reason;
                return false;
            }
            parent.registered += child.registered;
            parent.own(child::close);
            return true;
        } catch (Throwable failure) {
            child.close();
            parent.failure(failure);
            report.accept(failure);
            return false;
        } finally { restore(installing, parent); }
    }

    boolean installing() { return installing.get() != null; }

    void failure(Throwable failure) {
        Scope scope = installing.get();
        if (scope != null) scope.failure(failure);
        else {
            scope = invoking.get();
            if (scope != null) HookStatus.runtimeFailure(scope.feature, "callback", failure);
        }
    }

    Consumer<Runnable> cleanupOwner() {
        Scope scope = installing.get();
        if (scope == null) scope = invoking.get();
        return scope == null ? cleanup -> {} : scope::own;
    }

    void effect(String detail) {
        Scope scope = invoking.get();
        if (scope != null) HookStatus.effect(scope.feature, detail);
    }

    XposedModule.HookBuilder track(Executable target) {
        XposedModule.HookBuilder delegate = api.hook(target);
        Scope scope = installing.get();
        String origin = target.getDeclaringClass().getName() + "." + target.getName();
        return new XposedModule.HookBuilder() {
            @Override public XposedModule.HookBuilder setPriority(int value) { delegate.setPriority(value); return this; }
            @Override public XposedModule.HookBuilder setExceptionMode(XposedModule.ExceptionMode value) { delegate.setExceptionMode(value); return this; }
            @Override public XposedModule.HookBuilder setId(String value) { delegate.setId(value); return this; }
            @Override public XposedModule.HookHandle intercept(XposedModule.Hooker interceptor) {
                XposedModule.HookHandle handle = delegate.intercept(chain -> {
                    if (scope == null) return interceptor.intercept(chain);
                    if (scope.closed) return chain.proceed();
                    if (scope.hit.compareAndSet(false, true)) HookStatus.hit(scope.feature, origin);
                    Scope outer = invoking.get();
                    invoking.set(scope);
                    try { return interceptor.intercept(chain); }
                    catch (Throwable failure) {
                        HookStatus.runtimeFailure(scope.feature, origin, failure);
                        throw failure;
                    } finally { restore(invoking, outer); }
                });
                if (scope != null) { scope.registered++; scope.own(handle::unhook); }
                return handle;
            }
        };
    }

    private static void restore(ThreadLocal<Scope> slot, Scope previous) {
        if (previous == null) slot.remove(); else slot.set(previous);
    }

    private final class Scope {
        final String feature;
        final ArrayDeque<Runnable> cleanup = new ArrayDeque<>();
        final AtomicBoolean hit = new AtomicBoolean();
        volatile boolean closed;
        int registered, failed;
        String reason = "";

        Scope(String feature) { this.feature = feature; }

        void failure(Throwable error) {
            failed++;
            reason = error.getClass().getSimpleName() + ": " + error.getMessage();
        }

        synchronized void own(Runnable resource) {
            if (!closed) cleanup.push(resource);
            else release(resource);
        }

        void close() {
            ArrayDeque<Runnable> resources;
            synchronized (this) {
                if (closed) return;
                closed = true;
                resources = new ArrayDeque<>(cleanup);
                cleanup.clear();
            }
            for (Runnable resource : resources) release(resource);
        }

        private void release(Runnable resource) {
            try { resource.run(); }
            catch (Throwable failure) {
                HookStatus.runtimeFailure(feature, "cleanup", failure);
                report.accept(failure);
            }
        }
    }
}
