package io.github.saycm.huyaplus;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

/** Locates the obfuscated WUP transport classes by stable framework signatures. */
final class HuyaWupTypes {
    private static final String UNI_PACKET_FUNCTION =
            "com.duowan.ark.http.v2.wup.UniPacketFunction";
    private static final String UNI_PACKET_FUNCTION_DESCRIPTOR =
            "Lcom/duowan/ark/http/v2/wup/UniPacketFunction;";
    private static final String[] FACTORY_NAMES = {
            "ryxq.n25", "ryxq.g05", "ryxq.d05", "ryxq.ev6", "ryxq.c15"
    };
    private static final String[] RESPONSE_NAMES = {
            "ryxq.n16", "ryxq.bz5", "ryxq.yy5", "ryxq.jd8"
    };
    private static final String[] ERROR_NAMES = {
            "ryxq.n16", "ryxq.bq4", "ryxq.xp4", "ryxq.oe6"
    };

    private static final class Delivery {
        final Method response;
        final Method error;

        Delivery(Method response, Method error) {
            this.response = response;
            this.error = error;
        }
    }

    private static String[] codePaths = new String[0];
    private static final long FACTORY_RETRY_NANOS = 30_000_000_000L;
    private static ClassLoader cachedFactoryLoader;
    private static ClassLoader cachedDeliveryLoader;
    private static ClassLoader failedFactoryLoader;
    private static long factoryRetryAfter;
    private static Method cachedFactory;
    private static Delivery cachedDelivery;

    private HuyaWupTypes() {}

    static synchronized void configure(String... paths) {
        Set<String> unique = new LinkedHashSet<>();
        for (String path : paths) {
            if (path != null && !path.isEmpty()) unique.add(path);
        }
        String[] next = unique.toArray(new String[0]);
        if (Arrays.equals(codePaths, next)) return;
        codePaths = next;
        cachedFactoryLoader = null;
        cachedDeliveryLoader = null;
        cachedFactory = null;
        cachedDelivery = null;
        failedFactoryLoader = null;
    }

    static synchronized Method requestFactory(ClassLoader loader) throws ReflectiveOperationException {
        if (cachedFactory != null && cachedFactoryLoader == loader) return cachedFactory;
        if (failedFactoryLoader == loader && System.nanoTime() - factoryRetryAfter < 0)
            throw new NoSuchMethodException("WUP request factory");
        Class<?> packet = loader.loadClass("com.duowan.jce.wup.UniPacket");
        Class<?> callback = loader.loadClass(
                "com.huya.kiwi.crossplatform.common.wup.HybridJceCallback");
        for (String name : FACTORY_NAMES) {
            Method method = factoryMethod(loader, name, packet, callback);
            if (method != null) return remember(loader, method);
        }
        Method method = dexFactory(loader, packet, callback);
        if (method != null) return remember(loader, method);
        failedFactoryLoader = loader;
        factoryRetryAfter = System.nanoTime() + FACTORY_RETRY_NANOS;
        throw new NoSuchMethodException("WUP request factory");
    }

    static synchronized Method responseDelivery(ClassLoader loader) throws ReflectiveOperationException {
        return delivery(loader).response;
    }

    static synchronized Method errorDelivery(ClassLoader loader) throws ReflectiveOperationException {
        return delivery(loader).error;
    }

    private static Method remember(ClassLoader loader, Method method) {
        cachedFactoryLoader = loader;
        cachedFactory = method;
        failedFactoryLoader = null;
        return method;
    }

    private static Delivery delivery(ClassLoader loader) throws ReflectiveOperationException {
        if (cachedDelivery != null && cachedDeliveryLoader == loader) return cachedDelivery;
        Class<?> errorType = loader.loadClass("com.huya.mtp.data.exception.DataException");
        try {
            Class<?> type = loader.loadClass(UNI_PACKET_FUNCTION);
            while (type != null && type != Object.class) {
                Method response = declared(type, "doDeliverResponse", Object.class, boolean.class);
                Method error = declared(type, "doDeliverError", errorType, boolean.class);
                if (response != null && error != null) {
                    cachedDeliveryLoader = loader;
                    cachedDelivery = new Delivery(response, error);
                    return cachedDelivery;
                }
                type = type.getSuperclass();
            }
        } catch (ReflectiveOperationException ignored) {
        }
        Class<?> jce = loader.loadClass("com.duowan.taf.jce.JceStruct");
        Method response = null;
        Method error = null;
        for (String name : RESPONSE_NAMES) {
            response = declared(loader, name, "onResponse", jce, boolean.class);
            if (response != null) break;
        }
        for (String name : ERROR_NAMES) {
            error = declared(loader, name, "onError", errorType, boolean.class);
            if (error != null) break;
        }
        if (response == null || error == null) throw new NoSuchMethodException("WUP callbacks");
        cachedDeliveryLoader = loader;
        cachedDelivery = new Delivery(response, error);
        return cachedDelivery;
    }

    private static Method factoryMethod(ClassLoader loader, String name, Class<?> packet,
                                        Class<?> callback) {
        try {
            Class<?> type = loader.loadClass(name);
            Method method = type.getMethod("a", packet, int.class, int.class, Number.class, callback);
            if (!Modifier.isStatic(method.getModifiers())) return null;
            if (method.getReturnType() != type) return null;
            return method;
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            return null;
        }
    }

    private static Method declared(ClassLoader loader, String name, String method,
                                   Class<?>... parameters) {
        try {
            return declared(loader.loadClass(name), method, parameters);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError ignored) {
            return null;
        }
    }

