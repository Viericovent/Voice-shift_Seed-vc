"""Spectrogram dari STFT (SciPy, cepat untuk file panjang)."""

from __future__ import annotations

import numpy as np
from scipy.signal import spectrogram as scipy_spectrogram


def compute_spectrogram(
    samples: np.ndarray,
    sample_rate: int,
    n_fft: int = 1024,
    hop_length: int = 512,
    max_time_bins: int = 1200,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Kembalikan (times, freqs, db) dengan db absolut dalam dBFS.

    SciPy dipakai karena jauh lebih cepat daripada STFT berbasis librosa untuk
    file panjang. Jumlah bin waktu dibatasi agar gambar tetap ringan.
    """
    mono = samples.mean(axis=1) if samples.ndim == 2 else samples
    mono = mono.astype(np.float32, copy=False)

    noverlap = max(0, n_fft - hop_length)
    freqs, times, magnitude = scipy_spectrogram(
        mono,
        fs=sample_rate,
        window="hann",
        nperseg=n_fft,
        noverlap=noverlap,
        mode="magnitude",
        scaling="spectrum",
    )

    # scaling="spectrum" membagi dengan jumlah window; kalikan 2 agar puncak
    # sinus mendekati amplitudo aslinya.
    amplitude = np.maximum(magnitude * 2.0, 1e-9)
    db = (20.0 * np.log10(amplitude)).astype(np.float32)

    freqs = freqs.astype(np.float32)
    times = times.astype(np.float32)

    if db.shape[1] > max_time_bins:
        block = int(np.ceil(db.shape[1] / max_time_bins))
        pad = (-db.shape[1]) % block
        if pad:
            db = np.pad(db, ((0, 0), (0, pad)), mode="edge")
        db = db.reshape(db.shape[0], -1, block).max(axis=2)
        times = times[::block][: db.shape[1]]

    return times, freqs, db.astype(np.float32, copy=False)
