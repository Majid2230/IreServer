# ire_slop · Edition 57

[Download Edition 57](https://github.com/Majid2230/IreServer/releases/tag/v2.5.1-offline.57) · [Android build guide](standalone/) · [Changes since Edition 55](standalone/#edition-57-changes)

Choose the APK for your device and install it over the existing app to keep your local character. Uninstalling or clearing storage erases your save. The ARM64 package runs the original 32-bit Unity player through Armbat.

Edition 57 adds new attacks for 31 boss forms, raises campaign and Rift HP and keeps full weapon damage. It also brings the revised forge recipes and boss loot from Edition 56. The drop weights are local estimates.

[How we rebuilt the Unity client](standalone/reference/) · [Run the C# example](standalone/reference/example/) · [Inspect an APK](standalone/reference/README.md#inspect-a-release-apk)

The rest of this branch is the Edition 48 baseline for the build tools. The older standalone server and client below are separate from the new APK.

# Ire Solo Edition 48 · Rift Trials

[Encounter and equipment guide](docs/Ire%20-%20Rift%20Trials%2048.html) · [Release checks](docs/Ire%20-%20Edition%2048%20checks.md)

This is the private test edition. The developer options and temporary test gear belong to this branch. The signed APK is the Mac player’s Android x86 build. The separate ARM phone build embeds a private home network route, so only the builder and relay sources are included. Personal saves, session addresses and credentials stay local.

To build the optional Apple silicon window after preparing the player, run `cd solo/macos && bash build.sh ..` from the repository root. Open the resulting app next to the prepared Ire Solo Edition folder. The phone builder uses local Unity and Android tools under `player/` and Mono.Cecil.dll at the repository root. Supply a private URL via `solo/Ire Phone/.runtime/base.txt` and a separate setup code in the same directory. Keep the entire runtime directory private.

Private offline server and Android-x86 client for the supplied Ire 2.5.1 game. This checkout contains the playable server tables, revision 48 content patch, Android changes, signed client, and the Mac launcher. The original expansion data, Android disk image, Docker archive, local saves and private signing key stay on the owner's machine.

## Play on this Mac

If the installed edition is already present, open **Play Ire Expansion.command** beside its **Ire Solo Edition** folder. Keep Terminal open while playing. Closing the game window suspends the player. See the [play guide](solo/Play%20guide.md) for controls, the daily allowance and backup behavior.

## Restore a fresh checkout

Use a Mac with Docker Desktop running locally and Python 3.11 or later with Tk. The first Docker image build can need internet access for package installation. The game itself operates offline. Use the supplied Android 2.5.1 expansion file or its XAPK and the Android-x86 9.0-r2 32-bit ISO. The [input checksums](solo/sha256.json) identify the exact versions.

```sh
python3 solo/prepare.py --obb "/path/to/main.132.com.tenbirds.ire.obb" --iso "/path/to/android-x86-9.0-r2.iso"
"./solo/Play Ire Expansion.command" --check
"./solo/Play Ire Expansion.command"
```

The preparation script verifies the game data, builds or reuses the local images and creates the launch folder. Run it once in an unprepared checkout. Keep the named Docker volume `ire-solo-edition-saves` for the edition character. The original game's player and save use separate names.

## Local connection

The [signed x86 APK](solo/client.apk) uses the package name `local.ire.solo`. The app contacts the local bootstrap and then uses `http://10.0.2.2:8080/patch/` for game requests. In this QEMU setup, `10.0.2.2` reaches the emulator host's loopback. Inside Android, `127.0.0.1` would reach Android itself. The launcher places the API in the emulator's isolated Docker network namespace. It publishes no ports and requires no external account. The APK is intended for this emulator and needs the matching OBB.

The Android service changes live in [LocalServices.cs](expansion/LocalServices.cs) and [LocalPlatform.cs](tools/LocalPlatform.cs). Additional managed source is under `expansion/`, with assembly integration, manifest and packaging tools in `tools/`. The signed client is ready to use. Creating a differently signed client requires the original player inputs, compatible Unity 5.3.7p4 Android x86 runtime, Android build tools, Mono/Cecil and a separate signing key.

## Development

Use the repository root as the server build context. The launcher supplies the offline settings. For an isolated server development session, `docker compose up --build` runs the standalone API with its own volume and loopback binding. Do not start a second copy on an occupied port.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B -m unittest discover -s tests
```

Optional tests need the private client files and Mono test image. A manual historical replay also needs the original private capture and matching save. Keep those out of Git.

Revision 48 is already built. To regenerate the content tables from the retained baseline, install `UnityPy==1.25.2` in a build environment and run `python3 tools/build_expansion.py ../ire-solo-build 48`. Use a fresh destination outside the checkout. The builder reads revision 8 bundles and the baseline CSVs under `tools/base8/`. The live data is under `DB_Data/`, `inventorydata/` and `patch/Android/251/48/`.
