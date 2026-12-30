#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker run --rm --pull=never --network none --read-only --tmpfs /tmp:rw,size=40m --cap-drop ALL -v "$PWD/.build/refs:/refs:ro" -v "$PWD/baked101/expansion:/src:ro" -v "$PWD/controls:/test:ro" -w /tmp "${IRE_MONO_IMAGE:-ire-standalone-mono:49}" sh -ec 'cp /refs/UnityEngine.dll .; mcs -r:UnityEngine.dll -out:T.exe /test/TestRiftPairs.cs /src/StrikePlan.cs /src/Combinations.cs /src/Tactics.cs; mono T.exe' | python3 -B controls/check_pair_inputs.py
docker run --rm --pull=never --network none --read-only --tmpfs /tmp:rw,size=40m --cap-drop ALL -v "$PWD/.build/refs:/refs:ro" -v "$PWD/baked101/expansion:/src:ro" -v "$PWD/controls:/test:ro" -w /tmp "${IRE_MONO_IMAGE:-ire-standalone-mono:49}" sh -ec 'cp /refs/UnityEngine.dll .; mcs -r:UnityEngine.dll -out:R.exe /test/TestRift76.cs /src/StrikePlan.cs /src/Combinations.cs /src/Tactics.cs /src/RiftBalance.cs; mono R.exe'
