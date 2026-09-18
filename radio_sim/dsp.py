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



