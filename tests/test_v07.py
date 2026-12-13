import unittest
from controls import throttle, drive_axes, map_step, MAP_STEPS, fan_target, ButtonEdges, HoldAction, controls_neutral

class V07Tests(unittest.TestCase):
    def test_trigger_unsigned_and_deadzone(self):
        for raw in (-32768, 0, 1000): self.assertEqual(throttle(raw),0)
        self.assertAlmostEqual(throttle(32767),1)
        self.assertEqual(throttle(40000),1)
        self.assertTrue(.45 < throttle(16384) < .55)
    def test_forward_reverse_and_pivot(self):
        self.assertEqual(drive_axes(0,0,0,.12,.6),(0,0))
        self.assertEqual(drive_axes(0,32767,0,.12,.6),(.12,0))
        self.assertEqual(drive_axes(0,0,32767,.12,.6),(-.12,0))
        self.assertEqual(drive_axes(32767,0,0,.12,.6),(0,-.6))
        self.assertEqual(drive_axes(32767,32767,32767,.12,.6),(0,0))
    def test_proportional_speed(self):
        v,w=drive_axes(16384,16384,0,.12,.6)
        self.assertAlmostEqual(v,.12*throttle(16384))
        self.assertAlmostEqual(w,-.6*16384/32767)
        v,w=drive_axes(0,0,16384,.12,.6)
        self.assertAlmostEqual(v,-.12*throttle(16384))
        self.assertEqual(w,0)
    def test_neutral_requires_both_released(self):
        self.assertTrue(controls_neutral(0,0,0))
        self.assertFalse(controls_neutral(0,32767,0))
        self.assertFalse(controls_neutral(0,0,32767))
        self.assertFalse(controls_neutral(0,32767,32767))
        self.assertFalse(controls_neutral(32767,0,0))
    def test_map_steps(self):
        self.assertEqual(len(MAP_STEPS),9)
        self.assertEqual(map_step(.30,-1),.25)
        self.assertEqual(map_step(.30,1),.35)
        self.assertEqual(map_step(.15,-1),.15)
        self.assertEqual(map_step(.55,1),.55)
    def test_fan_steps(self):
        self.assertEqual(fan_target(102,'up'),103)
        self.assertEqual(fan_target(102,'down'),101)
        self.assertEqual(fan_target(102,'boost'),108)
        self.assertEqual(fan_target(108,'down'),104)
        self.assertEqual(fan_target(108,'up'),108)
        for current in (None,105,106,999): self.assertIsNone(fan_target(current,'up'))
    def test_buttons_one_action_and_reconnect(self):
        e=ButtonEdges(); self.assertEqual(e.update(True,False,False,False,False),(False,)*5)
        e.update(False,False,False,False,False)
        self.assertTrue(e.update(True,False,False,False,False)[0])
        self.assertFalse(e.update(True,False,False,False,False)[0])
        e.reset(); self.assertFalse(e.update(True,False,False,False,False)[0])
    def test_three_second_hold(self):
        h=HoldAction(3); h.update(False,0); h.update(True,1)
        self.assertFalse(h.update(True,3.999)); self.assertTrue(h.update(True,4)); self.assertFalse(h.update(True,6))