    private static Method declared(Class<?> type, String name, Class<?>... parameters) {
        try {
            Method method = type.getDeclaredMethod(name, parameters);
            return Modifier.isAbstract(method.getModifiers()) ? null : method;
        } catch (NoSuchMethodException ignored) {
            return null;
        }
    }

    private static Method dexFactory(ClassLoader loader, Class<?> packet, Class<?> callback) {
        for (String path : codePaths) {
            File file = new File(path);
            if (!file.isFile()) continue;
            if (path.endsWith(".dex")) {
                try (DexReader data = new DexReader(file.length(), () -> new FileInputStream(file))) {
                    Method method = dexFactoryMethod(loader, data, packet, callback);
                    if (method != null) return method;
                } catch (IOException | RuntimeException ignored) {
                }
                continue;
            }
            try (ZipFile zip = new ZipFile(file)) {
                java.util.Enumeration<? extends ZipEntry> entries = zip.entries();
                while (entries.hasMoreElements()) {
                    ZipEntry entry = entries.nextElement();
                    if (!entry.getName().matches("classes\\d*\\.dex")) continue;
                    try (DexReader data = new DexReader(entry.getSize(), () -> zip.getInputStream(entry))) {
                        Method method = dexFactoryMethod(loader, data, packet, callback);
                        if (method != null) return method;
                    } catch (IOException | RuntimeException ignored) {
                    }
                }
            } catch (IOException | RuntimeException ignored) {
            }
        }
        return null;
    }

    private static Method dexFactoryMethod(ClassLoader loader, DexReader data,
                                          Class<?> packet, Class<?> callback) throws IOException {
        for (String name : data.subclasses(UNI_PACKET_FUNCTION_DESCRIPTOR)) {
            if (UNI_PACKET_FUNCTION.equals(name)) continue;
            Method method = factoryMethod(loader, name, packet, callback);
            if (method != null) return method;
        }
        return null;
    }

    private interface DexSource {
        InputStream open() throws IOException;
    }

    private static final class DexReader implements AutoCloseable {
        private final long size;
        private final DexSource source;
        private InputStream input;
        private long position;
        private int stringCount, stringOffset, typeCount, typeOffset;

        DexReader(long size, DexSource source) {
            this.size = size;
            this.source = source;
        }

        List<String> subclasses(String descriptor) throws IOException {
            List<String> names = new ArrayList<>();
            if (size < 112 || readInt(0) != 0x0a786564) return names;
            stringCount = readInt(56);
            stringOffset = readInt(60);
            typeCount = readInt(64);
            typeOffset = readInt(68);
            int classCount = readInt(96), classOffset = readInt(100);
            checkTable(stringOffset, stringCount, 4);
            checkTable(typeOffset, typeCount, 4);
            checkTable(classOffset, classCount, 32);
            int lower = 0, upper = typeCount - 1, parent = -1;
            while (lower <= upper) {
                int middle = lower + (upper - lower) / 2;
                int order = typeName(middle).compareTo(descriptor);
                if (order == 0) { parent = middle; break; }
                if (order < 0) lower = middle + 1;
                else upper = middle - 1;
            }
            if (parent < 0) return names;
            List<Integer> children = new ArrayList<>();
            for (int index = 0; index < classCount; index++) {
                long offset = classOffset + (long) index * 32;
                int child = readInt(offset);
                if (readInt(offset + 8) == parent) children.add(child);
            }
            for (int child : children) {
                String name = typeName(child);
                if (name.length() > 2 && name.charAt(0) == 'L' && name.endsWith(";"))
                    names.add(name.substring(1, name.length() - 1).replace('/', '.'));
            }
            return names;
        }

        private void checkTable(int offset, int count, int width) throws IOException {
            if (offset < 0 || count < 0 || offset + (long) count * width > size)
                throw new IOException("Invalid DEX table");
        }

        private String typeName(int index) throws IOException {
            if (index < 0 || index >= typeCount) throw new IOException("Invalid DEX type");
            int stringIndex = readInt(typeOffset + (long) index * 4);
            if (stringIndex < 0 || stringIndex >= stringCount) throw new IOException("Invalid DEX string");
            int offset = readInt(stringOffset + (long) stringIndex * 4);
            seek(offset);
            for (int count = 0; (readByte() & 0x80) != 0; count++) {
                if (count == 4) throw new IOException("Invalid DEX string length");
            }
            ByteArrayOutputStream text = new ByteArrayOutputStream();
            for (int count = 0; count < 65536; count++) {
                int value = readByte();
                if (value == 0) return new String(text.toByteArray(), StandardCharsets.UTF_8);
                text.write(value);
            }
            throw new IOException("DEX descriptor too long");
        }

        private void seek(long offset) throws IOException {
            if (offset < 0 || offset >= size) throw new EOFException("DEX offset out of range");
            if (input == null || offset < position) {
                close();
                input = new BufferedInputStream(source.open());
                position = 0;
            }
            while (position < offset) {
                long skipped = input.skip(offset - position);
                if (skipped == 0) readByte();
                else position += skipped;
            }
        }

        private int readByte() throws IOException {
            if (position >= size) throw new EOFException("Truncated DEX");
            int value = input.read();
            if (value < 0) throw new EOFException("Truncated DEX");
            position++;
            return value;
        }

        private int readInt(long offset) throws IOException {
            seek(offset);
            return readByte() | readByte() << 8 | readByte() << 16 | readByte() << 24;
        }

        @Override public void close() throws IOException {
            if (input != null) input.close();
            input = null;
        }
    }
}
