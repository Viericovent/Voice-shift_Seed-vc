"""Ekstrak fitur akustik seluruh dataset referensi ke JSON/CSV.

Input : data/derived/referensi_analysis/manifest.json
Output: data/derived/referensi_analysis/features.json
        data/derived/referensi_analysis/features.csv

Jalankan:
    .venv\\Scripts\\python.exe scripts\\extract_reference_features.py
"""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import asdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.shared.ANALYSIS_ReferenceFeatures import extract_file_features  # noqa: E402

CACHE_ROOT = PROJECT_ROOT / "data" / "derived" / "referensi_analysis"


def _flatten(record: dict) -> dict:
    flat: dict[str, object] = {}
    for key, value in record.items():
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                flat[f"{key}.{sub_key}"] = sub_value
        elif isinstance(value, list):
            flat[key] = "; ".join(str(item) for item in value)
        else:
            flat[key] = value
    return flat


def main() -> int:
    manifest_path = CACHE_ROOT / "manifest.json"
    if not manifest_path.exists():
        print("manifest.json belum ada; jalankan prepare_reference_dataset.py dulu.")
        return 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = [item for item in manifest["files"] if item["status"] == "ok"]
    print(f"Ekstraksi fitur {len(entries)} file...")

    results = []
    for index, entry in enumerate(entries, start=1):
        path = PROJECT_ROOT / entry["cached"]
        print(
            f"[{index:2d}/{len(entries)}] {entry['category']:5s} {path.name[:55]}",
            end=" ... ",
            flush=True,
        )
        features = extract_file_features(path, entry["category"])
        payload = asdict(features)
        payload["original"] = entry["original"]
        payload["duration_s"] = entry["duration_s"]
        results.append(payload)
        print(
            f"F0 {features.f0['f0_median_hz']:6.1f} Hz  "
            f"F1 {features.formants['f1_hz']:6.0f}  "
            f"tilt {features.spectral['tilt_db_per_oct']:+5.1f}"
        )

    (CACHE_ROOT / "features.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    rows = [_flatten(item) for item in results]
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)

    with (CACHE_ROOT / "features.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSelesai: {len(results)} file -> {CACHE_ROOT / 'features.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
