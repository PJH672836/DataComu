import numpy as np

from radio_sim.config import CHANNELS, SAMPLE_RATE
from radio_sim.medium import Medium, ToneSource
from radio_sim.network import ChannelServer, RadioLink
from radio_sim.ptt import LiveRadio
from radio_sim.receiver import Receiver


class Capture:
    def __init__(self):
        self.blocks = []

    def write(self, block):
        self.blocks.append(block)

    def close(self):
        pass

    def tone_fraction(self, frequency):
        audio = np.concatenate(self.blocks[-50:])
        bins = np.fft.rfftfreq(len(audio), 1 / SAMPLE_RATE)
        energy = abs(np.fft.rfft(audio * np.hanning(len(audio)))) ** 2
        return energy[abs(bins - frequency) < 10].sum() / energy.sum()


def test_three_radios_overlap_and_recover():
    server = ChannelServer("127.0.0.1", 0, Medium(seed=8))
    capture = Capture()
    a = LiveRadio(RadioLink("A", *server.address), Receiver(CHANNELS[1]))
    b = LiveRadio(RadioLink("B", *server.address), Receiver(), capture)
    c = LiveRadio(RadioLink("C", *server.address), Receiver(CHANNELS[2]))
    now = 0.0

    def step(count):
        nonlocal now
        for _ in range(count):
            now += 0.01
            a.tick(now)
            c.tick(now)
            server.tick(now)
            b.tick(now)

    try:
        step(5)
        b.receiver.scan()
        c.receiver.scan()
        a.press(ToneSource(700))
        step(95)
        assert all(r.receiver.locked and r.receiver.center == CHANNELS[1] for r in (b, c))
        clean_fraction = capture.tone_fraction(700)
        clean_sinr = b.link.metrics.sinr
        assert clean_fraction > 0.95 and clean_sinr > 30
        c.press(ToneSource(1130))
        step(85)
        assert b.link.metrics.overlapping
        assert b.link.metrics.sinr < 3
        assert capture.tone_fraction(700) < clean_fraction - 0.2
        a.release()
        a.receiver.tune(CHANNELS[0])
        b.receiver.tune(CHANNELS[0])
        a.press(ToneSource(700))
        step(85)
        assert b.receiver.locked and not b.link.metrics.overlapping
        assert b.link.metrics.sinr > 30
        assert capture.tone_fraction(700) > 0.95
    finally:
        for radio in (a, b, c):
            radio.close()
        server.close()
