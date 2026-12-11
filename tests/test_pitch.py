"""Uji pitch shifting."""

from __future__ import annotations

import numpy as np
import pytest

from src.analysis.ANALYSIS_PitchAutocorrelation import estimate_f0
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError
from src.processing.DSP_PitchShift import (
    estimate_median_f0,
    shift_pitch,
    shift_pitch_to_target,
)


def tone(freq: float = 220.0, seconds: float = 1.0, sr: int = 16000) -> AudioData:
    t = np.arange(int(sr * seconds)) / sr
    samples = (0.4 * np.sin(2 * np.pi * freq * t)).astype(np.float32)[:, None]
    return AudioData(samples=samples, sample_rate=sr, source="file")


def median_f0(audio: AudioData, fmax: float = 800.0) -> float:
    _, f0 = estimate_f0(audio.samples, audio.sample_rate, fmax=fmax)
    voiced = f0[f0 > 0]
    assert voiced.size > 0
    return float(np.median(voiced))


def test_zero_semitone_is_identity() -> None:
    audio = tone()
    result = shift_pitch(audio, 0)
    assert np.allclose(result.samples, audio.samples)
    assert result.samples is not audio.samples


def test_plus_twelve_doubles_frequency() -> None:
    audio = tone(220.0)
    result = shift_pitch(audio, 12)
    assert median_f0(result) == pytest.approx(440.0, rel=0.03)


def test_minus_twelve_halves_frequency() -> None:
    audio = tone(220.0)
    result = shift_pitch(audio, -12)
    assert median_f0(result) == pytest.approx(110.0, rel=0.03)


def test_plus_five_ratio() -> None:
    audio = tone(220.0)
    result = shift_pitch(audio, 5)
    expected = 220.0 * 2 ** (5 / 12)
    assert median_f0(result) == pytest.approx(expected, rel=0.03)


def test_duration_preserved() -> None:
    audio = tone(seconds=0.7)
    for semitones in (-12, -5, 0, 5, 12):
        result = shift_pitch(audio, semitones)
        assert result.samples.shape[0] == audio.samples.shape[0]
        assert result.duration == pytest.approx(audio.duration, abs=1e-9)


def test_stereo_shape_preserved() -> None:
    t = np.arange(16000) / 16000
    left = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    right = (0.3 * np.sin(2 * np.pi * 330 * t)).astype(np.float32)
    audio = AudioData(
        samples=np.column_stack([left, right]), sample_rate=16000, source="file"
    )
    result = shift_pitch(audio, 4)
    assert result.channels == 2
    assert result.samples.shape == audio.samples.shape
    assert np.isfinite(result.samples).all()


def test_out_of_range_rejected() -> None:
    audio = tone(seconds=0.2)
    with pytest.raises(ProcessingError, match="di luar rentang"):
        shift_pitch(audio, 13)
    with pytest.raises(ProcessingError, match="di luar rentang"):
        shift_pitch(audio, -13)


def test_short_signal_safe() -> None:
    audio = tone(seconds=0.05)  # 800 sampel < n_fft
    result = shift_pitch(audio, 7)
    assert result.samples.shape[0] == audio.samples.shape[0]
    assert np.isfinite(result.samples).all()


def test_peak_guard() -> None:
    audio = tone(seconds=0.5)
    audio = AudioData(
        samples=np.clip(audio.samples * 2.4, -1.0, 1.0),
        sample_rate=audio.sample_rate,
        source="file",
    )
    result = shift_pitch(audio, 12)
    assert float(np.max(np.abs(result.samples))) <= 0.999


def test_source_metadata_preserved() -> None:
    audio = tone(seconds=0.2)
    result = shift_pitch(audio, 3)
    assert result.sample_rate == audio.sample_rate
    assert result.source == audio.source


def test_estimate_median_f0_on_tone() -> None:
    assert estimate_median_f0(tone(220.0)) == pytest.approx(220.0, rel=0.03)


def test_estimate_median_f0_silence_returns_none() -> None:
    silent = AudioData(
        samples=np.zeros((16000, 1), dtype=np.float32), sample_rate=16000, source="file"
    )
    assert estimate_median_f0(silent) is None


def test_target_f0_reaches_target() -> None:
    audio = tone(200.0)
    result, semitone, input_f0 = shift_pitch_to_target(audio, 400.0)
    assert input_f0 == pytest.approx(200.0, rel=0.03)
    assert semitone == pytest.approx(12.0, abs=0.4)
    assert median_f0(result) == pytest.approx(400.0, rel=0.03)


def test_target_f0_equal_input_is_identity() -> None:
    audio = tone(220.0)
    result, semitone, _ = shift_pitch_to_target(audio, 220.0)
    assert semitone == pytest.approx(0.0, abs=0.3)
    assert np.allclose(result.samples, audio.samples, atol=1e-6)


def test_target_f0_clamps_extreme_shift() -> None:
    audio = tone(100.0)
    result, semitone, _ = shift_pitch_to_target(audio, 450.0)
    assert semitone == pytest.approx(18.0, abs=1e-6)
    assert median_f0(result) < 450.0


def test_target_f0_invalid_target_rejected() -> None:
    with pytest.raises(ProcessingError):
        shift_pitch_to_target(tone(), 20.0)
    with pytest.raises(ProcessingError):
        shift_pitch_to_target(tone(), 600.0)


def test_target_f0_silence_rejected() -> None:
    silent = AudioData(
        samples=np.zeros((16000, 1), dtype=np.float32), sample_rate=16000, source="file"
    )
    with pytest.raises(ProcessingError):
        shift_pitch_to_target(silent, 300.0)

