"""Uji tahap akhir: normalisasi peak dan validasi output."""

from __future__ import annotations

import numpy as np
import pytest

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError
from src.processing.AUDIO_OutputNormalization import finalize_output

SR = 16000


def make(amplitude: float = 0.3, seconds: float = 0.5, channels: int = 1) -> AudioData:
    t = np.arange(int(SR * seconds)) / SR
    mono = amplitude * np.sin(2 * np.pi * 440 * t)
    samples = np.column_stack([mono] * channels).astype(np.float32)
    return AudioData(samples=samples, sample_rate=SR, source="file")


def peak_db(audio: AudioData) -> float:
    return 20 * np.log10(float(np.max(np.abs(audio.samples))))


def test_normalizes_peak_to_minus_one_dbfs() -> None:
    result = finalize_output(make(0.2))
    assert peak_db(result) == pytest.approx(-1.0, abs=0.05)


def test_boosts_quiet_signal() -> None:
    result = finalize_output(make(0.01))
    assert peak_db(result) == pytest.approx(-1.0, abs=0.05)
    assert float(np.max(np.abs(result.samples))) > 0.5


def test_loud_signal_is_attenuated_not_clipped() -> None:
    audio = make(0.99)
    result = finalize_output(audio)
    assert float(np.max(np.abs(result.samples))) <= 1.0
    assert peak_db(result) == pytest.approx(-1.0, abs=0.05)


def test_duration_rate_and_channels_preserved() -> None:
    audio = make(0.3, 0.7, channels=2)
    result = finalize_output(audio)
    assert result.samples.shape == audio.samples.shape
    assert result.sample_rate == audio.sample_rate
    assert result.duration == pytest.approx(audio.duration, abs=1e-9)
    assert result.samples.dtype == np.float32


def test_input_not_modified() -> None:
    audio = make(0.2)
    before = audio.samples.copy()
    finalize_output(audio)
    assert np.array_equal(audio.samples, before)


def test_silence_rejected() -> None:
    audio = AudioData(
        samples=np.zeros((SR, 1), dtype=np.float32), sample_rate=SR, source="file"
    )
    with pytest.raises(ProcessingError, match="silence"):
        finalize_output(audio)


def test_nan_rejected() -> None:
    samples = make(0.2).samples.copy()
    samples[10, 0] = np.nan
    audio = AudioData(samples=samples, sample_rate=SR, source="file")
    with pytest.raises(ProcessingError, match="NaN"):
        finalize_output(audio)


def test_custom_target_peak() -> None:
    result = finalize_output(make(0.2), peak_dbfs=-3.0)
    assert peak_db(result) == pytest.approx(-3.0, abs=0.05)
