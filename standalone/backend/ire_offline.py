"""In-process game adapter. Called once by IreApp before starting Unity."""
from __future__ import annotations

from hashlib import sha256
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler
import io
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import socketserver
import sys
import tempfile
import threading
import zipfile

_HOST = '127.0.0.1'
_PORT = 18749
_AUTHORITY = f'{_HOST}:{_PORT}'
_GAME = re.compile(r'/patch/Android/251/(?:[0-9]{0,6}/)?(?:bundle_version\.txt|[a-z_0-9]+\.10birds|localize\.[a-z]{2,5})')
_BOOT = frozenset(('/service/serviceCheck', '/svr_info/Android/svr_2.5.1.txt'))
_HEADERS = frozenset(('Content-Type', 'Content-Range', 'Content-Encoding', 'Set-Cookie',
                      'ETag', 'Last-Modified', 'Accept-Ranges', 'Vary'))
_LIMIT = 1024 * 1024
_guard = threading.Lock()
_server = _thread = _home = None


def _catalog(files):
    """The Android app installs one data ZIP. Never extract into the save directory."""
    source = files / 'ire-data.zip'
    if source.is_symlink() or not 1 <= source.stat().st_size <= 64 * _LIMIT:
        raise ValueError('Invalid catalog')
    with source.open('rb') as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(_LIMIT), b''):
            digest.update(block)
    directory = files / 'ire-catalogs'
    directory.mkdir(mode=0o700, exist_ok=True)
    expected = directory / digest.hexdigest()
    if expected.is_dir() and not expected.is_symlink():
        return expected
    pending = Path(tempfile.mkdtemp(dir=directory, prefix='install-'))
    try:
        with zipfile.ZipFile(source) as archive:
            entries = archive.infolist()
            if len(entries) > 512 or sum(i.file_size for i in entries) > 64 * _LIMIT:
                raise ValueError('Invalid catalog size')
            for entry in entries:
                name = PurePosixPath(entry.filename)
                if name.is_absolute() or '..' in name.parts or name.as_posix() != entry.filename:
                    raise ValueError('Invalid catalog entry')
                target = pending / name
                target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with archive.open(entry) as data, target.open('xb') as output:
                    shutil.copyfileobj(data, output, 65536)
        if not (pending / 'ire_server.py').is_file() or not (pending / 'patch/Android/251/0/bundle_version.txt').is_file():
            raise ValueError('Incomplete catalog')
        pending.rename(expected)
        return expected
    finally:
        if pending.exists():
            shutil.rmtree(pending)


class _Transport(socketserver.ThreadingMixIn, socketserver.TCPServer):
    """Threaded for Unity bundle fetches. The game serializes save transactions."""
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 16

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(15)
        return sock, address


class _Request(BaseHTTPRequestHandler):
    # Never include the capability URL, cookies, profile IDs, or payloads in logs.
    def log_message(self, *args):
        pass

    def _error(self, code):
        self.send_response(code)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def _dispatch(self):
        base, _, query = self.path.partition('?')
        prefix, _, route = base[1:].partition('/')
        path = '/' + route
        if (self.client_address[0] != _HOST or self.headers.get_all('Host') != [_AUTHORITY]
                or not base.startswith('/') or not prefix.isascii()
                or not compare_digest(prefix, self.server.session)
                or self.headers.get('Origin') or self.headers.get('Transfer-Encoding')):
            return self._error(404)
        if self.command == 'POST':
            if path not in ('/patch', '/patch/'):
                return self._error(404)
        elif path not in _BOOT and not _GAME.fullmatch(path):
            return self._error(404)
        lengths = self.headers.get_all('Content-Length', ['0'])
        if len(lengths) != 1 or not re.fullmatch('[0-9]{1,8}', lengths[0]):
            return self._error(400)
        length = int(lengths[0])
        if length > _LIMIT or (length and self.command != 'POST'):
            return self._error(413)
        raw = self.rfile.read(length)
        if len(raw) != length:
            return self._error(400)
        environ = {
            'REQUEST_METHOD': self.command, 'SCRIPT_NAME': '', 'PATH_INFO': path,
            'QUERY_STRING': query, 'SERVER_NAME': _HOST, 'SERVER_PORT': str(_PORT),
            'SERVER_PROTOCOL': self.request_version, 'HTTP_HOST': _AUTHORITY,
            'REMOTE_ADDR': _HOST, 'CONTENT_TYPE': self.headers.get('Content-Type', ''),
            'CONTENT_LENGTH': str(length), 'wsgi.version': (1, 0), 'wsgi.url_scheme': 'http',
            'wsgi.input': io.BytesIO(raw), 'wsgi.errors': sys.stderr, 'wsgi.multithread': True,
            'wsgi.multiprocess': False, 'wsgi.run_once': False,
        }
        for header in ('Accept-Encoding', 'Range', 'Cookie', 'If-Modified-Since', 'If-None-Match'):
            val = self.headers.get(header)
            if val and len(val) <= 4096:
                environ['HTTP_' + header.upper().replace('-', '_')] = val
        def respond(status, headers, exc_info=None):
            self.send_response(int(status.split(' ', 1)[0]))
            for k, v in headers:
                if k in _HEADERS or k == 'Content-Length':
                    self.send_header(k, v)
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            return self.wfile.write
        result = self.server.app(environ, respond)
        try:
            if self.command != 'HEAD':
                for chunk in result:
                    self.wfile.write(chunk)
        finally:
            if hasattr(result, 'close'):
                result.close()

    def _game(self):
        try:
            self._dispatch()
        except (ConnectionError, TimeoutError):
            # The scene may close while a bundle or completed response is in flight.
            pass

    do_GET = do_HEAD = do_POST = _game


