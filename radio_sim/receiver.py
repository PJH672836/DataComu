"""Tuning and squelch driven exclusively by received waveform energy."""
import logging

import numpy as np

from .config import BAND_HALF_WIDTH, CHANNELS, SAMPLE_RATE
from .dsp import FMDemodulator, db_ratio, spectrum

LOG = logging.getLogger(__name__)
DWELL_BLOCKS = 8
DETECT_BLOCKS = 3
RELEASE_BLOCKS = 8


class Receiver:
    def __init__(self, center=CHANNELS[0], threshold_db=12):
        self.scanning = False
        self.locked = False
        self.threshold_db = threshold_db
        self.level_db = -200.0
        self.energy_above_floor_db = 0.0
        self.tune(center)

    def _lock(self, locked):
        if self.locked != locked:
            self.locked = locked
            LOG.info("RX %.2f kHz: %s", self.center / 1000,
                     "detected, locked, squelch open" if locked else "unlocked, squelch closed")

    def tune(self, center):
        if not BAND_HALF_WIDTH < center < SAMPLE_RATE / 2 - BAND_HALF_WIDTH:
            raise ValueError("Tuned band must be inside the simulated Nyquist interval")
        self.scanning = False
        self._lock(False)
        self.scan_paused = False
        self.signal_detected = False
        self.center = center
        self._good = self._bad = self._dwell = 0
        self.demod = FMDemodulator(center)

    def scan(self, dwell_blocks=DWELL_BLOCKS):
        self.tune(self.center if self.center in CHANNELS else CHANNELS[0])
        self.scanning = True
        self.scan_dwell = dwell_blocks
        LOG.info("Scan started at %d Hz", self.center)

    def pause_scan(self):
        if self.scanning:
            self.scan_paused = True
            self.signal_detected = False

    def resume_scan(self):
        if self.scanning:
            self.scan_paused = False
            self._good = 0
            self.signal_detected = False

    def stop_scan(self):
        if self.scanning:
            self.tune(self.center)

    def step_scan(self):
        if self.scanning:
            self._advance_scan(paused=True)

    def _advance_scan(self, paused=False):
        self.tune(CHANNELS[(CHANNELS.index(self.center) + 1) % len(CHANNELS)])
        self.scanning = True
        self.scan_paused = paused
        LOG.info("Scan tuned to %d Hz", self.center)

    def process(self, block, measured_spectrum=None):
        frequencies, bins = spectrum(block) if measured_spectrum is None else measured_spectrum
        inside = np.abs(frequencies - self.center) <= BAND_HALF_WIDTH
        band_power = float(bins[inside].sum())
        # Median suppresses occupied bins. Gaussian noise has exponential periodogram power.
        floor = np.median(bins[1:-1]) / np.log(2) * np.count_nonzero(inside)
        self.level_db = db_ratio(band_power)
        self.energy_above_floor_db = db_ratio(band_power, floor)
        if self.scan_paused:
            return np.zeros_like(block.samples)
        detected = self.level_db >= -65 and self.energy_above_floor_db >= self.threshold_db
        self.signal_detected = detected
        self._good = self._good + 1 if detected else 0
        self._bad = 0 if detected else self._bad + 1

        if self._good >= DETECT_BLOCKS and not self.locked:
            self.scanning = False
            self.demod = FMDemodulator(self.center)
            self._lock(True)
        if self._bad >= RELEASE_BLOCKS:
            self._lock(False)

        if self.scanning:
            self._dwell += 1
            if self._dwell >= self.scan_dwell:
                self._advance_scan()

        return self.demod.process(block) if self.locked else np.zeros_like(block.samples)
