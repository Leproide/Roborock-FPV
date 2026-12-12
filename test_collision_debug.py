import json
import logging
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock, Mock
from collision_debug import Capture, clean, capture_robot
from fpv import Robot


class CaptureTests(unittest.TestCase):
    def test_decoded_nested_dps(self):
        data = {'dps': {'102': json.dumps({'id': 42, 'result': [{'adbumper_status': [1,0,0], 'new_event': 7}]})}}
        self.assertEqual(clean(json.dumps(data).encode())['dps']['102']['result'][0]['adbumper_status'], [1,0,0])
        self.assertEqual(clean(data)['dps']['102']['result'][0]['new_event'], 7)

    def test_sensitive_values(self):
        data = {'token':'secret123', 'pin':1234, 'local_key':'foo', 'unknown':'unrecognized_secret', 'user_data': {'x': 1}, 'direction':'left', 'method':'app_rc_move'}
        redacted = clean(data)
        self.assertEqual(redacted, {'unknown':{'redacted_string_length':19}, 'direction':'left', 'method':'app_rc_move'})
        self.assertEqual(clean(b'\xff\x01'), {'binary_bytes':2})

    def test_markers_and_channel(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'test.jsonl'
            trace = Capture(path)
            trace.mark('1')
            trace.message(SimpleNamespace(protocol=102,seq=42,payload=b'{"dps":{"999":1}}'))
            trace.rpc('app_rc_move',['ok'],[{'velocity':.1}])
            trace.datachannel('{"collision":"left"}')
            trace.mark('4')
            trace.close()
            rows = [json.loads(l) for l in path.read_text().splitlines()]
            self.assertEqual([r['kind'] for r in rows],['start','marker','device_message','rpc','webrtc_message','marker','end'])
            self.assertEqual(rows[2]['phase'],'left')
            self.assertEqual(rows[3]['params'][0]['velocity'],.1)
            self.assertEqual(rows[4]['payload']['collision'],'left')
            self.assertEqual(rows[-1]['device_messages'],1)

    def test_size_cap(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'test.jsonl'
            trace = Capture(path)
            with patch('collision_debug.MAX_BYTES', trace.size+1):
                trace.record('message', data='long')
                self.assertTrue(trace.full)
            trace.close()
            self.assertEqual(len(path.read_text().splitlines()),1)


class AsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_robot_rpc_success_and_failure(self):
        command=SimpleNamespace(send=AsyncMock(side_effect=[['ok'],TimeoutError()]))
        r=Robot(command); r.trace=Mock()
        await r.send('app_rc_move',[{'velocity':0.1}])
        with self.assertRaises(TimeoutError): await r.send('get_status')
        r.trace.rpc.assert_any_call('app_rc_move',['ok'],[{'velocity':0.1}])
        r.trace.rpc.assert_any_call('get_status',params=None,error='TimeoutError')

    async def test_capture_scope_and_restore_logger(self):
        class Adapter(logging.LoggerAdapter):
            def process(self, msg, kwargs):
                return '[selected] '+msg, kwargs
        logger=logging.Logger('test_collision_device',logging.WARNING)
        handler=logging.NullHandler(); logger.addHandler(handler)
        adapter=Adapter(logger,{})
        subscribe=AsyncMock(side_effect=ValueError('Only one subscription allowed'))
        r=Robot(None); r.device=SimpleNamespace(_logger=adapter,_channel=SimpleNamespace(subscribe=subscribe))
        with tempfile.TemporaryDirectory() as root, patch('collision_debug.__file__',str(Path(root)/'collision_debug.py')):
            async with capture_robot(r,'stationary') as trace:
                self.assertIs(r.trace,trace)
                subscribe.assert_not_called()
                msg=SimpleNamespace(protocol=102,seq=1,payload=b'{"dps":{"999":1}}')
                adapter.debug('Received message from device: %s',msg)
                logger.debug('[other] Received message from device: %s',msg)
            self.assertIsNone(r.trace)
            self.assertEqual(logger.handlers,[handler]); self.assertEqual(logger.level,logging.WARNING)
            rows=[json.loads(l) for l in trace.path.read_text().splitlines()]
            self.assertTrue(next(x for x in rows if x['kind']=='subscription')['available'])
            self.assertEqual(sum(x['kind']=='device_message' for x in rows),1)

    async def test_exception_and_flush(self):
        r=Robot(None); r.device=SimpleNamespace()
        with tempfile.TemporaryDirectory() as root, patch('collision_debug.__file__',str(Path(root)/'collision_debug.py')):
            with self.assertRaises(RuntimeError):
                async with capture_robot(r,'drive') as trace:
                    trace.mark('1')
                    trace.rpc('get_status',[{'adbumper_status':[2,0,0]}])
                    self.assertIn('adbumper_status',trace.path.read_text())
                    raise RuntimeError('secret not to log')
            data=trace.path.read_text()
            self.assertNotIn('secret not to log',data)
            self.assertIn('exception',data)

    async def test_hook_failure_falls_back(self):
        r=Robot(None); r.device=SimpleNamespace()
        with tempfile.TemporaryDirectory() as root, patch('collision_debug.__file__',str(Path(root)/'collision_debug.py')):
            async with capture_robot(r,'stationary') as trace:
                trace.rpc('get_status',[{'state':8}])
            rows=[json.loads(l) for l in trace.path.read_text().splitlines()]
            self.assertFalse(next(x for x in rows if x['kind']=='subscription')['available'])
            self.assertTrue(any(x['kind']=='rpc' for x in rows))
