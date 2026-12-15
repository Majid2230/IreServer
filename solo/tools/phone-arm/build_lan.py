"""Build verified, privately signed Wi-Fi variants of the local Ire Solo Edition game."""
import copy
import hashlib
import json
import os
from pathlib import Path
import secrets
import struct
import subprocess
import tempfile
import zipfile

here = Path(__file__).resolve().parent
player = here.parents[1] / 'player'
src = here.parents[1] / 'Ire Solo Edition' / 'client.apk'
lib = player / 'runtime/TargetSupport.pkg.tmp/Payload/Variations/mono/Release/Libs'
jdk = player / 'jdk/Contents/Home/bin'
signer = [jdk / 'java', '-jar', player / 'tools/android-10/lib/apksigner.jar']
os.chdir(here)
os.umask(0o077)
env = dict(os.environ, TMPDIR=str(here),
           _JAVA_OPTIONS=f'-XX:-UsePerfData -Duser.home={here} -Djava.io.tmpdir={here}')
libs = {'libmain.so', 'libunity.so', 'libmono.so'}
abi = 'armeabi-v7a'
def run(*args):
    p = subprocess.run(args, text=True, stdout=subprocess.PIPE, cwd=here, env=env, check=True)
    return p.stdout
def digest(b):
    return hashlib.sha256(b).hexdigest()
def validate_zip(z):
    assert len(z.namelist()) == len(set(z.namelist()))
    assert z.testzip() is None
def verify_native(z, arch, machine):
    names = {n for n in z.namelist() if n.startswith('lib/')}
    assert names == {'lib/' + arch + '/' + n for n in libs}
    result = {}
    for n in sorted(names):
        b = z.read(n)
        assert b == (lib / arch / Path(n).name).read_bytes()
        assert b[:6] == b'\x7fELF\x01\x01'
        assert struct.unpack_from('<HH',b,16) == (3,machine)
        if machine == 40:
            assert (struct.unpack_from('<I',b,36)[0] >> 24) == 5
        if n.endswith('libunity.so'):
            assert b'5.3.7p4 (316083f083fb)' in b
        result[n] = digest(b)
    return result
def check_alignment(path,z):
    with path.open('rb') as f:
        for info in z.infolist():
            if info.compress_type == zipfile.ZIP_STORED:
                f.seek(info.header_offset+26)
                n,x = struct.unpack('<HH',f.read(4))
                assert (info.header_offset+30+n+x)%4 == 0
if __debug__ is False:
    raise SystemExit('Assertions must be enabled')

import argparse
import io
import ipaddress
import re
import tarfile
from urllib.parse import urlsplit
obb = src.with_suffix('.obb')
apath = 'assets/bin/Data/Managed/'
dll = apath + 'IreExpansion.dll'
settings = 'assets/bin/Data/settings.xml'
base_path = here.parents[1] / 'Ire Phone' / '.runtime' / 'base.txt'
image = 'sha256:3ec95341c2d754bfe8e6c09636809565cd7d08343dd131ef5119afc2dc684252'
def baseurl():
    base = base_path.read_text().strip().rstrip('/')
    u = urlsplit(base)
    assert u.scheme=='http' and u.port and u.hostname and ipaddress.IPv4Address(u.hostname).is_private
    assert u.username is None and u.password is None and not u.query and not u.fragment
    assert re.fullmatch(r'/[a-zA-Z0-9_-]{16,128}',u.path)
    return base
