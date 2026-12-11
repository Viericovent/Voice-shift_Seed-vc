"""Uji model preset dan penyimpanan JSON."""

from __future__ import annotations

import json

import pytest

from config.CONFIG_BuiltinPresets import BUILTIN_PRESETS, builtin_presets
from src.core.CORE_PresetStore import Preset, PresetStore


def test_builtin_presets_with_expected_names() -> None:
    names = [preset.name for preset in builtin_presets()]
    assert names == ["Lumine", "Furina"]
    assert all(preset.builtin for preset in BUILTIN_PRESETS)


def test_builtin_values_within_ranges() -> None:
    for preset in BUILTIN_PRESETS:
        assert -12 <= preset.pitch_semitone <= 12
        assert -6.0 <= preset.brightness_db <= 6.0
        assert len(preset.eq_gains_db) == 5
        assert all(-12.0 <= gain <= 12.0 for gain in preset.eq_gains_db)
        assert -6.0 <= preset.timbre_tilt_db_per_oct <= 6.0
        assert 0.0 <= preset.compression_amount <= 1.0
        if preset.formant_ratio is not None:
            assert 0.80 <= preset.formant_ratio <= 1.25
        if preset.target_f0_hz is not None:
            assert 80.0 <= preset.target_f0_hz <= 450.0


def test_character_presets_use_target_f0() -> None:
    lumine = next(p for p in BUILTIN_PRESETS if p.name == "Lumine")
    furina = next(p for p in BUILTIN_PRESETS if p.name == "Furina")
    for preset in (lumine, furina):
        assert preset.target_f0_hz is not None
        assert preset.formant_ratio is not None
        assert preset.formant_ratio > 1.0
        assert preset.compression_amount > 0.0
        assert preset.timbre_tilt_db_per_oct > 0.0
        assert preset.adaptive_profile is not None
        assert preset.adaptive_strength == 1.0


def test_roundtrip_dict() -> None:
    preset = Preset(
        name="Uji",
        pitch_semitone=3,
        brightness_db=1.5,
        eq_gains_db=(-2.0, 0.0, 4.0, 2.0, -1.0),
        hpf_enabled=True,
        formant_ratio=1.08,
        timbre_tilt_db_per_oct=2.5,
        compression_amount=0.4,
        target_f0_hz=300.0,
        adaptive_profile="furina",
        adaptive_strength=0.75,
        created="2026-11-25 12:00",
    )
    restored = Preset.from_dict(preset.to_dict())
    assert restored.name == preset.name
    assert restored.pitch_semitone == preset.pitch_semitone
    assert restored.brightness_db == preset.brightness_db
    assert restored.eq_gains_db == preset.eq_gains_db
    assert restored.hpf_enabled is True
    assert restored.formant_ratio == 1.08
    assert restored.timbre_tilt_db_per_oct == 2.5
    assert restored.compression_amount == 0.4
    assert restored.target_f0_hz == 300.0
    assert restored.adaptive_profile == "furina"
    assert restored.adaptive_strength == 0.75
    assert restored.created == preset.created


def test_old_preset_without_character_fields_still_loads() -> None:
    restored = Preset.from_dict(
        {
            "name": "Lama",
            "params": {
                "pitch_semitone": 2,
                "brightness_db": 0.5,
                "eq_gains_db": [0, 0, 0, 0, 0],
                "hpf_enabled": False,
            },
        }
    )
    assert restored.formant_ratio is None
    assert restored.timbre_tilt_db_per_oct == 0.0
    assert restored.compression_amount == 0.0
    assert restored.target_f0_hz is None
    assert restored.adaptive_profile is None
    assert restored.adaptive_strength == 0.0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "x" * 41},
        {"name": "A", "pitch_semitone": 13},
        {"name": "A", "brightness_db": 7.0},
        {"name": "A", "eq_gains_db": (0.0, 0.0, 0.0)},
        {"name": "A", "eq_gains_db": (0.0, 0.0, 13.0, 0.0, 0.0)},
        {"name": "A", "nr_strength": 1.5},
        {"name": "A", "formant_ratio": 0.5},
        {"name": "A", "formant_ratio": 1.5},
        {"name": "A", "timbre_tilt_db_per_oct": 7.0},
        {"name": "A", "compression_amount": 1.2},
        {"name": "A", "target_f0_hz": 500.0},
        {"name": "A", "adaptive_strength": 1.5},
        {"name": "A", "adaptive_profile": "   "},
    ],
)
def test_invalid_preset_rejected(kwargs) -> None:
    with pytest.raises(ValueError):
        Preset(**kwargs)


def test_store_roundtrip(tmp_path) -> None:
    store = PresetStore(tmp_path / "user_presets.json")
    presets = [
        PresetStore.new_preset("Satu", pitch_semitone=2),
        PresetStore.new_preset("Dua", brightness_db=-1.5, hpf_enabled=True),
    ]
    store.save(presets)

    loaded = store.load()
    assert [p.name for p in loaded] == ["Satu", "Dua"]
    assert loaded[1].brightness_db == -1.5
    assert loaded[0].created
    assert not (tmp_path / "user_presets.json.tmp").exists()


def test_store_missing_file_returns_empty(tmp_path) -> None:
    assert PresetStore(tmp_path / "tidak_ada.json").load() == []


def test_store_corrupt_json_returns_empty(tmp_path) -> None:
    path = tmp_path / "rusak.json"
    path.write_text("{bukan json", encoding="utf-8")
    assert PresetStore(path).load() == []


def test_store_non_list_returns_empty(tmp_path) -> None:
    path = tmp_path / "objek.json"
    path.write_text(json.dumps({"name": "x"}), encoding="utf-8")
    assert PresetStore(path).load() == []


def test_store_skips_invalid_entries(tmp_path) -> None:
    path = tmp_path / "campur.json"
    payload = [
        {"name": "Valid", "params": {"pitch_semitone": 2}},
        {"name": "", "params": {}},
        {"nama": "Salah"},
        {"name": "Gain Rusak", "params": {"eq_gains_db": [0, 0, 99, 0, 0]}},
    ]
    path.write_text(json.dumps(payload), encoding="utf-8")

    loaded = PresetStore(path).load()
    assert [p.name for p in loaded] == ["Valid"]
    assert loaded[0].pitch_semitone == 2


def test_upsert_replaces_case_insensitively() -> None:
    presets = [PresetStore.new_preset("Suara"), PresetStore.new_preset("Lain")]
    updated = PresetStore.upsert(presets, PresetStore.new_preset("suara", pitch_semitone=5))
    assert len(updated) == 2
    names = [p.name for p in updated]
    assert "Suara" not in names
    assert "suara" in names


def test_remove_by_name() -> None:
    presets = [PresetStore.new_preset("A"), PresetStore.new_preset("B")]
    remaining = PresetStore.remove(presets, "a")
    assert [p.name for p in remaining] == ["B"]
