import numpy as np
import pytest

from radio_sim.config import CHANNELS
from radio_sim.dsp import power
from radio_sim.environment import measure
from radio_sim.medium import Medium, SyntheticTransmitter
from radio_sim.receiver import Receiver


def test_distance_attenuates_signal_without_changing_noise():
    tx = SyntheticTransmitter(CHANNELS[1]).emit()
    near = Medium(seed=11)
    far = Medium(seed=11)
    _, near_components, near_noise = near.render([(tx, 1)])
    _, far_components, far_noise = far.render([(tx, 10)])
    np.testing.assert_array_equal(near_noise, far_noise)
    near_metrics = measure(CHANNELS[1], near_components, near_noise)
    far_metrics = measure(CHANNELS[1], far_components, far_noise)
    assert near_metrics.signal / far_metrics.signal == pytest.approx(100)
    assert near_metrics.snr - far_metrics.snr == pytest.approx(20)


def test_awgn_changes_demodulated_audio_and_reduces_snr():
    frequency = CHANNELS[1]
    tx = SyntheticTransmitter(frequency)
    quiet = Medium(1e-5, seed=27)
    noisy = Medium(0.06, seed=27)
    rx_quiet, rx_noisy = Receiver(frequency), Receiver(frequency)
    for _ in range(15):
        emitted = tx.emit()
        clean, signal, noise = quiet.render([(emitted, 1)])
        dirty, noisy_signal, louder_noise = noisy.render([(emitted, 1)])
        good = rx_quiet.process(clean)
        degraded = rx_noisy.process(dirty)
    assert rx_quiet.locked and rx_noisy.locked
    assert measure(frequency, signal, noise).snr > measure(frequency, noisy_signal, louder_noise).snr
    assert power(good - degraded) > 0.003
