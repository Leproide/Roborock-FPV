"""Roborock FPV POC: video and optional live audio, short RC pulses, supervised diagnostics."""
import argparse
import datetime as dt
import faulthandler
from pathlib import Path
from version import VERSION
from motion import MotionPolicy
from dust_cycle import DustCycle, docked, EMPTYING
import asyncio
import contextlib
import getpass
import json
import sys
import time
from session_store import load_session, save_session, clear_session
from recovery_state import update as recovery_update
from map_view import MapFeed, MapPanel, map_activity
from video_server import managed_video
from collision_debug import capture_robot, stationary_probe, exception_details
from collision_hud import draw_collision, rumble_contact
from vacuum_mode import prepare as prepare_vacuum, guided_detach, vacuum_configured, read_status
from controls import (HoldAction, DockHold, CollisionFeed, TouchInput, map_width, throttle, drive_axes,
                      map_step, fan_target, FAN_NAMES, ButtonEdges, axis, controls_neutral, local_available, stop_policy, status_dict, MAP_STEPS)

MAX_V = 0.12
MAX_W = 0.6
PULSE_MS = 250
FRAME_TIMEOUT = 0.8


class Robot:
    def __init__(self, command, map_trait=None):
        self.command = command
        self.map_trait = map_trait
        self.seq = 0
        self.active = False
        self.trace = None

    async def send(self, name, params=None, timeout=3):
        try:
            result = await asyncio.wait_for(self.command.send(name, params), timeout)
        except Exception as exc:
            if self.trace is not None:
                self.trace.rpc(name, params=params, error=type(exc).__name__)
            raise
        if self.trace is not None:
            self.trace.rpc(name, result, params)
        if isinstance(result, list) and len(result) == 1 and isinstance(result[0], (dict, str)):
            check = result[0]
        else:
            check = result
        if isinstance(check, dict) and ('error' in check or check.get('code', 0) not in (0, None)):
            raise RuntimeError(f'{name}: rejected')
        if isinstance(check, str) and check.lower() in ('error', 'failed', 'fail', 'unknown_method', 'unsupported'):
            raise RuntimeError(f'{name}: rejected')
        return result

    async def start(self):
        recovery_update(rc=True)  # persist intent BEFORE sending, even if reply is lost
        self.active = True  # stop even if reply is lost
        self.seq = 0
        await self.send('app_rc_start')

    async def move(self, v, w, duration=PULSE_MS):
        self.seq += 1
        return await self.send('app_rc_move', [dict(velocity=round(v, 3), omega=round(w, 3), seqnum=self.seq, duration=duration)], timeout=1.0)

    async def stop(self, all_cleaning=False):
        ok = True
        ended = False
        for name in ['app_rc_stop', 'app_rc_end'] + (['app_stop'] if all_cleaning else []):
            for attempt in range(2 if name == 'app_rc_end' else 1):
                try:
                    await self.send(name, timeout=1.5)
                    if name == 'app_rc_end':
                        ended = True
                    break
                except Exception as exc:
                    if name == 'app_rc_end' and attempt == 0:
                        continue
                    print(f'STOP {name}: {type(exc).__name__}; use physical stop if necessary')
                    ok = False
        self.active = not ended
        if ended:
            recovery_update(rc=False)
        return ok

    async def autonomous(self, command):
        if self.active and not await self.stop():
            raise RuntimeError('RC stop not confirmed; autonomous command blocked')
        return await self.send(command)


def choose_device(devices, remembered=None, force=False):
    if not force and remembered:
        for device in devices:
            if device.duid == remembered:
                return device
        print('Previously selected robot not found; choose a device explicitly.')
    elif not force and len(devices) == 1:
        return devices[0]
    for i, device in enumerate(devices):
        print(f'[{i}] {device.name}')
    index = int(input('Robot number [0]: ') or '0')
    if not 0 <= index < len(devices):
        raise ValueError('Invalid robot number')
    return devices[index]


