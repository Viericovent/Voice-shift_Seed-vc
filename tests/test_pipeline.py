"""Uji pipeline L5."""

from __future__ import annotations

import numpy as np
import pytest

from src.analysis.ANALYSIS_PitchAutocorrelation import estimate_f0
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import AudioValidationError
from src.pipeline.CORE_AudioPipeline import ProcessParams, process_audio


def tone(freq: float = 220.0, seconds: float = 0.8, sr: int = 16000) -> AudioData:
    t = np.arange(int(sr * seconds)) / sr
    samples = (0.3 * np.sin(2 * np.pi * freq * t)).astype(np.float32)[:, None]
    return AudioData(samples=samples, sample_rate=sr, source="file")


def median_f0(audio: AudioData, fmax: float = 800.0) -> float:
    _, f0 = estimate_f0(audio.samples, audio.sample_rate, fmax=fmax)
    voiced = f0[f0 > 0]
    assert voiced.size > 0
    return float(np.median(voiced))


def test_pipeline_zero_pitch_keeps_duration_and_rate() -> None:
    audio = tone()
    result = process_audio(audio, ProcessParams(pitch_semitone=0))
    assert result.audio.duration == pytest.approx(audio.duration, abs=1e-6)
    assert result.audio.sample_rate == audio.sample_rate
    assert any("Headroom" in note for note in result.notes)
    assert any("Pitch +0" in note for note in result.notes)


def test_pipeline_pitch_up() -> None:
    audio = tone(220.0)
    result = process_audio(audio, ProcessParams(pitch_semitone=12))
    _, f0 = estimate_f0(result.audio.samples, result.audio.sample_rate, fmax=600)
    voiced = f0[f0 > 0]
    assert float(np.median(voiced)) == pytest.approx(440.0, rel=0.03)


def test_pipeline_noise_reduction_note() -> None:
    audio = tone()
    result = process_audio(
        audio, ProcessParams(pitch_semitone=0, nr_enabled=True, nr_strength=0.5)
    )
    assert any("Noise reduction" in note for note in result.notes)


def test_pipeline_silence_rejected() -> None:
    audio = AudioData(
        samples=np.zeros((1600, 1), dtype=np.float32), sample_rate=16000, source="file"
    )
    with pytest.raises(AudioValidationError, match="silent"):
        process_audio(audio, ProcessParams())


def test_flat_eq_adds_no_note() -> None:
    result = process_audio(tone(), ProcessParams())
    assert not any("EQ" in note for note in result.notes)


def test_active_eq_adds_note() -> None:
    result = process_audio(
        tone(),
        ProcessParams(eq_gains_db=(3.0, 0.0, 0.0, 0.0, 0.0), brightness_db=1.5, hpf_enabled=True),
    )
    note = next(note for note in result.notes if note.startswith("EQ"))
    assert "Brightness +1.5 dB" in note
    assert "HPF 80 Hz" in note


def test_eq_runs_after_pitch() -> None:
    from src.processing.DSP_Equalizer import apply_eq
    from src.processing.DSP_PitchShift import shift_pitch
    from src.processing.AUDIO_OutputNormalization import finalize_output
    from src.processing.AUDIO_Preprocessing import preprocess

    audio = tone(220.0)
    params = ProcessParams(pitch_semitone=7, eq_gains_db=(6.0, -3.0, 0.0, 9.0, 2.0), brightness_db=-2.0)

    manual = finalize_output(
        apply_eq(
            shift_pitch(preprocess(audio).audio, 7),
            params.eq_gains_db,
            brightness_db=params.brightness_db,
        )
    )
    result = process_audio(audio, params)
    assert np.allclose(result.audio.samples, manual.samples, atol=1e-6)


def test_formant_stage_adds_note_and_keeps_f0() -> None:
    result = process_audio(tone(220.0), ProcessParams(formant_ratio=1.10))
    assert any(note.startswith("Formant 1.10×") for note in result.notes)
    assert median_f0(result.audio) == pytest.approx(220.0, rel=0.03)


def test_formant_compensates_pitch_ratio() -> None:
    result = process_audio(
        tone(220.0), ProcessParams(pitch_semitone=12, formant_ratio=1.00)
    )
    note = next(note for note in result.notes if note.startswith("Formant"))
    assert "β efektif 0.50" in note
    assert median_f0(result.audio) == pytest.approx(440.0, rel=0.03)


def test_target_f0_mode_overrides_pitch_slider() -> None:
    result = process_audio(
        tone(200.0), ProcessParams(pitch_semitone=7, target_f0_hz=400.0)
    )
    assert result.input_f0_hz == pytest.approx(200.0, rel=0.03)
    assert result.applied_pitch_semitone == pytest.approx(12.0, abs=0.4)
    assert median_f0(result.audio) == pytest.approx(400.0, rel=0.03)
    assert any(note.startswith("Target F0 400 Hz") for note in result.notes)


def test_compression_stage_adds_note() -> None:
    result = process_audio(tone(220.0), ProcessParams(compression_amount=0.5))
    assert any(note.startswith("Compression 50%") for note in result.notes)


def test_character_pipeline_preserves_duration() -> None:
    audio = tone(200.0, seconds=1.0)
    result = process_audio(
        audio,
        ProcessParams(
            target_f0_hz=320.0,
            formant_ratio=1.10,
            timbre_tilt_db_per_oct=4.0,
            compression_amount=0.5,
        ),
    )
    assert result.audio.duration == pytest.approx(audio.duration, abs=1e-6)
    assert result.audio.sample_rate == audio.sample_rate


def test_combined_character_params_are_finite_and_limited() -> None:
    result = process_audio(
        tone(200.0),
        ProcessParams(
            target_f0_hz=320.0,
            formant_ratio=1.10,
            timbre_tilt_db_per_oct=4.0,
            compression_amount=0.85,
            eq_gains_db=(0.0, -3.0, 0.0, 0.0, 2.0),
            brightness_db=0.5,
            hpf_enabled=True,
        ),
    )
    assert np.isfinite(result.audio.samples).all()
    peak = float(np.max(np.abs(result.audio.samples)))
    assert peak <= 10 ** (-1.0 / 20.0) + 1e-3
    assert any("Tilt +4.0 dB/okt" in note for note in result.notes)
    assert any("Compression 85%" in note for note in result.notes)
