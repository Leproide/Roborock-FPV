import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, AsyncMock
from recovery_state import ENV, read, update, pending
from fpv import Robot


class JournalTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'intent.json'
        self.env = patch.dict(os.environ, {ENV: str(self.path)})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_initial_read_only(self):
        self.assertFalse(pending(self.path))
        update(device='d1')
        self.assertFalse(pending(self.path))
        self.assertEqual(read(self.path)['device'], 'd1')

    def test_intents_independent(self):
        update(device='d1', camera=True, rc=True)
        update(rc=False)
        self.assertTrue(pending(self.path))
        update(camera=False)
        self.assertFalse(pending(self.path))

    def test_device_cannot_change(self):
        update(device='d1', rc=True)
        with self.assertRaises(RuntimeError): update(device='d2')
        self.assertEqual(read(self.path)['device'], 'd1')

    def test_no_device_no_intent(self):
        with self.assertRaises(RuntimeError): update(rc=True)
        self.assertFalse(self.path.exists())

    def test_invalid_fails_closed(self):
        self.path.write_text('{"rc": true}', encoding='utf-8')
        with self.assertRaises(ValueError): pending(self.path)

    async def test_intent_written_before_start_even_if_failed(self):
        update(device='d1')
        class Cmd:
            async def send(_, name, params):
                self.assertTrue(read(self.path)['rc'])
                raise TimeoutError()
        r = Robot(Cmd())
        with self.assertRaises(TimeoutError): await r.start()
        self.assertTrue(pending(self.path))
        self.assertTrue(r.active)

    async def test_end_ack_clears_only_rc(self):
        update(device='d1', rc=True, camera=True)
        class Cmd:
            async def send(_, name, params): return ['ok']
        self.assertTrue(await Robot(Cmd()).stop())
        self.assertFalse(read(self.path)['rc'])
        self.assertTrue(read(self.path)['camera'])

    async def test_end_failure_retains_rc(self):
        update(device='d1', rc=True)
        class Cmd:
            async def send(_, name, params):
                if name == 'app_rc_end': raise TimeoutError()
                return ['ok']
        self.assertFalse(await Robot(Cmd()).stop())
        self.assertTrue(pending(self.path))

    def test_abrupt_exit_leaves_journal(self):
        import subprocess, sys
        p = subprocess.run([sys.executable, '-c', 'from recovery_state import update; import os; update(device="d1", camera=True, rc=True); os._exit(7)'])
        self.assertEqual(p.returncode, 7)
        self.assertTrue(read(self.path)['rc'])
        self.assertTrue(read(self.path)['camera'])
