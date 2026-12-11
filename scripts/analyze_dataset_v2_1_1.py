"""Manifest, QC, dan segmentasi dataset referensi untuk V2.1.1.

Input dibaca dari cache `data/derived/referensi_analysis/`. File asli tidak
disentuh. Output ditulis ke `experiments/v2_1_1/metadata/`.

Jalankan:
    .venv\\Scripts\\python.exe scripts\\analyze_dataset_v2_1_1.py
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import soundfile as sf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from experiments.shared.ANALYSIS_HilbertEnvelope import band_envelopes, envelope_statistics
from experiments.shared.ANALYSIS_ReferenceFeatures import f0_track, load_mono

CACHE_ROOT = PROJECT_ROOT / "data" / "derived" / "referensi_analysis"
MANIFEST_PATH = CACHE_ROOT / "manifest.json"
FEATURES_PATH = CACHE_ROOT / "features.json"
OUTPUT_DIR = PROJECT_ROOT / "experiments" / "v2_1_1" / "metadata"

ANALYSIS_SR = 16_000
FRAME_SECONDS = 0.025
HOP_SECONDS = 0.010
MIN_GAP_SECONDS = 0.20
MIN_SEGMENT_SECONDS = 0.10


def _db(value: float) -> float:
    return 20.0 * float(np.log10(max(float(value), 1e-12)))


def _frame_rms(samples: np.ndarray, sample_rate: int) -> tuple[np.ndarray, np.ndarray]:
    frame = max(1, int(round(FRAME_SECONDS * sample_rate)))
    hop = max(1, int(round(HOP_SECONDS * sample_rate)))
    if samples.size < frame:
        return np.array([float(np.sqrt(np.mean(samples**2)))], dtype=np.float64), np.array([0.0])
    frames = np.lib.stride_tricks.sliding_window_view(samples, frame)[::hop]
    rms = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1))
    times = np.arange(rms.size, dtype=np.float64) * hop / float(sample_rate)
    return rms, times


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Indeks awal dan akhir (eksklusif) untuk nilai True berurutan."""
    runs: list[tuple[int, int]] = []
    start = None
    for index, value in enumerate(mask):
        if value and start is None:
            start = index
        elif not value and start is not None:
            runs.append((start, index))
            start = None
    if start is not None:
        runs.append((start, mask.size))
    return runs


def _merge_runs(runs: list[tuple[int, int]], max_gap: int) -> list[tuple[int, int]]:
    if not runs:
        return []
    merged = [runs[0]]
    for start, end in runs[1:]:
        prev_start, prev_end = merged[-1]
        if start - prev_end <= max_gap:
            merged[-1] = (prev_start, end)
        else:
            merged.append((start, end))
    return merged


def _segments(
    samples: np.ndarray,
    sample_rate: int,
    f0: np.ndarray,
) -> tuple[list[dict], dict]:
    rms, times = _frame_rms(samples, sample_rate)
    db = 20.0 * np.log10(rms + 1e-12)
    p95 = float(np.percentile(db, 95)) if db.size else -120.0
    valid_db = db[db > -80.0]
    noise_floor = float(np.percentile(valid_db, 10)) if valid_db.size else -120.0
    threshold = max(-55.0, p95 - 35.0, noise_floor + 8.0)
    active = db > threshold
    hop_seconds = HOP_SECONDS
    max_gap = max(1, int(round(MIN_GAP_SECONDS / hop_seconds)))
    speech_runs = _merge_runs(_runs(active), max_gap)

    voiced = f0 > 0.0
    min_frames = max(1, int(round(MIN_SEGMENT_SECONDS / hop_seconds)))
    rows: list[dict] = []
    total_speech = 0.0

    def add_row(start: int, end: int, label: str) -> None:
        nonlocal total_speech
        if end - start < min_frames:
            return
        start_s = float(times[start]) if start < times.size else 0.0
        end_s = float(times[min(end, times.size) - 1] + hop_seconds) if times.size else 0.0
        duration = max(0.0, end_s - start_s)
        count = min(end, voiced.size) - min(start, voiced.size)
        voiced_count = int(np.count_nonzero(voiced[start:end])) if count > 0 else 0
        voiced_ratio = voiced_count / count if count > 0 else 0.0
        segment_db = float(np.mean(db[start:end])) if end > start else -120.0
        rows.append(
            {
                "start_s": round(start_s, 3),
                "end_s": round(end_s, 3),
                "duration_s": round(duration, 3),
                "label": label,
                "voiced_ratio": round(voiced_ratio, 4),
                "mean_rms_dbfs": round(segment_db, 2),
            }
        )
        if label == "speech":
            total_speech += duration

    cursor = 0
    for start, end in speech_runs:
        if start > cursor:
            add_row(cursor, start, "silence")
        add_row(start, end, "speech")
        cursor = end
    if cursor < active.size:
        add_row(cursor, active.size, "silence")

    speech_rows = [row for row in rows if row["label"] == "speech"]
    duration_s = samples.size / float(sample_rate) if sample_rate else 0.0
    summary = {
        "threshold_dbfs": round(threshold, 2),
        "speech_ratio": round(total_speech / duration_s, 4) if duration_s > 0 else 0.0,
        "speech_segments": len(speech_rows),
        "mean_speech_segment_s": round(
            float(np.mean([row["duration_s"] for row in speech_rows])), 3
        )
        if speech_rows
        else 0.0,
        "max_speech_segment_s": round(
            float(np.max([row["duration_s"] for row in speech_rows])), 3
        )
        if speech_rows
        else 0.0,
        "voiced_ratio": round(float(np.mean(voiced)) if voiced.size else 0.0, 4),
    }
    return rows, summary


