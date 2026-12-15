#!/bin/sh
# Rebuild the two PNG resources on macOS with the local Mono Docker image.
# Run from a source checkout with the same environment as test_exp_motion.
#   IRE_BOSS_AUDIT_DIR=/path/to/work IRE_BOSS_MONO_IMAGE=ireserver-mono-test \
#     tools/portraits/render.sh /path/to/preview
# Pass --tokens-only as the second argument to skip Mono, Docker and Unity.
# A preview directory keeps generated art separate from the bundled release.
set -eu
if [ "$#" -lt 1 ]; then
    echo "Usage: $0 destination [--tokens-only]" >&2
    exit 2
fi
src=$(CDPATH='' cd "$(dirname "$0")" && pwd)
root=$(CDPATH='' cd "$src/../.." && pwd)
mkdir -p "$1"
dest=$(CDPATH='' cd "$1" && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
compile() {
    clang++ -std=c++17 -O3 -fobjc-arc -framework Foundation -framework CoreGraphics \
        -framework ImageIO "$src/$1.mm" -o "$tmp/$1"
}
compile tokens
(cd "$tmp" && ./tokens)
if [ "${2:-}" = "--tokens-only" ]; then
    cp "$tmp/Tokens.png" "$dest/"
    exit 0
fi

: "${IRE_BOSS_AUDIT_DIR:?Provide the parent directory of ire-audit}"
: "${IRE_BOSS_MONO_IMAGE:?Provide an existing Mono builder image}"
refs="$IRE_BOSS_AUDIT_DIR/ire-audit"
test -s "$refs/UnityEngine.dll"

# Use the same geometry checks and 300-pose animation sample as the test.
# Switch its binary writer from the null stream to stdout without changing
# the checked-in test or the original client sources.
python3 -B - "$root/tests/test_exp_motion.py" >"$tmp/probe.cs" <<'PY'
import runpy
import sys
code = runpy.run_path(sys.argv[1])["code"]
assert code.count("System.IO.Stream.Null") == 1
print(code.replace("System.IO.Stream.Null", "Console.OpenStandardOutput()"))
PY
docker run --pull never --rm -i --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --tmpfs /tmp:rw,size=100m \
    -v "$refs:/refs:ro" -v "$root/expansion:/src:ro" "$IRE_BOSS_MONO_IMAGE" sh -ec '
        cat >/tmp/probe.cs
        ln -s /refs/UnityEngine.dll /tmp/UnityEngine.dll
        mcs -r:/refs/UnityEngine.dll -out:/tmp/probe.exe /tmp/probe.cs /src/*Forms.cs >&2
        mono /tmp/probe.exe
    ' <"$tmp/probe.cs" >"$tmp/triangles.bin"

cp "$root"/expansion/Hide[012].png "$tmp/"
compile portraits
(cd "$tmp" && ./portraits 4)
cp "$tmp/Tokens.png" "$dest/"
cp "$tmp/pose-0.png" "$dest/Portraits.png"
cp "$tmp/pose-1.png" "$dest/Side.png"
cp "$tmp/pose-2.png" "$dest/Attack.png"
cp "$tmp/pose-3.png" "$dest/Front.png"
compile cards
(cd "$tmp" && ./cards)
cp "$tmp/pose-0.png" "$dest/Cards.png"
