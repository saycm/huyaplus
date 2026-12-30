package io.github.saycm.huyaplus;

import java.lang.reflect.Method;
import java.lang.ref.WeakReference;

final class HuyaComponents {
    private static volatile Registry cached;

    private static final class Registry {
        final WeakReference<ClassLoader> loader;
        final WeakReference<Method> method;

        Registry(ClassLoader loader, Method method) {
            this.loader = new WeakReference<>(loader);
            this.method = new WeakReference<>(method);
        }
    }
    private HuyaComponents() {}

    static Object get(ClassLoader loader, Class<?> type) throws ReflectiveOperationException {
        Registry registry = cached;
        Method resolved = registry != null && registry.loader.get() == loader ? registry.method.get() : null;
        if (resolved != null) return resolved.invoke(null, type);
        for (String name : new String[]{"ryxq.xxe", "ryxq.axa", "ryxq.sza", "ryxq.pza", "ryxq.nxa"}) {
            try {
                Method lookup = loader.loadClass(name).getDeclaredMethod("i", Class.class);
                Object component = lookup.invoke(null, type);
                cached = new Registry(loader, lookup);
                return component;
            } catch (ClassNotFoundException | NoSuchMethodException missing) {
            }
        }
        throw new NoSuchMethodException("component registry");
    }
}
