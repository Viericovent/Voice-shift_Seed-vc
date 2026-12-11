"""Noise reduction spectral gate tanpa dependency tambahan."""

from __future__ import annotations

import logging

import librosa
import numpy as np
from scipy.ndimage import uniform_filter1d

logger = logging.getLogger(__name__)

N_FFT = 1024
HOP_LENGTH = 256


def reduce_noise(samples: np.ndarray, sample_rate: int, strength: float) -> np.ndarray:
    """Terapkan spectral gate per kanal.

    samples: float32 (n_samples, n_channels)
    strength: 0..1; 0 = tidak mengubah sinyal
    """
    strength = float(np.clip(strength, 0.0, 1.0))
    if strength <= 0.0:
        return samples.copy()

    output = np.empty_like(samples, dtype=np.float32)
    for channel in range(samples.shape[1]):
        output[:, channel] = _gate_channel(samples[:, channel], sample_rate, strength)
    return output


def _gate_channel(x: np.ndarray, sample_rate: int, strength: float) -> np.ndarray:
    if x.size < N_FFT:
        return x.copy()

    spectrum = librosa.stft(
        x,
        n_fft=N_FFT,
        hop_length=HOP_LENGTH,
        window="hann",
        center=True,
    )
    magnitude = np.abs(spectrum).astype(np.float32)

    # Estimasi noise dari frame dengan energi terendah.
    frame_energy = magnitude.mean(axis=0)
    threshold = np.percentile(frame_energy, 20.0)
    quiet_frames = frame_energy <= threshold

    if int(quiet_frames.sum()) >= 3:
        noise_profile = magnitude[:, quiet_frames].mean(axis=1)
    else:
        noise_profile = np.percentile(magnitude, 10.0, axis=1).astype(np.float32)

    noise_profile = uniform_filter1d(noise_profile, size=3, mode="nearest").astype(np.float32)

    over_subtraction = 1.0 + 2.0 * strength
    floor_db = -12.0 - 18.0 * strength
    floor = float(10.0 ** (floor_db / 20.0))

    mask = 1.0 - (over_subtraction * noise_profile[:, None]) / (magnitude + 1e-10)
    mask = np.clip(mask, floor, 1.0).astype(np.float32)
    mask = uniform_filter1d(mask, size=3, axis=0, mode="nearest")
    mask = uniform_filter1d(mask, size=3, axis=1, mode="nearest")

    cleaned = librosa.istft(
        spectrum * mask,
        hop_length=HOP_LENGTH,
        window="hann",
        center=True,
        length=x.size,
    )
    return cleaned.astype(np.float32, copy=False)
