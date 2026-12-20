"""Read the Edition 68 package layout and component hashes without installing it."""
import argparse
import hashlib
from pathlib import Path
import sys
from zipfile import BadZipFile, ZipFile
import zlib

GUEST = "assets/ire-game.apk"
DATA = "assets/ire-data.zip"
MANAGED = "assets/bin/Data/Managed/"


def abi(apk, library):
    # Check the ELF class and machine, so renaming an APK cannot change the result.
    targets = {"armeabi-v7a": (1, 40), "x86": (1, 3), "arm64-v8a": (2, 183)}
    for name, expected in targets.items():
        entry = f"lib/{name}/{library}"
        if entry in apk.namelist():
            with apk.open(entry) as stream:
                header = stream.read(20)
            if (len(header) != 20 or header[:4] != b"\x7fELF" or header[5] != 1
                    or (header[4], int.from_bytes(header[18:20], "little")) != expected):
                raise ValueError(f"unexpected ELF header in {entry}")
            return name
    raise ValueError(f"missing supported {library}")


def digest(apk, entry):
    with apk.open(entry) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unity_details(apk):
    return (abi(apk, "libunity.so"),
            digest(apk, MANAGED + "Assembly-CSharp.dll"),
            digest(apk, MANAGED + "IreExpansion.dll"))


def inspect(path):
    with ZipFile(path) as outer:
        catalog = digest(outer, DATA)
        if GUEST in outer.namelist():
            host = abi(outer, "libarmbat_jni.so")
            layout = f"compatibility host with {GUEST}"
            # ZipFile can seek in the guest stream without copying it to disk or RAM.
            with outer.open(GUEST) as stream, ZipFile(stream) as guest:
                unity, game, expansion = unity_details(guest)
        else:
            layout = "direct"
            unity, game, expansion = unity_details(outer)
            host = unity
    print(f"{path.name} ({layout})")
    print(f"  Outer ABI {host} | Unity ABI {unity}")
    print(f"  SHA-256 {game}  Assembly-CSharp.dll")
    print(f"  SHA-256 {expansion}  IreExpansion.dll")
    print(f"  SHA-256 {catalog}  {DATA}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path, nargs="+")
    failed = False
    for path in parser.parse_args().apk:
        try:
            inspect(path)
        except (BadZipFile, KeyError, OSError, EOFError, RuntimeError, ValueError, zlib.error) as exc:
            reason = exc.strerror if isinstance(exc, OSError) and exc.strerror else str(exc)
            print(f"{path.name}: {reason or 'incomplete APK'}", file=sys.stderr)
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
