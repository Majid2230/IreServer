# How we rebuilt the IRE Android client

IRE 2.5.1 ships its gameplay code as Mono assemblies. That let us keep the original Unity player and assets, compile new C# into `IreExpansion.dll`, and use Mono.Cecil to connect selected methods in `Assembly-CSharp.dll` to it. We packaged the replacement Python service inside the app so a phone can play offline. We did this without the original Unity Editor project.

[Run the small C# example](example/) · [Inspect a release APK](#inspect-a-release-apk) · [Build Edition 57](../README.md) · [Download the release](https://github.com/Majid2230/IreServer/releases/tag/v2.5.1-offline.57)

## Follow one change through both DLLs

The Rift and World Boss screens can show two different numbers. In a label such as `Lv100 / Boss120`, 100 is the suggested player level and 120 is the encounter rating. Combat still uses 120. Here is how the label reaches the screen.

1. [The compiler script](../../tools/build_managed.sh#L11-L19) builds the expansion against the game's own Mono, Unity and gameplay references. Using the same runtime types matters. For example, [the callback code](../overlay/tools/LocalPlatform.cs#L22-L31) reuses the player's definition of `System.Action`.
2. [The patcher](../overlay/tools/Patch.cs#L675-L682) loads a fresh copy of the original gameplay DLL and the new expansion. [Link](../overlay/tools/Patch.cs#L15-L20) imports a reference to a static method so the original assembly can call it.
3. [ReadinessLabels](../overlay/tools/Patch.cs#L439-L468) checks how the method reads the quest rating. It preserves the value passed to `GetPlayerLevelRevise` and adds calls at the two display locations. If the expected instruction layout changes, the build stops. [Both screen entry points](../overlay/tools/Patch.cs#L876-L877) use the same logic.
4. [Readiness.cs](../../expansion/Readiness.cs#L7-L44) calculates the suggested level and formats the text. It returns the original caption when the numbers match. The [final write](../overlay/tools/Patch.cs#L918-L922) reopens the output to check its reference to `IreExpansion`.

The [runnable example](example/) demonstrates the same idea using two tiny programs. You can try it without game files, Unity or the Android SDK.

## What happens when you open the app

[Android startup](../runtime/IreApp.java#L27-L49) prepares the bundled catalog and starts Python through Chaquopy. The [local service](../backend/ire_offline.py) returns a loopback URL for this process. [LocalServices.Connect](../overlay/expansion/LocalServices.cs#L73-L111) waits for the Unity controllers and the service to be ready, then loads the update scene. The service answers the client's version, data and gameplay requests locally. It keeps [saves and the shop budget](../backend/README.md) separate from the replaceable catalog.

## How the APK comes together

Start with [build.sh](../build.sh) on the `ire_slop` branch. This matters because some Edition 57 files replace older files with the same name.

| Step | Files to read | What the build does |
| --- | --- | --- |
| Prepare | [prepare.py](../prepare.py) and [inputs.py](../inputs.py) | Verify the Edition 48 base, apply the Edition 57 overlay and obtain the original managed references and matching native libraries from the supplied client. |
| Compile | [controls/build.sh](../controls/build.sh) and [Check49.cs](../controls/Check49.cs) | Build both managed outputs, check the gameplay calls and verify that developer controls are absent. |
| Package the service | [pack.py](../backend/pack.py) and [runtime/build.py](../runtime/build.py) | Bundle the game tables, service code and Python runtime. |
| Build ARMv7 or x86 | [assemble.py](../android/assemble.py) and [sign.py](../android/sign.py) | Use the Edition 48 client as the package base. Link Android resources with AAPT2, replace the two DLLs, include the original OBB data and native libraries, then sign and verify the APK. |
| Build ARM64 | [guest.py](../port/guest.py) and [assemble_host.py](../port/assemble_host.py) | Bundle the ARMv7 Unity player as a signed guest inside an ARM64 host that uses [Armbat](../port/deps-build/README.md). The Unity engine stays 32-bit. |

## Inspect a release APK

From the repository root, run the [read-only inspector](inspect_apk.py) with Python 3.11 or newer. Replace the path with one or more downloaded APKs.

```sh
python3 standalone/reference/inspect_apk.py /path/to/ire_slop-57-*.apk
```

The script reads native library headers and hashes the two gameplay DLLs and the offline catalog. It opens the nested guest directly inside the ARM64 archive. It never installs the app or runs its code.

| Edition 57 package | Outer architecture | Unity architecture |
| --- | --- | --- |
| ARM64 | arm64-v8a | armeabi-v7a |
| ARMv7 | armeabi-v7a | armeabi-v7a |
| x86 | x86 | x86 |

All three published APKs contain the same managed code and offline data. To compare the printed SHA-256 values, use [the three reference hashes](components.sha256). For the complete APK, use `SHA256SUMS` on the release page. Neither check measures frame rate or tests combat.
