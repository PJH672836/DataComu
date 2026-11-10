"""Live graph of the local virtual medium."""
import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets

from .config import BLOCK_SECONDS
from .local import LocalWorld
from .panel_style import ensure_fonts, PALETTE


class LocalDashboard(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        ensure_fonts()
        self.setStyleSheet(PALETTE)
        self.world = LocalWorld()
        self.setWindowTitle("Channel Server | SIMULATED RF")
        self.resize(850, 480)
        layout = QtWidgets.QVBoxLayout(self)
        graph = pg.PlotWidget(labels={"bottom": ("Virtual frequency", "Hz"),
                                      "left": ("Relative bin power", "dB")})
        graph.setYRange(-95, 0)
        self.trace = graph.plot(pen=pg.mkPen("#53cdf2", width=2))
        layout.addWidget(graph)
        self.status = QtWidgets.QLabel()
        layout.addWidget(self.status)
        tx = QtWidgets.QCheckBox("Synthetic TX at 10 kHz")
        tx.setChecked(True)
        tx.toggled.connect(self.set_tx)
        layout.addWidget(tx)
        scan = QtWidgets.QPushButton("SCAN")
        scan.clicked.connect(lambda checked=False: self.world.receiver.scan())
        layout.addWidget(scan)
        self.timer = QtCore.QTimer(self)
        self.timer.setTimerType(QtCore.Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.step)
        self.timer.start(round(BLOCK_SECONDS * 1000))

    def set_tx(self, enabled):
        self.world.transmitting = enabled

    def step(self):
        frequencies, power = self.world.step()
        self.trace.setData(frequencies, 10 * np.log10(np.maximum(power, 1e-12)))
        rx = self.world.receiver
        state = "LOCKED" if rx.locked else "SCANNING" if rx.scanning else "TUNED"
        squelch = "OPEN" if rx.locked else "CLOSED"
        self.status.setText(f"RX {rx.center / 1000:.1f} kHz | {state} | Squelch {squelch} "
                            f"| Simulated Rx level {rx.level_db:.1f} dB")

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)


def run_local():
    app = QtWidgets.QApplication([])
    window = LocalDashboard()
    window.show()
    return app.exec()
