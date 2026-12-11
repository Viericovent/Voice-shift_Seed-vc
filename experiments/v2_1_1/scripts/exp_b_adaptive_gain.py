"""Eksperimen B: STFT adaptive gain dibanding EQ statis.

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_b_adaptive_gain.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import wasserstein_distance

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    ANALYSIS_DIR,
    AUDIO_DIR,
    BAND_LABELS,
    CONFIG_DIR,
    HOP,
    SR,
    apply_band_gain,
    load_audio,
    normalize_loudness,
    quantile_gain_db,
    relative_band_db,
    safe_metrics,
    save_wav,
    smooth_gain,
    static_gain_db,
    stft_band_db,
    target_band_frames,
    write_json,
)

SOURCE_ID = "17-09-2026 08.00"
TARGET_CATEGORY = "furina"
OUT_DIR = AUDIO_DIR / "adaptive_gain"


def main() -> int:
    y, sr, row = load_audio(SOURCE_ID)
    source_db, _ = stft_band_db(y, sr)
    from common import frame_mask

    mask = frame_mask(SOURCE_ID, source_db.shape[0])
    target_db = target_band_frames(TARGET_CATEGORY)
    target_rel = relative_band_db(target_db)

    static = static_gain_db(source_db, mask, target_db)
    adaptive_raw = quantile_gain_db(source_db, mask, target_db, clamp_db=12.0, rank_scope="all")
    adaptive = smooth_gain(adaptive_raw, sr=sr, hop=HOP, ms=250.0)
    adaptive_speech = smooth_gain(
        quantile_gain_db(source_db, mask, target_db, clamp_db=12.0, rank_scope="speech"),
        sr=sr,
        hop=HOP,
        ms=250.0,
    )

    static_matrix = np.tile(static, (source_db.shape[0], 1))
    static_matrix[~mask, :] = 0.0

    variants = {
        "source": normalize_loudness(y, target_rms_dbfs=-24.0, peak_dbfs=-0.1),
        "static_eq": normalize_loudness(apply_band_gain(y, static_matrix, sr=sr), target_rms_dbfs=-24.0, peak_dbfs=-0.1),
        "adaptive_gain": normalize_loudness(apply_band_gain(y, adaptive, sr=sr), target_rms_dbfs=-24.0, peak_dbfs=-0.1),
        "adaptive_gain_speech_rank": normalize_loudness(
            apply_band_gain(y, adaptive_speech, sr=sr), target_rms_dbfs=-24.0, peak_dbfs=-0.1
        ),
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics = []
    output_band_db: dict[str, np.ndarray] = {}
    for name, audio in variants.items():
        path = OUT_DIR / f"{SOURCE_ID.replace(' ', '_')}__b_{name}.wav"
        save_wav(path, audio, sr)
        item = safe_metrics(audio, sr, reference_db=None, target_db=None, file_id=SOURCE_ID)
        output_db, _ = stft_band_db(audio, sr)
        output_band_db[name] = output_db
        output_rel = relative_band_db(output_db)
        item["ltas_mae_db"] = round(
            float(np.mean(np.abs(np.median(output_rel[mask], axis=0) - np.median(target_rel, axis=0)))),
            3,
        )
        item["wasserstein_db"] = round(
            float(
                np.mean(
                    [
                        wasserstein_distance(output_rel[mask][:, band], target_rel[:, band])
                        for band in range(output_rel.shape[1])
                    ]
                )
            ),
            3,
        )
        item.update({"file": path.name, "variant": name})
        metrics.append(item)
        print(f"{name:26s} peak {item['peak_dbfs']:6.2f} dBFS  LTAS MAE {item['ltas_mae_db']:5.2f} dB")

    write_json(OUT_DIR / "metrics.json", {"source": SOURCE_ID, "target": TARGET_CATEGORY, "metrics": metrics})
    write_json(
        CONFIG_DIR / "exp_b_adaptive_gain.json",
        {
            "experiment": "B",
            "source": SOURCE_ID,
            "target": TARGET_CATEGORY,
            "method": "quantile mapping per band pada STFT",
            "bands_hz": [[low, high] for low, high in ((80, 300), (300, 800), (800, 2000), (2000, 4000), (4000, 8000))],
            "static_gain_db": [round(float(value), 3) for value in static],
            "clamp_db": 12.0,
            "smoothing_ms": 250.0,
            "mask": "speech segments only",
            "rank_scope": ["all", "speech"],
        },
    )

    freqs = np.arange(len(BAND_LABELS))
    target_median = np.median(target_rel, axis=0)
    source_median = np.median(relative_band_db(source_db)[mask], axis=0)

    fig, axis = plt.subplots(figsize=(9, 4.5))
    axis.plot(freqs, source_median, "o-", label="Sumber", color="#9aa4b2")
    axis.plot(freqs, np.median(relative_band_db(output_band_db["static_eq"])[mask], axis=0), "s--", label="EQ statis", color="#4c8dff")
    axis.plot(freqs, np.median(relative_band_db(output_band_db["adaptive_gain"])[mask], axis=0), "^-", label="Adaptive gain", color="#3fbf7f")
    axis.plot(
        freqs,
        np.median(relative_band_db(output_band_db["adaptive_gain_speech_rank"])[mask], axis=0),
        "d-.",
        label="Adaptive, rank speech",
        color="#e0a23f",
    )
    axis.plot(freqs, target_median, "x:", label="Target Furina", color="#e06c9f")
    axis.set_xticks(freqs, BAND_LABELS, rotation=20)
    axis.set_ylabel("Energi pita relatif 800-2000 Hz (dB)")
    axis.set_title("Eksperimen B: energi pita median")
    axis.grid(alpha=0.2)
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_b_band_energy.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    time = np.arange(adaptive.shape[0]) * HOP / SR
    for axis, band_index in zip(axes, (2, 3)):
        axis.plot(time, static_matrix[:, band_index], label="EQ statis", color="#4c8dff", linewidth=1.0)
        axis.plot(time, adaptive[:, band_index], label="Adaptive gain", color="#3fbf7f", linewidth=0.9)
        axis.plot(time, adaptive_speech[:, band_index], label="Adaptive, rank speech", color="#e0a23f", linewidth=0.9)
        axis.set_ylabel(f"Gain {BAND_LABELS[band_index]} (dB)")
        axis.grid(alpha=0.2)
    axes[0].legend(fontsize=8)
    axes[-1].set_xlabel("Waktu (s)")
    fig.suptitle("Eksperimen B: gain terhadap waktu")
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_b_gain_over_time.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    names = [item["variant"] for item in metrics]
    colors = ["#9aa4b2", "#4c8dff", "#3fbf7f", "#e0a23f"]
    axes[0].bar(names, [item["ltas_mae_db"] for item in metrics], color=colors)
    axes[0].set_ylabel("LTAS MAE ke target (dB)")
    axes[0].set_title("Jarak median")
    axes[1].bar(names, [item["wasserstein_db"] for item in metrics], color=colors)
    axes[1].set_ylabel("Wasserstein rata-rata (dB)")
    axes[1].set_title("Jarak distribusi")
    for axis in axes:
        axis.grid(alpha=0.2, axis="y")
        axis.tick_params(axis="x", rotation=20, labelsize=8)
    fig.suptitle("Eksperimen B: metrik perbandingan")
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_b_metrics.png", dpi=150)
    plt.close(fig)

    print(f"Output: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
