"""Pembentukan selubung spektral: formant warp + spectral tilt.

Ide dasar:
1. STFT sinyal.
2. Pisahkan selubung spektral (fitur lambat, lewat real cepstrum) dari
   struktur harmonik (residual = magnitudo / selubung).
3. Geser sumbu frekuensi selubung dengan rasio β (formant) dan/atau beri
   kemiringan dB/oktaf (timbre).
4. Kalikan kembali residual harmonik dengan selubung baru, lalu ISTFT memakai
   fase asli. Karena jarak antar-harmonik tidak diubah, F0 tetap.

Modul ini menyediakan formant shifting dan spectral tilt untuk pipeline. Untuk file
panjang, pemrosesan dilakukan per blok 30 detik dengan overlap 2 detik dan
crossfade 1 detik agar memori tetap terkendali.
"""

from __future__ import annotations

import logging
import math

import librosa
import numpy as np

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError

logger = logging.getLogger(__name__)

N_FFT = 2048
HOP_LENGTH = 512
LIFTER_MS = 1.0  # 2 ms memasukkan harmonik F0 tinggi ke selubung (F0 ikut bergeser)
ENV_FLOOR = 1e-8
ENV_CEIL = 1e8
PEAK_LIMIT = 0.999

FORMANT_RATIO_MIN = 0.25
FORMANT_RATIO_MAX = 2.0
TILT_MIN_DB_PER_OCT = -12.0
TILT_MAX_DB_PER_OCT = 12.0
TILT_MAX_GAIN_DB = 18.0
TILT_PIVOT_HZ = 1000.0

BLOCK_SECONDS = 30.0
BLOCK_OVERLAP_SECONDS = 2.0
BLOCK_FADE_SECONDS = 1.0
BLOCK_THRESHOLD_SECONDS = 60.0


def _validate_params(formant_ratio: float, tilt_db_per_oct: float) -> tuple[float, float]:
    ratio = float(formant_ratio)
    tilt = float(tilt_db_per_oct)
    if not math.isfinite(ratio) or not FORMANT_RATIO_MIN <= ratio <= FORMANT_RATIO_MAX:
        raise ProcessingError(
            f"Rasio formant {ratio} di luar rentang "
            f"{FORMANT_RATIO_MIN}..{FORMANT_RATIO_MAX}."
        )
    if not math.isfinite(tilt) or not TILT_MIN_DB_PER_OCT <= tilt <= TILT_MAX_DB_PER_OCT:
        raise ProcessingError(
            f"Tilt {tilt} dB/oktaf di luar rentang "
            f"{TILT_MIN_DB_PER_OCT}..{TILT_MAX_DB_PER_OCT}."
        )
    return ratio, tilt


def _cepstral_envelope(
    magnitude: np.ndarray, sample_rate: int, n_fft: int = N_FFT
) -> np.ndarray:
    """Estimasi selubung spektral dari magnitudo STFT (bins, frames)."""
    log_magnitude = np.log(magnitude + ENV_FLOOR)
    cepstrum = np.fft.irfft(log_magnitude, n=n_fft, axis=0)

    cutoff = int(LIFTER_MS * sample_rate / 1000.0)
    cutoff = max(0, min(cutoff, n_fft // 2 - 1))
    lifter = np.zeros(n_fft, dtype=np.float64)
    lifter[: cutoff + 1] = 1.0
    if cutoff > 0:
        lifter[-cutoff:] = 1.0

    envelope = np.exp(
        np.fft.rfft(cepstrum * lifter[:, None], axis=0).real
    )
    return np.clip(envelope, ENV_FLOOR, ENV_CEIL)


def _warp_envelope(
    envelope: np.ndarray, ratio: float, sample_rate: int, n_fft: int = N_FFT
) -> np.ndarray:
    """Warp sumbu frekuensi: E'(f) = E(f / ratio).

    ratio > 1 menggeser puncak selubung ke frekuensi lebih tinggi.
    """
    if abs(ratio - 1.0) < 1e-9:
        return envelope

    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)
    source = np.clip(freqs / ratio, freqs[0], freqs[-1])

    index = np.searchsorted(freqs, source, side="right") - 1
    index = np.clip(index, 0, freqs.size - 2)
    fraction = (source - freqs[index]) / (freqs[index + 1] - freqs[index])
    warped = (
        envelope[index, :] * (1.0 - fraction[:, None])
        + envelope[index + 1, :] * fraction[:, None]
    )
    return warped.astype(np.float64, copy=False)


def _tilt_envelope(
    envelope: np.ndarray,
    tilt_db_per_oct: float,
    sample_rate: int,
    n_fft: int = N_FFT,
    pivot_hz: float = TILT_PIVOT_HZ,
) -> np.ndarray:
    """Beri kemiringan dB/oktaf pada selubung, dengan batas gain."""
    if abs(tilt_db_per_oct) < 1e-9:
        return envelope

    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)
    safe_freqs = np.maximum(freqs, 20.0)
    gain_db = tilt_db_per_oct * np.log2(safe_freqs / pivot_hz)
    gain_db = np.clip(gain_db, -TILT_MAX_GAIN_DB, TILT_MAX_GAIN_DB)
    return envelope * (10.0 ** (gain_db / 20.0))[:, None]


