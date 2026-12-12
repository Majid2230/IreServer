"""Assemble our Android player, retaining only supplied game content from the source APK."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import shutil,sys
from local_apk import write

def build(sdk,game,private,managed,dst):
    base=sdk/'baseplayer.apk'
    shutil.copyfile(sdk/'template.apk',base)
    runtime=sdk/'runtime/TargetSupport.pkg.tmp/Payload/Variations/mono/Release/Libs/x86'
    with ZipFile(base,'a',compression=ZIP_DEFLATED) as out, ZipFile(game) as source:
        out.write(sdk/'classes.dex','classes.dex')
        for lib in ('libmain.so','libmono.so','libunity.so'):
            out.write(runtime/lib,'lib/x86/'+lib)
        for ent in source.infolist():
            if ent.filename.startswith('assets/bin/Data/') and not ent.is_dir():
                out.writestr(ent.filename,source.read(ent),compress_type=ent.compress_type)
    write(base,private,managed,dst)

if __name__=='__main__':build(*map(Path,sys.argv[1:]))
