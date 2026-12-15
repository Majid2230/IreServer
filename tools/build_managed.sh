#!/bin/sh
# Run in a network-isolated Mono builder. Bind the unmodified game
# assemblies at /refs, generated server at /src, and scratch at /out.
# The scratch directory must already contain Mono.Cecil.dll.
set -eu
cd /out
test -s /src/expansion/Portraits.png
test -s /src/expansion/Map.cs
test -s /refs/Assembly-CSharp.dll
test -s /out/Mono.Cecil.dll
mcs -nostdlib -noconfig -target:library \
  -r:/refs/mscorlib.dll -r:/refs/System.dll -r:/refs/System.Core.dll \
  -r:/refs/UnityEngine.dll -r:/refs/Assembly-CSharp.dll \
  -r:/refs/Assembly-CSharp-firstpass.dll -r:/refs/BMNet.dll \
  -r:/refs/BehaviorDesignerRuntime.dll \
  -resource:/src/expansion/Tokens.png,Ire.Tokens.png -resource:/src/expansion/Portraits.png,Ire.Portraits.png -resource:/src/expansion/Cards.png,Ire.Cards.png -resource:/src/expansion/Hide0.png,Ire.Hide0.png -resource:/src/expansion/Hide1.png,Ire.Hide1.png -resource:/src/expansion/Hide2.png,Ire.Hide2.png \
  -out:/out/IreExpansion.dll /src/expansion/*.cs
mcs -r:/out/Mono.Cecil.dll -out:/out/Patch.exe /src/tools/LocalPlatform.cs /src/tools/Patch.cs
mono /out/Patch.exe
