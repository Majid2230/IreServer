"""A single Mac Wi-Fi listener for the existing Solo Edition player."""
import base64, fcntl, hashlib, hmac, ipaddress, json, os, re, signal
import socket, subprocess, sys, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.umask(0o077)
HERE = Path(__file__).resolve().parent
RUNTIME = HERE / '.runtime'
EDITION = HERE.parent / 'Ire Solo Edition'
SCRIPTS = EDITION / 'server/scripts/android_x86'
sys.path.insert(0, str(SCRIPTS))
import relay, solo

APK = HERE / 'Ire-Solo-WiFi.apk'
BASE = (RUNTIME / 'base.txt').read_text().strip()
INFO = urllib.parse.urlsplit(BASE)
TOKEN = INFO.path
SETUP = '/play/' + (RUNTIME / 'setup.txt').read_text().strip()
if not (INFO.scheme == 'http' and INFO.port == 18451 and re.fullmatch(r'/[0-9a-f]{32}', TOKEN)
        and re.fullmatch(r'/play/[0-9a-f]{32}', SETUP)):
    raise ValueError('Invalid game configuration')
ADDRESS = str(ipaddress.IPv4Address(INFO.hostname))
PORT = INFO.port
NET = ipaddress.IPv4Network(ADDRESS + '/24', strict=False)
if not any(NET.subnet_of(ipaddress.ip_network(n)) for n in ('192.168.0.0/16','10.0.0.0/8','172.16.0.0/12')):
    raise ValueError('A private home Wi-Fi address is required')
URL = 'http://' + INFO.netloc + SETUP + '/'
STOP = RUNTIME / 'stop'
READY = RUNTIME / 'listening'
SERVER_LOCK = RUNTIME / 'server.lock'

def wifi_check():
    addr = subprocess.run(['/usr/sbin/ipconfig','getifaddr','en0'], capture_output=True, text=True).stdout.strip()
    mask = subprocess.run(['/usr/sbin/ipconfig','getoption','en0','subnet_mask'], capture_output=True, text=True).stdout.strip()
    if addr != ADDRESS or mask != str(NET.netmask):
        raise RuntimeError(f'This phone build needs the Mac at {ADDRESS} on the original Wi-Fi subnet.')

def start_api():
    solo.local_engine()
    vm = solo.checked_state(solo.VM)
    api = solo.checked_state(solo.API, vm)
    if not vm or not api:
        raise RuntimeError('Start and close the Mac Solo Edition once to prepare the game server.')
    solo.check_volume(required=True)
    if not vm['State']['Running']:
        solo.resume(solo.VM, vm)
    if not api['State']['Running'] or api['State']['Paused']:
        # A cold Docker start may require its network namespace owner to be active.
        paused = bool(vm['State']['Paused'])
        if paused:
            solo.docker('unpause', vm['Id'])
        try:
            solo.resume(solo.API, api)
        finally:
            if paused:
                solo.docker('pause', vm['Id'])
    for i in range(45):
        state = solo.checked_state(solo.API, solo.checked_state(solo.VM))
        if state['State'].get('Health',{}).get('Status') == 'healthy':
            return state['Id']
        time.sleep(1)
    raise RuntimeError('The Solo Edition API is still starting. Try again in a moment.')

class Pipe:
    """One ordered connection, with no Docker ports and no automatic POST retries."""
    def __init__(self, container, base=BASE):
        src = (SCRIPTS/'relay.py').read_text().split('if __name__ == "__main__":')[0]
        src += '\n' + (HERE/'relay_worker.py').read_text()
        self.guard = threading.Lock()
        self.proc = subprocess.Popen(['docker','exec','-i',container,'python','-B','-u','-c',src],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.proc.stdin.write((base + '/patch/\n').encode())
        self.proc.stdin.flush()
        if self.proc.stdout.readline(64) != b'READY\n':
            self.close()
            raise RuntimeError('The local Solo Edition service failed its startup check.')
    def request(self, method, path, headers, body):
        if not relay.allowed(method,path):
            raise ValueError('Invalid route')
        line = json.dumps([method,path,relay.selected(headers),base64.b64encode(body).decode()]).encode()
        with self.guard:
            self.proc.stdin.write(line + b'\n')
            self.proc.stdin.flush()
            response = self.proc.stdout.readline(2 * relay.RESPONSE_LIMIT)
        status, headers, content = json.loads(response)
        return status, headers, base64.b64decode(content, validate=True)
    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=4)
        except (OSError,subprocess.TimeoutExpired):
            self.proc.terminate()
        self.proc.stdout.close()

