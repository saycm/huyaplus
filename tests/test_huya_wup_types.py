"""Verify WUP transport discovery across the obfuscation mappings used by 13.5.x/13.6.0."""
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from test_huya_loader_lifecycle import ROOT, JDK, EXE, SDK


PROBE = '''package io.github.saycm.huyaplus;
import java.lang.reflect.Method;
import java.net.URLClassLoader;
public class WupTypesProbe {
 static void expectMissing(ClassLoader loader) throws Exception {
  try {
   HuyaWupTypes.requestFactory(loader);
   throw new AssertionError("A failed discovery must remain cached until invalidated");
  } catch (NoSuchMethodException expected) { }
 }
 public static void main(String[] args) throws Exception {
  ClassLoader loader = WupTypesProbe.class.getClassLoader();
  if ("factory-miss-cache".equals(args[0])) {
   HuyaWupTypes.configure(args[1]);
   expectMissing(loader);
   java.nio.file.Files.copy(java.nio.file.Paths.get(args[2]), java.nio.file.Paths.get(args[1]),
      java.nio.file.StandardCopyOption.REPLACE_EXISTING);
   HuyaWupTypes.configure(args[1]);
   expectMissing(loader);
   java.net.URL location = WupTypesProbe.class.getProtectionDomain().getCodeSource().getLocation();
   try (URLClassLoader other = new URLClassLoader(new java.net.URL[]{location}, null)) {
    if (HuyaWupTypes.requestFactory(other).getDeclaringClass().getClassLoader() != other)
     throw new AssertionError("A failed loader must not block another loader");
   }
   HuyaWupTypes.configure(args[2]);
   if (!"q58".equals(HuyaWupTypes.requestFactory(loader).getDeclaringClass().getSimpleName()))
    throw new AssertionError("Changing the configured APK must invalidate failed discovery");
   return;
  }
  if ("loader-cache".equals(args[0])) {
   java.net.URL location = WupTypesProbe.class.getProtectionDomain().getCodeSource().getLocation();
   try (URLClassLoader first = new URLClassLoader(new java.net.URL[]{location}, null);
        URLClassLoader second = new URLClassLoader(new java.net.URL[]{location}, null)) {
    if ("factory".equals(args[1])) {
     HuyaWupTypes.requestFactory(first);
     HuyaWupTypes.responseDelivery(second);
     Method actual = HuyaWupTypes.requestFactory(second);
     if (actual.getDeclaringClass().getClassLoader() != second)
      throw new AssertionError("Request factory belongs to a different loader");
    } else {
     HuyaWupTypes.responseDelivery(first);
     HuyaWupTypes.requestFactory(second);
     for (Method actual : new Method[]{HuyaWupTypes.responseDelivery(second), HuyaWupTypes.errorDelivery(second)}) {
      if (actual.getDeclaringClass().getClassLoader() != second)
       throw new AssertionError("Delivery method belongs to a different loader");
     }
    }
   }
   return;
  }
  if ("factory".equals(args[0])) {
   Method method = HuyaWupTypes.requestFactory(loader);
   if (!args[1].equals(method.getDeclaringClass().getSimpleName()))
    throw new AssertionError("factory=" + method.getDeclaringClass().getName());
   return;
  }
  if ("factory-dex".equals(args[0])) {
   HuyaWupTypes.configure(args[2]);
   Method method = HuyaWupTypes.requestFactory(loader);
   if (!args[1].equals(method.getDeclaringClass().getSimpleName()))
    throw new AssertionError("factory=" + method.getDeclaringClass().getName());
   return;
  }
  Method response = HuyaWupTypes.responseDelivery(loader);
  Method error = HuyaWupTypes.errorDelivery(loader);
  if (!args[1].equals(response.getName()) || !args[2].equals(error.getName()))
   throw new AssertionError("callbacks=" + response.getName() + "/" + error.getName());
 }
}
'''

FACTORY = '''package ryxq;
import com.duowan.jce.wup.UniPacket;
import com.huya.kiwi.crossplatform.common.wup.HybridJceCallback;
public class {name} {{
 public static {name} a(UniPacket packet,int retry,int timeout,Number channel,HybridJceCallback callback) {{ return null; }}
}}
'''

UNKNOWN_FACTORY = '''package ryxq;
import com.duowan.jce.wup.UniPacket;
import com.huya.kiwi.crossplatform.common.wup.HybridJceCallback;
public class {name} extends com.duowan.ark.http.v2.wup.UniPacketFunction {{
 public static {name} a(UniPacket packet,int retry,int timeout,Number channel,HybridJceCallback callback) {{ return null; }}
}}
'''

