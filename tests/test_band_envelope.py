"""Uji analisis filter bank dan Hilbert envelope."""

from __future__ import annotations

import numpy as np
import pytest

from experiments.shared.ANALYSIS_HilbertEnvelope import (
    BANDS_HZ,
    band_envelopes,
    bandpass,
    envelope_statistics,
    hilbert_envelope,
    modulation_peak_hz,
    smooth_envelope,
)

SR = 16000


def amplitude_modulated_tone(
    carrier_hz: float = 1000.0,
    mod_hz: float = 4.0,
    seconds: float = 2.0,
) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    carrier = np.sin(2 * np.pi * carrier_hz * t)
    envelope = 0.5 * (1.0 + 0.8 * np.sin(2 * np.pi * mod_hz * t))
    return (carrier * envelope).astype(np.float64)


def test_band_envelopes_shape_and_finite() -> None:
    signal = amplitude_modulated_tone()
    envelopes, times = band_envelopes(signal, SR, smoothing_ms=10.0)

    assert envelopes.shape == (signal.size, len(BANDS_HZ))
    assert times.shape == (signal.size,)
    assert np.all(np.isfinite(envelopes))
    assert np.all(envelopes >= 0.0)


def test_hilbert_envelope_tracks_amplitude() -> None:
    signal = amplitude_modulated_tone(mod_hz=0.0)
    envelope = hilbert_envelope(signal)
    expected = 0.5
    assert np.median(envelope[SR // 2 : -SR // 2]) == pytest.approx(expected, rel=0.1)


def test_smoothing_reduces_variation() -> None:
    signal = amplitude_modulated_tone(mod_hz=6.0)
    envelopes, _ = band_envelopes(signal, SR, bands=((800.0, 2000.0),), smoothing_ms=0.0)
    raw = envelopes[:, 0]
    smooth = smooth_envelope(raw, SR, smoothing_ms=80.0)
    assert np.std(smooth) < np.std(raw)


def test_modulation_peak_detects_amplitude_modulation() -> None:
    signal = amplitude_modulated_tone(carrier_hz=1000.0, mod_hz=4.0)
    filtered = bandpass(signal, SR, 800.0, 2000.0)
    envelope = hilbert_envelope(filtered)
    peak = modulation_peak_hz(envelope, SR, f_min=1.0, f_max=8.0)
    assert peak == pytest.approx(4.0, abs=1.0)


def test_envelope_statistics_keys() -> None:
    signal = amplitude_modulated_tone()
    envelopes, _ = band_envelopes(signal, SR, smoothing_ms=10.0)
    rows = envelope_statistics(envelopes, SR)
    assert len(rows) == len(BANDS_HZ)
    for row in rows:
        assert set(row) == {"band_hz", "mean_dbfs", "p10_dbfs", "p90_dbfs", "range_db", "modulation_hz"}
        assert np.isfinite(float(row["mean_dbfs"]))
        assert float(row["range_db"]) >= 0.0


def test_envelope_statistics_mask_excludes_silence() -> None:
    signal = np.zeros(SR, dtype=np.float64)
    signal[SR // 2 :] = amplitude_modulated_tone(seconds=0.5)
    envelopes, _ = band_envelopes(signal, SR, bands=((800.0, 2000.0),), smoothing_ms=10.0)
    mask = np.zeros(signal.size, dtype=bool)
    mask[SR // 2 :] = True
    active = envelope_statistics(envelopes, SR, labels=("800-2000",), mask=mask)[0]
    silent = envelope_statistics(envelopes, SR, labels=("800-2000",))[0]
    assert float(active["p10_dbfs"]) > float(silent["p10_dbfs"]) + 30.0


def test_envelope_statistics_rejects_bad_mask() -> None:
    envelopes, _ = band_envelopes(amplitude_modulated_tone(seconds=0.5), SR)
    with pytest.raises(ValueError):
        envelope_statistics(envelopes, SR, mask=np.ones(10, dtype=bool))


def test_invalid_band_rejected() -> None:
    with pytest.raises(ValueError):
        bandpass(np.zeros(1000), SR, 2000.0, 1000.0)


def test_nan_input_rejected() -> None:
    signal = np.zeros(1000)
    signal[10] = np.nan
    with pytest.raises(ValueError):
        band_envelopes(signal, SR)
