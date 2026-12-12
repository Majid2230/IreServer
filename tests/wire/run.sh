#!/bin/sh
# Run an isolated server and the C# client on the same loopback network.
set -eu
cd "$(dirname "$0")/../.."
apk=${1:-}
tmp=$(mktemp -d)
if [ -n "$apk" ]; then
    for lib in BMNet.dll JsonFx.Json.dll; do
        unzip -p "$apk" "assets/bin/Data/Managed/$lib" > "$tmp/$lib"
    done
    cp tests/wire/Probe.cs "$tmp/"
fi
docker build -t ireserver-mono-test tests/wire
docker build -t ireserver-wire-test .
saves=$(docker volume create)
server=""
cleanup() {
    if [ -n "$server" ]; then docker rm -f "$server" >/dev/null; fi
    docker volume rm "$saves" >/dev/null
    rm -f "$tmp/BMNet.dll" "$tmp/JsonFx.Json.dll" "$tmp/Probe.cs"
    rmdir "$tmp"
}
trap cleanup EXIT
start_test_server() {
    server=$(docker run -d --read-only --tmpfs /tmp --network none -v "$saves:/data" ireserver-wire-test)
}
start_test_server
probe() {
    count=0
    until docker exec "$server" python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/healthz',timeout=2)" 2>/dev/null; do
        count=$((count+1))
        if [ "$count" -ge 30 ]; then docker logs "$server"; exit 1; fi
        sleep 1
    done
    if [ -n "$apk" ]; then
        COPYFILE_DISABLE=1 tar --format=ustar -C "$tmp" -cf - BMNet.dll JsonFx.Json.dll Probe.cs |
        docker run --rm --network "container:$server" -i --read-only --cap-drop ALL \
          --security-opt=no-new-privileges:true --tmpfs /tmp:uid=10001,gid=10001,mode=0700 \
          --cpus=1 --memory=320m --pids-limit=48 ireserver-mono-test sh -ec '
            tar -xf -
            mcs -define:ORIGINAL_CLIENT -r:BMNet.dll -r:JsonFx.Json.dll Probe.cs -out:Probe.exe
            timeout 25 mono Probe.exe 2.5.1 "$1"
        ' sh "$1"
        return
    fi
    COPYFILE_DISABLE=1 tar --format=ustar -cf - Ire_Game.zip tests/wire/Probe.cs | docker run --rm --network "container:$server" -i ireserver-mono-test sh -ec '
        tar -xf -
        python -m zipfile -e Ire_Game.zip source
        # Restore the missing byte cast in the archived source, in this disposable copy only.
        sed -i "/static byte ParseByte/,/^\s*}/s/return target.Parse(0);/return target.Parse((byte)0);/" source/BMNet/GlobalParser.cs
        mcs -out:Probe.exe -r:System.Web.Extensions source/BMNet/*.cs tests/wire/Probe.cs
        mono Probe.exe 2.5.0 "$1"
        mono Probe.exe 2.5.1 "$1"
    ' sh "$1"
}
probe fresh
docker rm -f "$server" >/dev/null
server=""
start_test_server
probe resume
