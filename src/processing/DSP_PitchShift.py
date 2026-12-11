"""Pitch shifting dengan phase vocoder librosa."""

from __future__ import annotations

import logging

import librosa
import numpy as np

from config.CONFIG_Settings import (
    PITCH_MAX_SEMITONE,
    PITCH_MIN_SEMITONE,
    TARGET_F0_MAX_HZ,
    TARGET_F0_MIN_HZ,
)
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError

logger = logging.getLogger(__name__)

N_FFT = 2048
HOP_LENGTH = 512
AUTO_PITCH_MAX_SEMITONE = 18.0


def _fit_length(samples: np.ndarray, target: int) -> np.ndarray:
    if samples.size > target:
        return samples[:target].astype(np.float32, copy=False)
    if samples.size < target:
        return np.pad(samples, (0, target - samples.size)).astype(np.float32)
    return samples.astype(np.float32, copy=False)


def estimate_median_f0(audio: AudioData, max_seconds: float = 20.0) -> float | None:
    """Median F0 voiced dari sinyal, untuk mode target F0.

    Memakai YIN (cepat) pada maksimum 20 detik pertama. Frame berenergi rendah
    diabaikan agar silence tidak menarik median ke bawah.
    """
    mono = audio.to_mono().astype(np.float32, copy=False)
    limit = min(mono.size, int(audio.sample_rate * max_seconds))
    segment = mono[:limit]
    if segment.size < N_FFT:
        segment = np.pad(segment, (0, N_FFT - segment.size))

    f0 = librosa.yin(
        segment,
        fmin=65.0,
        fmax=500.0,
        sr=audio.sample_rate,
        frame_length=N_FFT,
        hop_length=HOP_LENGTH,
    )

    frames = librosa.util.frame(
        segment, frame_length=N_FFT, hop_length=HOP_LENGTH
    ).T
    rms = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1))
    n = min(f0.size, rms.size)
    if n == 0:
        return None
    f0 = f0[:n]
    rms = rms[:n]
    threshold = max(1e-6, float(np.max(rms)) * 0.05)
    voiced = f0[(rms >= threshold) & np.isfinite(f0) & (f0 >= 65.0)]
    if voiced.size == 0:
        return None
    return float(np.median(voiced))


def _shift_pitch_float(audio: AudioData, semitones: float, max_abs: float) -> AudioData:
    """Implementasi pitch shift untuk nilai float (dipakai mode target F0)."""
    value = float(semitones)
    if not np.isfinite(value) or abs(value) > max_abs + 1e-9:
        raise ProcessingError(
            f"Pitch {value:+.2f} di luar rentang yang diizinkan ±{max_abs:.0f} semitone."
        )

    if abs(value) < 1e-6:
        return AudioData(
            samples=audio.samples.copy(),
            sample_rate=audio.sample_rate,
            source=audio.source,
            source_path=audio.source_path,
        )

    n_samples = audio.samples.shape[0]
    output = np.empty_like(audio.samples, dtype=np.float32)

    for channel in range(audio.channels):
        channel_data = audio.samples[:, channel]
        if channel_data.size < N_FFT:
            channel_data = np.pad(channel_data, (0, N_FFT - channel_data.size))

        shifted = librosa.effects.pitch_shift(
            y=channel_data,
            sr=audio.sample_rate,
            n_steps=value,
            n_fft=N_FFT,
            hop_length=HOP_LENGTH,
            window="hann",
        )
        output[:, channel] = _fit_length(shifted, n_samples)

    if not np.isfinite(output).all():
        raise ProcessingError("Pitch shifting menghasilkan nilai tidak valid (NaN/Inf).")

    peak = float(np.max(np.abs(output)))
    if peak > 0.999:
        output *= 0.99 / peak
        logger.info("Output pitch di-scale dari peak %.3f agar tidak clipping", peak)

    logger.info(
        "Pitch shift %+.2f semitone: %d Hz, %d kanal, %.2f s",
        value,
        audio.sample_rate,
        audio.channels,
        n_samples / audio.sample_rate,
    )
    return AudioData(
        samples=np.ascontiguousarray(output, dtype=np.float32),
        sample_rate=audio.sample_rate,
        source=audio.source,
        source_path=audio.source_path,
    )


def shift_pitch_to_target(
    audio: AudioData,
    target_f0_hz: float,
    max_semitones: float = AUTO_PITCH_MAX_SEMITONE,
) -> tuple[AudioData, float, float]:
    """Geser pitch agar median F0 mendekati target.

    Mengembalikan (audio, semitone_dipakai, f0_input_hz). Semitone dibatasi
    `max_semitones` agar file dengan F0 sangat rendah tidak dipaksa ekstrem.
    """
    target = float(target_f0_hz)
    if not np.isfinite(target) or not TARGET_F0_MIN_HZ <= target <= TARGET_F0_MAX_HZ:
        raise ProcessingError(
            f"Target F0 {target} Hz di luar rentang "
            f"{TARGET_F0_MIN_HZ:.0f}..{TARGET_F0_MAX_HZ:.0f} Hz."
        )

    input_f0 = estimate_median_f0(audio)
    if input_f0 is None:
        raise ProcessingError(
            "F0 input tidak terdeteksi. Matikan mode target F0 atau gunakan audio bersuara."
        )

    semitones = 12.0 * float(np.log2(target / input_f0))
    semitones = float(np.clip(semitones, -max_semitones, max_semitones))
    # Selisih di bawah 0.05 st tidak terdengar; lewati phase vocoder agar
    # tidak menambah artefak saat target sudah sama dengan F0 input.
    if abs(semitones) < 0.05:
        semitones = 0.0
    shifted = _shift_pitch_float(audio, semitones, max_semitones)
    logger.info(
        "Target F0 %.1f Hz: input %.1f Hz -> %+.2f semitone (hasil %.1f Hz)",
        target,
        input_f0,
        semitones,
        input_f0 * 2 ** (semitones / 12.0),
    )
    return shifted, semitones, input_f0


def shift_pitch(audio: AudioData, semitones: int) -> AudioData:
    """Geser pitch tanpa mengubah durasi.

    Setiap kanal diproses terpisah agar stereo tetap stereo.
    """
    if not isinstance(semitones, int):
        raise ProcessingError("Pitch harus berupa bilangan bulat semitone.")
    if not PITCH_MIN_SEMITONE <= semitones <= PITCH_MAX_SEMITONE:
        raise ProcessingError(
            f"Pitch {semitones} di luar rentang {PITCH_MIN_SEMITONE}..{PITCH_MAX_SEMITONE}."
        )
    return _shift_pitch_float(audio, float(semitones), float(PITCH_MAX_SEMITONE))
