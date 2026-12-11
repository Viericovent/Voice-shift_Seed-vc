"""Bangun profil adaptive dari metadata eksperimen L1 V2.1.1.

Skrip ini membaca manifest dan segments, menghitung energi 5 pita pada frame
speech, lalu menulis tabel persentil ke `config/adaptive_profiles.json`.
File audio asli tidak diubah.

Jalankan:
    .venv\\Scripts\\python.exe scripts\\build_adaptive_profiles.py
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.CONFIG_Settings import (
    ADAPTIVE_BANDS_HZ,
    ADAPTIVE_HOP,
    ADAPTIVE_N_FFT,
    ADAPTIVE_PROFILES_PATH,
)
from experiments.shared.ANALYSIS_ReferenceFeatures import load_mono
from src.processing.DSP_AdaptiveSpectrum import band_energy_db

MANIFEST_PATH = PROJECT_ROOT / "experiments" / "v2_1_1" / "metadata" / "dataset_manifest.json"
SEGMENTS_PATH = PROJECT_ROOT / "experiments" / "v2_1_1" / "metadata" / "segments.csv"
SAMPLE_RATE = 48000
CATEGORIES = ("lumine", "furina")
PERCENTILES = tuple(float(value) for value in range(101))


def load_manifest() -> list[dict]:
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Manifest tidak ditemukan: {MANIFEST_PATH}")
    payload = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    files = payload.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("Manifest tidak memiliki daftar files yang valid.")
    return files


def load_segments() -> list[dict]:
    if not SEGMENTS_PATH.exists():
        raise FileNotFoundError(f"Segments tidak ditemukan: {SEGMENTS_PATH}")
    with SEGMENTS_PATH.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def speech_mask(
    file_id: str,
    n_frames: int,
    segments: list[dict],
    sample_rate: int = SAMPLE_RATE,
    hop: int = ADAPTIVE_HOP,
) -> np.ndarray:
    mask = np.zeros(n_frames, dtype=bool)
    times = np.arange(n_frames, dtype=np.float64) * float(hop) / float(sample_rate)
    for segment in segments:
        if segment.get("file_id") != file_id:
            continue
        if segment.get("label") != "speech":
            continue
        start = float(segment["start_s"])
        end = float(segment["end_s"])
        mask |= (times >= start) & (times < end)
    return mask


def category_frames(
    category: str,
    files: list[dict],
    segments: list[dict],
) -> tuple[np.ndarray, int, int]:
    rows = [row for row in files if row.get("category") == category]
    if not rows:
        raise ValueError(f"Tidak ada file untuk kategori {category}.")

    chunks: list[np.ndarray] = []
    used_files = 0
    for row in rows:
        cached_path = Path(str(row["cached_path"]))
        if not cached_path.exists():
            raise FileNotFoundError(
                f"File cache untuk {row.get('file_id')} tidak ditemukan: {cached_path}"
            )
        samples = load_mono(cached_path, SAMPLE_RATE)
        band_db = band_energy_db(
            samples,
            SAMPLE_RATE,
            n_fft=ADAPTIVE_N_FFT,
            hop=ADAPTIVE_HOP,
            bands=ADAPTIVE_BANDS_HZ,
        )
        mask = speech_mask(str(row["file_id"]), band_db.shape[0], segments)
        if not np.any(mask):
            continue
        chunks.append(band_db[mask])
        used_files += 1

    if not chunks:
        raise ValueError(f"Tidak ada frame speech untuk kategori {category}.")
    frames = np.vstack(chunks)
    return frames, used_files, int(frames.shape[0])


def build_profiles() -> dict:
    files = load_manifest()
    segments = load_segments()
    profiles: dict[str, dict] = {}
    for category in CATEGORIES:
        frames, source_files, speech_frames = category_frames(category, files, segments)
        table = np.percentile(frames, PERCENTILES, axis=0)
        profiles[category] = {
            "label": category.capitalize(),
            "source_files": source_files,
            "speech_frames": speech_frames,
            "experimental": category == "lumine",
            "band_db": np.round(table, 3).tolist(),
        }
        medians = np.median(frames, axis=0)
        print(
            f"{category:8s} file={source_files:2d} frame={speech_frames:6d} "
            f"median={np.round(medians, 2).tolist()}"
        )
    return {
        "version": 1,
        "generated": datetime.now().strftime("%Y-%m-%d"),
        "method": "stft_band_energy_percentile",
        "sample_rate": SAMPLE_RATE,
        "n_fft": ADAPTIVE_N_FFT,
        "hop": ADAPTIVE_HOP,
        "bands_hz": [[float(low), float(high)] for low, high in ADAPTIVE_BANDS_HZ],
        "percentiles": list(PERCENTILES),
        "profiles": profiles,
    }


def write_profiles(payload: dict) -> Path:
    path = Path(ADAPTIVE_PROFILES_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    temporary.replace(path)
    return path


def main() -> int:
    payload = build_profiles()
    path = write_profiles(payload)
    size_kb = path.stat().st_size / 1024.0
    print(f"Profil ditulis: {path} ({size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