def _category_medians(records: list[dict]) -> dict[str, dict[str, float]]:
    fields = [
        "duration_s",
        "peak_dbfs",
        "rms_dbfs",
        "silence_ratio",
        "snr_proxy_db",
        "f0_median_hz",
        "voiced_ratio",
        "hnr_db",
        "centroid_hz",
        "tilt_db_per_oct",
        "f1_hz",
        "f2_hz",
    ]
    grouped: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        grouped[str(record["category"])].append(record)
    result: dict[str, dict[str, float]] = {}
    for category, rows in grouped.items():
        result[category] = {}
        for field in fields:
            values = [float(row[field]) for row in rows if row.get(field) is not None]
            result[category][field] = round(float(np.median(values)), 3) if values else float("nan")
    return result


def main() -> int:
    if not MANIFEST_PATH.exists() or not FEATURES_PATH.exists():
        print("Manifest atau fitur tidak ditemukan. Jalankan decode dan ekstraksi fitur V2 dulu.")
        return 1

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    manifest_rows = manifest["files"] if isinstance(manifest, dict) else manifest
    feature_rows = json.loads(FEATURES_PATH.read_text(encoding="utf-8"))
    features_by_path = {
        str(Path(row["path"]).resolve()).casefold(): row for row in feature_rows
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    segment_rows: list[dict] = []
    band_rows: list[dict] = []

    for index, row in enumerate(manifest_rows, start=1):
        if row.get("status") != "ok":
            continue
        cached = Path(row["cached"])
        if not cached.is_absolute():
            cached = PROJECT_ROOT / cached
        features = features_by_path.get(str(cached.resolve()).casefold())
        if features is None:
            print(f"Lewati tanpa fitur: {cached.name}")
            continue

        info = sf.info(str(cached))
        samples = load_mono(cached, ANALYSIS_SR)
        f0 = f0_track(samples, ANALYSIS_SR, method="yin")
        segments, segment_summary = _segments(samples, ANALYSIS_SR, f0)

        envelopes, _ = band_envelopes(samples, ANALYSIS_SR, smoothing_ms=20.0)
        speech_mask = np.zeros(samples.size, dtype=bool)
        for segment in segments:
            if segment["label"] != "speech":
                continue
            start = max(0, int(round(float(segment["start_s"]) * ANALYSIS_SR)))
            end = min(samples.size, int(round(float(segment["end_s"]) * ANALYSIS_SR)))
            if end > start:
                speech_mask[start:end] = True
        band_stats = envelope_statistics(
            envelopes, ANALYSIS_SR, mask=speech_mask if np.any(speech_mask) else None
        )

        original = Path(row["original"])
        record = {
            "file_id": cached.stem,
            "category": row["category"],
            "original_path": str(original),
            "cached_path": str(cached),
            "original_format": original.suffix.casefold().lstrip("."),
            "cached_subtype": info.subtype,
            "sample_rate": int(row["sample_rate"]),
            "channels": int(row["channels"]),
            "duration_s": round(float(row["duration_s"]), 3),
            "peak_dbfs": round(float(row["peak_dbfs"]), 3),
            "rms_dbfs": round(float(row["rms_dbfs"]), 3),
            "dc_offset": round(float(row["dc_offset"]), 6),
            "clipping_ratio": round(float(row["clipping_ratio"]), 6),
            "silence_ratio": round(float(row["silence_ratio"]), 4),
            "noise_floor_dbfs": round(float(features["dynamics"]["noise_floor_dbfs"]), 3),
            "snr_proxy_db": round(float(features["dynamics"]["snr_proxy_db"]), 3),
            "dynamic_range_db": round(float(features["dynamics"]["dynamic_range_db"]), 3),
            "crest_factor_db": round(float(features["dynamics"]["crest_factor_db"]), 3),
            "f0_median_hz": round(float(features["f0"]["f0_median_hz"]), 3),
            "f0_p10_hz": round(float(features["f0"]["f0_p10_hz"]), 3),
            "f0_p90_hz": round(float(features["f0"]["f0_p90_hz"]), 3),
            "f0_range_st": round(float(features["f0"]["f0_range_st"]), 3),
            "voiced_ratio": round(float(features["f0"]["voiced_ratio"]), 4),
            "hnr_db": round(float(features["hnr_db"]), 3)
            if features.get("hnr_db") is not None
            else None,
            "centroid_hz": round(float(features["spectral"]["centroid_hz"]), 3),
            "bandwidth_hz": round(float(features["spectral"]["bandwidth_hz"]), 3),
            "rolloff85_hz": round(float(features["spectral"]["rolloff85_hz"]), 3),
            "flatness": round(float(features["spectral"]["flatness"]), 6),
            "tilt_db_per_oct": round(float(features["spectral"]["tilt_db_per_oct"]), 3),
            "f1_hz": round(float(features["formants"]["f1_hz"]), 3),
            "f2_hz": round(float(features["formants"]["f2_hz"]), 3),
            "f3_hz": round(float(features["formants"]["f3_hz"]), 3),
            "speech_ratio": segment_summary["speech_ratio"],
            "speech_segments": segment_summary["speech_segments"],
            "mean_speech_segment_s": segment_summary["mean_speech_segment_s"],
            "max_speech_segment_s": segment_summary["max_speech_segment_s"],
            "music_reverb_status": "belum diverifikasi",
            "music_reverb_note": "Tidak ada detektor tervalidasi; perlu listening test.",
        }
        records.append(record)

        for segment_index, segment in enumerate(segments, start=1):
            segment_rows.append(
                {
                    "file_id": cached.stem,
                    "category": row["category"],
                    "segment_index": segment_index,
                    **segment,
                }
            )

        for band in band_stats:
            band_rows.append(
                {
                    "file_id": cached.stem,
                    "category": row["category"],
                    **band,
                }
            )

        print(f"[{index:02d}/{len(manifest_rows)}] {cached.name}: speech {segment_summary['speech_ratio']:.2f}, F0 {record['f0_median_hz']:.0f} Hz")

    records.sort(key=lambda item: (item["category"], item["file_id"].casefold()))
    segment_rows.sort(key=lambda item: (item["category"], item["file_id"].casefold(), item["segment_index"]))
    band_rows.sort(key=lambda item: (item["category"], item["file_id"].casefold(), item["band_hz"]))

    fieldnames = list(records[0].keys()) if records else []
    with (OUTPUT_DIR / "dataset_manifest.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    with (OUTPUT_DIR / "segments.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(segment_rows[0].keys()))
        writer.writeheader()
        writer.writerows(segment_rows)

    with (OUTPUT_DIR / "band_envelope_summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(band_rows[0].keys()))
        writer.writeheader()
        writer.writerows(band_rows)

    medians = _category_medians(records)
    payload = {
        "generated_by": "scripts/analyze_dataset_v2_1_1.py",
        "analysis_sample_rate": ANALYSIS_SR,
        "frame_seconds": FRAME_SECONDS,
        "hop_seconds": HOP_SECONDS,
        "files": records,
        "category_medians": medians,
        "notes": [
            "File asli tidak diubah.",
            "Segmen speech memakai ambang energi relatif p95 dikurangi 40 dB, minimum -55 dBFS.",
            "Status musik dan reverb belum diverifikasi karena tidak ada detektor tervalidasi.",
            "Formant LPC adalah indikator arah, bukan ground truth.",
        ],
    }
    (OUTPUT_DIR / "dataset_manifest.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"Ditulis: {OUTPUT_DIR / 'dataset_manifest.csv'}")
    print(f"Ditulis: {OUTPUT_DIR / 'dataset_manifest.json'}")
    print(f"Ditulis: {OUTPUT_DIR / 'segments.csv'}")
    print(f"Ditulis: {OUTPUT_DIR / 'band_envelope_summary.csv'}")
    print(f"Total file: {len(records)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
