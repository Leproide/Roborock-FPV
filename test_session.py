import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch, AsyncMock
import session_store as store
import fpv


class StorageTests(unittest.TestCase):
    def test_roundtrip_and_clear(self):
        # Simulated crypto, never used in application code.
        def fake_dpapi(data, decrypt=False):
            return bytes(x ^ 0xA5 for x in data)
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'LOCALAPPDATA': root}), patch.object(store, '_dpapi', fake_dpapi):
            self.assertIsNone(store.load_session())
            data = {'version': 1, 'username': 'dummy@example.invalid', 'user_data': {'token': 'dummy'}, 'duid': '123'}
            store.save_session(data)
            self.assertEqual(store.load_session(), data)
            self.assertNotIn(b'dummy', store.session_path().read_bytes())
            store.clear_session()
            self.assertIsNone(store.load_session())

    def test_encryption_failure_keeps_previous(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'LOCALAPPDATA': root}), patch.object(store, '_dpapi', side_effect=OSError):
            path = store.session_path()
            path.parent.mkdir()
            path.write_bytes(b'old')
            with self.assertRaises(OSError):
                store.save_session({'version': 1})
            self.assertEqual(path.read_bytes(), b'old')

    def test_choose_by_duid_not_order(self):
        a, b = [SimpleNamespace(duid=i, name=i) for i in ['a', 'b']]
        with patch('builtins.input', side_effect=AssertionError('unexpected prompt')):
            self.assertIs(fpv.choose_device([b,a], 'a'), a)
            self.assertIs(fpv.choose_device([b]), b)

    def test_force_selection(self):
        a, b = [SimpleNamespace(duid=i, name=i) for i in ['a', 'b']]
        with patch('builtins.input', return_value='1'):
            self.assertIs(fpv.choose_device([a,b], 'a', True), b)


class LoginTests(unittest.IsolatedAsyncioTestCase):
    async def test_login_then_reuse(self):
        import sys
        from types import ModuleType
        data = {'token': 'fake', 'rriot': {}}
        user = SimpleNamespace(as_dict=lambda: data)
        class FakeApi:
            def __init__(self, username):
                self.request_code = AsyncMock()
                self.code_login = AsyncMock(return_value=user)
            @property
            async def base_url(self):
                return 'https://example.invalid'
        d = SimpleNamespace(duid='device', name='Robot', v1_properties=SimpleNamespace(command=object()))
        manager = SimpleNamespace(get_devices=AsyncMock(return_value=[d]), close=AsyncMock())
        modules = {n: ModuleType(n) for n in ('roborock','roborock.data','roborock.devices','roborock.devices.device_manager','roborock.web_api','roborock.map')}
        modules['roborock.data'].UserData = SimpleNamespace(from_dict=lambda value: user)
        modules['roborock.devices.device_manager'].UserParams = SimpleNamespace
        modules['roborock.devices.device_manager'].create_device_manager = AsyncMock(return_value=manager)
        modules['roborock.web_api'].RoborockApiClient = FakeApi
        modules['roborock.map'].MapParserConfig = SimpleNamespace
        cache = {}
        def save(value): cache.update(value)
        with patch.dict(sys.modules, modules), patch.object(fpv, 'load_session', side_effect=lambda: dict(cache) if cache else None), patch.object(fpv, 'save_session', side_effect=save), patch('builtins.input', return_value='test@example.invalid') as prompt, patch.object(fpv.getpass, 'getpass', return_value='000000') as otp:
            async with fpv.connect_robot(): pass
            async with fpv.connect_robot(): pass
            self.assertEqual(prompt.call_count, 1)
            self.assertEqual(otp.call_count, 1)
            self.assertEqual(cache['duid'], 'device')
            self.assertEqual(manager.close.await_count, 2)
            self.assertFalse(modules['roborock.devices.device_manager'].create_device_manager.call_args.kwargs['map_parser_config'].show_background)
