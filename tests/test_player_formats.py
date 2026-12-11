"""Uji pemutaran FLAC dan OGG lewat QtMultimedia."""

from __future__ import annotations

import os

import numpy as np
import pytest
import soundfile as sf

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


def _write_tone(path, seconds: float = 1.0, sample_rate: int = 44100) -> None:
    t = np.arange(int(sample_rate * seconds)) / sample_rate
    tone = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    sf.write(str(path), tone, sample_rate)


def _play_and_measure(path, milliseconds: int = 1200) -> int:
    from PySide6.QtCore import QEventLoop, QTimer

    from src.output.GUI_AudioPlayer import AudioPlayer

    player = AudioPlayer()
    player.load(path)
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    player.play()
    loop.exec()
    position = player._player.position()
    error = player._player.errorString()
    player.stop()
    player.deleteLater()
    assert error == ""
    return position


@pytest.mark.parametrize(("fmt", "suffix"), [("FLAC", ".flac"), ("OGG", ".ogg")])
def test_playback_formats(qapp, tmp_path, fmt: str, suffix: str) -> None:
    path = tmp_path / f"tone{suffix}"
    _write_tone(path)

    position = _play_and_measure(path)

    # Bukti posisi maju: pemutaran benar-benar berjalan, bukan hanya load.
    assert position > 200
