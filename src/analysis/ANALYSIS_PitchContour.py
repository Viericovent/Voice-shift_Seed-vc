"""Estimate a speech pitch contour with gaps in unvoiced regions."""

from math import gcd

import librosa
import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

from src.core.CORE_AudioData import AudioData


ANALYSIS_RATE = 8000
FRAME = 512
HOP = 160
MIN_F0 = 65
MAX_F0 = 750


def compute_pitch_contour(audio: AudioData) -> tuple[np.ndarray, np.ndarray]:
    """Return time in seconds and F0 in Hz, with NaN where F0 is unreliable."""
    divisor = gcd(ANALYSIS_RATE, audio.sample_rate)
    signal = resample_poly(audio.to_mono(), ANALYSIS_RATE // divisor, audio.sample_rate // divisor)
    sos = butter(2, [55, 3400], btype="bandpass", fs=ANALYSIS_RATE, output="sos")
    signal = sosfilt(sos, signal).astype(np.float32)
    padded = np.pad(signal, FRAME // 2)
    frames = librosa.util.frame(padded, frame_length=FRAME, hop_length=HOP).T
    output = np.full(len(frames), np.nan)
    times = np.arange(len(frames)) * HOP / ANALYSIS_RATE
    # Use a shared RMS floor and bounded working memory for long recordings.
    rms = np.linalg.norm(frames, axis=1) / np.sqrt(FRAME)
    active = rms > max(1e-5, .04 * float(rms.max()))
    offsets = np.arange(FRAME - int(np.ceil(ANALYSIS_RATE / MIN_F0)))
    for start in range(0, len(frames), 500):
        end = min(start + 500, len(frames))
        if not active[start:end].any():
            continue
        chunk = padded[start * HOP:(end - 1) * HOP + FRAME]
        f0 = librosa.yin(chunk, fmin=MIN_F0, fmax=MAX_F0, sr=ANALYSIS_RATE,
                         frame_length=FRAME, hop_length=HOP, center=False)
        lag = np.rint(ANALYSIS_RATE / f0).astype(int)
        centered = frames[start:end] - frames[start:end].mean(axis=1, keepdims=True)
        left = centered[:, :len(offsets)]
        right = np.take_along_axis(centered, offsets + lag[:, None], axis=1)
        norm = np.sqrt(np.sum(left**2, axis=1) * np.sum(right**2, axis=1))
        periodicity = np.sum(left * right, axis=1) / np.maximum(norm, 1e-12)
        voiced = active[start:end] & (periodicity >= .72)
        output[start:end] = np.where(voiced, f0, np.nan)
    return times, output
