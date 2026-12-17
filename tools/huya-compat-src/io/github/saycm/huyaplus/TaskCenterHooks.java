package io.github.saycm.huyaplus;

import android.webkit.ValueCallback;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.WeakHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

import io.github.libxposed.api.XposedModule;

import static io.github.libxposed.api.XposedModule.PRIORITY_HIGHEST;

final class TaskCenterHooks {
    private static final String AWARD_MANAGER_CLASS =
            "com.duowan.biz.videoad.impl.HyLotteryAdAwardManager";
    private static final String TASK_CENTER_URL =
            "https://hd.huya.com/h5/welfare_center/index.html";
    private static final String TASK_CENTER_AD_SCRIPT =
            "(function(){"
            + "if(location.origin+location.pathname!=='" + TASK_CENTER_URL + "'||!document.head)return;"
            + "var existing=document.getElementById('huyaplus-task-center-ad-style');"
            + "if(existing){"
            + "var retry=existing.huyaplusInstallPopupFilter;"
            + "return retry?retry():false;"
            + "}"
            + "var style=document.createElement('style');"
            + "style.id='huyaplus-task-center-ad-style';"
            + "style.textContent='.sign-popup .sign-popup-wrap-srcoll > .suggest,"
            + ".sign-popup .sign-popup-wrap-srcoll > .suggest-static,"
            + ".app-intermodal-task.huyaplus-hide-download-zone,.intermodal-tab.huyaplus-hide-download-tab,"
            + ".app-intermodal-task.huyaplus-switch-download-tab > .intermodal-content{display:none!important}';"
            + "document.head.appendChild(style);"
            + "function hideDownloadZone(){"
            + "document.querySelectorAll('section.app-intermodal-task').forEach(function(section){"
            + "var downloadActive=false,firstOther=null,hidden=0;"
            + "section.querySelectorAll('.intermodal-tabs > .intermodal-tab').forEach(function(tab){"
            + "var icon=tab.querySelector('img.tab-icon');"
            + "var name=tab.textContent.trim()||(icon&&icon.alt.trim());"
            + "var download=name==='下载专区'||name==='下载试玩';"
            + "tab.classList.toggle('huyaplus-hide-download-tab',download);"
            + "if(download){hidden++;if(tab.getAttribute('aria-selected')==='true')downloadActive=true;}"
            + "else if(!firstOther)firstOther=tab;"
            + "});"
            + "section.classList.toggle('huyaplus-hide-download-zone',hidden>0&&!firstOther);"
            + "var waiting=section.classList.contains('huyaplus-switch-download-tab');"
            + "section.classList.toggle('huyaplus-switch-download-tab',downloadActive&&!!firstOther);"
            + "if(downloadActive&&firstOther&&!waiting){"
            + "firstOther.click();"
            + "if(firstOther.getAttribute('aria-selected')==='true')"
            + "section.classList.toggle('huyaplus-switch-download-tab',false);"
            + "}"
            + "});"
            + "}"
            + "var dismissVisiblePromotion;"
            + "new MutationObserver(function(){"
            + "hideDownloadZone();if(dismissVisiblePromotion)dismissVisiblePromotion();"
            + "}).observe(document.documentElement,"
            + "{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['aria-selected','alt']});"
            + "hideDownloadZone();"
            // Wait for the popup queue and the last deferred task-center bundle to register.
            + "var chunks=window.rspackChunkwelfare_center=window.rspackChunkwelfare_center||[];"
            + "chunks.push([['huyaplus-task-center-ads'],{},function(require){"
            + "function installPopupFilter(){"
            + "if(style.hasAttribute('data-popup-filter'))return true;"
            + "if(!require.m[75015])return false;"
            + "var queue;"
            + "try{queue=require(75015).A;}catch(error){return false;}"
            + "if(!queue||typeof queue.enqueue!=='function')return false;"
            + "function fromTaskCenter(task){"
            + "return task&&task.source==='gold-coin'&&task.latestKey==='gold-coin:index';"
            + "}"
            + "function isPromotion(task,payload){return fromTaskCenter(task)&&payload&&payload.iWindowType===4;}"
            + "var enqueue=queue.enqueue;"
            + "queue.enqueue=function(task){"
            + "if(task&&isPromotion(task,task.payload))return;"
            + "return enqueue.apply(this,arguments);"
            + "};"
            + "if(typeof queue.runPresent==='function'&&typeof queue.complete==='function'){"
            + "var present=queue.runPresent;"
            + "queue.runPresent=function(runtime){"
            + "if(runtime&&isPromotion(runtime.meta,runtime.payload)){queue.complete(runtime.meta.id);return;}"
            + "return present.apply(this,arguments);"
            + "};"
            + "}"
            // A promotion already active in the queue can finish loading its modal after installation.
            + "try{"
            + "var modal=require.m[90486]&&require(90486).Ay;"
            + "if(modal&&typeof modal.show==='function'){"
            + "function promotionComponent(){"
            + "try{return require.m[16205]&&require(16205).default;}catch(error){return null;}"
            + "}"
            + "var show=modal.show;"
            + "modal.show=function(component,options){"
            + "if(queue.state&&options&&isPromotion(queue.state.currentTask,options.dataSource)"
            + "&&component===promotionComponent()"
            + "&&typeof options.onAfterClose==='function'){options.onAfterClose();return Promise.resolve();}"
            + "return show.apply(this,arguments);"
            + "};"
            + "if(typeof modal.hide==='function'){"
            + "var dismissed;"
            + "dismissVisiblePromotion=function(){"
            + "var task=queue.state&&queue.state.currentTask;"
            + "if(!fromTaskCenter(task)||task.id===dismissed||!document.querySelector('.layer-general-wrap'))return;"
            + "var component=promotionComponent();"
            + "if(component){try{modal.hide(component);dismissed=task.id;}catch(error){}}"
            + "};"
            + "dismissVisiblePromotion();"
            + "}"
            + "}"
            + "}catch(error){}"
            + "style.setAttribute('data-popup-filter','ready');"
            + "return true;"
            + "}"
            + "style.huyaplusInstallPopupFilter=installPopupFilter;"
            + "require.O(undefined,['6097','4418'],function(){installPopupFilter();});"
            + "}]);"
            + "return style.hasAttribute('data-popup-filter');"
            + "})()";

