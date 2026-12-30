package io.github.saycm.huyaplus;

import io.github.libxposed.api.XposedModule;
import java.lang.reflect.Executable;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

final class MonitorUploadControl {
    private static final String[] AD_CONFIG_CLASSES = {
            "ryxq.eja", "ryxq.wla", "ryxq.tla", "ryxq.nja"
    };
    private static final String[] MONITOR_RUNNERS = {
            "ryxq.jp7$b", "ryxq.xr7$b", "ryxq.ur7$b", "ryxq.gp7$b"
    };
    private static final String[] STATISTICS_REPORTERS = {
            "ryxq.kjb", "ryxq.gmb", "ryxq.dmb", "ryxq.bkb"
    };
    private static final String[] STATISTICS_OPTIONS = {
            "ryxq.hjb", "ryxq.dmb", "ryxq.amb", "ryxq.yjb"
    };

    static void install(Function<Executable, XposedModule.HookBuilder> hooks,
            ClassLoader loader, boolean blocked) {
        if (!blocked) return;
        try {
            Class<?> writer = loader.loadClass("com.duowan.monitor.core.WupWriter");
            Class<?> statistics = loader.loadClass("com.huya.statistics.core.TaskManager");
            Class<?> event = loader.loadClass("com.huya.statistics.core.StatisticsContent");
            Method adConfigReceived = null;
            int profile = -1;
            for (int index = 0; index < AD_CONFIG_CLASSES.length; index++) {
                try {
                    adConfigReceived = loader.loadClass(AD_CONFIG_CLASSES[index])
                            .getDeclaredMethod("reportAdConfigReceived", String.class, boolean.class);
                    profile = index;
                    break;
                } catch (ClassNotFoundException | NoSuchMethodException missing) {
                }
            }
            if (adConfigReceived == null)
                throw new ClassNotFoundException("ad config callback");
            List<Method> targets = new ArrayList<>(Arrays.asList(
                writer.getDeclaredMethod("a", loader.loadClass("com.duowan.monitor.jce.MetricDetail")),
                loader.loadClass("com.duowan.monitor.core.WupWriter$a").getDeclaredMethod("run"),
                loader.loadClass(MONITOR_RUNNERS[profile]).getDeclaredMethod("run"),
                writer.getDeclaredMethod("reportResult",
                        loader.loadClass("com.duowan.monitor.mode.MonitorReportResult")),
                adConfigReceived,
                loader.loadClass(profile == 3 ? "ryxq.yb" : "ryxq.kc").getDeclaredMethod("anchorOrderArrive", String.class, String.class,
                        long.class, long.class, String.class, String.class, String.class, long.class, boolean.class),
                statistics.getDeclaredMethod("addTask", event),
                statistics.getDeclaredMethod("addTaskWithDirectly", event),
                loader.loadClass("com.huya.statistics.core.TaskManager$a").getDeclaredMethod("run"),
                loader.loadClass("com.huya.statistics.core.TaskManager$e").getDeclaredMethod("run"),
                statistics.getDeclaredMethod("reportImmediately"),
                loader.loadClass(STATISTICS_REPORTERS[profile])
                        .getDeclaredMethod("M", List.class, boolean.class),
                loader.loadClass("com.huya.statistics.core.StatisticsReportResultHelper")
                        .getDeclaredMethod("reportCache", loader.loadClass("android.content.Context"),
                                loader.loadClass(STATISTICS_OPTIONS[profile])),
                loader.loadClass("com.tencent.ams.monitor.metric.AdMetricService")
                        .getDeclaredMethod("sendOnNetworkThread", Collection.class)
            ));
            addNewReportTargets(loader, targets);
            for (Method target : targets) {
                if (target.getReturnType() != void.class)
                    throw new IllegalStateException("monitor interface mismatch");
            }
            for (Method target : targets) hooks.apply(target).intercept(chain -> null);
        } catch (ReflectiveOperationException failure) {
            throw new IllegalStateException("monitor upload interface mismatch", failure);
        }
    }

    private static void addNewReportTargets(ClassLoader loader, List<Method> targets)
            throws ReflectiveOperationException {
        Class<?> reporter;
        try {
            reporter = loader.loadClass("com.duowan.newreport.NewReportModule");
        } catch (ClassNotFoundException unavailable) {
            return;
        }
        Class<?> ref = loader.loadClass("com.duowan.ark.util.ref.data.RefInfo");
        // Keep popup display counters and cooldowns intact; block only event submission.
        targets.add(reporter.getDeclaredMethod("event", String.class));
        targets.add(reporter.getDeclaredMethod("eventWithRef", String.class, ref));
        targets.add(reporter.getDeclaredMethod("eventWithRef", String.class, ref, Map.class));
        targets.add(reporter.getDeclaredMethod("eventWithRef", String.class, ref, Map.class, Map.class));
        targets.add(reporter.getDeclaredMethod("eventWithRef", String.class, ref,
                loader.loadClass("com.google.gson.JsonObject")));
    }
}
