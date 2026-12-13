import asyncio
import unittest
from types import SimpleNamespace
from map_view import MapFeed

PNG = b'\x89PNG\r\n\x1a\nmock'

class FakeMap:
    def __init__(self):
        self.image_content = PNG
        self.map_data = SimpleNamespace(vacuum_position=SimpleNamespace(x=100, y=200, a=90))
        self.calls = 0
        self.delay = 0

    async def refresh(self):
        self.calls += 1
        await asyncio.sleep(self.delay)

class Tests(unittest.IsolatedAsyncioTestCase):
    async def test_success_and_pose(self):
        f = MapFeed(FakeMap())
        await f.refresh()
        self.assertEqual(f.image, PNG)
        self.assertEqual(f.pose, (100, 200, 90))
        self.assertIsNone(f.error)
        self.assertIn('Map snapshot', f.status())

    async def test_invalid_preserves_previous(self):
        t = FakeMap(); f = MapFeed(t)
        await f.refresh(); last = f.last
        t.image_content = None
        await f.refresh()
        self.assertEqual(f.image, PNG)
        self.assertEqual(f.last, last)
        self.assertEqual(f.error, 'ValueError')

    async def test_timeout(self):
        t = FakeMap(); t.delay = 1
        f = MapFeed(t, timeout=.01)
        await f.refresh()
        self.assertEqual(f.error, 'TimeoutError')
        self.assertIsNone(f.image)

    async def test_gating_and_cancellation(self):
        t = FakeMap(); t.delay = 1; f = MapFeed(t)
        f.tick(allowed=False, force=True)
        self.assertIsNone(f.task)
        f.tick(); task = f.task
        f.tick(force=True)
        self.assertIs(f.task, task)
        await asyncio.sleep(0)
        await f.close()
        self.assertTrue(task.cancelled())
        self.assertFalse(f.busy)

    async def test_missing_trait_and_pose(self):
        f = MapFeed(None); f.tick(force=True)
        self.assertIsNone(f.task)
        t = FakeMap(); t.map_data = None; f = MapFeed(t)
        await f.refresh()
        self.assertIsNone(f.pose)
        self.assertEqual(f.image, PNG)
