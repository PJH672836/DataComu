"""PCM sources, streaming preprocessing and sinks."""
from math import gcd
import wave

import numpy as np
from scipy.signal import resample_poly

from .config import BLOCK_SAMPLES, SAMPLE_RATE
from .dsp import StreamingFilter, lowpass


class VoiceFilter:
    def __init__(self):
        self.dc = StreamingFilter(75, "highpass", order=2)
        self.voice = lowpass()

    def process(self, samples):
        return np.clip(self.voice.process(self.dc.process(samples)), -1, 1)


class WavSource:
    def __init__(self, path):
        try:
            with wave.open(str(path), "rb") as wav:
                width, channels, rate = wav.getsampwidth(), wav.getnchannels(), wav.getframerate()
                data = wav.readframes(wav.getnframes())
        except (wave.Error, EOFError) as exc:
            raise ValueError(f"Invalid PCM WAV: {path}") from exc
        if width == 1:
            pcm = np.frombuffer(data, dtype="u1").astype(np.float64) - 128
        elif width == 3:
            triples = np.frombuffer(data, dtype="u1").reshape(-1, 3).astype(np.int32)
            pcm = triples @ np.array([1, 256, 65536])
            pcm = (pcm ^ (1 << 23)) - (1 << 23)
        else:
            pcm = np.frombuffer(data, dtype=f"<i{width}")
        samples = pcm.reshape(-1, channels).mean(axis=1) / (2 ** (8 * width - 1))
        if rate != SAMPLE_RATE and len(samples):
            divisor = gcd(rate, SAMPLE_RATE)
            samples = resample_poly(samples, SAMPLE_RATE // divisor, rate // divisor)
        peak = np.max(np.abs(samples), initial=0)
        self.samples = samples * (0.8 / peak) if peak else samples
        self.offset = 0

    def read(self):
        block = self.samples[self.offset:self.offset + BLOCK_SAMPLES]
        if not len(block):
            return None
        self.offset += BLOCK_SAMPLES
        return np.pad(block, (0, BLOCK_SAMPLES - len(block)))


class WavSink:
    def __init__(self, path):
        self.wav = wave.open(str(path), "wb")
        self.wav.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))

    def write(self, samples):
        pcm = np.rint(np.clip(samples, -1, 1) * 32767).astype("<i2")
        self.wav.writeframesraw(pcm.tobytes())

    def close(self):
        self.wav.close()
