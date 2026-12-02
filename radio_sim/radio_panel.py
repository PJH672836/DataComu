"""Desktop radio controls backed by the same UDP link and receiver as the CLI."""
import ipaddress
import logging
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyqtgraph as pg
import sounddevice as sd
from PySide6 import QtCore, QtNetwork, QtWidgets

from .audio import WavSource
from .config import BAND_HALF_WIDTH, BLOCK_SECONDS, CHANNELS, DEFAULT_PORT, SAMPLE_RATE
from .live_audio import LiveMicrophone, LiveSpeaker
from .medium import ToneSource
from .network import PEER_TIMEOUT, RadioLink
from .panel_style import PALETTE, label, lamp, set_lamp
from .ptt import LiveRadio
from .receiver import Receiver


PRESENTATION_DWELL_BLOCKS = round(0.6 / BLOCK_SECONDS)


class RadioPanel(QtWidgets.QWidget):
    def sizeHint(self):
        # Hidden analysis/settings pages must not become the native restore size.
        available = self.screen().availableGeometry()
        return QtCore.QSize(min(720, max(520, available.width()-32)),
                            min(480, max(400, available.height()-48)))

    def __init__(self, args):
        super().__init__()
        self.radio = None
        self.lookup = None
        self.setStyleSheet(PALETTE)
        self.connect_started = None
        self.scan_history = []
        self.frame = 0
        self.wav_loader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="wav-load")
        self.wav_future = None
        from .radio_views import build_radio
        build_radio(self, args)
        self.frequency.valueChanged.connect(self.tune)
        self.name.textChanged.connect(self.update_tuning_display)
        self.threshold.valueChanged.connect(self.set_threshold)
        self.timer = QtCore.QTimer(self)
        self.timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.set_controls(False)
        self.update_tuning_display()

    def toggle_analysis(self, opened):
        self.pages.setCurrentIndex(1 if opened else 0)

    def step_channel(self, direction):
        center = self.frequency.value()
        candidates = CHANNELS if direction > 0 else CHANNELS[::-1]
        self.frequency.setValue(next((hz for hz in candidates if direction * (hz - center) > 0),
                                     candidates[0]))

    def update_tuning_display(self, *_):
        center = self.frequency.value()
        channel = f"CH {CHANNELS.index(center) + 1:02d}" if center in CHANNELS else "MANUAL"
        self.identity.setText(f"RADIO {self.name.text()}    /    {channel}")
        self.display_frequency.setText(f"{center / 1000:06.3f} kHz")

    def choose_device(self, field, direction):
        try:
            devices = {
                index: f"{index}: {device['name']}" for index, device in enumerate(sd.query_devices())
                if device[f"max_{direction}_channels"] > 0
            }
            default = sd.default.device[0 if direction == "input" else 1]
        except sd.PortAudioError as exc:
            self.error.setText(f"오디오 장치 목록을 열 수 없습니다: {exc}")
            return
        if not devices:
            self.error.setText("오디오 장치가 없습니다. Windows 소리 설정을 확인하세요.")
            return
        default_label = "기본 장치"
        choices = list(devices.values())
        if default in devices:
            choices.insert(0, default_label)
        selected, accepted = QtWidgets.QInputDialog.getItem(
            self, "오디오 장치", "마이크 선택" if direction == "input" else "스피커 선택", choices, editable=False
        )
        if accepted:
            field.setText("" if selected == default_label else selected.split(":", 1)[0])

    def browse(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "PCM WAV 선택", filter="WAV (*.wav)")
        if path:
            self.wav.setText(path)
            self.source_kind.setCurrentIndex(1)

    def set_controls(self, connected):
        for widget in (self.name, self.host, self.port, self.output_device, self.output_picker, self.playback):
            widget.setEnabled(not connected)
        self.ptt.setEnabled(connected)
        self.scan.setEnabled(connected)
        self.connect_button.setText("연결 해제" if connected else "연결")

    def toggle(self):
        if self.radio is not None or self.lookup is not None:
            self.disconnect()
            return
        self.error.clear()
        host = self.host.text().strip()
        if not host:
            self.error.setText("서버 IPv4 주소 또는 호스트 이름을 입력하세요.")
            return
        if host.lower() == "localhost":
            host = "127.0.0.1"
        try:
            ipaddress.IPv4Address(host)
        except ValueError:
            self.lookup = QtNetwork.QHostInfo.lookupHost(host, self.resolve_host)
            self.set_controls(True)
            self.ptt.setEnabled(False)
            self.scan.setEnabled(False)
            self.status.setText(f"서버 주소 확인 중: {host}")
            return
        self.connect_to(host)

    def resolve_host(self, result):
        if result.lookupId() != self.lookup:
            return
        self.lookup = None
        address = next((ip.toString() for ip in result.addresses()
                        if ip.protocol() == QtNetwork.QAbstractSocket.NetworkLayerProtocol.IPv4Protocol), None)
        if address is None:
            self.disconnect()
            self.error.setText("IPv4 주소를 찾을 수 없습니다. 호스트 이름 또는 서버 IP를 확인하세요.")
            return
        self.connect_to(address)

    def connect_to(self, host):
        link = None
        try:
            link = RadioLink(self.name.text().strip(), host, self.port.value())
            receiver = Receiver(self.frequency.value(), self.threshold.value())
            device = self.output_device.text()
            sink = LiveSpeaker(int(device) if device else None) if self.playback.isChecked() else None
        except (ValueError, OSError, sd.PortAudioError) as exc:
            if link is not None:
                link.close()
            self.disconnect()
            self.error.setText(str(exc))
            return
        self.radio = LiveRadio(link, receiver, sink)
        self.connect_started = time.monotonic()
        self.set_controls(True)
        self.timer.start(round(BLOCK_SECONDS * 1000))

    def disconnect(self):
        self.timer.stop()
        self.cancel_wav_load()
        if self.lookup is not None:
            QtNetwork.QHostInfo.abortHostLookup(self.lookup)
            self.lookup = None
        if self.radio is not None:
            radio, self.radio = self.radio, None
            try:
                radio.close()
            except (OSError, sd.PortAudioError) as exc:
                self.error.setText(str(exc))
        self.trace.clear()
        self.waveform.clear()
        self.analysis_values.setText("수신 데이터 없음 · 측정 불가")
        self.clear_scan_display()
        self.status.setText("연결 끊김")
        self.connect_started = None
        self.display_state.setText("연결 끊김 · 스켈치 닫힘")
        self.display_metrics.setText("수신 신호 —")
        for widget in self.lamps.values():
            set_lamp(widget, False)
        self.set_controls(False)
        self.set_tuning_enabled(True)

    def set_tuning_enabled(self, enabled):
        for widget in (self.frequency, self.scan, self.channel_up, self.channel_down,
                       self.source_kind, self.wav, self.browse_button, self.tone,
                       self.input_device, self.input_picker, self.threshold):
            widget.setEnabled(enabled and (widget is not self.scan or self.radio is not None))

    def tune(self, center):
        self.clear_scan_display()
        self.update_tuning_display()
        if self.radio is not None:
            self.radio.receiver.tune(center)

    def set_threshold(self, value):
        if self.radio is not None:
            self.radio.receiver.threshold_db = value

    def clear_scan_display(self):
        self.scan_history.clear()
        self.scan_tools.hide()
        self.scan_trail.hide()
        self.scan.show()

    def start_scan(self):
        if self.radio is not None and self.radio.source is None and self.wav_future is None:
            self.clear_scan_display()
            self.radio.receiver.scan(PRESENTATION_DWELL_BLOCKS)
            self.update_scan_display()

    def toggle_scan_pause(self):
        rx = self.radio.receiver
        if rx.scan_paused:
            rx.resume_scan()
        else:
            rx.pause_scan()
        self.update_scan_display()

    def stop_scan(self):
        self.radio.receiver.stop_scan()
        self.clear_scan_display()

    def step_scan(self):
        self.radio.receiver.step_scan()
        self.update_scan_display()

    def update_scan_display(self):
        rx = self.radio.receiver
        self.scan_tools.setVisible(rx.scanning)
        self.scan.setVisible(not rx.scanning)
        self.scan_step.setVisible(rx.scan_paused)
        self.scan.setEnabled(not rx.scanning and self.radio.source is None and self.wav_future is None)
        self.scan_hold.setText("검색 재개" if rx.scan_paused else "일시정지")
        if rx.scanning or (self.scan_history and rx.locked):
            center = rx.center
            if not self.scan_history or self.scan_history[-1] != center:
                self.scan_history = [*self.scan_history[-2:], center]
            trail = "  →  ".join(f"CH{CHANNELS.index(hz) + 1} / {hz / 1000:g} kHz"
                                  for hz in self.scan_history)
            if rx.locked:
                trail += "  ·  신호 검출 → 잠금 성공"
            self.scan_trail.setText(trail)
            self.scan_trail.show()
        else:
            self.scan_trail.hide()
    def press(self):
        if self.radio is None or self.radio.source is not None or self.wav_future is not None:
            return
        self.error.clear()
        try:
            path = self.wav.text()
            device = self.input_device.text()
            if self.source_kind.currentIndex() == 1:
                # File I/O and whole-file resampling must not block the 10ms UDP timer.
                self.wav_future = self.wav_loader.submit(WavSource, path)
                self.radio.receiver.tune(self.radio.receiver.center)
                self.clear_scan_display()
                self.set_tuning_enabled(False)
                self.status.setText("WAV 준비 중 · PTT를 놓으면 취소합니다.")
                return
            elif self.source_kind.currentIndex() == 2:
                source = ToneSource(self.tone.value())
            else:
                source = LiveMicrophone(int(device) if device else None)
            self.start_source(source)
        except (OSError, ValueError, EOFError, sd.PortAudioError) as exc:
            self.error.setText(str(exc))

    def release(self):
        self.cancel_wav_load()
        if self.radio is not None:
            try:
                self.radio.release()
            except (OSError, sd.PortAudioError) as exc:
                self.error.setText(str(exc))
            self.set_tuning_enabled(True)

    def start_source(self, source):
        self.radio.receiver.tune(self.radio.receiver.center)
        self.clear_scan_display()
        self.radio.press(source)
        self.set_tuning_enabled(False)

    def cancel_wav_load(self):
        if self.wav_future is not None:
            self.wav_future.cancel()
            self.wav_future = None

    def finish_wav_load(self):
        if self.wav_future is not None and self.wav_future.done():
            future, self.wav_future = self.wav_future, None
            try:
                self.start_source(future.result())
            except (OSError, ValueError, EOFError) as exc:
                self.error.setText(f"WAV 열기 오류: {exc}")
                self.set_tuning_enabled(True)

    def tick(self):
        now = time.monotonic()
        self.finish_wav_load()
        try:
            self.radio.tick(now)
        except (OSError, sd.PortAudioError) as exc:
            self.error.setText(str(exc))
            self.disconnect()
            return
        rx = self.radio.receiver
        with QtCore.QSignalBlocker(self.frequency):
            self.frequency.setValue(round(rx.center))
        if self.radio.source is None and self.wav_future is None:
            self.set_tuning_enabled(True)
        sending = self.radio.source is not None
        last = self.radio.link.last_received
        connected = last is not None and now - last <= PEER_TIMEOUT
        network = "서버 연결됨" if connected else "서버 응답 대기"
        if not connected and now - self.connect_started >= PEER_TIMEOUT:
            network += " · UDP 응답 없음: 서버 IP·포트·Windows 방화벽을 확인하세요."
        self.update_tuning_display()
        if sending:
            state = "TX" if connected else "PTT waiting"
        elif rx.scan_paused:
            state = "SCAN PAUSED"
        elif rx.scanning:
            state = "SIGNAL DETECTED" if rx.signal_detected else "SCANNING"
        else:
            state = "RX / LOCKED" if rx.locked else "TUNED"
        squelch = "OPEN" if rx.locked and not sending else "CLOSED"
        metrics = self.radio.link.metrics
        measured = (connected and not sending and metrics and metrics.center == rx.center
                    and metrics.signal > 1e-10)
        receiving = connected and rx.locked and not sending
        self.update_scan_display()
        message = ("연결 끊김 · 서버 응답 대기" if not connected else "음성 송신 중" if sending
                   else "채널 검색 일시정지" if rx.scan_paused else "채널 검색 중" if rx.scanning
                   else "신호 검출 · 잠금 · 수신 중" if receiving else "서버 연결됨 · 통신 신호 없음")
        self.display_state.setText(message)
        strength = sum(rx.level_db >= threshold for threshold in (-65, -50, -35, -22, -10))
        signal = "■" * strength + "□" * (5 - strength) if connected and not sending else "--"
        self.display_metrics.setText(f"수신 신호  {signal}")
        for name, lit in {
            "RX": receiving, "TX": connected and sending, "LOCKED": receiving,
            "NETWORK": connected, "SIGNAL DETECTED": connected and rx.signal_detected and not sending,
            "INTERFERENCE": bool(measured and metrics.overlapping),
        }.items():
            set_lamp(self.lamps[name], lit)
        self.status.setText("WAV 준비 중 · PTT를 놓으면 취소합니다." if self.wav_future is not None
                            else f"{network} · 스켈치 {'열림' if squelch == 'OPEN' else '닫힘'}")
        self.frame += 1
        if self.pages.currentIndex() == 1 and self.frame % 10 == 0:
            self.render_analysis(rx, metrics if measured else None, connected)

    def render_analysis(self, rx, metrics, connected):
        stats = self.radio.link.rx
        level = f"{rx.level_db:.1f} dB" if connected else "—"
        values = (f"{rx.center / 1000:.3f} kHz  ·  BW {2 * BAND_HALF_WIDTH / 1000:g} kHz\n"
                  f"UDP 누락 {stats.missing}  ·  순서 이상 {stats.reordered}\n수신 수준 {level} (상대 전력)")
        if metrics is None:
            values += "\nSNR / SINR — 측정 불가"
        if metrics is not None:
            values += (f"\nSNR {metrics.snr:.1f} dB  ·  SINR {metrics.sinr:.1f} dB"
                       f"\n신호 {metrics.signal:.3g} · 잡음 {metrics.noise:.3g} · 간섭 {metrics.interference:.3g} (선형 전력)")
        self.analysis_values.setText(values)
        if not connected:
            self.trace.clear()
            self.waveform.clear()
        elif self.radio.latest_spectrum is not None:
            frequencies, bins = self.radio.latest_spectrum
            self.trace.setData(frequencies, 10 * np.log10(np.maximum(bins, 1e-12)))
            samples = self.radio.latest_waveform
            self.waveform.setData(np.arange(len(samples)) * 1000 / SAMPLE_RATE, samples)
    def closeEvent(self, event):
        self.disconnect()
        self.wav_loader.shutdown(wait=False, cancel_futures=True)
        super().closeEvent(event)


def run_gui(args):
    app = QtWidgets.QApplication([])
    panel = RadioPanel(args)
    panel.show()
    logging.getLogger(__name__).info("Radio Client dashboard ready")
    return app.exec()
