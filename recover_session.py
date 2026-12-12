"""Emergency cleanup using the saved account and exact journaled robot; no prompts."""
import asyncio
import os
import sys
from recovery_state import ENV, read, update
from session_store import load_session
from video_server import release_camera


async def recover():
    from roborock.data import UserData
    from roborock.devices.device_manager import UserParams, create_device_manager
    from roborock.map import MapParserConfig
    from fpv import Robot
    state = read(os.environ[ENV])
    session = load_session()
    if not session or session.get('duid') != state['device']:
        print('Saved session missing or selected device changed; refusing recovery.')
        return 1
    user = UserData.from_dict(session['user_data'])
    manager = await asyncio.wait_for(create_device_manager(UserParams(username=session['username'], user_data=user,
                     base_url=session.get('base_url')), map_parser_config=MapParserConfig(show_background=False)), 15)
    try:
        devices = await asyncio.wait_for(manager.get_devices(), 8)
        d = next((d for d in devices if d.duid == state['device'] and d.v1_properties is not None), None)
        if d is None:
            print('Journaled robot not found; refusing other devices.')
            return 1
        robot = Robot(d.v1_properties.command)
        if state['rc']:
            # RC has no per-client ownership token; only send if our intent remains.
            print('Recovery: RC stop/end')
            await robot.stop()
        if state['probe']:
            try:
                await robot.send('app_stop', timeout=3)
                update(probe=False)
                print('Recovery: test cleaning stop acknowledged.')
            except Exception as exc:
                print('Recovery: cleaning stop failed:', type(exc).__name__)
        if state['camera']:
            if await release_camera(robot): update(camera=False)
        state = read(os.environ[ENV])
        return int(any(state[k] for k in ('rc','camera','probe')))
    finally:
        await asyncio.wait_for(manager.close(), 5)


if __name__ == '__main__':
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        result = asyncio.run(recover())
    except Exception as exc:
        print('Recovery exception:', type(exc).__name__)
        result = 1
    sys.exit(result)
