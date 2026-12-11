"""Preset bawaan VoiceShift.

Nilai di sini adalah konfigurasi parameter, bukan algoritma DSP baru.
Ubah angka pada file ini untuk menyesuaikan preset bawaan.
"""

from __future__ import annotations

from src.core.CORE_PresetStore import Preset

BUILTIN_PRESETS: tuple[Preset, ...] = (
    Preset(
        name="Lumine",
        pitch_semitone=0,
        brightness_db=0.5,
        eq_gains_db=(0.0, -3.0, 0.0, 0.0, 2.0),
        hpf_enabled=True,
        formant_ratio=1.10,
        timbre_tilt_db_per_oct=4.0,
        compression_amount=0.85,
        target_f0_hz=322.0,
        adaptive_profile="lumine",
        adaptive_strength=1.0,
        builtin=True,
    ),
    Preset(
        name="Furina",
        pitch_semitone=0,
        brightness_db=0.5,
        eq_gains_db=(0.0, -3.0, 0.0, 1.0, 1.0),
        hpf_enabled=True,
        formant_ratio=1.12,
        timbre_tilt_db_per_oct=4.5,
        compression_amount=0.80,
        target_f0_hz=320.0,
        adaptive_profile="furina",
        adaptive_strength=1.0,
        builtin=True,
    ),
)


def builtin_presets() -> tuple[Preset, ...]:
    return BUILTIN_PRESETS
