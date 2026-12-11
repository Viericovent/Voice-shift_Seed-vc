"""Uji pembacaan file audio."""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from src.core.CORE_Errors import AudioValidationError
from src.input import AUDIO_InputValidation as validator
from src.input.AUDIO_FileLoader import load_audio


def write_tone(path, seconds: float = 1.0, sample_rate: int = 16000, channels: int = 1) -> None:
    t = np.arange(int(sample_rate * seconds)) / sample_rate
    tone = (0.3 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    data = tone if channels == 1 else np.column_stack([tone] * channels)
    sf.write(str(path), data, sample_rate)


def test_load_mono_wav(tmp_path) -> None:
    path = tmp_path / "mono.wav"
    write_tone(path, channels=1)

    audio = load_audio(path)

    assert audio.samples.dtype == np.float32
    assert audio.samples.ndim == 2
    assert audio.samples.shape[1] == 1
    assert audio.sample_rate == 16000
    assert audio.source == "file"
    assert audio.source_path == path
    assert audio.duration == pytest.approx(1.0, abs=1e-3)


def test_load_stereo_wav(tmp_path) -> None:
    path = tmp_path / "stereo.wav"
    write_tone(path, channels=2)

    audio = load_audio(path)

    assert audio.samples.shape[1] == 2
    assert audio.channel_label == "stereo"


def test_load_flac(tmp_path) -> None:
    path = tmp_path / "tone.flac"
    write_tone(path)
    audio = load_audio(path)
    assert audio.samples.shape[0] == 16000


def test_load_ogg(tmp_path) -> None:
    path = tmp_path / "tone.ogg"
    write_tone(path)
    audio = load_audio(path)
    assert audio.samples.dtype == np.float32
    assert audio.sample_rate == 16000
    assert audio.samples.shape[1] == 1
    assert audio.samples.shape[0] == 16000


def test_corrupt_file_rejected(tmp_path) -> None:
    path = tmp_path / "broken.wav"
    path.write_text("ini bukan audio", encoding="utf-8")
    with pytest.raises(AudioValidationError, match="tidak dapat dibaca"):
        load_audio(path)


def test_zero_frame_file_rejected(tmp_path) -> None:
    path = tmp_path / "empty_frames.wav"
    with sf.SoundFile(str(path), "w", samplerate=16000, channels=1, subtype="PCM_16"):
        pass
    with pytest.raises(AudioValidationError, match="tidak memiliki sampel"):
        load_audio(path)


def test_three_channels_rejected(tmp_path) -> None:
    path = tmp_path / "three.wav"
    data = np.zeros((1600, 3), dtype=np.float32)
    sf.write(str(path), data, 16000)
    with pytest.raises(AudioValidationError, match="mono atau stereo"):
        load_audio(path)


def test_duration_limit_enforced(tmp_path, monkeypatch) -> None:
    path = tmp_path / "long.wav"
    write_tone(path, seconds=1.0)
    monkeypatch.setattr(validator, "MAX_INPUT_DURATION_S", 0.5)
    with pytest.raises(AudioValidationError, match="melebihi batas"):
        load_audio(path)


def test_silent_file_loads_with_flag(tmp_path) -> None:
    path = tmp_path / "silent.wav"
    sf.write(str(path), np.zeros(1600, dtype=np.float32), 16000)
    audio = load_audio(path)
    assert audio.is_silent is True
