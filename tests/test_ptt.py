import numpy as np

from radio_sim.audio import WavSource
from radio_sim.config import CHANNELS
from radio_sim.dsp import power
from radio_sim.live_audio import PlaybackBuffer
from radio_sim.network import ChannelServer, RadioLink
from radio_sim.ptt import LiveRadio
from radio_sim.receiver import Receiver

from test_audio import make_voice


def test_playback_rebuffers_after_underflow():
    buffer = PlaybackBuffer(prefill=2, capacity=3)
    assert buffer.read() is None
    buffer.write(1)
    assert buffer.read() is None
    buffer.write(2)
    assert [buffer.read(), buffer.read(), buffer.read()] == [1, 2, None]
    buffer.write(3)
    assert buffer.read() is None
    for sample in [4, 5, 6]:
        buffer.write(sample)
    assert buffer.read() == 4


def test_wav_ptt_release_and_restart(tmp_path):
    path = tmp_path / "voice.wav"
    make_voice(path)
    server = ChannelServer("127.0.0.1", 0)
    tx = LiveRadio(RadioLink("A", *server.address), Receiver(CHANNELS[1]))
    rx = LiveRadio(RadioLink("B", *server.address), Receiver(CHANNELS[1]))

    def step(count):
        nonlocal now
        for _ in range(count):
            now += 0.01
            tx.tick(now)
            server.tick(now)
            rx.tick(now)

    now = 0.0
    try:
        step(5)
        for _ in range(2):
            tx.press(WavSource(path))
            step(25)
            assert rx.receiver.locked
            assert server.latest_spectrum[0][np.argmax(server.latest_spectrum[1])] == CHANNELS[1]
            tx.release()
            step(12)
            assert not rx.receiver.locked
            assert power(server.latest_spectrum[1]) < 1e-10
    finally:
        tx.close()
        rx.close()
        server.close()