@contextlib.asynccontextmanager
async def connect_robot(reauth=False, select_device=False):
    from roborock.data import UserData
    from roborock.devices.device_manager import UserParams, create_device_manager
    from roborock.web_api import RoborockApiClient
    from roborock.map import MapParserConfig
    # Explicit reauthentication does not discard the old session until login succeeds.
    try:
        session = None if reauth else load_session()
    except Exception:
        raise RuntimeError('Cannot read saved session. Use -Reauth to replace it.') from None
    if session is None:
        email = input('Roborock email: ').strip()
        api = RoborockApiClient(username=email)
        await api.request_code()
        user = await api.code_login(getpass.getpass('Email code: ').strip())
        base_url = await api.base_url
        session = {'version': 1, 'username': email, 'user_data': user.as_dict(),
                   'base_url': base_url, 'duid': None}
        # Save immediately after successful authentication, even if discovery later fails.
        save_session(session)
        print('Login successful; encrypted session saved.')
    else:
        email = session['username']
        user = UserData.from_dict(session['user_data'])
        base_url = session.get('base_url')
        print('Using saved Roborock session.')
    try:
        manager = await create_device_manager(UserParams(username=email, user_data=user, base_url=base_url),
                                              map_parser_config=MapParserConfig(show_background=False))
    except Exception:
        print('Connection failed. Saved session retained; use -Reauth only if authorization is rejected.')
        raise
    try:
        devices = [d for d in await manager.get_devices() if d.v1_properties is not None]
        if not devices:
            raise RuntimeError('No V1 robot discovered. This POC cannot control other protocols.')
        d = choose_device(devices, session.get('duid'), select_device)
        if session.get('duid') != d.duid:
            session['duid'] = d.duid
            save_session(session)
        recovery_update(device=d.duid)
        print('Selected:', d.name)
        robot = Robot(d.v1_properties.command, getattr(d.v1_properties, 'map_content', None))
        robot.user_data = user
        robot.session = session
        robot.device_info = getattr(d, 'device_info', None)
        robot.device = d
        yield robot
    finally:
        await manager.close()


class Video:
    def __init__(self, trace=None, audio_enabled=True):
        self.audio_enabled = audio_enabled
        self.audio = self.audio_task = self.ws = self.signal_task = self.http = None
        self.trace = trace
        self.frame = None
        self.last = 0.
        self.task = None
        self.pc = None
        self.error = None

    def fresh(self):
        return self.frame is not None and not self.error and time.monotonic() - self.last < FRAME_TIMEOUT

    async def open(self):
        if self.trace is not None: self.trace.record("stage", name="video_open")
        import aiohttp
        from aiortc import RTCPeerConnection, RTCConfiguration, RTCSessionDescription
        self.pc = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        self.pc.addTransceiver('video', direction='recvonly')
        audio_transceiver = None
        if self.audio_enabled:
            try:
                from audio_io import AudioIO
                self.audio = AudioIO()
                audio_transceiver = self.pc.addTransceiver(self.audio.mic_track(), direction='sendrecv')
            except Exception as exc:
                print('Audio unavailable:', type(exc).__name__, '; using video only')
                self.audio = None

        if self.trace is not None:
            @self.pc.on('datachannel')
            def on_datachannel(channel):
                self.trace.record('webrtc_channel_open')
                @channel.on('message')
                def on_message(message):
                    self.trace.datachannel(message)

        @self.pc.on('track')
        def track_handler(track):
            if track.kind == 'video':
                self.task = asyncio.create_task(self.receive(track))
            elif track.kind == "audio" and self.audio is not None:
                self.audio_task = asyncio.create_task(self.audio.receive(track))

        await self.pc.setLocalDescription(await self.pc.createOffer())
        if self.audio is not None:
            from audio_io import signal_ws
            self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
            self.ws, self.signal_task = await signal_ws(self.pc, self.http)
            direction = audio_transceiver.currentDirection
            self.audio.rx = direction in ('recvonly','sendrecv')
            self.audio.tx = direction in ('sendonly','sendrecv')
            print('Audio negotiated: receive=', self.audio.rx, 'send=', self.audio.tx)
            self.audio.set_listen(self.audio.rx)
        else:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
                async with session.post('http://127.0.0.1:1984/api/webrtc?src=roborock', data=self.pc.localDescription.sdp, headers={'Content-Type': 'application/sdp'}) as response:
                    if response.status not in (200, 201):
                        body = (await response.text()).lower()
                        reason = next((x for x in ('wrong pin code', 'incorrect old_password', 'wrong login', 'stream not found', 'timeout', 'connection is shut down') if x in body), 'camera negotiation failed')
                        raise RuntimeError(f'go2rtc HTTP {response.status}: {reason}. Use -ResetCameraPin only if the existing PIN is incorrect.')
                    answer = await response.text()
            await self.pc.setRemoteDescription(RTCSessionDescription(sdp=answer, type='answer'))
        if self.trace is not None: self.trace.record("stage", name="video_negotiated")

    async def receive(self, track):
        try:
            while True:
                frame = await track.recv()
                self.frame = frame.to_ndarray(format='rgb24')
                self.last = time.monotonic()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.error = type(exc).__name__
            if self.trace is not None: self.trace.record("video_error", **exception_details(exc))

    async def close(self):
        if self.audio is not None:
            with contextlib.suppress(Exception): self.audio.close()
        for task in (self.audio_task, self.signal_task):
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        if self.ws:
            with contextlib.suppress(Exception): await self.ws.close()
        if self.http:
            with contextlib.suppress(Exception): await self.http.close()
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
        if self.pc:
            await asyncio.wait_for(self.pc.close(), 5)


