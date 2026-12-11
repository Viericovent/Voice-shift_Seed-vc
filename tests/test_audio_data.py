"""Uji model AudioData."""

from __future__ import annotations

import numpy as np
import pytest

from src.core.CORE_AudioData import AudioData


def make_samples(n: int = 1600, channels: int = 1) -> np.ndarray:
    return np.zeros((n, channels), dtype=np.float32)


def test_mono_duration_and_channels() -> None:
    audio = AudioData(samples=make_samples(1600), sample_rate=16000, source="file")
    assert audio.channels == 1
    assert audio.duration == pytest.approx(0.1)
    assert audio.channel_label == "mono"


def test_stereo_shape_preserved() -> None:
    audio = AudioData(samples=make_samples(800, 2), sample_rate=8000, source="microphone")
    assert audio.samples.shape == (800, 2)
    assert audio.channel_label == "stereo"
    assert audio.duration == pytest.approx(0.1)


def test_reject_one_dimensional() -> None:
    with pytest.raises(ValueError):
        AudioData(samples=np.zeros(100, dtype=np.float32), sample_rate=8000, source="file")


def test_reject_wrong_dtype() -> None:
    with pytest.raises(ValueError):
        AudioData(samples=np.zeros((100, 1), dtype=np.int16), sample_rate=8000, source="file")


def test_reject_three_channels() -> None:
    with pytest.raises(ValueError):
        AudioData(samples=np.zeros((100, 3), dtype=np.float32), sample_rate=8000, source="file")


def test_reject_empty_audio() -> None:
    with pytest.raises(ValueError):
        AudioData(samples=np.zeros((0, 1), dtype=np.float32), sample_rate=8000, source="file")


def test_peak_and_silence_flags() -> None:
    silent = AudioData(samples=make_samples(100), sample_rate=8000, source="file")
    assert silent.peak == 0.0
    assert silent.is_silent is True

    loud = AudioData(
        samples=np.full((100, 1), 0.5, dtype=np.float32), sample_rate=8000, source="file"
    )
    assert loud.peak == pytest.approx(0.5)
    assert loud.is_silent is False


def test_to_mono_averages_channels() -> None:
    samples = np.column_stack(
        [np.full(10, 1.0, dtype=np.float32), np.full(10, -1.0, dtype=np.float32)]
    )
    audio = AudioData(samples=samples, sample_rate=8000, source="file")
    assert audio.to_mono().shape == (10,)
    assert np.allclose(audio.to_mono(), 0.0)