class PhoneHandler(BaseHTTPRequestHandler):
    server_version = 'Ire'
    sys_version = ''
    def log_message(self, *args):
        pass
    def setup(self):
        super().setup()
        self.connection.settimeout(25)
    def respond(self, status, content=b'', kind='text/plain', headers=None):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(content)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        for key,value in (headers or {}).items():
            if key in relay.RETURN_HEADERS and key not in ('Content-Length','Content-Type','Cache-Control'):
                self.send_header(key,value)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(content)
    def download(self):
        with APK.open('rb') as f:
            size = os.fstat(f.fileno()).st_size
            first,last = 0,size-1
            r = self.headers.get('Range')
            if r is not None:
                m = re.fullmatch(r'bytes=([0-9]{1,12})-([0-9]{0,12})',r)
                if m:
                    first = int(m[1])
                    if m[2]:
                        last = min(last,int(m[2]))
                if not m or first>last:
                    return self.respond(416,headers={'Content-Range':f'bytes */{size}'})
            self.send_response(206 if r else 200)
            if r:
                self.send_header('Content-Range',f'bytes {first}-{last}/{size}')
            self.send_header('Accept-Ranges','bytes')
            self.send_header('Content-Disposition','attachment; filename="Ire-Solo-WiFi-48.apk"')
            self.send_header('Content-Type','application/vnd.android.package-archive')
            self.send_header('Cache-Control','private, no-store')
            self.send_header('Content-Length',str(last-first+1))
            self.end_headers()
            if self.command != 'HEAD':
                f.seek(first)
                while f.tell() <= last:
                    part = f.read(min(last-f.tell()+1, 256*1024))
                    if not part:
                        break
                    self.wfile.write(part)
    def route(self):
        if (self.headers.get_all('Host') != [self.server.authority] or
            self.headers.get_all('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[])) > 1 or
            not self.path.isascii() or self.path.startswith('//') or len(self.path)>512):
            return self.respond(400)
        length = self.headers.get('Content-Length','0')
        if not re.fullmatch(r'[0-9]{1,8}',length) or int(length)>relay.REQUEST_LIMIT:
            return self.respond(413)
        length = int(length)
        if self.command in ('GET','HEAD') and length:
            return self.respond(400)
        if self.command in ('GET','HEAD') and self.path.startswith(SETUP+'/'):
            if self.path == SETUP+'/':
                return self.respond(200,(HERE/'setup.html').read_bytes(),'text/html; charset=utf-8')
            if self.path == SETUP+'/'+APK.name:
                return self.download()
        prefix, path = self.path[:len(TOKEN)], self.path[len(TOKEN):]
        if not hmac.compare_digest(prefix,TOKEN) or not relay.allowed(self.command,path):
            return self.respond(404)
        body = self.rfile.read(length)
        if len(body)!=length:
            return self.respond(400)
        try:
            status, headers, data = self.server.pipe.request(self.command,path,self.headers,body)
        except (ValueError, OSError):
            return self.respond(503)
        if status >= 400:
            return self.respond(status)
        if self.command=='HEAD' and 'Content-Length' in headers:
            self.send_response(status)
            for k,v in headers.items():
                if k in relay.RETURN_HEADERS:
                    self.send_header(k,v)
            self.end_headers()
            return
        self.respond(status,data,headers.get('Content-Type','application/octet-stream'),headers)
    def handle_phone(self):
        try:
            self.route()
        except (OSError,socket.timeout):
            self.close_connection=True
    do_GET = do_HEAD = do_POST = handle_phone

class PhoneServer(ThreadingHTTPServer):
    daemon_threads = False
    def __init__(self,addr,pipe):
        self.pipe = pipe
        self.slots = threading.BoundedSemaphore(14)
        super().__init__(addr,PhoneHandler)
        self.authority = '%s:%d' % self.server_address
    def verify_request(self,request,client_address):
        return ipaddress.IPv4Address(client_address[0]) in NET
    def process_request(self,req,addr):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(req)
            return
        super().process_request(req,addr)
    def process_request_thread(self,req,addr):
        try:
            super().process_request_thread(req,addr)
        finally:
            self.slots.release()
    def handle_error(self,*args):
        pass

def in_use():
    with SERVER_LOCK.open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False

def serve():
    with SERVER_LOCK.open('a') as lock, (EDITION/'.runtime'/'player.lock').open('a') as player:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        READY.unlink(missing_ok=True)
        STOP.unlink(missing_ok=True)
        try:
            fcntl.flock(player, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Close the Solo Edition desktop player before starting Wi-Fi play.') from None
        wifi_check()
        if solo.checksum(APK) != (HERE/'SHA256.txt').read_text().split()[0]:
            raise RuntimeError('The Ire phone download failed its checksum.')
        pipe = Pipe(start_api())
        try:
            with PhoneServer((ADDRESS,PORT),pipe) as httpd:
                httpd.timeout = .4
                signal.signal(signal.SIGTERM,lambda *_:STOP.touch())
                READY.touch()
                check_at = time.monotonic()+20
                while not STOP.exists() and pipe.proc.poll() is None:
                    httpd.handle_request()
                    if time.monotonic() > check_at:
                        wifi_check()
                        check_at = time.monotonic()+20
        finally:
            READY.unlink(missing_ok=True)
            pipe.close()
            solo.backup_after_pause()

def start():
    if not in_use():
        READY.unlink(missing_ok=True)
        with (RUNTIME/'service.log').open('w') as log:
            proc = subprocess.Popen([sys.executable,'-B','-u',str(HERE/'phone.py'),'serve'],
                            cwd=HERE,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
                            start_new_session=True,close_fds=True)
        for i in range(760):
            if proc.poll() is not None:
                print((RUNTIME/'service.log').read_text().strip(),file=sys.stderr)
                raise RuntimeError('Wi-Fi did not start. Check Docker and the Mac Wi-Fi address.')
            if READY.exists() and in_use():
                break
            time.sleep(.25)
    if not READY.exists() or not in_use():
        raise RuntimeError('The Wi-Fi service is still starting or stopping. Check again shortly.')
    print('Ire is running on home Wi-Fi. Keep this Mac awake and Docker open.')
    print('Scan Ire Wi-Fi QR.png on your phone. Use Stop Ire Wi-Fi.command when finished.')

def stop():
    if in_use():
        STOP.touch()
        for i in range(200):
            if not in_use():
                break
            time.sleep(.25)
        if in_use():
            raise RuntimeError('Waiting for a download or backup to finish. Check again shortly.')
    print('Ire Wi-Fi is off. The Mac game server and save are preserved.')

if __name__ == '__main__':
    try:
        command = sys.argv[1] if len(sys.argv)>1 else 'start'
        {'start':start,'stop':stop,'serve':serve}[command]()
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
        sys.exit(str(e))
