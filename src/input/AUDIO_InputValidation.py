"""Validasi input audio sebelum masuk pipeline."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from config.CONFIG_Settings import MAX_INPUT_DURATION_S, MAX_INPUT_SIZE_MB
from src.core.CORE_Errors import AudioValidationError

SUPPORTED_EXTENSIONS = {".wav", ".flac", ".ogg"}
SUPPORTED_LABEL = "WAV, FLAC, atau OGG"


def validate_file_path(path: str | Path) -> Path:
    """Periksa keberadaan, tipe, ekstensi, dan ukuran file."""
    p = Path(path).expanduser()

    if not p.exists():
        raise AudioValidationError("File tidak ditemukan.")
    if not p.is_file():
        raise AudioValidationError("Path yang dipilih bukan file.")

    if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise AudioValidationError(
            f"Format '{p.suffix or 'tanpa ekstensi'}' tidak didukung. Gunakan {SUPPORTED_LABEL}."
        )

    size_bytes = p.stat().st_size
    if size_bytes == 0:
        raise AudioValidationError("File kosong (0 byte) dan tidak dapat dibaca.")

    size_mb = size_bytes / (1024 * 1024)
    if size_mb > MAX_INPUT_SIZE_MB:
        raise AudioValidationError(
            f"Ukuran file {size_mb:.1f} MB melebihi batas {MAX_INPUT_SIZE_MB} MB."
        )

    return p


def validate_duration(seconds: float) -> None:
    if seconds <= 0:
        raise AudioValidationError("Audio tidak memiliki sampel.")
    if seconds > MAX_INPUT_DURATION_S:
        raise AudioValidationError(
            f"Durasi audio {seconds / 60:.1f} menit melebihi batas "
            f"{MAX_INPUT_DURATION_S / 60:.0f} menit."
        )


def validate_channels(channels: int) -> None:
    if channels < 1:
        raise AudioValidationError("Audio tidak memiliki kanal.")
    if channels > 2:
        raise AudioValidationError(
            f"Audio memiliki {channels} kanal. Hanya mono atau stereo yang didukung."
        )


def validate_samples(samples: np.ndarray) -> None:
    if samples.size == 0:
        raise AudioValidationError("Audio tidak memiliki sampel.")
    if not np.isfinite(samples).all():
        raise AudioValidationError("Audio mengandung nilai tidak valid (NaN/Inf).")
