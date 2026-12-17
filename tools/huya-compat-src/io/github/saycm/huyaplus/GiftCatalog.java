package io.github.saycm.huyaplus;

import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

final class GiftCatalog {
    static List<?> read(ClassLoader loader) throws ReflectiveOperationException {
        Class<?> componentType = loader.loadClass("com.duowan.kiwi.props.api.component.IPropsComponent");
        Class<?> moduleType = loader.loadClass("com.duowan.kiwi.props.api.component.IPropsModule");
        Class<?> tabType = loader.loadClass("com.duowan.kiwi.props.api.bean.PropTab");
        Object component = HuyaComponents.get(loader, componentType);
        Object module = componentType.getMethod("getPropsModule").invoke(component);
        Object tabs = moduleType.getMethod("getPropTabs").invoke(module);
        List<Object> gifts = new ArrayList<>();
        Object backpack = moduleType.getMethod("getPackagePropsList").invoke(module);
        if (backpack instanceof List) gifts.addAll((List<?>) backpack);
        if (!(tabs instanceof List)) return gifts;
        Method items = moduleType.getMethod("getTabPropsList", tabType, boolean.class);
        for (Object tab : (List<?>) tabs) {
            if (!tabType.isInstance(tab)) continue;
            Object incoming = items.invoke(module, tab, false);
            if (incoming instanceof List) gifts.addAll((List<?>) incoming);
        }
        return gifts;
    }

    private GiftCatalog() {}
}
