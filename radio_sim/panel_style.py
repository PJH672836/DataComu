"""Shared instrument-panel palette and live indicators."""
import os
from pathlib import Path
from PySide6 import QtGui, QtWidgets


def ensure_fonts():
    """Qt offscreen may not enumerate Windows fonts; use installed system files.

    Fonts are loaded locally, never copied into the distribution.
    """
    app = QtWidgets.QApplication.instance()
    if app is None or app.property("radioFontsReady"):
        return
    directory = Path(os.environ.get("SystemRoot", "C:/Windows")) / "Fonts"
    for name in ("malgun.ttf", "segoeui.ttf", "consola.ttf"):
        path = directory / name
        if path.is_file():
            QtGui.QFontDatabase.addApplicationFont(str(path))
    if "Malgun Gothic" in QtGui.QFontDatabase.families():
        app.setFont(QtGui.QFont("Malgun Gothic", 10))
    app.setProperty("radioFontsReady", True)

PALETTE = """
QWidget { background: #111920; color: #e3edf2; font: 10pt 'Malgun Gothic'; }
QFrame#surface, QGroupBox { background: #18242e; border: 1px solid #304451; border-radius: 6px; }
QGroupBox { margin-top: 13px; padding-top: 12px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #a7bdca; }
QLabel { background: transparent; }
QLabel#eyebrow { color: #a9c3d0; font-weight: 700; }
QLabel#frequency { color: #a6ecf6; font: 700 29pt 'Consolas'; }
QLabel#readout { color: #c0d9e4; font: 11pt 'Malgun Gothic'; }
QLabel#error { color: #ff8c8c; }
QLabel#lamp { color: #9ab1bf; background: #202e39; border-radius: 4px; padding: 4px 7px; }
QLabel#lamp[lit="true"] { background: #16433c; color: #b5f7df; }
QLabel#lamp[lit="true"][warn="true"] { background: #66382b; color: #ffe1bd; }
QLineEdit, QAbstractSpinBox, QComboBox, QPlainTextEdit, QTableWidget {
    background: #0e171e; border: 1px solid #3a5261; padding: 3px; border-radius: 3px;
}
QHeaderView::section { background: #243542; color: #b7cdd8; padding: 5px; border: 0; }
QPushButton { background: #263a48; border: 1px solid #496575; border-radius: 4px; padding: 8px 12px; min-height: 22px; }
QTabWidget::pane { border: 1px solid #304451; border-radius: 6px; }
QTabBar::tab { background: #202e39; padding: 10px 22px; color: #a9c3d0; }
QTabBar::tab:selected { background: #234f60; color: #e3f7ff; }
QToolButton { color: #a9c3d0; padding: 6px; }
QPushButton:hover { background: #345366; }
QPushButton:focus { border-color: #a6ecf6; }
QPushButton:pressed { background: #152833; }
QPushButton:disabled { color: #81939d; border-color: #34444f; background: #202c35; }
QPushButton#ptt { background: #74372c; border-color: #c7765e; font-size: 13pt; font-weight: 700; min-height: 64px; }
QPushButton#ptt:pressed { background: #a84e37; }
QPushButton#ptt:disabled { background: #342c2d; border-color: #554148; }
"""


def label(text, role):
    widget = QtWidgets.QLabel(text)
    widget.setObjectName(role)
    return widget


def lamp(text, warning=False):
    widget = label(text, "lamp")
    widget.setProperty("warn", warning)
    return widget


def set_lamp(widget, lit):
    if widget.property("lit") != lit:
        widget.setProperty("lit", lit)
        widget.style().unpolish(widget)
        widget.style().polish(widget)

