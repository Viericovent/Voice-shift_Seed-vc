"""Analisis filter bank dan Hilbert envelope untuk eksperimen V2.1.1.

Modul ini hanya untuk analisis. Belum dipakai pipeline transformasi.
"""

from __future__ import annotations

import numpy as np
from scipy.signal import butter, hilbert, sosfilt, sosfiltfilt

BANDS_HZ: tuple[tuple[float, float], ...] = (
    (80.0, 300.0),
    (300.0, 800.0),
    (800.0, 2000.0),
    (2000.0, 4000.0),
    (4000.0, 8000.0),
)

BAND_LABELS: tuple[str, ...] = (
    "80-300",
    "300-800",
    "800-2000",
    "2000-4000",
    "4000-8000",
)


def _as_mono(samples: np.ndarray) -> np.ndarray:
    data = np.asarray(samples, dtype=np.float64)
    if data.ndim == 2:
        data = data.mean(axis=1)
    if data.ndim != 1:
        raise ValueError("samples harus 1D atau 2D (n_samples, n_channels)")
    if data.size == 0:
        raise ValueError("samples tidak boleh kosong")
    if not np.all(np.isfinite(data)):
        raise ValueError("samples mengandung NaN atau Inf")
    return data


def bandpass(
    samples: np.ndarray,
    sample_rate: int,
    low_hz: float,
    high_hz: float,
    order: int = 4,
) -> np.ndarray:
    """Filter bandpass Butterworth zero-phase."""
    data = _as_mono(samples)
    nyquist = 0.5 * float(sample_rate)
    low = max(20.0, float(low_hz))
    high = min(float(high_hz), nyquist * 0.95)
    if low >= high:
        raise ValueError(f"Band tidak valid: {low_hz}-{high_hz} Hz")
    sos = butter(order, (low / nyquist, high / nyquist), btype="bandpass", output="sos")
    try:
        return sosfiltfilt(sos, data)
    except ValueError:
        return sosfilt(sos, data)


def hilbert_envelope(samples: np.ndarray) -> np.ndarray:
    """Amplitude envelope melalui Hilbert Transform."""
    data = _as_mono(samples)
    return np.abs(hilbert(data))


def smooth_envelope(
    envelope: np.ndarray,
    sample_rate: int,
    smoothing_ms: float = 20.0,
) -> np.ndarray:
    """Moving average simetris pada envelope."""
    env = np.asarray(envelope, dtype=np.float64)
    if env.ndim != 1:
        raise ValueError("envelope harus 1D")
    if smoothing_ms <= 0:
        return env.copy()
    window = max(1, int(round(float(sample_rate) * smoothing_ms / 1000.0)))
    if window <= 1:
        return env.copy()
    kernel = np.ones(window, dtype=np.float64) / float(window)
    return np.convolve(env, kernel, mode="same")


def band_envelopes(
    samples: np.ndarray,
    sample_rate: int,
    bands: tuple[tuple[float, float], ...] = BANDS_HZ,
    smoothing_ms: float = 20.0,
    order: int = 4,
) -> tuple[np.ndarray, np.ndarray]:
    """Hitung envelope per pita.

    Returns:
        envelopes: array (n_samples, n_bands)
        times: array (n_samples,) dalam detik
    """
    data = _as_mono(samples)
    columns = []
    for low, high in bands:
        filtered = bandpass(data, sample_rate, low, high, order=order)
        env = hilbert_envelope(filtered)
        env = smooth_envelope(env, sample_rate, smoothing_ms)
        columns.append(env)
    envelopes = np.stack(columns, axis=1)
    times = np.arange(data.size, dtype=np.float64) / float(sample_rate)
    return envelopes, times


def _db(value: float) -> float:
    return 20.0 * float(np.log10(max(float(value), 1e-12)))


def modulation_peak_hz(
    envelope: np.ndarray,
    sample_rate: int,
    f_min: float = 0.5,
    f_max: float = 8.0,
) -> float:
    """Frekuensi modulasi dominan pada envelope."""
    env = np.asarray(envelope, dtype=np.float64).reshape(-1)
    if env.size < 8:
        return 0.0
    centered = env - float(np.mean(env))
    spectrum = np.abs(np.fft.rfft(centered * np.hanning(centered.size)))
    freqs = np.fft.rfftfreq(centered.size, d=1.0 / float(sample_rate))
    mask = (freqs >= f_min) & (freqs <= f_max)
    if not np.any(mask):
        return 0.0
    return float(freqs[mask][int(np.argmax(spectrum[mask]))])


def envelope_statistics(
    envelopes: np.ndarray,
    sample_rate: int,
    labels: tuple[str, ...] = BAND_LABELS,
    mask: np.ndarray | None = None,
) -> list[dict[str, float | str]]:
    """Ringkasan statistik per pita, opsional hanya pada frame aktif."""
    if envelopes.ndim != 2:
        raise ValueError("envelopes harus 2D (n_samples, n_bands)")
    data = envelopes
    if mask is not None:
        active = np.asarray(mask, dtype=bool)
        if active.ndim != 1 or active.size != envelopes.shape[0]:
            raise ValueError("mask harus 1D dengan panjang sama dengan envelopes")
        data = envelopes[active]
        if data.size == 0:
            raise ValueError("mask tidak memilih satu sampel pun")
    rows: list[dict[str, float | str]] = []
    for index in range(data.shape[1]):
        env = data[:, index]
        label = labels[index] if index < len(labels) else str(index)
        rows.append(
            {
                "band_hz": label,
                "mean_dbfs": _db(float(np.mean(env))),
                "p10_dbfs": _db(float(np.percentile(env, 10))),
                "p90_dbfs": _db(float(np.percentile(env, 90))),
                "range_db": _db(float(np.percentile(env, 90)))
                - _db(float(np.percentile(env, 10))),
                "modulation_hz": modulation_peak_hz(env, sample_rate),
            }
        )
    return rows


__all__ = [
    "BANDS_HZ",
    "BAND_LABELS",
    "bandpass",
    "hilbert_envelope",
    "smooth_envelope",
    "band_envelopes",
    "modulation_peak_hz",
    "envelope_statistics",
]
