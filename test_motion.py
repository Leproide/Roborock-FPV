import unittest
from motion import MotionPolicy
from fpv import Robot, parse_args


class MotionTests(unittest.TestCase):
    def test_acceleration(self):
        m=MotionPolicy(); c=m.plan(1,.045,0); m.acknowledged(c,1.01)
        c=m.plan(1.02,.12,0); self.assertEqual((c.velocity,c.reason),(0,'rebase'))
        m.acknowledged(c,1.03)
        self.assertIsNone(m.plan(1.20,.12,0))
        self.assertEqual(m.plan(1.30,.12,0).velocity,.12)
    def test_fresh_input_after_gap(self):
        m=MotionPolicy(); m.acknowledged(m.plan(1,.04,0),1.01)
        m.acknowledged(m.plan(1.1,.12,0),1.11)
        self.assertIsNone(m.plan(2,0,0))
        self.assertEqual(m.plan(2,.07,0).velocity,.07)
    def test_gradual_change(self):
        m=MotionPolicy(); m.acknowledged(m.plan(1,.04,0),1)
        c=m.plan(1.2,.05,0); self.assertEqual(c.reason,'drive'); m.acknowledged(c,1.2)
        self.assertEqual(m.plan(1.4,.061,0).reason,'rebase')
    def test_deceleration_and_reverse(self):
        m=MotionPolicy(); m.acknowledged(m.plan(1,.12,0),1)
        self.assertEqual(m.plan(1.01,.04,0).reason,'rebase')
        m.reset(); m.acknowledged(m.plan(1,.005,0),1)
        self.assertEqual(m.plan(1.01,-.005,0).reason,'rebase')
    def test_steering_only(self):
        m=MotionPolicy(); m.acknowledged(m.plan(1,.06,.1),1)
        self.assertEqual(m.plan(1.2,.06,.4).reason,'drive')
    def test_stop_priority(self):
        for mode in MotionPolicy.MODES:
            m=MotionPolicy(mode); m.acknowledged(m.plan(1,.1,0),1)
            self.assertEqual(m.plan(1.01,0,0).reason,'neutral')
    def test_short(self):
        m=MotionPolicy('short'); c=m.plan(1,.04,0); self.assertEqual(c.duration,120); m.acknowledged(c,1.01)
        self.assertIsNone(m.plan(1.12,.12,0)); self.assertEqual(m.plan(1.14,.12,0).velocity,.12)
    def test_legacy(self):
        m=MotionPolicy('legacy'); m.acknowledged(m.plan(1,.045,0),1)
        self.assertEqual(m.plan(1.16,.12,0).velocity,.12)
    def test_reset(self):
        m=MotionPolicy(); m.acknowledged(m.plan(1,.04,0),1); m.acknowledged(m.plan(1.1,.12,0),1.1); m.reset()
        self.assertEqual(m.plan(1.11,.12,0).reason,'drive')
    def test_cli(self):
        self.assertEqual(parse_args(['drive']).motion_mode,'rebase')
        self.assertEqual(parse_args(['drive','--motion-mode','short']).motion_mode,'short')

class WireTests(unittest.IsolatedAsyncioTestCase):
    async def test_sequence_and_duration(self):
        class Fake:
            def __init__(self): self.calls=[]
            async def send(self,name,params): self.calls.append((name,params)); return ['ok']
        f=Fake(); r=Robot(f)
        await r.move(.04,0,250); await r.move(0,0,250); await r.move(.12,0,120)
        self.assertEqual([x[1][0]['seqnum'] for x in f.calls],[1,2,3])
        self.assertEqual([x[1][0]['duration'] for x in f.calls],[250,250,120])
