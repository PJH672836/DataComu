"""UDP transport for the shared medium and identical radio clients."""
from collections import deque
from dataclasses import dataclass, field
import logging
import socket
import time

from .config import BAND_HALF_WIDTH, BLOCK_SECONDS, CHANNELS, SAMPLE_RATE
from .dsp import spectrum
from .environment import BandMetrics, measure
from .medium import Medium
from .wire import Kind, Packet, RadioStatus, Sequence

LOG = logging.getLogger(__name__)
PEER_TIMEOUT = 2.0
HEARTBEAT = 0.4
QUEUE_BLOCKS = 6


def datagrams(sock):
    # Bound each drain so a burst cannot starve the simulation clock.
    for _ in range(256):
        try:
            data, address = sock.recvfrom(65_535)
        except (BlockingIOError, ConnectionResetError):
            return
        try:
            packet = Packet.decode(data)
        except ValueError:
            LOG.debug("Discarded invalid datagram from %s", address)
            continue
        yield packet, address


@dataclass
class Peer:
    address: tuple
    last_seen: float
    queue: deque = field(default_factory=lambda: deque(maxlen=QUEUE_BLOCKS))
    tx: Sequence = field(default_factory=Sequence)
    rx_sequence: int = 0
    active: bool = False
    center: float = CHANNELS[0]
    peak: float = 0.0
    metrics: BandMetrics | None = None
    overlap: bool = False
    status: RadioStatus | None = None
    status_center: float | None = None
    status_time: float = float("-inf")
    status_sequence: Sequence = field(default_factory=Sequence)

    def receiver_status(self, now):
        if now - self.status_time <= PEER_TIMEOUT:
            return self.status
        return None


class ChannelServer:
    def __init__(self, host, port, medium=None):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.socket.bind((host, port))
            self.socket.setblocking(False)
        except OSError:
            self.socket.close()
            raise
        self.medium = Medium() if medium is None else medium
        self.peers = {}
        self.distances = {}
        self.default_distance = 1.0
        self.latest_spectrum = None
        self.observe_receiver = None
        self.observed = None

    @property
    def address(self):
        return self.socket.getsockname()

    def close(self):
        self.socket.close()

    def poll(self, now):
        for packet, address in datagrams(self.socket):
            peer = self.peers.get(packet.radio)
            if packet.kind == Kind.REGISTER and peer is None:
                peer = self.peers[packet.radio] = Peer(address, now)
                LOG.info("Registered %s from %s", packet.radio, address)
            if peer is None or address != peer.address:
                continue
            peer.last_seen = now
            if packet.kind == Kind.LEAVE:
                del self.peers[packet.radio]
            elif packet.kind == Kind.REGISTER:
                if BAND_HALF_WIDTH < packet.center < SAMPLE_RATE / 2 - BAND_HALF_WIDTH:
                    peer.center = packet.center
            elif packet.kind == Kind.STATUS:
                if (BAND_HALF_WIDTH < packet.center < SAMPLE_RATE / 2 - BAND_HALF_WIDTH
                        and packet.status_bits in (0, 1, 2, 6, RadioStatus.SCAN_PAUSED)
                        and peer.status_sequence.accept(packet.sequence)):
                    previous = peer.status
                    peer.status_center = packet.center
                    peer.status = RadioStatus(packet.status_bits)
                    peer.status_time = now
                    if peer.status != previous:
                        LOG.info("%s receiver: %s at %.0f Hz", packet.radio,
                                 peer.status.name, peer.status_center)
            elif packet.kind == Kind.TX_STOP:
                peer.queue.clear()
            elif packet.kind == Kind.TX and peer.tx.accept(packet.sequence):
                peer.queue.append(packet.block)

    def tick(self, now):
        self.poll(now)
        for radio, peer in list(self.peers.items()):
            if now - peer.last_seen > PEER_TIMEOUT:
                del self.peers[radio]
                LOG.info("Radio %s expired", radio)
        active = {}
        for radio, peer in self.peers.items():
            sending = bool(peer.queue)
            if sending != peer.active:
                LOG.info("Radio %s TX %s", radio, "started" if sending else "stopped")
                peer.active = sending
            if sending:
                active[radio] = peer.queue.popleft()
                frequencies, energy = spectrum(active[radio])
                peer.peak = frequencies[energy.argmax()]
        self.latest_spectrum = spectrum(self.medium.mix((block, 1.0) for block in active.values()))
        for radio, peer in self.peers.items():
            links = [(block, self.distances.get((tx, radio), self.default_distance))
                     for tx, block in active.items() if tx != radio]
            composite, components, noise = self.medium.render(links)
            peer.metrics = metrics = measure(peer.center, components, noise)
            if radio == self.observe_receiver:
                self.observed = (radio, composite, metrics)
            if metrics.overlapping != peer.overlap:
                peer.overlap = metrics.overlapping
                LOG.info("%s: same-band interference %s", radio,
                         "detected" if peer.overlap else "cleared")
            packet = Packet(Kind.RX, radio, peer.rx_sequence, block=composite,
                            center=metrics.center, signal_power=metrics.signal,
                            noise_power=metrics.noise, interference_power=metrics.interference)
            try:
                self.socket.sendto(packet.encode(), peer.address)
            except (BlockingIOError, ConnectionResetError):
                LOG.debug("Could not send sample block to %s", radio)
            peer.rx_sequence += 1


