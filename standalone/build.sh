#!/bin/bash
# Run from a clean checkout containing the Edition 48 files in the parent.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
export IRE_BASE="${IRE_BASE:-$PWD/..}"
mode="${1:-arm64-v8a}"
case "$mode" in
    check|x86|armeabi-v7a|arm64-v8a|all) ;;
    *) echo 'Use check, x86, armeabi-v7a, arm64-v8a or all' >&2; exit 2 ;;
esac
case "$PWD" in *" "*) echo 'Use a build directory without spaces for the JVM tools' >&2; exit 2;; esac
python3 -B -c 'import sys; assert __debug__ and (3,11) <= sys.version_info[:2] <= (3,12)'
python3 -B prepare.py --root "$IRE_BASE"
python3 -B src/tools/build_expansion.py baked105 105
python3 -B backend/pack.py baked105
python3 -B backend/test_offline.py
if [[ "$mode" = check ]]; then exit; fi
python3 -B inputs.py
bash controls/build.sh
if [[ ! -d .build/purelib ]]; then
    python3 -B -m pip install --no-compile --no-deps --target .build/purelib -r runtime/requirements.txt
fi
if [[ ! -f runtime/deps/chaquopy_java-17.2.0.jar ]]; then python3 -B runtime/acquire.py; fi
direct_build() {
    python3 -B runtime/build.py "$1"
    python3 -B android/assemble.py "$1"
    python3 -B backend/check_package.py "android/ire_slop-105-$1.apk"
    python3 -B controls/check_scenes.py "android/ire_slop-105-$1.apk" baked105/expansion/Map.cs
    python3 -B controls/check_campaign.py "android/ire_slop-105-$1.apk"
}
if [[ "$mode" = all || "$mode" = x86 ]]; then direct_build x86; fi
if [[ "$mode" != x86 ]]; then direct_build armeabi-v7a; fi
if [[ "$mode" = all || "$mode" = arm64-v8a ]]; then
    python3 -B port/upstream.py
    if [[ ! -f port/deps-build/maven/r8.jar || ! -f port/deps-build/android.jar || ! -x port/deps-build/jdk/Contents/Home/bin/java ]]; then
        python3 -B port/deps-build/fetch.py
    fi
    python3 -B port/deps-build/runtime.py
    (cd port/deps-build && shasum -a 256 -c SHA256SUMS)
    python3 -B runtime/build.py arm64-v8a
    python3 -B port/guest.py
    bash port/host/build.sh
    python3 -B port/deps-build/verify_jni.py
    python3 -B port/assemble_host.py
    python3 -B port/host/review/check.py android/ire_slop-105-arm64-v8a.apk
    python3 -B backend/check_package.py android/ire_slop-105-arm64-v8a.apk
    python3 -B controls/check_scenes.py android/ire_slop-105-arm64-v8a.apk baked105/expansion/Map.cs
    python3 -B controls/check_campaign.py android/ire_slop-105-arm64-v8a.apk
fi
