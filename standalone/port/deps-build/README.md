# Android ARM64 host dependencies

This directory contains build inputs for the local single-game host. The Android host and in-app Python service run as ARM64. The guest Unity player remains an ARMv7 binary.

1. Run `python3 -B fetch.py` to obtain Corretto 17 for Apple Silicon, the Android 36 compile-time API, the Kotlin 2.3 compiler and dependencies and D8 9.6.2. Check the log for errors. The parent folder provides the Armbat source tree and release metadata.
2. Run `python3 -B runtime.py` to verify the [Armbat 0.2.1 release](https://github.com/dima-xd/armbat/releases/tag/v0.2.1) and extract the two runtime libraries, the guest Android platform shim and notices under `runtime/`. Include that directory tree in the host APK.
3. Run `bash ../host/build.sh` to compile the adapted Kotlin and Java sources with `compile.sh` and the pinned D8 compiler. Package the resulting host DEX and the generated `assets/ire-unity.dex` alongside the checked runtime components. The jar containing hidden platform API signatures is for compilation only.
4. Run `python3 -B verify_jni.py` to check every host JNI method signature against the official release, every exported method in the native runtime, and all eight embedded bionic libraries against the upstream digest list.

The source under `../armbat-master` is a later snapshot than the published release. The host DEX omits unsupported methods. Keep the runtime archive, test inputs, compilers, stubs and the original launcher's classes outside the game APK.

The upstream release APK SHA-256 is `958467958ff225eb72f5bd559704eb77c3925d4448fc63dd2f8dbc8b22747c89`. Its APK v2 signing certificate SHA-256 is `2d82519819cdbfdd41892f97a8c1b9e3e4e98aef1e2ac956833ae2ee923aaf13`. All libraries on the outer ARM64 layer were checked for 16 KiB ELF segment alignment. These static checks do not measure on-device compatibility or frame rate.
