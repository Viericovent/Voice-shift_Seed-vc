"""Uji pembentukan selubung spektral: formant warp dan spectral tilt."""

from __future__ import annotations

import numpy as np
import pytest

from src.analysis.ANALYSIS_PitchAutocorrelation import estimate_f0
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError
from src.processing.DSP_SpectralEnvelope import apply_spectral_tilt, shape_spectral_envelope, shift_formant


def harmonic_tone(freq: float = 200.0, seconds: float = 1.5, sr: int = 16000) -> AudioData:
    t = np.arange(int(sr * seconds)) / sr
    samples = np.zeros_like(t)
    for k in range(1, 40):
        if k * freq >= sr / 2 - 500:
            break
        samples += (0.25 / k) * np.sin(2 * np.pi * k * freq * t + 0.1 * k)
    return AudioData(samples=samples.astype(np.float32)[:, None], sample_rate=sr, source="file")


def median_f0(audio: AudioData, fmax: float = 800.0) -> float:
    _, f0 = estimate_f0(audio.samples, audio.sample_rate, fmax=fmax)
    voiced = f0[f0 > 0]
    assert voiced.size > 0
    return float(np.median(voiced))


def band_energy_db(audio: AudioData, low: float, high: float) -> float:
    mono = audio.to_mono()
    window = np.hanning(mono.size)
    spectrum = np.abs(np.fft.rfft(mono * window)) ** 2
    freqs = np.fft.rfftfreq(mono.size, 1.0 / audio.sample_rate)
    mask = (freqs >= low) & (freqs < high)
    return float(10.0 * np.log10(spectrum[mask].mean() + 1e-20))


def test_identity_returns_copy() -> None:
    audio = harmonic_tone()
    result = shape_spectral_envelope(audio)
    assert np.array_equal(result.samples, audio.samples)
    assert result.samples is not audio.samples
    assert result.sample_rate == audio.sample_rate


def test_shape_preserves_length_and_channels() -> None:
    audio = harmonic_tone()
    result = shape_spectral_envelope(audio, formant_ratio=1.15, tilt_db_per_oct=3.0)
    assert result.samples.shape == audio.samples.shape
    assert result.samples.dtype == np.float32
    assert np.isfinite(result.samples).all()
    assert float(np.max(np.abs(result.samples))) <= 0.999


def test_formant_warp_keeps_f0() -> None:
    audio = harmonic_tone(200.0)
    before = median_f0(audio)
    result = shape_spectral_envelope(audio, formant_ratio=1.20)
    after = median_f0(result)
    assert before == pytest.approx(200.0, rel=0.02)
    assert after == pytest.approx(before, rel=0.02)


def test_formant_up_raises_spectral_centroid() -> None:
    audio = harmonic_tone(200.0)
    up = shape_spectral_envelope(audio, formant_ratio=1.20)
    down = shape_spectral_envelope(audio, formant_ratio=0.85)

    def centroid(item: AudioData) -> float:
        mono = item.to_mono()
        spec = np.abs(np.fft.rfft(mono * np.hanning(mono.size)))
        freqs = np.fft.rfftfreq(mono.size, 1.0 / item.sample_rate)
        return float((spec * freqs).sum() / (spec.sum() + 1e-20))

    assert centroid(up) > centroid(audio)
    assert centroid(down) < centroid(audio)


def test_positive_tilt_brightens_high_band() -> None:
    audio = harmonic_tone(200.0)
    bright = shape_spectral_envelope(audio, tilt_db_per_oct=6.0)
    dark = shape_spectral_envelope(audio, tilt_db_per_oct=-6.0)

    ratio_before = band_energy_db(audio, 2000, 6000) - band_energy_db(audio, 200, 800)
    ratio_bright = band_energy_db(bright, 2000, 6000) - band_energy_db(bright, 200, 800)
    ratio_dark = band_energy_db(dark, 2000, 6000) - band_energy_db(dark, 200, 800)

    assert ratio_bright > ratio_before + 3.0
    assert ratio_dark < ratio_before - 3.0


def test_stereo_channels_processed_independently() -> None:
    mono = harmonic_tone(200.0)
    left = mono.samples
    right = 0.5 * mono.samples
    stereo = AudioData(
        samples=np.concatenate([left, right], axis=1), sample_rate=mono.sample_rate, source="file"
    )
    result = shape_spectral_envelope(stereo, formant_ratio=1.15)
    assert result.channels == 2
    assert np.allclose(result.samples[:, 0], 2.0 * result.samples[:, 1], rtol=1e-3, atol=5e-4)


def test_long_signal_uses_block_path_without_length_change() -> None:
    audio = harmonic_tone(180.0, seconds=61.0, sr=8000)
    result = shape_spectral_envelope(audio, formant_ratio=1.10, tilt_db_per_oct=2.0)
    assert result.samples.shape == audio.samples.shape
    assert np.isfinite(result.samples).all()
    assert float(np.max(np.abs(result.samples))) <= 0.999


@pytest.mark.parametrize("ratio", [0.2, 2.1, float("nan"), float("inf")])
def test_invalid_formant_ratio_rejected(ratio: float) -> None:
    with pytest.raises(ProcessingError):
        shape_spectral_envelope(harmonic_tone(), formant_ratio=ratio)


@pytest.mark.parametrize("tilt", [-13.0, 13.0, float("nan")])
def test_invalid_tilt_rejected(tilt: float) -> None:
    with pytest.raises(ProcessingError):
        shape_spectral_envelope(harmonic_tone(), tilt_db_per_oct=tilt)


def test_formant_and_timbre_wrappers_delegate() -> None:
    audio = harmonic_tone()
    formant = shift_formant(audio, 1.10)
    timbre = apply_spectral_tilt(audio, 3.0)
    assert formant.samples.shape == audio.samples.shape
    assert timbre.samples.shape == audio.samples.shape
    with pytest.raises(ProcessingError):
        shift_formant(audio, 3.0)
    with pytest.raises(ProcessingError):
        apply_spectral_tilt(audio, 20.0)
