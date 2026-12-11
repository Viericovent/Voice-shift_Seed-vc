"""Pemuat profil adaptive dari `config/adaptive_profiles.json`.

Modul ini hanya membaca dan memvalidasi data. Tidak ada logika DSP di sini.
Jika file hilang atau rusak, pemanggil menerima None dan pipeline melakukan
bypass tanpa menghentikan aplikasi.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np

from config.CONFIG_Settings import ADAPTIVE_PROFILES_PATH
from src.processing.DSP_AdaptiveSpectrum import AdaptiveProfile

logger = logging.getLogger(__name__)

_CACHE: dict[tuple[str, int], dict | None] = {}


def _read_payload(path: Path) -> dict | None:
    try:
        stat = path.stat()
    except OSError as exc:
        logger.warning("Profil adaptive tidak ditemukan (%s): %s", path, exc)
        return None

    key = (str(path), int(stat.st_mtime_ns))
    if key in _CACHE:
        return _CACHE[key]

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Profil adaptive tidak bisa dibaca (%s): %s", path, exc)
        _CACHE[key] = None
        return None

    if not isinstance(payload, dict):
        logger.warning("Format profil adaptive bukan objek: %s", path)
        _CACHE[key] = None
        return None
    if not isinstance(payload.get("profiles"), dict):
        logger.warning("Profil adaptive tidak memiliki objek profiles: %s", path)
        _CACHE[key] = None
        return None

    _CACHE[key] = payload
    return payload


def _bands(payload: dict) -> tuple[tuple[float, float], ...]:
    raw = payload.get("bands_hz")
    if not isinstance(raw, list) or not raw:
        raise ValueError("bands_hz tidak valid.")
    bands: list[tuple[float, float]] = []
    for item in raw:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError("Setiap pita harus berisi dua nilai.")
        bands.append((float(item[0]), float(item[1])))
    return tuple(bands)


def _percentiles(payload: dict) -> tuple[float, ...]:
    raw = payload.get("percentiles")
    if not isinstance(raw, list) or len(raw) < 2:
        raise ValueError("percentiles tidak valid.")
    values = tuple(float(value) for value in raw)
    steps = np.diff(np.asarray(values, dtype=np.float64))
    if not np.all(steps > 0.0):
        raise ValueError("percentiles harus naik.")
    return values


def load_adaptive_profile(
    name: str,
    path: Path | None = None,
) -> AdaptiveProfile | None:
    """Muat satu profil berdasarkan nama. None jika tidak valid."""
    profile_path = Path(path) if path is not None else Path(ADAPTIVE_PROFILES_PATH)
    payload = _read_payload(profile_path)
    if payload is None:
        return None

    key = str(name).strip().lower()
    if not key:
        logger.warning("Nama profil adaptive kosong.")
        return None

    profiles = payload.get("profiles", {})
    entry = profiles.get(key)
    if not isinstance(entry, dict):
        logger.warning("Profil adaptive '%s' tidak ada di %s.", name, profile_path)
        return None

    try:
        bands = _bands(payload)
        percentiles = _percentiles(payload)
        band_db = np.asarray(entry.get("band_db"), dtype=np.float64)
        profile = AdaptiveProfile(
            name=key,
            bands_hz=bands,
            percentiles=percentiles,
            band_db=band_db,
            experimental=bool(entry.get("experimental", False)),
        )
    except (TypeError, ValueError) as exc:
        logger.warning("Profil adaptive '%s' tidak valid: %s", name, exc)
        return None

    return profile


def available_profiles(path: Path | None = None) -> tuple[str, ...]:
    """Nama profil yang tersedia, terurut."""
    profile_path = Path(path) if path is not None else Path(ADAPTIVE_PROFILES_PATH)
    payload = _read_payload(profile_path)
    if payload is None:
        return ()
    profiles = payload.get("profiles", {})
    if not isinstance(profiles, dict):
        return ()
    return tuple(sorted(str(key) for key in profiles))


def clear_cache() -> None:
    """Kosongkan cache. Dipakai oleh test."""
    _CACHE.clear()


__all__ = ["available_profiles", "clear_cache", "load_adaptive_profile"]
