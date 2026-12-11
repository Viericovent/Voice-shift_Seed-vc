"""Uji modul adaptive spectral gain V2.1.1."""

from __future__ import annotations

import numpy as np
import pytest

from config.CONFIG_Settings import ADAPTIVE_BANDS_HZ
from src.core.CORE_AudioData import AudioData
from src.processing.DSP_AdaptiveSpectrum import (
    AdaptiveProfile,
    apply_adaptive_gain,
    apply_block_gain,
    band_energy_db,
    quantile_gain_db,
    smooth_gain_db,
    speech_frame_mask,
)

SR = 48000


def tone_with_silence(duration_s: float = 2.0, freq: float = 220.0) -> AudioData:
    samples = np.arange(int(SR * duration_s), dtype=np.float64) / SR
    data = np.zeros_like(samples, dtype=np.float32)
    start = int(SR * duration_s / 2)
    data[start:] = 0.2 * np.sin(2.0 * np.pi * freq * samples[start:])
    return AudioData(data.reshape(-1, 1), SR, "synthetic")


def tone(duration_s: float = 2.0, freq: float = 220.0) -> AudioData:
    samples = np.arange(int(SR * duration_s), dtype=np.float64) / SR
    data = (0.2 * np.sin(2.0 * np.pi * freq * samples)).astype(np.float32)
    return AudioData(data.reshape(-1, 1), SR, "synthetic")


def profile_with_linear_db() -> AdaptiveProfile:
    table = np.tile(np.linspace(-100.0, 100.0, 101)[:, None], (1, 5))
    return AdaptiveProfile(
        name="test",
        bands_hz=ADAPTIVE_BANDS_HZ,
        percentiles=tuple(float(value) for value in range(101)),
        band_db=table,
    )


def test_band_energy_shape_and_finite() -> None:
    audio = tone_with_silence()
    band_db = band_energy_db(audio.to_mono(), SR)
    assert band_db.shape[1] == 5
    assert band_db.shape[0] > 1
    assert np.all(np.isfinite(band_db))


def test_speech_mask_detects_tone_after_silence() -> None:
    audio = tone_with_silence()
    band_db = band_energy_db(audio.to_mono(), SR)
    mask = speech_frame_mask(audio.to_mono(), SR, band_db.shape[0])
    assert mask.dtype == bool
    assert mask.size == band_db.shape[0]
    assert mask[-20:].mean() > 0.8
    assert mask[:20].mean() < 0.2


def test_speech_mask_dense_signal_returns_all_true() -> None:
    audio = tone()
    band_db = band_energy_db(audio.to_mono(), SR)
    mask = speech_frame_mask(audio.to_mono(), SR, band_db.shape[0])
    assert np.all(mask)


def test_quantile_gain_respects_limits_and_mask() -> None:
    source = np.zeros((100, 5), dtype=np.float64)
    mask = np.zeros(100, dtype=bool)
    mask[20:80] = True
    gain = quantile_gain_db(source, mask, profile_with_linear_db())
    assert np.all(gain[~mask] == 0.0)
    assert np.all(gain[mask] >= -15.0)
    assert np.all(gain[mask] <= 12.0)


def test_smooth_gain_reduces_frame_to_frame_variation() -> None:
    gain = np.zeros((100, 5), dtype=np.float64)
    gain[::2, :] = 12.0
    smoothed = smooth_gain_db(gain, SR, smoothing_ms=250.0)
    assert smoothed.shape == gain.shape
    assert np.std(np.diff(smoothed, axis=0)) < np.std(np.diff(gain, axis=0))


def test_apply_block_gain_preserves_length_and_finiteness() -> None:
    audio = tone()
    band_db = band_energy_db(audio.to_mono(), SR)
    gain = np.zeros((band_db.shape[0], 5), dtype=np.float64)
    output = apply_block_gain(audio.samples[:, 0], gain, SR)
    assert output.shape == (audio.n_samples,)
    assert np.all(np.isfinite(output))


def test_apply_block_gain_positive_gain_increases_rms() -> None:
    audio = tone()
    band_db = band_energy_db(audio.to_mono(), SR)
    gain = np.full((band_db.shape[0], 5), 6.0, dtype=np.float64)
    output = apply_block_gain(audio.samples[:, 0], gain, SR)
    before = float(np.sqrt(np.mean(audio.samples[:, 0].astype(np.float64) ** 2)))
    after = float(np.sqrt(np.mean(output.astype(np.float64) ** 2)))
    ratio = after / before
    assert 1.7 < ratio < 2.3


def test_apply_adaptive_gain_bypass_strength_zero() -> None:
    audio = tone_with_silence()
    output, stats = apply_adaptive_gain(audio, profile_with_linear_db(), 0.0)
    assert stats.applied is False
    assert stats.reason == "strength_zero"
    assert np.array_equal(output.samples, audio.samples)


def test_apply_adaptive_gain_bypass_profile_none() -> None:
    audio = tone_with_silence()
    output, stats = apply_adaptive_gain(audio, None, 1.0)
    assert stats.applied is False
    assert stats.reason == "profile_missing"
    assert np.array_equal(output.samples, audio.samples)


def test_apply_adaptive_gain_bypass_too_short() -> None:
    audio = tone_with_silence(duration_s=0.5)
    output, stats = apply_adaptive_gain(audio, profile_with_linear_db(), 1.0)
    assert stats.applied is False
    assert stats.reason == "too_short"
    assert np.array_equal(output.samples, audio.samples)


def test_apply_adaptive_gain_bypass_invalid_samples() -> None:
    audio = tone_with_silence()
    samples = audio.samples.copy()
    samples[100, 0] = np.nan
    invalid = AudioData(samples, SR, "synthetic")
    output, stats = apply_adaptive_gain(invalid, profile_with_linear_db(), 1.0)
    assert stats.applied is False
    assert stats.reason == "invalid_samples"
    assert np.array_equal(output.samples, invalid.samples, equal_nan=True)


def test_apply_adaptive_gain_changes_output_and_reports_stats() -> None:
    audio = tone_with_silence()
    output, stats = apply_adaptive_gain(audio, profile_with_linear_db(), 1.0)
    assert stats.applied is True
    assert stats.reason in (None, "mask_dense")
    assert output.samples.shape == audio.samples.shape
    assert output.sample_rate == audio.sample_rate
    assert np.all(np.isfinite(output.samples))
    assert not np.array_equal(output.samples, audio.samples)


def test_apply_adaptive_gain_stereo_preserves_shape() -> None:
    mono = tone_with_silence()
    samples = np.stack([mono.samples[:, 0], mono.samples[:, 0] * 0.8], axis=1)
    audio = AudioData(samples.astype(np.float32), SR, "synthetic")
    output, stats = apply_adaptive_gain(audio, profile_with_linear_db(), 1.0)
    assert stats.applied is True
    assert output.samples.shape == audio.samples.shape
    assert output.channels == 2
    assert np.all(np.isfinite(output.samples))


def test_profile_rejects_invalid_shape() -> None:
    with pytest.raises(ValueError):
        AdaptiveProfile(
            name="bad",
            bands_hz=ADAPTIVE_BANDS_HZ,
            percentiles=(0.0, 50.0, 100.0),
            band_db=np.zeros((2, 5)),
        )
