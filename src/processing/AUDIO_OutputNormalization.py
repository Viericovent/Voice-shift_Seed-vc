"""Tahap akhir pipeline: normalisasi peak dan validasi output."""

from __future__ import annotations

import logging

import numpy as np

from config.CONFIG_Settings import OUTPUT_PEAK_DBFS
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError

logger = logging.getLogger(__name__)

MIN_PEAK = 1e-9


def finalize_output(audio: AudioData, peak_dbfs: float = OUTPUT_PEAK_DBFS) -> AudioData:
    """Normalisasi peak ke `peak_dbfs`, clamp, lalu validasi output."""
    samples = audio.samples
    if samples.size == 0:
        raise ProcessingError("Output kosong.")
    if not np.isfinite(samples).all():
        raise ProcessingError("Output mengandung NaN/Inf.")

    peak = float(np.max(np.abs(samples)))
    if peak < MIN_PEAK:
        raise ProcessingError("Output tidak memiliki sinyal (silence).")

    target = 10.0 ** (peak_dbfs / 20.0)
    scaled = np.clip(samples * (target / peak), -1.0, 1.0).astype(np.float32, copy=False)

    result = AudioData(
        samples=np.ascontiguousarray(scaled),
        sample_rate=audio.sample_rate,
        source=audio.source,
        source_path=audio.source_path,
    )

    if result.sample_rate != audio.sample_rate:
        raise ProcessingError("Sample rate output berubah.")
    if result.samples.shape != audio.samples.shape:
        raise ProcessingError("Panjang atau jumlah kanal output berubah.")
    if not np.isfinite(result.samples).all():
        raise ProcessingError("Output tidak valid setelah normalisasi.")

    logger.info(
        "Output final: peak %.2f dBFS, %.2f s, %d Hz, %d kanal",
        peak_dbfs,
        result.duration,
        result.sample_rate,
        result.channels,
    )
    return result
