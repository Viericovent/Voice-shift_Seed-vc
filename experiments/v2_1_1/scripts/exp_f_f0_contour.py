"""Eksperimen F: F0 contour mapping dibanding global pitch shift.

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_f_f0_contour.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import librosa
import numpy as np
from scipy.signal import medfilt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    ANALYSIS_DIR,
    AUDIO_DIR,
    CONFIG_DIR,
    SR,
    f0_contour,
    load_audio,
    load_manifest,
    normalize_loudness,
    save_wav,
    stft_band_db,
    write_json,
)
from experiments.shared.ANALYSIS_ReferenceFeatures import f0_statistics, f0_track, load_mono

TARGET_CATEGORY = "furina"
SOURCES = ["17-09-2026 08.00", "17-09-2026 08.03", "17-09-2026 07.48(2)"]
CHUNK_SECONDS = 0.20
HOP_SECONDS = 0.10
OUT_DIR = AUDIO_DIR / "f0"


def target_f0_values(category: str) -> np.ndarray:
    values = []
    for row in load_manifest():
        if row["category"] != category:
            continue
        y = load_mono(row["cached_path"], 16000)
        f0 = f0_track(y, 16000, method="yin")
        values.append(f0[f0 > 0])
    if not values:
        raise ValueError("Target tidak memiliki F0 voiced")
    return np.concatenate(values)


def map_contour(
    source_f0: np.ndarray,
    target_values: np.ndarray,
    scale_strength: float = 0.5,
) -> tuple[np.ndarray, np.ndarray]:
    voiced = source_f0 > 0
    log_source = np.log2(source_f0[voiced])
    log_source = medfilt(log_source, kernel_size=5)
    log_target = np.log2(target_values)
    source_center = float(np.median(log_source))
    source_scale = float(np.percentile(log_source, 75) - np.percentile(log_source, 25))
    target_center = float(np.median(log_target))
    target_scale = float(np.percentile(log_target, 75) - np.percentile(log_target, 25))
    scale = 1.0 + scale_strength * ((target_scale / source_scale) - 1.0)
    mapped_log = (log_source - source_center) * scale + target_center
    mapped = np.clip(2.0**mapped_log, 80.0, 500.0)
    ratio = np.clip(mapped / (2.0**log_source), 0.35, 2.83)
    semitone = np.zeros_like(source_f0)
    semitone[voiced] = 12.0 * np.log2(ratio)
    return semitone, mapped


def chunk_pitch_shift(y: np.ndarray, sr: int, semitone_curve: np.ndarray) -> np.ndarray:
    chunk = int(round(CHUNK_SECONDS * sr))
    hop = int(round(HOP_SECONDS * sr))
    frame_hop = int(0.010 * sr)
    window = np.hanning(chunk)
    padded = np.pad(y.astype(np.float64), (0, chunk))
    output = np.zeros_like(padded)
    weight = np.zeros_like(padded)
    for start in range(0, len(y), hop):
        segment = padded[start : start + chunk]
        center = start + chunk // 2
        frame = int(center // frame_hop)
        local = semitone_curve[max(0, frame - 5) : frame + 5]
        active = local[local != 0]
        shift = float(np.median(active)) if active.size else 0.0
        if abs(shift) >= 0.05:
            shifted = librosa.effects.pitch_shift(segment, sr=sr, n_steps=shift)
        else:
            shifted = segment
        output[start : start + chunk] += shifted * window
        weight[start : start + chunk] += window
    output = output[: len(y)] / np.maximum(weight[: len(y)], 1e-6)
    return output.astype(np.float32)


def metrics_for(y: np.ndarray, sr: int, source_f0: np.ndarray | None = None) -> dict:
    f0 = f0_contour(y, sr)
    stats = f0_statistics(f0)
    band_db, stft = stft_band_db(y, sr)
    log_mag = np.log(np.abs(stft) + 1e-9)
    voiced = f0[f0 > 0]
    jumps = int(np.sum(np.abs(np.diff(np.log2(voiced))) > 0.5)) if voiced.size > 1 else 0
    item = {
        "f0_median_hz": round(float(stats["f0_median_hz"]), 3),
        "f0_p10_hz": round(float(stats["f0_p10_hz"]), 3),
        "f0_p90_hz": round(float(stats["f0_p90_hz"]), 3),
        "f0_range_st": round(float(stats["f0_range_st"]), 3),
        "voiced_ratio": round(float(stats["voiced_ratio"]), 4),
        "octave_jumps": jumps,
        "spectral_flux": round(float(np.mean(np.abs(np.diff(log_mag, axis=1)))), 6),
        "peak_dbfs": round(20.0 * np.log10(max(float(np.max(np.abs(y))), 1e-12)), 3),
        "rms_dbfs": round(20.0 * np.log10(max(float(np.sqrt(np.mean(y.astype(np.float64) ** 2))), 1e-12)), 3),
        "clipping_ratio": round(float(np.mean(np.abs(y) >= 0.999)), 8),
        "nan_inf": bool(not np.all(np.isfinite(y))),
        "duration_s": round(y.size / float(sr), 3),
    }
    if source_f0 is not None:
        n = min(source_f0.size, f0.size)
        mask = (source_f0[:n] > 0) & (f0[:n] > 0)
        if np.count_nonzero(mask) > 2:
            item["contour_correlation"] = round(float(np.corrcoef(np.log2(source_f0[:n][mask]), np.log2(f0[:n][mask]))[0, 1]), 4)
    return item


def main() -> int:
    target_values = target_f0_values(TARGET_CATEGORY)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    all_metrics = []

    for source_id in SOURCES:
        y, sr, _ = load_audio(source_id)
        source_f0 = f0_contour(y, sr)
        voiced = source_f0[source_f0 > 0]
        global_shift = float(np.clip(12.0 * np.log2(np.median(target_values) / np.median(voiced)), -18.0, 18.0))
        semitone_curve, mapped = map_contour(source_f0, target_values)

        variants = {
            "source": y,
            "global_shift": librosa.effects.pitch_shift(y, sr=sr, n_steps=global_shift),
            "contour_mapping": chunk_pitch_shift(y, sr, semitone_curve),
        }
        variants = {name: normalize_loudness(audio, target_rms_dbfs=-24.0, peak_dbfs=-0.1) for name, audio in variants.items()}

        for name, audio in variants.items():
            path = OUT_DIR / f"{source_id.replace(' ', '_')}__f_{name}.wav"
            save_wav(path, audio, sr)
            item = metrics_for(audio, sr, source_f0 if name != "source" else None)
            item.update({"source": source_id, "variant": name, "file": path.name})
            all_metrics.append(item)
            print(f"{source_id:20s} {name:16s} F0 {item['f0_median_hz']:6.1f}  range {item['f0_range_st']:5.2f}  jumps {item['octave_jumps']:2d}  flux {item['spectral_flux']:.3f}")

        write_json(
            CONFIG_DIR / f"exp_f_f0_contour_{source_id.replace(' ', '_')}.json",
            {
                "experiment": "F",
                "source": source_id,
                "target": TARGET_CATEGORY,
                "global_shift_semitone": round(global_shift, 3),
                "chunk_seconds": CHUNK_SECONDS,
                "hop_seconds": HOP_SECONDS,
                "mapping": "median dan IQR log-F0 voiced, median filter 5, scale strength 0.5",
                "safeguards": ["ratio 0.35 sampai 2.83", "F0 80 sampai 500 Hz", "unvoiced tanpa shift"],
            },
        )

        time = np.arange(source_f0.size) * 160 / 16000
        limit = min(source_f0.size, int(12 / 0.010))
        fig, axis = plt.subplots(figsize=(12, 4.5))
        axis.plot(time[:limit], np.where(source_f0[:limit] > 0, source_f0[:limit], np.nan), label="Sumber", linewidth=1.0)
        mapped_contour = np.full_like(source_f0, np.nan, dtype=float)
        mapped_contour[source_f0 > 0] = mapped
        axis.plot(time[:limit], mapped_contour[:limit], label="Target mapping", linewidth=1.0)
        axis.set_xlabel("Waktu (s)")
        axis.set_ylabel("F0 (Hz)")
        axis.set_ylim(60, 500)
        axis.set_title(f"Eksperimen F: kontur F0 {source_id}")
        axis.grid(alpha=0.2)
        axis.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(ANALYSIS_DIR / f"exp_f_contour_{source_id.replace(' ', '_')}.png", dpi=150)
        plt.close(fig)

    write_json(OUT_DIR / "metrics.json", {"target": TARGET_CATEGORY, "metrics": all_metrics})
    print(f"Output: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
