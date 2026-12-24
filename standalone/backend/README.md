# ire_slop · local game logic

The Android application starts Python inside its own process. It copies the packaged `assets/ire-data.zip` into the application’s private files directory and calls `ire_offline.start(filesDir)` once, before launching Unity. The returned URL has a fresh random path for each process. The client reads it from `local.ire.IreApp.baseURL()`.

The app uses Android's network permission for in-process communication over the IPv4 loopback address on port 18749. The adapter accepts only the game bootstrap, version, patch and game packet paths. It has no upstream connection. An occupied port prevents startup. No user profile, shop grant form, admin panel or development tools are distributed in the catalog.

The character lives in the app’s private `files/ire-solo/players.json`. Reopening the same installation preserves the character and budget. Updates keep this file separate from the versioned catalog. Uninstalling or clearing app data erases it. A fresh installation starts a new character and leaves any separate Mac save alone. The virtual shop adds $40 every 24 hours and saves the unspent balance. The app stores its time checkpoint separately from the account in private storage. The standalone shop uses Android elapsed time and can use cached Android network time across reboots. See [virtual purchases](../README.md#virtual-purchases) for migration and offline limits. No real payments are processed.

## Build and checks

Use Python 3.11 or 3.12 on the build machine, with Flask and PyCryptodome for local checks. The full campaign check also requires UnityPy from `../requirements.txt`. Android uses Flask and the platform cipher provider. The original software's packet format is retained for local compatibility.

From the backend directory, after preparing the source tree in `../src` and baking the revision 81 data, run the following commands. The optional APK check and campaign simulation take an assembled game APK as input.

```sh
python3 -B pack.py ../baked81
python3 -B test_offline.py
python3 -B check_package.py ../android/ire_slop-82-x86.apk
python3 -B ../controls/check_campaign.py ../android/ire_slop-82-x86.apk
```

The packaging script creates `release/ire-data.zip`. Include that ZIP unchanged and package `ire_offline.py` as the Android Python entry point. Never copy the build directory into the application. The selected archive contains only runtime Python sources, gameplay tables, the active patch revision and the original expedition data needed by this version.

The tests use disposable profiles and exercise startup, a port conflict, localization bundles, stale session rejection, item purchases, the UTC reset, the journal, the four Challenges, Bridge of Despair, invalid rerolls and process restart. The campaign check compares the local stage start packets with Unity combat data and prefab components before submitting simulated victories. Use `campaign_socket.py` directly for the faster transport and progression checks without UnityPy. They do not measure frame rate or validate combat animations.
