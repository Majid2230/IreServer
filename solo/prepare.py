"""Prepare the offline player once from this checkout and your local game files."""
import argparse
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TOOLS = ROOT / "scripts" / "android_x86"
DEST = HERE / "Ire Solo Edition"
sys.dont_write_bytecode = True
sys.path.insert(0, str(TOOLS))
import solo as player
import device
from solo_device import ISO


def copy_inputs(stage, obb, iso):
    hashes = player.manifest(HERE / "sha256.json")
    shutil.copyfile(HERE / "sha256.json", stage / "sha256.json")
    for name, source in (("client.apk", HERE / "client.apk"), (ISO, iso), ("client.obb", obb)):
        dest = stage / name
        if name == "client.obb" and source.stat().st_size != int(device.OBB_SIZE):
            # An OBB can itself be a ZIP. Only unpack a wrapper with one
            # matching expansion and never use paths supplied by the archive.
            with zipfile.ZipFile(source) as archive:
                entries = [e for e in archive.infolist() if e.filename.lower().endswith(".obb")
                           and e.file_size == int(device.OBB_SIZE)]
                if len(entries) != 1:
                    raise ValueError("Expected the original 2.5.1 OBB or an XAPK containing it.")
                with archive.open(entries[0]) as data, dest.open("xb") as out:
                    shutil.copyfileobj(data, out, 1024 * 1024)
        else:
            shutil.copyfile(source, dest)
        if player.checksum(dest) != hashes[name]:
            raise ValueError(f"Checksum mismatch for {name}. Check your original files.")


def images(stage):
    player.launch.require_local_docker()
    builds = {player.RUNTIME: TOOLS, player.IMAGE: ROOT}
    release = json.loads((HERE / "images.json").read_text())
    ids = {}
    for tag in builds:
        found = player.inspect_image(tag)
        if found and found != release[tag]:
            raise ValueError(f"{tag} already belongs to another build. It was preserved.")
        if found:
            ids[tag] = found

    # Build without tags, so failed builds never replace an installed image.
    # The server's .dockerignore excludes the local player and private data.
    if not (ROOT / ".dockerignore").is_file():
        raise ValueError("Missing server .dockerignore. Use a complete checkout.")
    for tag, context in builds.items():
        if tag in ids:
            continue
        iid = stage.parent / "image-id"
        print(f"Building {tag}…", flush=True)
        options=[]
        if tag == player.RUNTIME:
            subprocess.run(["docker","build","-t","ire-android-x86-runtime:local",str(context)],check=True)
            options=["-f",str(context/"Dockerfile.graphics")]
        subprocess.run(["docker", "build", *options, "--iidfile", str(iid), str(context)], check=True)
        value = iid.read_text().strip()
        iid.unlink()
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", value) or player.inspect_image(value) != value:
            raise RuntimeError(f"Could not verify the local build for {tag}.")
        ids[tag] = value
    for tag, value in ids.items():
        current = player.inspect_image(tag)
        if current is None:
            subprocess.run(["docker", "image", "tag", value, tag], check=True)
        elif current != value:
            raise ValueError(f"{tag} changed during preparation. It was preserved.")

    archive = stage / "offline-images.tar.gz"
    with gzip.open(archive, "wb", compresslevel=2) as out, subprocess.Popen(
            ["docker", "image", "save", *builds], stdout=subprocess.PIPE) as proc:
        shutil.copyfileobj(proc.stdout, out, 1024 * 1024)
        if proc.wait():
            raise RuntimeError("Docker could not save the offline images.")
    if player.archive_tags(archive) != set(builds) or any(
            player.inspect_image(tag) != value for tag, value in ids.items()):
        raise ValueError("The saved Docker images do not match the two edition tags.")
    ids["archive"] = player.checksum(archive)
    (stage / "images.json").write_text(json.dumps(ids, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obb", required=True, type=Path, help="Original 2.5.1 OBB or XAPK")
    parser.add_argument("--iso", required=True, type=Path, help=ISO)
    args = parser.parse_args()
    if os.path.lexists(DEST):
        raise ValueError(f"{DEST} already exists. Its files and saves were preserved.")
    with tempfile.TemporaryDirectory(prefix=".prepare-", dir=HERE) as tmp:
        stage = Path(tmp) / DEST.name
        scripts = stage / "server" / "scripts" / "android_x86"
        scripts.mkdir(parents=True)
        for filename in (*player.GUEST_FILES, "launch.py", "solo.py"):
            shutil.copyfile(TOOLS / filename, scripts / filename)
        shutil.copyfile(ROOT / "emulator_dns.py", stage / "server" / "emulator_dns.py")
        shutil.copyfile(HERE / "Play guide.md", stage / "Play guide.md")
        print("Checking and copying local game files…", flush=True)
        copy_inputs(stage, args.obb, args.iso)
        images(stage)
        if os.path.lexists(DEST):
            raise ValueError("Another edition folder appeared. It was preserved.")
        stage.rename(DEST)
    print("Ready. Open Play Ire Expansion.command in the solo folder.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, zipfile.BadZipFile,
            subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
