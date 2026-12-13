import ast
import unittest
from pathlib import Path
from unittest.mock import patch
from controls import DockHold, stop_policy
from fpv import Robot, parse_args


class DockHoldTests(unittest.TestCase):
    def ready(self):
        hold = DockHold(3)
        self.assertEqual(hold.update(False, 0), (False, False, False))
        return hold

    def test_requires_initial_release(self):
        hold = DockHold(3)
        self.assertEqual(hold.update(True, 0), (False, False, False))
        self.assertEqual(hold.update(True, 5), (False, False, False))
        hold.update(False, 6)
        self.assertEqual(hold.update(True, 7), (True, False, False))

    def test_stop_now_then_dock_once(self):
        hold = self.ready()
        self.assertEqual(hold.update(True, 1), (True, False, False))
        self.assertEqual(hold.update(True, 3.99), (False, False, False))
        self.assertEqual(hold.update(True, 4), (False, True, False))
        self.assertEqual(hold.update(True, 6.99), (False, False, False))
        self.assertEqual(hold.update(True, 7), (False, False, True))
        self.assertEqual(hold.update(True, 9), (False, False, False))

    def test_early_release_stops_without_docking(self):
        hold = self.ready()
        self.assertEqual(hold.update(True, 1), (True, False, False))
        self.assertEqual(hold.update(False, 2), (False, False, False))
        self.assertEqual(hold.update(False, 7), (False, False, False))
        self.assertEqual(hold.update(True, 8), (True, False, False))
        self.assertEqual(hold.update(True, 10.99), (False, False, False))
        self.assertEqual(hold.update(True, 11), (False, True, False))

    def test_safety_loss_or_circle_requires_release(self):
        hold = self.ready()
        hold.update(True, 1)
        self.assertEqual(hold.update(True, 2, False), (False, False, False))
        self.assertEqual(hold.update(True, 5, True), (False, False, False))
        self.assertEqual(hold.update(False, 6), (False, False, False))
        self.assertEqual(hold.update(True, 7), (True, False, False))
        self.assertEqual(hold.update(True, 10), (False, True, False))

    def test_disconnect_reset(self):
        hold = self.ready()
        hold.update(True, 1)
        hold.reset()
        self.assertEqual(hold.update(True, 10), (False, False, False))

    def test_stop_policy_dock_press_and_focus(self):
        self.assertEqual(stop_policy(True, True, False, False), (True, False))
        self.assertEqual(stop_policy(True, True, False, True), (True, True))
        self.assertEqual(stop_policy(False, False, False, True), (True, False))

    def test_rebase_default(self):
        self.assertEqual(parse_args(['drive']).motion_mode, 'rebase')

    def test_window_wiring(self):
        source = Path(__file__).with_name('fpv.py').read_text()
        tree = ast.parse(source)
        tests = [ast.unparse(n.test) for n in ast.walk(tree) if isinstance(n, ast.If)]
        calls = [ast.unparse(n) for n in ast.walk(tree) if isinstance(n, ast.Call)]
        self.assertIn('stop_policy(safe, stop or dock_started, toggle and armed, auto_task)', calls)
        self.assertIn('dock_hold.update(dock_pressed, now, allow_dock)', calls)
        self.assertIn('armed and robot.active and safe and (not dock_pressed) and video.fresh() and pg.key.get_focused() and pad.attached()', tests)
        self.assertNotIn('neutral', next(ast.unparse(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='allow_dock' for t in n.targets)))


class DockWireTests(unittest.IsolatedAsyncioTestCase):
    async def test_stop_and_charge_order(self):
        class Fake:
            def __init__(self): self.calls = []
            async def send(self, name, params):
                self.calls.append(name)
                return ['ok']
        wire = Fake()
        robot = Robot(wire)
        with patch('fpv.recovery_update'):
            await robot.start()
            self.assertTrue(await robot.stop())
            self.assertFalse(robot.active)
            await robot.autonomous('app_charge')
        self.assertEqual(wire.calls, ['app_rc_start','app_rc_stop','app_rc_end','app_charge'])

    async def test_autonomous_blocked_when_rc_stop_fails(self):
        class Fake:
            def __init__(self): self.calls = []
            async def send(self, name, params):
                self.calls.append(name)
                if name == 'app_rc_end': raise RuntimeError('mock failure')
                return ['ok']
        wire = Fake()
        robot = Robot(wire)
        with patch('fpv.recovery_update'):
            await robot.start()
            with self.assertRaises(RuntimeError): await robot.autonomous('app_charge')
        self.assertNotIn('app_charge', wire.calls)