DELIVERY = '''package ryxq;
import com.huya.mtp.data.exception.DataException;
public class {name} {{
 public final void doDeliverResponse(Object response,boolean cached) {{ }}
 public final void doDeliverError(DataException error,boolean cached) {{ }}
}}
'''

CALLBACKS = '''package ryxq;
import com.duowan.taf.jce.JceStruct;
import com.huya.mtp.data.exception.DataException;
public class {name} {{
 public void onResponse(JceStruct response,boolean cached) {{ }}
 public void onError(DataException error,boolean cached) {{ }}
}}
'''


class HuyaWupTypesTest(unittest.TestCase):
    def compile(self, root: Path, sources: dict[str, str], release: str | None = None) -> Path:
        for name, content in sources.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        command = [str(JDK / "bin" / ("javac" + EXE)), "-encoding", "UTF-8", "-d", str(root),
             *[str(root / name) for name in sources],
             str(ROOT / "tools/huya-compat-src/io/github/saycm/huyaplus/HuyaWupTypes.java")]
        if release:
            command[1:1] = ["--release", release]
        result = subprocess.run(
            command,
            capture_output=True, text=True)
        if result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        return root

    def run_probe(self, root: Path, *args: str, max_heap: str | None = None) -> None:
        result = subprocess.run(
            [str(JDK / "bin" / ("java" + EXE)), *([f"-Xmx{max_heap}"] if max_heap else []), "-cp", str(root),
             "io.github.saycm.huyaplus.WupTypesProbe", *args],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_request_and_delivery_caches_are_isolated_by_loader(self):
        with tempfile.TemporaryDirectory(prefix="wup-cache-") as folder:
            root = Path(folder)
            self.compile(root, {
                "com/duowan/jce/wup/UniPacket.java": "package com.duowan.jce.wup;public class UniPacket {}",
                "com/huya/kiwi/crossplatform/common/wup/HybridJceCallback.java":
                    "package com.huya.kiwi.crossplatform.common.wup;public interface HybridJceCallback {}",
                "com/huya/mtp/data/exception/DataException.java":
                    "package com.huya.mtp.data.exception;public class DataException extends RuntimeException {}",
                "com/duowan/ark/http/v2/wup/UniPacketFunction.java":
                    DELIVERY.format(name="UniPacketFunction").replace(
                        "package ryxq;", "package com.duowan.ark.http.v2.wup;"),
                "ryxq/n25.java": FACTORY.format(name="n25"),
                "io/github/saycm/huyaplus/WupTypesProbe.java": PROBE,
            })
            for cache in ("factory", "delivery"):
                with self.subTest(cache=cache):
                    self.run_probe(root, "loader-cache", cache)

    def test_known_factories_are_resolved_by_signature(self):
        for name in ("n25", "g05", "d05", "ev6", "c15"):
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix="wup-factory-") as folder:
                root = Path(folder)
                self.compile(root, {
                    "com/duowan/jce/wup/UniPacket.java": "package com.duowan.jce.wup;public class UniPacket {}",
                    "com/huya/kiwi/crossplatform/common/wup/HybridJceCallback.java":
                        "package com.huya.kiwi.crossplatform.common.wup;public interface HybridJceCallback {}",
                    f"ryxq/{name}.java": FACTORY.format(name=name),
                    "io/github/saycm/huyaplus/WupTypesProbe.java": PROBE,
                })
                self.run_probe(root, "factory", name)

    def test_unknown_mapping_is_discovered_from_apk_dex(self):
        with tempfile.TemporaryDirectory(prefix="wup-dex-") as folder:
            root = Path(folder)
            sources = {
                "com/duowan/jce/wup/UniPacket.java": "package com.duowan.jce.wup;public class UniPacket {}",
                "com/huya/kiwi/crossplatform/common/wup/HybridJceCallback.java":
                    "package com.huya.kiwi.crossplatform.common.wup;public interface HybridJceCallback {}",
                "com/duowan/ark/http/v2/wup/UniPacketFunction.java":
                    "package com.duowan.ark.http.v2.wup;public class UniPacketFunction {}",
                "ryxq/q58.java": UNKNOWN_FACTORY.format(name="q58"),
                "io/github/saycm/huyaplus/WupTypesProbe.java": PROBE,
            }
            self.compile(root, sources, release="8")
            dexout = root / "dexout"
            dexout.mkdir()
            android = SDK / "platforms/android-36/android.jar"
            d8_jar = sorted((SDK / "build-tools").glob("*/lib/d8.jar"))[-1]
            class_files = [str(path) for path in root.rglob("*.class")]
            result = subprocess.run(
                [str(JDK / "bin" / ("java" + EXE)), "-cp", str(d8_jar),
                 "com.android.tools.r8.D8", "--min-api", "26", "--lib", str(android),
                 "--output", str(dexout), *class_files],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            apk = root / "unknown-mapping.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.write(dexout / "classes.dex", "classes.dex")
            self.run_probe(root, "factory-dex", "q58", str(apk))
            missing = root / "missing.apk"
            with zipfile.ZipFile(missing, "w") as archive:
                archive.writestr("classes.dex", b"dex\n" + bytes(108))
            with self.subTest(cache="failed-discovery"):
                self.run_probe(root, "factory-miss-cache", str(missing), str(apk))
            dex = dexout / "classes.dex"
            with dex.open("ab") as output:
                output.truncate(48 * 1024 * 1024)
            with self.subTest(source="dex", max_heap="32m"):
                self.run_probe(root, "factory-dex", "q58", str(dex), max_heap="32m")
            with zipfile.ZipFile(apk, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                with archive.open("classes.dex", "w") as output:
                    output.write(b"dex\n" + bytes(108))
                    for unused in range(40):
                        output.write(bytes(1024 * 1024))
                archive.write(dex, "classes2.dex")
                with archive.open("classes3.dex", "w") as output:
                    for unused in range(40):
                        output.write(bytes(1024 * 1024))
            with self.subTest(source="multidex-apk", max_heap="32m"):
                self.run_probe(root, "factory-dex", "q58", str(apk), max_heap="32m")

    def test_delivery_uses_the_framework_base_class(self):
        for delivery in ("hs4", "bq4", "xp4", "oe6"):
            with self.subTest(delivery=delivery), tempfile.TemporaryDirectory(prefix="wup-delivery-") as folder:
                root = Path(folder)
                self.compile(root, {
                    "com/duowan/jce/wup/UniPacket.java": "package com.duowan.jce.wup;public class UniPacket {}",
                    "com/huya/kiwi/crossplatform/common/wup/HybridJceCallback.java":
                        "package com.huya.kiwi.crossplatform.common.wup;public interface HybridJceCallback {}",
                    "com/duowan/taf/jce/JceStruct.java": "package com.duowan.taf.jce;public class JceStruct {}",
                    "com/huya/mtp/data/exception/DataException.java":
                        "package com.huya.mtp.data.exception;public class DataException extends RuntimeException {}",
                    f"ryxq/{delivery}.java": DELIVERY.format(name=delivery),
                    "com/duowan/ark/http/v2/wup/UniPacketFunction.java":
                        f"package com.duowan.ark.http.v2.wup;public class UniPacketFunction extends ryxq.{delivery} {{}}",
                    "io/github/saycm/huyaplus/WupTypesProbe.java": PROBE,
                })
                self.run_probe(root, "callbacks", "doDeliverResponse", "doDeliverError")

    def test_callback_fallback_keeps_older_hosts_working(self):
        for response, error in (("n16", "n16"), ("bz5", "bq4"), ("yy5", "xp4"), ("jd8", "oe6")):
            with self.subTest(response=response, error=error), tempfile.TemporaryDirectory(prefix="wup-callback-") as folder:
                root = Path(folder)
                sources = {
                    "com/duowan/jce/wup/UniPacket.java": "package com.duowan.jce.wup;public class UniPacket {}",
                    "com/huya/kiwi/crossplatform/common/wup/HybridJceCallback.java":
                        "package com.huya.kiwi.crossplatform.common.wup;public interface HybridJceCallback {}",
                    "com/duowan/taf/jce/JceStruct.java": "package com.duowan.taf.jce;public class JceStruct {}",
                    "com/huya/mtp/data/exception/DataException.java":
                        "package com.huya.mtp.data.exception;public class DataException extends RuntimeException {}",
                    f"ryxq/{response}.java": CALLBACKS.format(name=response),
                    "io/github/saycm/huyaplus/WupTypesProbe.java": PROBE,
                }
                if error != response:
                    sources[f"ryxq/{error}.java"] = CALLBACKS.format(name=error)
                self.compile(root, sources)
                self.run_probe(root, "callbacks", "onResponse", "onError")


if __name__ == "__main__":
    unittest.main()
