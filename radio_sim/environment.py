"""Component power measurements from the realized simulated signal."""
from dataclasses import dataclass

import numpy as np

from .config import BAND_HALF_WIDTH
from .dsp import SignalBlock, db_ratio, spectrum


@dataclass(frozen=True, slots=True)
class BandMetrics:
    center: float
    signal: float
    noise: float
    interference: float = 0.0

    @property
    def snr(self):
        return db_ratio(self.signal, self.noise)

    @property
    def overlapping(self):
        # Ignore leakage and interference far below the current noise floor.
        return self.interference > max(self.signal * 0.01, self.noise * 2)

    @property
    def sinr(self):
        return db_ratio(self.signal, self.noise + self.interference)


def band_power(samples, center):
    frequencies, bins = spectrum(SignalBlock(samples))
    return float(bins[np.abs(frequencies - center) <= BAND_HALF_WIDTH].sum())


def measure(center, components, noise):
    noise_power = band_power(noise, center)
    powers = [band_power(samples, center) for samples in components]
    # The strongest component is the desired signal in this unaddressed radio.
    desired = max(powers, default=0.0)
    return BandMetrics(center, desired, noise_power, max(0.0, sum(powers) - desired))
