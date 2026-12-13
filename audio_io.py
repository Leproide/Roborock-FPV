"""Optional live audio. No recording; microphone opened only while PTT is held."""
import asyncio
import json
import os
import queue
import time
from fractions import Fraction
from pathlib import Path

RATE = 48000
BLOCK = 960
SETTINGS = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / 'AppData' / 'Local'))) / 'RoborockFPV' / 'audio.json'


def load_audio_settings():
    try:
        data = json.loads(SETTINGS.read_text(encoding='utf-8'))
        if not isinstance(data, dict): return {}
        return data
    except (OSError, ValueError):
        return {}


def audio_setup():
    import sounddevice as sd
    print(sd.query_devices())
    cfg = load_audio_settings()
    for key, direction in [('input', 'input'), ('output', 'output')]:
        value = input(f'{direction} device index (blank = system default): ').strip()
        index = int(value) if value else None
        (sd.check_input_settings if key == 'input' else sd.check_output_settings)(device=index, channels=1, samplerate=RATE, dtype='int16')
        cfg[key] = index
    value = input('PC playback volume 0-100 [70]: ').strip()
    cfg['volume'] = max(0, min(100, int(value or '70')))
    value = input('Robot conversation speaker volume 0-100 (blank = go2rtc default): ').strip()
    cfg['robot_volume'] = max(0, min(100, int(value))) if value else None
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(cfg), encoding='utf-8')
    print('Audio settings saved. No microphone recording made.')


def drain(q):
    while True:
        try: q.get_nowait()
        except queue.Empty: return


def latest(q, item):
    try: q.put_nowait(item)
    except queue.Full:
        try: q.get_nowait()
        except queue.Empty: pass
        try: q.put_nowait(item)
        except queue.Full: pass


