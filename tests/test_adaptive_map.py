import asyncio
import unittest
from unittest.mock import patch, AsyncMock
from map_view import MapFeed, map_activity
from controls import CollisionFeed
from test_map_view import FakeMap

class AdaptiveTests(unittest.IsolatedAsyncioTestCase):
    async def test_dock_cache_and_transition(self):
        clock=[100.]
        t=FakeMap(); f=MapFeed(t)
        with patch('map_view.time.monotonic',side_effect=lambda: clock[0]):
            f.set_activity('DOCKED'); f.tick(); await f.task
            clock[0]=200.; f.tick(); self.assertEqual(t.calls,1)
            f.set_activity('ACTIVE'); f.tick(); await f.task
            self.assertEqual(t.calls,2)
            clock[0]=204.; f.tick(force=True); self.assertEqual(t.calls,2)
            clock[0]=205.; f.tick(); await f.task; self.assertEqual(t.calls,3)
            f.set_activity('DOCKED'); clock[0]=210.; f.tick(); await f.task
            clock[0]=1000.; f.tick(); self.assertEqual(t.calls,4)
    async def test_backoff_even_on_manual_refresh(self):
        clock=[100.]; t=FakeMap(); t.image_content=None; f=MapFeed(t)
        with patch('map_view.time.monotonic',side_effect=lambda: clock[0]):
            f.tick(); await f.task; self.assertEqual(f.retry_after,115)
            clock[0]=114.; f.tick(force=True); self.assertEqual(t.calls,1)
            clock[0]=115.; f.tick(); await f.task; self.assertEqual(f.retry_after,145)
    async def test_unchanged_snapshot_age(self):
        clock=[100.]; f=MapFeed(FakeMap())
        with patch('map_view.time.monotonic',side_effect=lambda: clock[0]):
            await f.refresh(); clock[0]=105.; await f.refresh()
            self.assertEqual(f.changed,100); self.assertEqual(f.last,105)
    async def test_status_adaptive(self):
        robot=AsyncMock(); robot.trace=None
        robot.send.return_value=[{'state':8,'in_cleaning':0}]; f=CollisionFeed(robot)
        f.tick(armed=False,local=True); await f.task
        self.assertEqual(f.current_data()['state'],8); self.assertEqual(f.last_interval,15)
        f.tick(armed=True,local=True)
        self.assertEqual(f.last_interval,.25)
        self.assertEqual(robot.send.await_count,1)
        f.next=0; f.tick(armed=True,local=True); await f.task
        self.assertEqual(robot.send.await_count,2)
    def test_activity(self):
        self.assertEqual(map_activity({'state':8,'in_cleaning':1}),'DOCKED')
        self.assertEqual(map_activity({'state':5}),'ACTIVE')
        self.assertEqual(map_activity({'state':6}),'ACTIVE')
        self.assertEqual(map_activity({'state':10,'in_cleaning':1}),'IDLE')
        self.assertEqual(map_activity(None),'UNKNOWN')
        self.assertEqual(map_activity({'state':8},True),'FPV')
