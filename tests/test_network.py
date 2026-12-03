import subprocess
import sys

import numpy as np
import pytest

from radio_sim.dsp import SignalBlock
from radio_sim.wire import Kind, MAX_PACKET, Packet, Sequence


def test_wire_round_trip():
    original = SignalBlock(np.linspace(-2, 2, 480))
    data = Packet(Kind.TX, "RadioA", 32, 123, original).encode()
    assert len(data) < MAX_PACKET
    decoded = Packet.decode(data)
    assert (decoded.radio, decoded.sequence, decoded.timestamp_ns) == ("RadioA", 32, 123)
    np.testing.assert_allclose(decoded.block.samples, original.samples, atol=1 / 8192)
    with pytest.raises(ValueError):
        Packet.decode(data[:-1])


def test_sequence_gap_reorder_and_wrap():
    stats = Sequence()
    assert stats.accept(0xffffffff)
    assert stats.accept(1)
    assert not stats.accept(0)
    assert not stats.accept(1)
    assert (stats.missing, stats.reordered) == (1, 2)


def launch(module, *arguments):
    return subprocess.Popen([sys.executable, "-m", f"radio_sim.{module}", *arguments],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def test_localhost_three_processes():
    processes = []
    try:
        server = launch("server", "--udp", "--port", "0", "--seconds", "12")
        processes.append(server)
        line = server.stdout.readline()
        assert line.startswith("UDP listening on 127.0.0.1:"), line
        port = line.strip().rsplit(":", 1)[1]
        tx = launch("client", "--id", "A", "--port", port, "--frequency", "10000",
                    "--tone", "700", "--seconds", "4")
        processes.append(tx)
        rx = launch("client", "--id", "B", "--port", port, "--scan", "--seconds", "2")
        processes.append(rx)
        output, log = rx.communicate(timeout=10)
        assert rx.returncode == 0, log
        assert "B tuned 10000 Hz, locked=True" in output, log
        assert "Scan tuned to 10000 Hz" in log
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
            process.communicate(timeout=10)


def test_wav_voice_scan_and_mistune(tmp_path):
    from test_audio import make_voice
    from radio_sim.audio import WavSource
    from radio_sim.config import SAMPLE_RATE

    source = tmp_path / "speech-like.wav"
    scanned = tmp_path / "scanned.wav"
    mistuned = tmp_path / "mistuned.wav"
    make_voice(source)
    processes = []
    try:
        # Receiver budgets include cold SciPy imports in two later processes.
        # Preserve checks for both genuine lock and release after WAV EOF.
        server = launch("server", "--udp", "--port", "0", "--seconds", "45")
        processes.append(server)
        port = server.stdout.readline().strip().rsplit(":", 1)[1]
        rx = launch("client", "--id", "B", "--port", port, "--scan", "--record",
                    str(scanned), "--seconds", "18")
        processes.append(rx)
        wrong = launch("client", "--id", "D", "--port", port, "--record",
                       str(mistuned), "--seconds", "18")
        processes.append(wrong)
        assert rx.stdout.readline().startswith("B receiving")
        assert wrong.stdout.readline().startswith("D receiving")
        tx = launch("client", "--id", "A", "--port", port, "--frequency", "10000",
                    "--wav", str(source), "--seconds", "4")
        processes.append(tx)
        _, tx_log = tx.communicate(timeout=20)
        assert tx.returncode == 0, tx_log
        assert rx.poll() is None, "Receiver test budget ended before the WAV transmitter"
        _, log = rx.communicate(timeout=25)
        assert rx.returncode == 0, log
        assert "RX 10.00 kHz: detected, locked" in log
        assert "squelch closed" in log
        _, log = wrong.communicate(timeout=5)
        assert wrong.returncode == 0, log
        assert "detected, locked" not in log
        assert np.max(np.abs(WavSource(mistuned).samples)) == 0
        pcm = WavSource(scanned).samples
        fft = abs(np.fft.rfft(pcm)) ** 2
        frequency = np.fft.rfftfreq(len(pcm), 1 / SAMPLE_RATE)
        wanted = np.zeros_like(frequency, dtype=bool)
        for formant in (241, 733, 1141):
            wanted |= abs(frequency - formant) < 20
        assert fft[wanted].sum() / fft.sum() > 0.72
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
            process.communicate(timeout=10)


def test_digital_ber_over_udp():
    processes = []
    try:
        server = launch("server", "--udp", "--port", "0", "--seconds", "14")
        processes.append(server)
        port = server.stdout.readline().strip().rsplit(":", 1)[1]
        tx = launch("client", "--id", "A", "--port", port, "--frequency", "10000",
                    "--digital-test", "send", "--seconds", "6")
        processes.append(tx)
        rx = launch("client", "--id", "B", "--port", port, "--frequency", "10000",
                    "--digital-test", "receive", "--seconds", "2")
        processes.append(rx)
        output, log = rx.communicate(timeout=12)
        assert rx.returncode == 0, log
        assert "BER 0.000% (0/" in output, output
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
            process.communicate(timeout=10)
