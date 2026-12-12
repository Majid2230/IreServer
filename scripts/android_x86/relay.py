"""Foreground game-only HTTP transport for the opt-in live profile.

Requests travel across docker exec stdin/stdout. Both ends validate the method,
path and selected headers. The host never accepts an upstream URL from the guest.
"""
from base64 import b64decode, b64encode
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import sys
from threading import Lock

BOOT = "/service/serviceCheck"
VERSION = "/svr_info/Android/svr_2.5.1.txt"
PUBLIC = b"http://10.0.2.2:8080/patch/"
ASSET = re.compile(r"/patch/Android/251/(?:[0-9]{0,6}/)?(?:bundle_version\.txt|[a-z0-9_]+\.10birds|localize\.[a-z]{2,5})")
REQUEST_LIMIT = 1024 * 1024
RESPONSE_LIMIT = 16 * REQUEST_LIMIT
RETURN_HEADERS = ("Content-Type", "Set-Cookie", "Content-Range", "Accept-Ranges",
                  "Cache-Control", "ETag", "Last-Modified", "Content-Length")
LOCK = Lock()


def allowed(method, path):
    if method == "POST":
        return path in ("/patch", "/patch/")
    return method in ("GET", "HEAD") and (path in (BOOT, VERSION) or ASSET.fullmatch(path) is not None)


def selected(headers):
    result = {}
    for key in ("Cookie", "Content-Type", "Range", "If-None-Match", "If-Modified-Since"):
        value = headers.get(key, "")
        if isinstance(value, str) and len(value) <= 1024 and value and value.isascii() and value.isprintable():
            if key != "Cookie" or value.startswith("IREUD="):
                result[key] = value
    return result


def upstream(method, path, body=b"", headers=None):
    conn = HTTPConnection("127.0.0.1", 8080, timeout=20)
    try:
        conn.request(method, path, body=body or None, headers=selected(headers or {}))
        res = conn.getresponse()
        payload = res.read(RESPONSE_LIMIT + 1)
        if len(payload) > RESPONSE_LIMIT or 300 <= res.status < 400 and res.status != 304:
            raise ValueError("Unexpected response size or redirect")
        return res.status, {key: res.getheader(key) for key in RETURN_HEADERS if res.getheader(key)}, payload
    finally:
        conn.close()


def check_bootstrap():
    for path, required in ((BOOT, b"0"), (VERSION, PUBLIC)):
        status, _, data = upstream("GET", path)
        if status != 200 or data != required:
            raise ValueError("Expected an emulator-profile Ire server at 127.0.0.1:8080")


def check_server():
    check_bootstrap()
    status, _, data = upstream("GET", "/healthz")
    state = json.loads(data)
    if status != 200 or state.get("status") != "ready" or "251" not in state.get("android_builds", []):
        raise ValueError("Ire server did not report Android 251 ready")
    if state.get("solo") is not True:
        raise ValueError("Restart the single-player server with ./scripts/ire start")


def forward(message):
    method, path, headers, raw = message
    if not allowed(method, path):
        raise ValueError("Not a game request")
    body = b64decode(raw, validate=True)
    if len(body) > REQUEST_LIMIT or (method != "POST" and body):
        raise ValueError("Invalid request body")
    status, response_headers, data = upstream(method, path, body, selected(headers))
    return status, response_headers, b64encode(data).decode("ascii")


def host(reader, writer):
    """Relay a single verified sandbox until the terminal closes."""
    while True:
        line = reader.readline(REQUEST_LIMIT * 2)
        if not line:
            return
        if not line.endswith(b"\n"):
            raise ValueError("Incomplete relay frame")
        try:
            response = forward(json.loads(line))
        except (ValueError, OSError, HTTPException, TypeError, AttributeError):
            response = (502, {}, "")
        writer.write(json.dumps(response, separators=(",", ":")).encode() + b"\n")
        writer.flush()


class GameHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not log request payloads, cookies or identities.

    def handle_game(self):
        if not allowed(self.command, self.path):
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 <= length <= REQUEST_LIMIT or self.headers.get("Transfer-Encoding"):
                raise ValueError("Bad request length")
            body = self.rfile.read(length)
            packet = [self.command, self.path, selected(self.headers), b64encode(body).decode("ascii")]
            with LOCK:
                print(json.dumps(packet, separators=(",", ":")), flush=True)
                status, headers, encoded = json.loads(sys.stdin.buffer.readline(2 * RESPONSE_LIMIT))
            data = b64decode(encoded, validate=True)
        except (OSError, ValueError):
            self.send_error(502)
            return
        self.send_response(status)
        for key, value in headers.items():
            if key in RETURN_HEADERS:
                self.send_header(key, value)
        if "Content-Length" not in headers:
            self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    do_GET = do_POST = do_HEAD = handle_game


if __name__ == "__main__":
    # This process runs ONLY inside the isolated VM container. Closing docker
    # exec stdin must also free the local listener so the user can reconnect.
    import select
    from threading import Thread

    with ThreadingHTTPServer(("127.0.0.1", 8080), GameHandler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        poller = select.poll()
        poller.register(sys.stdin.fileno(), select.POLLHUP | select.POLLERR)
        while not poller.poll(1000):
            pass
        server.shutdown()
