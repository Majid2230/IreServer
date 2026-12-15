"""Create a single-ABI APK overlay with CPython 3.11 and a private offline service."""
import ast, argparse, hashlib, io, json, os, shutil, struct, subprocess, tempfile, zipfile
from pathlib import Path
from acquire import version,python,abis,deps

here=Path(__file__).resolve().parent
proj=here.parent
player=proj/'.build/player'
jdk=Path(os.environ['JAVA_HOME'])/'bin'
android=player/'sdk28/android-9/android.jar'
d8=player/'tools/android-10/lib/d8.jar'
java_jar=deps/f'chaquopy_java-{version}.jar'
bootstrap={'_bz2','_ctypes','_datetime','_lzma','_random','_sha512','_struct','binascii','math','mmap','zlib'}
def run(*argv, cwd=here):
    env=dict(os.environ, JAVA_HOME=str(jdk.parent), TMPDIR=str(cwd), _JAVA_OPTIONS=f'-XX:-UsePerfData -Duser.home={cwd} -Djava.io.tmpdir={cwd}')
    subprocess.run(argv,env=env,cwd=cwd,check=True)
def check_elf(b,abi):
    assert b[:4]==b'\x7fELF' and b[5]==1
    assert (b[4],int.from_bytes(b[18:20],'little'))=={'x86':(1,3),'armeabi-v7a':(1,40),'arm64-v8a':(2,183)}[abi]
def write(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(b)
def jar(files):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        for name,b in sorted(files.items()):
            info=zipfile.ZipInfo(name,(1980,2,1,0,0,0))
            info.external_attr=0o100644<<16
            z.writestr(info,b,zipfile.ZIP_DEFLATED)
    return out.getvalue()
def python_deps():
    folders=['flask','jinja2','markupsafe','werkzeug','blinker','click','itsdangerous','waitress']
    files={}
    for nm in folders:
        dep=proj/'.build/purelib'
        (metadata,)=dep.glob(nm+'-*.dist-info')
        for sub in (dep/nm,metadata):
            for p in sorted(sub.rglob('*')):
                if p.is_file() and (p.suffix=='.py' or p.name in ('METADATA','WHEEL','LICENSE.txt','LICENSE')):
                    if p.suffix=='.py':
                        ast.parse(p.read_bytes(),filename=p.name,feature_version=(3,11))
                    files[p.relative_to(dep).as_posix()]=p.read_bytes()
        assert nm+'/__init__.py' in files
    return files
def assets(abi,dst,entry):
    assets=dst/'assets/chaquopy'
    libs=dst/'lib'/abi
    src=deps/f'target-{python}-{abi}.zip'
    split={}
    native=assets/'bootstrap-native'/abi
    found=set()
    with zipfile.ZipFile(src) as z:
        for item in z.namelist():
            if not item.endswith('.so'):continue
            data=z.read(item)
            check_elf(data,abi)
            mod=Path(item).name
            module=mod.split('.')[0]
            if item.startswith(f'jniLibs/{abi}/'):
                write(libs/mod,data)
            elif item.startswith(f'lib-dynload/{abi}/'):
                if module in bootstrap:
                    write(native/mod,data)
                    found.add(module)
                else:split[mod]=data
    assert found==bootstrap, bootstrap-found
    for name,path in [('chaquopy',native/'java/chaquopy.so'),('libchaquopy_java',libs/'libchaquopy_java.so')]:
        b=(deps/f'{name}-{version}-3.11-{abi}.so').read_bytes()
        check_elf(b,abi)
        write(path,b)
    for name in ('crypto_python','ssl_python','sqlite3_python','crypto_chaquopy','ssl_chaquopy','sqlite3_chaquopy','python3','python3.11','chaquopy_java'):
        assert (libs/('lib'+name+'.so')).exists()
    with zipfile.ZipFile(deps/f'gradle-{version}-sources.jar') as z:
        write(assets/'cacert.pem',z.read('com/chaquo/python/cacert.pem'))
    write(assets/'stdlib-common.imy',(deps/f'target-{python}-stdlib-pyc.zip').read_bytes())
    write(assets/'bootstrap.imy',(deps/f'bootstrap-{version}-3.11.imy').read_bytes())
    write(assets/f'stdlib-{abi}.imy',jar(split))
    write(assets/'requirements-common.imy',jar(python_deps()))
    write(assets/f'requirements-{abi}.imy',jar({}))
    ast.parse(entry.read_bytes(),feature_version=(3,11))
    app={'ire_offline.py':entry.read_bytes()}
    write(assets/'app.imy',jar(app))
    files={p.relative_to(assets).as_posix():hashlib.sha1(p.read_bytes()).hexdigest()
           for p in sorted(assets.rglob('*')) if p.is_file()}
    write(assets/'build.json',json.dumps(dict(python_version='3.11',assets=files,extract_packages=[]),indent=2).encode())
def dex(dst,temp,launcher,data):
    fingerprint=hashlib.sha256(data)
    nums=','.join(str((i+128)%256-128) for i in fingerprint.digest())
    info=temp/'BundleInfo.java'
    info.write_text('package local.ire; final class BundleInfo { static final long SIZE = %dL; static final String ID = "%s"; static final byte[] SHA256 = new byte[]{%s}; }\n'%(len(data),fingerprint.hexdigest(),nums))
    java=temp/'classes'
    java.mkdir()
    run(jdk/'javac','-g:none','-source','8','-target','8','-encoding','UTF-8','-bootclasspath',android,'-cp',java_jar,'-d',java,here/'IreApp.java',info,launcher,cwd=temp)
    run(jdk/'java','-cp',d8,'com.android.tools.r8.D8','--release','--min-api','24','--lib',android,'--output',temp,java_jar,*sorted(java.rglob('*.class')),cwd=temp)
    dex=(temp/'classes.dex').read_bytes()
    assert b'Llocal/ire/IreApp;' in dex and b'Lcom/chaquo/python/Python;' in dex
    write(dst/'classes2.dex',dex)
def build(abi):
    for line in (deps/'SHA256SUMS').read_text().splitlines():
        sha,name=line.split()
        assert hashlib.sha256((deps/name).read_bytes()).hexdigest()==sha,name
    target=here/'release'/abi
    with tempfile.TemporaryDirectory(prefix='temp-',dir=here) as td:
        temp=Path(td)
        dst=temp/'overlay'
        backend=proj/'backend'
        launcher=proj/'Launch.java'
        data=(backend/'release/ire-data.zip').read_bytes()
        with zipfile.ZipFile(io.BytesIO(data)) as z:assert z.testzip() is None
        write(dst/'assets/ire-data.zip',data)
        assets(abi,dst,backend/'ire_offline.py')
        dex(dst,temp,launcher,data)
        if target.exists():shutil.rmtree(target)
        target.parent.mkdir(exist_ok=True)
        dst.rename(target)
    print('Ready',abi,target,sum(p.stat().st_size for p in target.rglob('*') if p.is_file()),flush=True)
    return target
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('abi',choices=abis)
    args=p.parse_args()
    build(args.abi)
