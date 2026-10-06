"""Versioned UDP datagrams for normalized real sample blocks."""
from dataclasses import dataclass
from enum import IntEnum, IntFlag
import logging
import struct
import time

import numpy as np

from .config import BLOCK_SAMPLES, SAMPLE_RATE
from .dsp import SignalBlock

HEADER = struct.Struct("!2sBB16sIQIHffff")
MAX_PACKET = 1200
SAMPLE_SCALE = 4096
LOG = logging.getLogger(__name__)


class Kind(IntEnum):
    REGISTER = 1
    TX = 2
    RX = 3
    LEAVE = 4
    TX_STOP = 5
    STATUS = 6


class RadioStatus(IntFlag):
    IDLE = 0
    SCANNING = 1
    LOCKED = 2
    SQUELCH_OPEN = 4
    SCAN_PAUSED = 8


@dataclass(slots=True)
class Packet:
    kind: Kind
    radio: str
    sequence: int = 0
    timestamp_ns: int = 0
    block: SignalBlock | None = None
    center: float = 0.0
    signal_power: float = 0.0
    noise_power: float = 0.0
    interference_power: float = 0.0
    status_bits: int = 0

    def encode(self):
        radio = self.radio.encode("ascii")
        if not 1 <= len(radio) <= 16 or not radio.isalnum():
            raise ValueError("Radio ID must be 1 to 16 ASCII letters or digits")
        has_samples = self.kind in (Kind.TX, Kind.RX)
        if has_samples != (self.block is not None):
            raise ValueError("Sample payload does not match packet kind")
        payload = b""
        if has_samples:
            scaled = np.rint(self.block.samples * SAMPLE_SCALE)
            payload = np.clip(scaled, -32768, 32767).astype(">i2").tobytes()
        # STATUS uses the sample-count slot. Its payload is always empty.
        count = self.status_bits if self.kind == Kind.STATUS else len(payload) // 2
        return HEADER.pack(b"VR", 2, self.kind, radio, self.sequence & 0xffffffff,
                           self.timestamp_ns or time.time_ns(), SAMPLE_RATE, count,
                           self.center, self.signal_power, self.noise_power,
                           self.interference_power) + payload

    @classmethod
    def decode(cls, data):
        if not HEADER.size <= len(data) <= MAX_PACKET:
            raise ValueError("Invalid packet size")
        magic, version, raw_kind, raw_radio, seq, stamp, rate, count, center, signal, noise, interference = HEADER.unpack_from(data)
        kind = Kind(raw_kind)
        radio = raw_radio.rstrip(b"\0").decode("ascii")
        status_bits = count if kind == Kind.STATUS else 0
        if kind == Kind.STATUS:
            count = 0
        expected = BLOCK_SAMPLES if kind in (Kind.TX, Kind.RX) else 0
        if (magic, version, rate, count) != (b"VR", 2, SAMPLE_RATE, expected):
            raise ValueError("Invalid packet header")
        if not radio.isalnum() or len(data) != HEADER.size + count * 2:
            raise ValueError("Invalid packet body")
        block = None
        if count:
            block = SignalBlock(np.frombuffer(data, dtype=">i2", offset=HEADER.size) / SAMPLE_SCALE)
        if not np.isfinite([center, signal, noise, interference]).all():
            raise ValueError("Invalid measurement metadata")
        return cls(kind, radio, seq, stamp, block, center, signal, noise, interference, status_bits)


@dataclass(slots=True)
class Sequence:
    latest: int | None = None
    missing: int = 0
    reordered: int = 0

    def accept(self, sequence):
        if self.latest is not None:
            advance = (sequence - self.latest) & 0xffffffff
            if not 0 < advance < 0x80000000:
                self.reordered += 1
                return False
            if advance > 1:
                self.missing += advance - 1
                LOG.debug("UDP gap: %d sample packets", advance - 1)
        self.latest = sequence
        return True
