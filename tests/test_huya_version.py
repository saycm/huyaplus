"""Verify the selected supported host versions against the real version gate."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_huya_loader_lifecycle import EXE, JDK, ROOT, SDK


class HuyaVersionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(dir=ROOT / "build/test-tmp")
        folder = Path(cls.temp.name)
        probe = folder / "VersionProbe.java"
        probe.write_text('''package io.github.saycm.huyaplus;
public class VersionProbe {
 public static void main(String[] args) {
  if ("label".equals(args[0])) {
   if (!"13.6.1 / 13.6.3 / 13.6.11 / 13.6.22".equals(HuyaVersion.SUPPORTED))
    throw new AssertionError("Only the selected host versions should be advertised: " + HuyaVersion.SUPPORTED);
   return;
  }
  String version = "<null>".equals(args[0]) ? null : args[0];
  boolean expected = Boolean.parseBoolean(args[1]);
  if (HuyaVersion.supports(version) != expected)
   throw new AssertionError("Unexpected activation for host " + version + "; expected " + expected);
 }
}
''', encoding="utf-8")
        android = SDK / "platforms/android-36/android.jar"
        source = ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/HuyaVersion.java"
        result = subprocess.run(
            [str(JDK / "bin" / ("javac" + EXE)), "-encoding", "UTF-8", "-cp", str(android),
             "-d", str(folder), str(probe), str(source)], capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        cls.command = [str(JDK / "bin" / ("java" + EXE)), "-cp",
                       os.pathsep.join((str(folder), str(android))),
                       "io.github.saycm.huyaplus.VersionProbe"]

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def check(self, *args):
        result = subprocess.run([*self.command, *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_selected_version_is_supported(self):
        for version in ("13.6.1", "13.6.3", "13.6.11", "13.6.22"):
            with self.subTest(version=version):
                self.check(version, "true")

    def test_previous_versions_are_rejected(self):
        for version in ("13.5.85", "13.6.0", "13.5.58", "13.5.62", "13.5.63", "13.5.81"):
            with self.subTest(version=version):
                self.check(version, "false")

    def test_unverified_and_missing_versions_are_rejected(self):
        for version in ("13.5.57", "13.5.59", "13.5.80", "13.5.86", "13.6.0.1", "13.6.1.0", "13.6.2", "13.6.3.0", "13.6.3 ", "13.6", "13.6.0 ", "13.6.1 ", "99.0.0", "", "<null>"):
            with self.subTest(version=version):
                self.check(version, "false")

    def test_only_selected_version_is_advertised(self):
        self.check("label")
