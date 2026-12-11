"""Audit offline: tidak ada akses jaringan saat runtime."""

from __future__ import annotations

import os
import socket
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

APP_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


def test_no_network_imports_in_app_code() -> None:
    forbidden = (
        "import requests",
        "from requests",
        "import urllib.request",
        "from urllib.request",
        "import http.client",
        "import socket",
        "from socket",
        "import httpx",
        "import aiohttp",
    )
    sources = [APP_ROOT / "app.py"]
    sources += sorted((APP_ROOT / "src").rglob("*.py"))
    sources += sorted((APP_ROOT / "config").rglob("*.py"))

    offenders = []
    for path in sources:
        text = path.read_text(encoding="utf-8")
        for token in forbidden:
            if token in text:
                offenders.append(f"{path.relative_to(APP_ROOT)}: {token}")
    assert offenders == []


def test_full_session_works_with_network_blocked(qapp, tmp_path, monkeypatch) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    import src.ui.CORE_Controllers as cb
    from src.ui.GUI_MainWindow import MainWindow

    def blocked(*_args, **_kwargs):
        raise AssertionError("Aplikasi mencoba membuka koneksi jaringan")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)

    source = tmp_path / "offline.wav"
    sr = 16000
    t = np.arange(sr) / sr
    sf.write(str(source), (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), sr)

    window = MainWindow()
    window.show()
    try:
        assert window.controller.load_file(str(source)) is True
        window.transform_panel.set_pitch(5)

        loop = QEventLoop()
        window.processing.processing_finished.connect(loop.quit)
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(loop.quit)
        timeout.start(60000)
        window.processing.process(5)
        loop.exec()
        timeout.stop()
        assert window.processing._result is not None

        target = tmp_path / "offline_out.wav"
        monkeypatch.setattr(
            cb.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), "WAV")
        )
        monkeypatch.setattr(cb.QMessageBox, "information", lambda *a, **k: None)
        window.transform_panel.output_bar.wav_button.click()

        assert target.exists()
        data, out_sr = sf.read(str(target), always_2d=True)
        assert out_sr == sr
        assert data.shape[0] == sr
    finally:
        window.close()
