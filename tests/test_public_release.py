"""The public APK omits private experiments and retains shared media support."""
from pathlib import Path
import importlib.util
import struct
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('release_verifier', ROOT / 'tests/verify_release_package.py')
verifier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verifier)
SHARED = ('RootGameSession', 'TrustedGameService', 'TrustedGameHelper', 'NativeVideoRoute',
          'NativeFreeGiftRoute', 'VideoCoinAutomation', 'FreeGiftBackgroundTask')


def dex_fixture(classes):
    names = [('Lio/github/saycm/huyaplus/' + name + ';').encode() for name in classes]
    strings = 112
    types = strings + len(names) * 4
    definitions = types + len(names) * 4
    data = bytearray(definitions + len(names) * 32)
    data[:8] = b'dex\n035\0'
    struct.pack_into('<II', data, 56, len(names), strings)
    struct.pack_into('<II', data, 64, len(names), types)
    struct.pack_into('<II', data, 96, len(names), definitions)
    for index, name in enumerate(names):
        struct.pack_into('<I', data, strings + index * 4, len(data))
        struct.pack_into('<I', data, types + index * 4, index)
        struct.pack_into('<I', data, definitions + index * 32, index)
        data.extend(bytes([len(name)]) + name + b'\0')
    return bytes(data)


class PublicReleaseTests(unittest.TestCase):
    def test_public_source_has_no_experiment_implementation(self):
        package = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'
        for name in ('BackgroundGameDisplay', 'GameTaskCatalog', 'GameTaskRunner', 'NativeGameRoute'):
            self.assertFalse((package / (name + '.java')).exists(), name)
        for name in SHARED:
            self.assertTrue((package / (name + '.java')).is_file(), name)
        source = '\n'.join(p.read_text(encoding='utf8') for p in package.glob('*.java'))
        for value in ('hookPlatformVipState', 'hookPlatformVipMineBadge', 'showVipEntryDialog',
                      'vip_entry_unlocked', 'vip_local_state', 'getMiniGameTaskList'):
            self.assertNotIn(value, source)

    def test_verifier_accepts_shared_media_and_rejects_each_excluded_payload(self):
        self.assertEqual(verifier.verify_public_payload(dex_fixture(SHARED)), len(SHARED))
        for name in ('BackgroundGameDisplay', 'GameTaskCatalog', 'GameTaskRunner', 'NativeGameRoute'):
            with self.subTest(name=name), self.assertRaises(AssertionError):
                verifier.verify_public_payload(dex_fixture(SHARED + (name,)))
        for value in (b'vip_entry_unlocked', b'showVipEntryDialog', b'hookPlatformVipState', b'getMiniGameTaskList'):
            with self.subTest(value=value), self.assertRaises(AssertionError):
                verifier.verify_public_payload(dex_fixture(SHARED) + value)

    def test_verifier_rejects_missing_shared_capabilities(self):
        for name in SHARED:
            with self.subTest(name=name), self.assertRaises(AssertionError):
                verifier.verify_public_payload(dex_fixture(tuple(n for n in SHARED if n != name)))
