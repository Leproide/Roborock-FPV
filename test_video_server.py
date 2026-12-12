import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace as NS
from urllib.parse import urlsplit, parse_qs
from video_server import camera_source, get_pin

class VideoConfigTests(unittest.TestCase):
    def test_source(self):
        user = NS(rriot=NS(u='a+b',s='s&x',k='abc',r=NS(m='ssl://mqtt.example.invalid:8883')))
        device = NS(duid='device',local_key='a?b')
        url = urlsplit(camera_source(user,device,'14789'))
        self.assertEqual(url.netloc,'mqtt.example.invalid:8883')
        self.assertEqual(parse_qs(url.query), {'u':['a+b'],'s':['s&x'],'k':['abc'],'did':['device'],'key':['a?b'],'pin':['14789']})
    def test_pin_cached_per_device(self):
        session={}; save=Mock()
        with patch('video_server.getpass.getpass',return_value='14789') as prompt:
            self.assertEqual(get_pin(session,'a',save),'14789')
            self.assertEqual(get_pin(session,'a',save),'14789')
            self.assertEqual(prompt.call_count,1)
            self.assertEqual(save.call_count,1)
    def test_reset(self):
        session={'camera_pins':{'a':'123'}}
        with patch('video_server.getpass.getpass',return_value='456'):
            self.assertEqual(get_pin(session,'a',Mock(),True),'456')
    def test_invalid_pin(self):
        with patch('video_server.getpass.getpass',return_value=''):
            with self.assertRaises(RuntimeError): get_pin({},'a',Mock())
