"""Known-frame coherent BPSK test, independent of the analog FM audio path."""
from dataclasses import dataclass

import numpy as np

from .config import BLOCK_SAMPLES, CHANNELS, SAMPLE_RATE
from .dsp import SignalBlock

SYMBOL_SAMPLES = 24
PILOT = np.array([1, 0, 1, 1, 0, 0, 1, 0], dtype=bool)
PAYLOAD = np.array([0, 1, 0, 1, 1, 0, 0, 1, 0, 0, 1, 1], dtype=bool)


class Bpsk:
    def __init__(self, center):
        if center not in CHANNELS:
            raise ValueError("Digital test uses one of the three preset frequencies")
        phase = 2 * np.pi * center * np.arange(BLOCK_SAMPLES) / SAMPLE_RATE
        self.carrier = np.exp(1j * phase)
        symbols = 2 * np.r_[PILOT, PAYLOAD].astype(float) - 1
        self.frame = SignalBlock(0.6 * np.repeat(symbols, SYMBOL_SAMPLES) * self.carrier.real)

    def decode(self, block):
        mixed = block.samples * self.carrier.conj()
        symbols = 2 * mixed.reshape(-1, SYMBOL_SAMPLES).mean(axis=1)
        pilot = symbols[:len(PILOT)] * (2 * PILOT.astype(float) - 1)
        reference = pilot.mean()
        energy = np.mean(abs(pilot) ** 2)
        # Estimate carrier phase from the training symbols and require coherent energy.
        if energy < 1e-5 or abs(reference) ** 2 < 0.55 * energy:
            return None
        return (symbols[len(PILOT):] * reference.conj()).real >= 0


@dataclass(slots=True)
class BitStats:
    bits: int = 0
    errors: int = 0
    unsynchronized_frames: int = 0

    def observe(self, recovered):
        if recovered is None:
            self.unsynchronized_frames += 1
        else:
            self.bits += len(PAYLOAD)
            self.errors += int(np.count_nonzero(recovered != PAYLOAD))

    @property
    def ber(self):
        return self.errors / self.bits if self.bits else None
