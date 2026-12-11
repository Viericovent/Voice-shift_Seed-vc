"""Spektrum FFT untuk satu segmen audio."""

from __future__ import annotations

import numpy as np


def compute_spectrum(
    samples: np.ndarray, sample_rate: int, n_fft: int = 4096
) -> tuple[np.ndarray, np.ndarray]:
    """Kembalikan (frekuensi, magnitudo dBFS) dari segmen tengah audio."""
    mono = samples.mean(axis=1) if samples.ndim == 2 else samples
    mono = mono.astype(np.float32, copy=False)
    n_fft = int(max(256, n_fft))

    if mono.size >= n_fft:
        start = (mono.size - n_fft) // 2
        segment = mono[start : start + n_fft]
    else:
        segment = np.pad(mono, (0, n_fft - mono.size))

    window = np.hanning(n_fft).astype(np.float32)
    spectrum = np.fft.rfft(segment * window)
    magnitude = np.abs(spectrum) / (window.sum() / 2.0)
    magnitude = np.maximum(magnitude, 1e-9)

    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate).astype(np.float32)
    db = (20.0 * np.log10(magnitude)).astype(np.float32)
    return freqs, db
