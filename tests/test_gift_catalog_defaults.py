"""Keep gift switches available before the host has opened its gift panel."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class GiftCatalogDefaultsTests(unittest.TestCase):
    def test_real_gift_catalog_includes_independent_ids_and_common_gifts(self):
        pairs = json.loads((ROOT / "tools/huya-module-src/res/raw/gift_catalog.json").read_text(encoding="utf-8"),
                           object_pairs_hook=list)
        self.assertEqual(len(pairs), len(dict(pairs)), "duplicate gift IDs overwrite independent switches")
        gifts = dict(pairs)
        self.assertGreaterEqual(len(gifts), 111)
        self.assertEqual(gifts["20389"], "情书")
        self.assertTrue({"情书", "守护磁铁", "星星碎片", "小紫本"}.issubset(set(gifts.values())))
        for gift_id, name in gifts.items():
            self.assertGreater(int(gift_id), 0)
            self.assertEqual(str(int(gift_id)), gift_id)
            self.assertIsInstance(name, str)
            self.assertTrue(name.strip())
