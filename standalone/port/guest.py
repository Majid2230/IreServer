from pathlib import Path
import os,sys,zipfile,copy,hashlib
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'android'))
import sign
root=here.parent
prefix='assets/bin/Data/'
manifest=(root/'src/tools/AndroidManifest.xml').read_text().replace('local.ire.solo','local.ire.slop.game').replace('Ire Solo','ire_slop').replace('android:minSdkVersion="19"','android:minSdkVersion="24"')
manifest='\n'.join(line for line in manifest.splitlines() if 'READ_EXTERNAL_STORAGE' not in line)
(here/'AndroidManifest.xml').write_text(manifest)
sign.run(sign.player/'aapt2','link','-I',sign.player/'sdk28/android-9/android.jar','--manifest',here/'AndroidManifest.xml','-o',here/'linked.apk')
with zipfile.ZipFile(here/'linked.apk') as res,zipfile.ZipFile(root/'android/ire_slop-105-armeabi-v7a.apk') as src,zipfile.ZipFile(here/'game-unsigned.apk','w',allowZip64=False) as output:
 for f in res.infolist():
  entry=copy.copy(f)
  sign.align(entry,output)
  output.writestr(entry,res.read(f))
 for f in src.infolist():
  n=f.filename
  if not (n.startswith(prefix) or n=='classes.dex' or n in ('lib/armeabi-v7a/libmono.so','lib/armeabi-v7a/libmain.so','lib/armeabi-v7a/libunity.so')):continue
  temp=copy.copy(f)
  sign.align(temp,output)
  sign.rawfile(output,temp,sign.read_raw(src,f))
 assert len([k for k in output.namelist() if k.startswith('lib/')])==3
 assert 'classes2.dex' not in output.namelist()
 assert 'local.ire.IreApp'.encode('utf-16le') in src.read(prefix+'Managed/IreExpansion.dll')
 assert (root/'managed/IreExpansion.dll').read_bytes()==src.read(prefix+'Managed/IreExpansion.dll')
 assert 'classes.dex' in output.namelist()
final=here/'ire-game.apk'
sign.signed_apk(here/'game-unsigned.apk',here/'game-staged.apk')
check=sign.run(*sign.signer,'verify','--verbose','--print-certs',here/'game-staged.apk')
assert 'v2 scheme (APK Signature Scheme v2): true' in check
assert "name='local.ire.slop.game'" in sign.run(sign.player/'aapt2','dump','badging',here/'game-staged.apk')
(here/'game-staged.apk').replace(final)
with final.open('rb') as fh:digest=hashlib.file_digest(fh,'sha256').hexdigest()
(here/'ire-game.sha256').write_text(digest+'\n')
print('Guest game verified',digest,final.stat().st_size)
