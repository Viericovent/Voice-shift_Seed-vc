"""Uji integrasi stage adaptive ke pipeline."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from src.core.CORE_AudioData import AudioData
from src.pipeline.CORE_AudioPipeline import ProcessParams, process_audio

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "pipeline_baseline.npz"


def baseline_audio() -> AudioData:
    data = np.load(FIXTURE)
    return AudioData(
        samples=data["input_samples"].astype(np.float32),
        sample_rate=int(data["input_sr"]),
        source="fixture",
    )


def baseline_output() -> np.ndarray:
    data = np.load(FIXTURE)
    return data["output_samples"].astype(np.float32)


def test_default_params_match_pre_adaptive_baseline() -> None:
    result = process_audio(baseline_audio(), ProcessParams())
    assert np.array_equal(result.audio.samples, baseline_output())


def test_adaptive_strength_zero_matches_baseline() -> None:
    result = process_audio(
        baseline_audio(),
        ProcessParams(adaptive_profile="furina", adaptive_strength=0.0),
    )
    assert np.array_equal(result.audio.samples, baseline_output())
    assert not any(note.startswith("Adaptive") for note in result.notes)


def test_adaptive_strength_full_changes_output_and_keeps_shape() -> None:
    audio = baseline_audio()
    result = process_audio(
        audio,
        ProcessParams(adaptive_profile="furina", adaptive_strength=1.0),
    )
    assert result.audio.samples.shape == audio.samples.shape
    assert result.audio.sample_rate == audio.sample_rate
    assert np.all(np.isfinite(result.audio.samples))
    assert not np.array_equal(result.audio.samples, baseline_output())
    assert any("Adaptive 100% (furina)" in note for note in result.notes)
    peak = float(np.max(np.abs(result.audio.samples)))
    assert peak <= 10 ** (-1.0 / 20.0) + 1e-3


def test_adaptive_half_strength_reports_percentage() -> None:
    result = process_audio(
        baseline_audio(),
        ProcessParams(adaptive_profile="lumine", adaptive_strength=0.5),
    )
    assert any("Adaptive 50% (lumine)" in note for note in result.notes)


def test_unknown_adaptive_profile_is_bypassed_with_note() -> None:
    result = process_audio(
        baseline_audio(),
        ProcessParams(adaptive_profile="tidak_ada", adaptive_strength=1.0),
    )
    assert any("Adaptive dilewati: profile_missing" in note for note in result.notes)
    assert np.array_equal(result.audio.samples, baseline_output())


def test_adaptive_params_default_to_bypass() -> None:
    params = ProcessParams()
    assert params.adaptive_profile is None
    assert params.adaptive_strength == 0.0


@pytest.mark.parametrize("strength", [0.25, 0.5, 0.75, 1.0])
def test_adaptive_strength_keeps_output_valid(strength: float) -> None:
    result = process_audio(
        baseline_audio(),
        ProcessParams(adaptive_profile="furina", adaptive_strength=strength),
    )
    assert np.all(np.isfinite(result.audio.samples))
    assert result.audio.duration == pytest.approx(2.0, abs=1e-6)
