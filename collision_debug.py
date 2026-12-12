"""Opt-in, bounded diagnostic capture from the selected robot's existing channel."""
import asyncio
import contextlib
import datetime as dt
import json
import logging
import traceback
import re
import time
from pathlib import Path
from version import VERSION
from controls import CollisionFeed, local_available

MAX_BYTES = 8 * 1024 * 1024
MAX_PAYLOAD = 32768
MARKERS = {'0': 'baseline', '1': 'left', '2': 'center', '3': 'right', '4': 'released'}
_SENSITIVE = re.compile(r'password|passwd|passcode|token|secret|credential|(?:^|_)pin(?:$|_)|(?:^|_)key(?:$|_)|localkey|local_key|auth|rriot|(?:^|_)uid(?:$|_)|duid|deviceid|device_id|clientid|client_id|user|email|ssid|bssid|(?:^|_)mac(?:$|_)|(?:^|_)ip(?:$|_)|url|uri|host|sdp|ice_|camera_pin|certificate|fingerprint', re.I)
_SAFE_KEY = re.compile(r'^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}$')
_SAFE_ENUMS = {'ok','error','failed','fail','unknown_method','unsupported','left','right','front','center','centre','rear','back','none','true','false','pressed','released','collision','bumper','obstacle','stop','start','idle','active','normal','success','both'}
_EVENT = re.compile(r'^[a-zA-Z_][a-zA-Z0-9_]{0,63}$')


def clean(value, depth=0, field=''):
    """Retain numeric telemetry and nested JSON, not opaque strings or binary content."""
    if depth > 12:
        return '[depth limit]'
    if value is None or type(value) in (bool, int, float):
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        if len(value) > MAX_PAYLOAD:
            return {'binary_bytes': len(value)}
        try:
            text = bytes(value).decode('utf-8')
        except UnicodeError:
            return {'binary_bytes': len(value)}
        if text.lstrip().startswith(('{', '[')):
            return clean(text, depth + 1, field)
        return {'binary_bytes': len(value)}
    if isinstance(value, str):
        if len(value) <= MAX_PAYLOAD and value.lstrip().startswith(('{', '[')):
            try:
                return clean(json.loads(value), depth + 1, field)
            except (ValueError, RecursionError):
                pass
        if value.lower() in _SAFE_ENUMS:
            return value
        if field in ('method', 'event', 'type', 'name') and _EVENT.fullmatch(value) and re.search(r'bumper|collision|obstacle|avoid|^app_rc_|^get_status$|^set_custom_mode$', value, re.I) and not _SENSITIVE.search(value):
            return value
        return {'redacted_string_length': len(value)}
    if isinstance(value, dict):
        out = {}
        for k, v in list(value.items())[:256]:
            k = getattr(k, 'value', k)
            if not isinstance(k, (str, int)):
                continue
            k = str(k)
            if _SENSITIVE.search(k):
                continue
            if not _SAFE_KEY.fullmatch(k) or (len(k) > 24 and not re.search(r'[_\-.]', k)):
                continue
            out[k] = clean(v, depth+1, k)
        return out
    if isinstance(value, (list, tuple)):
        return [clean(v, depth+1, field) for v in value[:256]]
    return {'object_type': type(value).__name__}


class Capture:
    def __init__(self, path):
        self.path = Path(path)
        self.file = self.path.open('x', encoding='utf-8', newline='\n', buffering=1)
        self.started = time.monotonic()
        self.marker = 'baseline'
        self.size = self.count = self.messages = 0
        self.full = False
        self.error = False
        self.record('start', version=VERSION, marker=self.marker)

    def record(self, kind, **fields):
        if self.full or self.error or self.file.closed:
            return
        try:
            line = json.dumps({'elapsed_s': round(time.monotonic()-self.started, 4), 'kind': kind,
                               'phase': self.marker, **fields}, ensure_ascii=True, separators=(',', ':'), allow_nan=False) + '\n'
            n = len(line.encode('utf-8'))
            if self.size + n > MAX_BYTES:
                self.full = True
                print('Collision log reached 8 MiB; capture stopped. Driving unchanged.')
                return
            self.file.write(line)
            self.size += n
            self.count += 1
        except (OSError, ValueError, TypeError, RecursionError):
            self.error = True
            print('Collision capture stopped: log write/encoding error.')

    def mark(self, key):
        if key in MARKERS:
            self.marker = MARKERS[key]
            self.record('marker', marker=self.marker)
            try:
                self.file.flush()
            except OSError:
                self.error = True
                print('Collision capture stopped: log flush error.')
            print('Collision marker:', self.marker)

    def message(self, message):
        # The channel delivers decrypted RoborockMessage objects, including unsolicited messages.
        try:
            self.messages += 1
            self.record('device_message', protocol=clean(getattr(getattr(message, 'protocol', None), 'value', getattr(message, 'protocol', None))),
                        sequence=clean(getattr(message, 'seq', None)), payload=clean(getattr(message, 'payload', None)))
        except Exception:
            self.record('capture_error', source='device_message')

    def rpc(self, method, result=None, params=None, error=None):
        # No raw camera credentials or authorization requests; only operational telemetry.
        if method in ('get_status', 'app_rc_start', 'app_rc_move', 'app_rc_stop', 'app_rc_end', 'app_charge', 'app_spot', 'app_stop', 'set_custom_mode'):
            try:
                self.record('rpc', method=method, params=clean(params), result=clean(result), error=error)
            except Exception:
                self.record('capture_error', source='rpc')

    def datachannel(self, value):
        try:
            self.record('webrtc_message', payload=clean(value))
        except Exception:
            self.record('capture_error', source='webrtc')

    def close(self):
        try:
            self.record('end', device_messages=self.messages)
        finally:
            self.file.close()


