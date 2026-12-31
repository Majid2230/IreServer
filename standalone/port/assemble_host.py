"""Build and verify a self-contained Android 12+ arm64-v8a compatibility APK."""
from pathlib import Path
import sys, os, hashlib, tempfile, zipfile, shutil, copy
here=Path(__file__).resolve().parent
root=here.parent
sys.path[:0]=[str(root/'runtime'),str(root/'android')]
import build, sign
sign.signer[0]=here/'deps-build/jdk/Contents/Home/bin/java'
abi='arm64-v8a'
guest=here/'ire-game.apk'
dest=root/'android/ire_slop-105-arm64-v8a.apk'
overlay=root/'runtime/release'/abi
wrapper=here/'deps-build/runtime'
target='dev.armbat.OfflineActivity'
original='com.unity3d.player.UnityPlayerActivity'
manifest=(root/'android/AndroidManifest.xml').read_text().replace(original,target)
manifest=manifest.replace('minSdkVersion="24"','minSdkVersion="31"').replace('targetSdkVersion="28"','targetSdkVersion="35"')
manifest=manifest.replace('android:versionCode="309"','android:versionCode="310"').replace('</application>','''    <uses-library android:name="org.apache.http.legacy" android:required="false"/>
        <meta-data android:name="armbat.container" android:value="1"/>
    </application>''')
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(z,name,src):
    assert name not in z.NameToInfo, name
    info=zipfile.ZipInfo(name,(2000,1,1,0,0,0))
    info.external_attr=0o100644<<16
    info.file_size=src.stat().st_size
    if src.suffix not in ('.apk','.dex','.png','.imy','.zip'):info.compress_type=zipfile.ZIP_DEFLATED
    sign.align(info,z)
    if src.suffix=='.so':build.check_elf(src.read_bytes(),abi)
    with src.open('rb') as f,z.open(info,'w') as out:shutil.copyfileobj(f,out,1024*1024)
def assemble(t):
    guest_sha=sha(guest)
    assert guest_sha==(here/'ire-game.sha256').read_text().strip()
    src=t/'Launch.java'
    launcher=(root/'Launch.java').read_text().replace(original,target)
    launcher=launcher.replace("        hideBars();", """        android.view.WindowManager.LayoutParams params = getWindow().getAttributes();
        params.layoutInDisplayCutoutMode = android.view.WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
        getWindow().setAttributes(params);
        hideBars();""",1)
    launcher=launcher.replace("boolean wide = getResources().getDisplayMetrics().widthPixels >\n            1.97f * getResources().getDisplayMetrics().heightPixels;", """android.util.DisplayMetrics panel = new android.util.DisplayMetrics();
        getWindowManager().getDefaultDisplay().getRealMetrics(panel);
        boolean wide = panel.widthPixels > 1.97f * panel.heightPixels;""")
    assert 'getRealMetrics' in launcher
    src.write_text(launcher)
    data=(overlay/'assets/ire-data.zip').read_bytes()
    assert (root/'backend/release/ire-data.zip').read_bytes()==data
    build.dex(t/'app',t,src,data)
    assert target.encode() in (t/'app/classes2.dex').read_bytes()
    dex=sorted((here/'host/build/dex').glob('classes*.dex'))
    assert len(dex)>=1
    code=b''.join(d.read_bytes() for d in dex)
    assert b'Ldev/armbat/OfflineActivity;' in code and guest_sha.encode() in code
    (t/'AndroidManifest.xml').write_text(manifest)
    sign.run(sign.player/'aapt2','link','-I',here/'deps-build/android.jar','--manifest',t/'AndroidManifest.xml','-o',t/'link.apk',root/'.build/icons.zip')
    print('Packaging',flush=True)
    with zipfile.ZipFile(t/'link.apk') as res,zipfile.ZipFile(t/'unsigned.apk','w',allowZip64=False) as output:
        for f in res.infolist():
            entry=copy.copy(f)
            sign.align(entry,output)
            output.writestr(entry,res.read(f))
        put(output,'classes.dex',t/'app/classes2.dex')
        for i,d in enumerate(dex,2):put(output,f'classes{i}.dex',d)
        for part in [overlay,wrapper]:
            for p in sorted(part.rglob('*')):
                if not p.is_file() or p.name=='classes2.dex' or p.name.startswith('.'):continue
                n=p.relative_to(part).as_posix()
                assert n.startswith(('assets/','lib/'+abi+'/')),n
                put(output,n,p)
        for image in ('start-wide.png','start-phone.png'): put(output,'assets/'+image,root/'android'/image)
        put(output,'assets/ire-unity.dex',here/'host/build/assets/ire-unity.dex')
        put(output,'assets/ire-game.apk',guest)
        assert all(s in output.namelist() for s in ['assets/guestplatform.dex','lib/arm64-v8a/libarmbat_jni.so','lib/arm64-v8a/libguestsdk.so','assets/licenses/armbat/LICENSE.txt'])
    print('Signing',flush=True)
    apk=t/'signed.apk'
    sign.signed_apk(t/'unsigned.apk',apk)
    check=sign.run(*sign.signer,'verify','--min-sdk-version','24','--verbose','--print-certs',apk)
    print(check[:390])
    assert 'v2 scheme (APK Signature Scheme v2): true' in check and 'v3 scheme (APK Signature Scheme v3): true' in check
    badging=sign.run(sign.player/'aapt2','dump','badging',apk)
    print('\n'.join(i for i in badging.splitlines() if i.startswith(('package:','native-code:','launchable-activity:','targetSdkVersion','sdkVersion','uses-permission:'))))
    assert "name='local.ire.slop'" in badging and "native-code: 'arm64-v8a'" in badging
    sign.verify_icons(apk, badging)
    with zipfile.ZipFile(apk) as package:
        with package.open('assets/ire-game.apk') as inner:assert hashlib.file_digest(inner,'sha256').hexdigest()==guest_sha
    print(sha(apk),apk.stat().st_size,dest.name)
    apk.replace(dest)
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=here) as tmp:assemble(Path(tmp))