async def window(robot=None, map_only=False, live_map=False, experimental_suction=True, motion_mode="rebase", audio_enabled=True, audio_robot=None):
    trace = getattr(robot, 'trace', None)
    if trace is not None: trace.record("stage", name="window_init")
    import pygame as pg
    from pygame._sdl2 import controller
    pg.init()
    controller.init()
    screen = pg.display.set_mode((1280, 720) if robot and not map_only else (960, 620), pg.RESIZABLE)
    pg.display.set_caption(f'Roborock FPV {VERSION} | Experimental')
    font = pg.font.SysFont('Consolas', 17)
    small = pg.font.SysFont('Consolas', 15)
    video = Video(trace, audio_enabled=audio_enabled)
    feed = MapFeed(robot.map_trait if robot else None)
    collision = CollisionFeed(robot)
    panel = MapPanel()
    show_map = robot is not None
    fraction = .30
    hud_fraction = MAP_STEPS[1]
    hud_map = True
    options_previous = True
    pad = None
    raw = None
    touch = TouchInput()
    arm_previous = True
    edges = ButtonEdges()
    armed = False
    motion = MotionPolicy(motion_mode)
    was_moving = False
    fault = False
    last_frame = surface = None
    note = 'Connecting video...'
    action_note = ''
    fan_note = 'Suction controls: experimental' if experimental_suction else 'Suction controls disabled'
    fan_pending = None
    fan_requested_at = 0.
    fan_queued = None
    fan_queue_until = 0.
    dock_hold, spot_hold = DockHold(3), HoldAction(3)
    auto_task = False
    dust = DustCycle()
    dragging = False
    drive_mode = robot is not None and not map_only
    audio_up_previous = True
    talk_ready = False
    def button(index):
        try:
            return bool(pad is not None and pad.get_button(index))
        except (pg.error, ValueError, IndexError, TypeError):
            return False
    marker_keys = {getattr(pg, f'K_{n}'): str(n) for n in range(5)}
    marker_keys.update({getattr(pg,f'K_KP{n}'): str(n) for n in range(5) if hasattr(pg,f'K_KP{n}')})
    try:
        if not map_only:
            await video.open()
            if video.audio is not None and video.audio.tx:
                volume = video.audio.cfg.get('robot_volume')
                target = audio_robot or robot
                if target is not None and isinstance(volume, int) and 0 <= volume <= 100:
                    # Wait for the source to start (go2rtc initializes talk volume itself).
                    for _ in range(50):
                        if video.fresh(): break
                        await asyncio.sleep(.1)
                    if video.fresh():
                        try:
                            await target.send('set_voice_chat_volume', {'volume': volume}, timeout=3)
                            print('Robot conversation volume requested:', volume)
                        except Exception as exc:
                            video.audio.error = 'Robot chat volume: '+type(exc).__name__
        if trace is not None: trace.record("stage", name="window_running")
        running = True
        while running:
            stop = force_map = toggle = False
            safety_stop = False
            map_toggle = False
            hud_toggle = False
            resize_map = 0
            audio_toggle = False
            for ev in pg.event.get():
                if ev.type == pg.QUIT:
                    running = False
                elif ev.type == pg.KEYDOWN:
                    if trace is not None and ev.key in marker_keys:
                        trace.mark(marker_keys[ev.key])
                    elif trace is not None and getattr(ev,'unicode','') in ('0','1','2','3','4'):
                        trace.mark(ev.unicode)
                    elif trace is not None and ev.key == pg.K_q:
                        running = False
                    elif ev.key == pg.K_ESCAPE: running = False
                    elif ev.key == pg.K_u: audio_toggle = True
                    elif ev.key == pg.K_SPACE: stop = True
                    elif ev.key == pg.K_m and drive_mode: map_toggle = True
                    elif ev.key == pg.K_TAB and drive_mode: hud_toggle = True
                    elif ev.key == pg.K_F5: force_map = True
                    elif ev.key == pg.K_F8 and drive_mode and raw is not None:
                        touch.learn = True
                        action_note = 'F8: press touchpad click only; M/Share always available'
                    elif ev.key in (pg.K_MINUS, pg.K_KP_MINUS): resize_map -= 1
                    elif ev.key in (pg.K_EQUALS, getattr(pg, 'K_PLUS', pg.K_EQUALS), pg.K_KP_PLUS): resize_map += 1
                elif ev.type == pg.WINDOWFOCUSLOST:
                    safety_stop = True
                    if trace is not None: trace.record("focus", focused=False)
                elif ev.type == pg.WINDOWFOCUSGAINED:
                    if trace is not None: trace.record("focus", focused=True)
                elif ev.type == pg.MOUSEBUTTONDOWN and ev.button == 1 and drive_mode:
                    width, height = screen.get_size()
                    if ev.pos[1] >= height-(153 if video.audio is not None else 129) and ev.pos[0] >= width-160:
                        map_toggle = True
                    elif show_map and not hud_map and abs(ev.pos[0]-(width-map_width(width,fraction))) <= 12:
                        dragging = True
                elif ev.type == pg.MOUSEBUTTONUP and ev.button == 1:
                    dragging = False
                elif ev.type == pg.MOUSEMOTION and dragging and not hud_map:
                    fraction = map_step(1-ev.pos[0]/max(1,screen.get_width()))
                elif ev.type == pg.JOYBUTTONDOWN and drive_mode and raw is not None and touch.learn:
                    if getattr(ev, 'instance_id', -1) == raw.get_instance_id():
                        touch.bind(raw.get_guid(), ev.button)
                        action_note = f'Touchpad learned: raw button {ev.button}'
            if not running: break
            if drive_mode and pad is not None and not pad.attached():
                pad = raw = None
                safety_stop = True
                arm_previous = True
                options_previous = True
                dock_hold.reset(); spot_hold.reset(); touch.reset(); edges.reset()
            if drive_mode and pad is None:
                for i in range(pg.joystick.get_count()):
                    if controller.is_controller(i):
                        pad = controller.Controller(i)
                        try: raw = pad.as_joystick()
                        except (AttributeError, pg.error): raw = pg.joystick.Joystick(i)
                        touch.reset(); edges.reset()
                        arm_previous = True
                        options_previous = True
                        break
            fresh = video.fresh()
            focused = pg.key.get_focused()
            v = w = throttle_value = reverse_value = 0.
            neutral = False
            fan_action = None
            now = time.monotonic()
            dock = empty = spot = dock_started = dock_pressed = False
            if pad is not None:
                arm = button(pg.CONTROLLER_BUTTON_RIGHTSHOULDER)
                toggle = arm and not arm_previous
                arm_previous = arm
                options = button(pg.CONTROLLER_BUTTON_START)
                if options and not options_previous and focused: hud_toggle = True
                options_previous = options
                # SDL2 touchpad enum is 20 even when pygame omits the constant.
                if touch.edge(button(getattr(pg, 'CONTROLLER_BUTTON_TOUCHPAD', 20)), button(pg.CONTROLLER_BUTTON_BACK), raw):
                    map_toggle = True
                if button(pg.CONTROLLER_BUTTON_B): stop = True
                left,right,up_fan,down_fan,boost = edges.update(
                    button(pg.CONTROLLER_BUTTON_DPAD_LEFT), button(pg.CONTROLLER_BUTTON_DPAD_RIGHT),
                    button(pg.CONTROLLER_BUTTON_LEFTSTICK), button(pg.CONTROLLER_BUTTON_RIGHTSTICK),
                    button(pg.CONTROLLER_BUTTON_DPAD_DOWN))
                if left: resize_map -= 1
                if right: resize_map += 1
                if sum((up_fan,down_fan,boost)) == 1:
                    fan_action = 'up' if up_fan else 'down' if down_fan else 'boost'
                x = pad.get_axis(pg.CONTROLLER_AXIS_LEFTX)
                trigger = pad.get_axis(pg.CONTROLLER_AXIS_TRIGGERRIGHT)
                reverse = pad.get_axis(pg.CONTROLLER_AXIS_TRIGGERLEFT)
                throttle_value, reverse_value = throttle(trigger), throttle(reverse)
                v,w = drive_axes(x,trigger,reverse,MAX_V,MAX_W)
                neutral = controls_neutral(x,trigger,reverse)
                allow_dock = fresh and focused and not stop and not safety_stop and not fault
                dock_pressed = button(pg.CONTROLLER_BUTTON_Y)
                dock_started, dock, empty = dock_hold.update(dock_pressed, now, allow_dock)
                # Triangle must stop even with a trigger pressed. Never arm or drive
                # during its hold, and require a new R1 edge after release.
                if dock_pressed:
                    toggle = False
                spot = spot_hold.update(button(pg.CONTROLLER_BUTTON_A), now, allow_dock and neutral and not dock_pressed)
            if video.audio is not None:
                audio_up = button(pg.CONTROLLER_BUTTON_DPAD_UP)
                if audio_up and not audio_up_previous and focused: audio_toggle = True
                audio_up_previous = audio_up
                if audio_toggle and focused: video.audio.set_listen(not video.audio.listening)
                held = button(pg.CONTROLLER_BUTTON_LEFTSHOULDER) or bool(pg.key.get_pressed()[pg.K_t])
                permitted = fresh and focused and not safety_stop and not stop and not fault
                if not permitted: talk_ready = False
                elif not held: talk_ready = True
                video.audio.set_talk(permitted and talk_ready and held)
            if map_toggle and drive_mode: show_map = not show_map
            if hud_toggle and drive_mode:
                hud_map = not hud_map
                show_map = True
                dragging = False
            if resize_map:
                if hud_map: hud_fraction = map_step(hud_fraction,resize_map)
                else: fraction = map_step(fraction,resize_map)
            safe = bool(pad is not None and fresh and focused and not stop and not safety_stop and not fault)
            disarm_rc, cancel_auto = stop_policy(safe, stop or dock_started, toggle and armed, auto_task)
            if drive_mode:
                was_armed = armed
                if disarm_rc:
                    armed = False
                    if robot.active and not fault:
                        if not await robot.stop(): fault = True
                    was_moving = False
                    motion.reset()
                if cancel_auto:
                    try:
                        if dust.may_be_emptying:
                            # Separate API: app_stop alone may not stop dock suction.
                            try:
                                await robot.send('app_stop_collect_dust', timeout=2)
                            finally:
                                await robot.send('app_stop')
                        else:
                            await robot.send('app_stop')
                        dust.reset()
                        auto_task = False
                        action_note = 'Autonomous task stopped by operator'
                        if trace is not None: trace.record('auto_task_stop', reason='operator')
                    except Exception:
                        fault = True
                        action_note = 'Autonomous stop not confirmed; use physical stop or official app'
                elif safety_stop and auto_task:
                    if trace is not None: trace.record('auto_task_preserved', reason='focus_or_controller')
                    action_note = 'Autonomous task continues (manual controls disabled)' 
                if dock_started and not fault:
                    action_note = 'Stopped. Hold Triangle/Y 3s to dock / 6s to empty'
                    if trace is not None: trace.record('dock_hold_started')
                if (dock or spot) and safe and not fault and video.fresh() and pg.key.get_focused() and pad.attached():
                    armed = False
                    was_moving = False
                    motion.reset()
                    try:
                        already_docked = False
                        if dock:
                            # Direct fresh check: the dock command is unnecessary when charging.
                            try:
                                data = status_dict(await robot.send('get_status', timeout=1.5))
                                already_docked = docked(data) or data.get('state') == EMPTYING
                            except Exception:
                                pass
                        if not already_docked:
                            await robot.autonomous('app_charge' if dock else 'app_spot')
                        auto_task = True
                        if trace is not None and dock: trace.record('dock_hold_confirmed')
                        action_note = ('Already at dock' if already_docked else 'Return to dock requested') if dock else 'Spot clean requested (autonomous)'
                    except Exception as exc:
                        fault = True
                        action_note = 'Autonomous request failed: '+type(exc).__name__
                elif toggle and safe and not was_armed and not armed and not robot.active and not auto_task and not fault and neutral:
                    if not live_map and feed.busy:
                        action_note = 'Map fetch in progress; press R1 after it finishes'
                    else:
                        try:
                            await robot.start()
                            armed = True
                            motion.reset()
                            action_note = ''
                        except Exception as exc:
                            if trace is not None: trace.record('rc_error', **exception_details(exc))
                            print('RC start failed:', type(exc).__name__, flush=True)
                            armed = False
                            fault = True
                            await robot.stop()
                elif toggle and auto_task:
                    action_note = 'Circle to stop autonomous task before arming'
                if empty and auto_task and safe and not fault and not robot.active and video.fresh() and pg.key.get_focused() and pad.attached():
                    if dust.queue(time.monotonic()):
                        collision.next = 0.
                        action_note = dust.note
                if dust.pending and not fault and auto_task and not robot.active:
                    # Confirmed intent survives focus/video loss; no new intent is accepted then.
                    if dust.observe(time.monotonic(), collision.current_data(), collision.data_started, collision.data_at):
                        try:
                            await robot.send('app_start_collect_dust', timeout=3)
                        except Exception as exc:
                            dust.fail('EMPTY: request unconfirmed: '+type(exc).__name__+'; check app')
                        collision.next = 0.
                    action_note = dust.note
                move = None
                if armed and robot.active and safe and not dock_pressed and video.fresh() and pg.key.get_focused() and pad.attached():
                    move = motion.plan(time.monotonic(), v, w)
                if move is not None:
                    try:
                        if trace is not None and move.reason == 'rebase':
                            trace.record('throttle_rebase', requested_v=round(v,3), requested_w=round(w,3), previous_v=motion.last[0], anchor_v=motion.anchor)
                        await robot.move(move.velocity, move.omega, move.duration)
                        motion.acknowledged(move, time.monotonic())
                        was_moving = motion.last != (0., 0.)
                    except Exception as exc:
                        if trace is not None: trace.record('rc_error', **exception_details(exc))
                        print('RC move failed:', type(exc).__name__, flush=True)
                        armed = was_moving = False
                        motion.reset()
                        fault = True
                        await robot.stop()
                # Fan setting only: no cleaning-start or water commands here. Do not send
                # while moving, during other transfers, or while another setting is pending.
                if fan_pending is not None:
                    if collision.data_at is not None and collision.data_at > fan_requested_at:
                        if (collision.current_data() or {}).get('fan_power') == fan_pending:
                            fan_note = 'Fan setting confirmed: '+FAN_NAMES[fan_pending]+' (motor unverified)'
                            print(fan_note, flush=True)
                            fan_pending = None
                    if fan_pending is not None and now-fan_requested_at > 8:
                        fan_note = 'Fan setting not confirmed; check robot/app'
                        print(fan_note, flush=True)
                        fan_pending = None
                fan_safe = bool(armed and robot.active and safe and neutral and not was_moving and time.monotonic() >= motion.hold_until
                                and not auto_task and not dock_pressed and not spot and not toggle and not fault
                                and video.fresh() and pg.key.get_focused())
                if not fan_safe:
                    fan_queued = None
                if fan_action:
                    if not experimental_suction:
                        fan_note = 'Fan controls disabled by -DisableSuction'
                    elif not fan_safe:
                        fan_note = 'Fan test: arm RC, release R2/L2 and center steering first'
                    elif fan_pending is not None:
                        fan_note = 'Fan request pending; wait for confirmation'
                    else:
                        fan_queued = fan_action
                        fan_queue_until = time.monotonic()+2.
                if fan_queued is not None and fan_safe:
                    if time.monotonic() >= fan_queue_until:
                        fan_note = 'Fan test busy; retry'
                        fan_queued = None
                    elif collision.busy or feed.busy:
                        fan_note = 'Fan test queued (waiting map/status)'
                    elif collision.data_at is None or time.monotonic()-collision.data_at > 5:
                        fan_note = 'Fan test: waiting for fresh fan_power status'
                    else:
                        data = collision.current_data() or {}
                        target = fan_target(data.get('fan_power'),fan_queued)
                        fan_queued = None
                        if not vacuum_configured(data):
                            fan_note = 'Fan blocked: vacuum-only not confirmed; run vacuum-only setup'
                        elif target is None:
                            fan_note = 'Fan mode unknown/custom/off; set vacuum-only in app first'
                        elif target == data.get('fan_power'):
                            fan_note = 'Fan setting already '+FAN_NAMES[target]
                        else:
                            try:
                                await robot.send('set_custom_mode',[target],timeout=1.0)
                                fan_pending = target
                                fan_requested_at = time.monotonic()
                                collision.next = min(collision.next,fan_requested_at)
                                fan_note = 'Fan requested: '+FAN_NAMES[target]+' (awaiting status)'
                                print(fan_note, flush=True)
                            except Exception as exc:
                                fan_note = 'Fan request failed: '+type(exc).__name__+'; check app'
                                print(fan_note, flush=True)
                note = 'FAULT - check robot, restart' if fault else ('RC ARMED' if armed else ('AUTO TASK - Circle to stop' if auto_task else 'RC OFF - R1 to arm (neutral steering/R2/L2)'))
            else:
                note = 'MAP ONLY' if map_only else 'VIDEO ONLY'
            map_allowed = map_only or live_map or not armed
            if robot is not None:
                local=local_available(robot)
                feed.set_activity(map_activity(collision.current_data(),armed))
                # No overlapping map/status transfers. RC movement retains its existing priority.
                diagnostic=trace is not None and not trace.full and not trace.error
                # During marked bumper tests defer new map requests; let an existing one finish.
                testing=diagnostic and trace.marker in ('left','center','right')
                collision.tick(allowed=(armed or show_map or diagnostic or dust.pending) and not feed.busy,
                               armed=armed, local=local, diagnostic=diagnostic, priority=dust.pending)
                if show_map: feed.tick(allowed=map_allowed and not collision.busy and not testing and fan_queued is None and dust.phase not in ('requested','running'), force=force_map and dust.phase not in ('requested','running'))
                if drive_mode and was_armed != armed and trace is not None:
                    trace.record('arm_state', armed=armed)
            if drive_mode and armed:
                rumble_contact(raw, collision.take_hits())
            elif drive_mode:
                collision.clear_alerts()
            screen.fill((16,20,25))
            width,height = screen.get_size()
            if video.frame is not None and video.frame is not last_frame:
                last_frame = video.frame
                surface = pg.surfarray.make_surface(last_frame.swapaxes(0,1))
            body_h = max(1,height-(153 if video.audio is not None else 129))
            map_w = map_width(width,fraction) if show_map and not map_only and not hud_map else 0
            video_w = width-map_w
            vr = None
            if not map_only:
                if surface is not None and fresh and video_w > 0:
                    sw,sh = surface.get_size(); ratio = min(video_w/sw,body_h/sh)
                    scaled = pg.transform.scale(surface,(max(1,int(sw*ratio)),max(1,int(sh*ratio))))
                    vr = scaled.get_rect(midtop=(video_w//2,0)); screen.blit(scaled,vr)
                else:
                    screen.blit(font.render('NO LIVE VIDEO - movement disabled',True,(255,100,100)),(20,25))
            if show_map and hud_map and drive_mode:
                if vr is not None:
                    panel.draw_hud(pg,screen,small,vr,feed,hud_fraction,paused=not map_allowed)
            elif show_map:
                rect = pg.Rect(4,4,max(1,width-8),max(1,body_h-8)) if map_only else pg.Rect(video_w+4,4,max(1,map_w-8),max(1,body_h-8))
                panel.draw(pg,screen,small,rect,feed,paused=not map_allowed)
                if drive_mode: pg.draw.line(screen,(125,145,165),(video_w,0),(video_w,body_h),3)
            if drive_mode and armed and vr is not None:
                draw_collision(pg,screen,vr,collision,time.monotonic(),font)
            if map_only:
                lines=['READ-ONLY MAP | F5: refresh | ESC: exit','No camera or movement commands.']
            elif drive_mode:
                progress = max(dock_hold.progress(now),spot_hold.progress(now))
                lines=[f'VIDEO: {"LIVE" if fresh else "STALE"} | PAD: {"OK" if pad else "not found"} | {note}',
                       f'R1 toggle | Circle/Space stop | Y/Triangle stop/3s dock/6s empty | X 3s spot | R2 {throttle_value:.0%} L2 {reverse_value:.0%} | req {v:+.2f} sent {motion.last[0]:+.2f}',
                       f'Touchpad/Share/M map | Options/Tab HUD | D-pad L/R or +/- {hud_fraction if hud_map else fraction:.0%} | F8 learn | ESC exit',
                       f'L3/R3 fan +/- | D-pad down boost | {fan_note}',
                       ((dock_hold.prompt(now)+' | ') if dock_hold.prompt(now) else (f'Hold {progress:.0%} | ' if progress else ''))+('Speed change: neutral gap | ' if time.monotonic()<motion.hold_until else '')+(action_note or collision.status())]
                if trace is not None:
                    cadence=collision.last_interval or 0
                    state='FULL' if trace.full else 'ERROR' if trace.error else 'ON'
                    lines[-1] = f'TRACE {state}: {trace.marker} | 0/1/2/3/4 markers | {cadence:g}s {"LAN available" if local else "cloud"} | {trace.messages} msg'
                    if dock_hold.prompt(now): lines[-1] += ' | '+dock_hold.prompt(now)
                    if action_note: lines[-1] += ' | '+action_note
                    if testing and feed.busy: lines[-1] += ' | waiting map'
                    elif collision.error: lines[-1] += ' | '+collision.error
                pg.draw.rect(screen,(44,61,78),(max(0,width-155),body_h+4,150,22),border_radius=4)
                screen.blit(small.render('MAP: '+('HUD' if hud_map else 'SIDE') if show_map else 'MAP: OFF',True,(220,230,240)),(max(0,width-145),body_h+6))
            else:
                lines=['VIDEO ONLY | ESC exit']
            if video.audio is not None:
                lines.append(video.audio.status()+' | L1/T talk | Up/U listen')
            for i,line in enumerate(lines):
                screen.blit(small.render(line,True,(220,230,240)),(10,max(0,height-(148 if video.audio is not None else 124))+i*24))
            pg.display.flip()
            await asyncio.sleep(.025)
    finally:
        if video.audio is not None:
            with contextlib.suppress(Exception): video.audio.close()
        try:
            await collision.close()
            await feed.close()
        finally:
            try:
                if drive_mode and robot.active:
                    print('Closing RC session...')
                    if await robot.stop(): print('RC stop/end acknowledged.')
                    else: print('WARNING: RC release not confirmed; check robot.')
            finally:
                try: await video.close()
                finally: pg.quit()


async def diagnostics(robot, suction=False):
    async def status(label):
        print(label, json.dumps(await robot.send('get_status'), default=str, ensure_ascii=False))
    await status('Initial status:')
    if not suction:
        return
    print('Experimental: cleaning may start autonomously. Set vacuum-only in the official app first.')
    print('Keep robot on a clear flat floor, away from stairs, pets and cables. Stay beside it.')
    if input('Type TEST to run a short cleaning/RC overlap probe: ') != 'TEST':
        return
    try:
        recovery_update(probe=True)
        print('Start cleaning:', await robot.send('app_start'))
        await asyncio.sleep(1)
        await status('Cleaning:')
        await robot.start()
        print('RC start acknowledged; listen for suction and watch whether autonomous motion stops.')
        await status('RC after cleaning:')
        # No nonzero movement in this probe: verify suction separately first.
        await asyncio.sleep(1)
    finally:
        if await robot.stop(all_cleaning=True):
            recovery_update(probe=False)
    print('Was suction physically running after RC start? A fan_power field alone is not evidence.')


def parse_args(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['video','inspect','drive','suction-test','map','logout','collision-debug','vacuum-only','audio-settings','sound-volume'])
    p.add_argument('--no-audio', action='store_true', help='Use original video-only WebRTC path')
    p.add_argument('--collision-debug', action='store_true', help='Capture selected-device messages during FPV drive')
    p.add_argument('--experimental-suction', action=argparse.BooleanOptionalAction, default=True, help='Stationary RC fan setting tests (enabled by default)')
    p.add_argument('--motion-mode', choices=MotionPolicy.MODES, default='rebase', help='RC scheduling: rebase (default; tested on Edge 2), short/legacy (diagnostics only)')
    p.add_argument('--live-map', action='store_true', help='Experimental concurrent map polling during RC')
    p.add_argument('--reauth', action='store_true', help='Request a new email login code')
    p.add_argument('--select-device', action='store_true', help='Choose a different robot')
    p.add_argument('--reset-camera-pin', action='store_true', help='Enter the current camera PIN again')
    p.add_argument('--vacuum-only', action='store_true', help='Confirm/set vacuum-only before drive; no mop movement')
    p.add_argument('--detach-mops', action='store_true', help='Optional supervised dock preparation in vacuum-only mode')
    args = p.parse_args(argv)
    if args.detach_mops and args.mode != 'vacuum-only':
        p.error('--detach-mops requires vacuum-only mode')
    if args.vacuum_only and args.mode != 'drive':
        p.error('--vacuum-only requires drive mode')
    return args


async def main():
    args = parse_args()
    if args.mode == 'audio-settings':
        from audio_io import audio_setup
        audio_setup()
        return
    if args.mode == 'logout':
        clear_session()
        print('Local saved session removed (not a server-side logout).')
        return
    async with connect_robot(args.reauth, args.select_device) as robot:
        if args.mode == 'sound-volume':
            print('General robot volume:', await robot.send('get_sound_volume'))
            value = input('New general volume 0-100 (blank cancels; camera privacy notices may be unaffected): ').strip()
            if value:
                volume = int(value)
                if not 0 <= volume <= 100: raise ValueError('Volume out of range')
                print('Result:', await robot.send('change_sound_volume', [volume]))
                print('Readback:', await robot.send('get_sound_volume'))
        elif args.mode == 'video':
            async with managed_video(robot, args.reset_camera_pin):
                await window(audio_enabled=not args.no_audio, audio_robot=robot)
        elif args.mode == 'vacuum-only':
            if await prepare_vacuum(robot) and args.detach_mops:
                await guided_detach(robot)
        elif args.mode == 'drive':
            if args.vacuum_only and not await prepare_vacuum(robot):
                print('Drive not started: vacuum-only setup not confirmed.')
                return
            print('Keep robot in sight during first test. Move it off the dock using official controls.')
            if input('Type DRIVE to enable experimental RC: ') == 'DRIVE':
                if args.collision_debug:
                    async with capture_robot(robot, 'drive') as trace:
                        trace.record('stage', name='managed_video_enter')
                        async with managed_video(robot, args.reset_camera_pin):
                            trace.record('stage', name='managed_video_ready', motion_mode=args.motion_mode, audio_enabled=not args.no_audio)
                            await window(robot, live_map=args.live_map, experimental_suction=args.experimental_suction, motion_mode=args.motion_mode, audio_enabled=not args.no_audio)
                else:
                    async with managed_video(robot, args.reset_camera_pin):
                        await window(robot, live_map=args.live_map, experimental_suction=args.experimental_suction, motion_mode=args.motion_mode, audio_enabled=not args.no_audio)
        elif args.mode == 'collision-debug':
            async with capture_robot(robot, 'stationary') as trace:
                await stationary_probe(robot, trace)
        elif args.mode == 'map':
            await window(robot, map_only=True)
        else:
            await diagnostics(robot, args.mode == 'suction-test')


def run_cli():
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    log = None
    try:
        directory = Path(__file__).resolve().parent / 'logs'
        directory.mkdir(exist_ok=True)
        path = directory / ('runtime-' + dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.log')
        log = path.open('x', encoding='utf-8', buffering=1)
        log.write(f'Roborock FPV {VERSION} runtime started\n')
        print(f'Roborock FPV {VERSION}', flush=True)
        faulthandler.enable(file=log, all_threads=True)
        print('Runtime log:', path, flush=True)
    except (OSError, RuntimeError) as exc:
        print('Runtime log unavailable:', type(exc).__name__)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        if log: log.write('Interrupted by keyboard\n')
        print('Interrupted.')
    except Exception as exc:
        details = exception_details(exc)
        if log: log.write(json.dumps(details) + '\n')
        msg = str(exc)
        allowed = ('go2rtc HTTP ', 'go2rtc.exe not found', 'go2rtc exited', 'go2rtc started', 'Local port ', 'Unsupported Roborock MQTT', 'Missing camera authorization', 'Enter the existing camera', 'Camera already in use', 'Cannot read saved session', 'No V1 robot discovered', 'Audio WebRTC')
        if isinstance(exc, RuntimeError) and msg.startswith(allowed):
            print(msg)
            if log: log.write(msg + '\n')
        else:
            print(f'Failed: {type(exc).__name__}. See runtime log for exception stack.')
        for frame in details['frames'][-4:]:
            print(f"  {frame['file']}:{frame['line']} in {frame['function']}")
        raise SystemExit(1)
    finally:
        if log:
            log.write('Python shutdown path reached\n')
            faulthandler.disable()
            log.close()


if __name__ == '__main__':
    run_cli()
