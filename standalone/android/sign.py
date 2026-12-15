import os,struct,secrets,tempfile,subprocess,zipfile
from pathlib import Path
here = Path(__file__).resolve().parents[1]
player = here / '.build/player'
jdk = Path(os.environ['JAVA_HOME'])/'bin'
signer = [jdk / 'java', '-jar', player / 'tools/android-10/lib/apksigner.jar']
os.umask(0o077)
env = dict(os.environ, TMPDIR=str(here),
           _JAVA_OPTIONS=f'-XX:-UsePerfData -Duser.home={here} -Djava.io.tmpdir={here}')
def run(*args):
    return subprocess.run(args, text=True, stdout=subprocess.PIPE, cwd=here, env=env, check=True).stdout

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
    key=folder/'ire-slop.jks'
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
                run(jdk/'keytool','-genkeypair','-keystore',temp/'ire-slop.jks','-storetype','JKS',
                    '-storepass:env','LANPASS','-keypass:env','LANPASS','-alias','phone',
                    '-keyalg','RSA','-keysize','2048','-validity','10000',
                    '-dname','CN=ire_slop offline','-noprompt')
                (temp/'ire-slop.jks').rename(key)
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


def verify_icons(apk, badge):
    """Require real launcher bindings and the supplied artwork in each signed outer APK."""
    import re
    densities = {120:'ldpi', 160:'mdpi', 240:'hdpi', 320:'xhdpi', 480:'xxhdpi', 640:'xxxhdpi'}
    icons = {int(d):p for d,p in re.findall(r"^application-icon-(\d+):'([^']+)'", badge, re.M)}
    adaptive = 'res/mipmap-anydpi-v26/app_icon.xml'
    res = run(player/'aapt2','dump','resources',apk)
    with zipfile.ZipFile(here/'inputs/com.tenbirds.ire.apk') as original, zipfile.ZipFile(apk) as result:
        for density, variant in densities.items():
            path = f'res/mipmap-{variant}-v4/app_icon.png'
            assert icons[density] == adaptive and path in res
            assert result.read(path) == original.read(path)
        assert result.read('res/drawable-nodpi-v4/ire_knight.png') == original.read('res/mipmap-xxxhdpi-v4/app_icon.png')
    layers = run(player/'aapt2','dump','xmltree','--file',adaptive,apk)
    assert all(f'E: {name} ' in layers for name in ('adaptive-icon','background','foreground','inset'))
    knight = re.search(r'resource (0x[0-9a-f]+) drawable/ire_knight',res)
    assert knight and '@'+knight.group(1) in layers
    for prefix in ('application:', "launchable-activity: name='local.ire.Launch'"):
        assert any(line.startswith(prefix) and f"icon='{icons[160]}'" in line for line in badge.splitlines())
    xml = run(player/'aapt2','dump','xmltree','--file','AndroidManifest.xml',apk)
    bound = re.findall(r'android:(icon|roundIcon)\([^)]+\)=@(0x[0-9a-f]+)',xml)
    assert sorted(k for k,_ in bound) == ['icon','icon','roundIcon'] and len({v for _,v in bound}) == 1
    print('Verified six original Ire launcher icons, adaptive artwork and round icon binding.')
