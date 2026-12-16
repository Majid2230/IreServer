#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
image="${IRE_MONO_IMAGE:-ire-standalone-mono:49}"
if ! docker image inspect "$image" >/dev/null 2>&1; then
    docker build -t "$image" controls
fi
common=(--rm --network none --pull never --read-only --tmpfs /tmp:rw,size=50m --cap-drop ALL
        --security-opt no-new-privileges -v "$PWD/.build/refs:/refs:ro")
# Copy only the isolated managed build inputs into the container.
chmod 755 .build/refs managed baked57 baked57/{tools,expansion} controls
chmod 644 .build/refs/*.dll managed/Mono.Cecil.dll baked57/expansion/*.{cs,png} baked57/tools/*.cs controls/Check49.cs controls/CheckShop.cs controls/TestCampaignDamage.cs controls/TestBodyWindow.cs controls/TestEncounterHealth.cs
docker run "${common[@]}" -v "$PWD/baked57:/src:ro" -v "$PWD/managed:/out" -w /out "$image" sh /src/tools/build_managed.sh
docker run "${common[@]}" -v "$PWD/controls:/tests:ro" -v "$PWD/baked57:/src:ro" -v "$PWD/managed:/out:ro" -w /tmp "$image" sh -ec '
    cp /out/Mono.Cecil.dll .
    mcs -r:Mono.Cecil.dll -out:Check.exe /tests/Check49.cs
    mono Check.exe
    mcs -r:Mono.Cecil.dll -out:CheckShop.exe /tests/CheckShop.cs
    mono CheckShop.exe
    mcs -r:Mono.Cecil.dll -out:TestCampaignDamage.exe /tests/TestCampaignDamage.cs /src/expansion/CampaignDamage.cs
    mono TestCampaignDamage.exe
    mcs -r:Mono.Cecil.dll -out:TestBodyWindow.exe /tests/TestBodyWindow.cs /src/expansion/BodyWindow.cs
    mono TestBodyWindow.exe
    mcs -r:Mono.Cecil.dll -out:TestEncounterHealth.exe /tests/TestEncounterHealth.cs /src/expansion/EncounterHealth.cs /src/expansion/Map.cs
    mono TestEncounterHealth.exe
'
