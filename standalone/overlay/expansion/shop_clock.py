"""Offline shop time. Never compute earned days from the editable wall clock."""
import json
from pathlib import Path
import sys
import threading
import time

_clock = None


class Elapsed:
    """Bridge launches with a saved checkpoint and Android's sleep-inclusive uptime."""
    def __init__(self, path, write, uptime, boot, network, wall):
        self.path, self.write = path, write
        self.uptime, self.boot = uptime, boot
        self.lock = threading.Lock()
        tick = uptime()
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
            if (not isinstance(old, dict) or not isinstance(old.get('boot'), str)
                    or any(type(old.get(k)) is not int or old[k] < 0
                           for k in ('tick','epoch','net_tick','net_epoch'))):
                raise ValueError('Invalid saved shop clock')
        except FileNotFoundError:
            old = None
        # The wall clock can label the very first calendar day only. The
        # first wallet starts at a fixed amount, independent of that date.
        if old is None:
            epoch = network or wall()
            net_tick = net_epoch = 0
        else:
            same = old['boot'] == boot and tick >= old['tick']
            elapsed = (tick - old['tick']) if same else (tick if boot and old['boot'] else 0)
            epoch = old['epoch'] + elapsed
            net_tick, net_epoch = old['net_tick'], old['net_epoch']
            # Compare two system network samples, never a sample and a user
            # timestamp. Preserve any offline progress already accounted for.
            if network and net_tick and network >= net_tick:
                epoch = max(epoch, net_epoch + network - net_tick)
        if network and (not net_tick or network >= net_tick):
            net_tick, net_epoch = network, epoch
        self.net_tick, self.net_epoch = net_tick, net_epoch
        self.base = epoch - tick
        self.saved_tick = tick
        self.save(tick)

    def save(self, tick):
        state = dict(boot=self.boot, tick=tick, epoch=self.base + tick,
                     net_tick=self.net_tick, net_epoch=self.net_epoch)
        self.write(str(self.path), json.dumps(state, separators=(',', ':')))
        self.saved_tick = tick

    def read(self):
        with self.lock:
            tick = max(self.saved_tick, self.uptime())
            if tick - self.saved_tick >= 60000:
                self.save(tick)
            return (self.base + tick) // 1000


def start(directory, write):
    """Start before serving any requests. No socket or external time service."""
    global _clock
    boot = ''
    network = 0
    try:
        from java import jclass
    except ImportError:
        if hasattr(sys, 'getandroidapilevel'):
            raise
        # The desktop standalone test service can also restart between buys.
        try:
            boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        except OSError:
            pass
        def uptime():
            if hasattr(time, 'CLOCK_BOOTTIME'):
                return time.clock_gettime_ns(time.CLOCK_BOOTTIME) // 1_000_000
            return time.monotonic_ns() // 1_000_000
    else:
        clock = jclass('android.os.SystemClock')
        def uptime():
            return int(clock.elapsedRealtime())
        try:
            app = jclass('com.chaquo.python.Python').getPlatform().getApplication()
            settings = jclass('android.provider.Settings$Global')
            value = settings.getInt(app.getContentResolver(), 'boot_count', -1)
            if value >= 0:
                boot = str(value)
        except Exception:
            pass  # Unknown boot. A decreasing uptime cannot earn credit.
        if jclass('android.os.Build$VERSION').SDK_INT >= 33:
            try:
                network = int(clock.currentNetworkTimeClock().millis())
            except Exception:
                pass  # The OS has no cached sample after an offline restart.
    _clock = Elapsed(directory/'.shop-clock-70.json', write, uptime, boot,
                     network, lambda: int(time.time() * 1000))


def now():
    """UTC for the shop calendar and attendance in the standalone service."""
    return _clock.read() if _clock else int(time.time())


def elapsed():
    """Use uptime even in the standalone-independent engine and unit tests."""
    return _clock.read() if _clock else int(time.monotonic())
