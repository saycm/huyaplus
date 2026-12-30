"""Keep the Huya update switch wired into the installed module."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"tools/huya-compat-src/io/github/saycm/huyaplus"
class AppUpdateWiringTests(unittest.TestCase):
    def test_update_block_has_its_own_module_and_persistent_switch(self):
        self.assertTrue((APP/"AppUpdateHooks.java").is_file(),"Independent Huya update module is missing")
        source=(APP/"AppDetailActivity.java").read_text(encoding="utf8")
        self.assertIn("bindSwitch(R.id.switch_block_updates_value, GlassSettings.KEY_BLOCK_UPDATES)",source)
        self.assertIn("syncSwitch(R.id.switch_block_updates_value, GlassSettings.KEY_BLOCK_UPDATES)",source)
        self.assertIn('registerFeature("app_updates", true',(APP/"PageFeatureInstaller.java").read_text(encoding="utf8"))
        layout=ET.parse(ROOT/"tools/huya-module-src/res/layout/activity_app_detail.xml")
        aid="{http://schemas.android.com/apk/res/android}id"
        self.assertTrue(any(n.get(aid)=="@+id/switch_block_updates_value" for n in layout.iter()))
