"""Evaluasi final L6: paket A/B, metrik, dan grafik baseline vs final.

Baseline adalah preset yang sama dengan adaptive 0 persen. Final adalah preset
yang sama dengan adaptive 100 persen. Kedua versi disamakan loudness-nya per
pasangan sebelum didengarkan, sehingga perbedaan penilaian tidak didominasi
perbedaan level.

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_l6_final.py
"""

from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

import librosa
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    ANALYSIS_DIR,
    AUDIO_DIR,
    BAND_LABELS,
    CONFIG_DIR,
    HOP,
    N_FFT,
    SR,
    frame_mask,
    relative_band_db,
    write_json,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
L4_DIR = AUDIO_DIR / "l4_integration"
OUT_DIR = AUDIO_DIR / "l6_final"
REPORT_DIR = PROJECT_ROOT / "experiments" / "v2_1_1" / "reports"
METRICS_PATH = L4_DIR / "metrics.json"

SOURCES = ("17-09-2026 07.48(2)", "17-09-2026 08.00", "17-09-2026 08.00(3)")
PRESETS = ("Lumine", "Furina")
SEED = 20261205
TARGET_RMS_DBFS = -20.0
PEAK_LIMIT_DBFS = -1.0

RATING_FIELDS = [
    "naturalness_a",
    "naturalness_b",
    "intelligibility_a",
    "intelligibility_b",
    "timbre_a",
    "timbre_b",
    "pitch_a",
    "pitch_b",
    "resonance_a",
    "resonance_b",
    "prosody_a",
    "prosody_b",
    "artifacts_a",
    "artifacts_b",
    "preference",
    "notes",
]


def rms_dbfs(y: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2))) if y.size else 0.0
    return 20.0 * np.log10(max(rms, 1e-12))


def peak_dbfs(y: np.ndarray) -> float:
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    return 20.0 * np.log10(max(peak, 1e-12))


def load_wav(path: Path) -> tuple[np.ndarray, int]:
    y, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
    return y, sr


