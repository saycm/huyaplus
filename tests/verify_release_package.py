"""Check the actual release APK, including its native guard and original signer."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import struct
import subprocess
import xml.etree.ElementTree as ET
import zipfile

CERTIFICATE = 'a9f3c9cb0ae7d281167eac910592d6512ba6f978235686907d3df5ed05fac793'
NATIVE = 'lib/arm64-v8a/libhuya_p2p_guard.so'


def verify(apk, unsigned=False):
    sdk = Path(os.environ['ANDROID_HOME']) / 'build-tools/36.0.0'
    exe = '.exe' if os.name == 'nt' else ''
    bat = '.bat' if os.name == 'nt' else ''

    def output(*args):
        return subprocess.check_output(args, stderr=subprocess.STDOUT).decode('utf-8', errors='replace')

    with zipfile.ZipFile(apk) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)), 'Duplicate APK entries'
        assert NATIVE in names, 'Normal build is missing the P2P native guard'
        assert archive.read('META-INF/xposed/native_init.list') == b'libhuya_p2p_guard.so\n'
        assert archive.read('META-INF/xposed/java_init.list').decode().splitlines() == ['io.github.saycm.huyaplus.HuyaCompatEntry']
        assert archive.read('META-INF/xposed/scope.list').decode().splitlines() == ['com.duowan.kiwi']
        assert 'assets/xposed_init' not in names
        props = dict(line.split('=', 1) for line in archive.read('META-INF/xposed/module.prop').decode().splitlines() if line and not line.startswith('#'))
        assert props['minApiVersion'] == props['targetApiVersion'] == '102'
        dex = archive.read('classes.dex')
        for name in (b'NativeP2pGuard', b'P2pCdnControl', b'P2pFloatingWindow', b'MonitorUploadControl',
                     b'13.6.1', b'13.6.3', b'13.6.11', b'NewReportModule', b'eventWithRef',
                     b'ryxq.sza', b'ryxq.pza', b'ryxq.wla',
                     b'ryxq.tla', b'ryxq.li6', b'ryxq.n2c', b'ryxq.t2c', b'AdLiveFloatModule',
                     b'liveroomslide.item.live'):
            assert name in dex, name
        for name in (b'ResidualNetProbe', b'HuyaJavaNetDiag', b'13.5.58', b'13.5.62', b'13.5.63'):
            assert name not in dex, name
        native = archive.read(NATIVE)
        header = struct.unpack_from('<16sHHIQQQIHHHHHH', native)
        assert header[0][:6] == b'\x7fELF\x02\x01' and header[2] == 183
        sections = [struct.unpack_from('<IIQQQQIIQQ', native, header[6] + n * header[11]) for n in range(header[12])]
        assert not any(section[1] == 2 for section in sections), 'Unstripped native static symbols'
        dynamic = next(section for section in sections if section[1] == 11)
        strings = sections[dynamic[6]]
        table = native[strings[4]:strings[4] + strings[5]]
        exported = set()
        for offset in range(dynamic[4], dynamic[4] + dynamic[5], dynamic[9]):
            name, info, other, index, value, size = struct.unpack_from('<IBBHQQ', native, offset)
            if index and info >> 4 in (1, 2) and other & 3 == 0:
                exported.add(table[name:].split(b'\0', 1)[0].decode())
        assert {'native_init', 'Java_io_github_saycm_huyaplus_NativeP2pGuard_configure',
                'Java_io_github_saycm_huyaplus_NativeP2pGuard_snapshot'} <= exported
        assert b'HuyaNetDiag' not in native
    badging = output(str(sdk / ('aapt2' + exe)), 'dump', 'badging', str(apk))
    manifest = ET.parse(Path(__file__).resolve().parents[1]
                        / 'tools/huya-module-src/AndroidManifest.xml').getroot()
    android = '{http://schemas.android.com/apk/res/android}'
    version_name = manifest.attrib[android + 'versionName']
    version_code = int(manifest.attrib[android + 'versionCode'])
    assert (f"package: name='io.github.saycm.huyaplus' versionCode='{version_code}' "
            f"versionName='{version_name}'") in badging
    layout = output(str(sdk / ('aapt2' + exe)), 'dump', 'xmltree', '--file', 'res/layout/activity_app_detail.xml', str(apk))
    card = next(block for block in layout.split('E: LinearLayout') if '功能加载状态' in block)
    assert 'android:visibility(0x010100dc)=2' in card
    assert 'Verification successful' in output(str(sdk / ('zipalign' + exe)), '-c', '-p', '-v', '4', str(apk))
    if not unsigned:
        signature = output(str(sdk / ('apksigner' + bat)), 'verify', '--verbose', '--print-certs', str(apk))
        assert 'Verified using v3 scheme (APK Signature Scheme v3): true' in signature
        assert 'Signer #1 certificate SHA-256 digest: ' + CERTIFICATE in signature
    return {'version': version_name, 'versionCode': version_code, 'apk_bytes': apk.stat().st_size,
            'apk_sha256': hashlib.sha256(apk.read_bytes()).hexdigest(),
            'native_sha256': hashlib.sha256(native).hexdigest(), 'native_exports': len(exported),
            'original_signer_verified': not unsigned, 'aligned': True, 'status_card_hidden': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('apk', type=Path)
    parser.add_argument('--unsigned', action='store_true')
    args = parser.parse_args()
    print(json.dumps(verify(args.apk, args.unsigned), indent=2))
