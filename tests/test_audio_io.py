import sys
import time
import types
import unittest
from unittest.mock import patch
from audio_io import AudioIO, BLOCK, latest
from fpv import parse_args


class FakeStream:
    def __init__(self, **kwargs):
        self.callback = kwargs['callback']; self.closed = False
    def start(self): pass
    def close(self): self.closed = True


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.sd = types.SimpleNamespace(RawInputStream=FakeStream, RawOutputStream=FakeStream)
        with patch.dict(sys.modules, {'sounddevice': self.sd}), patch('audio_io.load_audio_settings', return_value={}):
            self.audio = AudioIO()
    def tearDown(self): self.audio.close()
    def test_microphone_never_opens_without_negotiation(self):
        self.audio.set_talk(True)
        self.assertIsNone(self.audio.input)
        self.assertEqual(self.audio.microphone_block(), bytes(BLOCK*2))
    def test_ptt_release_closes_and_clears(self):
        self.audio.tx = True
        self.assertIsNone(self.audio.input)
        self.audio.set_talk(True)
        mic = self.audio.input
        sample = b'\x11' * (BLOCK*2)
        mic.callback(sample, BLOCK, None, None)
        self.assertEqual(self.audio.microphone_block(), sample)
        mic.callback(sample, BLOCK, None, None)
        self.audio.set_talk(False)
        self.assertTrue(mic.closed)
        self.assertEqual(self.audio.microphone_block(), bytes(BLOCK*2))
    def test_stalled_ui_sends_silence(self):
        self.audio.tx = True; self.audio.set_talk(True)
        latest(self.audio.capture,b'\x11'*(BLOCK*2))
        self.audio.last_ptt = time.monotonic()-1
        self.assertEqual(self.audio.microphone_block(), bytes(BLOCK*2))
        self.assertTrue(self.audio.capture.empty())
    def test_bounded_queue(self):
        for n in range(10): latest(self.audio.capture,n)
        self.assertEqual([self.audio.capture.get_nowait() for _ in range(3)],[7,8,9])
    def test_receive_disabled_without_track(self):
        self.audio.set_listen(True); self.assertIsNone(self.audio.output)
    def test_half_duplex_playback_and_cleanup(self):
        self.audio.rx = self.audio.tx = True
        self.audio.set_listen(True)
        out = self.audio.output
        data = bytearray(BLOCK*2)
        latest(self.audio.playback, b'\x33'*(BLOCK*2))
        out.callback(data,BLOCK,None,None)
        self.assertEqual(bytes(data),b'\x33'*(BLOCK*2))
        self.audio.set_talk(True)
        latest(self.audio.playback,b'\x33'*(BLOCK*2))
        out.callback(data,BLOCK,None,None)
        self.assertEqual(bytes(data),bytes(BLOCK*2))
        self.audio.close(); self.assertTrue(out.closed)
    def test_cli_fallback_and_settings(self):
        self.assertTrue(parse_args(['drive','--no-audio']).no_audio)
        self.assertEqual(parse_args(['audio-settings']).mode,'audio-settings')
        self.assertEqual(parse_args(['sound-volume']).mode,'sound-volume')
