"""Build simulated wideband samples from simultaneous transmitter blocks."""
import numpy as np

from .config import BLOCK_SAMPLES, SAMPLE_RATE
from .dsp import FMModulator, SignalBlock, awgn, path_gain

DEFAULT_NOISE_POWER = 1e-5


class ToneSource:
    def __init__(self, frequency=700):
        self.frequency = frequency
        self.offset = 0

    def read(self):
        indices = self.offset + np.arange(BLOCK_SAMPLES)
        self.offset += BLOCK_SAMPLES
        return 0.6 * np.sin(2 * np.pi * self.frequency * indices / SAMPLE_RATE)


class SyntheticTransmitter:
    def __init__(self, center, tone=700):
        self.source = ToneSource(tone)
        self.modulator = FMModulator(center)

    def emit(self):
        return self.modulator.process(self.source.read())


class Medium:
    def __init__(self, noise_power=DEFAULT_NOISE_POWER, seed=None):
        self.noise_power = noise_power
        self.rng = np.random.default_rng(seed)

    def render(self, links):
        noise = awgn(self.rng, self.noise_power)
        components = [path_gain(distance) * block.samples for block, distance in links]
        composite = noise.copy()
        for component in components:
            composite += component
        return SignalBlock(composite), components, noise

    def mix(self, links):
        return self.render(links)[0]