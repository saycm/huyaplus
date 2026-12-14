"""Check that package verification accepts the current manifest and rejects wrong versions."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import zipfile

import verify_huya_module as verifier


class VersionChecked(Exception):
    pass


class ModuleVersionVerificationTest(unittest.TestCase):
    def test_version_checks_follow_the_module_manifest(self):
        manifest = ET.parse(verifier.ROOT / "tools/huya-module-src/AndroidManifest.xml").getroot()
        android = "{http://schemas.android.com/apk/res/android}"
        version_code = manifest.attrib[android + "versionCode"]
        version_name = manifest.attrib[android + "versionName"]
        with tempfile.TemporaryDirectory(prefix="huya-version-") as folder:
            apk = Path(folder) / "module.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("classes.dex", b"")
                archive.writestr("META-INF/xposed/java_init.list", verifier.ENTRY + "\n")
                archive.writestr("META-INF/xposed/scope.list", "com.duowan.kiwi\n")
                archive.writestr("META-INF/xposed/module.prop",
                                 "minApiVersion=102\ntargetApiVersion=102\nstaticScope=true\n")
            for code, name, expected in (
                (version_code, version_name, VersionChecked),
                (str(int(version_code) + 1), version_name, AssertionError),
                (version_code, version_name + ".wrong", AssertionError),
            ):
                with self.subTest(code=code, name=name):
                    def run(*args):
                        if "version-code" in args:
                            return code
                        if "version-name" in args:
                            return name
                        if "xmltree" in args:
                            return ('package="io.github.saycm.huyaplus" '
                                    'io.github.libxposed.service.XposedProvider '
                                    'io.github.saycm.huyaplus.XposedService')
                        raise VersionChecked()

                    with mock.patch.object(verifier, "run", side_effect=run), mock.patch(
                        "sys.argv", ["verify_huya_module.py", "--module", str(apk), "--target", str(apk)]
                    ), self.assertRaises(expected):
                        verifier.main()
