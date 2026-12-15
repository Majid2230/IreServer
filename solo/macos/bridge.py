"""Local pipe only. The paired Mac application owns stdin and stdout."""
import os, sys, struct, queue, threading, time, fcntl, re, subprocess, signal
from pathlib import Path
from contextlib import ExitStack

def packet(kind, data):
    if closed.is_set():
        return
    if isinstance(data, str):
        data = data.encode("utf-8")
    try:
        for part in (struct.pack(">cI",kind,len(data)), data):
            remain = memoryview(part)
            while remain:
                remain = remain[os.write(pipe,remain):]
    except (OSError, BrokenPipeError):
        closed.set()

closed = threading.Event()
reconnecting = threading.Event()
events = queue.Queue(maxsize=256)
def listen():
    try:
        pending = b''
        while not closed.is_set():
            block = os.read(0,4096)
            if not block:
                return
            *lines, pending = (pending + block).split(b'\n')
            if len(pending)>128:
                return
            for line in lines:
                if line==b'quit':
                    return
                if reconnecting.is_set() and line.startswith((b'touch ',b'key ')):
                    continue
                events.put(line.decode('ascii'))
    finally:
        closed.set()

def handle(cmd,controls,enabled):
    words=cmd.split()
    if cmd=='release':
        controls.unfocus()
    elif cmd in ('combat','typing'):
        controls.unfocus()
        controls.combat = cmd=='combat'
    elif cmd in ('mute','sound'):
        return cmd=='sound'
    elif len(words)==4 and words[0]=='touch' and words[1] in ('down','drag','up'):
        x,y=map(int,words[2:])
        if 0<=x<=32767 and 0<=y<=32767:
            controls.pointer(x,y,{'down':True,'up':False,'drag':None}[words[1]])
    elif len(words)==3 and words[0]=='key' and words[1] in ('down','up'):
        name=words[2]
        if re.fullmatch(r'[a-zA-Z0-9]|Up|Down|Left|Right|semicolon|Return|BackSpace|space|Escape',name):
            controls.key(name, words[1]=='down')
    return enabled

def view(vm,retry,enabled,combat):
    import display, audio_output
    active = False
    controls=display.ViewerControls(wasd=True)
    controls.combat=combat
    next_budget=0
    last=None
    with display.ViewerLink(vm) as link, display.BudgetFeed(vm) as budget, ExitStack() as sound:
        while not closed.is_set() and not retry.is_set():
            for _ in range(128):
                try: cmd=events.get_nowait()
                except queue.Empty:break
                enabled=handle(cmd,controls,enabled)
            if active!=enabled:
                if enabled:sound.enter_context(audio_output.playback(vm))
                else:sound.close()
                active=enabled
            frame=link.tick(controls)
            if frame:
                head=re.match(br'P6\n(\d+) (\d+)\n255\n',frame)
                if not head:raise ValueError('The game display header is unreadable.')
                w,h=map(int,head.groups())
                if not(1<=w<=4096 and 1<=h<=4096 and w*h*3==len(frame)-head.end()):
                    raise ValueError('The game display size changed unexpectedly.')
                packet(b'F',frame)
                reconnecting.clear()
            now=time.monotonic()
            if now>=next_budget:
                nxt=budget.read()
                if nxt!=last:
                    packet(b'B',nxt)
                    last=nxt
                next_budget=now+.32
            closed.wait(.0025)
        controls.unfocus()
        # Closing the guest stream releases any remaining held inputs.
    return enabled,controls.combat

def launch(edition):
    sys.path.insert(0,str(edition/'server/scripts/android_x86'))
    import solo
    if solo.EDITION.resolve()!=edition.resolve():raise RuntimeError('Ire Solo Edition could not be located.')
    os.environ['IRE_MAC_SCREEN']='800'
    packet(b'S','Checking the local game files')
    values=solo.manifest(edition/'sha256.json')
    runtime=edition/'.runtime'
    runtime.mkdir(mode=0o700,exist_ok=True)
    with (runtime/'player.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Ire is already open. Close the other player or stop Ire Wi-Fi, then reopen this app.') from None
        packet(b'S','Connecting to Docker Desktop')
        solo.local_engine()
        if closed.is_set():return
        old=solo.checked_state(solo.VM)
        if old and old['State']['Paused']:solo.backup_after_pause()
        enabled,combat='--silent' not in sys.argv,True
        for attempt in range(2):
            if closed.is_set():return
            stopped,retry=threading.Event(),threading.Event()
            watcher=None
            packet(b'S','Preparing the local server and player')
            try:
                previous=solo.provision(values,audio=True)
                if closed.is_set():return
                if attempt==0 and isinstance(previous,tuple) and len(previous)==2:
                    watcher=threading.Thread(target=solo.watch_resume,args=(previous,stopped,retry),
                                             name='Ire resume check',daemon=True)
                    watcher.start()
                packet(b'S','Starting the game · A cold start can take a few minutes')
                solo.launch_game(closed)
                if closed.is_set():return
                if not retry.is_set():
                    packet(b'S','Opening the game window')
                    enabled,combat=view(solo.VM,retry,enabled,combat)
            finally:
                stopped.set()
                if watcher is not None:watcher.join()
                # Both attempts hold the same exclusive player lock.
                state=solo.checked_state(solo.VM)
                if state and state['State']['Running'] and not state['State'].get('Paused'):
                    solo.docker('pause',solo.VM)
                    solo.backup_after_pause()
            if closed.is_set() or not retry.is_set():return
            # Re-enter provision for its fresh save and foreground checks.
            # Retain user preferences, never replay old touches on the new guest.
            reconnecting.set()
            while True:
                try:cmd=events.get_nowait()
                except queue.Empty:break
                if cmd in ('mute','sound'):enabled=cmd=='sound'
                if cmd in ('combat','typing'):combat=cmd=='combat'
            packet(b'B','Reconnecting after an Android timeout…')

if __name__=='__main__':
    pipe=os.dup(1)
    os.dup2(2,1)
    signal.signal(signal.SIGTERM,lambda *_:closed.set())
    threading.Thread(target=listen,daemon=True).start()
    try:
        launch(Path(sys.argv[1]).resolve())
    except Exception as exc:
        if isinstance(exc,subprocess.SubprocessError):
            msg='The local Android player did not start. Check Docker Desktop, then reopen Ire.'
        else:
            msg=str(exc)[:360] or 'The private player stopped unexpectedly.'
        packet(b'E',msg)
        print(msg,file=sys.stderr,flush=True)
        sys.exit(1)