def match_pair(y_a: np.ndarray, y_b: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Turunkan kedua file ke RMS target yang sama tanpa menaikkan level."""
    target = min(rms_dbfs(y_a), rms_dbfs(y_b), TARGET_RMS_DBFS)
    matched = []
    for y in (y_a, y_b):
        gain_db = target - rms_dbfs(y)
        candidate = y * (10.0 ** (gain_db / 20.0))
        if peak_dbfs(candidate) > PEAK_LIMIT_DBFS:
            gain_db += PEAK_LIMIT_DBFS - peak_dbfs(candidate)
            candidate = y * (10.0 ** (gain_db / 20.0))
        matched.append(candidate.astype(np.float32))
    return matched[0], matched[1], target


def save_wav(path: Path, y: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.clip(y, -1.0, 1.0).astype(np.float32), sr, subtype="PCM_16")


def ltas_speech_db(y: np.ndarray, file_id: str, sr: int = SR) -> tuple[np.ndarray, np.ndarray]:
    """LTAS dari frame speech, dinormalkan ke 1 kHz."""
    stft = librosa.stft(y.astype(np.float64), n_fft=N_FFT, hop_length=HOP)
    power = np.abs(stft) ** 2
    mask = frame_mask(file_id, power.shape[1])
    if not np.any(mask):
        mask = np.ones(power.shape[1], dtype=bool)
    mean_power = np.mean(power[:, mask], axis=1)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=N_FFT)
    db = 10.0 * np.log10(mean_power + 1e-12)
    ref_index = int(np.argmin(np.abs(freqs - 1000.0)))
    return freqs, db - db[ref_index]


def plot_ltas_overlay(pairs: list[dict], source: str) -> None:
    selected = [pair for pair in pairs if pair["source"] == source]
    fig, axes = plt.subplots(1, len(selected), figsize=(5.6 * len(selected), 4.2), sharey=True)
    if len(selected) == 1:
        axes = [axes]
    for axis, pair in zip(axes, selected):
        base_y, sr = load_wav(pair["path_a"])
        final_y, _ = load_wav(pair["path_b"])
        freqs, base_db = ltas_speech_db(base_y, source, sr)
        _, final_db = ltas_speech_db(final_y, source, sr)
        axis.plot(freqs, base_db, color="#9aa4b2", linewidth=1.2, label="Baseline (adaptive 0%)")
        axis.plot(freqs, final_db, color="#e0a23f", linewidth=1.4, label="Final (adaptive 100%)")
        for edge in (300.0, 800.0, 2000.0, 4000.0):
            axis.axvline(edge, color="#666666", linewidth=0.6, linestyle=":")
        axis.set_xscale("log")
        axis.set_xlim(80.0, 8000.0)
        axis.set_xlabel("Frekuensi (Hz)")
        axis.set_title(f"Preset {pair['preset']}")
        axis.grid(alpha=0.2)
    axes[0].set_ylabel("LTAS relatif 1 kHz (dB)")
    fig.suptitle(f"LTAS speech baseline vs final, sumber {source}")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, fontsize=9)
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    fig.savefig(ANALYSIS_DIR / "l6_ltas_overlay.png", dpi=150)
    plt.close(fig)


def plot_band_medians(pairs: list[dict]) -> None:
    fig, axes = plt.subplots(1, len(PRESETS), figsize=(6.0 * len(PRESETS), 4.2), sharey=True)
    if len(PRESETS) == 1:
        axes = [axes]
    x = np.arange(len(BAND_LABELS))
    width = 0.36
    for axis, preset in zip(axes, PRESETS):
        rows = [pair for pair in pairs if pair["preset"] == preset]
        base = np.mean([pair["band_median_rel_a"] for pair in rows], axis=0)
        final = np.mean([pair["band_median_rel_b"] for pair in rows], axis=0)
        target = np.mean([pair["target_rel"] for pair in rows], axis=0)
        axis.bar(x - width / 2, base, width, color="#9aa4b2", label="Baseline")
        axis.bar(x + width / 2, final, width, color="#e0a23f", label="Final")
        axis.plot(x, target, "x:", color="#e06c9f", label="Target profil")
        axis.set_xticks(x, BAND_LABELS, rotation=20)
        axis.set_title(f"Preset {preset}")
        axis.grid(alpha=0.2, axis="y")
    axes[0].set_ylabel("Energi relatif 800-2000 Hz (dB)")
    fig.suptitle("Median energi pita speech, rata-rata 3 sumber")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=9)
    fig.tight_layout(rect=(0, 0.08, 1, 0.94))
    fig.savefig(ANALYSIS_DIR / "l6_band_median.png", dpi=150)
    plt.close(fig)


def plot_metric_delta(pairs: list[dict]) -> None:
    labels = [f"{pair['pair_id']}\n{pair['preset']}" for pair in pairs]
    y = np.arange(len(pairs))
    delta_ltas = [pair["delta_ltas_db"] for pair in pairs]
    delta_wass = [pair["delta_wasserstein_db"] for pair in pairs]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), sharey=True)
    for axis, values, title in (
        (axes[0], delta_ltas, "Delta LTAS MAE (dB)"),
        (axes[1], delta_wass, "Delta Wasserstein (dB)"),
    ):
        colors = ["#3fbf7f" if value < 0 else "#d05c5c" for value in values]
        axis.barh(y, values, color=colors)
        axis.axvline(0.0, color="#333333", linewidth=0.8)
        axis.set_yticks(y, labels, fontsize=7)
        axis.set_title(title)
        axis.grid(alpha=0.2, axis="x")
        span = max(abs(min(values)), abs(max(values)), 1e-6)
        axis.set_xlim(min(values) - 0.35 * span, 0.25 * span)
        for position, value in zip(y, values):
            axis.text(
                value + (0.03 * span if value < 0 else -0.03 * span),
                position,
                f"{value:+.3f}",
                va="center",
                ha="left" if value < 0 else "right",
                fontsize=7,
                color="#1f2a37",
            )
    fig.suptitle("Perubahan metrik final terhadap baseline, negatif berarti lebih baik")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(ANALYSIS_DIR / "l6_metric_delta.png", dpi=150)
    plt.close(fig)


def build_pairs(metrics: list[dict]) -> list[dict]:
    by_key = {(row["source"], row["preset"], row["strength"]): row for row in metrics}
    profile_cache: dict[str, dict] = {}
    rng = random.Random(SEED)
    assignments = ["base_a", "base_a", "base_a", "final_a", "final_a", "final_a"]
    rng.shuffle(assignments)
    pairs: list[dict] = []
    index = 1
    for source in SOURCES:
        for preset in PRESETS:
            base = by_key[(source, preset, 0.0)]
            final = by_key[(source, preset, 1.0)]
            base_y, sr = load_wav(L4_DIR / base["file"])
            final_y, _ = load_wav(L4_DIR / final["file"])
            base_m, final_m, target = match_pair(base_y, final_y)
            pair_id = f"L6-P{index:02d}"
            path_a = OUT_DIR / f"{pair_id}_A.wav"
            path_b = OUT_DIR / f"{pair_id}_B.wav"
            if assignments[index - 1] == "base_a":
                save_wav(path_a, base_m, sr)
                save_wav(path_b, final_m, sr)
                variant_a, variant_b = "baseline", "final"
            else:
                save_wav(path_a, final_m, sr)
                save_wav(path_b, base_m, sr)
                variant_a, variant_b = "final", "baseline"

            profile_name = base["adaptive_profile"]
            if profile_name not in profile_cache:
                payload = json.loads((PROJECT_ROOT / "config" / "adaptive_profiles.json")
                                     .read_text(encoding="utf-8"))
                profile = payload["profiles"][profile_name]
                matrix = np.asarray(profile["band_db"], dtype=np.float64)
                median = np.median(matrix, axis=0)
                profile_cache[profile_name] = {
                    "target_rel": median - median[2],
                    "name": profile_name,
                }
            pairs.append(
                {
                    "pair_id": pair_id,
                    "source": source,
                    "preset": preset,
                    "adaptive_profile": profile_name,
                    "path_a": path_a,
                    "path_b": path_b,
                    "variant_a": variant_a,
                    "variant_b": variant_b,
                    "file_a": base["file"],
                    "file_b": final["file"],
                    "target_rms_dbfs": round(target, 3),
                    "band_median_rel_a": base["band_median_rel"],
                    "band_median_rel_b": final["band_median_rel"],
                    "delta_ltas_db": round(final["ltas_mae_db"] - base["ltas_mae_db"], 3),
                    "delta_wasserstein_db": round(
                        final["wasserstein_db"] - base["wasserstein_db"], 3
                    ),
                    "target_rel": [round(float(v), 3) for v in profile_cache[profile_name]["target_rel"]],
                }
            )
            index += 1
    return pairs


def write_listening_sheet(pairs: list[dict]) -> list[dict]:
    rng = random.Random(SEED + 1)
    orders = ["AB", "BA", "AB", "BA", "AB", "BA"]
    rng.shuffle(orders)
    rows = []
    for pair, order in zip(pairs, orders):
        rows.append(
            {
                "pair_id": pair["pair_id"],
                "source": pair["source"],
                "preset": pair["preset"],
                "file_a": f"audio/l6_final/{pair['pair_id']}_A.wav",
                "file_b": f"audio/l6_final/{pair['pair_id']}_B.wav",
                "order": order,
                **{field: "" for field in RATING_FIELDS},
            }
        )
    with (REPORT_DIR / "L6_LISTENING_SHEET.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def write_answer_key(pairs: list[dict], rows: list[dict]) -> None:
    with (REPORT_DIR / "L6_ANSWER_KEY.csv").open("w", newline="", encoding="utf-8") as handle:
        fieldnames = [
            "pair_id",
            "source",
            "preset",
            "order",
            "variant_a",
            "variant_b",
            "original_a",
            "original_b",
            "target_rms_dbfs",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for pair, row in zip(pairs, rows):
            writer.writerow(
                {
                    "pair_id": pair["pair_id"],
                    "source": pair["source"],
                    "preset": pair["preset"],
                    "order": row["order"],
                    "variant_a": pair["variant_a"],
                    "variant_b": pair["variant_b"],
                    "original_a": pair["file_a"],
                    "original_b": pair["file_b"],
                    "target_rms_dbfs": pair["target_rms_dbfs"],
                }
            )


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    metrics = payload["metrics"]
    pairs = build_pairs(metrics)
    rows = write_listening_sheet(pairs)
    write_answer_key(pairs, rows)

    plot_ltas_overlay(pairs, SOURCES[1])
    plot_band_medians(pairs)
    plot_metric_delta(pairs)

    delta_ltas = [pair["delta_ltas_db"] for pair in pairs]
    delta_wass = [pair["delta_wasserstein_db"] for pair in pairs]
    summary = {
        "experiment": "L6 final evaluation",
        "date": "2026-12-05",
        "seed": SEED,
        "baseline": "adaptive strength 0.0, preset sama",
        "final": "adaptive strength 1.0, preset sama",
        "loudness_matching": {
            "method": "RMS diturunkan ke min(RMS baseline, RMS final, -20 dBFS), tanpa boost",
            "target_rms_dbfs": TARGET_RMS_DBFS,
        },
        "pairs": [
            {
                "pair_id": pair["pair_id"],
                "source": pair["source"],
                "preset": pair["preset"],
                "delta_ltas_db": pair["delta_ltas_db"],
                "delta_wasserstein_db": pair["delta_wasserstein_db"],
                "target_rms_dbfs": pair["target_rms_dbfs"],
            }
            for pair in pairs
        ],
        "delta_ltas_db": {
            "mean": round(float(np.mean(delta_ltas)), 3),
            "min": round(float(np.min(delta_ltas)), 3),
            "max": round(float(np.max(delta_ltas)), 3),
        },
        "delta_wasserstein_db": {
            "mean": round(float(np.mean(delta_wass)), 3),
            "min": round(float(np.min(delta_wass)), 3),
            "max": round(float(np.max(delta_wass)), 3),
        },
    }
    write_json(REPORT_DIR / "L6_SUMMARY.json", summary)
    write_json(
        CONFIG_DIR / "exp_l6_final.json",
        {
            "experiment": "L6 final evaluation",
            "sources": list(SOURCES),
            "presets": list(PRESETS),
            "seed": SEED,
            "target_rms_dbfs": TARGET_RMS_DBFS,
            "orders": [row["order"] for row in rows],
        },
    )

    for pair in pairs:
        print(
            f"{pair['pair_id']} {pair['source']:22s} {pair['preset']:7s} "
            f"dLTAS {pair['delta_ltas_db']:+.3f}  dWass {pair['delta_wasserstein_db']:+.3f}  "
            f"RMS {pair['target_rms_dbfs']:.2f}"
        )
    print(
        f"Rata-rata dLTAS {summary['delta_ltas_db']['mean']:+.3f} dB, "
        f"dWass {summary['delta_wasserstein_db']['mean']:+.3f} dB"
    )
    print(f"Output: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
