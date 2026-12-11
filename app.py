"""Entry point aplikasi VoiceShift."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from config.CONFIG_Settings import APP_NAME, BASE_DIR, LOG_DIR, TEMP_DIR, THEME_PATH
from src.ui.GUI_MainWindow import MainWindow


def configure_logging() -> None:
    root = logging.getLogger()
    if getattr(root, "_voiceshift_configured", False):
        return

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    root.setLevel(logging.INFO)

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")

    file_handler = RotatingFileHandler(
        LOG_DIR / "app.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(formatter)

    root.addHandler(file_handler)
    root.addHandler(console_handler)
    root._voiceshift_configured = True  # type: ignore[attr-defined]


def load_theme(app: QApplication) -> None:
    try:
        app.setStyleSheet(THEME_PATH.read_text(encoding="utf-8"))
    except OSError as exc:
        logging.getLogger(__name__).warning("Stylesheet tidak dimuat: %s", exc)


def save_screenshot(window: MainWindow, name: str) -> None:
    target = BASE_DIR / "docs" / "evidence" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    ok = window.grab().save(str(target))
    print(f"[SMOKE] screenshot={'ok' if ok else 'gagal'} path={target}")


def cleanup_stale_temp(max_age_hours: int = 24) -> None:

    cutoff = time.time() - max_age_hours * 3600
    logger = logging.getLogger(__name__)
    for path in TEMP_DIR.glob("*.wav"):
        try:
            if path.name.startswith("proc_") or path.stat().st_mtime < cutoff:
                path.unlink()
                logger.info("Temp lama dihapus: %s", path.name)
        except OSError as exc:
            logger.warning("Gagal menghapus temp %s: %s", path, exc)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)

    parser = argparse.ArgumentParser(description="VoiceShift")
    parser.add_argument("--smoke-test", action="store_true", help="buka, screenshot, lalu tutup")
    parser.add_argument("--screenshot", default="smoke_window.png", help="nama file screenshot")
    args, qt_args = parser.parse_known_args(argv[1:])

    configure_logging()
    logger = logging.getLogger(__name__)
    logger.info("VoiceShift dimulai")
    cleanup_stale_temp()

    app = QApplication([argv[0], *qt_args])
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    load_theme(app)

    window = MainWindow()
    window.show()

    if args.smoke_test:
        QTimer.singleShot(900, lambda: save_screenshot(window, args.screenshot))
        QTimer.singleShot(1500, window.close)

    code = app.exec()
    logger.info("VoiceShift berhenti dengan kode %s", code)
    if args.smoke_test:
        print(f"[SMOKE] exit_code={code}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
