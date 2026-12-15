#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${1:-}" != "--promote" ]]; then
    bash review/build.sh
fi
python3 review/check.py
mkdir -p build/dex build/assets
for artifact in dex/classes.dex assets/ire-unity.dex host.jar compileOnly.jar; do
    cp "review/build/$artifact" "build/$artifact.new"
    mv -f "build/$artifact.new" "build/$artifact"
done
