"""Use the real coordinator; virtual video must retain primary display pixel/density units."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from test_video_automation import STUBS, HARNESS, APP

DISPLAY_STUBS = {
    'android/util/DisplayMetrics.java': 'package android.util;public class DisplayMetrics {public int widthPixels,heightPixels,densityDpi;}',
    'android/hardware/display/DisplayManager.java': '''package android.hardware.display;public class DisplayManager {public static int width=1080,height=2160,density=440;public android.view.Display getDisplay(int id){if(id!=0)throw new AssertionError("must read primary display");return new android.view.Display(0);}}''',
}
CONTEXT = '''package android.content;public class Context {public Context getApplicationContext(){return this;}public <T>T getSystemService(Class<T> c){return c.cast(new android.hardware.display.DisplayManager());}}'''
DISPLAY = '''package android.view;public class Display {public static final int DEFAULT_DISPLAY=0;private final int id;public Display(int id){this.id=id;}public int getDisplayId(){return id;}public void getRealMetrics(android.util.DisplayMetrics m){m.widthPixels=android.hardware.display.DisplayManager.width;m.heightPixels=android.hardware.display.DisplayManager.height;m.densityDpi=android.hardware.display.DisplayManager.density;}}'''


class PrimaryDisplayTests(unittest.TestCase):
    def test_primary_pixel_size_and_density_are_preserved(self):
        stubs={**STUBS,**DISPLAY_STUBS,'android/content/Context.java':CONTEXT,'android/view/Display.java':DISPLAY}
        key='io/github/saycm/huyaplus/RootGameSession.java'
        stubs[key]=stubs[key].replace('w!=540||h!=1080||d!=220',
            'w!=android.hardware.display.DisplayManager.width||h!=android.hardware.display.DisplayManager.height||d!=android.hardware.display.DisplayManager.density')
        harness=HARNESS.replace('String mode=args[0];', '''String mode=args[0];
if(mode.equals("landscape")){android.hardware.display.DisplayManager.width=2160;android.hardware.display.DisplayManager.height=1080;}
if(mode.equals("hidpi")){android.hardware.display.DisplayManager.width=1440;android.hardware.display.DisplayManager.height=3200;android.hardware.display.DisplayManager.density=560;}
if(mode.equals("custom-density"))android.hardware.display.DisplayManager.density=480;
''')
        stubs['io/github/saycm/huyaplus/VideoAutomationTest.java']=harness
        with tempfile.TemporaryDirectory(prefix='primary-video-') as tmp:
            files=[]
            for name,text in stubs.items():
                p=Path(tmp)/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf8');files.append(str(p))
            jdk=Path(os.environ['JAVA_HOME'])/'bin'
            real=['VideoCoinAutomation','VideoCoinTaskRunner','VideoCoinFirstClaim','VideoCoinCatalog','TaskWire','NativeVideoRoute','GameStartResult','GlassSettings']
            r=subprocess.run([str(jdk/'javac.exe'),'-encoding','UTF-8','-d',tmp,*files,*[str(APP/(name+'.java')) for name in real]],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(r.returncode,0,r.stderr)
            for case in ['portrait','landscape','hidpi','custom-density']:
                with self.subTest(case=case):
                    r=subprocess.run([str(jdk/'java.exe'),'-cp',tmp,'io.github.saycm.huyaplus.VideoAutomationTest',case],capture_output=True,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
                    self.assertEqual(r.returncode,0,r.stderr)


if __name__=='__main__':unittest.main()
