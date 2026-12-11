"""Uji ekspor WAV dan FLAC."""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ExportError
from src.output.AUDIO_FileExport import export_audio, write_flac, write_wav

SR = 44100


def make(channels: int = 1, seconds: float = 0.5) -> AudioData:
    t = np.arange(int(SR * seconds)) / SR
    mono = (0.4 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    samples = np.column_stack([mono] * channels)
    return AudioData(samples=samples, sample_rate=SR, source="file")


def test_wav_roundtrip(tmp_path) -> None:
    audio = make()
    path = write_wav(audio, tmp_path / "hasil.wav")
    data, sr = sf.read(str(path), always_2d=True)
    assert sr == SR
    assert data.shape == audio.samples.shape
    assert abs(float(np.max(np.abs(data))) - 0.4) < 0.01
    info = sf.info(str(path))
    assert info.subtype == "PCM_16"


def test_flac_roundtrip(tmp_path) -> None:
    audio = make()
    path = write_flac(audio, tmp_path / "hasil.flac")
    assert path.suffix == ".flac"
    data, sr = sf.read(str(path), always_2d=True)
    assert sr == SR
    assert data.shape == audio.samples.shape
    info = sf.info(str(path))
    assert info.format == "FLAC"
    assert info.subtype == "PCM_16"


def test_stereo_preserved(tmp_path) -> None:
    audio = make(channels=2)
    path = export_audio(audio, tmp_path / "stereo.wav", "wav")
    data, _sr = sf.read(str(path), always_2d=True)
    assert data.shape[1] == 2


def test_suffix_added_when_missing(tmp_path) -> None:
    audio = make()
    path = export_audio(audio, tmp_path / "tanpa_suffix", "wav")
    assert path.suffix == ".wav"
    assert path.exists()


def test_parent_directories_created(tmp_path) -> None:
    audio = make()
    path = export_audio(audio, tmp_path / "a" / "b" / "c.wav", "wav")
    assert path.exists()


def test_unknown_format_rejected(tmp_path) -> None:
    with pytest.raises(ExportError, match="tidak didukung"):
        export_audio(make(), tmp_path / "x.mp3", "mp3")


def test_nan_rejected(tmp_path) -> None:
    samples = make().samples.copy()
    samples[0, 0] = np.inf
    audio = AudioData(samples=samples, sample_rate=SR, source="file")
    with pytest.raises(ExportError, match="tidak valid"):
        export_audio(audio, tmp_path / "x.wav", "wav")


def test_over_range_rejected(tmp_path) -> None:
    samples = make().samples * 3.0
    audio = AudioData(samples=samples, sample_rate=SR, source="file")
    with pytest.raises(ExportError, match="melebihi batas"):
        export_audio(audio, tmp_path / "x.wav", "wav")
