import ast
import unittest
from pathlib import Path
from controls import stop_policy

class StopPolicyTests(unittest.TestCase):
    def test_focus_loss_preserves_auto(self):
        self.assertEqual(stop_policy(False, False, False, True), (True, False))
    def test_video_loss_preserves_auto(self):
        self.assertEqual(stop_policy(False, False, False, True), (True, False))
    def test_controller_disconnect_preserves_auto(self):
        self.assertEqual(stop_policy(False, False, False, True), (True, False))
    def test_circle_or_space_cancels_auto(self):
        self.assertEqual(stop_policy(False, True, False, True), (True, True))
        self.assertEqual(stop_policy(True, True, False, True), (True, True))
    def test_toggle_only_disarms(self):
        self.assertEqual(stop_policy(True, False, True, False), (True, False))
    def test_normal_running(self):
        self.assertEqual(stop_policy(True, False, False, True), (False, False))
    def test_window_focus_event_uses_safety_stop(self):
        tree=ast.parse(Path(__file__).with_name('fpv.py').read_text())
        node=next(n for n in ast.walk(tree) if isinstance(n,ast.If) and ast.unparse(n.test)=='ev.type == pg.WINDOWFOCUSLOST')
        self.assertEqual(ast.unparse(node.body[0]),'safety_stop = True')
    def test_controller_disconnect_uses_safety_stop(self):
        tree=ast.parse(Path(__file__).with_name('fpv.py').read_text())
        node=next(n for n in ast.walk(tree) if isinstance(n,ast.If) and ast.unparse(n.test)=='drive_mode and pad is not None and (not pad.attached())')
        self.assertIn('safety_stop = True',[ast.unparse(x) for x in node.body])
