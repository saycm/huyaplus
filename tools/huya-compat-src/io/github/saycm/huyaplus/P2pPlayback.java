package io.github.saycm.huyaplus;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Constructor;
import java.util.concurrent.atomic.AtomicBoolean;

final class P2pPlayback {
    static boolean refresh(Object owner) throws ReflectiveOperationException {
        if (owner == null || (Boolean) method(owner, "isVideoPause").invoke(owner)
                || (Boolean) method(owner, "isVideoStop").invoke(owner)
                || !active(field(owner, "mVideoPlayer"))
                || active(field(owner, "mFlacVideoPlayer"))) return false;
        Object config = field(owner, "mLivePlayerConfig");
        if (config == null) return false;
        Method getter = method(owner, "getLivePlayerConfig");
        Class<?> type = getter.getDeclaringClass();
        // Resolve both operations before stopping. Run in one owner-queue turn so a later
        // room change or pause cannot be overtaken by a second layer of posted operations.
        Runnable stop = operation(owner, type, "j", boolean.class, false);
        Runnable start = operation(owner, type, "h", getter.getReturnType(), config);
        stop.run();
        start.run();
        return true;
    }

    private static Runnable operation(Object owner, Class<?> type, String name,
                                      Class<?> parameter, Object value) throws ReflectiveOperationException {
        Constructor<?> constructor = type.getClassLoader().loadClass(type.getName() + "$" + name)
                .getDeclaredConstructor(type, parameter);
        constructor.setAccessible(true);
        return (Runnable) constructor.newInstance(owner, value);
    }

    private static boolean active(Object player) throws ReflectiveOperationException {
        return player != null && ((AtomicBoolean) field(player, "mIsStart")).get()
                && !((AtomicBoolean) field(player, "mIsRelease")).get();
    }

    static Object field(Object object, String name) throws ReflectiveOperationException {
        for (Class<?> type = object.getClass(); type != null; type = type.getSuperclass()) {
            try {
                Field field = type.getDeclaredField(name);
                field.setAccessible(true);
                return field.get(object);
            } catch (NoSuchFieldException absent) { }
        }
        throw new NoSuchFieldException(name);
    }

    static Method method(Object object, String name, Class<?>... args) throws NoSuchMethodException {
        for (Class<?> type = object.getClass(); type != null; type = type.getSuperclass()) {
            try {
                Method method = type.getDeclaredMethod(name, args);
                method.setAccessible(true);
                return method;
            } catch (NoSuchMethodException absent) { }
        }
        throw new NoSuchMethodException(name);
    }
}
