# Ire 2.5.1 in a private Android-x86 guest

Use this fallback on a Mac without a compatible 32-bit Android Virtual Device. Docker runs QEMU with software CPU emulation and a 32-bit Android-x86 live image. The supplied APK has an x86 Unity library. The other available library is 32-bit ARM. Expect slower boot, graphics and input than on a phone.

The installed game is single-player. The launcher requires a local server with solo play enabled. It uses NPCs for optional companions, Plunder and Salvation. The Android guest has no internet route.

## Starting the installed guest

Open **Play Ire.command** in the output folder on this Mac. No manual build, preparation, installation or separate server start is needed. Keep Terminal open. The live game uses the Mac server. The regular viewer closes the connection and suspends Android on exit. Reopening it resumes Android. Make sure saves and grants have finished before closing. A cold boot may take several minutes. Wait for Ire to open over Android's welcome screen.

Press **Tab** while fighting to turn on combat keys and show the key guide. Use the arrow keys to move with one hand. The other hand can use **A** for the green attack, **S** for the red attack, **D** to dodge, **F** to guard, **Q** for a skill, **W** for a potion and **E** to target. Hold guard as needed. Tap attacks separately. These keys touch fixed positions on the standard 4:3 display. Press **Tab** again when you leave combat so you can type normally and avoid pressing menu buttons.

The installed guest is suspended at character creation. The game’s storage and phone permissions were approved inside the isolated virtual devices. On a fresh guest, review both prompts. To use a device account, cancel the Google Play Games installation prompt. Use an English character name and the Mac keyboard. If the community panel appears blank, dismiss it with **×**. Use the arrow keys and mouse together in a level. To open a local pack, look for the zero-gem price in the shop.

The supplied build reached 3D gameplay, accepted motion and attack input, reloaded its character and granted a pack without payment on the private test profile. The same profile completed 1-1 with Echo, revived once, reinforced the starter sword and unlocked 1-2. Rendering is slow in software emulation. The installed guest recovered from an interrupted VM, reached character creation over the live Mac relay, and passed a viewer suspend and resume check. Android recognized the output-only audio device. The QEMU audio stream included nonzero samples while the game was loading. Actual sound quality and timing have not been verified.

Avoid running both Android guests at the same time, even with one suspended. A suspended emulator still uses memory. To recover from a stopped VM, **Play Ire.command** checks whether QEMU is still running and boots the existing disk if the old monitor socket is stale. The Mac server data stays in the separate `ireserver_saves` volume.

The remaining instructions describe making a separate test environment from scratch. Skip preparation if the named container already exists.

## What you need

