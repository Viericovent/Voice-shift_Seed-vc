"""Envelope waveform untuk ditampilkan."""

from __future__ import annotations

import numpy as np


def compute_waveform(
    samples: np.ndarray, sample_rate: int, max_points: int = 2000
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Kembalikan (times, low, high) hasil decimasi min/max.

    samples: float32 (n, kanal) atau (n,). Stereo digabung rata-rata untuk
    tampilan; data asli tidak diubah.
    """
    mono = samples.mean(axis=1) if samples.ndim == 2 else samples
    mono = mono.astype(np.float32, copy=False)
    n = mono.size
    if n == 0:
        empty = np.zeros(0, dtype=np.float32)
        return empty, empty, empty

    max_points = max(1, int(max_points))
    if n <= max_points:
        times = np.arange(n, dtype=np.float32) / float(sample_rate)
        return times, mono, mono

    block = n // max_points
    if block < 1:
        block = 1
    usable = block * max_points
    trimmed = mono[:usable].reshape(max_points, block)
    low = trimmed.min(axis=1)
    high = trimmed.max(axis=1)
    centers = (np.arange(max_points, dtype=np.float32) + 0.5) * block
    times = centers / float(sample_rate)
    return times, low.astype(np.float32), high.astype(np.float32)
