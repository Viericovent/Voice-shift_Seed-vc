"""Eksperimen E: frequency warping pada spectral envelope.

Menguji beta 0.90, 1.00, dan 1.10 dengan modul produksi
`shape_spectral_envelope`. Fokus pada pergeseran formant dan invariansi F0.

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_e_frequency_warping.py
"""

from __future__ import annotations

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
    SR,
    f0_contour,
    frame_mask,
    load_audio,
    normalize_loudness,
    relative_band_db,
    save_wav,
    stft_band_db,
    target_band_frames,
    write_json,
)
from experiments.shared.ANALYSIS_ReferenceFeatures import f0_statistics, f0_track, formant_statistics, formant_track
from src.core.CORE_AudioData import AudioData
from src.processing.DSP_SpectralEnvelope import shape_spectral_envelope

SOURCE_ID = "17-09-2026 08.00"
TARGET_CATEGORY = "furina"
OUT_DIR = AUDIO_DIR / "warping"
BETAS = (0.90, 1.00, 1.10)


def correlation(a: np.ndarray, b: np.ndarray) -> float:
    n = min(a.size, b.size)
    mask = np.isfinite(a[:n]) & np.isfinite(b[:n])
    if np.count_nonzero(mask) < 3:
        return float("nan")
    return float(np.corrcoef(np.log2(a[:n][mask]), np.log2(b[:n][mask]))[0, 1])


def f0_deviation(source_f0: np.ndarray, output_f0: np.ndarray) -> dict:
    """Deviasi F0 frame-wise dalam semitone pada frame yang voiced di keduanya."""
    n = min(source_f0.size, output_f0.size)
    mask = np.isfinite(source_f0[:n]) & np.isfinite(output_f0[:n])
    if np.count_nonzero(mask) < 3:
        return {"median_st": None, "p90_st": None, "p99_st": None, "outlier_ratio": None}
    deviation = np.abs(12.0 * np.log2(output_f0[:n][mask] / source_f0[:n][mask]))
    return {
        "median_st": round(float(np.median(deviation)), 4),
        "p90_st": round(float(np.percentile(deviation, 90)), 4),
        "p99_st": round(float(np.percentile(deviation, 99)), 4),
        "outlier_ratio": round(float(np.mean(deviation > 1.0)), 4),
    }


