"""Uji integrasi UI input tanpa interaksi mouse."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
import soundfile as sf

from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def write_tone(path, seconds: float = 0.5, sample_rate: int = 16000) -> None:
    t = np.arange(int(sample_rate * seconds)) / sample_rate
    data = (0.25 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    sf.write(str(path), data, sample_rate)


def test_load_file_sets_ready_state(qapp, tmp_path) -> None:
    from src.ui.CORE_Controllers import InputState
    from src.ui.GUI_MainWindow import MainWindow

    path = tmp_path / "contoh.wav"
    write_tone(path)

    window = MainWindow()
    try:
        assert window.controller.load_file(str(path)) is True
        assert window.controller.state == InputState.READY
        assert window.controller.audio is not None
        assert "contoh.wav" in window.view.source_meta.text()
        assert "16.000 Hz" in window.view.source_meta.text()
        assert "1 (mono)" in window.view.source_meta.text()
        assert window.status_label.text() == "Status: Input siap"
        assert window.visualization.has_audio is True
    finally:
        window.close()


def test_initial_state_is_idle(qapp) -> None:
    from src.ui.CORE_Controllers import InputState
    from src.ui.GUI_MainWindow import MainWindow

    window = MainWindow()
    try:
        assert window.controller.state == InputState.IDLE
        assert window.view.player_bar.play_button.isEnabled() is False
        assert window.view.record_button.isEnabled() is True
    finally:
        window.close()


def test_drop_zone_loads_local_file(qapp, tmp_path) -> None:
    from src.ui.CORE_Controllers import InputState
    from src.ui.GUI_MainWindow import MainWindow

    path = tmp_path / "drop.wav"
    write_tone(path)

    window = MainWindow()
    try:
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        event = QDropEvent(
            QPointF(10, 10),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        window.view.drop_zone.dropEvent(event)
        assert window.controller.state == InputState.READY
        assert window.controller.audio is not None
        assert window.controller.audio.source_path == path
    finally:
        window.close()


def test_no_input_device_disables_recording(qapp, monkeypatch) -> None:
    import src.ui.CORE_Controllers as callbacks
    from src.ui.GUI_MainWindow import MainWindow

    monkeypatch.setattr(callbacks, "list_input_devices", lambda: [])

    window = MainWindow()
    try:
        assert window.view.device_combo.count() == 0
        assert window.view.record_button.isEnabled() is False
    finally:
        window.close()
