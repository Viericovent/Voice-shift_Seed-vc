"""Estimasi f0 dengan autokorelasi (untuk analisis dan pengujian)."""

from __future__ import annotations

import librosa
import numpy as np


def estimate_f0(
    samples: np.ndarray,
    sample_rate: int,
    fmin: float = 60.0,
    fmax: float = 500.0,
    frame_length: int = 2048,
    hop_length: int = 512,
    max_frames: int = 4000,
    voicing_threshold: float = 0.3,
) -> tuple[np.ndarray, np.ndarray]:
    """Kembalikan (times, f0_hz). Frame tidak bersuara bernilai 0."""
    mono = samples.mean(axis=1) if samples.ndim == 2 else samples
    mono = mono.astype(np.float32, copy=False)

    if mono.size < frame_length:
        mono = np.pad(mono, (0, frame_length - mono.size))

    frames = librosa.util.frame(
        mono, frame_length=frame_length, hop_length=hop_length
    ).T.astype(np.float32)
    if frames.shape[0] > max_frames:
        frames = frames[:max_frames]

    frames = frames - frames.mean(axis=1, keepdims=True)
    rms = np.sqrt(np.mean(frames**2, axis=1))

    n_fft = 1 << int(np.ceil(np.log2(2 * frame_length - 1)))
    spectrum = np.fft.rfft(frames, n=n_fft, axis=1)
    correlation = np.fft.irfft(spectrum * np.conj(spectrum), n=n_fft, axis=1)[
        :, :frame_length
    ]
    correlation = correlation / (correlation[:, :1] + 1e-12)

    min_lag = max(1, int(sample_rate / fmax))
    max_lag = min(frame_length - 1, int(sample_rate / fmin))
    if max_lag <= min_lag:
        return np.zeros(0, dtype=np.float32), np.zeros(0, dtype=np.float32)

    lags = np.arange(min_lag, max_lag + 1)
    segment = correlation[:, min_lag : max_lag + 1]
    best = np.argmax(segment, axis=1)
    peak = segment[np.arange(segment.shape[0]), best]
    best_lags = lags[best]

    f0 = np.where((peak > voicing_threshold) & (rms > 1e-5), sample_rate / best_lags, 0.0)
    f0 = f0.astype(np.float32)

    times = (
        (np.arange(frames.shape[0], dtype=np.float32) * hop_length + frame_length / 2.0)
        / float(sample_rate)
    ).astype(np.float32)
    return times, f0
