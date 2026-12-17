package io.github.saycm.huyaplus;

import java.lang.reflect.Method;

/** Page events are consumed only by the task-owned private display. */
final class FreeGiftClickAutomation {
    void onPage(Object view, String url, Method evaluate) {
        FreeGiftBackgroundTask.offerPage(view, url, evaluate);
    }
}
