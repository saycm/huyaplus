package io.github.saycm.huyaplus;

import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/** Serial publication work; no UI operations or task submissions run here. */
final class BackgroundWork {
    private static final ThreadPoolExecutor worker = new ThreadPoolExecutor(1, 1,
            5, TimeUnit.SECONDS, new LinkedBlockingQueue<>(), action -> {
                Thread thread = new Thread(action, "HuyaPlus-publication");
                thread.setDaemon(true);
                return thread;
            });
    static { worker.allowCoreThreadTimeOut(true); }

    static void execute(Runnable action) { worker.execute(action); }

    private BackgroundWork() {}
}
