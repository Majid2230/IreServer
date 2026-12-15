from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess,hashlib,zipfile,sys
ROOT=Path(__file__).resolve().parent
downloads=ROOT/'maven'
downloads.mkdir(exist_ok=True)
def run(url,dest):
 if dest.is_file():return
 tmp=dest.with_suffix(dest.suffix+'.part')
 subprocess.run(['curl','-fSsL','--max-time','200','--retry','2','-o',tmp,url],check=True)
 tmp.rename(dest)
def maven(dep):
 g,a,v=dep.split(':')
 base=('https://dl.google.com/android/maven2/' if g.startswith(('com.android','androidx')) else 'https://repo.maven.apache.org/maven2/')
 url=base+g.replace('.','/')+'/'+a+'/'+v+'/'+a+'-'+v+'.jar'
 dest=downloads/(a+'.jar')
 run(url,dest)
 checksum=subprocess.check_output(['curl','-fSsL','--retry','2',url+'.sha1']).decode().strip().split()[0]
 assert hashlib.sha1(dest.read_bytes()).hexdigest()==checksum,dep
 print(dep,dest.stat().st_size,flush=True)
def jdk():
 p=ROOT/'jdk17.tgz'
 run('https://corretto.aws/downloads/resources/17.0.21.1.2/amazon-corretto-17.0.21.1.2-macosx-aarch64.tar.gz',p)
 assert hashlib.sha256(p.read_bytes()).hexdigest()=='111f743800958e4b013f46a53c7f86dd43a0815a0ca8407a52ed699d2d855b60'
 (ROOT/'jdk').mkdir(exist_ok=True)
 subprocess.run(['tar','xzf',p,'--strip-components=1','-C',ROOT/'jdk'],check=True)
 print('JDK ready',flush=True)
def android():
 p=ROOT/'api36.zip'
 run('https://dl.google.com/android/repository/platform-36_r02.zip',p)
 assert hashlib.sha256(p.read_bytes()).hexdigest()=='37607369a28c5b640b3a7998868d45898ebcb777565a0e85f9acf36f29631d2e'
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  for f in z.namelist():
   if f.endswith('/android.jar') or f.endswith('/core-for-system-modules.jar'):(ROOT/Path(f).name).write_bytes(z.read(f))
 print('Android ready',flush=True)
dependencies=['org.jetbrains.kotlin:'+nm+':2.3.0' for nm in ('kotlin-compiler-embeddable','kotlin-daemon-embeddable','kotlin-stdlib','kotlin-script-runtime')]+['org.jetbrains.kotlin:kotlin-reflect:1.6.10','org.jetbrains.kotlinx:kotlinx-coroutines-core-jvm:1.8.0','org.jetbrains:annotations:23.0.0','com.android.tools.smali:smali-dexlib2:3.0.3','com.google.guava:guava:32.0.1-android','com.google.guava:failureaccess:1.0.1','com.google.code.findbugs:jsr305:3.0.2','com.android.tools:r8:9.6.2']
with ThreadPoolExecutor(10)as ex:
 futures=[ex.submit(jdk),ex.submit(android)]+[ex.submit(maven,it) for it in dependencies]
 for f in futures:
  f.result()
