import unittest
from dust_cycle import DustCycle, docked, DOCK_TIMEOUT, EMPTY_TIMEOUT
from controls import DockHold, MAP_STEPS
from pathlib import Path

DOCK = dict(state=8, error_code=0, in_cleaning=0, in_returning=0, dust_collection_status=0)

class DustTests(unittest.TestCase):
    def setUp(self):
        self.cycle = DustCycle()
        self.cycle.queue(10.)

    def observe(self, data, now=12., started=11., received=11.5):
        return self.cycle.observe(now,data,started,received)

    def test_waits_for_dock_and_fresh_sample(self):
        self.assertFalse(self.observe(dict(DOCK,state=6)))
        self.assertFalse(self.observe(DOCK,started=9.9))
        self.assertFalse(self.observe(DOCK,now=20))
        self.assertFalse(self.observe(dict(DOCK,in_returning=1)))
        self.assertTrue(self.observe(DOCK))
        self.assertFalse(self.observe(DOCK,now=14,started=13,received=13.5))
        self.assertEqual(self.cycle.phase,'requested')

    def test_completion_requires_observed_emptying(self):
        self.assertTrue(self.observe(DOCK))
        self.assertFalse(self.observe(DOCK,now=14,started=13,received=13.5))
        self.assertEqual(self.cycle.phase,'requested')
        self.assertFalse(self.observe(dict(DOCK,state=22),now=15,started=14,received=14.5))
        self.assertEqual(self.cycle.phase,'running')
        self.assertFalse(self.observe(DOCK,now=16,started=15,received=15.5))
        self.assertEqual(self.cycle.phase,'complete')
        self.assertFalse(self.cycle.may_be_emptying)

    def test_existing_automatic_empty_is_not_duplicated(self):
        self.assertFalse(self.observe(dict(DOCK,state=22)))
        self.assertEqual(self.cycle.phase,'running')
        self.assertFalse(self.observe(DOCK,now=14,started=13,received=13.5))
        self.assertEqual(self.cycle.phase,'complete')

    def test_cancel_and_timeout(self):
        self.cycle.reset()
        self.assertFalse(self.observe(DOCK))
        self.cycle.queue(10.)
        self.assertFalse(self.observe(DOCK,now=10+DOCK_TIMEOUT,started=609,received=609.5))
        self.assertEqual(self.cycle.phase,'failed')
        self.assertFalse(self.cycle.may_be_emptying)

    def test_uncertain_reply_no_retry(self):
        self.assertTrue(self.observe(DOCK))
        self.cycle.fail('unknown result')
        self.assertFalse(self.cycle.queue(13))
        self.assertFalse(self.observe(DOCK,now=14,started=13,received=13.5))
        self.assertTrue(self.cycle.may_be_emptying)

    def test_request_timeout_is_not_completion(self):
        self.assertTrue(self.observe(DOCK))
        self.assertFalse(self.observe(DOCK,now=12+EMPTY_TIMEOUT,started=131,received=131.5))
        self.assertEqual(self.cycle.phase,'failed')
        self.assertTrue(self.cycle.may_be_emptying)

    def test_robot_error(self):
        self.assertFalse(self.observe(dict(DOCK,error_code=12)))
        self.assertEqual(self.cycle.phase,'failed')
        self.assertFalse(docked(dict(state=8)))

    def test_no_empty_after_interrupted_hold(self):
        h=DockHold(3)
        h.update(False,0)
        h.update(True,1)
        self.assertEqual(h.update(True,4),(False,True,False))
        h.update(True,5,False)
        self.assertEqual(h.update(True,8),(False,False,False))

    def test_hud_default(self):
        self.assertEqual(MAP_STEPS[1],.20)
        s=Path(__file__).with_name('fpv.py').read_text()
        self.assertIn('hud_fraction = MAP_STEPS[1]\n    hud_map = True',s)
