"""Pembacaan file audio menjadi AudioData."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import soundfile as sf

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import AudioValidationError
from src.input.AUDIO_InputValidation import (
    validate_channels,
    validate_duration,
    validate_file_path,
    validate_samples,
)

logger = logging.getLogger(__name__)


def load_audio(path: str | Path) -> AudioData:
    """Muat file audio lokal menjadi AudioData float32 (n, kanal)."""
    p = validate_file_path(path)

    try:
        info = sf.info(str(p))
    except Exception as exc:  # soundfile melempar tipe berbeda per kasus
        logger.warning("Gagal membaca metadata %s: %s", p, exc)
        raise AudioValidationError("File audio tidak dapat dibaca atau rusak.") from exc

    validate_channels(info.channels)
    validate_duration(info.duration)

    try:
        data, sample_rate = sf.read(str(p), dtype="float32", always_2d=True)
    except Exception as exc:
        logger.warning("Gagal membaca sampel %s: %s", p, exc)
        raise AudioValidationError("File audio tidak dapat dibaca atau rusak.") from exc

    validate_samples(data)

    audio = AudioData(
        samples=np.ascontiguousarray(data, dtype=np.float32),
        sample_rate=int(sample_rate),
        source="file",
        source_path=p,
    )
    logger.info(
        "File dimuat: %s | %.2f s | %d Hz | %d kanal",
        p.name,
        audio.duration,
        audio.sample_rate,
        audio.channels,
    )
    return audio