- Docker Desktop running locally, with space for a 3 GiB guest, a sparse 5 GiB guest disk and copies of the client and OS. Use the local Docker context.
- Python 3.11 or newer. The optional viewer uses Tk. The other commands use the standard library.
- The original 32-bit [Android-x86 9.0-r2 image](https://www.android-x86.org/releases/releasenote-9-0-r2.html) named `android-x86-9.0-r2.iso`. The launcher checks the [distribution SHA-256](https://sourceforge.net/projects/android-x86/files/Release%209.0/android-x86-9.0-r2.iso/download) digest before staging and again at boot. Use a trusted copy.
- The supplied standalone APK and expansion for `com.tenbirds.ire`, build 2.5.1, Android version code 132. Both SHA-256 digests are pinned in `device.py`. Matching the supplied files confirms their bytes. Publisher authenticity remains unverified.

This launcher does not fetch Android or game archives. Docker's explicit build step may download Debian packages and base images. No physical Android device, Android SDK, system DNS edits, privileged containers or Mac folder mounts are involved. It does not accept licenses or permission prompts.

## First run with disposable test saves

From the repository root, set the local paths to your verified files. Use the ISO only after the full download and hash check finish.

```sh
export IRE_X86_ISO="/path/to/android-x86-9.0-r2.iso"
export IRE_CLIENT="/path/to/Ire-2.5.1-client"
python3 scripts/android_x86/launch.py build
python3 scripts/android_x86/launch.py prepare \
  --iso "$IRE_X86_ISO" \
  --apk "$IRE_CLIENT/com.tenbirds.ire.apk" \
  --obb "$IRE_CLIENT/main.132.com.tenbirds.ire.obb"
python3 scripts/android_x86/launch.py start
python3 scripts/android_x86/launch.py view
```

The first three commands build local images, stage the verified files once and start a private API and guest. The viewer uses the virtual touchscreen for clicks and drags. Use an English guest. Leave social accounts disconnected. At any setup prompt, review the terms and permissions yourself. This guest has no external network connection.

In a second terminal at the repository root, run the status check. Once it reports a booted x86 guest, install once and launch.

```sh
python3 scripts/android_x86/launch.py status
python3 scripts/android_x86/launch.py install
python3 scripts/android_x86/launch.py launch
```

The launcher checks the package name, target ABI, hashes, boot state and expansion length. The first install chooses 480×360 at density 110 if no custom display size exists. It refuses an existing installation, saved app data or nonempty expansion directory. It does not alter the APK, assign an existing character ID, bypass authentication, approve app permissions, sign into a store or process a purchase. Google services may be unavailable. In the supplied client a failed social login can trigger device login.

## Use existing Mac server saves only by explicit choice

The default guest (`ire-x86-private`) has its own API container and anonymous save volume. The live guest (`ire-x86-live`) is a separate Android installation. **Live gameplay writes to the existing Mac server.** Back up important saves before using this mode. The server associates accounts with Android device identity. A fresh guest will generally create a new local account. It does not inherit a phone's character automatically.

The existing server must already answer on `127.0.0.1:8080`, report build 251 ready and advertise `http://10.0.2.2:8080/patch/` in its version response. The launcher's live profile does not restart the server or mount its volume. With the same path variables as above, after building the tools, run the following in the first terminal.

```sh
python3 scripts/android_x86/launch.py --use-live-server prepare \
  --iso "$IRE_X86_ISO" \
  --apk "$IRE_CLIENT/com.tenbirds.ire.apk" \
  --obb "$IRE_CLIENT/main.132.com.tenbirds.ire.obb"
python3 scripts/android_x86/launch.py --use-live-server start
python3 scripts/android_x86/launch.py --use-live-server connect
```

Keep `connect` running. In another terminal, use `--use-live-server` before each command, including `status`, `install`, `launch` and `view`. Closing the relay stops forwarding requests. It does not erase progress. Let any in-game save or reward operation finish before disconnecting.

Both guests run with Docker networking disabled. An in-container resolver answers the Ire bootstrap hostname only. The private server shares that one offline namespace. The live profile passes game traffic through a foreground Docker standard-stream relay limited to bootstrap, 251 patch assets and BMNet requests. Its only upstream is the Mac server's loopback address. It drops authorization and admin headers, does not follow redirects, does not forward arbitrary destinations and does not publish a listener on the Mac. The local server rejects store receipt requests. Keep this setup private.

## Controls and persistence

- `view` opens a local Tk window. Click or drag for touch and use arrow keys for a second contact on the movement stick. Type letters and digits using the keyboard. The manual `view` command leaves the guest running. **Play Ire.command** suspends it. For the manual live controls after suspension, resume with `docker unpause ire-x86-live` first.
- Without Tk, run `frame screen.ppm` to capture a new file. Close any viewer first. For individual interactions use `tap 240 180`, `swipe 95 265 95 222 600` or `back` with the same launcher prefix. Swipe takes two pixel coordinates and a duration in milliseconds. These commands use the guest's logical resolution and require working ADB. Check the current size with `docker exec ire-x86-private adb -s 127.0.0.1:5557 shell wm size`.
- When the guest is running, reopen it with `view` and `launch`. After a normal guest shutdown, stop the matching test containers before using `start` again. For the private profile, stop the API before the VM. For the live profile, disconnect the relay and stop only the VM. Avoid deleting the containers, pruning volumes or recreating the data disk. The guest disk lives in its named VM container. Private server saves live in the API's anonymous volume. A fresh `build` leaves existing containers and saves in place.
- If startup fails, inspect `docker exec ire-x86-private tail -60 /vm/boot.log` or use the live guest name. No Android debug connection can mean the guest is still booting or its ADB service is unavailable. The installer will not modify the guest to force debugging.
- For the test suite, run `python3 -B -m unittest discover -s tests -p 'test_android_x86.py'`. It uses synthetic data and an ephemeral loopback HTTP listener. No VM or live save is touched.

The implementation follows the [Android-x86 data disk boot notes](https://www.android-x86.org/source.html) and [QEMU display and pointer protocol](https://www.qemu.org/docs/master/interop/qemu-qmp-ref.html).
