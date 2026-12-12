"""Vacuum-only preparation; mop removal is delegated to the dock firmware."""
import asyncio
import time
from controls import status_dict, FAN_LEVELS
from recovery_state import update as recovery_update


def idle(data):
    return (data.get('state') in (3, 8) and data.get('in_cleaning') == 0
            and data.get('in_returning') == 0 and data.get('error_code') == 0
            and data.get('wash_status', 0) == 0 and data.get('wash_phase', 0) == 0
            and data.get('dust_collection_status', 0) == 0)


def vacuum_configured(data):
    # Global setting, not proof of actual motor or mop activity.
    return (data.get('water_box_mode') == 200 and data.get('seq_type', 0) == 0
            and data.get('fan_power') in FAN_LEVELS and data.get('error_code') == 0
            and data.get('sub_error_code', 0) == 0)


def report(data):
    print('Vacuum status:', {k: data.get(k) for k in ('state','water_box_mode','fan_power',
          'seq_type','water_box_carriage_status','error_code','sub_error_code','in_cleaning')}, flush=True)


async def read_status(robot):
    return status_dict(await robot.send('get_status'))


async def prepare(robot):
    data = await read_status(robot)
    report(data)
    if not idle(data) or robot.active:
        print('Vacuum setup blocked: stop existing tasks and RC first; robot must be idle or charging.')
        return False
    if data.get('seq_type', 0) != 0:
        print('Sequential cleaning selected. Select Vacuum only in the official app first.')
        return False
    if data.get('water_box_mode') != 200:
        await robot.send('set_water_box_custom_mode', [200])
    if data.get('fan_power') not in FAN_LEVELS:
        await robot.send('set_custom_mode', [102])
    for _ in range(5):
        data = await read_status(robot)
        if vacuum_configured(data) and idle(data):
            report(data)
            print('Vacuum-only settings confirmed (physical mop/motor state not verified).')
            return True
        await asyncio.sleep(.5)
    report(data)
    print('Vacuum-only setting not confirmed; use official app. No cleaning started.')
    return False


async def detach_probe(robot, key_poll, duration=60, sleep=asyncio.sleep, clock=time.monotonic):
    """Start normal vacuum cycle at dock; operator observes detachment; always stop."""
    data = await read_status(robot)
    if not idle(data) or data.get('state') != 8 or not vacuum_configured(data) or robot.active:
        print('Detach blocked: robot must be charging, idle, vacuum-only confirmed, RC off.')
        return False
    confirmed = False
    stopped = False
    recovery_update(probe=True)
    try:
        await robot.send('app_start')
        deadline = clock() + duration
        print('Normal vacuum started. Stay beside robot. Press ENTER after it leaves the dock with mops left behind; Q aborts. Auto-stop after 60s.', flush=True)
        while clock() < deadline:
            key = key_poll()
            if key in ('\r','\n'):
                data = await read_status(robot)
                confirmed = data.get('state') not in (8, None) and data.get('water_box_mode') == 200 and data.get('error_code') == 0
                break
            if key in ('q','Q','\x1b'):
                break
            data = await read_status(robot)
            report(data)
            if (data.get('error_code') != 0 or data.get('sub_error_code', 0) != 0
                    or data.get('water_box_mode') != 200 or data.get('seq_type', 0) != 0):
                print('Unexpected status; stopping preparation.')
                break
            await sleep(.5)
    finally:
        try:
            await robot.send('app_stop')
            # Keep the recovery intent if stop is not acknowledged.
            recovery_update(probe=False)
            stopped = True
            print('Cleaning stop acknowledged. Check that the robot has stopped.', flush=True)
        except Exception as exc:
            print('Stop not confirmed:', type(exc).__name__, '; watchdog will retry. Use physical stop if necessary.', flush=True)
    if not confirmed:
        print('Mop detachment not confirmed. Use official app if automatic removal did not occur.')
    else:
        print('Mop detachment confirmed by operator, not by telemetry.')
    return confirmed and stopped


async def guided_detach(robot):
    import msvcrt
    print('Enable automatic mop detachment in Roborock app first. Clear the floor and stay near the dock.')
    if input('Type DETACH to start a short vacuum-only cleaning cycle: ') != 'DETACH':
        print('Cancelled; no movement requested.')
        return False
    def key_poll():
        return msvcrt.getwch() if msvcrt.kbhit() else None
    return await detach_probe(robot,key_poll)
