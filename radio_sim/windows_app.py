"""File logging and startup diagnostics for the two windowed Windows bundles."""
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys


def run(name, main):
    from PySide6.QtWidgets import QApplication, QMessageBox

    local_data = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    directory = local_data / "VirtualWalkieTalkie" / "logs"
    try:
        directory.mkdir(parents=True, exist_ok=True)
        log_path = directory / f"{name}-{os.getpid()}.log"
        handler = RotatingFileHandler(log_path, maxBytes=512_000, backupCount=1, encoding="utf-8")
        logging.basicConfig(
            handlers=[handler], level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s %(message)s",
        )
    except OSError as exc:
        app = QApplication.instance() or QApplication([])
        QMessageBox.critical(None, name, f"Could not open the log folder:\n{directory}\n\n{exc}")
        return 1

    def report_exception(exc_type, error, traceback):
        logging.error("Unhandled application error", exc_info=(exc_type, error, traceback))

    sys.excepthook = report_exception
    if "--gui" not in sys.argv[1:]:
        sys.argv.insert(1, "--gui")
    try:
        logging.info("Starting %s", name)
        return main()
    except Exception:
        logging.exception("Unable to start %s", name)
        app = QApplication.instance() or QApplication([])
        QMessageBox.critical(None, name, f"Startup failed. See the log file:\n{log_path}")
        return 1
