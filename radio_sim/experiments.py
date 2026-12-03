"""Bounded observations and real localhost FM/BPSK education sessions."""
from collections import deque
from datetime import datetime, timezone
import csv
import json
from pathlib import Path
import time

from .config import CHANNELS
from .digital import Bpsk, BitStats, PAYLOAD
from .dsp import db_ratio
from .medium import ToneSource
from .network import ChannelServer, RadioLink
from .ptt import LiveRadio
from .receiver import Receiver
from .wire import Kind


class ExperimentRecords:
    """Only measured rows, a maximum of ten minutes at 5 Hz."""
    def __init__(self):
        self.rows = deque(maxlen=3000)
        self.started = time.monotonic()

    def add(self, topic, server, tx, rx):
        peer = server.peers.get(rx)
        if peer is None or peer.active or peer.metrics is None:
            return None
        m = peer.metrics
        status = peer.receiver_status(time.monotonic())
        if status is None or peer.status_center != m.center or m.signal <= 1e-10:
            return None
        row = dict(experiment=topic, timestamp=datetime.now(timezone.utc).isoformat(),
                   elapsed_s=time.monotonic()-self.started, transmitter=tx, receiver=rx,
                   frequency_hz=m.center, distance=server.distances.get((tx, rx), server.default_distance),
                   noise_setting_db=db_ratio(server.medium.noise_power),
                   signal_power=m.signal, noise_power=m.noise, interference_power=m.interference,
                   snr_db=m.snr, sinr_db=m.sinr,
                   desired_policy='strongest_in_band', measurement='receiver_band_4kHz',
                   active_transmitters=','.join(k for k,p in server.peers.items() if p.active and k != rx))
        self.rows.append(row)
        return row

    def save(self, path):
        path = Path(path)
        rows = list(self.rows)
        if path.suffix.lower() == '.csv':
            with path.open('w',encoding='utf-8-sig',newline='') as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ['experiment'])
                writer.writeheader()
                writer.writerows(rows)
        else:
            path.write_text(json.dumps({'schema':1,'rows':rows},ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')


class LabSession:
    """Independent loopback UDP session, using the production medium and modems.

    These are lab endpoints, not remote controls for connected user radios.
    Every stage is captured once in the actual LiveRadio path.
    """
    def __init__(self, mode, noise_db=-50, center=CHANNELS[1]):
        self.mode = mode
        self.server = ChannelServer('127.0.0.1', 0)
        self.server.medium.noise_power = 10 ** (noise_db/10)
        self.tx = self.rx = None
        self.stats = BitStats()
        self.last_bits = None
        self.blocks = 0
        self.started = time.monotonic()
        self.finished = None
        try:
            self.tx = RadioLink('LABTX', *self.server.address)
            self.rx = RadioLink('LABRX', *self.server.address)
            self.modem = Bpsk(center) if mode == 'BPSK' else None
            self.center = center
            if mode == 'FM':
                self.sender = LiveRadio(self.tx, Receiver(center))
                self.listener = LiveRadio(self.rx, Receiver(center))
                self.sender.observing = self.listener.observing = True
                self.sender.press(ToneSource(700))
        except Exception:
            self.close()
            raise

    def tick(self, now):
        if self.finished is not None:
            return
        if self.mode == 'FM':
            self.sender.tick(now)
            self.server.tick(now)
            self.listener.tick(now)
        else:
            # Registration and sample transport are genuine UDP, including quantization.
            list(self.tx.receive(now, self.center))
            self.tx.transmit(self.modem.frame)
            self.server.tick(now)
            for block in self.rx.receive(now, self.center):
                self.last_bits = self.modem.decode(block)
                self.stats.observe(self.last_bits)
                self.blocks += 1

    def result(self):
        return dict(mode=self.mode, timestamp=datetime.now(timezone.utc).isoformat(),
                    duration_s=(self.finished or time.monotonic())-self.started,
                    noise_setting_db=db_ratio(self.server.medium.noise_power),
                    frequency_hz=self.center, compared_bits=self.stats.bits,
                    error_bits=self.stats.errors, ber=self.stats.ber,
                    unsynchronized_frames=self.stats.unsynchronized_frames,
                    udp_missing=self.rx.rx.missing, udp_reordered=self.rx.rx.reordered,
                    payload=PAYLOAD.astype(int).tolist(),
                    recovered=self.last_bits.astype(int).tolist() if self.last_bits is not None else None,
                    denominator='synchronized_payload_bits_only', transport='localhost UDP')

    def close(self):
        if self.finished is not None:
            return
        self.finished = time.monotonic()
        try:
            if hasattr(self, 'sender'):
                self.sender.close()
            elif self.tx is not None:
                self.tx.close()
        finally:
            try:
                if hasattr(self,'listener'):
                    self.listener.close()
                elif self.rx is not None:
                    self.rx.close()
            finally:
                self.server.close()
