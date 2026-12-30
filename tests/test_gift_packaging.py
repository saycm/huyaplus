"""Keep the gift settings screen reachable in every local build."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ANDROID = "{http://schemas.android.com/apk/res/android}"

class GiftPackagingTests(unittest.TestCase):
    def test_select_all_control_is_wired_to_the_complete_catalog(self):
        page=ET.parse(ROOT / "tools/huya-module-src/res/layout/activity_gift_settings.xml")
        self.assertTrue(any(e.get(ANDROID+"id")=="@+id/gift_settings_select_all" for e in page.iter()),
                        "Gift page does not provide the select-all control")
        source=(ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/GiftSettingsActivity.java").read_text(encoding="utf8")
        self.assertIn("R.id.gift_settings_select_all",source)
        self.assertIn("GiftVisibility.selectAll(local, currentCatalog.keySet())",source)

    def test_gift_settings_is_declared_and_reachable_from_customize(self):
        module = ROOT / "tools/huya-module-src"
        activities = ET.parse(module / "AndroidManifest.xml").findall("application/activity")
        self.assertTrue(any(a.get(ANDROID + "name") == ".GiftSettingsActivity" for a in activities),
                        "Gift settings activity is missing from the installable app")
        gift = next(a for a in activities if a.get(ANDROID + "name") == ".GiftSettingsActivity")
        self.assertEqual(gift.get(ANDROID + "theme"), "@style/GlassDashboard",
                         "Gift switches need the module theme for readable labels and styled toggles")
        layout = ET.parse(module / "res/layout/activity_app_detail.xml")
        self.assertTrue(any(e.get(ANDROID + "id") == "@+id/action_gift_settings" for e in layout.iter()),
                        "Gift settings entry is missing from the customize page")
        app = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus"
        self.assertIn("GiftSettingsActivity.class", (app / "AppDetailActivity.java").read_text(encoding="utf8"))
        self.assertIn('registerFeature("gift_panel", true', (app / "PageFeatureInstaller.java").read_text(encoding="utf8"))

if __name__ == "__main__":
    unittest.main()
