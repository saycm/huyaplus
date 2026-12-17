package io.github.saycm.huyaplus;

import android.content.Context;
import android.util.Log;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import org.json.JSONException;
import org.json.JSONObject;

final class GiftCatalogDefaults {
    static Map<String, String> load(Context context) {
        Map<String, String> gifts = new LinkedHashMap<>();
        try (BufferedReader input = new BufferedReader(new InputStreamReader(
                context.getResources().openRawResource(R.raw.gift_catalog), StandardCharsets.UTF_8))) {
            StringBuilder text = new StringBuilder();
            String line;
            while ((line = input.readLine()) != null) text.append(line);
            JSONObject catalog = new JSONObject(text.toString());
            Iterator<String> ids = catalog.keys();
            while (ids.hasNext()) {
                String id = ids.next();
                if (GiftVisibility.giftId(id) > 0) gifts.put(id, catalog.getString(id));
            }
        } catch (IOException | JSONException failure) {
            Log.w("FuckAD", "Default gift catalog unavailable", failure);
        }
        return gifts;
    }

    private GiftCatalogDefaults() {}
}
