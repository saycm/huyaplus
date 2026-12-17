package io.github.saycm.huyaplus;

import android.view.View;

import java.util.Map;
import java.util.WeakHashMap;

final class ViewVisibility {
    private final Map<View, Integer> hiddenNavigationViews = new WeakHashMap<>();

    boolean setHidden(View view, boolean hidden) {
        if (hidden) {
            if (view.getVisibility() != View.GONE) {
                hiddenNavigationViews.put(view, view.getVisibility());
            }
            view.setVisibility(View.GONE);
            return true;
        }
        Integer original = hiddenNavigationViews.remove(view);
        if (original == null) return false;
        view.setVisibility(original);
        return true;
    }

    boolean isHidden(Object view) {
        return hiddenNavigationViews.containsKey(view);
    }
}
