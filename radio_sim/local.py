"""Deterministic Phase 2 demonstration shared by the CLI and dashboard."""
from .config import CHANNELS
from .dsp import spectrum
from .medium import Medium, SyntheticTransmitter
from .receiver import Receiver


class LocalWorld:
    def __init__(self):
        self.medium = Medium(seed=42)
        self.transmitter = SyntheticTransmitter(CHANNELS[1])
        self.receiver = Receiver()
        self.transmitting = True

    def step(self):
        links = [(self.transmitter.emit(), 1.0)] if self.transmitting else []
        composite = self.medium.mix(links)
        measured = spectrum(composite)
        self.receiver.process(composite, measured)
        return measured


def smoke():
    world = LocalWorld()
    for _ in range(20):
        frequencies, energy = world.step()
    peak = frequencies[energy.argmax()]
    assert peak == CHANNELS[1] and not world.receiver.locked
    world.receiver.scan()
    visited = set()
    for _ in range(30):
        visited.add(world.receiver.center)
        world.step()
    assert visited == set(CHANNELS[:2])
    assert world.receiver.locked and world.receiver.center == peak
    world.transmitting = False
    for _ in range(20):
        frequencies, energy = world.step()
    assert not world.receiver.locked and energy.max() < 1e-5
    print(f"FFT peak {peak:.0f} Hz; CH1 stayed closed; scan locked CH2; TX stop closed squelch")
