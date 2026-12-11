"""Pipeline pemrosesan: preprocessing + pitch + karakter + EQ + dynamics."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from config.CONFIG_AdaptiveProfiles import load_adaptive_profile
from config.CONFIG_Settings import OUTPUT_PEAK_DBFS, PREPROCESS_HEADROOM_DBFS
from src.core.CORE_AudioData import AudioData
from src.processing.DSP_AdaptiveSpectrum import apply_adaptive_gain
from src.processing.DSP_Dynamics import compress, settings_from_amount
from src.processing.DSP_Equalizer import EQ_BANDS_HZ, HPF_HZ, apply_eq
from src.processing.DSP_PitchShift import shift_pitch, shift_pitch_to_target
from src.processing.AUDIO_OutputNormalization import finalize_output
from src.processing.AUDIO_Preprocessing import preprocess
from src.processing.DSP_SpectralEnvelope import (
    FORMANT_RATIO_MAX as EFFECTIVE_FORMANT_MAX,
    FORMANT_RATIO_MIN as EFFECTIVE_FORMANT_MIN,
    shape_spectral_envelope,
)


@dataclass(frozen=True)
class ProcessParams:
    pitch_semitone: int = 0
    eq_gains_db: tuple[float, ...] = (0.0, 0.0, 0.0, 0.0, 0.0)
    brightness_db: float = 0.0
    hpf_enabled: bool = False
    hpf_hz: float = HPF_HZ
    nr_enabled: bool = False
    nr_strength: float = 0.5
    headroom_dbfs: float = PREPROCESS_HEADROOM_DBFS
    output_peak_dbfs: float = OUTPUT_PEAK_DBFS
    # V2: parameter karakter
    formant_ratio: float | None = None
    timbre_tilt_db_per_oct: float = 0.0
    compression_amount: float = 0.0
    target_f0_hz: float | None = None
    adaptive_profile: str | None = None
    adaptive_strength: float = 0.0


@dataclass(frozen=True)
class ProcessResult:
    audio: AudioData
    notes: tuple[str, ...] = field(default_factory=tuple)
    applied_pitch_semitone: float | None = None
    input_f0_hz: float | None = None


def _eq_note(params: ProcessParams) -> str | None:
    active = [g for g in params.eq_gains_db if abs(g) >= 0.05]
    if not active and abs(params.brightness_db) < 0.05 and not params.hpf_enabled:
        return None
    bands = "/".join(f"{g:+.0f}" for g in params.eq_gains_db)
    parts = [f"EQ {bands} dB"]
    if abs(params.brightness_db) >= 0.05:
        parts.append(f"Brightness {params.brightness_db:+.1f} dB")
    if params.hpf_enabled:
        parts.append(f"HPF {params.hpf_hz:.0f} Hz")
    return " · ".join(parts)


def process_audio(audio: AudioData, params: ProcessParams) -> ProcessResult:
    pre = preprocess(
        audio,
        nr_enabled=params.nr_enabled,
        nr_strength=params.nr_strength,
        target_headroom_dbfs=params.headroom_dbfs,
    )

    input_f0 = None
    if params.target_f0_hz is not None:
        shifted, applied_semitone, input_f0 = shift_pitch_to_target(
            pre.audio, params.target_f0_hz
        )
        pitch_note = (
            f"Target F0 {params.target_f0_hz:.0f} Hz "
            f"(input {input_f0:.0f} Hz → {applied_semitone:+.1f} st)"
        )
    else:
        shifted = shift_pitch(pre.audio, params.pitch_semitone)
        applied_semitone = float(params.pitch_semitone)
        pitch_note = f"Pitch {params.pitch_semitone:+d} semitone"

    # Formant dinyatakan relatif terhadap suara sumber. Pitch shift ikut
    # menggeser formant sebesar rasio pitch, jadi kompensasinya dibagi rasio.
    # None = pemrosesan formant dimatikan (kompatibel dengan preset lama).
    pitch_ratio = 2.0 ** (applied_semitone / 12.0)
    if params.formant_ratio is None:
        effective_formant = 1.0
        clipped_formant = 1.0
    else:
        effective_formant = params.formant_ratio / pitch_ratio
        clipped_formant = float(
            np.clip(effective_formant, EFFECTIVE_FORMANT_MIN, EFFECTIVE_FORMANT_MAX)
        )

    shaped = shape_spectral_envelope(
        shifted,
        formant_ratio=clipped_formant,
        tilt_db_per_oct=params.timbre_tilt_db_per_oct,
    )

    adaptive_note: str | None = None
    if params.adaptive_profile is not None and params.adaptive_strength > 0.001:
        profile = load_adaptive_profile(params.adaptive_profile)
        shaped, adaptive_stats = apply_adaptive_gain(
            shaped,
            profile,
            params.adaptive_strength,
        )
        if adaptive_stats.applied:
            adaptive_note = (
                f"Adaptive {params.adaptive_strength * 100:.0f}% "
                f"({params.adaptive_profile})"
            )
        else:
            adaptive_note = f"Adaptive dilewati: {adaptive_stats.reason}"

    equalized = apply_eq(
        shaped,
        params.eq_gains_db,
        brightness_db=params.brightness_db,
        hpf_enabled=params.hpf_enabled,
        hpf_hz=params.hpf_hz,
    )
    compressed = compress(
        equalized, settings_from_amount(params.compression_amount)
    )
    final = finalize_output(compressed, params.output_peak_dbfs)

    notes = list(pre.notes)
    notes.append(pitch_note)
    if params.formant_ratio is not None and (
        abs(params.formant_ratio - 1.0) >= 1e-3 or abs(pitch_ratio - 1.0) >= 1e-3
    ):
        notes.append(
            f"Formant {params.formant_ratio:.2f}× (β efektif {clipped_formant:.2f})"
        )
    if abs(params.timbre_tilt_db_per_oct) >= 0.05:
        notes.append(f"Tilt {params.timbre_tilt_db_per_oct:+.1f} dB/okt")
    if adaptive_note is not None:
        notes.append(adaptive_note)
    if params.compression_amount > 0.005:
        notes.append(f"Compression {params.compression_amount * 100:.0f}%")
    eq_note = _eq_note(params)
    if eq_note is not None:
        notes.append(eq_note)
    notes.append(f"Peak {params.output_peak_dbfs:.1f} dBFS")

    return ProcessResult(
        audio=final,
        notes=tuple(notes),
        applied_pitch_semitone=applied_semitone,
        input_f0_hz=input_f0,
    )


__all__ = ["ProcessParams", "ProcessResult", "process_audio", "EQ_BANDS_HZ"]
