"""New background-video capability must never opt an existing install in."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
JDK = Path(os.environ['JAVA_HOME'])
EXE = '.exe' if os.name == 'nt' else ''

class VideoCoinSettingsTest(unittest.TestCase):
    def test_video_experiment_is_independent_and_defaults_off(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            harness = folder / 'VideoSettingsTest.java'
            harness.write_text('''package io.github.saycm.huyaplus;
public class VideoSettingsTest {
 public static void main(String[] args) {
  if (!"video_coins_auto_all".equals(GlassSettings.KEY_VIDEO_COINS))
   throw new AssertionError("unstable all-box video preference key");
  if ("video_coins_first_box".equals(GlassSettings.KEY_VIDEO_COINS))
   throw new AssertionError("all-box automation must not reuse an enabled first-box preference");
  if (GlassSettings.defaultEnabled(GlassSettings.KEY_VIDEO_COINS))
   throw new AssertionError("new video playback must be opt-in");
  if (GlassSettings.KEY_VIDEO_COINS.equals(GlassSettings.KEY_BACKGROUND_GAMES)
    || GlassSettings.KEY_VIDEO_COINS.equals(GlassSettings.KEY_DAILY_GAMES)
    || GlassSettings.KEY_VIDEO_COINS.equals(GlassSettings.KEY_AUTO_RED_PACKETS))
   throw new AssertionError("video opt-in reused an existing enabled task preference");
  if (!GlassSettings.defaultEnabled(GlassSettings.KEY_ADS))
   throw new AssertionError("existing ad filter default changed");
 }
}''', encoding='utf-8')
            result = subprocess.run([
                str(JDK / 'bin' / ('javac' + EXE)), '-encoding', 'UTF-8', '-d', str(folder),
                str(ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus/GlassSettings.java'),
                str(harness)], capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run([
                str(JDK / 'bin' / ('java' + EXE)), '-cp', str(folder),
                'io.github.saycm.huyaplus.VideoSettingsTest'], capture_output=True, text=True,
                creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)

if __name__ == '__main__':
    unittest.main()
