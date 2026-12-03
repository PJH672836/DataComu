"""Offscreen GUI worker for the four-process localhost rehearsal."""
import argparse
from collections import deque
import hashlib
import json
import sys
from threading import Thread

import numpy as np
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QPushButton

from radio_sim.config import SAMPLE_RATE
from radio_sim.logging_setup import configure_logging
from radio_sim.radio_panel import RadioPanel
from radio_sim.server_panel import ServerPanel


class Capture:
    def __init__(self):
        self.blocks = deque(maxlen=40)

    def write(self, audio):
        self.blocks.append(audio)

    def close(self):
        pass

    def rms(self):
        return float(np.sqrt(np.mean(np.square(np.array(self.blocks))))) if self.blocks else 0.0

    def tone_fraction(self):
        if len(self.blocks) < self.blocks.maxlen:
            return 0
        blocks = np.array(self.blocks)
        energy = abs(np.fft.rfft(blocks * np.hanning(blocks.shape[1]), axis=1)) ** 2
        bins = np.fft.rfftfreq(blocks.shape[1], 1 / SAMPLE_RATE)
        return float(energy[:, abs(bins - 700) < 150].sum() / max(energy.sum(), 1e-12))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("role")
    parser.add_argument('--address', default='localhost')
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--frequency", type=int, default=4000)
    parser.add_argument("--wav")
    parser.add_argument("--tone", type=float)
    args = parser.parse_args()
    configure_logging()
    app = QApplication([])
    commands = deque()

    def read_commands():
        for line in sys.stdin:
            command = json.loads(line)
            commands.append(command)
            if command[0] == "quit":
                return
        commands.append(["quit"])

    def reply(value):
        print(json.dumps(value), flush=True)

    capture = Capture()
    if args.role == "server":
        args.bind = "0.0.0.0" if args.address != "localhost" else "127.0.0.1"
        panel = ServerPanel(args)
        panel.button.click()
        if panel.server is None:
            raise RuntimeError(panel.status.text())
        ready = panel.server.address[1]

        def snapshot():
            trace = panel.trace
            return {"display_paused": panel.display_paused,
                    "trace": hashlib.sha256(trace.yData.tobytes()).hexdigest() if trace.yData is not None else None,
                    "path_loss": panel.path_info.text(),
                    "default_distance": panel.server.default_distance,
                    "noise_power": panel.server.medium.noise_power,
                    "environment_open": panel.pages.currentIndex() == 1,
                    "log_open": panel.pages.currentIndex() == 2,
                    "bins": len(trace.xData) if trace.xData is not None else 0,
                    "simulation": panel.sim_status.text(),
                    "peak": float(trace.xData[np.argmax(trace.yData)]) if trace.xData is not None else None,
                    "summary": panel.radios.text(), "events": panel.events.toPlainText(),
                    "lab_values": panel.lab.values.text(),
                    "record_count": len(panel.lab.records.rows),
                    "last_record": panel.lab.records.rows[-1] if panel.lab.records.rows else None,
                    "comparisons": panel.lab.comparisons,
                    "lab_session": panel.lab.session.result() if panel.lab.session else None,
                    "lab_trace_count": len(panel.lab.trace.xData) if panel.lab.trace.xData is not None else 0,
                    "rows": [[panel.table.item(row, col).text() for col in range(5)]
                             for row in range(panel.table.rowCount())]}
    else:
        args.id, args.host = args.role, args.address
        panel = RadioPanel(args)
        panel.playback.setChecked(False)
        panel.connect_button.click()
        if panel.radio is None:
            raise RuntimeError(panel.error.text() or panel.status.text())
        panel.radio.sink = capture
        ready = args.role

        def snapshot():
            rx = panel.radio.receiver
            metrics = panel.radio.link.metrics
            return {"center": rx.center, "state": panel.status.text(),
                    "scanning": rx.scanning, "scan_paused": rx.scan_paused,
                    "analysis_open": panel.pages.currentIndex() == 1,
                    "waveform_count": len(panel.waveform.xData) if panel.waveform.xData is not None else 0,
                    "analysis_text": panel.analysis_values.text(),
                    "lamps": {name: widget.property("lit") for name, widget in panel.lamps.items()},
                    "metrics_center": metrics.center if metrics else None,
                    "signal": metrics.signal if metrics else None, "noise": metrics.noise if metrics else None,
                    "snr": metrics.snr if metrics else None, "sinr": metrics.sinr if metrics else None,
                    "pcm_rms": capture.rms(), "tone": capture.tone_fraction()}

    def run_commands():
        while commands:
            action, *values = commands.popleft()
            if action == "quit":
                panel.close()
                app.quit()
                return
            if action == "snapshot":
                reply(snapshot())
                continue
            if action == "page":
                panel.pages.setCurrentIndex(values[0])
            elif action == "preset":
                panel.presentation_preset(values[0])
            elif action == "capture":
                if not panel.grab().save(values[0]):
                    raise RuntimeError("Screenshot could not be saved")
            elif action == "lab_topic":
                panel.lab.topic.setCurrentIndex(values[0])
            elif action == "fm_stage":
                panel.lab.stage.setCurrentIndex(values[0])
            elif action == "lab_noise":
                panel.lab.lab_noise.setValue(values[0])
            elif action == "lab_capture_condition":
                panel.lab.capture_button.click()
            elif action == "export":
                panel.lab.export(values[0])
            elif action == "click":
                button, = (button for button in panel.findChildren(QPushButton) if button.text() == values[0])
                if not button.isEnabled():
                    raise RuntimeError(f"{values[0]} is disabled")
                button.click()
            elif action == "distance":
                tx, rx, distance = values
                panel.tx.setText(tx)
                panel.rx.setText(rx)
                panel.distance.setValue(distance)
                panel.apply_distance.click()
            elif action == "noise":
                panel.noise.setValue(*values)
            else:
                {"press": panel.ptt.pressed, "release": panel.ptt.released}[action].emit()
            reply(True)

    panel.show()
    reader = Thread(target=read_commands)
    reader.start()
    timer = QTimer()
    timer.timeout.connect(run_commands)
    timer.start(10)
    QTimer.singleShot(0, lambda: reply(ready))
    result = app.exec()
    reader.join()
    return result


if __name__ == "__main__":
    raise SystemExit(main())
