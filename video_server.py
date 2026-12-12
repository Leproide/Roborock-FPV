"""Manage a private loopback go2rtc instance with the existing Roborock session."""
import asyncio
import contextlib
import getpass
import os
from pathlib import Path
import socket
import subprocess
from recovery_state import update as recovery_update
from urllib.parse import urlsplit, urlencode

ROOT = Path(__file__).resolve().parent


def camera_source(user, device, pin):
    rr = user.rriot
    broker = urlsplit(rr.r.m)
    if broker.scheme not in ('ssl', 'tls', 'mqtts') or not broker.hostname or not broker.port:
        raise RuntimeError('Unsupported Roborock MQTT broker format')
    fields = {'u': rr.u, 's': rr.s, 'k': rr.k, 'did': device.duid,
              'key': device.local_key, 'pin': pin}
    if not all(isinstance(v, str) and v for v in fields.values()):
        raise RuntimeError('Missing camera authorization data')
    return 'roborock://' + broker.netloc + '?' + urlencode(fields)


def get_pin(session, duid, save, reset=False):
    pins = session.setdefault('camera_pins', {})
    if reset or not pins.get(duid):
        pin = getpass.getpass('Camera PIN/pattern digits (existing Roborock app PIN): ').strip()
        if not pin or not pin.isascii() or not pin.isdigit():
            raise RuntimeError('Enter the existing camera pattern as digits, not your email OTP.')
        pins[duid] = pin
        save(session)
        print('Camera PIN saved with DPAPI.')
    return pins[duid]


def check_ports():
    for port, kind in [(1984, socket.SOCK_STREAM), (8554, socket.SOCK_STREAM), (8555, socket.SOCK_STREAM), (8555, socket.SOCK_DGRAM)]:
        with socket.socket(socket.AF_INET, kind) as s:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            try:
                s.bind(('127.0.0.1', port))
            except OSError:
                raise RuntimeError(f'Local port {port} busy. Close the manually launched go2rtc first.') from None


# go2rtc v1.10.0 Roborock client.go uses this fixed client ID.
GO2RTC_CLIENT_ID = '676f32727463'


def camera_client(result):
    if isinstance(result, list) and len(result) == 1:
        result = result[0]
    if isinstance(result, dict):
        value = result.get('client_id')
        if isinstance(value, str) and value:
            return value
    return None


async def release_camera(robot):
    """Only release go2rtc's own known ID; never stop another app's client."""
    try:
        owner = camera_client(await robot.send('get_homesec_connect_status', timeout=3))
        if owner == 'none':
            print('Camera session already released.')
            return True
        if owner != GO2RTC_CLIENT_ID:
            print('Camera session owner unknown or different; no forced disconnect.')
            return False
        await robot.send('stop_camera_preview', {'client_id': GO2RTC_CLIENT_ID}, timeout=3)
        for _ in range(3):
            await asyncio.sleep(.5)
            owner = camera_client(await robot.send('get_homesec_connect_status', timeout=3))
            if owner == 'none':
                print('Camera session released and verified.')
                return True
            if owner != GO2RTC_CLIENT_ID:
                break
    except Exception as exc:
        print('Camera release check: '+type(exc).__name__)
    print('WARNING: Camera release not confirmed; check official app.')
    return False


@contextlib.asynccontextmanager
async def managed_video(robot, reset_pin=False):
    import aiohttp
    executable = ROOT / 'go2rtc.exe'
    if not executable.is_file():
        raise RuntimeError('go2rtc.exe not found in project folder. Install the official Windows x64 release.')
    check_ports()
    # go2rtc itself replaces the current camera client when connecting.
    # Refuse a known non-go2rtc owner instead of silently evicting it.
    try:
        owner = camera_client(await robot.send('get_homesec_connect_status', timeout=3))
    except Exception:
        owner = None
    if owner not in (None, 'none', GO2RTC_CLIENT_ID):
        raise RuntimeError('Camera already in use by another client. Close the official live view first.')
    from session_store import save_session
    pin = get_pin(robot.session, robot.device_info.duid, save_session, reset_pin)
    env = os.environ.copy()
    env['ROBOROCK_FPV_SOURCE'] = camera_source(robot.user_data, robot.device_info, pin)
    # Never put credentials in the command line or write them to a YAML file.
    recovery_update(camera=True)  # journal before a camera connection can be opened
    proc = subprocess.Popen([str(executable), '-config', str(ROOT / 'go2rtc-managed.yaml')],
                            cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    del env['ROBOROCK_FPV_SOURCE']
    ready = False
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=1), trust_env=False) as http:
            for _ in range(60):
                if proc.poll() is not None:
                    raise RuntimeError(f'go2rtc exited during startup (code {proc.returncode}).')
                try:
                    async with http.get('http://127.0.0.1:1984/api/streams') as response:
                        if response.status == 200 and 'roborock' in await response.json():
                            break
                except (aiohttp.ClientError, asyncio.TimeoutError):
                    pass
                await asyncio.sleep(.2)
            else:
                raise RuntimeError('go2rtc started but camera stream was not registered.')
        ready = True
        print('Managed go2rtc ready; camera stream registered.')
        yield
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                await asyncio.to_thread(proc.wait, timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                await asyncio.to_thread(proc.wait, timeout=3)

        if await release_camera(robot):
            recovery_update(camera=False)
