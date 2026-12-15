"""Single Unity client adapter for private offline play. No third-party app browser."""
from pathlib import Path
from hashlib import sha256
from collections import defaultdict
import json,re,shutil
here=Path(__file__).resolve().parent
src=here/'staged'
out=here/'src'
out.mkdir(exist_ok=True)
for f in out.iterdir():
    if f.suffix in ('.kt','.java'):f.unlink()

def edit(source,*items):
    lines=source.splitlines(True)
    for first,last,code in sorted(items,reverse=True):
        lines[first-1:last]=[code+'\n'] if code else []
    return ''.join(lines)

for name in ('ApkManifest.kt','ApkResources.kt','ArchiveComponents.kt','GameInfo.kt','GuestAudio.kt','GuestDisplay.kt','GuestPresent.kt','PrivateStorage.kt'):
    shutil.copyfile(src/name,out/name)
shutil.copyfile(here/'PrivateGame.kt',out/'PrivateGame.kt')
activity=(src/'OfflineActivity.kt').read_text()
activity=activity.replace('        GuestDexRuntime.initialize(applicationContext)\n','').replace('        GuestPendingIntents.host = applicationContext\n','')
activity=activity.replace('        super.onCreate(state)', """        super.onCreate(state)
        window.attributes = window.attributes.apply {
            layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
        }
        window.setDecorFitsSystemWindows(false)""")
(out/'OfflineActivity.kt').write_text(activity)
natives=edit((src/'GuestNatives.kt').read_text(),(77,111,''))
(out/'GuestNatives.kt').write_text(natives)
package=edit((src/'GuestPackageManager.java').read_text(), (55,56,''),(61,61,'                        String hostPackage) {'), (63,63,''),(168,171,''))
(out/'GuestPackageManager.java').write_text(package)
s=(src/'GuestLauncher.kt').read_text()
assert sha256(s.encode()).hexdigest()=='c0fe467a420bd3bcb82f294066623a9f7f580a87e709b803a4717a3acbfef987'
s=edit(s,
    (44,46,''),
    (155,195,'''        // The JNI table is generated and checked against the pinned Unity DEX at build time.
        fun nativeSignatures(descriptor:String):Array<String> = gameSignatures(descriptor)'''),
    (213,237,''),(264,264,''),(270,320,''),(342,414,''),(528,533,''),
    (700,810,'''        override fun bindService(service: Intent, conn: ServiceConnection, flags:Int):Boolean = false
        override fun unbindService(conn: ServiceConnection) {}
        override fun startService(service: Intent): ComponentName? = null
        override fun startForegroundService(service: Intent): ComponentName? = null
        override fun stopService(service: Intent): Boolean = false'''),
    (870,964,''),
    (1700,1708,'''        GuestNatives.network(false)
        GuestNatives.imageEnhance(0, "")'''),
    (2149,2151,'        // Dialog needs a real WindowManagerImpl with the Activity token on Android 12 through 16.'),
    (2872,2872,''),(3271,3344,''),(3660,3669,''))
s=s.replace('val panel = host.resources.displayMetrics\n        val ratio = maxOf(panel.widthPixels, panel.heightPixels).toFloat() /\n            minOf(panel.widthPixels, panel.heightPixels)\n        val wide = (short * ratio).toInt()', '''val panel = host.windowManager.currentWindowMetrics.bounds
        val ratio = maxOf(panel.width(), panel.height()).toFloat() /
            minOf(panel.width(), panel.height()).coerceAtLeast(1)
        val wide = ((short * ratio + 1).toInt() / 2) * 2''')
assert 'val panel = host.windowManager.currentWindowMetrics.bounds' in s
s=s.replace('val attributes = window.attributes\n        attributes.flags', 'val attributes = window.attributes\n        attributes.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS\n        attributes.flags')
(out/'GuestLauncher.kt').write_text(s)
table=defaultdict(list)
for line in (here/'build/signatures').read_text().splitlines():
    desc,sig=line.split('\t')
    table[desc].append(sig)
digest=lambda p:sha256(p.read_bytes()).hexdigest()
quote=lambda s:json.dumps(s).replace('$','\\$')
with (out/'GameSignatures.kt').open('w') as o:
    print('package dev.armbat',file=o)
    print('internal const val PLATFORM_SHA = "' + digest(here/'../../deps-build/runtime/assets/guestplatform.dex')+'"',file=o)
    print('internal const val UNITY_SHA = "'+digest(here/'build/assets/ire-unity.dex')+'"',file=o)
    print('internal fun gameSignatures(descriptor:String):Array<String> = when (descriptor) {',file=o)
    for key,values in table.items():
        print('    '+quote(key)+' -> arrayOf('+','.join(map(quote,values))+')',file=o)
    print('    else -> emptyArray()\n}',file=o)
