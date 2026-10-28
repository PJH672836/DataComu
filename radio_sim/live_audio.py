"""PortAudio adapters with bounded callback queues."""
from collections import deque

import numpy as np
import sounddevice as sd

from .config import BLOCK_SAMPLES, SAMPLE_RATE


class PlaybackBuffer:
    def __init__(self, prefill=3, capacity=9):
        self.queue = deque(maxlen=capacity)
        self.prefill = prefill
        self.primed = False

    def write(self, samples):
        self.queue.append(samples)

    def read(self):
        if not self.primed:
            if len(self.queue) < self.prefill:
                return None
            self.primed = True
        try:
            return self.queue.popleft()
        except IndexError:
            self.primed = False
            return None


class LiveMicrophone:
    def __init__(self, device=None):
        if device is None:
            device = sd.default.device[0]
        if device < 0:
            raise ValueError(
                "마이크 입력 장치가 선택되지 않았습니다. 설정 > 오디오 > 마이크 > 장치 선택 "
                "에서 마이크를 선택하거나 송신 소스를 PCM WAV로 변경하세요."
            )
        self.queue = deque(maxlen=6)
        self.stream = sd.InputStream(
            samplerate=SAMPLE_RATE, blocksize=BLOCK_SAMPLES, channels=1,
            dtype="float32", device=device, callback=self._capture,
        )
        try:
            self.stream.start()
        except sd.PortAudioError:
            self.stream.close()
            raise

    def _capture(self, data, frames, clock, status):
        if frames == BLOCK_SAMPLES:
            self.queue.append(data[:, 0].copy())

    def read(self):
        try:
            return self.queue.popleft()
        except IndexError:
            return np.zeros(BLOCK_SAMPLES)

    def close(self):
        self.stream.close()


class LiveSpeaker:
    def __init__(self, device=None):
        self.buffer = PlaybackBuffer()
        self.stream = sd.OutputStream(
            samplerate=SAMPLE_RATE, blocksize=BLOCK_SAMPLES, channels=1,
            dtype="float32", device=device, callback=self._play,
        )
        try:
            self.stream.start()
        except sd.PortAudioError:
            self.stream.close()
            raise

    def _play(self, data, frames, clock, status):
        samples = self.buffer.read()
        if samples is None or frames != BLOCK_SAMPLES:
            data.fill(0)
        else:
            data[:, 0] = 0.7 * samples

    def write(self, samples):
        self.buffer.write(samples)

    def close(self):
        self.stream.close()