def main() -> int:
    y, sr, _ = load_audio(SOURCE_ID)
    source = AudioData(samples=y[:, None].astype(np.float32), sample_rate=sr, source="experiment")
    source_f0 = f0_track(y, sr)
    source_formants = formant_statistics(formant_track(y, sr, source_f0))
    target_rel = relative_band_db(target_band_frames(TARGET_CATEGORY))
    source_band, _ = stft_band_db(y, sr)
    mask = frame_mask(SOURCE_ID, source_band.shape[0])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics = []
    outputs = {}
    for beta in BETAS:
        processed = shape_spectral_envelope(source, formant_ratio=beta)
        audio = normalize_loudness(processed.samples[:, 0], -24.0, -0.1)
        outputs[beta] = audio
        f0 = f0_track(audio, sr)
        stats = f0_statistics(f0)
        deviation = f0_deviation(source_f0, f0)
        formants = formant_statistics(formant_track(audio, sr, f0))
        band_db, stft = stft_band_db(audio, sr)
        output_rel = relative_band_db(band_db)
        item = {
            "beta": beta,
            "file": f"{SOURCE_ID.replace(' ', '_')}__e_beta_{beta:.2f}.wav",
            "f0_median_hz": round(float(stats["f0_median_hz"]), 3),
            "f0_p10_hz": round(float(stats["f0_p10_hz"]), 3),
            "f0_p90_hz": round(float(stats["f0_p90_hz"]), 3),
            "f0_range_st": round(float(stats["f0_range_st"]), 3),
            "f0_correlation": round(correlation(source_f0, f0), 4),
            "f0_deviation_median_st": deviation["median_st"],
            "f0_deviation_p90_st": deviation["p90_st"],
            "f0_deviation_p99_st": deviation["p99_st"],
            "f0_outlier_ratio": deviation["outlier_ratio"],
            "f1_hz": round(float(formants["f1_hz"]), 2),
            "f2_hz": round(float(formants["f2_hz"]), 2),
            "f3_hz": round(float(formants["f3_hz"]), 2),
            "ltas_mae_db": round(
                float(np.mean(np.abs(np.median(output_rel[mask], axis=0) - np.median(target_rel, axis=0)))), 3
            ),
            "wasserstein_db": round(
                float(np.mean([wasserstein_distance(output_rel[mask][:, b], target_rel[:, b]) for b in range(5)])),
                3,
            ),
            "spectral_flux": round(float(np.mean(np.abs(np.diff(np.log(np.abs(stft) + 1e-9), axis=1)))), 6),
            "peak_dbfs": round(float(20.0 * np.log10(max(float(np.max(np.abs(audio))), 1e-12))), 3),
            "rms_dbfs": round(float(20.0 * np.log10(max(float(np.sqrt(np.mean(audio.astype(np.float64) ** 2))), 1e-12))), 3),
            "clipping_ratio": round(float(np.mean(np.abs(audio) >= 0.999)), 8),
            "nan_inf": bool(not np.all(np.isfinite(audio))),
            "duration_s": round(audio.size / float(sr), 3),
        }
        metrics.append(item)
        save_wav(OUT_DIR / item["file"], audio, sr)
        print(
            f"beta {beta:.2f}: F0 {item['f0_median_hz']:6.1f} Hz corr {item['f0_correlation']:5.3f}  "
            f"dev {item['f0_deviation_median_st']:.3f} st  "
            f"F1 {item['f1_hz']:6.1f}  F2 {item['f2_hz']:6.1f}  F3 {item['f3_hz']:6.1f}  "
            f"LTAS {item['ltas_mae_db']:5.3f}  Wass {item['wasserstein_db']:5.3f}"
        )

    write_json(
        OUT_DIR / "metrics.json",
        {
            "source": SOURCE_ID,
            "target": TARGET_CATEGORY,
            "metrics": metrics,
            "source_reference": {
                "f0_median_hz": round(float(f0_statistics(source_f0)["f0_median_hz"]), 3),
                "f1_hz": round(float(source_formants["f1_hz"]), 2),
                "f2_hz": round(float(source_formants["f2_hz"]), 2),
                "f3_hz": round(float(source_formants["f3_hz"]), 2),
            },
        },
    )
    write_json(
        CONFIG_DIR / "exp_e_frequency_warping.json",
        {
            "experiment": "E",
            "source": SOURCE_ID,
            "target": TARGET_CATEGORY,
            "betas": list(BETAS),
            "method": "shape_spectral_envelope, cepstral envelope lifter 1 ms",
            "formant_ratio_min": 0.25,
            "formant_ratio_max": 2.0,
        },
    )

    # Gambar 1: formant versus beta.
    fig, axis = plt.subplots(figsize=(8, 4.5))
    for key, label, color in [("f1_hz", "F1", "#4c8dff"), ("f2_hz", "F2", "#3fbf7f"), ("f3_hz", "F3", "#e0a23f")]:
        axis.plot([item["beta"] for item in metrics], [item[key] for item in metrics], "o-", label=label, color=color)
    axis.set_xlabel("Beta")
    axis.set_ylabel("Formant median (Hz)")
    axis.set_title("Eksperimen E: pergeseran formant")
    axis.grid(alpha=0.2)
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_e_formants.png", dpi=150)
    plt.close(fig)

    # Gambar 2: LTAS relatif.
    fig, axis = plt.subplots(figsize=(9, 4.5))
    freqs = np.arange(len(BAND_LABELS))
    for beta, color, style in [(0.90, "#4c8dff", "s--"), (1.00, "#9aa4b2", "o-"), (1.10, "#3fbf7f", "^-")]:
        band_db, _ = stft_band_db(outputs[beta], sr)
        axis.plot(freqs, np.median(relative_band_db(band_db)[mask], axis=0), style, label=f"Beta {beta:.2f}", color=color)
    axis.plot(freqs, np.median(target_rel, axis=0), "x:", label="Target Furina", color="#e06c9f")
    axis.set_xticks(freqs, BAND_LABELS, rotation=20)
    axis.set_ylabel("Energi relatif 800-2000 Hz (dB)")
    axis.set_title("Eksperimen E: energi pita median")
    axis.grid(alpha=0.2)
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_e_ltas.png", dpi=150)
    plt.close(fig)

    # Gambar 3: metrik.
    names = [f"{item['beta']:.2f}" for item in metrics]
    colors = ["#4c8dff", "#9aa4b2", "#3fbf7f"]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    axes[0].bar(names, [item["f0_median_hz"] for item in metrics], color=colors)
    axes[0].set_title("F0 median (Hz)")
    axes[0].axhline(float(f0_statistics(source_f0)["f0_median_hz"]), color="#e06c9f", linestyle=":", linewidth=1.2)
    axes[1].bar(names, [item["ltas_mae_db"] for item in metrics], color=colors)
    axes[1].set_title("LTAS MAE (dB)")
    axes[2].bar(names, [item["wasserstein_db"] for item in metrics], color=colors)
    axes[2].set_title("Wasserstein (dB)")
    for axis in axes:
        axis.set_xlabel("Beta")
        axis.grid(alpha=0.2, axis="y")
    fig.suptitle("Eksperimen E: metrik")
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_e_metrics.png", dpi=150)
    plt.close(fig)

    print(f"Output: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
