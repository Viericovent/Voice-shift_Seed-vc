"""Uji panel transformasi dan alur proses di UI."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
import soundfile as sf

from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def write_tone(path, seconds: float = 0.5, sample_rate: int = 16000) -> None:
    t = np.arange(int(sample_rate * seconds)) / sample_rate
    data = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    sf.write(str(path), data, sample_rate)


def test_transform_panel_defaults_and_reset(qapp) -> None:
    from src.output.GUI_AudioPlayer import AudioPlayer
    from src.ui.GUI_TransformControls import TransformPanel

    panel = TransformPanel(AudioPlayer())
    assert panel.slider.minimum() == -12
    assert panel.slider.maximum() == 12
    assert panel.pitch == 0
    assert panel.value_label.text() == "0 st"

    panel.set_pitch(5)
    assert panel.value_label.text() == "+5 st"

    panel.reset_button.click()
    assert panel.pitch == 0
    assert panel.value_label.text() == "0 st"


def test_processing_updates_result_and_stale(qapp, tmp_path) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    from src.ui.GUI_MainWindow import MainWindow

    path = tmp_path / "proses.wav"
    write_tone(path)

    window = MainWindow()
    window.show()
    try:
        assert window.controller.load_file(str(path)) is True
        window.transform_panel.set_pitch(12)

        # QSignalSpy.wait()/QTest.qWait() tidak memproses slot queued dari
        # worker thread di PySide6 6.12; pakai event loop sungguhan.
        loop = QEventLoop()
        window.processing.processing_finished.connect(loop.quit)
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(loop.quit)
        timeout.start(60000)
        window.processing.process(12)
        loop.exec()
        timeout.stop()

        assert window.processing._result is not None, "pemrosesan tidak selesai"
        assert window.visualization._processed is not None
        assert "Selesai" in window.transform_panel.status_label.text()
        assert window.transform_panel.player_bar.play_button.isEnabled() is True

        window.transform_panel.set_pitch(5)
        assert "berubah" in window.transform_panel.status_label.text()
    finally:
        window.close()


def test_processing_with_lumine_preset_uses_target_f0(qapp, tmp_path) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    from src.analysis.ANALYSIS_PitchAutocorrelation import estimate_f0
    from src.ui.GUI_MainWindow import MainWindow

    path = tmp_path / "lumine.wav"
    write_tone(path, seconds=0.8)

    window = MainWindow()
    window.show()
    try:
        assert window.controller.load_file(str(path)) is True
        window.transform_panel.preset_bar.select_name("Lumine")
        assert window.transform_panel.slider.isEnabled() is False

        loop = QEventLoop()
        window.processing.processing_finished.connect(loop.quit)
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(loop.quit)
        timeout.start(60000)
        window.processing.process(0)
        loop.exec()
        timeout.stop()

        result = window.processing._result
        assert result is not None
        assert result.input_f0_hz == pytest.approx(220.0, rel=0.05)
        assert result.applied_pitch_semitone == pytest.approx(6.6, abs=0.5)
        _, f0 = estimate_f0(result.audio.samples, result.audio.sample_rate, fmax=800)
        voiced = f0[f0 > 0]
        assert float(np.median(voiced)) == pytest.approx(322.0, rel=0.04)
        assert "target 322 Hz" in window.transform_panel.status_label.text()
    finally:
        window.close()


def test_unlink_with_retry_removes_file(tmp_path) -> None:
    from src.ui.CORE_Controllers import _unlink_with_retry

    path = tmp_path / "sisa.wav"
    path.write_bytes(b"x")
    assert _unlink_with_retry(path) is True
    assert not path.exists()
    assert _unlink_with_retry(path) is True


def test_startup_cleanup_removes_processed_temp(tmp_path, monkeypatch) -> None:
    import app as app_module

    monkeypatch.setattr(app_module, "TEMP_DIR", tmp_path)
    fresh_proc = tmp_path / "proc_20260101_000000.wav"
    fresh_proc.write_bytes(b"x")
    old_rec = tmp_path / "rec_20200101_000000.wav"
    old_rec.write_bytes(b"x")
    os.utime(old_rec, (0, 0))
    new_rec = tmp_path / "rec_20260101_000000.wav"
    new_rec.write_bytes(b"x")

    app_module.cleanup_stale_temp()

    assert not fresh_proc.exists()
    assert not old_rec.exists()
    assert new_rec.exists()


def test_eq_panel_defaults_and_reset(qapp) -> None:
    from src.output.GUI_AudioPlayer import AudioPlayer
    from src.ui.GUI_TransformControls import TransformPanel

    panel = TransformPanel(AudioPlayer())
    assert panel.eq_gains == (0.0, 0.0, 0.0, 0.0, 0.0)
    assert panel.hpf_enabled is False
    assert panel.brightness_db == 0.0

    panel.eq.sliders[2].setValue(6)
    panel.eq.hpf_check.setChecked(True)
    panel.brightness_slider.setValue(3)

    assert panel.eq_gains[2] == 6.0
    assert panel.hpf_enabled is True
    assert panel.brightness_db == 1.5
    assert panel.eq.value_labels[2].text() == "+6.0 dB"
    assert panel.brightness_label.text() == "+1.5 dB"

    panel.reset()
    assert panel.eq_gains == (0.0, 0.0, 0.0, 0.0, 0.0)
    assert panel.hpf_enabled is False
    assert panel.brightness_db == 0.0
    assert panel.pitch == 0
    assert panel.eq.value_labels[2].text() == "0.0 dB"


def test_process_uses_panel_params(qapp, tmp_path, monkeypatch) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    import src.ui.CORE_Controllers as cb
    from src.pipeline.CORE_AudioPipeline import ProcessResult
    from src.ui.GUI_MainWindow import MainWindow

    captured: dict = {}

    def fake_process(audio, params):
        captured["params"] = params
        return ProcessResult(audio=audio, notes=())

    monkeypatch.setattr(cb, "process_audio", fake_process)

    path = tmp_path / "params.wav"
    write_tone(path)

    window = MainWindow()
    window.show()
    try:
        assert window.controller.load_file(str(path)) is True
        window.transform_panel.set_pitch(4)
        window.transform_panel.eq.sliders[1].setValue(-6)
        window.transform_panel.brightness_slider.setValue(3)
        window.transform_panel.eq.hpf_check.setChecked(True)
        noise = window.transform_panel.noise_reduction_combo
        noise.setCurrentIndex(noise.findData(0.5))

        loop = QEventLoop()
        window.processing.processing_finished.connect(loop.quit)
        timeout = QTimer()
        timeout.setSingleShot(True)
        timeout.timeout.connect(loop.quit)
        timeout.start(20000)
        window.processing.process(4)
        loop.exec()
        timeout.stop()

        params = captured["params"]
        assert params.pitch_semitone == 4
        assert params.eq_gains_db[1] == -6.0
        assert params.brightness_db == 1.5
        assert params.hpf_enabled is True
        assert params.nr_enabled is True
        assert params.nr_strength == 0.5
    finally:
        window.close()


def test_eq_change_marks_result_stale(qapp, tmp_path) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    from src.ui.GUI_MainWindow import MainWindow

    path = tmp_path / "stale.wav"
    write_tone(path)

    window = MainWindow()
    window.show()
    try:
        assert window.controller.load_file(str(path)) is True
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

        window.transform_panel.eq.sliders[0].setValue(3)
        assert "berubah" in window.transform_panel.status_label.text()
    finally:
        window.close()
