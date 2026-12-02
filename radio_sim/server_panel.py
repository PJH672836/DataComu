"""Server dashboard for the actual UDP virtual medium."""
import logging
import time

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets

from .config import BLOCK_SECONDS, CHANNELS, SAMPLE_RATE
from .dsp import path_gain
from .medium import DEFAULT_NOISE_POWER
from .network import ChannelServer
from .panel_style import PALETTE, label as panel_label, lamp, set_lamp
from .wire import RadioStatus


class LogView(logging.Handler):
    def __init__(self, widget):
        super().__init__(logging.INFO)
        self.widget = widget
        self.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))

    def emit(self, record):
        self.widget.appendPlainText(self.format(record))


class ServerPanel(QtWidgets.QWidget):
    def __init__(self, args):
        super().__init__()
        self.server = None
        self.frame = 0
        self.display_paused = False
        self.default_distance = 1.0
        self.setStyleSheet(PALETTE)
        self.tuner_lines = {}
        self.tx_labels = {}
        from .server_views import build_server
        build_server(self, args)
        self.handler = LogView(self.events)
        logging.getLogger("radio_sim.network").addHandler(self.handler)
        self.timer = QtCore.QTimer(self)
        self.timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)

    def toggle(self):
        if self.server is not None:
            self.stop()
            return
        try:
            self.server = ChannelServer(self.bind.text(), self.port.value())
        except OSError as exc:
            self.status.setText(str(exc))
            return
        self.server.default_distance = self.default_distance
        self.set_noise(self.noise.value())
        self.sim_status.setText("서버 실행 중 · UDP 활성")
        self.display_button.setEnabled(True)
        self.apply_distance.setEnabled(True)
        self.bind.setEnabled(False)
        self.port.setEnabled(False)
        self.button.setText("서버 중지")
        self.status.setText("UDP listening on {}:{}".format(*self.server.address))
        self.timer.start(round(BLOCK_SECONDS * 1000))

    def toggle_environment(self, opened):
        self.pages.setCurrentIndex(1 if opened else 0)

    def toggle_display(self):
        self.display_paused = not self.display_paused
        if not self.display_paused:
            self.frame = self.display_rate.currentData() - 1
        self.display_button.setText("화면 재개" if self.display_paused else "화면 일시정지")
        self.display_state.setText("화면 정지 · UDP 통신 계속" if self.display_paused else "실시간 기준 스펙트럼")

    def presentation_preset(self, mode):
        self.default_distance = 10.0 if mode == "WEAK SIGNAL" else 1.0
        if self.server is not None:
            self.server.default_distance = self.default_distance
        self.apply_preset(-13 if mode == "NOISY" else 10 * np.log10(DEFAULT_NOISE_POWER), True)

    def update_path_info(self, *_):
        loss = abs(20 * np.log10(path_gain(self.distance.value())))
        self.path_info.setText(f"선택 링크의 이론 경로 손실: {loss:.1f} dB")

    def update_environment_summary(self):
        count = len(self.server.peers) if self.server is not None else 0
        self.environment_summary.setText(
            f"연결 {count}대 · 전체 잡음 설정 {self.noise.value():.0f} dB · 기본 가상 거리 {self.default_distance:g}"
        )

    def apply_preset(self, level_db, reset_distances):
        self.noise.setValue(level_db)
        if reset_distances:
            if self.server is not None:
                self.server.distances.clear()
            self.distance.setValue(self.default_distance)
        self.update_environment_summary()
        self.events.appendPlainText(f"AWGN power set to {level_db} dB"
                                    + ("; all virtual links reset" if reset_distances else ""))

    def set_noise(self, level_db):
        if self.server is not None:
            self.server.medium.noise_power = 10 ** (level_db / 10)
        self.update_environment_summary()

    def set_distance(self):
        tx, rx = self.tx.text().strip(), self.rx.text().strip()
        if self.server is not None and tx in self.server.peers and rx in self.server.peers and tx != rx:
            self.server.distances[tx, rx] = self.distance.value()
            self.events.appendPlainText(f"Virtual distance {tx} → {rx} = {self.distance.value():g}")
            self.path_info.setText(f"적용: {tx} → {rx}, 거리 {self.distance.value():g}\n이론 경로 손실 {abs(20*np.log10(path_gain(self.distance.value()))):.1f} dB")
        else:
            self.path_info.setText("서로 다른 연결된 송신/수신 ID를 선택하세요. 거리를 적용하지 않았습니다.")

    def tick(self):
        try:
            self.server.tick(time.monotonic())
        except OSError as exc:
            self.stop()
            self.status.setText(str(exc))
            return
        self.frame += 1
        if self.frame % 5:
            return
        frequency, power = self.server.latest_spectrum
        refresh_display = (self.pages.currentIndex() == 0 and not self.display_paused
                           and self.frame % self.display_rate.currentData() == 0)
        if refresh_display:
            self.render_spectrum(frequency, power)
        self.render_radios(time.monotonic(), power, refresh_display)
        if self.frame % 20 == 0:
            if self.pages.currentIndex() == 1:
                self.lab.render_live()
            else:
                self.server.observe_receiver = None
                self.server.observed = None

    def render_spectrum(self, frequency, power):
        levels = 10 * np.log10(np.maximum(power, 1e-12))
        self.trace.setData(frequency, levels)
        transmitters = {}
        for radio, peer in sorted(self.server.peers.items()):
            if peer.active:
                index = int(np.argmin(np.abs(frequency - peer.peak)))
                transmitters.setdefault(index, []).append(radio)
        indices = list(transmitters)
        self.markers.setData(frequency[indices], levels[indices])
        self.update_tx_labels(frequency, levels, transmitters)

    def update_tx_labels(self, frequency, levels, transmitters):
        for index in self.tx_labels.keys() - transmitters.keys():
            self.graph.removeItem(self.tx_labels.pop(index))
        for index, radios in transmitters.items():
            if index not in self.tx_labels:
                item = pg.TextItem(color="#ffbf78", anchor=(0.5, 0))
                self.graph.addItem(item)
                self.tx_labels[index] = item
            item = self.tx_labels[index]
            item.setText("TX " + " / ".join(radios))
            item.setPos(frequency[index], levels[index] - 4)

    def render_radios(self, now, power, refresh_display):
        ids = sorted(self.server.peers)
        for combo in (self.tx_options, self.rx_options):
            if [combo.itemText(i) for i in range(combo.count())] != ids:
                current = combo.currentText()
                with QtCore.QSignalBlocker(combo):
                    combo.clear()
                    combo.addItems(ids)
                    combo.setCurrentText(current)
        self.table.setRowCount(len(self.server.peers))
        for radio in self.radio_cards.keys() - self.server.peers.keys():
            self.cards.removeWidget(self.radio_cards[radio])
            self.radio_cards.pop(radio).deleteLater()
        tuned = set()
        overlapping = []
        for row, (radio, peer) in enumerate(sorted(self.server.peers.items())):
            receiver = peer.receiver_status(now)
            center = peer.center if receiver is None else peer.status_center
            if peer.active:
                state = f"TX / peak {peer.peak / 1000:.1f} kHz"
            elif receiver is None:
                state = "Tuned / awaiting status"
            elif receiver & RadioStatus.SCAN_PAUSED:
                state = "SCAN PAUSED"
            elif receiver & RadioStatus.SCANNING:
                state = "SCAN"
            elif receiver & RadioStatus.LOCKED:
                squelch = "OPEN" if receiver & RadioStatus.SQUELCH_OPEN else "CLOSED"
                state = f"RX / DETECTED / LOCKED / {squelch}"
            else:
                state = "IDLE / SQUELCH CLOSED"
            if not peer.active:
                tuned.add(center)
            metrics = peer.metrics
            measured = not peer.active and metrics and metrics.center == center and metrics.signal > 1e-10
            if not peer.active and peer.overlap:
                overlapping.append(radio)
                state += " / INTERFERENCE"
            card_state = ("TX" if peer.active else "SCAN PAUSED" if receiver == RadioStatus.SCAN_PAUSED
                          else "SCAN" if receiver == RadioStatus.SCANNING
                          else "RX / LOCKED" if receiver and receiver & RadioStatus.LOCKED else "IDLE")
            self.update_card(radio, card_state, center, peer.overlap and not peer.active)
            values = (
                radio, state, f"{center / 1000:.3f} kHz",
                f"{metrics.signal:.3g}" if measured else "--",
                f"{metrics.snr:.1f} dB" if measured else "--",
                f"{metrics.sinr:.1f} dB" if measured else "--",
                f"{peer.tx.missing} / {peer.tx.reordered}",
            )
            for column, value in enumerate(values):
                item = self.table.item(row, column)
                if item is None:
                    item = QtWidgets.QTableWidgetItem()
                    self.table.setItem(row, column, item)
                item.setText(value)

        if refresh_display:
            self.update_tuners(tuned)
            floor = 10 * np.log10(max(np.median(power[1:-1]), 1e-12))
            self.noise_line.setValue(floor)
            self.noise_line.show()
        floor = self.noise_line.value()
        self.update_environment_summary()
        set_lamp(self.overlap_indicator, bool(overlapping))
        summary = "동일 대역 간섭 수신기: " + ", ".join(overlapping) if overlapping else "측정된 간섭 없음"
        floor_label = (f"{'Held' if self.display_paused else 'Median'} floor {floor:.1f} dB/bin"
                       if self.trace.xData is not None else "Waiting for spectrum")
        self.radios.setText(f"{summary}  |  {floor_label}")

    def update_card(self, radio, state, center, interference):
        if radio not in self.radio_cards:
            card = QtWidgets.QLabel()
            card.setMinimumWidth(158)
            card.setMargin(8)
            card.setWordWrap(True)
            self.radio_cards[radio] = card
            self.cards.insertWidget(self.cards.count() - 1, card)
        card = self.radio_cards[radio]
        channel = f"CH{CHANNELS.index(center) + 1}" if center in CHANNELS else "MANUAL"
        if interference:
            state += " · INTERFERENCE"
        card.setText(f"RADIO {radio}\n{state}\n{channel}  ·  {center / 1000:.3f} kHz")
        border = "#c7765e" if interference or state == "TX" else "#527d72" if state.startswith("RX") else "#3a5261"
        if card.property("border") != border:
            card.setProperty("border", border)
            card.setStyleSheet(f"background: #18242e; border: 1px solid {border}; border-radius: 5px;")

    def update_tuners(self, tuned):
        for center in self.tuner_lines.keys() - tuned:
            self.graph.removeItem(self.tuner_lines.pop(center))
        for center in tuned - self.tuner_lines.keys():
            line = pg.InfiniteLine(pos=center, angle=90, pen=pg.mkPen("#72dfab", width=2))
            self.tuner_lines[center] = line
            self.graph.addItem(line)

    def stop(self):
        self.timer.stop()
        if self.server is not None:
            self.server.close()
            self.server = None
        self.bind.setEnabled(True)
        self.port.setEnabled(True)
        self.button.setText("서버 시작")
        self.status.setText("서버 중지")
        self.sim_status.setText("서버 중지")
        self.display_button.setEnabled(False)
        self.apply_distance.setEnabled(False)
        if self.display_paused:
            self.toggle_display()
        self.update_environment_summary()
        for card in self.radio_cards.values():
            self.cards.removeWidget(card)
            card.deleteLater()
        self.radio_cards.clear()
        self.radios.setText("연결된 무전기 없음")
        self.table.setRowCount(0)
        self.noise_line.hide()
        self.update_tuners(set())
        set_lamp(self.overlap_indicator, False)
        self.trace.clear()
        self.markers.clear()
        self.update_tx_labels(None, None, {})
        self.lab.render_live()

    def closeEvent(self, event):
        self.lab.shutdown()
        self.stop()
        logging.getLogger("radio_sim.network").removeHandler(self.handler)
        super().closeEvent(event)


def run_gui(args):
    app = QtWidgets.QApplication([])
    window = ServerPanel(args)
    window.show()
    logging.getLogger(__name__).info("Channel Server dashboard ready")
    return app.exec()
