"""Build fingerprints identify source inputs without including machine information."""
import importlib.util
from pathlib import Path
import tempfile
import unittest


class BuildIdentityTests(unittest.TestCase):
    def test_identity_is_relocatable_and_tracks_build_inputs(self):
        path = Path(__file__).resolve().parents[1] / 'tools/build_identity.py'
        self.assertTrue(path.exists(), 'builds have no source fingerprint generator')
        spec = importlib.util.spec_from_file_location('build_identity', path)
        identity = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(identity)
        with tempfile.TemporaryDirectory() as folder:
            roots = [Path(folder) / name for name in ('a', 'b')]
            for root in roots:
                source = root / 'tools/huya-compat-src/Sample.java'
                source.parent.mkdir(parents=True)
                source.write_bytes(b'original')
                (root / 'build').mkdir()
                (root / 'build/private-log.txt').write_bytes(b'ignored')
            first = identity.source_id(roots[0])
            self.assertEqual(first, identity.source_id(roots[1]))
            self.assertRegex(first, r'^[0-9a-f]{16}$')
            (roots[0] / 'build/private-log.txt').write_bytes(b'changed log')
            self.assertEqual(first, identity.source_id(roots[0]))
            (roots[0] / 'tools/huya-compat-src/Sample.java').write_bytes(b'changed source')
            self.assertNotEqual(first, identity.source_id(roots[0]))
