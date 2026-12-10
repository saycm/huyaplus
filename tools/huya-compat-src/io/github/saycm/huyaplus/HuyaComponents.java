package io.github.saycm.huyaplus;

import java.lang.reflect.Method;

final class HuyaComponents {
    private HuyaComponents() {}

    static Object get(ClassLoader loader, Class<?> type) throws ReflectiveOperationException {
        Method lookup = loader.loadClass("ryxq.axa").getDeclaredMethod("i", Class.class);
        return lookup.invoke(null, type);
    }
}
