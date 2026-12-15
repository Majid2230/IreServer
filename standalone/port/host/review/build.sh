#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
HERE="$PWD"
DEPS="$(cd ../../deps-build; pwd)"
export JAVA_HOME="$DEPS/jdk/Contents/Home"
export JAVA_TOOL_OPTIONS="-XX:-UsePerfData -Duser.home=$HERE/build -Djava.io.tmpdir=$HERE/build"
export PATH="$JAVA_HOME/bin:$PATH"
mkdir -p build/compiler build/dex build/assets
python3 ../sources.py review/staged
unzip -p ../../ire-game.apk classes.dex >build/Unity.dex
javac --release 17 -cp "$DEPS/maven/*" -d build/compiler UnityDex.java
java -cp "build/compiler:$DEPS/maven/*" UnityDex build/Unity.dex build/assets/ire-unity.dex "$DEPS/runtime/assets/guestplatform.dex" build/signatures
python3 reduce.py
bash "$DEPS/compile.sh" "$HERE/src" "$HERE/../stubs" "$HERE/build"
java -Xmx1400m -cp "$DEPS/maven/r8.jar" com.android.tools.r8.D8 --release --min-api 31 --lib "$DEPS/android.jar" --classpath build/compileOnly.jar --output build/dex build/host.jar "$DEPS/maven/kotlin-stdlib.jar"
ls -lh build/assets build/dex
