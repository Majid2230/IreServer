# Optional Android phone play on an isolated LAN

Use this manual setup if software emulation is too slow. You need a Mac with the local Ire Compose image already built, Python 3.11 or later, and your own Android test device that can run 32-bit apps. Start with the unmodified Ire 2.5.1 APK and its matching build 132 expansion already installed.

**This uses the existing Mac server saves.** A different Android device normally gets its own character. The separate Android-x86 private sandbox keeps its own saves. Finish any active game and close the emulator before switching. To back up an existing character while the Mac server is running, run `scripts/ire backup`.

## Prepare a private network

Use an isolated Wi-Fi or Ethernet network with no internet route, forwarding, VPN, cellular fallback or other clients. The Mac and phone must be able to reach each other directly. Keep this network offline throughout play. The adapter filters by source IP, which anyone on a shared network could impersonate.

Check the Mac and phone IPv4 addresses. Use two distinct private addresses on the same subnet. Record your phone's original Wi-Fi and DNS settings. Use this method only if you can manually select the Mac as the phone's sole DNS server on this test network and restore your settings afterward.

## Start from the repository root

Replace the two example addresses below with your own. Use the same local Docker context and checkout as the regular server to retain its save volume. The first command stops the emulator services and leaves the volume in place.

```sh
scripts/ire stop
MAC_IP=192.168.72.10
PHONE_IP=192.168.72.11
IRE_PUBLIC_URL="http://$MAC_IP" IRE_PORT=8080 IRE_LOCAL_SHOP=0 \
  docker compose -f compose.yaml up -d --no-build --pull never --wait server
python3 -B scripts/phone_play.py --mac-ip "$MAC_IP" --phone-ip "$PHONE_IP"
```

The Compose server stays on loopback. Its temporary URL must match the Mac's address because the app reads both the version file and the encrypted bundle URL. The adapter checks this before listening on the selected Mac address at TCP 80 and UDP 53. If either port is unavailable, stop and restore the emulator profile below. Keep this terminal open during play.

On the test phone, temporarily select the Mac IPv4 as the only DNS server for that isolated Wi-Fi connection. Keep the phone on this network even though Android may report no internet. Launch Ire and use device login. The resolver supplies an address only for `service.game.10birds.com`. External accounts, payment services, admin pages and the browser shop are unavailable through this adapter.

## Stop and restore

1. Let any in-game save finish, then close Ire. Press Control-C in the Mac terminal.
2. Restore the phone's original network and DNS settings before reconnecting to any other network.
3. Return to the emulator configuration with the existing local image and saves.

```sh
docker compose -f compose.yaml -f compose.emulator.yaml up -d --no-build --pull never --wait
scripts/ire status
unset MAC_IP PHONE_IP
```

The adapter makes no settings changes. If either IP changes, stop it and repeat setup with the current addresses. Never delete the Compose volume to switch profiles.

The synthetic tests run with `python3 -B -m unittest discover -s tests -p 'test_phone_play.py'`. They simulate both protocols without opening sockets or contacting a phone. Physical-device play has not been verified.
