"""Preprocessing: channel, DC offset, silence, noise reduction, headroom."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

from config.CONFIG_Settings import PREPROCESS_HEADROOM_DBFS
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import AudioValidationError
from src.processing.DSP_NoiseReduction import reduce_noise

logger = logging.getLogger(__name__)

SILENCE_PEAK_THRESHOLD = 1e-6
DC_REPORT_THRESHOLD = 1e-4


@dataclass(frozen=True)
class PreprocessResult:
    audio: AudioData
    notes: tuple[str, ...]
    dc_offset: float
    gain_db: float
    noise_reduction_applied: bool


def remove_dc_offset(samples: np.ndarray) -> tuple[np.ndarray, float]:
    """Kurangi rata-rata per kanal. Mengembalikan sinyal baru dan offset maksimum."""
    mean = samples.mean(axis=0, keepdims=True, dtype=np.float64)
    cleaned = (samples.astype(np.float64) - mean).astype(np.float32)
    return cleaned, float(np.max(np.abs(mean)))


def normalize_headroom(
    samples: np.ndarray, target_dbfs: float = PREPROCESS_HEADROOM_DBFS
) -> tuple[np.ndarray, float]:
    """Set peak ke target dBFS dengan satu gain untuk semua kanal."""
    peak = float(np.max(np.abs(samples)))
    if peak <= 0.0:
        return samples.copy(), 0.0

    target = float(10.0 ** (target_dbfs / 20.0))
    gain = target / peak
    gain_db = 20.0 * float(np.log10(gain))
    return (samples * gain).astype(np.float32), gain_db


def preprocess(
    audio: AudioData,
    nr_enabled: bool = False,
    nr_strength: float = 0.5,
    target_headroom_dbfs: float = PREPROCESS_HEADROOM_DBFS,
) -> PreprocessResult:
    """Siapkan audio sebelum DSP.

    Sample rate tidak diubah. Kanal dipertahankan (mono tetap mono, stereo tetap
    stereo). Normalisasi memakai satu gain global agar keseimbangan antar kanal
    tidak berubah.
    """
    samples = np.array(audio.samples, dtype=np.float32, copy=True)

    if samples.ndim != 2 or samples.shape[1] not in (1, 2):
        raise AudioValidationError("Format audio internal tidak valid.")
    if not np.isfinite(samples).all():
        raise AudioValidationError("Audio mengandung nilai tidak valid (NaN/Inf).")

    notes: list[str] = []

    samples, dc = remove_dc_offset(samples)
    if dc > DC_REPORT_THRESHOLD:
        notes.append(f"DC offset dihapus ({dc:.4f})")

    peak = float(np.max(np.abs(samples)))
    if peak < SILENCE_PEAK_THRESHOLD:
        raise AudioValidationError(
            "Audio tidak memiliki sinyal (silent). Rekam ulang atau pilih file lain."
        )

    nr_applied = False
    if nr_enabled:
        strength = float(np.clip(nr_strength, 0.0, 1.0))
        if strength > 0.0:
            samples = reduce_noise(samples, audio.sample_rate, strength)
            nr_applied = True
            notes.append(f"Noise reduction diterapkan (kekuatan {strength:.2f})")

    samples, gain_db = normalize_headroom(samples, target_headroom_dbfs)
    notes.append(f"Headroom {target_headroom_dbfs:+.1f} dBFS (gain {gain_db:+.1f} dB)")

    if not np.isfinite(samples).all():
        raise AudioValidationError("Preprocessing menghasilkan nilai tidak valid (NaN/Inf).")

    result_audio = AudioData(
        samples=np.ascontiguousarray(samples, dtype=np.float32),
        sample_rate=audio.sample_rate,
        source=audio.source,
        source_path=audio.source_path,
    )

    logger.info(
        "Preprocessing selesai: %d Hz, %d kanal, peak %.4f, gain %+.1f dB, NR=%s",
        result_audio.sample_rate,
        result_audio.channels,
        result_audio.peak,
        gain_db,
        nr_applied,
    )
    return PreprocessResult(
        audio=result_audio,
        notes=tuple(notes),
        dc_offset=dc,
        gain_db=gain_db,
        noise_reduction_applied=nr_applied,
    )
