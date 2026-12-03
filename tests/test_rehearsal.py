"""Presentation rehearsal through four independent desktop processes."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
from threading import Thread
import time

import numpy as np

from radio_sim.audio import WavSink
from radio_sim.config import CHANNELS, SAMPLE_RATE


class PanelProcess:
    def __init__(self, role, *args):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(Path.cwd()))
        self.process = subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("panel_process.py")), role, "--address", os.environ.get("RADIO_SIM_REHEARSAL_IP", "localhost"), *map(str, args)],
            env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True,
        )
        self.role = role
        self.responses = Queue()
        self.errors = []
        self.readers = (Thread(target=self._read), Thread(target=self._read_errors))
        for reader in self.readers:
            reader.start()

    def _read(self):
        for line in self.process.stdout:
            self.responses.put(json.loads(line))
        self.responses.put(None)

    def _read_errors(self):
        for line in self.process.stderr:
            self.errors.append(line)

    def receive(self, timeout=12):
        try:
            value = self.responses.get(timeout=timeout)
        except Empty:
            raise AssertionError(
                f"{self.role}: no response within {timeout}s; exit={self.process.poll()}. "
                f"Logs: {''.join(self.errors)}"
            ) from None
        assert value is not None, "".join(self.errors)
        return value

    def request(self, *command):
        self.process.stdin.write(json.dumps(command) + "\n")
        self.process.stdin.flush()
        return self.receive()

    def finish(self):
        self.process.stdin.write('["quit"]\n')
        self.process.stdin.flush()
        code = self.process.wait(timeout=12)
        for reader in self.readers:
            reader.join()
        assert code == 0, "".join(self.errors)
        assert not any("Traceback" in line for line in self.errors), "".join(self.errors)

    def close(self):
        if self.process.poll() is None:
            try:
                self.process.stdin.write('["quit"]\n')
                self.process.stdin.flush()
                self.process.wait(timeout=4)
            except (OSError, subprocess.TimeoutExpired):
                self.process.terminate()
                self.process.wait(timeout=5)
        for reader in self.readers:
            reader.join()
        for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
            stream.close()


def wait_for(panel, condition):
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        state = panel.request("snapshot")
        if condition(state):
            return state
        time.sleep(0.04)
    raise AssertionError(f"Expected panel state not reached: {state}")


def write_tone(path, frequency):
    sink = WavSink(path)
    try:
        time = np.arange(70 * SAMPLE_RATE) / SAMPLE_RATE
        sink.write(0.6 * np.sin(2 * np.pi * frequency * time))
    finally:
        sink.close()


def test_four_gui_processes_rehearse_ch3_recovery(tmp_path):
    ch1, ch2, ch3 = CHANNELS
    a_wav, c_wav = tmp_path / "A.wav", tmp_path / "C.wav"
    write_tone(a_wav, 700)
    write_tone(c_wav, 1130)
    with ExitStack() as stack:
        def launch(role, *args):
            started = time.monotonic()
            panel = PanelProcess(role, *args)
            stack.callback(panel.close)
            # Cold Windows imports have a separate budget from interactive responses.
            ready = panel.receive(timeout=45)
            print(f"{role} GUI ready in {time.monotonic() - started:.2f}s")
            return panel, ready

        server, port = launch("server")
        a, _ = launch("A", "--port", port, "--frequency", ch2, "--wav", a_wav)
        b, _ = launch("B", "--port", port, "--frequency", ch1)
        for radio in (a, b):
            wait_for(radio, lambda state: state["lamps"]["NETWORK"])
        a.request("press")
        wait_for(server, lambda state: state["peak"] == ch2)
        wrong = b.request("snapshot")
        assert wrong["center"] == ch1 and not wrong["lamps"]["LOCKED"] and wrong["pcm_rms"] == 0
        b.request("click", "채널 검색")
        b.request("click", "일시정지")
        time.sleep(0.7)
        paused = b.request("snapshot")
        assert paused["scan_paused"] and paused["center"] == ch1 and not paused["lamps"]["LOCKED"]
        b.request("click", "검색 재개")
        clean = wait_for(b, lambda state: state["center"] == ch2 and state["tone"] > 0.83)
        assert clean["lamps"]["LOCKED"] and clean["sinr"] > 30 and clean["pcm_rms"] > 0.03
        print(f"B locked {clean['center']} Hz; SINR={clean['sinr']:.1f} dB; "
              f"tone fraction={clean['tone']:.3f}; PCM RMS={clean['pcm_rms']:.3f}")

        c, _ = launch("C", "--port", port, "--frequency", ch3, "--wav", c_wav)
        wait_for(c, lambda state: state["lamps"]["NETWORK"])
        c.request("click", "채널 검색")
        locked = wait_for(c, lambda state: state["center"] == ch2 and state["tone"] > 0.83)
        assert locked["lamps"]["LOCKED"]
        print(f"C locked {locked['center']} Hz; tone fraction={locked['tone']:.3f}")
        wait_for(server, lambda state: "B receiver: SCAN_PAUSED at 4000 Hz" in state["events"]
                 and any(row[0] == "B" and "LOCKED / OPEN" in row[1] for row in state["rows"]))
        c.request("press")
        wait_for(server, lambda state: "동일 대역 간섭 수신기: B" in state["summary"])
        mixed = wait_for(b, lambda state: state["lamps"]["INTERFERENCE"] and state["lamps"]["LOCKED"]
                         and state["tone"] < clean["tone"] - 0.12)
        assert mixed["sinr"] < 4 and mixed["pcm_rms"] > 0.03
        print(f"Interference: SINR={mixed['sinr']:.1f} dB; tone fraction={mixed['tone']:.3f}")

        server.request("click", "화면 일시정지")
        held = server.request("snapshot")
        assert held["display_paused"] and held["peak"] == ch2 and held["trace"]
        a.request("release")
        a.request("click", "다음 채널")
        b.request("click", "다음 채널")
        a.request("press")
        recovered = wait_for(b, lambda state: state["center"] == ch3 and state["metrics_center"] == ch3
                             and state["lamps"]["LOCKED"] and state["sinr"] > 30
                             and state["tone"] > clean["tone"] - 0.04)
        assert not recovered["lamps"]["INTERFERENCE"]
        still_held = wait_for(server, lambda state: "측정된 간섭 없음" in state["summary"]
                              and any(row[0] == "B" and row[2] == "16.000 kHz" for row in state["rows"]))
        assert still_held["trace"] == held["trace"]
        print(f"Recovered with plot frozen: {recovered['center']} Hz; "
              f"SINR={recovered['sinr']:.1f} dB; tone fraction={recovered['tone']:.3f}")
        c.request("release")
        server.request("click", "화면 재개")
        wait_for(server, lambda state: not state["display_paused"] and state["peak"] == ch3
                 and state["trace"] != held["trace"])

        server.request("click", "교육 실험실 열기")
        server.request("distance", "A", "B", 10)
        far = wait_for(b, lambda state: 0 < state["signal"] < recovered["signal"] * 0.025)
        assert 0.004 < far["signal"] / recovered["signal"] < 0.025
        assert 0.4 < far["noise"] / recovered["noise"] < 2.5
        assert far["snr"] < recovered["snr"] - 14
        assert "20.0 dB" in server.request("snapshot")["path_loss"]
        server.request("distance", "A", "B", 1)
        near = wait_for(b, lambda state: state["signal"] > 0.95 * recovered["signal"])
        server.request("noise", -35)
        noisy = wait_for(b, lambda state: state["noise"] > 10 * near["noise"])
        assert 0.95 < noisy["signal"] / near["signal"] < 1.05
        assert noisy["snr"] < near["snr"] - 8
        print(f"Distance 1 to 10: signal={recovered['signal']:.4f} to {far['signal']:.4f}; "
              f"noise={recovered['noise']:.3g} to {far['noise']:.3g}")
        print(f"AWGN -50 to -35 dB: noise={near['noise']:.3g} to {noisy['noise']:.3g}; "
              f"SNR={near['snr']:.1f} to {noisy['snr']:.1f} dB")

        a.request("release")
        wait_for(b, lambda state: not state["lamps"]["LOCKED"])
        b.request("click", "채널 검색")
        b.request("click", "일시정지")
        b.request("click", "다음 검색 채널")
        stepped = b.request("snapshot")
        assert stepped["center"] == ch1 and stepped["scan_paused"]
        b.request("click", "검색 중지")
        time.sleep(0.7)
        after_stop = b.request("snapshot")
        assert not after_stop["scanning"] and after_stop["center"] == ch1
        for process in (c, b, a, server):
            process.finish()