def _shape_channel(
    samples: np.ndarray,
    sample_rate: int,
    formant_ratio: float,
    tilt_db_per_oct: float,
    n_fft: int,
    hop_length: int,
) -> np.ndarray:
    """Proses satu kanal penuh (satu pass STFT)."""
    stft = librosa.stft(
        samples,
        n_fft=n_fft,
        hop_length=hop_length,
        window="hann",
        center=True,
    )
    magnitude = np.abs(stft)
    phase = np.angle(stft)

    envelope = _cepstral_envelope(magnitude, sample_rate, n_fft)
    residual = magnitude / (envelope + ENV_FLOOR)

    new_envelope = _warp_envelope(envelope, formant_ratio, sample_rate, n_fft)
    new_envelope = _tilt_envelope(new_envelope, tilt_db_per_oct, sample_rate, n_fft)

    new_magnitude = residual * new_envelope
    reconstructed = librosa.istft(
        new_magnitude * np.exp(1j * phase),
        hop_length=hop_length,
        window="hann",
        center=True,
        length=samples.size,
    )
    return reconstructed.astype(np.float32, copy=False)


def _shape_channel_blocked(
    samples: np.ndarray,
    sample_rate: int,
    formant_ratio: float,
    tilt_db_per_oct: float,
    n_fft: int,
    hop_length: int,
) -> np.ndarray:
    """Proses kanal panjang per blok dengan overlap-add dan crossfade linear."""
    n_samples = samples.size
    block_length = int(BLOCK_SECONDS * sample_rate)
    overlap = int(BLOCK_OVERLAP_SECONDS * sample_rate)
    fade = int(BLOCK_FADE_SECONDS * sample_rate)
    step = max(1, block_length - overlap)

    output = np.zeros(n_samples, dtype=np.float32)
    weight = np.zeros(n_samples, dtype=np.float32)

    start = 0
    while start < n_samples:
        end = min(start + block_length, n_samples)
        block = samples[start:end]
        processed = _shape_channel(
            block, sample_rate, formant_ratio, tilt_db_per_oct, n_fft, hop_length
        )

        window = np.ones(block.size, dtype=np.float32)
        if start > 0:
            window[: min(fade, window.size)] = np.linspace(
                0.0, 1.0, min(fade, window.size), dtype=np.float32
            )
        if end < n_samples:
            window[-min(fade, window.size) :] = np.linspace(
                1.0, 0.0, min(fade, window.size), dtype=np.float32
            )

        output[start:end] += processed * window
        weight[start:end] += window
        if end >= n_samples:
            break
        start += step

    return output / np.maximum(weight, 1e-6)


def shape_spectral_envelope(
    audio: AudioData,
    *,
    formant_ratio: float = 1.0,
    tilt_db_per_oct: float = 0.0,
    n_fft: int = N_FFT,
    hop_length: int = HOP_LENGTH,
) -> AudioData:
    """Geser formant dan/atau beri tilt pada selubung spektral.

    `formant_ratio` di sini adalah rasio DSP mentah terhadap sinyal input.
    Pipeline yang menghitung kompensasi pitch memakai rasio efektif.
    """
    ratio, tilt = _validate_params(formant_ratio, tilt_db_per_oct)

    if abs(ratio - 1.0) < 1e-6 and abs(tilt) < 1e-6:
        return AudioData(
            samples=audio.samples.copy(),
            sample_rate=audio.sample_rate,
            source=audio.source,
            source_path=audio.source_path,
        )

    if not np.isfinite(audio.samples).all():
        raise ProcessingError("Input mengandung NaN/Inf.")

    output = np.empty_like(audio.samples, dtype=np.float32)
    use_blocks = audio.duration > BLOCK_THRESHOLD_SECONDS
    processor = _shape_channel_blocked if use_blocks else _shape_channel

    for channel in range(audio.channels):
        channel_data = audio.samples[:, channel].astype(np.float32, copy=False)
        output[:, channel] = processor(
            channel_data,
            audio.sample_rate,
            ratio,
            tilt,
            n_fft,
            hop_length,
        )

    if not np.isfinite(output).all():
        raise ProcessingError("Pembentukan selubung menghasilkan NaN/Inf.")

    peak = float(np.max(np.abs(output)))
    if peak < 1e-9:
        raise ProcessingError("Pembentukan selubung menghasilkan output kosong.")
    if peak > PEAK_LIMIT:
        output *= 0.99 / peak
        logger.info("Output spectral shaping di-scale dari peak %.3f", peak)

    logger.info(
        "Spectral shaping: formant %.3f, tilt %+.2f dB/oct, %d Hz, %d kanal, %.2f s",
        ratio,
        tilt,
        audio.sample_rate,
        audio.channels,
        audio.duration,
    )
    return AudioData(
        samples=np.ascontiguousarray(output, dtype=np.float32),
        sample_rate=audio.sample_rate,
        source=audio.source,
        source_path=audio.source_path,
    )



def shift_formant(audio: AudioData, ratio: float) -> AudioData:
    """Apply a formant shift while preserving the fundamental frequency."""
    return shape_spectral_envelope(audio, formant_ratio=ratio)


def apply_spectral_tilt(audio: AudioData, tilt_db_per_oct: float) -> AudioData:
    """Apply a spectral-envelope tilt in decibels per octave."""
    return shape_spectral_envelope(audio, tilt_db_per_oct=tilt_db_per_oct)
