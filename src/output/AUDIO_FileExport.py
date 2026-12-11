"""Ekspor audio ke file lokal (WAV 16-bit dan FLAC)."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import soundfile as sf

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ExportError

logger = logging.getLogger(__name__)

SUPPORTED_FORMATS = {
    "wav": ("WAV", "PCM_16", ".wav"),
    "flac": ("FLAC", "PCM_16", ".flac"),
}


def _validate(audio: AudioData) -> None:
    if audio.samples.size == 0:
        raise ExportError("Tidak ada audio untuk disimpan.")
    if not np.isfinite(audio.samples).all():
        raise ExportError("Audio mengandung nilai tidak valid (NaN/Inf).")
    if float(np.max(np.abs(audio.samples))) > 1.0:
        raise ExportError("Audio melebihi batas amplitudo dan tidak bisa disimpan.")
    if audio.channels not in (1, 2):
        raise ExportError("Hanya audio mono atau stereo yang dapat disimpan.")


def _write(audio: AudioData, path: str | Path, fmt: str) -> Path:
    fmt = fmt.lower().lstrip(".")
    if fmt not in SUPPORTED_FORMATS:
        raise ExportError(f"Format '{fmt}' tidak didukung.")
    soundfile_format, subtype, suffix = SUPPORTED_FORMATS[fmt]

    target = Path(path)
    if target.suffix.lower() != suffix:
        target = target.with_suffix(suffix)

    _validate(audio)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        sf.write(
            str(target),
            audio.samples,
            audio.sample_rate,
            subtype=subtype,
            format=soundfile_format,
        )
    except Exception as exc:
        logger.error("Gagal menulis %s %s: %s", fmt.upper(), target, exc)
        raise ExportError("File audio gagal disimpan.") from exc

    logger.info("Ekspor %s: %s (%.2f s)", fmt.upper(), target, audio.duration)
    return target


def write_wav(audio: AudioData, path: str | Path, subtype: str = "PCM_16") -> Path:
    """Tulis AudioData ke WAV. Dipakai untuk file sementara dan ekspor."""
    target = Path(path)
    _validate(audio)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(target), audio.samples, audio.sample_rate, subtype=subtype, format="WAV")
    except Exception as exc:
        logger.error("Gagal menulis WAV %s: %s", target, exc)
        raise ExportError("File audio gagal disimpan.") from exc
    return target


def write_flac(audio: AudioData, path: str | Path) -> Path:
    """Tulis AudioData ke FLAC 16-bit."""
    return _write(audio, path, "flac")


def export_audio(audio: AudioData, path: str | Path, fmt: str = "wav") -> Path:
    return _write(audio, path, fmt)