def filehash(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def redirect(apk, base):
    # Offline one-shot compiler. Only the managed assemblies and URLs go to
    # the ephemeral tmpfs. No host path, credentials, or signing key is mounted.
    data=io.BytesIO()
    with tarfile.open(mode='w',fileobj=data) as t:
        def add(name,b):
            info=tarfile.TarInfo(name)
            info.size=len(b)
            t.addfile(info,io.BytesIO(b))
        add('base.txt',base.encode())
        add('Redirect.cs',(here/'Redirect.cs').read_bytes())
        add('Mono.Cecil.dll',(here.parents[1]/'Mono.Cecil.dll').read_bytes())
        for name in apk.namelist():
            if name == dll:
                add(Path(name).name,apk.read(name))
    result=subprocess.run(['docker','run','-i','--rm','--pull=never','--network','none',
              '--cap-drop','ALL','--security-opt','no-new-privileges','--read-only',
              '--tmpfs','/tmp:rw,exec,size=128m,mode=1777','--user','10001:10001',
              '--workdir','/tmp',image,'sh','-ec',
              'tar -xf -; mcs -out:Redirect.exe -r:Mono.Cecil.dll Redirect.cs >&2; mono Redirect.exe >&2; cat result.dll'],
              input=data.getvalue(),stdout=subprocess.PIPE,check=True).stdout
    assert result.startswith(b'MZ') and '10.0.2.2'.encode('utf-16le') not in result
    for suffix in ['/service/serviceCheck','/patch/']:
        assert (base+suffix).encode('utf-16le') in result
    print('Verified both service routes, endpoint constant and round-tripped IL.')
    return result

def align(new,zout):
    new.extra=b''
    if new.compress_type==zipfile.ZIP_STORED:
        delta=(-(zout.fp.tell()+30+len(new.filename.encode())))%4
        if delta:new.extra=struct.pack('<HH',0xfeed,delta)+bytes(delta)
def vst(info):
    return (info.file_size,info.CRC,info.compress_type)
def read_raw(z,info):
    z.fp.seek(info.header_offset)
    header=z.fp.read(30)
    assert header[:4]==b'PK\x03\x04'
    n,x=struct.unpack_from('<HH',header,26)
    assert z.fp.read(n)==info.filename.encode()
    z.fp.read(x)
    raw=z.fp.read(info.compress_size)
    assert len(raw)==info.compress_size
    return raw
def rawfile(zout,f,data):
    f.header_offset=zout.fp.tell()
    f.flag_bits=0
    zout.fp.write(f.FileHeader(False))
    zout.fp.write(data)
    zout.filelist.append(f)
    zout.NameToInfo[f.filename]=f
    zout.start_dir=zout.fp.tell()
    zout._didModify=True

def private_key():
    folder = here / '.signing'
    folder.mkdir(exist_ok=True,mode=0o700)
    key=folder/'phone.jks'
    pw=folder/'keypass'
    if key.exists() != pw.exists():
        raise SystemExit('Incomplete signing key. Restore the original private pair to build updates.')
    if not key.exists():
        password=secrets.token_hex(28)
        with tempfile.TemporaryDirectory(dir=folder) as tmpdir:
            temp=Path(tmpdir)
            (temp/'keypass').write_text(password+'\n')
            env['LANPASS']=password
            try:
                run(jdk/'keytool','-genkeypair','-keystore',temp/'phone.jks','-storetype','JKS',
                    '-storepass:env','LANPASS','-keypass:env','LANPASS','-alias','phone',
                    '-keyalg','RSA','-keysize','2048','-validity','10000',
                    '-dname','CN=Ire Solo private WiFi debug','-noprompt')
                (temp/'phone.jks').rename(key)
                (temp/'keypass').rename(pw)
            finally:
                del env['LANPASS']
    for path in (key,pw):
        assert not path.is_symlink() and path.stat().st_mode & 0o077 == 0
    return key,pw

def signed_apk(bare,signed):
    key,pw = private_key()
    env['LANPASS']=pw.read_text().strip()
    try:
        run(*signer,'sign','--ks',key,'--ks-key-alias','phone','--ks-pass','env:LANPASS',
            '--key-pass','env:LANPASS','--v1-signing-enabled','true','--v2-signing-enabled','true',
            '--v3-signing-enabled','true','--out',signed,bare)
    finally:
        del env['LANPASS']

def embedded_settings(b):
    use=b'<bool name="useObb">True</bool>'
    checksum=b'  <bool name="f838b9a692646840bac702dc8e27a345">True</bool>\r\n'
    assert b.count(use)==b.count(checksum)==1
    return b.replace(use,use.replace(b'True',b'False')).replace(checksum,b'')

def build(merged,base,managed,source_hashes,original_sig,original_badge):
    out = here / ('Ire-LAN-ARMv7-Complete.apk' if merged else 'Ire-LAN-ARMv7.apk')
    print('Building',out.name,flush=True)
    expected={}
    with tempfile.TemporaryDirectory(dir=here) as tmp:
        bare=Path(tmp)/'unsigned.apk'
        signed=Path(tmp)/'signed.apk'
        with zipfile.ZipFile(src) as apk,zipfile.ZipFile(obb) as data,zipfile.ZipFile(bare,'w',allowZip64=False) as z:
            assert len(data.namelist())==11191
            assert not set(apk.namelist()) & set(data.namelist())
            assert all(n.startswith('assets/bin/Data/') for n in data.namelist())
            for source in ([apk,data] if merged else [apk]):
                for info in source.infolist():
                    name=info.filename
                    if name.startswith('META-INF/'): continue
                    new=copy.copy(info)
                    assert name.isascii() and not info.flag_bits & 1
                    content=None
                    if name.startswith('lib/x86/'):
                        new.filename=f'lib/{abi}/'+Path(name).name
                        content=(lib/abi/Path(name).name).read_bytes()
                    elif name==dll:
                        content=managed
                    elif merged and name==settings:
                        content=embedded_settings(apk.read(name))
                    assert new.filename not in expected
                    align(new,z)
                    if content is None:
                        rawfile(z,new,read_raw(source,info))
                    else:
                        z.writestr(new,content)
                    expected[new.filename]=vst(new)
        signed_apk(bare,signed)
        print('Signed',out.name,flush=True)
        sig=run(*signer,'verify','--verbose','--print-certs',signed)
        assert sig.count(': true')>=3
        cert=next(s for s in sig.splitlines() if 'certificate SHA-256' in s)
        assert cert not in original_sig
        badge=run(player/'aapt2','dump','badging',signed)
        assert badge==original_badge.replace("native-code: 'x86'","native-code: 'armeabi-v7a'")
        manifest=run(player/'aapt2','dump','xmltree','--file','AndroidManifest.xml',signed)
        assert 'usesCleartextTraffic(0x010104ec)=true' in manifest and 'android.permission.INTERNET' in manifest
        assert 'networkSecurityConfig' not in manifest
        with zipfile.ZipFile(signed) as z, zipfile.ZipFile(src) as apk, zipfile.ZipFile(obb) as data:
            assert expected=={i.filename:vst(i) for i in z.infolist() if not i.filename.startswith('META-INF/')}
            validate_zip(z)
            check_alignment(signed,z)
            native=verify_native(z,abi,40)
            assert z.read(dll)==managed
            conf=apk.read(settings)
            assert z.read(settings)==(embedded_settings(conf) if merged else conf)
            for name in apk.namelist():
                if name.startswith(('META-INF/','lib/')) or name in [dll,settings]: continue
                assert z.read(name)==apk.read(name)
            if merged:
                for f in data.infolist():
                    assert read_raw(data,f)==read_raw(z,z.getinfo(f.filename))
        assert baseurl()==base
        report=dict(apk=out.name,sha256=filehash(signed),size=signed.stat().st_size,
                    sources=source_hashes,entries=len(expected),assets_from_obb=11191 if merged else 0,
                    package='local.ire.solo',version=132,required_obb=None if merged else 'Android/obb/local.ire.solo/main.132.local.ire.solo.obb',
                    target_sdk=27,abi=abi,elf='ELF32 EM_ARM EABI5',arm_libraries=native,
                    unity='5.3.7p4 (316083f083fb)',signature=sig.splitlines(),certificate=cert,
                    routes=['GET /service/serviceCheck','POST /patch/'],base_sha256=digest(base.encode()),
                    cleartext_http_allowed=True,other_game_files_verified=True,stored_entries_aligned=True,
                    il_verified=True,crc_verified=True,runtime_tested=False)
        signed.replace(out)
        out.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n')
        print('Verified',out.name,report['size'],report['sha256'],flush=True)
        return cert

def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--variant',choices=['standard','complete','both'],default='both')
    opt=args.parse_args()
    hashes={f.name:filehash(f) for f in (src,obb)}
    assert hashes=={'client.apk':'f7c907a7cd145b6391b077d390b6d77c3ad133b7a41e4bc654915cf125c4ae42',
                     'client.obb':'a2745b72c729911707d2a30b9679f356e2b5a79f81d13cced0b6892f565d6415'}
    sig=run(*signer,'verify','--verbose','--print-certs',src)
    badge=run(player/'aapt2','dump','badging',src)
    assert "name='local.ire.solo' versionCode='132'" in badge and "native-code: 'x86'" in badge
    base=baseurl()
    with zipfile.ZipFile(src) as apk:
        validate_zip(apk)
        verify_native(apk,'x86',3)
        managed=redirect(apk,base)
    certs=set()
    for variant in ['standard','complete']:
        if opt.variant in (variant,'both'):
            certs.add(build(variant=='complete',base,managed,hashes,sig,badge))
    assert len(certs)==1

if __name__=='__main__': main()
