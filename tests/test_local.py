import numpy as np

from radio_sim.config import CHANNELS
from radio_sim.local import LocalWorld, smoke


def test_phase_two_smoke():
    smoke()


def test_noise_alone_does_not_lock():
    world = LocalWorld()
    world.transmitting = False
    world.receiver.scan()
    for _ in range(400):
        world.step()
        assert world.receiver.scanning and not world.receiver.locked


def test_squelch_release_uses_consecutive_blocks():
    world = LocalWorld()
    world.receiver.tune(CHANNELS[1])
    for _ in range(5):
        world.step()
    assert world.receiver.locked
    world.transmitting = False
    for _ in range(7):
        world.step()
        assert world.receiver.locked
    world.step()
    assert not world.receiver.locked
    assert np.all(world.receiver.process(world.medium.mix([])) == 0)
