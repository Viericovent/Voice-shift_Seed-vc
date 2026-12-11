"""Uji modul analisis audio."""

from __future__ import annotations

import numpy as np
import pytest

from src.analysis.ANALYSIS_Spectrum import compute_spectrum
from src.analysis.ANALYSIS_PitchAutocorrelation import estimate_f0
from src.analysis.ANALYSIS_Spectrogram import compute_spectrogram
from src.analysis.ANALYSIS_Waveform import compute_waveform


def tone(freq: float = 440.0, seconds: float = 1.0, sr: int = 16000, amp: float = 0.5):
    t = np.arange(int(sr * seconds)) / sr
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def test_waveform_decimation() -> None:
    samples = tone(seconds=2.0)[:, None]
    times, low, high = compute_waveform(samples, 16000, max_points=200)
    assert len(times) == len(low) == len(high) == 200
    assert np.all(low <= high)
    assert np.all(np.diff(times) > 0)
    assert times[-1] <= 2.0


def test_waveform_short_signal_keeps_samples() -> None:
    samples = tone(seconds=0.01)[:, None]
    times, low, high = compute_waveform(samples, 16000, max_points=2000)
    assert len(times) == samples.shape[0]
    assert np.allclose(low, high)


def test_fft_peak_frequency_and_level() -> None:
    freqs, db = compute_spectrum(tone(440.0)[:, None], 16000, n_fft=4096)
    assert len(freqs) == 4096 // 2 + 1
    peak = float(freqs[int(np.argmax(db))])
    assert peak == pytest.approx(440.0, abs=5.0)
    assert float(np.max(db)) == pytest.approx(-6.0, abs=1.0)


def test_fft_short_signal_zero_padded() -> None:
    freqs, db = compute_spectrum(tone(seconds=0.05)[:, None], 16000, n_fft=4096)
    assert len(freqs) == 2049
    assert np.isfinite(db).all()


def test_spectrogram_shape_and_peak() -> None:
    times, freqs, db = compute_spectrogram(tone(440.0, seconds=2.0)[:, None], 16000)
    assert db.shape == (len(freqs), len(times))
    assert db.shape[0] == 513
    assert np.isfinite(db).all()

    row = db.max(axis=1)
    peak_freq = float(freqs[int(np.argmax(row))])
    assert peak_freq == pytest.approx(440.0, abs=10.0)


def test_spectrogram_limits_time_bins() -> None:
    long_tone = tone(440.0, seconds=60.0)
    times, freqs, db = compute_spectrogram(long_tone[:, None], 16000, max_time_bins=300)
    assert db.shape[1] <= 300
    assert len(times) == db.shape[1]


def test_f0_estimate_sine() -> None:
    times, f0 = estimate_f0(tone(220.0, seconds=1.0)[:, None], 16000)
    voiced = f0[f0 > 0]
    assert voiced.size > 0
    assert float(np.median(voiced)) == pytest.approx(220.0, abs=3.0)
    assert len(times) == len(f0)


def test_f0_silence_is_zero() -> None:
    _, f0 = estimate_f0(np.zeros((16000, 1), dtype=np.float32), 16000)
    assert np.all(f0 == 0.0)


def test_f0_stereo_input() -> None:
    mono = tone(300.0, seconds=0.5)
    stereo = np.column_stack([mono, mono])
    _, f0 = estimate_f0(stereo, 16000)
    voiced = f0[f0 > 0]
    assert float(np.median(voiced)) == pytest.approx(300.0, abs=4.0)
