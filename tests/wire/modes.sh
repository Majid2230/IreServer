#!/bin/sh
# Exercise the Android client's actual packet and JSON implementations, offline.
set -eu
cd "$(dirname "$0")/../.."
apk=${1:?usage: tests/wire/modes.sh /absolute/path/to/com.tenbirds.ire.apk}
case "${2:-solo}" in
    solo) solo=1; phases="solo-fresh solo-resume" ;;
    archive) solo=0; phases="fresh resume" ;;
    *) echo "Expected solo or archive" >&2; exit 2 ;;
esac
tmp=$(mktemp -d)
server=""
saves=""
cleanup() {
    if [ -n "$server" ]; then docker rm -f "$server" >/dev/null || :; fi
    if [ -n "$saves" ]; then docker volume rm "$saves" >/dev/null || :; fi
    rm -f "$tmp/BMNet.dll" "$tmp/JsonFx.Json.dll" "$tmp/Modes.cs"
    rmdir "$tmp"
}
trap cleanup EXIT
for lib in BMNet.dll JsonFx.Json.dll; do
    unzip -p "$apk" "assets/bin/Data/Managed/$lib" > "$tmp/$lib"
done
cp tests/wire/Modes.cs "$tmp/"
mono_image=$(docker build -q tests/wire)
server_image=$(docker build -q .)
saves=$(docker volume create)
for phase in $phases; do
    server=$(docker run -d -e IRE_SOLO="$solo" -e IRE_GUILD_RELOAD="$solo" --read-only --tmpfs /tmp --network none -v "$saves:/data" "$server_image")
    count=0
    until docker exec "$server" python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/healthz',timeout=2)" 2>/dev/null; do
        count=$((count+1))
        if [ "$count" -ge 30 ]; then docker logs "$server"; exit 1; fi
        sleep 1
    done
    COPYFILE_DISABLE=1 tar --format=ustar -C "$tmp" -cf - BMNet.dll JsonFx.Json.dll Modes.cs |
      docker run --rm --network "container:$server" -i --read-only --cap-drop ALL \
        --security-opt=no-new-privileges:true --tmpfs /tmp:uid=10001,gid=10001,mode=0700 \
        --cpus=1 --memory=320m --pids-limit=48 "$mono_image" sh -ec '
          tar -xf -
          mcs -r:BMNet.dll -r:JsonFx.Json.dll Modes.cs -out:Modes.exe
          timeout 60 mono Modes.exe "$1"
        ' sh "$phase"
    docker rm -f "$server" >/dev/null
    server=""
done
