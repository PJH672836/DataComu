"""Live radio lifecycle shared by the GUI and deterministic PTT tests."""
import logging

from .audio import VoiceFilter
from .dsp import FMModulator, spectrum
from .network import PEER_TIMEOUT
from .wire import Kind

LOG = logging.getLogger(__name__)


class LiveRadio:
    def __init__(self, link, receiver, sink=None):
        self.link = link
        self.receiver = receiver
        self.sink = sink
        self.source = None
        self.latest_spectrum = None
        self.latest_waveform = None
        self.observing = False
        self.observation = {}

    def press(self, source):
        self.source = source
        self.voice = VoiceFilter()
        self.modulator = FMModulator(self.receiver.center)
        LOG.info("%s PTT pressed at %.0f Hz", self.link.radio, self.receiver.center)

    def release(self):
        if self.source is not None:
            source, self.source = self.source, None
            try:
                self.link.send(Kind.TX_STOP)
            finally:
                if hasattr(source, "close"):
                    source.close()
            LOG.info("%s PTT released", self.link.radio)

    def tick(self, now):
        for block in self.link.receive(now, self.receiver.center):
            self.latest_waveform = block.samples
            self.latest_spectrum = spectrum(block)
            audio = self.receiver.process(block, self.latest_spectrum)
            if self.observing:
                self.observation = {"rx_rf": block.samples.copy(), "recovered": audio.copy()}
            if self.sink is not None and self.source is None:
                self.sink.write(audio)
        if self.link.last_received is not None and now - self.link.last_received <= PEER_TIMEOUT:
            if self.source is not None:
                samples = self.source.read()
                if samples is None:
                    self.release()
                else:
                    filtered = self.voice.process(samples)
                    rf = self.modulator.process(filtered)
                    if self.observing:
                        self.observation.update(input=samples.copy(), filtered=filtered.copy(), tx_rf=rf.samples.copy())
                    self.link.transmit(rf)
        elif self.receiver.locked:
            self.receiver.tune(self.receiver.center)

        self.link.report_receiver(now, self.receiver, transmitting=self.source is not None)

    def close(self):
        try:
            self.release()
        finally:
            try:
                self.link.close()
            finally:
                if self.sink is not None:
                    self.sink.close()
