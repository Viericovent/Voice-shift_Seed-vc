"""Uji pemuat profil adaptive."""

from __future__ import annotations

import json
from pathlib import Path

from config.CONFIG_AdaptiveProfiles import (
    available_profiles,
    clear_cache,
    load_adaptive_profile,
)

BANDS = [[80, 300], [300, 800], [800, 2000], [2000, 4000], [4000, 8000]]


def write_payload(
    path: Path,
    *,
    percentiles: list[float] | None = None,
    band_db: list[list[float]] | None = None,
    names: tuple[str, ...] = ("furina", "lumine"),
) -> Path:
    table = band_db or [
        [0.0, 10.0, 20.0, -10.0, -20.0],
        [1.0, 11.0, 21.0, -9.0, -19.0],
        [2.0, 12.0, 22.0, -8.0, -18.0],
    ]
    payload = {
        "version": 1,
        "bands_hz": BANDS,
        "percentiles": percentiles or [0.0, 50.0, 100.0],
        "profiles": {
            name: {
                "label": name.capitalize(),
                "source_files": 1,
                "speech_frames": 3,
                "experimental": name == "lumine",
                "band_db": table,
            }
            for name in names
        },
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_builtin_profiles_load() -> None:
    clear_cache()
    furina = load_adaptive_profile("furina")
    lumine = load_adaptive_profile("lumine")
    assert furina is not None
    assert lumine is not None
    assert furina.band_db.shape == (101, 5)
    assert lumine.band_db.shape == (101, 5)
    assert furina.experimental is False
    assert lumine.experimental is True


def test_missing_file_returns_none(tmp_path: Path) -> None:
    clear_cache()
    assert load_adaptive_profile("furina", path=tmp_path / "missing.json") is None


def test_malformed_json_returns_none(tmp_path: Path) -> None:
    clear_cache()
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_adaptive_profile("furina", path=path) is None


def test_wrong_shape_returns_none(tmp_path: Path) -> None:
    clear_cache()
    path = write_payload(tmp_path / "wrong.json", band_db=[[0.0, 1.0, 2.0, 3.0]])
    assert load_adaptive_profile("furina", path=path) is None


def test_non_monotonic_percentiles_return_none(tmp_path: Path) -> None:
    clear_cache()
    path = write_payload(tmp_path / "percentiles.json", percentiles=[0.0, 60.0, 50.0])
    assert load_adaptive_profile("furina", path=path) is None


def test_unknown_name_returns_none(tmp_path: Path) -> None:
    clear_cache()
    path = write_payload(tmp_path / "valid.json")
    assert load_adaptive_profile("unknown", path=path) is None


def test_available_profiles_lists_keys(tmp_path: Path) -> None:
    clear_cache()
    path = write_payload(tmp_path / "valid.json")
    assert available_profiles(path=path) == ("furina", "lumine")


def test_clear_cache_allows_reload(tmp_path: Path) -> None:
    clear_cache()
    path = write_payload(tmp_path / "valid.json")
    first = load_adaptive_profile("furina", path=path)
    clear_cache()
    second = load_adaptive_profile("furina", path=path)
    assert first is not None
    assert second is not None
    assert first.band_db.shape == second.band_db.shape
