#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
root="$PWD"
export JAVA_HOME="$root/jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:$PATH"
export JAVA_TOOL_OPTIONS="-XX:-UsePerfData -Duser.home=$root -Djava.io.tmpdir=$root"
src="${1:-$root/../host/src}"
stubs="${2:-$root/../host/stubs}"
out="${3:-$root/build}"
mkdir -p "$out"
scratch=$(mktemp -d "$root/.classes.XXXXXXXX")
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/stubs" "$scratch/classes"
cpfiles="$root/android.jar:$root/maven/kotlin-stdlib.jar:$root/maven/guava.jar:$root/maven/annotations.jar:$root/maven/smali-dexlib2.jar:$root/maven/jsr305.jar:$root/maven/failureaccess.jar"
if [[ -d "$stubs" ]]; then
 find "$stubs" -name '*.java'
fi > "$scratch/stubfiles"
find "$root/../armbat-master/app/stubs" -name '*.java' >> "$scratch/stubfiles"
javac -nowarn -encoding UTF-8 --release 17 -cp "$cpfiles" -d "$scratch/stubs" @"$scratch/stubfiles"
cpfiles="$cpfiles:$scratch/stubs"
find "$src" \( -name '*.kt' -o -name '*.java' \) |sort > "$scratch/sources"
echo "Compiling $(wc -l < "$scratch/sources") files in $src"
java -Xmx1450m -cp "$root/maven/*" org.jetbrains.kotlin.cli.jvm.K2JVMCompiler -no-stdlib -no-reflect -jvm-target 17 -cp "$cpfiles" -d "$scratch/classes" @"$scratch/sources"
if grep -E '\.java$' "$scratch/sources" > "$scratch/java";then
 javac -nowarn -encoding UTF-8 --release 17 -cp "$scratch/classes:$cpfiles" -d "$scratch/classes" @"$scratch/java"
fi
jar cf "$out/host.jar" -C "$scratch/classes" .
jar cf "$out/compileOnly.jar" -C "$scratch/stubs" .
echo "Host jar ready: $out/host.jar"
