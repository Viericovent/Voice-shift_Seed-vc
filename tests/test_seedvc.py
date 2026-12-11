"""Jalur UI Seed-VC, termasuk invalidasi hasil saat karakter berubah."""

import os
from threading import Event

import numpy as np
import pytest
import soundfile as sf
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError
from src.pipeline.CORE_AudioPipeline import ProcessResult
from src.processing import VC_SeedVC as seedvc

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_seedvc_missing_runtime(tmp_path, monkeypatch):
    audio = AudioData(np.ones((1000, 1), dtype=np.float32), 16000, "file")
    monkeypatch.setattr(seedvc, "RUNTIME", tmp_path)
    with pytest.raises(ProcessingError, match="Runtime Seed-VC"):
        seedvc.convert_character(audio, "furina", Event())


@pytest.mark.parametrize("strength", [0.0, 0.5])
@pytest.mark.parametrize("hybrid", [False, True])
def test_engine_uses_selected_noise_reduction(tmp_path, monkeypatch, strength, hybrid):
    import src.ui.CORE_Controllers as callbacks
    from src.ui.GUI_MainWindow import MainWindow

    app = QApplication.instance() or QApplication([])
    source = tmp_path / "source.wav"
    sf.write(source, np.sin(np.arange(16000) * 0.1) * 0.5, 16000)
    window = MainWindow()
    try:
        assert window.controller.load_file(source)
        panel = window.transform_panel
        panel.preset_bar.select_name("Lumine")
        mode = "hybrid_furina" if hybrid else "furina"
        panel.engine_combo.setCurrentIndex(panel.engine_combo.findData(mode))
        panel.noise_reduction_combo.setCurrentIndex(panel.noise_reduction_combo.findData(strength))
        assert panel.dsp_controls.isHidden()
        captured = []

        def convert(audio, character, cancel, *, hybrid):
            captured.append((audio, character, hybrid))
            return ProcessResult(audio, notes=("Seed-VC V2 Furina",))

        monkeypatch.setattr(callbacks, "convert_character", convert)
        loop = QEventLoop()
        window.processing.processing_finished.connect(loop.quit)
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(loop.quit)
        timer.start(10000)
        panel.process_button.click()
        loop.exec()
        timer.stop()
        app.processEvents()
        assert len(captured) == 1
        original = window.controller.audio
        if strength:
            prepared = callbacks.preprocess(original, nr_enabled=True, nr_strength=strength).audio
            np.testing.assert_array_equal(captured[0][0].samples, prepared.samples)
            assert not np.array_equal(captured[0][0].samples, original.samples)
        else:
            assert captured[0][0] is original
        assert captured[0][1] == "furina"
        assert captured[0][2] == hybrid
        assert panel.output_bar.wav_button.isEnabled()
        assert "Furina" in panel.status_label.text()
        panel.noise_reduction_combo.setCurrentIndex(panel.noise_reduction_combo.findData(0.25))
        assert not panel.output_bar.wav_button.isEnabled()
        panel.engine_combo.setCurrentIndex(panel.engine_combo.findData("lumine"))
        assert not panel.output_bar.wav_button.isEnabled()
        panel.engine_combo.setCurrentIndex(0)
        assert not panel.dsp_controls.isHidden()
        assert panel.preset_bar.current_preset().name == "Lumine"
    finally:
        window.close()


def test_deesser_attenuates_high_band_and_leaves_low_tone():
    from src.processing.DSP_DeEsser import deess

    sr = 22050
    t = np.arange(sr) / sr
    low = (0.2 * np.sin(2 * np.pi * 200 * t)).astype(np.float32)
    high = (0.3 * np.sin(2 * np.pi * 6500 * t)).astype(np.float32)
    dry = AudioData(low[:, None], sr, "file")
    mixed = AudioData((low + high)[:, None], sr, "file")
    assert deess(dry) is dry
    wet = deess(mixed)
    assert wet.samples.shape == mixed.samples.shape
    assert wet.sample_rate == sr
    central = slice(1024, -1024)
    for reference, gain in ((low, 1.0), (high, 10 ** (-3 / 20))):
        basis = reference[central]
        measured = np.dot(wet.samples[central, 0], basis) / np.dot(basis, basis)
        assert measured == pytest.approx(gain, abs=0.02)
