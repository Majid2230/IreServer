"""Check the supplied packages and stage only the files the APK builder reads."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
STAGE = HERE/'.build'
PLAYER = STAGE/'player'
GAME = STAGE/'game'
REFS = STAGE/'refs'
MANAGED = HERE/'managed'


def check(path, digest):
    if not path.is_file():
        raise SystemExit(f'Missing required input {path}')
    with path.open('rb') as fh:
        if hashlib.file_digest(fh, 'sha256').hexdigest() != digest:
            raise SystemExit(f'Unexpected SHA-256 for {path}')


def link(src, dest):
    if not src.is_file():
        raise SystemExit(f'Missing input {src}')
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink():
        dest.unlink()
    dest.symlink_to(src.resolve())


def main():
    if not __debug__:
        raise SystemExit('Disable Python optimization so all integrity checks run')
    base = Path(os.environ.get('IRE_BASE', HERE.parent)).resolve()
    src = HERE/'inputs'
    sdk = Path(os.environ['ANDROID_SDK_ROOT']).resolve()
    tools = sdk/'build-tools/29.0.3'
    jdk = Path(os.environ['JAVA_HOME'])/'bin'
    if not all((jdk/n).is_file() for n in ('java', 'javac', 'keytool')):
        raise SystemExit('Set JAVA_HOME to a JDK')
    for name in ('d8.jar', 'apksigner.jar'):
        link(tools/'lib'/name, PLAYER/'tools/android-10/lib'/name)
    link(Path(os.environ.get('AAPT2', sdk/'build-tools/36.0.0/aapt2')), PLAYER/'aapt2')
    link(sdk/'platforms/android-28/android.jar', PLAYER/'sdk28/android-9/android.jar')
    files = json.loads((base/'solo/sha256.json').read_text())
    original = src/'com.tenbirds.ire.apk'
    check(original, 'a9b35c16b458a0fee14722ba1cdfedb5ae01a93d3be8528d6a5fd081cc60af3f')
    link(base/'solo/sha256.json', GAME/'sha256.json')
    link(base/'solo/client.apk', GAME/'client.apk')
    link(src/'main.132.com.tenbirds.ire.obb', GAME/'client.obb')
    for name in ('client.apk', 'client.obb'):
        check(GAME/name, files[name])
    REFS.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(original) as apk:
        # Only the six verified launcher images are needed from the original resources.
        # Build in a fresh directory so stale local artwork cannot enter the resource table.
        with tempfile.TemporaryDirectory(dir=STAGE) as stage:
            for density in ('ldpi', 'mdpi', 'hdpi', 'xhdpi', 'xxhdpi', 'xxxhdpi'):
                entry = f'res/mipmap-{density}-v4/app_icon.png'
                image = Path(stage)/entry
                image.parent.mkdir(parents=True)
                image.write_bytes(apk.read(entry))
            # Android 8+ launchers otherwise shrink legacy icons onto a white tile.
            # The visible mask spans 72 of 108 units. Keep the original art just
            # outside that mask, with a dark backing under its transparent corners.
            art = Path(stage)/'res/drawable-nodpi/ire_knight.png'
            art.parent.mkdir()
            art.write_bytes(apk.read('res/mipmap-xxxhdpi-v4/app_icon.png'))
            adaptive = Path(stage)/'res/mipmap-anydpi-v26/app_icon.xml'
            adaptive.parent.mkdir()
            adaptive.write_text('''<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@android:color/black"/>
    <foreground>
        <inset android:inset="14%" android:drawable="@drawable/ire_knight"/>
    </foreground>
</adaptive-icon>
''')
            subprocess.run([PLAYER/'aapt2', 'compile', '--no-crunch', '--dir', Path(stage)/'res',
                            '-o', Path(stage)/'icons.zip'], check=True)
            (Path(stage)/'icons.zip').replace(STAGE/'icons.zip')
        for entry in apk.namelist():
            path = Path(entry)
            if path.parent.as_posix() == 'assets/bin/Data/Managed' and path.suffix == '.dll':
                (REFS/path.name).write_bytes(apk.read(entry))
        for abi in ('armeabi-v7a', 'x86'):
            libs = PLAYER/'libs'/abi
            libs.mkdir(parents=True, exist_ok=True)
            for name in ('libunity.so', 'libmono.so', 'libmain.so'):
                (libs/name).write_bytes(apk.read('lib/'+abi+'/'+name))
    package = STAGE/'Mono.Cecil.0.11.5.nupkg'
    if not package.is_file():
        tmp = package.with_suffix('.part')
        subprocess.run(['curl', '-fsSL', '--retry', '2',
                        'https://api.nuget.org/v3-flatcontainer/mono.cecil/0.11.5/mono.cecil.0.11.5.nupkg',
                        '-o', tmp], check=True)
        tmp.replace(package)
    check(package, '9cf1706f35b4f209c28da7417608bed7a307621b0f0179c52258af78bc4668d0')
    MANAGED.mkdir(exist_ok=True)
    with zipfile.ZipFile(package) as archive:
        (MANAGED/'Mono.Cecil.dll').write_bytes(archive.read('lib/net40/Mono.Cecil.dll'))
    check(MANAGED/'Mono.Cecil.dll', '71c8b01208ab37a5164f5bacd69054899db9fc00f2da87dbd07dc1ee40fc06a8')
    print('Checked original client, data, Edition 48 APK, compiler inputs and managed references.')


if __name__ == '__main__':
    main()
