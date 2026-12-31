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
chmod 755 .build/refs managed baked105 baked105/{tools,expansion} controls
chmod 644 controls/TestTrialRules.cs controls/TestAttire.cs controls/TestDevastate.cs controls/TestEndgame.cs controls/TestShardGain.cs controls/TestRiftDance.cs controls/TestRiftPressure.cs controls/TestForge72.cs controls/TestDungeonLoot.cs controls/TestResultTiming.cs
chmod 644 .build/refs/*.dll managed/Mono.Cecil.dll baked105/expansion/*.{cs,png} baked105/tools/*.cs controls/Check49.cs controls/CheckShop.cs controls/TestCampaignDamage.cs controls/TestBodyWindow.cs controls/TestEncounterHealth.cs controls/TestChallengeLife.cs
docker run "${common[@]}" -v "$PWD/baked105:/src:ro" -v "$PWD/managed:/dest" --tmpfs /out:rw,size=75m,mode=1777 -w /out "$image" sh -ec '
    cp /dest/Mono.Cecil.dll .
    sh /src/tools/build_managed.sh
    cp Assembly-CSharp.dll IreExpansion.dll /dest/
'
docker run "${common[@]}" -v "$PWD/controls:/tests:ro" -v "$PWD/baked105:/src:ro" -v "$PWD/managed:/out:ro" -w /tmp "$image" sh -ec '
    cp /out/Mono.Cecil.dll .
    mcs -r:Mono.Cecil.dll -out:Check.exe /tests/Check49.cs
    mono Check.exe
    mcs -r:Mono.Cecil.dll -out:CheckShop.exe /tests/CheckShop.cs
    mono CheckShop.exe
    mcs -r:Mono.Cecil.dll -out:TestCampaignDamage.exe /tests/TestCampaignDamage.cs /src/expansion/CampaignDamage.cs
    mono TestCampaignDamage.exe
    mcs -r:Mono.Cecil.dll -out:TestBodyWindow.exe /tests/TestBodyWindow.cs /src/expansion/BodyWindow.cs
    mono TestBodyWindow.exe
    mcs -out:RiftPressure.exe /tests/TestRiftPressure.cs /src/expansion/RiftPressure.cs /src/expansion/Map.cs
    mono RiftPressure.exe
    mcs -out:Dance.exe /tests/TestRiftDance.cs /src/expansion/RiftDance.cs /src/expansion/RiftPatterns.cs /src/expansion/RematchScore.cs /src/expansion/RiftScore.cs
    mono Dance.exe
    mcs -r:Mono.Cecil.dll -out:TestEncounterHealth.exe /tests/TestEncounterHealth.cs /src/expansion/EncounterHealth.cs /src/expansion/Map.cs
    mono TestEncounterHealth.exe
    mcs -out:TestResultTiming.exe /tests/TestResultTiming.cs /src/expansion/ResultTiming.cs
    mono TestResultTiming.exe
    mcs -r:Mono.Cecil.dll -out:TestChallengeLife.exe /tests/TestChallengeLife.cs /src/expansion/GauntletBattle.cs
    mono TestChallengeLife.exe
    mcs -out:TrialRules.exe /tests/TestTrialRules.cs /src/expansion/TrialRules.cs
    mono TrialRules.exe
    cp /refs/Assembly-CSharp-firstpass.dll /refs/UnityEngine.dll /refs/BMNet.dll /refs/BehaviorDesignerRuntime.dll /refs/Photon3Unity3D.dll /refs/usequencerRuntime.dll /out/Assembly-CSharp.dll /out/IreExpansion.dll .
    mcs -nostdlib -noconfig -r:/refs/mscorlib.dll -r:/refs/System.dll -r:/refs/System.Core.dll -out:TestDungeonLoot.exe -r:Assembly-CSharp.dll -r:IreExpansion.dll -r:Assembly-CSharp-firstpass.dll -r:BMNet.dll -r:UnityEngine.dll /tests/TestDungeonLoot.cs
    cp /refs/System.Core.dll /refs/System.dll .
    mono --runtime=v4.0 TestDungeonLoot.exe
    mcs -nostdlib -noconfig -r:/refs/mscorlib.dll -r:/refs/System.dll -r:/refs/System.Core.dll -out:TestForge72.exe -r:Assembly-CSharp.dll -r:IreExpansion.dll -r:Assembly-CSharp-firstpass.dll -r:BMNet.dll -r:UnityEngine.dll /tests/TestForge72.cs
    mono --runtime=v4.0 TestForge72.exe
    mcs -nostdlib -noconfig -r:/refs/mscorlib.dll -r:/refs/System.dll -r:/refs/System.Core.dll -out:TestEndgame.exe -r:Assembly-CSharp.dll -r:IreExpansion.dll -r:Assembly-CSharp-firstpass.dll -r:BMNet.dll -r:UnityEngine.dll /tests/TestEndgame.cs
    mono --runtime=v4.0 TestEndgame.exe
    mcs -nostdlib -noconfig -r:/refs/mscorlib.dll -r:/refs/System.dll -r:/refs/System.Core.dll -out:TestShardGain.exe -r:Assembly-CSharp.dll -r:IreExpansion.dll -r:Assembly-CSharp-firstpass.dll -r:BMNet.dll -r:UnityEngine.dll /tests/TestShardGain.cs
    mono --runtime=v4.0 TestShardGain.exe
    mcs -nostdlib -noconfig -r:/refs/mscorlib.dll -r:/refs/System.dll -r:/refs/System.Core.dll -out:TestAttire.exe -r:Assembly-CSharp.dll -r:IreExpansion.dll -r:Assembly-CSharp-firstpass.dll -r:BMNet.dll -r:UnityEngine.dll /tests/TestAttire.cs
    mono --runtime=v4.0 TestAttire.exe
    mcs -nostdlib -noconfig -r:/refs/mscorlib.dll -r:/refs/System.dll -r:/refs/System.Core.dll -out:TestDevastate.exe -r:Assembly-CSharp.dll -r:IreExpansion.dll -r:Assembly-CSharp-firstpass.dll -r:BMNet.dll -r:UnityEngine.dll /tests/TestDevastate.cs
    mono --runtime=v4.0 TestDevastate.exe
'