def exception_details(exc):
    # Do not log arbitrary exception text or source lines (may carry credentials).
    return {'error': type(exc).__name__, 'frames': [
        {'file': Path(f.filename).name, 'line': f.lineno, 'function': f.name}
        for f in traceback.extract_tb(exc.__traceback__)]}


class DeviceLogTap(logging.Handler):
    """Observe the device's existing debug callback, never subscribe again."""
    def __init__(self, trace, adapter):
        super().__init__(logging.DEBUG)
        self.trace = trace
        self.logger = adapter.logger
        # Compare the exact adapter-specific template, not formatted payloads.
        self.template, _ = adapter.process('Received message from device: %s', {})
        if self.template == 'Received message from device: %s':
            raise ValueError('No device-specific log prefix')
        self.previous_level = self.logger.level
        self.previous_propagate = self.logger.propagate
        self.previous_handlers = self.logger.handlers[:]
        # Avoid forwarding newly enabled raw debug logs to other handlers.
        self.logger.handlers = [self]
        self.logger.propagate = False
        self.logger.setLevel(logging.DEBUG)

    def emit(self, record):
        try:
            if record.msg == self.template and isinstance(record.args, tuple) and len(record.args) == 1:
                message = record.args[0]
                if hasattr(message, 'payload') and hasattr(message, 'protocol'):
                    self.trace.message(message)
        except Exception:
            self.trace.record('capture_error', source='log_tap')

    def detach(self):
        self.logger.handlers = self.previous_handlers
        self.logger.propagate = self.previous_propagate
        self.logger.setLevel(self.previous_level)
        self.close()


@contextlib.asynccontextmanager
async def capture_robot(robot, mode):
    directory = Path(__file__).resolve().parent / 'logs'
    directory.mkdir(exist_ok=True)
    path = directory / ('collision-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.jsonl')
    trace = Capture(path)
    robot.trace = trace
    tap = None
    try:
        trace.record('mode', mode=mode)
        try:
            tap = DeviceLogTap(trace, robot.device._logger)
            trace.record('subscription', available=True, mechanism='existing_device_log')
            print('Collision trace: passive device-log tap attached (no new subscription).')
        except Exception as exc:
            trace.record('subscription', available=False, **exception_details(exc))
            print('WARNING: incoming device-log hook unavailable; logging RPC results only.')
        print('Collision log:', path, flush=True)
        yield trace
    except BaseException as exc:
        trace.record('exception', **exception_details(exc))
        raise
    finally:
        robot.trace = None
        if tap is not None:
            try:
                tap.detach()
            except Exception as exc:
                trace.record('unsubscribe_error', **exception_details(exc))
        trace.close()
        print(f'Collision log saved ({trace.count} records, {trace.messages} channel messages): {path}', flush=True)


async def stationary_probe(robot, trace):
    """Windows console test: no RC, camera, cleaning or movement commands."""
    import msvcrt
    print('READ-ONLY: 0 baseline | 1 left | 2 center | 3 right | 4 released | Q quit')
    print('Keep robot stationary; gently press bumper only. Close FPV first.')
    print('Optional: open official camera/RC view on phone without driving.')
    feed=CollisionFeed(robot)
    try:
        while not trace.full and not trace.error:
            while msvcrt.kbhit():
                key = msvcrt.getwch().lower()
                if key in ('\x00', '\xe0'):
                    if msvcrt.kbhit(): msvcrt.getwch()
                    continue
                if key in ('q', '\x1b'):
                    return
                trace.mark(key)
            feed.tick(armed=False, local=local_available(robot), diagnostic=True)
            await asyncio.sleep(.05)
    finally:
        await feed.close()
