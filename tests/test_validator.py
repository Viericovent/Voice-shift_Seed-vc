"""Uji validasi input."""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from src.core.CORE_Errors import AudioValidationError
from src.input import AUDIO_InputValidation as validator


def write_wav(path, seconds: float = 1.0, sample_rate: int = 16000) -> None:
    t = np.arange(int(sample_rate * seconds)) / sample_rate
    data = (0.2 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    sf.write(str(path), data, sample_rate)


def test_missing_file(tmp_path) -> None:
    with pytest.raises(AudioValidationError, match="tidak ditemukan"):
        validator.validate_file_path(tmp_path / "missing.wav")


def test_directory_rejected(tmp_path) -> None:
    with pytest.raises(AudioValidationError, match="bukan file"):
        validator.validate_file_path(tmp_path)


def test_empty_file_rejected(tmp_path) -> None:
    path = tmp_path / "empty.wav"
    path.write_bytes(b"")
    with pytest.raises(AudioValidationError, match="kosong"):
        validator.validate_file_path(path)


def test_unsupported_extension_rejected(tmp_path) -> None:
    path = tmp_path / "note.txt"
    path.write_text("bukan audio", encoding="utf-8")
    with pytest.raises(AudioValidationError, match="tidak didukung"):
        validator.validate_file_path(path)


def test_size_limit(tmp_path, monkeypatch) -> None:
    path = tmp_path / "big.wav"
    write_wav(path, seconds=1.0)
    monkeypatch.setattr(validator, "MAX_INPUT_SIZE_MB", 0.001)
    with pytest.raises(AudioValidationError, match="melebihi batas"):
        validator.validate_file_path(path)


def test_duration_limits() -> None:
    with pytest.raises(AudioValidationError, match="tidak memiliki sampel"):
        validator.validate_duration(0)
    with pytest.raises(AudioValidationError, match="melebihi batas"):
        validator.validate_duration(601)


def test_channel_limit() -> None:
    validator.validate_channels(1)
    validator.validate_channels(2)
    with pytest.raises(AudioValidationError, match="mono atau stereo"):
        validator.validate_channels(3)


def test_non_finite_samples_rejected() -> None:
    data = np.zeros((10, 1), dtype=np.float32)
    data[0, 0] = np.nan
    with pytest.raises(AudioValidationError, match="NaN"):
        validator.validate_samples(data)
