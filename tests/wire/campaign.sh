#!/bin/sh
# Android 2.5.1, four characters and four server restarts on a disposable volume.
set -eu
cd "$(dirname "$0")/../.."
apk=${1:?usage: tests/wire/campaign.sh /absolute/path/to/com.tenbirds.ire.apk}
tmp=$(mktemp -d)
server=""
saves=""
cleanup() {
    if [ -n "$server" ]; then docker rm -f "$server" >/dev/null || :; fi
    if [ -n "$saves" ]; then docker volume rm "$saves" >/dev/null || :; fi
    rm -f "$tmp/BMNet.dll" "$tmp/JsonFx.Json.dll" "$tmp/Modes.cs" "$tmp/Campaign.cs" "$tmp/Endgame.cs"
    rmdir "$tmp"
}
trap cleanup EXIT
for lib in BMNet.dll JsonFx.Json.dll; do
    unzip -p "$apk" "assets/bin/Data/Managed/$lib" > "$tmp/$lib"
    test -s "$tmp/$lib"
done
cp tests/wire/Modes.cs tests/wire/Campaign.cs tests/wire/Endgame.cs "$tmp/"
mono_image=$(docker build -q tests/wire)
server_image=$(docker build -q .)
saves=$(docker volume create)
for phase in fresh resume finish endgame endgame-resume; do
    server=$(docker run -d --network none --read-only --tmpfs /tmp --cap-drop ALL \
        --security-opt=no-new-privileges:true -e IRE_SOLO=1 -v "$saves:/data" "$server_image")
    count=0
    until docker exec "$server" python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/healthz',timeout=2)" 2>/dev/null; do
        count=$((count+1))
        if [ "$count" -ge 30 ]; then docker logs "$server"; exit 1; fi
        sleep 1
    done
    COPYFILE_DISABLE=1 tar --format=ustar -C "$tmp" -cf - BMNet.dll JsonFx.Json.dll Modes.cs Campaign.cs Endgame.cs |
      docker run --rm --network "container:$server" -i --read-only --cap-drop ALL \
        --security-opt=no-new-privileges:true --tmpfs /tmp:uid=10001,gid=10001,mode=0700 \
        --cpus=1 --memory=320m --pids-limit=48 "$mono_image" sh -ec '
          tar -xf -
          mcs -r:BMNet.dll -r:JsonFx.Json.dll -main:Campaign Modes.cs Campaign.cs Endgame.cs -out:Campaign.exe
          timeout 600 mono Campaign.exe "$1"
        ' sh "$phase"
    docker rm -f "$server" >/dev/null
    server=""
done
