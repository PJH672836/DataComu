import numpy as np

from radio_sim.audio import WavSink, WavSource
from radio_sim.config import BLOCK_SAMPLES, SAMPLE_RATE


def speech_like():
    time = np.arange(3 * SAMPLE_RATE) / SAMPLE_RATE
    envelope = np.sin(2 * np.pi * 3 * time) ** 2
    return envelope * (0.42 * np.sin(2 * np.pi * 241 * time)
                       + 0.21 * np.sin(2 * np.pi * 733 * time)
                       + 0.11 * np.sin(2 * np.pi * 1141 * time))


def make_voice(path):
    sink = WavSink(path)
    try:
        sink.write(speech_like())
    finally:
        sink.close()


def test_wav_round_trip_with_partial_block(tmp_path):
    path = tmp_path / "source.wav"
    sink = WavSink(path)
    sink.write(np.r_[np.full(BLOCK_SAMPLES, 0.25), -0.25])
    sink.close()
    source = WavSource(path)
    np.testing.assert_allclose(source.read(), 0.8)
    np.testing.assert_allclose(source.read(), np.r_[-0.8, np.zeros(BLOCK_SAMPLES - 1)])
    assert source.read() is None