    private final HuyaCompatEntry owner;
    private final FreeGiftClickAutomation freeGiftClicks;
    private final Map<Object, String> webViewUrls =
            Collections.synchronizedMap(new WeakHashMap<>());

    TaskCenterHooks(HuyaCompatEntry owner) {
        this.owner = owner;
        freeGiftClicks = new FreeGiftClickAutomation();
    }

    void hookTaskCenterPromotions(ClassLoader loader) {
        try {
            Class<?> webView = loader.loadClass("com.duowan.kiwi.crossplatform.base.webview.KiwiWebView");
            Method onPageFinished = webView.getDeclaredMethod("onPageFinished", String.class);
            Method evaluateJavascript = webView.getMethod(
                    "evaluateJavascript", String.class, ValueCallback.class);
            ValueCallback<String> applied = value -> {
                if ("true".equals(value)) owner.logInfo("task center promotion filter ready");
            };
            XposedModule.Hooker applyFilter = chain -> {
                Object result = chain.proceed();
                String url = (String) chain.getArg(0);
                if (url != null) {
                    webViewUrls.put(chain.getThisObject(), url);
                    freeGiftClicks.onPage(chain.getThisObject(), url, evaluateJavascript);
                }
                if (webView.isInstance(chain.getThisObject())
                        && url != null && TASK_CENTER_URL.equals(url.split("[?#]", 2)[0])
                        && owner.isEnabled(GlassSettings.KEY_ADS)) {
                    try {
                        evaluateJavascript.invoke(chain.getThisObject(), TASK_CENTER_AD_SCRIPT, applied);
                    } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
                        owner.logFailure(failure);
                    }
                }
                return result;
            };
            owner.trackedHook(onPageFinished).intercept(applyFilter);
            Method onPageCommitVisible = loader.loadClass("com.huya.hybrid.webview.HYWebView")
                    .getDeclaredMethod("onPageCommitVisible", String.class);
            owner.trackedHook(onPageCommitVisible).intercept(applyFilter);
            try {
                Method sharedFinished = onPageCommitVisible.getDeclaringClass()
                        .getDeclaredMethod("onPageFinished", String.class);
                owner.trackedHook(sharedFinished).intercept(chain -> {
                    Object result = chain.proceed();
                    freeGiftClicks.onPage(chain.getThisObject(), (String) chain.getArg(0), evaluateJavascript);
                    return result;
                });
            } catch (NoSuchMethodException unavailable) {
                // Older hosts use the KiwiWebView lifecycle above.
            }
        } catch (ReflectiveOperationException | RuntimeException | LinkageError failure) {
            owner.logFailure(failure);
        }
    }

    void hookTaskCenterRewards(ClassLoader classLoader) {
        try {
            Class<?> type = classLoader.loadClass("com.huya.kiwi.hyweb.modules.HYWebAd");
            Method click = owner.findMethod(type, "realClick", 6);
            if (click == null) return;
            Method getWebView = type.getMethod("getWebView");
            Class<?> react = classLoader.loadClass("com.huya.hybrid.react.utils.ReactHelper");
            Method parseBoolean = react.getMethod(
                    "webSafelyParseBoolean", Object.class, String.class, boolean.class);
            Method parseInt = react.getMethod(
                    "webSafelyParseInt", Object.class, String.class, int.class);
            Class<?> gsonType = classLoader.loadClass("com.google.gson.Gson");
            Object gson = gsonType.getConstructor().newInstance();
            Method toJson = gsonType.getMethod("toJson", Object.class);
            Class<?> managerType;
            try {
                managerType = classLoader.loadClass(
                        "com.duowan.biz.adreward.impl.HyLotteryAdAwardManager");
            } catch (ClassNotFoundException moved) {
                managerType = classLoader.loadClass(AWARD_MANAGER_CLASS);
            }
            Object companion = managerType.getField("Companion").get(null);
            Object manager = companion.getClass().getMethod("getInstance").invoke(companion);
            Class<?> listenerType = classLoader.loadClass(
                    "com.duowan.kiwi.ad.api.IHyLotteryAdHelper$HyRewardAdListener");
            Method award = managerType.getMethod("onAwardCommonRewardAdTask", String.class,
                    Map.class, int.class, String.class, String.class, listenerType);
            Constructor<?> event = classLoader.loadClass(
                    "com.duowan.kiwi.crossplatform.base.webview.event.WebNativeEventEntity")
                    .getConstructor(String.class, Object.class);
            Method send = classLoader.loadClass("com.duowan.ark.ArkUtils")
                    .getMethod("send", Object.class);
            Set<String> pending = Collections.synchronizedSet(new HashSet<>());

            // realClick runs only after Huya accepts the original server click check.
            owner.trackedHook(click).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                Object params = chain.getArg(0);
                String taskId = RewardHooks.readAdId(params, "adTaskId");
                String uniqId = RewardHooks.readAdId(params, "adTaskUniqId");
                int duration;
                String extras;
                try {
                    Object webView = getWebView.invoke(chain.getThisObject());
                    String url = webViewUrls.get(webView);
                    if (url == null && webView != null) {
                        try {
                            url = (String) webView.getClass().getMethod("getUrl").invoke(webView);
                        } catch (Throwable ignored) {
                            // WebView.getUrl() must run on the main thread. The cached URL
                            // above is the normal path; this fallback keeps older hosts working.
                        }
                    }
                    duration = (Integer) parseInt.invoke(null, params, "adTaskDuration", 0);
                    owner.logInfo("task-center ad click url=" + url + " task=" + taskId
                            + " uniq=" + uniqId + " duration=" + duration
                            + " native=" + parseInt.invoke(null, params, "adTaskCalcUseNative", 0)
                            + " click=" + parseInt.invoke(null, params, "adTaskRewardClickCheck", 0)
                            + " req=" + parseInt.invoke(null, params, "adTaskRewardReqType", 0)
                            + " notify=" + parseInt.invoke(null, params, "adTaskRewardedNotify", 0));
                    if (!owner.isEnabled(GlassSettings.KEY_REWARDS)
                            || url == null || !TASK_CENTER_URL.equals(url.split("[?#]", 2)[0])
                            || !Boolean.TRUE.equals(parseBoolean.invoke(
                                    null, params, "adTaskCalcUseNative", false))
                            || (Integer) parseInt.invoke(null, params, "adTaskRewardClickCheck", 0) != 1
                            || (Integer) parseInt.invoke(null, params, "adTaskRewardReqType", 0) != 2
                            || (Integer) parseInt.invoke(null, params, "adTaskRewardedNotify", 0) != 2
                            || taskId == null || taskId.isEmpty()
                            || uniqId == null || uniqId.isEmpty() || duration <= 0) {
                        return chain.proceed();
                    }
                    extras = (String) toJson.invoke(gson, chain.getArg(3));
                } catch (Throwable failure) {
                    owner.logFailure(failure);
                    return chain.proceed();
                }
                RewardHooks.callSuccess(chain.getArg(5));
                if (!pending.add(taskId)) return null;
                AtomicBoolean done = new AtomicBoolean();
                try {
                    Object listener = Proxy.newProxyInstance(classLoader,
                            new Class<?>[]{listenerType}, (proxy, method, args) -> {
                        switch (method.getName()) {
                            case "equals": return proxy == args[0];
                            case "hashCode": return System.identityHashCode(proxy);
                            case "toString": return "HuyaPlusTaskRewardListener";
                            case "onError":
                                if (done.compareAndSet(false, true)) {
                                    pending.remove(taskId);
                                    owner.logInfo("task-center reward request failed");
                                }
                                return null;
                            case "onRewarded":
                                if (!done.compareAndSet(false, true)) return null;
                                if (!Boolean.TRUE.equals(args[0])) {
                                    pending.remove(taskId);
                                    owner.logInfo("task-center reward rejected");
                                    return null;
                                }
                                // The receipt is the second argument; the third is only toast text.
                                HuyaCompatEntry.getMainHandler().post(() -> {
                                    try {
                                        Map<String, Object> data = new HashMap<>();
                                        data.put("duration", duration);
                                        data.put("uniqId", uniqId);
                                        data.put("ext", toJson.invoke(gson, args[1]));
                                        send.invoke(null, event.newInstance("HYAdTaskDurationExceed", data));
                                        Map<String, Object> end = new HashMap<>();
                                        end.put("duration", duration);
                                        end.put("uniqId", uniqId);
                                        send.invoke(null, event.newInstance("HYAdTaskEnd", end));
                                        owner.logInfo("task-center reward confirmed by server");
                                    } catch (Throwable failure) {
                                        owner.logFailure(failure);
                                    } finally {
                                        pending.remove(taskId);
                                    }
                                });
                                return null;
                            default: return null;
                        }
                    });
                    award.invoke(manager, taskId, null, duration, extras, chain.getArg(4), listener);
                    owner.logInfo("submitted task-center timed reward");
                } catch (Throwable failure) {
                    done.set(true);
                    pending.remove(taskId);
                    owner.logFailure(failure);
                }
                return null;
            });
            owner.logInfo("hooked task-center timed rewards after click validation");
            Method clickAd = owner.findMethod(type, "clickAd", 2);
            if (clickAd != null) {
                owner.trackedHook(clickAd).setPriority(PRIORITY_HIGHEST).intercept(chain -> {
                    Object params = chain.getArg(0);
                    owner.logInfo("HYWebAd.clickAd task=" + RewardHooks.readAdId(params, "adTaskId")
                            + " uniq=" + RewardHooks.readAdId(params, "adTaskUniqId")
                            + " duration=" + parseInt.invoke(null, params, "adTaskDuration", 0)
                            + " click=" + parseInt.invoke(null, params, "adTaskRewardClickCheck", 0)
                            + " req=" + parseInt.invoke(null, params, "adTaskRewardReqType", 0)
                            + " notify=" + parseInt.invoke(null, params, "adTaskRewardedNotify", 0));
                    return chain.proceed();
                });
                owner.logInfo("hooked HYWebAd.clickAd/2");
            }
        } catch (Throwable failure) {
            owner.logFailure(failure);
        }
    }
}
