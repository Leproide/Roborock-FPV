import unittest
from fpv import Robot, Video, axis, PULSE_MS
class Fake:
    def __init__(self): self.calls=[]
    async def send(self, name, params):
        self.calls.append((name,params)); return ['ok']
class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_pulses_and_stop(self):
        f=Fake(); r=Robot(f)
        await r.start(); await r.move(.12,.6); await r.move(0,0)
        self.assertEqual(f.calls[1][1][0]['duration'],PULSE_MS)
        self.assertEqual(f.calls[2][1][0]['seqnum'],2)
        self.assertTrue(await r.stop())
        self.assertEqual([x[0] for x in f.calls],['app_rc_start','app_rc_move','app_rc_move','app_rc_stop','app_rc_end'])
        self.assertFalse(r.active)
    async def test_cleaning_stop(self):
        f=Fake(); r=Robot(f); await r.stop(all_cleaning=True)
        self.assertEqual(f.calls[-1][0],'app_stop')
    def test_deadzone_and_video(self):
        self.assertEqual(axis(.1),0); self.assertEqual(axis(1.2),1)
        self.assertFalse(Video().fresh())
if __name__=='__main__': unittest.main()
