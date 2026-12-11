"""Uji equalizer 5 band, brightness, dan HPF."""

from __future__ import annotations

import numpy as np
import pytest

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError
from src.processing.DSP_Equalizer import (
    BRIGHTNESS_HZ,
    EQ_BANDS_HZ,
    EQ_Q,
    apply_eq,
    build_sections,
)
from scipy.signal import sosfreqz

SR = 44100


def tone(freq: float, seconds: float = 1.0, sr: int = SR, amplitude: float = 0.25) -> AudioData:
    t = np.arange(int(sr * seconds)) / sr
    samples = (amplitude * np.sin(2 * np.pi * freq * t)).astype(np.float32)[:, None]
    return AudioData(samples=samples, sample_rate=sr, source="file")


def rms_db_gain(original: AudioData, processed: AudioData) -> float:
    edge = original.sample_rate // 10
    a = original.samples[edge:-edge, 0]
    b = processed.samples[edge:-edge, 0]
    return 20 * np.log10(max(float(np.sqrt(np.mean(b**2))), 1e-12)) - 20 * np.log10(
        max(float(np.sqrt(np.mean(a**2))), 1e-12)
    )


def response_db(gains, sr=SR, freq=1000.0, **kwargs) -> float:
    sos = build_sections(gains, sr, **kwargs)
    if sos.shape[0] == 0:
        return 0.0
    w, h = sosfreqz(sos, worN=16384, fs=sr)
    return float(20 * np.log10(np.abs(h[np.argmin(np.abs(w - freq))]) + 1e-12))


def test_flat_eq_is_identity() -> None:
    audio = tone(440.0, 0.3)
    result = apply_eq(audio)
    assert np.allclose(result.samples, audio.samples, atol=1e-7)
    assert result.samples is not audio.samples


def test_input_not_modified_in_place() -> None:
    audio = tone(440.0, 0.3)
    before = audio.samples.copy()
    apply_eq(audio, (6.0, -6.0, 3.0, 0.0, 2.0), brightness_db=3.0, hpf_enabled=True)
    assert np.array_equal(audio.samples, before)


@pytest.mark.parametrize("index,freq", list(enumerate(EQ_BANDS_HZ)))
def test_band_gain_at_center(index: int, freq: float) -> None:
    gains = [0.0] * 5
    gains[index] = 12.0
    # Shelf mencapai +12 dB di ujung pita, +6 dB di frekuensi corner.
    expected = 6.0 if index in (0, 4) else 12.0
    assert response_db(gains, freq=freq) == pytest.approx(expected, abs=1.0)


def test_peaking_cut_reduces_level() -> None:
    audio = tone(1000.0)
    result = apply_eq(audio, (0.0, 0.0, -12.0, 0.0, 0.0))
    assert rms_db_gain(audio, result) == pytest.approx(-12.0, abs=0.6)


def test_low_shelf_boosts_low_frequency() -> None:
    audio = tone(40.0)
    result = apply_eq(audio, (12.0, 0.0, 0.0, 0.0, 0.0))
    assert rms_db_gain(audio, result) > 9.0


def test_high_shelf_boosts_high_frequency() -> None:
    audio = tone(15000.0)
    result = apply_eq(audio, (0.0, 0.0, 0.0, 0.0, 12.0))
    assert rms_db_gain(audio, result) > 8.0


def test_brightness_affects_only_high_band() -> None:
    assert response_db([0.0] * 5, freq=BRIGHTNESS_HZ, brightness_db=6.0) == pytest.approx(
        3.0, abs=0.4
    )
    assert response_db([0.0] * 5, freq=1000.0, brightness_db=6.0) == pytest.approx(0.0, abs=0.5)


def test_hpf_attenuates_low_and_passes_mid() -> None:
    assert response_db([0.0] * 5, freq=40.0, hpf_enabled=True) < -9.0
    assert response_db([0.0] * 5, freq=1000.0, hpf_enabled=True) == pytest.approx(0.0, abs=0.3)


def test_hpf_matches_butterworth_cutoff() -> None:
    assert response_db([0.0] * 5, freq=80.0, hpf_enabled=True) == pytest.approx(-3.0, abs=0.5)


def test_band_above_nyquist_is_skipped() -> None:
    audio = tone(440.0, 0.2, sr=16000)
    result = apply_eq(audio, (0.0, 0.0, 0.0, 0.0, 12.0))
    assert np.allclose(result.samples, audio.samples, atol=1e-7)


def test_stereo_channels_processed_independently() -> None:
    t = np.arange(SR) / SR
    left = (0.2 * np.sin(2 * np.pi * 40 * t)).astype(np.float32)
    right = (0.2 * np.sin(2 * np.pi * 8000 * t)).astype(np.float32)
    audio = AudioData(samples=np.column_stack([left, right]), sample_rate=SR, source="file")

    result = apply_eq(audio, (12.0, 0.0, 0.0, 0.0, 0.0))

    edge = SR // 10
    left_gain = 20 * np.log10(
        np.sqrt(np.mean(result.samples[edge:-edge, 0] ** 2))
        / np.sqrt(np.mean(audio.samples[edge:-edge, 0] ** 2))
    )
    right_gain = 20 * np.log10(
        np.sqrt(np.mean(result.samples[edge:-edge, 1] ** 2))
        / np.sqrt(np.mean(audio.samples[edge:-edge, 1] ** 2))
    )
    assert left_gain > 9.0
    assert abs(right_gain) < 0.5


def test_shape_rate_and_channels_preserved() -> None:
    audio = tone(440.0, 0.4)
    result = apply_eq(audio, (3.0, -3.0, 0.0, 6.0, -6.0), brightness_db=2.0, hpf_enabled=True)
    assert result.samples.shape == audio.samples.shape
    assert result.sample_rate == audio.sample_rate
    assert result.samples.dtype == np.float32
    assert np.isfinite(result.samples).all()


def test_peak_guard_prevents_clipping() -> None:
    audio = tone(1000.0, amplitude=0.95)
    result = apply_eq(audio, (12.0, 12.0, 12.0, 12.0, 12.0), brightness_db=6.0)
    assert float(np.max(np.abs(result.samples))) <= 0.9991


def test_invalid_gain_rejected() -> None:
    audio = tone(440.0, 0.2)
    with pytest.raises(ProcessingError, match="di luar rentang"):
        apply_eq(audio, (13.0, 0.0, 0.0, 0.0, 0.0))
    with pytest.raises(ProcessingError, match="di luar rentang"):
        apply_eq(audio, (0.0, 0.0, 0.0, 0.0, 0.0), brightness_db=7.0)


def test_wrong_band_count_rejected() -> None:
    audio = tone(440.0, 0.2)
    with pytest.raises(ProcessingError, match="5 nilai gain"):
        apply_eq(audio, (0.0, 0.0, 0.0))


def test_invalid_hpf_rejected() -> None:
    audio = tone(440.0, 0.2)
    with pytest.raises(ProcessingError, match="HPF"):
        apply_eq(audio, (0.0,) * 5, hpf_enabled=True, hpf_hz=2000.0)


def test_q_default_is_usable() -> None:
    assert 0.3 <= EQ_Q <= 2.0
