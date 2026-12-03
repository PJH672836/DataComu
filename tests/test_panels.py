import os
from pathlib import Path
import subprocess
import sys
import traceback

import pytest
import sounddevice as sd
from argparse import Namespace
from contextlib import ExitStack

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from radio_sim.config import CHANNELS
from radio_sim.radio_panel import RadioPanel
from test_rehearsal import PanelProcess, wait_for


def test_dashboard_and_radio_controls():
    with ExitStack() as stack:
        def launch(role, *args):
            worker = PanelProcess(role, *args)
            stack.callback(worker.close)
            return worker, worker.receive(timeout=45)

        server, port = launch("server")
        a, _ = launch("A", "--port", port, "--frequency", CHANNELS[1], "--tone", 700)
        b, _ = launch("B", "--port", port, "--frequency", CHANNELS[0])
        for radio in (a, b):
            wait_for(radio, lambda state: state["lamps"]["NETWORK"])
        a.request("press")
        wait_for(server, lambda state: state["peak"] == CHANNELS[1])
        assert not b.request("snapshot")["lamps"]["LOCKED"]
        b.request("click", "채널 검색")
        b.request("click", "일시정지")
        wait_for(server, lambda state: any(row[0] == "B" and "SCAN PAUSED" in row[1]
                                          for row in state["rows"]))
        b.request("click", "다음 검색 채널")
        stepped = b.request("snapshot")
        assert stepped["scan_paused"] and stepped["center"] == CHANNELS[1]
        assert not stepped["lamps"]["LOCKED"]
        b.request("click", "검색 재개")
        locked = wait_for(b, lambda state: state["lamps"]["LOCKED"])
        assert locked["center"] == CHANNELS[1] and not locked["analysis_open"]
        display = server.request("snapshot")
        assert display["bins"] == 241 and not display["environment_open"] and not display["log_open"]
        b.request("click", "신호 분석")
        detail = wait_for(b, lambda state: state["waveform_count"] == 480)
        assert detail["analysis_open"] and "SINR" in detail["analysis_text"]
        b.request("page", 0)
        server.request("click", "화면 일시정지")
        held = server.request("snapshot")["trace"]
        a.request("release")
        wait_for(b, lambda state: "스켈치 닫힘" in state["state"])
        display = server.request("snapshot")
        assert display["trace"] == held and display["simulation"] == "서버 실행 중 · UDP 활성"
        server.request("click", "화면 재개")
        wait_for(server, lambda state: state["trace"] != held)
        b.request("click", "채널 검색")
        b.request("click", "검색 중지")
        stopped = b.request("snapshot")
        assert stopped["center"] == CHANNELS[1] and not stopped["scanning"]
        server.request("click", "교육 실험실 열기")
        for preset, distance, power in (("WEAK SIGNAL", 10, 1e-5),
                                        ("NOISY", 1, 10 ** -1.3), ("RESET", 1, 1e-5)):
            server.request("preset", preset)
            environment = server.request("snapshot")
            assert environment["default_distance"] == distance
            assert environment["noise_power"] == pytest.approx(power)
        for worker in (b, a, server):
            worker.finish()


def check_panel_handles_unavailable_audio_device(app):
    panel = RadioPanel(Namespace(id="B", host="127.0.0.1", port=47820,
                                 frequency=CHANNELS[0], tone=None, wav=None))
    try:
        panel.output_device.setText("99999")
        panel.toggle()
        assert panel.radio is None
        assert panel.error.text()
        panel.playback.setChecked(False)
        panel.toggle()
        assert panel.radio is not None
        panel.tick()
        assert "서버 응답 대기" in panel.status.text()
    finally:
        panel.close()
    assert panel.radio is None and app is QApplication.instance()


def check_ptt_explains_missing_default_microphone(app):
    panel = RadioPanel(Namespace(id="A", host="127.0.0.1", port=47820,
                                 frequency=CHANNELS[1], tone=None, wav=None))
    previous_devices = tuple(sd.default.device)
    try:
        sd.default.device = (-1, previous_devices[1])
        panel.playback.setChecked(False)
        panel.connect_button.click()
        panel.ptt.pressed.emit()
        assert panel.radio.source is None
        assert "설정 > 오디오 > 마이크 > 장치 선택" in panel.error.text()
        assert "PCM WAV" in panel.error.text()
        assert panel.frequency.isEnabled()
    finally:
        sd.default.device = previous_devices
        panel.close()


CHECKS = {
    "unavailable_audio_device": check_panel_handles_unavailable_audio_device,
    "missing_default_microphone": check_ptt_explains_missing_default_microphone,
}


@pytest.mark.parametrize("check", CHECKS)
def test_panel_in_its_own_qt_process(check):
    # Each GUI case gets the same Qt event-loop lifetime as the desktop applications.
    result = subprocess.run(
        [sys.executable, "-X", "faulthandler", str(Path(__file__).resolve()), check],
        env=dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(Path.cwd())),
        capture_output=True, text=True, timeout=50,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Traceback" not in result.stderr, result.stderr


if __name__ == "__main__":
    app = QApplication([])

    def run_check():
        try:
            CHECKS[sys.argv[1]](app)
        except Exception:
            traceback.print_exc()
            app.exit(1)
        else:
            app.exit(0)

    QTimer.singleShot(0, run_check)
    raise SystemExit(app.exec())
