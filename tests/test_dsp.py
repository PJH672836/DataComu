import numpy as np
import pytest

from radio_sim.config import BLOCK_SAMPLES, CHANNELS, FM_DEVIATION, SAMPLE_RATE
from radio_sim.dsp import FMDemodulator, FMModulator, awgn, bandpass, db_ratio, path_gain, power


def tone(frequency, count):
    return np.sin(2 * np.pi * frequency * np.arange(count) / SAMPLE_RATE)


@pytest.mark.parametrize("center", CHANNELS)
def test_continuous_fm_round_trip(center):
    audio = 0.6 * tone(717, BLOCK_SAMPLES * 60)
    blocks = np.split(audio, 60)
    tx = FMModulator(center)
    rx = FMDemodulator(center)
    rf = [tx.process(block) for block in blocks]
    expected = np.cos(np.cumsum(center + FM_DEVIATION * audio) * (2 * np.pi / SAMPLE_RATE))
    np.testing.assert_allclose(np.concatenate([b.samples for b in rf]), expected, atol=1e-8)
    recovered = np.concatenate([rx.process(block) for block in rf])[BLOCK_SAMPLES * 10:]
    bins = np.fft.rfftfreq(len(recovered), 1 / SAMPLE_RATE)
    assert bins[np.argmax(abs(np.fft.rfft(recovered)))] == pytest.approx(717, abs=2)
    assert power(recovered) == pytest.approx(power(audio), rel=0.1)


def test_bandpass_rejects_other_carrier():
    count = BLOCK_SAMPLES * 20
    assert power(bandpass(10_000).process(tone(4_000, count))[480:]) < 1e-5
    assert power(bandpass(10_000).process(tone(10_000, count))[480:]) > 0.49


def test_noise_and_path_loss():
    noise = awgn(np.random.default_rng(42), 0.01, 48_000)
    assert db_ratio(1, power(noise)) == pytest.approx(20, abs=0.1)
    assert path_gain(10) == pytest.approx(0.1)
