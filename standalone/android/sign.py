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

