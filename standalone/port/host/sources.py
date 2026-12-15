"""Assemble a fixed private guest using the Apache-licensed Armbat runtime source."""
from pathlib import Path
from hashlib import sha256
import shutil,re,sys
here=Path(__file__).resolve().parent
raw=here.parent/'armbat-master'
up=raw/'app/src/main/java/dev/armbat'
out=here/('review/staged' if sys.argv[1:]==['review/staged'] else 'src')
out.mkdir(exist_ok=True)

def omit(s, spans):
    lines=s.splitlines(True)
    for a,b,extra in sorted(spans,reverse=True):
        lines[a-1:b]=[extra+'\n'] if extra else []
    return ''.join(lines)

def one(src):
    name=src.name
    text=src.read_text()
    if name=='GuestLauncher.kt':
        assert sha256(src.read_bytes()).hexdigest()=='316bfb2f57a2ad237e65515a0f606806df37b2f0736b4d0a33bda296d071b417'
        text=omit(text,[
            # Only the bundled Unity game and the runtime shim are loaded.
            (107,143,'        fun owns(type: Class<*>): Boolean = type.classLoader === this'),
            (162,184,'            return super.loadClass(name, resolve)'),
            (229,229,'                dexPath.split(File.pathSeparatorChar).map { File(it) }'),
            (255,285,''),
            (663,695,'''        override fun getFilesDir(): File =
            guestDirectory(File(GuestStorage.dataDir(guestPackage), "files"), baseContext.filesDir)'''),
            (937,937,''),(942,942,''),
            (1446,1450,''),(1463,1473,''),
            (1662,1684,'''            startGuestActivity(intent, requestCode)
            return null'''),
            (1733,1737,'''        require(archivePackage == GuestStorage.PACKAGE && name == GuestStorage.ACTIVITY)
        GuestStorage.ensure(archivePackage)'''),
            (1851,1920,''),
            (1940,1969,''),
            (2035,2052,''),
            (2078,2095,'''        val application = guestApplication(prepared, context)'''),
            (2901,2900,'''        require(apkPath == GuestStorage.game().absolutePath)'''),
            (3179,3189,''),(3208,3238,''),(3261,3261,''),
            (3863,4141,'''    private fun guestApplication(prepared: Prepared, context: GuestContext): Application {
        require(prepared.archiveInfo?.className.isNullOrEmpty())
        val application = Application()
        attachBaseContext(application, context)
        context.guestApplication = application
        application.onCreate()
        return application
    }'''),(4213,4215,'')])
        text = text.replace('androidx.core.view.WindowCompat.setDecorFitsSystemWindows(host.window, false)','host.window.setDecorFitsSystemWindows(false)').replace('androidx.core.view.WindowCompat.getInsetsController(host.window, frame)','host.window.insetsController!!').replace('androidx.core.view.WindowInsetsCompat.', 'android.view.WindowInsets.').replace('androidx.core.view.WindowInsetsControllerCompat.','android.view.WindowInsetsController.')
        # Android 12–16 Dialog requires the framework WindowManagerImpl. Keep
        # Activity and Context on the same real, token-bearing manager.
        old='guestWindowManager(session.screen.display.display)\n                ?: window.windowManager'
        assert old in text
        text=text.replace(old,'host.windowManager').replace('guestWindowManager ?: super.getSystemService(name)','super.getSystemService(name)')
    if name=='GuestImage.kt':
        text = omit(text,[(96,209,'')])
    if name=='GuestNatives.kt':
        assert sha256(src.read_bytes()).hexdigest()=='499b6d02235710cf183b2af0695c111896c71322756c84d572009de062a4e506'
        text=omit(text,[(60,72,''),(122,233,'''    @JvmStatic
    fun stageLibrary(path: String): String = path''')])
    if name=='GuestPendingIntents.kt':
        text=text.replace('MainActivity::class.java.packageName','"local.ire.slop"').replace('MainActivity::class.java.name','OfflineActivity::class.java.name')
    if name=='GuestNetwork.kt':
        text=text.replace('prefs(context).getBoolean("$KEY.$packageName", true)','false')
    text=re.sub(r'host\.getString\(R\.string\.([a-z_]+)(, [A-Za-z.]+)?\)',lambda m:'"'+m[1].replace('_',' ').capitalize()+'"',text)
    (out/name).write_text('// Armbat 0.2.1, Apache License 2.0. Adapted for the bundled offline game.\n'+text)

exclude={'GuestActivity.kt','GuestData.kt','GuestService.kt','GuestPermissions.kt','GuestBundles.kt','GuestStorage.kt'}
for f in sorted(up.iterdir()):
    if (f.name.startswith('Guest') or f.stem in ('ArmbatLog','ArchiveComponents','ApkResources','ApkManifest')) and f.name not in exclude:
        one(f)
shutil.copyfile(here/'storage.kt',out/'PrivateStorage.kt')
shutil.copyfile(here/'offline.kt',out/'OfflineActivity.kt')
for name in ('LICENSE','NOTICE'):
    shutil.copyfile(raw/name,here/('ARMBAT-'+name))
apk=here.parent/'ire-game.apk'
if not apk.is_file():
    raise SystemExit('Waiting for the signed private game')
with apk.open('rb') as file:
    digest=sha256()
    for chunk in iter(lambda:file.read(1024*1024),b''):
        digest.update(chunk)
if digest.hexdigest() != (here.parent / 'ire-game.sha256').read_text().strip().split()[0]: raise SystemExit('Wrong game SHA-256')
(out/'GameInfo.kt').write_text('package dev.armbat\ninternal const val GAME_DIGEST = "'+digest.hexdigest()+'"\ninternal const val GAME_BYTES = '+str(apk.stat().st_size)+'L\n')
print('Pinned guest',digest.hexdigest(),apk.stat().st_size)