def status():
    return bool(_thread and _thread.is_alive())


def start(path):
    """Return Unity's process-private HTTP base. Recreating the Activity is idempotent."""
    global _server, _thread, _home
    files = Path(path).resolve(strict=True)
    with _guard:
        if _home is not None and files != _home:
            raise RuntimeError('Already running with another save directory')
        if status():
            return _server.base
        # Claim the loopback port before supplying a URL to Unity. A failure must
        # never fall back to a listener in another process or to an external host.
        srv = _Transport((_HOST, _PORT), _Request)
        try:
            srv.session = secrets.token_hex(24)
            srv.base = 'http://' + _AUTHORITY + '/' + srv.session
            catalog = _catalog(files)
            saves = files / 'ire-solo'
            saves.mkdir(mode=0o700, exist_ok=True)
            sys.dont_write_bytecode = True
            sys.path.insert(0, str(catalog))
            os.environ.update(
                IRE_DB_PATH=str(saves / 'players.json'), IRE_DB_DATA_DIR=str(catalog / 'DB_Data'),
                IRE_BUNDLES_DIR=str(catalog / 'Bundles'), IRE_EXTRA_BUNDLES=str(catalog / 'patch'),
                IRE_HTTP_BIND=_HOST, IRE_HTTP_PORT=str(_PORT), IRE_PUBLIC_URL=srv.base,
                IRE_SOLO='1', IRE_EDITION_SOLO='1', IRE_FESTIVALS='1', IRE_GUILD_RELOAD='1',
                IRE_CAMPAIGN_GRACE_SECONDS='3600', IRE_TRACE='0', IRE_LOCAL_SHOP='0',
            )
            from player_db import _AtomicFile
            from expansion import shop_clock
            shop_clock.start(saves, _AtomicFile.write)
            import ire_server as game
            if Path(game.__file__).resolve().parent != catalog:
                raise RuntimeError('Catalog changed while player was running')
            game.PUBLIC_URL = srv.base
            game.PATCH_URL = srv.base + '/patch/'
            game.app.config.update(DEBUG=False, TESTING=False, PROPAGATE_EXCEPTIONS=False)
            from crypto_utils import _aes_encode_urlsafe as encode, _aes_decode_urlsafe as decode
            probe = b'Ire\xff\x80\x00\x05'
            if encode(probe) != 'gW6DrrriHJ0uoYhk18lKpA$$' or decode(encode(probe)) != probe:
                raise RuntimeError('Incompatible game packet codec')
            # No loopback HTTP traffic is needed for the internal readiness probe.
            with game.app.test_client() as client:
                response = client.get('/healthz')
                if response.status_code != 200 or not response.get_json()['solo']:
                    raise RuntimeError('Missing local game tables')
            srv.app = game.app
            worker = threading.Thread(target=srv.serve_forever, name='IreLocal', daemon=True)
            worker.start()
            _thread, _server, _home = worker, srv, files
            return srv.base
        except BaseException:
            srv.server_close()
            raise
