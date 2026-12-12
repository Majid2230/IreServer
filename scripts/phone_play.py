"""Manual Ire 2.5.1 adapter for one Android device on an isolated, offline LAN.

See phone_play.md. No discovery, upstream resolver, port forwarding or settings
changes. The existing game server must already advertise the Mac's LAN address.
"""
import argparse
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
import re
import socketserver
import subprocess
import sys
from threading import Thread

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import emulator_dns
from scripts.android_x86 import relay


PRIVATE = tuple(IPv4Network(s) for s in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
SERVICE = "service.game.10birds.com"
EMULATOR = IPv4Address("10.0.2.2").packed


def validate(mac, phone, interfaces):
    """Check explicit, distinct host addresses against macOS ifconfig -a."""
    local, peer = IPv4Address(mac), IPv4Address(phone)
    if local == peer or not all(any(ip in net for net in PRIVATE) for ip in (local, peer)):
        raise ValueError("Expected two different RFC 1918 addresses")
    if re.search(r"^\s*inet\s+" + re.escape(phone) + r"\s", interfaces, re.M):
        raise ValueError("The phone cannot be a local address")
    for block in re.split(r"\n(?=\S)", interfaces):
        # Physical Wi-Fi/Ethernet ports. Exclude tunnels and virtual bridges.
        if not re.match(r"en\d+: flags=\d+<[^>]*\bUP\b", block) or "status: active" not in block:
            continue
        for address, mask in re.findall(r"^\s*inet\s+([.0-9]+)\s+netmask\s+(0x[\da-fA-F]+)", block, re.M):
            if address != mac:
                continue
            subnet = IPv4Network((mac, str(IPv4Address(int(mask, 16)))), strict=False)
            if all(subnet.network_address < ip < subnet.broadcast_address for ip in (local, peer)):
                return
    raise ValueError("Expected hosts on one active local subnet")


def endpoint(mac):
    return f"http://{mac}/patch/".encode("ascii")


def preflight(mac):
    # UpdateGUI takes the bundle URL from encrypted 10002.file_url. The
    # server builds that and the plain version file from the same PATCH_URL.
    for path, expected in ((relay.BOOT, b"0"), (relay.VERSION, endpoint(mac))):
        status, _, body = relay.upstream("GET", path)
        if status != 200 or body != expected:
            raise ValueError("Wrong server profile")
    status, _, revision = relay.upstream("GET", "/patch/Android/251/bundle_version.txt")
    if status != 200 or not revision.isdigit() or len(revision) > 6:
        raise ValueError("Android 251 bundle revision unavailable")


class OnePhone:
    def __init__(self, mac, phone):
        self.mac = mac
        self.phone = phone
        super().__init__((mac, self.port), self.handler)

    def verify_request(self, request, client_address):
        return client_address[0] == self.phone

    def handle_error(self, request, client_address):
        pass  # No request, cookie, client address or traceback logs.


class DNSHandler(socketserver.BaseRequestHandler):
    def handle(self):
        query, udp = self.request
        if self.client_address[0] != self.server.phone or len(query) > 1232:
            return
        reply = emulator_dns.answer(query)
        if reply is None:
            return
        # Only the fixed service A answer has an address. Never replace bytes
        # matching the emulator IP inside a question, ID or negative response.
        if reply[6:8] == b"\x00\x01" and reply.endswith(EMULATOR):
            reply = reply[:-4] + IPv4Address(self.server.mac).packed
        udp.sendto(reply, self.client_address)


class DNS(OnePhone, socketserver.UDPServer):
    port = 53
    handler = DNSHandler
    max_packet_size = 1233


class GameHandler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        pass

    def game(self):
        self.close_connection = True
        if self.client_address[0] != self.server.phone:
            return
        # BaseHTTPRequestHandler normalizes leading double slashes. Validate
        # the original target too, and never use a client-supplied destination.
        if self.requestline.split()[1] != self.path or not relay.allowed(self.command, self.path):
            return self.send_error(404)
        expected = SERVICE if self.path in (relay.BOOT, relay.VERSION) else self.server.mac
        hosts = self.headers.get_all("Host", [])
        if (len(hosts) != 1 or hosts[0].lower() not in (expected, expected + ":80") or
                any(h.lower() == "forwarded" or h.lower().startswith(("x-forwarded-", "proxy-"))
                    for h in self.headers)):
            return self.send_error(403)
        lengths = self.headers.get_all("Content-Length", ["0"])
        if ("Transfer-Encoding" in self.headers or len(lengths) != 1 or
                not re.fullmatch(r"[0-9]{1,7}", lengths[0])):
            return self.send_error(400)
        size = int(lengths[0])
        if size > relay.REQUEST_LIMIT or (size and self.command != "POST"):
            return self.send_error(413)
        body = self.rfile.read(size)
        if len(body) != size:
            return self.send_error(400)
        try:
            status, headers, data = relay.upstream(self.command, self.path, body, relay.selected(self.headers))
            if self.path == relay.VERSION:
                address = endpoint(self.server.mac)
                if status != 200 or (self.command == "GET" and data != address):
                    raise ValueError("Server profile changed")
                data = address
                headers["Content-Length"] = str(len(data))
        except (OSError, HTTPException, ValueError):
            return self.send_error(502)
        self.send_response_only(status)
        for key, value in headers.items():
            if key in relay.RETURN_HEADERS:
                self.send_header(key, value)
        if "Content-Length" not in headers:
            self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    do_GET = do_HEAD = do_POST = game


# TCPServer binds only the explicit numeric address. HTTPServer would also
# perform a reverse DNS lookup for its server name.
class HTTP(OnePhone, socketserver.ThreadingMixIn, socketserver.TCPServer):
    port = 80
    handler = GameHandler
    daemon_threads = True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--mac-ip", required=True)
    parser.add_argument("--phone-ip", required=True)
    args = parser.parse_args(argv)
    try:
        interfaces = subprocess.run(["/sbin/ifconfig", "-a"], capture_output=True, text=True,
                                    timeout=5, check=True).stdout
        validate(args.mac_ip, args.phone_ip, interfaces)
    except (ValueError, OSError, subprocess.SubprocessError):
        parser.error("Use two distinct private IPv4 hosts on the same active Mac Wi-Fi or Ethernet subnet.")
    try:
        preflight(args.mac_ip)
    except (ValueError, OSError, HTTPException):
        parser.error("Check the loopback server and temporary phone profile in scripts/phone_play.md.")
    try:
        with HTTP(args.mac_ip, args.phone_ip) as http, DNS(args.mac_ip, args.phone_ip) as dns:
            thread = Thread(target=dns.serve_forever, daemon=True)
            thread.start()
            try:
                print("Ire adapter running for one phone. Stop with Control-C.", flush=True)
                http.serve_forever()
            finally:
                dns.shutdown()
                thread.join()
    except KeyboardInterrupt:
        pass
    except OSError:
        parser.error("Could not open local TCP 80 and UDP 53. Check permissions and port availability.")


if __name__ == "__main__":
    main()