class RadioLink:
    def __init__(self, radio, host, port):
        Packet(Kind.REGISTER, radio).encode()
        self.radio = radio
        self.server = (socket.gethostbyname(host), port)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.setblocking(False)
        self.tx_sequence = 0
        self.rx = Sequence()
        self.last_received = None
        self.next_registration = 0.0
        self.center = None
        self.metrics = None
        self.status_sequence = 0
        self.reported_status = None
        self.next_status = 0.0

    def send(self, kind, sequence=0, block=None, center=0.0, status_bits=0):
        try:
            packet = Packet(kind, self.radio, sequence, block=block, center=center, status_bits=status_bits)
            self.socket.sendto(packet.encode(), self.server)
        except (BlockingIOError, ConnectionResetError):
            LOG.debug("Could not send %s", kind.name)

    def transmit(self, block):
        self.send(Kind.TX, self.tx_sequence, block)
        self.tx_sequence += 1

    def report_receiver(self, now, receiver, transmitting=False):
        state = RadioStatus.IDLE
        if not transmitting:
            if receiver.scanning:
                state = RadioStatus.SCAN_PAUSED if receiver.scan_paused else RadioStatus.SCANNING
            elif receiver.locked:
                state = RadioStatus.LOCKED | RadioStatus.SQUELCH_OPEN
        current = (receiver.center, state)
        if current != self.reported_status or now >= self.next_status:
            self.send(Kind.STATUS, self.status_sequence, center=receiver.center, status_bits=int(state))
            self.status_sequence += 1
            self.reported_status = current
            self.next_status = now + HEARTBEAT

    def receive(self, now, center=CHANNELS[0]):
        if now >= self.next_registration or center != self.center:
            self.send(Kind.REGISTER, center=center)
            self.center = center
            self.next_registration = now + HEARTBEAT
        if self.last_received is not None and now - self.last_received > PEER_TIMEOUT:
            self.rx.latest = None
        for packet, address in datagrams(self.socket):
            if (address == self.server and packet.radio == self.radio and packet.kind == Kind.RX
                    and self.rx.accept(packet.sequence)):
                self.last_received = now
                self.metrics = BandMetrics(packet.center, packet.signal_power, packet.noise_power,
                                           packet.interference_power)
                yield packet.block

    def close(self):
        try:
            self.send(Kind.LEAVE)
        finally:
            self.socket.close()


def ticks(duration=None):
    start = deadline = time.monotonic()
    while duration is None or deadline - start < duration:
        now = time.monotonic()
        if deadline > now:
            time.sleep(deadline - now)
        now = time.monotonic()
        yield now
        # Skip missed real-time slots instead of sending a catch-up burst.
        deadline = max(deadline + BLOCK_SECONDS, now)
