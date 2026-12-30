"""Filter only commercial entries in a category carousel and remove empty rows."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

from test_huya_display_ads import DISPLAY_SOURCES
from test_huya_loader_lifecycle import ROOT, JDK, SDK

APP = ROOT / 'tools/huya-compat-src/io/github/saycm/huyaplus'

EXTRA = {
    'com/duowan/kiwi/ui/widget/BannerView.java': '''package com.duowan.kiwi.ui.widget;
public class BannerView extends android.view.View {
 public interface OnBannerClearListener {void onBannerCleared();}
 public OnBannerClearListener mOnBannerClearListener;public java.util.List<?> items;public int calls;
 public BannerView(){super();}
 public void init(java.util.List<?> list){items=list;calls++;}
}''',
    'com/duowan/HUYA/BannerItem.java': '''package com.duowan.HUYA;
public class BannerItem {public int iType;public BannerItem(int type){iType=type;}}''',
    'com/duowan/kiwi/list/component/BannerComponent.java': '''package com.duowan.kiwi.list.component;
public class BannerComponent {public static class BannerViewObject {
 public java.util.List<?> mBannerItems;
 public BannerViewObject(java.util.ArrayList<?> items){mBannerItems=items;}
 public BannerViewObject(android.os.Parcel ignored){mBannerItems=new java.util.ArrayList<>();}
}}''',
    'io/github/saycm/huyaplus/HomeBannerTest.java': r'''
package io.github.saycm.huyaplus;
import java.util.*;import java.lang.reflect.*;
import io.github.libxposed.api.XposedModule;
import com.duowan.HUYA.BannerItem;
import com.duowan.kiwi.list.component.BannerComponent.BannerViewObject;
import com.duowan.kiwi.listframe.component.LineItem;
import com.duowan.kiwi.listframe.adapter.ListLineRecyclerViewAdapter;
public class HomeBannerTest {
 static void check(boolean ok,String why){if(!ok)throw new AssertionError(why);}
 static void constructed(Object target,Class<?> parameter,Object argument)throws Throwable {
  Constructor<?> constructor=BannerViewObject.class.getDeclaredConstructor(parameter);
  XposedModule.invokeHook(constructor,new XposedModule.Chain(){
   public Executable getExecutable(){return constructor;}public Object getThisObject(){return target;}
   public List<Object> getArgs(){return Collections.singletonList(argument);}public Object getArg(int i){return argument;}
   public Object proceed(){return null;}public Object proceed(Object[] values){return null;}
  });
 }
 static class Unknown {public int iType=6;}
 public static void main(String[] args)throws Throwable {
  boolean enabled=Boolean.parseBoolean(args[0]),liveBanner=Boolean.parseBoolean(args[1]),hide=Boolean.parseBoolean(args[2]);
  HuyaCompatEntry owner=new HuyaCompatEntry();Field prefs=HuyaCompatEntry.class.getDeclaredField("prefs");prefs.setAccessible(true);
  prefs.set(owner,Proxy.newProxyInstance(HomeBannerTest.class.getClassLoader(),new Class<?>[]{android.content.SharedPreferences.class},
   (proxy,method,values)->GlassSettings.KEY_ADS.equals(values[0])?enabled:
    GlassSettings.KEY_LIVE_AD_BANNER.equals(values[0])?liveBanner:
    GlassSettings.NavigationEntry.HOME_CATEGORY_BANNER.key.equals(values[0])?hide:values[1]));
  DisplayAdHooks hooks=new DisplayAdHooks(owner);
  hooks.hookCategoryBannerAds(HomeBannerTest.class.getClassLoader());
  if(enabled)hooks.hookListAds(HomeBannerTest.class.getClassLoader());
  BannerItem ad=new BannerItem(6),event=new BannerItem(8),ordinary=new BannerItem(0);Unknown unknown=new Unknown();
  ArrayList<Object> caller=new ArrayList<>(Arrays.asList(ad,event,ordinary,unknown,null));
  BannerViewObject mixed=new BannerViewObject(caller);constructed(mixed,ArrayList.class,caller);
  check(caller.size()==5,"caller-owned banner list mutated");
  check(mixed.mBannerItems.equals(enabled?Arrays.asList(event,ordinary,unknown,null):caller),"non-commercial banners were changed");
  BannerViewObject cached=new BannerViewObject((android.os.Parcel)null);cached.mBannerItems=Collections.unmodifiableList(Arrays.asList(ad,event));
  constructed(cached,android.os.Parcel.class,null);
  check(cached.mBannerItems.equals(enabled?List.of(event):Arrays.asList(ad,event)),"parcel banners bypassed filter");
  BannerViewObject onlyAds=new BannerViewObject(new ArrayList<>(List.of(ad)));constructed(onlyAds,ArrayList.class,new ArrayList<>(List.of(ad)));
  ListLineRecyclerViewAdapter adapter=new ListLineRecyclerViewAdapter();
  LineItem normal=new LineItem(new Object()),adRow=new LineItem(onlyAds),mixedRow=new LineItem(mixed);
  List<LineItem> input=Collections.unmodifiableList(Arrays.asList(normal,adRow,mixedRow));
  XposedModule.call(adapter,"replaceAndNotify",new Class<?>[]{List.class},input);
  check(adapter.items.equals(enabled?Arrays.asList(normal,mixedRow):input),"empty banner row left a gap or normal row was removed");
  check(input.size()==3,"caller-owned row list mutated");
  // Local ads can be injected after the model has been constructed.
  com.duowan.kiwi.ui.widget.BannerView widget=new com.duowan.kiwi.ui.widget.BannerView();
  int[] cleared={0};widget.mOnBannerClearListener=()->cleared[0]++;
  List<Object> later=Collections.unmodifiableList(Arrays.asList(ad,event));
  XposedModule.call(widget,"init",new Class<?>[]{List.class},later);
  if(hide){
   check(widget.getVisibility()==android.view.View.GONE&&widget.calls==0,"category switch did not hide whole banner");
   android.os.Handler.drain();check(cleared[0]==1,"category row was not removed after binding");
   check(caller.size()==5,"category hiding mutated source data");return;
  }
  check(widget.items.equals(enabled?List.of(event):later),"late-injected banner bypassed widget filtering");
  XposedModule.call(widget,"init",new Class<?>[]{List.class},List.of(ad));
  check(cleared[0]==0,"must not notify row removal during binding");
  android.os.Handler.drain();
  check(cleared[0]==(enabled?1:0),"all-ad widget must clear its row through the normal callback");
  check(widget.getVisibility()==(enabled?android.view.View.GONE:android.view.View.VISIBLE),"ad placeholder did not collapse");
  XposedModule.call(widget,"init",new Class<?>[]{List.class},List.of(event));
  check(widget.getVisibility()==android.view.View.VISIBLE,"recycled ordinary banner stayed hidden");
  XposedModule.call(widget,"init",new Class<?>[]{List.class},List.of(ad));
  XposedModule.call(widget,"init",new Class<?>[]{List.class},List.of(event));
  android.os.Handler.drain();
  check(cleared[0]==(enabled?1:0),"stale removal callback deleted a recycled ordinary carousel");
 }
}'''
}


class HomeBannerTests(unittest.TestCase):
    def test_commercial_banners_empty_rows_and_switch_isolation(self):
        sources = dict(DISPLAY_SOURCES)
        sources.update(EXTRA)
        sources.pop('DisplayAdsTest.java', None)
        sources.pop('LoaderLifecycleTest.java', None)
        with tempfile.TemporaryDirectory(prefix='home-banner-ads-') as directory:
            folder = Path(directory)
            paths = []
            for name, text in sources.items():
                file = folder / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text, encoding='utf-8')
                paths.append(str(file))
            paths += [str(APP / (name + '.java')) for name in ('HuyaCompatEntry', 'GlassSettings',
                      'FeatureContext', 'FeatureRegistry', 'CoreFeatureInstaller', 'PageFeatureInstaller',
                      'ContentFeatureInstaller', 'TaskFeatureInstaller')]
            classpath = os.pathsep.join((str(folder), str(SDK / 'platforms/android-36/android.jar')))
            result = subprocess.run([str(JDK / 'bin/javac.exe'), '-encoding', 'UTF-8', '-cp', classpath,
                                     '-d', str(folder), *paths], capture_output=True, text=True, errors='replace')
            self.assertEqual(result.returncode, 0, result.stderr)
            for ads, live, hide in (('true', 'false', 'false'), ('true', 'true', 'false'),
                                    ('false', 'true', 'false'), ('false', 'false', 'false'),
                                    ('false', 'false', 'true'), ('true', 'false', 'true')):
                with self.subTest(ordinary_ads=ads, live_banner=live, category_hidden=hide):
                    result = subprocess.run([str(JDK / 'bin/java.exe'), '-cp', classpath,
                                             'io.github.saycm.huyaplus.HomeBannerTest', ads, live, hide], capture_output=True, text=True, errors='replace')
                    self.assertEqual(result.returncode, 0, result.stderr)
