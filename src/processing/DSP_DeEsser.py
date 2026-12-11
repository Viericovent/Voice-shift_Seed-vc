"""Redam pita desis ketika energinya menonjol pada frame audio."""

from dataclasses import replace
from math import gcd

import librosa
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import resample_poly

from src.core.CORE_AudioData import AudioData


def deess(audio: AudioData, *, guide: AudioData | None = None) -> AudioData:
    """Haluskan desis pada audio keluaran dengan opsional panduan energi sumber."""
    n_fft = 1024
    hop = 256
    if audio.n_samples < n_fft or audio.sample_rate <= 10000:
        return audio

    spectrum = librosa.stft(audio.samples.T, n_fft=n_fft, hop_length=hop)
    freqs = librosa.fft_frequencies(sr=audio.sample_rate, n_fft=n_fft)
    band = np.minimum(np.clip((freqs - 4500) / 1000, 0, 1),
                      np.clip((9500 - freqs) / 1000, 0, 1))
    power = np.sum(np.abs(spectrum) ** 2, axis=0)
    total = power.sum(axis=0)
    fraction = (power * band[:, None]).sum(axis=0) / np.maximum(total, 1e-12)
    reduction_db = 3.0 * np.clip((fraction - 0.20) / 0.35, 0, 1)
    if guide is not None:
        divisor = gcd(guide.sample_rate, audio.sample_rate)
        guide_samples = resample_poly(guide.to_mono(), audio.sample_rate // divisor,
                                      guide.sample_rate // divisor)
        guide_power = np.abs(librosa.stft(guide_samples, n_fft=n_fft, hop_length=hop)) ** 2
        frames = min(guide_power.shape[1], power.shape[1])
        source_total = guide_power[:, :frames].sum(axis=0)
        source_fraction = (guide_power[:, :frames] * band[:, None]).sum(axis=0) / np.maximum(source_total, 1e-12)
        source_active = source_total > max(source_total.max() * 10 ** (-35 / 10), 1e-12)
        # Only the energy fraction is read from the source. Synthesis uses the model STFT.
        excess = np.clip((fraction[:frames] - source_fraction - .06) / .25, 0, 1)
        reduction_db[:frames] = np.maximum(reduction_db[:frames], 3.0 * excess * source_active)
    reduction_db[total < total.max() * 10 ** (-35 / 10)] = 0
    reduction_db = uniform_filter1d(reduction_db, size=3, mode="nearest")
    if not np.any(reduction_db > 0):
        return audio

    gain = (10 ** (-band[:, None] * reduction_db / 20)).astype(np.float32)
    output = librosa.istft(spectrum * gain, hop_length=hop, length=audio.n_samples)
    return replace(audio, samples=np.ascontiguousarray(output.T, dtype=np.float32))
