"""Uji panel visualisasi."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from PySide6.QtWidgets import QApplication

from src.core.CORE_AudioData import AudioData


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def make_audio(seconds: float = 0.5, sample_rate: int = 16000) -> AudioData:
    t = np.arange(int(sample_rate * seconds)) / sample_rate
    samples = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)[:, None]
    return AudioData(samples=samples, sample_rate=sample_rate, source="file")


def test_panel_has_pitch_tab_and_empty_state(qapp) -> None:
    from src.ui.GUI_AudioAnalysis import VisualizationPanel

    panel = VisualizationPanel()
    assert panel.tabs.count() == 5
    assert panel.tabs.tabText(4) == "Kontur Pitch"
    assert panel.has_audio is False


def test_show_audio_draws_all_views(qapp) -> None:
    from src.ui.GUI_AudioAnalysis import VisualizationPanel

    panel = VisualizationPanel()
    panel.show_audio(make_audio())

    assert panel.has_audio is True
    assert len(panel._ax_wave.lines) >= 2
    assert len(panel._ax_fft.lines) >= 1
    assert len(panel._ax_spec.images) == 1
    assert len(panel._ax_cmp.lines) >= 2


def test_processed_comparison_adds_series(qapp) -> None:
    from src.ui.GUI_AudioAnalysis import VisualizationPanel

    panel = VisualizationPanel()
    original = make_audio()
    panel.show_audio(original)
    before = len(panel._ax_cmp.lines)

    panel.set_processed(make_audio(seconds=0.6, sample_rate=22050))
    assert len(panel._ax_cmp.lines) == before + 2
    assert panel._ax_cmp.get_legend() is not None
    assert [line.get_label() for line in panel._ax_fft.lines] == ["Asli", "Hasil"]
    assert panel._ax_fft.get_xlim()[1] == 11025

    original_spec, result_spec = panel._fig_spec.axes
    assert [ax.get_title(loc="left") for ax in (original_spec, result_spec)] == ["Asli", "Hasil"]
    assert original_spec.get_xlim() == result_spec.get_xlim() == (0, 0.6)
    assert original_spec.get_ylim() == result_spec.get_ylim()
    assert original_spec.images[0].get_clim() == result_spec.images[0].get_clim()

    panel.show_audio(make_audio())
    assert len(panel._ax_fft.lines) == 1
    assert panel._fig_spec.axes == [original_spec]


def test_clear_resets_state(qapp) -> None:
    from src.ui.GUI_AudioAnalysis import VisualizationPanel

    panel = VisualizationPanel()
    panel.show_audio(make_audio())
    panel.clear()
    assert panel.has_audio is False


def test_pitch_overlay_tracks_audio_and_leaves_silence_blank(qapp):
    from src.ui.GUI_AudioAnalysis import VisualizationPanel

    panel = VisualizationPanel()
    source = make_audio(seconds=1.5, sample_rate=16000)
    source.samples[5600:12800] = 0
    result = make_audio(seconds=1.5, sample_rate=22050)
    result.samples[:] = (0.3 * np.sin(2 * np.pi * 220 * np.arange(result.n_samples)
                                    / result.sample_rate))[:, None]
    panel.show_audio(source)
    panel.set_processed(result)
    assert panel._pitch_cache == [None, None]
    panel.tabs.setCurrentIndex(4)
    original, processed = panel._ax_pitch.lines
    assert [original.get_label(), processed.get_label()] == ["Asli", "Hasil"]
    assert np.nanmedian(original.get_ydata()) == pytest.approx(440, abs=6)
    assert np.nanmedian(processed.get_ydata()) == pytest.approx(220, abs=4)
    times = original.get_xdata()
    assert np.isnan(original.get_ydata()[(times >= .45) & (times <= .7)]).all()
    panel.set_processed(None)
    assert [line.get_label() for line in panel._ax_pitch.lines] == ["Asli"]
    panel.clear()
    assert not panel._ax_pitch.lines
