"""Eksperimen G: temporal dan frequency smoothing pada adaptive gain.

Membandingkan smoothing temporal 0, 50, 250, dan 500 ms, serta smoothing
frekuensi hard block versus Gaussian 0.25 oktaf. Semua varian memakai gain
rank speech dari eksperimen B2.

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_g_smoothing.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import librosa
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
    BANDS_HZ,
    CONFIG_DIR,
    HOP,
    N_FFT,
    SR,
    frame_mask,
    load_audio,
    normalize_loudness,
    quantile_gain_db,
    relative_band_db,
    save_wav,
    smooth_gain,
    stft_band_db,
    target_band_frames,
    write_json,
)
from exp_b2_block_stft import apply_block_gain, band_index_map

SOURCE_ID = "17-09-2026 08.00"
TARGET_CATEGORY = "furina"
OUT_DIR = AUDIO_DIR / "smoothing"
SMOOTH_MS = (0.0, 50.0, 250.0, 500.0)
GAUSSIAN_SIGMA_OCT = 0.25


def gaussian_weights(freqs: np.ndarray) -> np.ndarray:
    """Bobot Gaussian per pita pada sumbu log2 frekuensi, dinormalisasi."""
    centers = np.array([np.sqrt(low * high) for low, high in BANDS_HZ])
    log_centers = np.log2(centers)
    log_freqs = np.log2(np.maximum(freqs, 20.0))
    weights = np.exp(-0.5 * ((log_freqs[:, None] - log_centers[None, :]) / GAUSSIAN_SIGMA_OCT) ** 2)
    return weights / np.sum(weights, axis=1, keepdims=True)


def apply_weighted_gain(y: np.ndarray, gain_db: np.ndarray, weights: np.ndarray, sr: int = SR) -> np.ndarray:
    """Terapkan gain per pita dengan bobot frekuensi kontinu."""
    stft = librosa.stft(y.astype(np.float64), n_fft=N_FFT, hop_length=HOP)
    if gain_db.shape[0] != stft.shape[1]:
        gain_db = np.resize(gain_db, (stft.shape[1], gain_db.shape[1]))
    curves = gain_db @ weights.T
    shaped = stft * (10.0 ** (curves.T / 20.0))
    return librosa.istft(shaped, hop_length=HOP, length=len(y)).astype(np.float32)


def roughness(gain_db: np.ndarray, mask: np.ndarray, weights: np.ndarray) -> tuple[float, float]:
    """Roughness temporal dan frekuensi dari matriks gain."""
    temporal = float(np.mean(np.abs(np.diff(gain_db, axis=0))[mask[1:], :]))
    curves = gain_db @ weights.T
    frequency = float(np.mean(np.abs(np.diff(curves, n=2, axis=1))[mask, :]))
    return temporal, frequency


def score(audio: np.ndarray, sr: int, file_id: str, target_rel: np.ndarray) -> dict:
    band_db, stft = stft_band_db(audio, sr)
    mask = frame_mask(file_id, band_db.shape[0])
    output_rel = relative_band_db(band_db)
    return {
        "ltas_mae_db": round(
            float(np.mean(np.abs(np.median(output_rel[mask], axis=0) - np.median(target_rel, axis=0)))), 3
        ),
        "wasserstein_db": round(
            float(np.mean([wasserstein_distance(output_rel[mask][:, b], target_rel[:, b]) for b in range(5)])), 3
        ),
        "spectral_flux": round(float(np.mean(np.abs(np.diff(np.log(np.abs(stft) + 1e-9), axis=1)))), 6),
        "peak_dbfs": round(float(20.0 * np.log10(max(float(np.max(np.abs(audio))), 1e-12))), 3),
        "rms_dbfs": round(float(20.0 * np.log10(max(float(np.sqrt(np.mean(audio.astype(np.float64) ** 2))), 1e-12))), 3),
        "clipping_ratio": round(float(np.mean(np.abs(audio) >= 0.999)), 8),
        "nan_inf": bool(not np.all(np.isfinite(audio))),
        "duration_s": round(audio.size / float(sr), 3),
    }


def main() -> int:
    y, sr, _ = load_audio(SOURCE_ID)
    source_db, _ = stft_band_db(y, sr)
    mask = frame_mask(SOURCE_ID, source_db.shape[0])
    target_db = target_band_frames(TARGET_CATEGORY)
    target_rel = relative_band_db(target_db)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=N_FFT)
    hard_weights = np.zeros((freqs.size, len(BANDS_HZ)), dtype=np.float64)
    hard_weights[np.arange(freqs.size), band_index_map(freqs)] = 1.0
    smooth_weights = gaussian_weights(freqs)

    raw_gain = quantile_gain_db(source_db, mask, target_db, clamp_db=12.0, rank_scope="speech")
    static = np.median(target_db, axis=0) - np.median(source_db[mask], axis=0)
    static_matrix = np.tile(static, (source_db.shape[0], 1))
    static_matrix[~mask, :] = 0.0

    variants: dict[str, np.ndarray] = {"source": y, "static_block": apply_block_gain(y, static_matrix, sr)}
    gains: dict[str, np.ndarray] = {"static_block": static_matrix}
    weights_used: dict[str, np.ndarray] = {"static_block": hard_weights}
    for ms in SMOOTH_MS:
        gain = smooth_gain(raw_gain, sr=sr, hop=HOP, ms=ms)
        name = f"adaptive_t{int(ms)}"
        variants[name] = apply_block_gain(y, gain, sr)
        gains[name] = gain
        weights_used[name] = hard_weights
    gain_250 = smooth_gain(raw_gain, sr=sr, hop=HOP, ms=250.0)
    variants["adaptive_t250_fsmooth"] = apply_weighted_gain(y, gain_250, smooth_weights, sr)
    gains["adaptive_t250_fsmooth"] = gain_250
    weights_used["adaptive_t250_fsmooth"] = smooth_weights
    gain_250_zero = gain_250.copy()
    gain_250_zero[~mask, :] = 0.0
    variants["adaptive_t250_zeroed"] = apply_block_gain(y, gain_250_zero, sr)
    gains["adaptive_t250_zeroed"] = gain_250_zero
    weights_used["adaptive_t250_zeroed"] = hard_weights

    variants = {name: normalize_loudness(audio, -24.0, -0.1) for name, audio in variants.items()}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics = []
    output_db: dict[str, np.ndarray] = {}
    for name, audio in variants.items():
        path = OUT_DIR / f"{SOURCE_ID.replace(' ', '_')}__g_{name}.wav"
        save_wav(path, audio, sr)
        band_db, _ = stft_band_db(audio, sr)
        output_db[name] = band_db
        item = score(audio, sr, SOURCE_ID, target_rel)
        if name in gains:
            temporal, frequency = roughness(gains[name], mask, weights_used[name])
            item["temporal_roughness_db"] = round(temporal, 4)
            item["frequency_roughness_db"] = round(frequency, 4)
        else:
            item["temporal_roughness_db"] = None
            item["frequency_roughness_db"] = None
        item.update({"variant": name, "file": path.name})
        metrics.append(item)
        print(
            f"{name:24s} LTAS {item['ltas_mae_db']:5.3f}  Wass {item['wasserstein_db']:5.3f}  "
            f"flux {item['spectral_flux']:.4f}  peak {item['peak_dbfs']:6.2f}"
        )

    write_json(OUT_DIR / "metrics.json", {"source": SOURCE_ID, "target": TARGET_CATEGORY, "metrics": metrics})
    write_json(
        CONFIG_DIR / "exp_g_smoothing.json",
        {
            "experiment": "G",
            "source": SOURCE_ID,
            "target": TARGET_CATEGORY,
            "smoothing_ms": list(SMOOTH_MS),
            "frequency_smoothing": "hard block vs Gaussian 0.25 oktaf",
            "gaussian_sigma_oct": GAUSSIAN_SIGMA_OCT,
            "clamp_db": 12.0,
            "rank_scope": "speech",
        },
    )

    # Gambar 1: gain terhadap waktu untuk pita 800-2000 Hz.
    time = np.arange(raw_gain.shape[0]) * HOP / SR
    fig, axis = plt.subplots(figsize=(11, 4.5))
    for ms, color in zip(SMOOTH_MS, ("#4c8dff", "#3fbf7f", "#e0a23f", "#e06c9f")):
        gain = smooth_gain(raw_gain, sr=sr, hop=HOP, ms=ms)
        axis.plot(time, gain[:, 2], label=f"{int(ms)} ms", linewidth=1.0, color=color)
    axis.set_xlabel("Waktu (s)")
    axis.set_ylabel("Gain 800-2000 Hz (dB)")
    axis.set_title("Eksperimen G: smoothing temporal")
    axis.grid(alpha=0.2)
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_g_gain_time.png", dpi=150)
    plt.close(fig)

    # Gambar 2: gain terhadap frekuensi, hard vs Gaussian.
    median_gain = np.median(gain_250, axis=0)
    fig, axis = plt.subplots(figsize=(9, 4.5))
    axis.semilogx(freqs, median_gain @ hard_weights.T, label="Hard block", linewidth=1.2, color="#4c8dff")
    axis.semilogx(freqs, median_gain @ smooth_weights.T, label="Gaussian 0.25 oktaf", linewidth=1.2, color="#3fbf7f")
    axis.set_xlim(80, 8000)
    axis.set_xlabel("Frekuensi (Hz)")
    axis.set_ylabel("Gain pada frame median (dB)")
    axis.set_title("Eksperimen G: smoothing frekuensi")
    axis.grid(alpha=0.2, which="both")
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_g_gain_frequency.png", dpi=150)
    plt.close(fig)

    # Gambar 3: metrik.
    names = [item["variant"] for item in metrics]
    colors = ["#9aa4b2", "#4c8dff", "#7aa7ff", "#3fbf7f", "#e0a23f", "#e06c9f", "#8e7cc3", "#6aa84f"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 7))
    for axis, key, title in [
        (axes[0, 0], "ltas_mae_db", "LTAS MAE (dB)"),
        (axes[0, 1], "wasserstein_db", "Wasserstein (dB)"),
        (axes[1, 0], "spectral_flux", "Spectral flux"),
        (axes[1, 1], "temporal_roughness_db", "Temporal roughness (dB)"),
    ]:
        values = [item[key] if item[key] is not None else 0.0 for item in metrics]
        axis.bar(names, values, color=colors)
        axis.set_title(title)
        axis.grid(alpha=0.2, axis="y")
        axis.tick_params(axis="x", rotation=25, labelsize=7)
    fig.suptitle("Eksperimen G: metrik smoothing")
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_g_metrics.png", dpi=150)
    plt.close(fig)

    print(f"Output: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
