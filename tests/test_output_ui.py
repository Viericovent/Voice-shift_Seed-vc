"""Uji output bar: status tombol simpan dan ekspor dari UI."""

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


def write_tone(path, seconds: float = 0.5, sample_rate: int = 16000) -> None:
    t = np.arange(int(sample_rate * seconds)) / sample_rate
    sf.write(str(path), (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), sample_rate)


@pytest.fixture()
def processed_window(qapp, tmp_path):
    from PySide6.QtCore import QEventLoop, QTimer

    from src.ui.GUI_MainWindow import MainWindow

    source = tmp_path / "sumber.wav"
    write_tone(source)

    window = MainWindow()
    window.show()
    assert window.controller.load_file(str(source)) is True

    loop = QEventLoop()
    window.processing.processing_finished.connect(loop.quit)
    timeout = QTimer()
    timeout.setSingleShot(True)
    timeout.timeout.connect(loop.quit)
    timeout.start(60000)
    window.processing.process(0)
    loop.exec()
    timeout.stop()
    assert window.processing._result is not None

    yield window, tmp_path

    window.close()


def test_output_buttons_disabled_before_process(qapp) -> None:
    from src.ui.GUI_MainWindow import MainWindow

    window = MainWindow()
    window.show()
    try:
        assert window.transform_panel.output_bar.wav_button.isEnabled() is False
        assert window.transform_panel.output_bar.flac_button.isEnabled() is False
        assert window.transform_panel.output_bar.info.text() == "Belum ada hasil"
    finally:
        window.close()


def test_output_enabled_after_process(processed_window) -> None:
    window, _tmp = processed_window
    bar = window.transform_panel.output_bar
    assert bar.wav_button.isEnabled() is True
    assert bar.flac_button.isEnabled() is True
    assert "peak" in bar.info.text()
    assert "16.000 Hz" in bar.info.text()


def test_output_disabled_when_stale(processed_window) -> None:
    window, _tmp = processed_window
    window.transform_panel.set_pitch(3)
    bar = window.transform_panel.output_bar
    assert bar.wav_button.isEnabled() is False
    assert bar.flac_button.isEnabled() is False
    assert "proses ulang" in bar.info.text().lower()


def test_export_wav_from_ui(processed_window, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb

    window, tmp = processed_window
    target = tmp / "keluaran.wav"
    monkeypatch.setattr(
        cb.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), "Audio WAV (*.wav)")
    )
    monkeypatch.setattr(cb.QMessageBox, "information", lambda *a, **k: None)

    window.transform_panel.output_bar.wav_button.click()

    assert target.exists()
    data, sr = sf.read(str(target), always_2d=True)
    assert sr == 16000
    assert data.shape[0] == 8000
    assert float(np.max(np.abs(data))) == pytest.approx(0.891, abs=0.01)


def test_export_flac_from_ui(processed_window, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb

    window, tmp = processed_window
    target = tmp / "keluaran.flac"
    monkeypatch.setattr(
        cb.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), "Audio FLAC (*.flac)")
    )
    monkeypatch.setattr(cb.QMessageBox, "information", lambda *a, **k: None)

    window.transform_panel.output_bar.flac_button.click()

    assert target.exists()
    info = sf.info(str(target))
    assert info.format == "FLAC"
    assert info.samplerate == 16000


def test_export_cancelled_does_nothing(processed_window, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb

    window, tmp = processed_window
    monkeypatch.setattr(cb.QFileDialog, "getSaveFileName", lambda *a, **k: ("", ""))

    window.transform_panel.output_bar.wav_button.click()
    assert list(tmp.glob("*.wav")) == [tmp / "sumber.wav"]


def test_export_stale_warns(processed_window, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb

    window, _tmp = processed_window
    messages: list[str] = []
    monkeypatch.setattr(cb.QMessageBox, "warning", lambda *a, **k: messages.append(a[2]))
    called: list[bool] = []
    monkeypatch.setattr(
        cb.QFileDialog, "getSaveFileName", lambda *a, **k: called.append(True) or ("", "")
    )

    window.transform_panel.set_pitch(4)
    assert window.transform_panel.output_bar.wav_button.isEnabled() is False

    window.processing._export("wav")

    assert called == []
    assert messages and "Proses ulang" in messages[0]


def test_export_declined_overwrite_keeps_file(processed_window, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb
    from PySide6.QtWidgets import QMessageBox

    window, tmp = processed_window
    target = tmp / "sudah_ada.wav"
    target.write_bytes(b"lama")

    monkeypatch.setattr(
        cb.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), "WAV")
    )
    monkeypatch.setattr(
        cb.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.No
    )

    window.transform_panel.output_bar.wav_button.click()
    assert target.read_bytes() == b"lama"


def test_export_confirmed_overwrite_writes_file(processed_window, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb
    from PySide6.QtWidgets import QMessageBox

    window, tmp = processed_window
    target = tmp / "timpa.wav"
    target.write_bytes(b"lama")

    monkeypatch.setattr(
        cb.QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), "WAV")
    )
    monkeypatch.setattr(
        cb.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(cb.QMessageBox, "information", lambda *a, **k: None)

    window.transform_panel.output_bar.wav_button.click()

    info = sf.info(str(target))
    assert info.samplerate == 16000
    assert info.frames == 8000
