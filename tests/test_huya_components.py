"""Verify the component registry mapping used by the current host."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_huya_loader_lifecycle import ROOT, JDK, EXE


class HuyaComponentsTest(unittest.TestCase):
    def test_13622_registry_fallback(self):
        with tempfile.TemporaryDirectory(prefix='huya-components-') as directory:
            root = Path(directory)
            registry = root / 'nxa.java'
            registry.write_text('package ryxq; public class nxa {'
                                'public static Object i(Class<?> type){return type;}}', encoding='utf8')
            probe = root / 'ComponentProbe.java'
            probe.write_text('''package io.github.saycm.huyaplus;
public class ComponentProbe {
 static class Loader extends ClassLoader {
  int attempts;
  Loader(){super(ComponentProbe.class.getClassLoader());}
  @Override public Class<?> loadClass(String name)throws ClassNotFoundException {
   if(name.startsWith("ryxq."))attempts++;return super.loadClass(name);
  }
 }
 public static void main(String[] args)throws Exception {
  Loader loader=new Loader();Object result=HuyaComponents.get(loader,String.class);
  if(result!=String.class)throw new AssertionError("registry did not resolve the requested component");
  int first=loader.attempts;
  HuyaComponents.get(loader,Integer.class);
  if(loader.attempts!=first)throw new AssertionError("component lookup repeated obfuscated registry discovery");
  Loader replacement=new Loader();HuyaComponents.get(replacement,String.class);
  if(replacement.attempts==0)throw new AssertionError("cached reflection escaped its host ClassLoader");
 }
}''', encoding='utf8')
            source = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus/HuyaComponents.java'
            result = subprocess.run([JDK / 'bin' / ('javac' + EXE), '-encoding', 'UTF-8',
                                     '-d', root, source, registry, probe], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([JDK / 'bin' / ('java' + EXE), '-cp', root,
                                     'io.github.saycm.huyaplus.ComponentProbe'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
