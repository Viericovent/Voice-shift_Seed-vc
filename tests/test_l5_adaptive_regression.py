"""Regresi L5 untuk stage adaptive: noise, clipping, proses berulang, export."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
import soundfile as sf

from src.core.CORE_AudioData import AudioData
from src.pipeline.CORE_AudioPipeline import ProcessParams, process_audio

SR = 48000


def tone(seconds: float = 2.0, freq: float = 220.0, amplitude: float = 0.3) -> AudioData:
    t = np.arange(int(SR * seconds)) / SR
    samples = (amplitude * np.sin(2 * np.pi * freq * t)).astype(np.float32)
    return AudioData(samples[:, None], SR, "synthetic")


def noisy_clipped(seconds: float = 2.0) -> AudioData:
    rng = np.random.default_rng(7)
    t = np.arange(int(SR * seconds)) / SR
    tone_signal = 0.9 * np.sin(2 * np.pi * 180 * t)
    noise = 0.03 * rng.standard_normal(t.size)
    samples = np.clip(tone_signal + noise, -1.0, 1.0).astype(np.float32)
    return AudioData(samples[:, None], SR, "synthetic")


def adaptive_params(strength: float) -> ProcessParams:
    return ProcessParams(
        target_f0_hz=320.0,
        formant_ratio=1.10,
        timbre_tilt_db_per_oct=4.0,
        compression_amount=0.85,
        adaptive_profile="furina",
        adaptive_strength=strength,
    )


def test_noisy_clipped_input_stays_finite_and_limited() -> None:
    audio = noisy_clipped()
    result = process_audio(audio, adaptive_params(1.0))
    assert result.audio.duration == pytest.approx(audio.duration, abs=1e-6)
    assert np.all(np.isfinite(result.audio.samples))
    peak = float(np.max(np.abs(result.audio.samples)))
    assert peak <= 10 ** (-1.0 / 20.0) + 1e-3
    assert any(note.startswith("Adaptive 100%") for note in result.notes)


def test_repeated_adaptive_processing_is_stable() -> None:
    audio = tone()
    strengths = (0.0, 0.5, 1.0, 0.5, 0.0)
    outputs = []
    for strength in strengths:
        result = process_audio(audio, adaptive_params(strength))
        assert result.audio.samples.shape == audio.samples.shape
        assert np.all(np.isfinite(result.audio.samples))
        peak = float(np.max(np.abs(result.audio.samples)))
        assert peak <= 10 ** (-1.0 / 20.0) + 1e-3
        outputs.append(result.audio.samples.copy())
    assert np.array_equal(outputs[0], outputs[-1])


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


def write_tone(path, seconds: float = 2.0) -> None:
    t = np.arange(int(SR * seconds)) / SR
    data = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    sf.write(str(path), data, SR)


def test_adaptive_ui_export_then_stale(qapp, tmp_path, monkeypatch) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    import src.ui.CORE_Controllers as cb
    from src.ui.GUI_MainWindow import MainWindow

    source = tmp_path / "sumber_adaptive.wav"
    write_tone(source)

    window = MainWindow()
    window.show()
    try:
        assert window.controller.load_file(str(source)) is True
        window.transform_panel.preset_bar.select_name("Furina")
        assert window.transform_panel.character.adaptive_profile == "furina"
        assert window.transform_panel.character.adaptive_strength == pytest.approx(1.0)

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
        bar = window.transform_panel.output_bar
        assert bar.wav_button.isEnabled() is True

        target = tmp_path / "hasil_adaptive.wav"
        monkeypatch.setattr(
            cb.QFileDialog,
            "getSaveFileName",
            lambda *a, **k: (str(target), "Audio WAV (*.wav)"),
        )
        monkeypatch.setattr(cb.QMessageBox, "information", lambda *a, **k: None)
        bar.wav_button.click()

        assert target.exists()
        data, sample_rate = sf.read(str(target), always_2d=True)
        assert sample_rate == SR
        assert data.shape[0] == int(SR * 2.0)
        assert float(np.max(np.abs(data))) == pytest.approx(0.891, abs=0.01)

        window.transform_panel.character.adaptive_slider.setValue(50)
        assert "berubah" in window.transform_panel.status_label.text()
        assert bar.wav_button.isEnabled() is False
        assert bar.flac_button.isEnabled() is False
    finally:
        window.close()
