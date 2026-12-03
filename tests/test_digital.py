import numpy as np
import pytest

from radio_sim.config import CHANNELS
from radio_sim.digital import Bpsk, BitStats, PAYLOAD
from radio_sim.medium import Medium


@pytest.mark.parametrize("center", CHANNELS)
def test_known_bits_round_trip(center):
    modem = Bpsk(center)
    np.testing.assert_array_equal(modem.decode(modem.frame), PAYLOAD)


def test_measured_ber_rises_as_noise_increases():
    modem = Bpsk(CHANNELS[1])
    clean, noisy = BitStats(), BitStats()
    quiet_medium = Medium(1e-5, seed=7)
    loud_medium = Medium(2.0, seed=7)
    for _ in range(500):
        clean.observe(modem.decode(quiet_medium.mix([(modem.frame, 1)])))
        noisy.observe(modem.decode(loud_medium.mix([(modem.frame, 1)])))
    assert clean.ber == 0 and clean.unsynchronized_frames == 0
    assert noisy.bits > 500 and noisy.ber > 0.05
    assert noisy.unsynchronized_frames > 0
