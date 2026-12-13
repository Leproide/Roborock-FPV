import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from controls import CollisionFeed, status_interval, local_available
from collision_debug import Capture
from version import VERSION
from pathlib import Path
from tempfile import TemporaryDirectory
import json

class PolicyTests(unittest.TestCase):
    def test_modes(self):
        for local in (True,False):
            self.assertEqual(status_interval('DOCKED',False,local,True), .5 if local else 2.)
            self.assertEqual(status_interval('FPV',True,local,True), .25 if local else 1.)
            self.assertEqual(status_interval('FPV',True,local), .25 if local else 1.)
            self.assertEqual(status_interval('DOCKED',False,local),15. if local else 30.)
            self.assertEqual(status_interval('ACTIVE',False,local),5. if local else 10.)
    def test_lan_property(self):
        self.assertTrue(local_available(SimpleNamespace(device=SimpleNamespace(is_local_connected=True))))
        self.assertFalse(local_available(SimpleNamespace(device=SimpleNamespace(is_local_connected=False))))
        self.assertFalse(local_available(SimpleNamespace(device=SimpleNamespace(is_local_connected=lambda:True))))
        self.assertFalse(local_available(None))
    def test_version(self):
        with TemporaryDirectory() as d:
            path=Path(d)/'trace.jsonl'; c=Capture(path); c.close()
            self.assertEqual(json.loads(path.read_text().splitlines()[0])['version'],VERSION)
    def test_alert_hold(self):
        f=CollisionFeed(None); f.ingest({'adbumper_status':[2,0,0]},100)
        self.assertTrue(f.alert(100.7)); self.assertFalse(f.alert(100.75))

class PollTests(unittest.IsolatedAsyncioTestCase):
    async def test_debug_disarmed(self):
        r=SimpleNamespace(send=AsyncMock(return_value=[{'state':8,'adbumper_status':[2,0,0]}]),trace=Mock())
        f=CollisionFeed(r); f.tick(armed=False,local=True,diagnostic=True); await f.task
        self.assertEqual(f.last_interval,.5); self.assertEqual(f.raw,[2,0,0]); self.assertEqual(f.next-f.completed,.5)
        r.trace.record.assert_called_once_with('poll_policy',armed=False,local_available=True,diagnostic=True,interval_s=.5)
        f.tick(armed=False,local=False,diagnostic=True)
        self.assertEqual(f.next-f.completed,2.)
        self.assertEqual(r.send.await_count,1)
    async def test_map_blocks_poll(self):
        r=SimpleNamespace(send=AsyncMock(),trace=None); f=CollisionFeed(r)
        f.tick(allowed=False,armed=False,local=True,diagnostic=True)
        self.assertIsNone(f.task); r.send.assert_not_called()
    async def test_backoff_not_bypassed_on_policy_change(self):
        r=SimpleNamespace(send=AsyncMock(side_effect=TimeoutError()),trace=None); f=CollisionFeed(r)
        f.tick(armed=False,local=True,diagnostic=True); await f.task
        due=f.next; self.assertEqual(due-f.completed,15.)
        f.tick(armed=True,local=True,diagnostic=True)
        self.assertEqual(f.next,due); self.assertEqual(r.send.await_count,1)
