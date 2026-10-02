"""Streaming real-passband FM and block-domain measurements."""
from dataclasses import dataclass

import numpy as np
from scipy import signal

from .config import BAND_HALF_WIDTH, BLOCK_SAMPLES, FM_DEVIATION, SAMPLE_RATE, VOICE_CUTOFF


@dataclass(frozen=True, slots=True)
class SignalBlock:
    samples: np.ndarray

    def __post_init__(self):
        samples = np.asarray(self.samples, dtype=np.float64)
        if samples.shape != (BLOCK_SAMPLES,) or not np.isfinite(samples).all():
            raise ValueError("Expected one finite 10 ms sample block")
        object.__setattr__(self, "samples", samples)


def power(samples):
    return float(np.mean(np.abs(samples) ** 2))


def rms(samples):
    return power(samples) ** 0.5


def db_ratio(numerator, denominator=1.0):
    return float(10 * np.log10(max(numerator, 1e-20) / max(denominator, 1e-20)))


def awgn(rng, noise_power, count=BLOCK_SAMPLES):
    return rng.normal(0, np.sqrt(noise_power), count)


def path_gain(distance, reference=1.0, exponent=2.0, reference_loss_db=0.0):
    if distance <= 0 or reference <= 0:
        raise ValueError("Distances must be positive")
    loss = reference_loss_db + 10 * exponent * np.log10(max(distance / reference, 1))
    return float(10 ** (-loss / 20))


class StreamingFilter:
    def __init__(self, cutoff, kind, order=6):
        self.sos = signal.butter(order, cutoff, btype=kind, fs=SAMPLE_RATE, output="sos")
        self.state = np.zeros((len(self.sos), 2))

    def process(self, samples):
        output, self.state = signal.sosfilt(self.sos, samples, zi=self.state)
        return output


def lowpass(cutoff=VOICE_CUTOFF):
    return StreamingFilter(cutoff, "lowpass")


def bandpass(center):
    return StreamingFilter((center - BAND_HALF_WIDTH, center + BAND_HALF_WIDTH), "bandpass")


class FMModulator:
    def __init__(self, center):
        self.center = center
        self.phase = 0.0

    def process(self, audio):
        frequency = self.center + FM_DEVIATION * np.clip(audio, -1, 1)
        phase = self.phase + (2 * np.pi / SAMPLE_RATE) * np.cumsum(frequency)
        self.phase = phase[-1] % (2 * np.pi)
        return SignalBlock(np.cos(phase))


class FMDemodulator:
    def __init__(self, center):
        self.step = 2 * np.pi * center / SAMPLE_RATE
        self.phase = 0.0
        self.previous = 0j
        self.channel = StreamingFilter(BAND_HALF_WIDTH, "lowpass", order=8)
        self.audio = lowpass()

    def process(self, block):
        phase = self.phase + self.step * np.arange(len(block.samples))
        self.phase = (phase[-1] + self.step) % (2 * np.pi)
        # Translate the tuned passband to complex baseband and reject the image.
        baseband = self.channel.process(block.samples * np.exp(-1j * phase))
        previous = np.r_[self.previous, baseband[:-1]]
        self.previous = baseband[-1]
        message = np.angle(baseband * previous.conj()) * SAMPLE_RATE / (2 * np.pi * FM_DEVIATION)
        return self.audio.process(np.clip(message, -1, 1))


def spectrum(block):
    samples = block.samples
    window = np.hanning(len(samples))
    bins = np.fft.rfft(samples * window)
    energy = np.abs(bins) ** 2 / (len(samples) * np.sum(window ** 2))
    energy[1:-1] *= 2
    return np.fft.rfftfreq(len(samples), 1 / SAMPLE_RATE), energy
