"""Eksperimen B2: ablasi metode penerapan gain pada STFT.

Membandingkan penerapan gain dengan interpolasi antar pusat pita (B) dan
penerapan blok per pita dengan batas frekuensi tetap. Tujuannya memisahkan
efek estimator gain dari efek metode penerapan.

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_b2_block_stft.py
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
    apply_band_gain,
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

SOURCE_ID = "17-09-2026 08.00"
TARGET_CATEGORY = "furina"
OUT_DIR = AUDIO_DIR / "block_stft"


def band_index_map(freqs: np.ndarray) -> np.ndarray:
    """Indeks pita untuk setiap bin STFT, dengan batas tetap."""
    index = np.zeros(freqs.size, dtype=int)
    edges = [80.0, 300.0, 800.0, 2000.0, 4000.0, 8000.0]
    for band in range(len(BANDS_HZ)):
        index[(freqs >= edges[band]) & (freqs < edges[band + 1])] = band
    index[freqs < edges[0]] = 0
    index[freqs >= edges[-1]] = len(BANDS_HZ) - 1
    return index


def apply_block_gain(y: np.ndarray, gain_db: np.ndarray, sr: int = SR) -> np.ndarray:
    """Terapkan gain konstan per pita tanpa interpolasi antar pusat pita."""
    stft = librosa.stft(y.astype(np.float64), n_fft=N_FFT, hop_length=HOP)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=N_FFT)
    index = band_index_map(freqs)
    if gain_db.shape[0] != stft.shape[1]:
        gain_db = np.resize(gain_db, (stft.shape[1], gain_db.shape[1]))
    factor = 10.0 ** (gain_db[:, index] / 20.0)
    shaped = stft * factor.T
    return librosa.istft(shaped, hop_length=HOP, length=len(y)).astype(np.float32)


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
        "rms_dbfs": round(
            float(20.0 * np.log10(max(float(np.sqrt(np.mean(audio.astype(np.float64) ** 2))), 1e-12))), 3
        ),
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

    static = np.median(target_db, axis=0) - np.median(source_db[mask], axis=0)
    static_matrix = np.tile(static, (source_db.shape[0], 1))
    static_matrix[~mask, :] = 0.0

    adaptive = smooth_gain(
        quantile_gain_db(source_db, mask, target_db, clamp_db=12.0, rank_scope="speech"),
        sr=sr,
        hop=HOP,
        ms=250.0,
    )

    variants = {
        "source": normalize_loudness(y, -24.0, -0.1),
        "static_interp": normalize_loudness(apply_band_gain(y, static_matrix, sr=sr), -24.0, -0.1),
        "static_block": normalize_loudness(apply_block_gain(y, static_matrix, sr=sr), -24.0, -0.1),
        "adaptive_interp": normalize_loudness(apply_band_gain(y, adaptive, sr=sr), -24.0, -0.1),
        "adaptive_block": normalize_loudness(apply_block_gain(y, adaptive, sr=sr), -24.0, -0.1),
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics = []
    output_db: dict[str, np.ndarray] = {}
    for name, audio in variants.items():
        path = OUT_DIR / f"{SOURCE_ID.replace(' ', '_')}__b2_{name}.wav"
        save_wav(path, audio, sr)
        band_db, _ = stft_band_db(audio, sr)
        output_db[name] = band_db
        item = score(audio, sr, SOURCE_ID, target_rel)
        item.update({"variant": name, "file": path.name})
        metrics.append(item)
        print(f"{name:18s} LTAS {item['ltas_mae_db']:5.3f}  Wass {item['wasserstein_db']:5.3f}  peak {item['peak_dbfs']:6.2f}")

    write_json(OUT_DIR / "metrics.json", {"source": SOURCE_ID, "target": TARGET_CATEGORY, "metrics": metrics})
    write_json(
        CONFIG_DIR / "exp_b_block_stft.json",
        {
            "experiment": "B2",
            "source": SOURCE_ID,
            "target": TARGET_CATEGORY,
            "method": "ablasi penerapan gain: interpolasi pusat pita vs blok per pita",
            "bands_hz": [[low, high] for low, high in BANDS_HZ],
            "clamp_db": 12.0,
            "smoothing_ms": 250.0,
            "rank_scope": "speech",
            "static_gain_db": [round(float(value), 3) for value in static],
        },
    )

    freqs = np.arange(len(BAND_LABELS))
    target_median = np.median(target_rel, axis=0)
    fig, axis = plt.subplots(figsize=(9, 4.5))
    for name, label, style, color in [
        ("source", "Sumber", "o-", "#9aa4b2"),
        ("static_interp", "Statis interpolasi", "s--", "#4c8dff"),
        ("static_block", "Statis blok", "s-.", "#7aa7ff"),
        ("adaptive_interp", "Adaptive interpolasi", "^-", "#3fbf7f"),
        ("adaptive_block", "Adaptive blok", "d-.", "#e0a23f"),
    ]:
        axis.plot(freqs, np.median(relative_band_db(output_db[name])[mask], axis=0), style, label=label, color=color)
    axis.plot(freqs, target_median, "x:", label="Target Furina", color="#e06c9f")
    axis.set_xticks(freqs, BAND_LABELS, rotation=20)
    axis.set_ylabel("Energi relatif 800-2000 Hz (dB)")
    axis.set_title("Eksperimen B2: pengaruh metode penerapan gain")
    axis.grid(alpha=0.2)
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_b2_band_energy.png", dpi=150)
    plt.close(fig)

    names = [item["variant"] for item in metrics]
    colors = ["#9aa4b2", "#4c8dff", "#7aa7ff", "#3fbf7f", "#e0a23f"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].bar(names, [item["ltas_mae_db"] for item in metrics], color=colors)
    axes[0].set_ylabel("LTAS MAE (dB)")
    axes[0].set_title("Jarak median")
    axes[1].bar(names, [item["wasserstein_db"] for item in metrics], color=colors)
    axes[1].set_ylabel("Wasserstein (dB)")
    axes[1].set_title("Jarak distribusi")
    for axis in axes:
        axis.grid(alpha=0.2, axis="y")
        axis.tick_params(axis="x", rotation=20, labelsize=8)
    fig.suptitle("Eksperimen B2: metrik")
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_b2_metrics.png", dpi=150)
    plt.close(fig)

    print(f"Output: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
