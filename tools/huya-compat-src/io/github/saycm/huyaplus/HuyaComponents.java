package io.github.saycm.huyaplus;

import java.lang.reflect.Method;

final class HuyaComponents {
    private HuyaComponents() {}

    static Object get(ClassLoader loader, Class<?> type) throws ReflectiveOperationException {
        for (String name : new String[]{"ryxq.xxe", "ryxq.axa", "ryxq.sza", "ryxq.pza"}) {
            try {
                Method lookup = loader.loadClass(name).getDeclaredMethod("i", Class.class);
                return lookup.invoke(null, type);
            } catch (ClassNotFoundException | NoSuchMethodException missing) {
            }
        }
        throw new NoSuchMethodException("component registry");
    }
}
