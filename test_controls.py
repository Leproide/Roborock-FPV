import unittest
from unittest.mock import AsyncMock, patch
from controls import HoldAction, CollisionFeed, map_width
from fpv import Robot
from video_server import release_camera, GO2RTC_CLIENT_ID

class ControlsTests(unittest.TestCase):
    def test_hold_once_and_release(self):
        h=HoldAction(2)
        self.assertFalse(h.update(False,0))
        self.assertFalse(h.update(True,1))
        self.assertFalse(h.update(True,2.9))
        self.assertTrue(h.update(True,3))
        self.assertFalse(h.update(True,9))
        h.update(False,10); h.update(True,11)
        self.assertTrue(h.update(True,13))
    def test_hold_cancel(self):
        h=HoldAction(); h.update(False,0); h.update(True,1)
        h.update(True,2,False)
        self.assertFalse(h.update(True,6,True))
    def test_collision_baseline_and_bumper(self):
        f=CollisionFeed(None)
        f.ingest({'adbumper_status':[0,0,0],'avoid_count':9},1)
        self.assertFalse(f.alert(1))
        f.ingest({'adbumper_status':[0,1,0],'avoid_count':9},2)
        self.assertTrue(f.alert(2)); self.assertIn('unknown',f.label)
        self.assertFalse(f.alert(4))
        f.ingest({'adbumper_status':[0,0,0],'avoid_count':10},5)
        self.assertIn('not confirmed impact',f.label)
    def test_map_bounds(self):
        self.assertEqual(map_width(1000,.1),150)
        self.assertEqual(map_width(1000,.9),550)

class CleanupTests(unittest.IsolatedAsyncioTestCase):
    async def test_camera_release_owned(self):
        r=AsyncMock(); r.send.side_effect=[[{'client_id':GO2RTC_CLIENT_ID}],['ok'],[{'client_id':'none'}]]
        with patch('video_server.asyncio.sleep',new=AsyncMock()):
            self.assertTrue(await release_camera(r))
        self.assertEqual(r.send.call_args_list[1].args,('stop_camera_preview',{'client_id':GO2RTC_CLIENT_ID}))
    async def test_no_other_camera_disconnect(self):
        r=AsyncMock(); r.send.return_value={'client_id':'other'}
        self.assertFalse(await release_camera(r)); self.assertEqual(r.send.await_count,1)
    async def test_dock_sequence(self):
        c=AsyncMock(); c.send.return_value=['ok']; r=Robot(c)
        await r.start(); await r.autonomous('app_charge')
        self.assertEqual([x.args[0] for x in c.send.await_args_list],['app_rc_start','app_rc_stop','app_rc_end','app_charge'])
    async def test_failed_end_blocks_dock(self):
        c=AsyncMock(); c.send.side_effect=[['ok'],['ok'],['error'],['error']]; r=Robot(c)
        await r.start()
        with self.assertRaises(RuntimeError): await r.autonomous('app_charge')
        self.assertTrue(r.active)
        self.assertNotIn('app_charge',[x.args[0] for x in c.send.await_args_list])
