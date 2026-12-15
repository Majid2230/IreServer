from pathlib import Path
import zipfile,hashlib,json,re,subprocess
root=Path(__file__).resolve().parent
meta=json.loads((root.parent/'latest.json').read_text())
assert meta['tag_name']=='v0.2.1'
apk=root/'armbat.apk'
url='https://github.com/dima-xd/armbat/releases/download/v0.2.1/armbat-0.2.1-8.apk'
assert meta['assets'][0]['browser_download_url']==url
if not apk.is_file():
 subprocess.run(['curl','-fsSL','--retry','2','--max-time','110','-o',apk,url],check=True)
assert 'sha256:'+hashlib.sha256(apk.read_bytes()).hexdigest()==meta['assets'][0]['digest']=='sha256:958467958ff225eb72f5bd559704eb77c3925d4448fc63dd2f8dbc8b22747c89'

out=root/'runtime'
src=root.parent/'armbat-master'
files=['lib/arm64-v8a/libarmbat_jni.so','lib/arm64-v8a/libguestsdk.so','assets/guestplatform.dex']
def emit(name,data):
 path=out/name
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_bytes(data)
 print(name,len(data),hashlib.sha256(data).hexdigest())
with zipfile.ZipFile(apk) as z:
 assert z.testzip() is None
 for name in files:
  data=z.read(name)
  if name.endswith('.so'):
   assert data[:6]==b'\x7fELF\x02\x01' and int.from_bytes(data[18:20],'little')==183
  else:assert data.startswith(b'dex\n')
  emit(name,data)
for name,dest in [('LICENSE','LICENSE'),('NOTICE','NOTICE'),('runtime/sysroot/NOTICE','BIONIC-NOTICE')]:
 emit('assets/licenses/armbat/'+dest+'.txt',(src/name).read_bytes())
data=(out/files[0]).read_bytes()
exports=sorted(set([x.decode() for x in re.findall(rb'Java_dev_armbat_[A-Za-z0-9_]+',data)]))
(root/'jni.txt').write_text('\n'.join(exports)+'\n')
assert 'Java_dev_armbat_GuestNatives_loadArchive' in exports
print('Exports',len(exports))
