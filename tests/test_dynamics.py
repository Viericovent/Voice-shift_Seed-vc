"""Uji kompresor dinamika."""

from __future__ import annotations

import numpy as np
import pytest

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError
from src.processing.DSP_Dynamics import (
    CompressorSettings,
    compress,
    settings_from_amount,
)


def dynamic_signal(seconds: float = 4.0, sr: int = 16000) -> AudioData:
    """Sinyal dengan bagian keras dan lembut bergantian."""
    t = np.arange(int(sr * seconds)) / sr
    level = np.where((t % 1.0) < 0.5, 0.6, 0.03).astype(np.float32)
    samples = (level * np.sin(2 * np.pi * 220.0 * t)).astype(np.float32)
    return AudioData(samples=samples[:, None], sample_rate=sr, source="file")


def frame_rms_db(audio: AudioData, frame: int = 400) -> np.ndarray:
    mono = audio.to_mono()
    count = mono.size // frame
    frames = mono[: count * frame].reshape(count, frame)
    rms = np.sqrt(np.mean(frames**2, axis=1) + 1e-20)
    return 20.0 * np.log10(rms + 1e-12)


def dynamic_range_db(audio: AudioData) -> float:
    values = frame_rms_db(audio)
    return float(np.percentile(values, 90) - np.percentile(values, 10))


def test_amount_zero_is_bypass() -> None:
    audio = dynamic_signal()
    result = compress(audio, settings_from_amount(0.0))
    assert np.array_equal(result.samples, audio.samples)
    assert result.samples is not audio.samples


def test_amount_mapping_is_monotonic() -> None:
    settings = [settings_from_amount(a) for a in (0.0, 0.25, 0.5, 0.75, 1.0)]
    thresholds = [s.threshold_db for s in settings]
    ratios = [s.ratio for s in settings]
    makeups = [s.makeup_db for s in settings]
    assert thresholds == sorted(thresholds, reverse=True)
    assert ratios == sorted(ratios)
    assert makeups == sorted(makeups)
    assert settings[0].ratio == pytest.approx(1.0)
    assert settings[-1].ratio == pytest.approx(4.0)
    assert settings[-1].threshold_db == pytest.approx(-30.0)


def test_compression_reduces_dynamic_range() -> None:
    audio = dynamic_signal()
    result = compress(audio, settings_from_amount(1.0))
    assert dynamic_range_db(result) < dynamic_range_db(audio) - 3.0
    assert np.isfinite(result.samples).all()
    assert float(np.max(np.abs(result.samples))) <= 0.999


def test_compression_preserves_shape_and_rate() -> None:
    audio = dynamic_signal()
    result = compress(audio, settings_from_amount(0.6))
    assert result.samples.shape == audio.samples.shape
    assert result.sample_rate == audio.sample_rate
    assert result.duration == pytest.approx(audio.duration, abs=1e-9)


def test_stereo_link_keeps_channels_balanced() -> None:
    mono = dynamic_signal().samples
    stereo = AudioData(
        samples=np.concatenate([mono, 0.5 * mono], axis=1), sample_rate=16000, source="file"
    )
    result = compress(stereo, settings_from_amount(0.8))
    ratio = np.abs(result.samples[:, 0]) / np.maximum(
        np.abs(result.samples[:, 1]), 1e-9
    )
    voiced = np.abs(result.samples[:, 1]) > 1e-3
    assert float(np.median(ratio[voiced])) == pytest.approx(2.0, rel=0.02)


def test_silence_stays_silent() -> None:
    audio = AudioData(samples=np.zeros((8000, 1), dtype=np.float32), sample_rate=16000, source="file")
    result = compress(audio, settings_from_amount(1.0))
    assert float(np.max(np.abs(result.samples))) < 1e-6


@pytest.mark.parametrize(
    "kwargs",
    [
        {"threshold_db": 5.0},
        {"ratio": 0.5},
        {"attack_ms": 0.0},
        {"release_ms": 1.0},
        {"makeup_db": 30.0},
        {"knee_db": -1.0},
    ],
)
def test_invalid_settings_rejected(kwargs) -> None:
    with pytest.raises(ValueError):
        CompressorSettings(**kwargs)


def test_compress_rejects_nan_input() -> None:
    samples = np.zeros((1000, 1), dtype=np.float32)
    samples[10, 0] = np.nan
    audio = AudioData(samples=samples, sample_rate=16000, source="file")
    with pytest.raises(ProcessingError):
        compress(audio, settings_from_amount(0.5))
