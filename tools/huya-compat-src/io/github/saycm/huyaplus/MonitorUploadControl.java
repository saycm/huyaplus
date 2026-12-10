package io.github.saycm.huyaplus;

import io.github.libxposed.api.XposedModule;
import java.lang.reflect.Executable;
import java.lang.reflect.Method;
import java.util.Collection;
import java.util.List;
import java.util.function.Function;

final class MonitorUploadControl {
    static void install(Function<Executable, XposedModule.HookBuilder> hooks,
            ClassLoader loader, boolean blocked) {
        if (!blocked) return;
        try {
            Class<?> writer = loader.loadClass("com.duowan.monitor.core.WupWriter");
            Class<?> statistics = loader.loadClass("com.huya.statistics.core.TaskManager");
            Class<?> event = loader.loadClass("com.huya.statistics.core.StatisticsContent");
            Method[] targets = {
                writer.getDeclaredMethod("a", loader.loadClass("com.duowan.monitor.jce.MetricDetail")),
                loader.loadClass("com.duowan.monitor.core.WupWriter$a").getDeclaredMethod("run"),
                loader.loadClass("ryxq.jp7$b").getDeclaredMethod("run"),
                writer.getDeclaredMethod("reportResult",
                        loader.loadClass("com.duowan.monitor.mode.MonitorReportResult")),
                loader.loadClass("ryxq.eja").getDeclaredMethod("reportAdConfigReceived", String.class, boolean.class),
                loader.loadClass("ryxq.kc").getDeclaredMethod("anchorOrderArrive", String.class, String.class,
                        long.class, long.class, String.class, String.class, String.class, long.class, boolean.class),
                statistics.getDeclaredMethod("addTask", event),
                statistics.getDeclaredMethod("addTaskWithDirectly", event),
                loader.loadClass("com.huya.statistics.core.TaskManager$a").getDeclaredMethod("run"),
                loader.loadClass("com.huya.statistics.core.TaskManager$e").getDeclaredMethod("run"),
                statistics.getDeclaredMethod("reportImmediately"),
                loader.loadClass("ryxq.kjb").getDeclaredMethod("M", List.class, boolean.class),
                loader.loadClass("com.huya.statistics.core.StatisticsReportResultHelper")
                        .getDeclaredMethod("reportCache", loader.loadClass("android.content.Context"),
                                loader.loadClass("ryxq.hjb")),
                loader.loadClass("com.tencent.ams.monitor.metric.AdMetricService")
                        .getDeclaredMethod("sendOnNetworkThread", Collection.class)
            };
            for (Method target : targets) {
                if (target.getReturnType() != void.class)
                    throw new IllegalStateException("monitor interface mismatch");
            }
            for (Method target : targets) hooks.apply(target).intercept(chain -> null);
        } catch (ReflectiveOperationException failure) {
            throw new IllegalStateException("monitor upload interface mismatch", failure);
        }
    }
}
