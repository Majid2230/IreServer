"""Check that the release host, bridge, Unity and app classes stay separate."""
import sys,struct,re,hashlib,zipfile
from pathlib import Path
here=Path(__file__).resolve().parent
port=here.parent.parent
build=here/'build'
def classes(d):
    assert d.startswith(b'dex\n')
    _,strings,_,types,_,_,_,_,_,_,n,defs=struct.unpack_from('<12I',d,56)
    def at(offset):
        return struct.unpack_from('<I',d,offset)[0]
    def name(index):
        pos=at(strings+4*at(types+4*index))
        while d[pos]&128: pos+=1
        return d[pos+1:d.index(0,pos+1)].decode('utf8','replace')
    return set(name(at(defs+i*32)) for i in range(n))
def check():
    product=(build/'dex/classes.dex').read_bytes()
    guest=(build/'assets/ire-unity.dex').read_bytes()
    shim=(port/'deps-build/runtime/assets/guestplatform.dex').read_bytes()
    for d in (guest,shim):
        assert hashlib.sha256(d).hexdigest().encode() in product
    assert (port/'ire-game.sha256').read_text().strip().encode() in product
    host=classes(product)
    assert {'Ldev/armbat/OfflineActivity;','Ldev/armbat/PrivateGameIO;','Ldev/armbat/GuestLauncher;'}<=host
    assert not {'Llocal/ire/IreApp;','Landroid/view/WindowManagerImpl;'}&host
    assert b'Ldev/armbat/PrivateGameIO;' in guest
    for marker in ('GuestAds','skipAd','skipLoad','GuestPlayServices','GuestDexClassLoader','smali/dexlib','loadFromPath','nativeStart','nativeWrite','READ_EXTERNAL_STORAGE','WRITE_EXTERNAL_STORAGE','MANAGE_EXTERNAL_STORAGE','/' + 'Users/'):
        assert marker.encode() not in product,marker
    assert b'nativeSetLevel' in product
    with zipfile.ZipFile(port/'ire-game.apk') as game:
        original=classes(game.read('classes.dex'))
        assert original==classes(guest)
    assert not host & original and not host & classes(shim)
    print(f'Runtime classes {len(host)}. Retained all {len(original)} Unity classes, JNI descriptors and local service entry point.')
    if len(sys.argv)>1:
        with zipfile.ZipFile(sys.argv[1]) as apk:
            app=classes(apk.read('classes.dex'))
            assert {'Llocal/ire/IreApp;','Llocal/ire/Launch;'}<=app
            assert not app & (host|original)
            assert product==apk.read('classes2.dex')
            assert guest==apk.read('assets/ire-unity.dex')
            assert shim==apk.read('assets/guestplatform.dex')
            with apk.open('assets/ire-game.apk') as f:
                sha=hashlib.sha256()
                for buf in iter(lambda:f.read(1024*1024),b''):sha.update(buf)
                assert sha.hexdigest()==(port/'ire-game.sha256').read_text().strip()
            print(f'Host and application include {len(app)} outer classes and all verified private assets, with no duplicate classes.')
if __name__=='__main__': check()
