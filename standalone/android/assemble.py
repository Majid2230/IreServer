"""Build a single personal APK including the game data, private save engine and release client."""
import hashlib,sys,json,copy,io,re
from sign import *
import animation_events

def digest(f):
    with f.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
DUAL_EVENTS = 'assets/bin/Data/4e0599212c5ae8f4186de2efd152d341'


def dual_events(data):
    """Restore the original finisher's missing start. Preserve the end and all timings."""
    if hashlib.sha256(data).hexdigest() != '1ecbefad8ca273a1434817a8a33ff8e7d5af87ac949281362c9ef922bf377c9a':
        raise ValueError('Review Dual event asset for this build')
    def field(name):
        return len(name).to_bytes(4, 'little') + name + bytes(-len(name) % 4)
    old = field(b'StatBodyAction')
    new = field(b'StartBodyAction')
    arg = field(b'Dual_1-3_Finish')
    offset = data.index(old)
    assert len(old) == len(new) and data.count(old) == 1
    assert data[offset + len(old) + 16:].startswith(arg)
    end = data.index(field(b'EndBodyAction'), offset)
    assert data[end + len(field(b'EndBodyAction')) + 16:].startswith(arg)
    return data[:offset] + new + data[offset + len(old):]


def make(abi):
    if abi not in ('x86','armeabi-v7a'):raise ValueError('No matching Unity runtime')
    game=here/'.build/game'
    release=here/'runtime/release'/abi
    managed=here/'managed'
    inputs=json.loads((game/'sha256.json').read_text())
    dest=here/'android'
    path=dest/('ire_slop-105-'+abi+'.apk')
    tool=player/'aapt2'
    libs=player/'libs'/abi
    assert all(digest(game/n)==inputs[n] for n in ('client.apk','client.obb'))
    assert (release/'assets/ire-data.zip').read_bytes()==(here/'backend/release/ire-data.zip').read_bytes()
    with tempfile.TemporaryDirectory(dir=dest) as folder:
        td=Path(folder);resources=td/'linked.apk';raw=td/'raw.apk';final=td/'signed.apk'
        run(tool,'link','-I',player/'sdk28/android-9/android.jar','--manifest',dest/'AndroidManifest.xml','-o',resources,here/'.build/icons.zip')
        with zipfile.ZipFile(resources) as package,zipfile.ZipFile(game/'client.apk') as old,zipfile.ZipFile(game/'client.obb') as data,zipfile.ZipFile(raw,'w',allowZip64=False) as z:
            def add(n,b,store=False):
                assert n not in z.NameToInfo,n
                f=zipfile.ZipInfo(n,(2026,12,15,0,0,0))
                f.external_attr=0o100644<<16
                f.compress_type=zipfile.ZIP_STORED if store else zipfile.ZIP_DEFLATED
                align(f,z)
                z.writestr(f,b)
            def rawcopy(src,item):
                assert item.filename not in z.NameToInfo
                new=copy.copy(item);align(new,z);rawfile(z,new,read_raw(src,item))
            for f in package.infolist():add(f.filename,package.read(f),True)
            for f in old.infolist():
                n=f.filename
                if n in ('AndroidManifest.xml','resources.arsc') or n.startswith(('lib/','META-INF/')):continue
                if n.startswith('assets/bin/Data/Managed/') and Path(n).name in ('Assembly-CSharp.dll','IreExpansion.dll'):
                    add(n,(managed/Path(n).name).read_bytes())
                elif n=='assets/bin/Data/settings.xml':add(n,embedded_settings(old.read(f)))
                else:rawcopy(old,f)
            for n in ('libunity.so','libmono.so','libmain.so'):
                add('lib/'+abi+'/'+n,(libs/n).read_bytes())
            for n in ('start-phone.png','start-wide.png'):add('assets/'+n,(dest/n).read_bytes(),True)
            for p in sorted(release.rglob('*')):
                if p.is_file():add(p.relative_to(release).as_posix(),p.read_bytes(),p.suffix in ('.imy','.zip','.dex'))
            assert len(data.namelist())==11191
            assert DUAL_EVENTS in data.NameToInfo
            repaired=set()
            for f in data.infolist():
                assert f.filename.startswith('assets/bin/Data/') and '..' not in f.filename
                if f.filename == DUAL_EVENTS:
                    add(f.filename, dual_events(data.read(f)), f.compress_type == zipfile.ZIP_STORED)
                elif Path(f.filename).name in animation_events.SOURCE:
                    key=Path(f.filename).name
                    add(f.filename, animation_events.repair(key, data.read(f)), f.compress_type==zipfile.ZIP_STORED)
                    repaired.add(key)
                else:
                    rawcopy(data,f)
            assert repaired == set(animation_events.SOURCE)
            expected={i.filename:(i.file_size,i.CRC) for i in z.infolist()}
        print(abi,'assembled',raw.stat().st_size,flush=True)
        signed_apk(raw,final)
        info=run(*signer,'verify','--print-certs','--verbose',final)
        assert 'v2 scheme (APK Signature Scheme v2): true' in info,info
        print(abi,info.splitlines()[:4],flush=True)
        badge=run(tool,'dump','badging',final)
        assert "name='local.ire.slop'" in badge and "native-code: '"+abi+"'" in badge and 'local.ire.Launch' in badge,badge[:450]
        verify_icons(final, badge)
        with zipfile.ZipFile(final) as apk:
            assert len(set(apk.namelist()))==len(apk.namelist())
            assert expected=={i.filename:(i.file_size,i.CRC) for i in apk.infolist() if not i.filename.startswith('META-INF/')}
            assert apk.testzip() is None
            assert b'local/ire/Launch' in apk.read('classes2.dex')
            ext=apk.read('assets/bin/Data/Managed/IreExpansion.dll')
            assert ext==(managed/'IreExpansion.dll').read_bytes()
            assert b'PracticeHP' not in ext and b'EclipsePanel' not in ext and 'local.ire.IreApp'.encode('utf-16le') in ext
            for f in apk.namelist():
                if f.startswith('lib/'):
                    b=apk.read(f)
                    assert b[:5]==b'\x7fELF\x01' and int.from_bytes(b[18:20],'little')=={'x86':3,'armeabi-v7a':40}[abi]
                assert not f.endswith(('.jks','.key','.crt','players.json','ire_players.json','.log','.xapk','.obb'))
        final.replace(path)
        print(abi,'verified',path.stat().st_size,digest(path))
if __name__=='__main__':make(sys.argv[1])
