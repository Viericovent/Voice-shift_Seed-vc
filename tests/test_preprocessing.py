"""Uji preprocessing dan noise reduction."""

from __future__ import annotations

import numpy as np
import pytest

from config.CONFIG_Settings import PREPROCESS_HEADROOM_DBFS
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import AudioValidationError
from src.processing.DSP_NoiseReduction import reduce_noise
from src.processing.AUDIO_Preprocessing import (
    normalize_headroom,
    preprocess,
    remove_dc_offset,
)


def sine(
    seconds: float = 1.0, sample_rate: int = 16000, amplitude: float = 0.3
) -> np.ndarray:
    t = np.arange(int(sample_rate * seconds)) / sample_rate
    return (amplitude * np.sin(2 * np.pi * 440 * t)).astype(np.float32)


def make_audio(samples: np.ndarray, sample_rate: int = 16000) -> AudioData:
    if samples.ndim == 1:
        samples = samples[:, None]
    return AudioData(samples=samples, sample_rate=sample_rate, source="file")


def test_dc_offset_removed() -> None:
    samples = sine(0.5) + 0.2
    cleaned, dc = remove_dc_offset(samples[:, None])
    assert dc == pytest.approx(0.2, abs=1e-3)
    assert abs(float(cleaned.mean())) < 1e-5


def test_headroom_sets_peak() -> None:
    samples = sine(0.5, amplitude=0.1)[:, None]
    normalized, gain_db = normalize_headroom(samples)
    target = 10 ** (PREPROCESS_HEADROOM_DBFS / 20)
    assert float(np.max(np.abs(normalized))) == pytest.approx(target, rel=1e-4)
    assert gain_db == pytest.approx(20 * np.log10(target / 0.1), rel=1e-3)


def test_silence_rejected() -> None:
    audio = make_audio(np.zeros(1600, dtype=np.float32))
    with pytest.raises(AudioValidationError, match="silent"):
        preprocess(audio)


def test_near_silence_rejected() -> None:
    audio = make_audio(np.full(1600, 1e-7, dtype=np.float32))
    with pytest.raises(AudioValidationError, match="silent"):
        preprocess(audio)


def test_nan_rejected() -> None:
    samples = sine(0.2)
    samples[10] = np.nan
    audio = make_audio(samples)
    with pytest.raises(AudioValidationError, match="NaN"):
        preprocess(audio)


def test_sample_rate_and_channels_preserved() -> None:
    stereo = np.column_stack([sine(0.5), sine(0.5, amplitude=0.1)])
    audio = AudioData(samples=stereo, sample_rate=22050, source="file")
    result = preprocess(audio)
    assert result.audio.sample_rate == 22050
    assert result.audio.channels == 2
    assert result.audio.samples.shape == stereo.shape


def test_output_dtype_and_peak() -> None:
    audio = make_audio(sine(0.5, amplitude=0.05))
    result = preprocess(audio)
    assert result.audio.samples.dtype == np.float32
    target = 10 ** (PREPROCESS_HEADROOM_DBFS / 20)
    assert result.audio.peak == pytest.approx(target, rel=1e-4)
    assert np.isfinite(result.audio.samples).all()


def test_stereo_balance_preserved() -> None:
    left = sine(0.5, amplitude=0.1)
    right = sine(0.5, amplitude=0.05)
    audio = AudioData(
        samples=np.column_stack([left, right]), sample_rate=16000, source="file"
    )
    result = preprocess(audio)
    left_peak = float(np.max(np.abs(result.audio.samples[:, 0])))
    right_peak = float(np.max(np.abs(result.audio.samples[:, 1])))
    assert left_peak / right_peak == pytest.approx(2.0, rel=0.02)


def test_notes_without_noise_reduction() -> None:
    result = preprocess(make_audio(sine(0.5)))
    assert any("Headroom" in note for note in result.notes)
    assert result.noise_reduction_applied is False


def test_noise_reduction_flag_and_note() -> None:
    result = preprocess(make_audio(sine(0.5)), nr_enabled=True, nr_strength=0.6)
    assert result.noise_reduction_applied is True
    assert any("Noise reduction" in note for note in result.notes)


def test_noise_reduction_reduces_noise_only_segment() -> None:
    sample_rate = 16000
    rng = np.random.default_rng(1234)
    t = np.arange(sample_rate * 2) / sample_rate
    tone = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    burst = tone * (t < 1.0).astype(np.float32)
    noise = (0.05 * rng.standard_normal(t.size)).astype(np.float32)
    noisy = burst + noise

    cleaned = reduce_noise(noisy[:, None], sample_rate, 0.8)[:, 0]

    rms_before = float(np.sqrt(np.mean(noisy[sample_rate:] ** 2)))
    rms_after = float(np.sqrt(np.mean(cleaned[sample_rate:] ** 2)))
    assert rms_after < 0.7 * rms_before

    corr = float(np.corrcoef(cleaned[:sample_rate], burst[:sample_rate])[0, 1])
    assert corr > 0.9


def test_noise_reduction_zero_strength_is_identity() -> None:
    samples = sine(0.5)[:, None]
    output = reduce_noise(samples, 16000, 0.0)
    assert np.allclose(output, samples)


def test_noise_reduction_stereo_shape_and_finite() -> None:
    samples = np.column_stack([sine(0.5), sine(0.5, amplitude=0.2)])
    output = reduce_noise(samples, 16000, 0.7)
    assert output.shape == samples.shape
    assert output.dtype == np.float32
    assert np.isfinite(output).all()
    assert float(np.max(np.abs(output))) < 2.0


def test_noise_reduction_short_signal_is_safe() -> None:
    samples = sine(0.04, sample_rate=16000)[:, None]  # 640 sampel < n_fft
    output = reduce_noise(samples, 16000, 0.8)
    assert output.shape == samples.shape
    assert np.allclose(output, samples)


def test_input_array_not_modified_in_place() -> None:
    audio = make_audio(sine(0.5) + 0.1)
    original = audio.samples.copy()
    preprocess(audio, nr_enabled=True, nr_strength=0.4)
    assert np.array_equal(audio.samples, original)
