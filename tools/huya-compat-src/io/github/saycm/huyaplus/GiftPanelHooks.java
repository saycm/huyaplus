package io.github.saycm.huyaplus;

import android.content.Context;
import android.content.BroadcastReceiver;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Build;
import android.os.Bundle;
import java.lang.reflect.Method;
import java.util.LinkedHashMap;
import java.util.Collections;
import java.util.List;
import java.util.Map;

final class GiftPanelHooks {
    private final HuyaCompatEntry owner;
    private final Map<String, String> published = new LinkedHashMap<>();
    private final Map<String, String> pending = new LinkedHashMap<>();
    private Context context;
    private boolean publishing;
    private long retryAfter;
    private long nextCatalogScan;
    private boolean scanning;
    private boolean syncRegistered;
    private Method aiFlag;
    private Method aiId;

    GiftPanelHooks(HuyaCompatEntry owner) { this.owner = owner; }

    void setContext(Context current) {
        context = current.getApplicationContext();
    }

    void install(ClassLoader loader) {
        new GiftHeaderHooks(owner).install(loader);
        try {
            Class<?> item = loader.loadClass("com.duowan.kiwi.props.api.bean.PropItem");
            Method id = item.getMethod("getItemId");
            Method name = item.getMethod("getItemName");
            try {
                aiFlag = item.getMethod("isAIProp");
                aiId = item.getMethod("getStrId");
            } catch (NoSuchMethodException ignored) { }
            Class<?> page = loader.loadClass("com.duowan.kiwi.props.impl.view.BaseSinglePage");
            Class<?> data = loader.loadClass("com.duowan.kiwi.props.api.bean.SinglePageData");
            Method items = page.getDeclaredMethod("getPropItems");
            Method setItems = data.getDeclaredMethod("setPropItems", List.class);
            owner.trackedHook(setItems).intercept(chain -> {
                Object result = chain.proceed();
                Object incoming = chain.getArg(0);
                if (incoming instanceof List) collect((List<?>) incoming, item, id, name);
                return result;
            });
            owner.trackedHook(items).intercept(chain -> {
                Object result = chain.proceed();
                if (!(result instanceof List)) return result;
                List<?> gifts = (List<?>) result;
                collect(gifts, item, id, name);
                scanCatalog(loader, item, id, name, false);
                try {
                    return GiftVisibility.filterCatalog(gifts, gift -> giftIdentity(gift, item, id), owner.preferences());
                } catch (RuntimeException failure) {
                    owner.logFailure(failure);
                    return result;
                }
            });
            if (context != null && !syncRegistered) {
                BroadcastReceiver receiver = new BroadcastReceiver() {
                    @Override public void onReceive(Context sender, Intent intent) {
                        if (GiftVisibility.SYNC.equals(intent.getAction())) scanCatalog(loader, item, id, name, true);
                    }
                };
                IntentFilter filter = new IntentFilter(GiftVisibility.SYNC);
                if (Build.VERSION.SDK_INT >= 33) context.registerReceiver(receiver, filter, Context.RECEIVER_EXPORTED);
                else context.registerReceiver(receiver, filter);
                syncRegistered = true;
            }
            installAiCatalog(loader, item, id, name);
            scanCatalog(loader, item, id, name, true);
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    private void installAiCatalog(ClassLoader loader, Class<?> item, Method id, Method name) {
        try {
            Class<?> converter = loader.loadClass("com.duowan.kiwi.props.impl.impl.AIPropsConverter");
            Method convert = converter.getDeclaredMethod("convertSingle",
                    loader.loadClass("com.duowan.HUYA.AIPropsBaseInfo"), int.class, int.class);
            owner.trackedHook(convert).intercept(chain -> {
                Object result = chain.proceed();
                if (item.isInstance(result)) collect(Collections.singletonList(result), item, id, name);
                return result;
            });
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    private synchronized void scanCatalog(ClassLoader loader, Class<?> item, Method id, Method name, boolean force) {
        if (context == null || scanning || (!force && System.nanoTime() < nextCatalogScan)) return;
        scanning = true;
        nextCatalogScan = System.nanoTime() + 15000000000L;
        new Thread(() -> {
            try {
                for (int attempt = 0; attempt < 8; attempt++) {
                    try {
                        List<?> gifts = GiftCatalog.read(loader);
                        collect(gifts, item, id, name);
                        if (!gifts.isEmpty()) return;
                    } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                        if (attempt == 7) owner.logFailure(failure);
                    }
                    if (attempt < 7) Thread.sleep(1500L);
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } finally {
                synchronized (GiftPanelHooks.this) { scanning = false; }
            }
        }, "HuyaPlus-gift-catalog-scan").start();
    }

    private String giftIdentity(Object gift, Class<?> item, Method id) {
        if (!item.isInstance(gift)) return null;
        try {
            if (aiFlag != null && aiId != null && Boolean.TRUE.equals(aiFlag.invoke(gift))) {
                String value = "ai/" + aiId.invoke(gift);
                return GiftVisibility.validId(value) ? value : null;
            }
            int number = ((Number) id.invoke(gift)).intValue();
            return number > 0 ? Integer.toString(number) : null;
        } catch (ReflectiveOperationException | RuntimeException failure) { return null; }
    }

    private void collect(List<?> gifts, Class<?> item, Method id, Method name) {
        synchronized (this) {
            for (Object gift : gifts) {
                String key = giftIdentity(gift, item, id);
                if (key == null) continue;
                try {
                    Object raw = name.invoke(gift);
                    if (!(raw instanceof String)) continue;
                    String title = ((String) raw).trim();
                    if (title.isEmpty() || title.length() > GiftVisibility.MAX_NAME_LENGTH) continue;
                    if (!title.equals(published.get(key)) || pending.containsKey(key)) pending.put(key, title);
                } catch (ReflectiveOperationException | RuntimeException ignored) { }
            }
            startPublication();
        }
    }

    private void startPublication() {
        if (context == null || publishing || pending.isEmpty() || System.nanoTime() < retryAfter) return;
        publishing = true;
        new Thread(this::publish, "HuyaPlus-gift-catalog").start();
    }

    private void publish() {
        boolean failed = false;
        try {
            while (true) {
                Bundle batch = new Bundle();
                synchronized (this) {
                    if (pending.isEmpty()) return;
                    for (Map.Entry<String, String> entry : pending.entrySet()) {
                        batch.putString(entry.getKey(), entry.getValue());
                        if (batch.size() == GiftVisibility.BATCH_SIZE) break;
                    }
                }
                Bundle reply = context.getContentResolver().call(TaskLogProvider.URI, GiftVisibility.REGISTER, null, batch);
                if (reply == null) throw new IllegalStateException("Gift catalog was not acknowledged");
                synchronized (this) {
                    for (String key : batch.keySet()) {
                        String title = batch.getString(key);
                        published.put(key, title);
                        if (title.equals(pending.get(key))) pending.remove(key);
                    }
                }
            }
        } catch (RuntimeException failure) {
            failed = true;
            owner.logFailure(failure);
        } finally {
            synchronized (this) {
                publishing = false;
                if (failed) retryAfter = System.nanoTime() + 15000000000L;
                else startPublication();
            }
        }
    }
}