class AudioIO:
    def __init__(self):
        import sounddevice as sd
        self.sd = sd
        self.cfg = load_audio_settings()
        self.capture = queue.Queue(maxsize=3)
        self.playback = queue.Queue(maxsize=5)
        self.input = self.output = None
        self.talking = False
        self.listening = False
        self.rx = self.tx = False
        self.error = ''
        self.last_rx = 0.
        self.last_ptt = 0.
        self.input_failed = False
        self.volume = max(0, min(100, int(self.cfg.get('volume', 70))))

    def set_listen(self, enabled):
        if enabled and not self.rx: return
        self.listening = False
        if self.output is not None:
            try: self.output.close()
            except Exception: pass
            self.output = None
        drain(self.playback)
        if enabled:
            try:
                self.output = self.sd.RawOutputStream(device=self.cfg.get('output'), samplerate=RATE, blocksize=BLOCK, channels=1, dtype='int16', callback=self._output)
                self.output.start()
                self.listening = True
            except Exception as exc:
                self.error = 'Speaker: '+type(exc).__name__
                if self.output is not None:
                    try: self.output.close()
                    except Exception: pass
                    self.output = None

    def _output(self, outdata, frames, timing, status):
        try: data = self.playback.get_nowait() if self.listening and not self.talking else b''
        except queue.Empty: data = b''
        outdata[:] = data[:len(outdata)].ljust(len(outdata), b'\0')

    def _input(self, indata, frames, timing, status):
        if self.talking and time.monotonic()-self.last_ptt < .25:
            latest(self.capture, bytes(indata))

    def set_talk(self, enabled):
        enabled = bool(enabled and self.tx)
        if not enabled: self.input_failed = False
        if enabled and self.input_failed: return
        if enabled: self.last_ptt = time.monotonic()
        if enabled == self.talking: return
        self.talking = False
        drain(self.capture)
        drain(self.playback)
        if self.input is not None:
            try: self.input.close()
            except Exception: pass
            self.input = None
        if enabled:
            try:
                self.input = self.sd.RawInputStream(device=self.cfg.get('input'), samplerate=RATE, blocksize=BLOCK, channels=1, dtype='int16', callback=self._input)
                self.talking = True
                self.input.start()
            except Exception as exc:
                self.input_failed = True
                self.error = 'Microphone: '+type(exc).__name__
                self.talking = False
                if self.input is not None:
                    try: self.input.close()
                    except Exception: pass
                    self.input = None

    def microphone_block(self):
        if self.talking and time.monotonic()-self.last_ptt < .25:
            try: return self.capture.get_nowait()[:BLOCK*2].ljust(BLOCK*2,b'\0')
            except queue.Empty: pass
        drain(self.capture)
        return bytes(BLOCK*2)

    def mic_track(self):
        from aiortc import MediaStreamTrack
        from av import AudioFrame
        audio = self
        class Mic(MediaStreamTrack):
            kind = 'audio'
            def __init__(self):
                super().__init__(); self.pts = 0; self.next = None
            async def recv(self):
                now = time.monotonic()
                self.next = now if self.next is None else max(now, self.next + BLOCK/RATE)
                await asyncio.sleep(max(0, self.next-time.monotonic()))
                frame = AudioFrame(format='s16', layout='mono', samples=BLOCK)
                frame.planes[0].update(audio.microphone_block().ljust(frame.planes[0].buffer_size, b'\0'))
                frame.sample_rate = RATE; frame.pts = self.pts; frame.time_base = Fraction(1,RATE)
                self.pts += BLOCK
                return frame
        return Mic()

    async def receive(self, track):
        from av import AudioResampler, AudioFifo
        import numpy as np
        resampler = AudioResampler(format='s16', layout='mono', rate=RATE)
        fifo = AudioFifo()
        try:
            while True:
                frame = await track.recv()
                self.last_rx = time.monotonic()
                for converted in resampler.resample(frame):
                    converted.pts = None
                    fifo.write(converted)
                while fifo.samples >= BLOCK:
                    block = fifo.read(BLOCK)
                    if self.listening and not self.talking:
                        samples = block.to_ndarray().reshape(-1)
                        data = (samples.astype(np.float32)*self.volume/100).astype(np.int16).tobytes()
                        latest(self.playback,data)
        except asyncio.CancelledError: raise
        except Exception as exc:
            self.error = 'Audio receive: '+type(exc).__name__
            self.rx = False

    def status(self):
        rx = 'LIVE' if self.listening and self.rx and time.monotonic()-self.last_rx<2 else 'WAIT' if self.listening else 'MUTED'
        tx = 'TALK' if self.talking else 'MUTED' if self.tx else 'UNAVAILABLE'
        return f'Audio {rx} {self.volume}% | Mic {tx}'+(' | '+self.error if self.error else '')

    def close(self):
        self.set_talk(False)
        self.set_listen(False)


async def signal_ws(pc, session):
    """go2rtc WebSocket offer/answer; keep socket alive for ICE and cleanup."""
    from aiortc import RTCSessionDescription
    from aiortc.sdp import candidate_from_sdp
    import aiohttp
    ws = await session.ws_connect('http://127.0.0.1:1984/api/ws?src=roborock', heartbeat=15)
    pending = []
    async def candidate(value):
        if not value: return
        c = candidate_from_sdp(value.removeprefix('candidate:'))
        c.sdpMid = pc.getTransceivers()[0].mid
        c.sdpMLineIndex = 0
        await pc.addIceCandidate(c)
    async def read_answer():
        async for message in ws:
            if message.type != aiohttp.WSMsgType.TEXT: continue
            item = message.json(); kind = item.get('type'); value = item.get('value')
            if kind == 'error': raise RuntimeError('Audio WebRTC negotiation rejected; retry video-only with -NoAudio')
            if kind == 'webrtc/candidate': pending.append(value)
            if kind == 'webrtc/answer':
                await pc.setRemoteDescription(RTCSessionDescription(sdp=value,type='answer'))
                for v in pending: await candidate(v)
                return
        raise RuntimeError('Audio WebRTC signaling closed')
    try:
        await ws.send_json({'type':'webrtc/offer','value':pc.localDescription.sdp})
        await asyncio.wait_for(read_answer(),15)
    except BaseException:
        await ws.close(); raise
    async def receive_candidates():
        async for message in ws:
            if message.type != aiohttp.WSMsgType.TEXT: continue
            item = message.json()
            if item.get('type') == 'webrtc/candidate': await candidate(item.get('value'))
    return ws, asyncio.create_task(receive_candidates())
