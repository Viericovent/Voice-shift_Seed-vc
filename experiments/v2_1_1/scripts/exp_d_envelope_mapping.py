"""Eksperimen D: spectral envelope mapping dengan cepstral dan LPC.

Membandingkan estimator envelope cepstral (lifter 1 ms dan 2 ms) dengan LPC
(order 40) untuk mapping statis sumber ke target Furina. Fokus pada
kestabilan estimator, jumlah puncak palsu, dan hasil mapping.

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_d_envelope_mapping.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import librosa
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import find_peaks
from scipy.stats import wasserstein_distance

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
    load_audio,
    load_manifest,
    load_mono,
    normalize_loudness,
    relative_band_db,
    save_wav,
    stft_band_db,
    target_band_frames,
    write_json,
)

SOURCE_ID = "17-09-2026 08.00"
TARGET_CATEGORY = "furina"
OUT_DIR = AUDIO_DIR / "envelope"
LPC_ORDER = 40
CLAMP_DB = 12.0
TARGET_STRIDE = 4
FREQS = np.fft.rfftfreq(N_FFT, 1.0 / SR)


def cepstral_envelope(magnitude: np.ndarray, lifter_ms: float) -> np.ndarray:
    """Envelope cepstral dari matriks magnitudo STFT (bins, frames)."""
    log_magnitude = np.log(magnitude + 1e-8)
    cepstrum = np.fft.irfft(log_magnitude, n=N_FFT, axis=0)
    cutoff = int(lifter_ms * SR / 1000.0)
    cutoff = max(1, min(cutoff, N_FFT // 2 - 1))
    lifter = np.zeros(N_FFT, dtype=np.float64)
    lifter[: cutoff + 1] = 1.0
    lifter[-cutoff:] = 1.0
    envelope = np.exp(np.fft.rfft(cepstrum * lifter[:, None], axis=0).real)
    return np.clip(envelope, 1e-8, 1e8)


def lpc_envelope_frames(samples: np.ndarray, stride: int) -> np.ndarray:
    """Envelope LPC per frame STFT. Mengembalikan (bins, frames) dalam dB."""
    padded = np.pad(samples.astype(np.float64), (N_FFT // 2, N_FFT // 2), mode="constant")
    frames = librosa.util.frame(padded, frame_length=N_FFT, hop_length=HOP).T
    window = np.hamming(N_FFT)
    z = np.exp(-1j * 2.0 * np.pi * FREQS / SR)
    powers = np.arange(LPC_ORDER + 1)
    columns = []
    for index in range(0, frames.shape[0], stride):
        frame = frames[index] * window
        if np.max(np.abs(frame)) < 1e-7 or not np.isfinite(frame).all():
            columns.append(np.full(FREQS.size, -120.0))
            continue
        try:
            coeffs = librosa.lpc(frame, order=LPC_ORDER)
            denominator = np.sum(coeffs[None, :] * z[:, None] ** powers[None, :], axis=1)
            response = 1.0 / np.maximum(np.abs(denominator), 1e-12)
            columns.append(20.0 * np.log10(response + 1e-12))
        except (np.linalg.LinAlgError, ValueError):
            columns.append(np.full(FREQS.size, -120.0))
    return np.stack(columns, axis=1)


def normalize_envelope_db(envelope_db: np.ndarray, low: float = 80.0, high: float = 8000.0) -> np.ndarray:
    """Kurangi rata-rata pita 80 sampai 8000 Hz agar hanya bentuk yang tersisa."""
    mask = (FREQS >= low) & (FREQS <= high)
    return envelope_db - np.mean(envelope_db[mask], axis=0, keepdims=True)


def frame_stability(envelope_db: np.ndarray, voiced: np.ndarray) -> float:
    """Rata-rata selisih absolut antar frame voiced yang berurutan."""
    indices = np.flatnonzero(voiced)
    if indices.size < 2:
        return 0.0
    consecutive = np.diff(indices) == 1
    if not np.any(consecutive):
        return 0.0
    left = envelope_db[:, indices[:-1]][:, consecutive]
    right = envelope_db[:, indices[1:]][:, consecutive]
    return float(np.mean(np.abs(right - left)))


def false_peak_count(envelope_db: np.ndarray, voiced: np.ndarray) -> float:
    """Rata-rata jumlah puncak lokal 200 sampai 5000 Hz per frame voiced."""
    mask = (FREQS >= 200.0) & (FREQS <= 5000.0)
    counts = []
    for index in np.flatnonzero(voiced):
        peaks, _ = find_peaks(envelope_db[mask, index], prominence=3.0)
        counts.append(peaks.size)
    return float(np.mean(counts)) if counts else 0.0


def lpc_to_lsf(coeffs: np.ndarray, tolerance: float = 5e-3) -> np.ndarray:
    """Konversi koefisien LPC ke LSF. Mengembalikan array kosong jika gagal."""
    p = coeffs.size - 1
    extended = np.concatenate([coeffs, [0.0]])
    reversed_extended = np.concatenate([[0.0], coeffs[::-1]])
    p_poly = extended + reversed_extended
    q_poly = extended - reversed_extended
    roots = np.concatenate([np.roots(p_poly), np.roots(q_poly)])
    angles = []
    for root in roots:
        if abs(abs(root) - 1.0) < tolerance:
            angle = float(np.arctan2(np.imag(root), np.real(root)))
            if 1e-3 < angle < np.pi - 1e-3:
                angles.append(angle)
    angles = np.sort(np.asarray(angles, dtype=np.float64))
    if angles.size != p:
        return np.array([], dtype=np.float64)
    return angles


def lsf_spacing(samples: np.ndarray, stride: int) -> dict:
    """Statistik jarak minimum antar LSF pada frame voiced."""
    padded = np.pad(samples.astype(np.float64), (N_FFT // 2, N_FFT // 2), mode="constant")
    frames = librosa.util.frame(padded, frame_length=N_FFT, hop_length=HOP).T
    window = np.hamming(N_FFT)
    spacings = []
    attempts = 0
    for index in range(0, frames.shape[0], stride):
        frame = frames[index] * window
        if np.max(np.abs(frame)) < 1e-7:
            continue
        attempts += 1
        try:
            coeffs = librosa.lpc(frame, order=LPC_ORDER)
        except (np.linalg.LinAlgError, ValueError):
            continue
        lsf = lpc_to_lsf(coeffs)
        if lsf.size == LPC_ORDER:
            spacings.append(float(np.min(np.diff(lsf))))
    if not spacings:
        return {"attempts": attempts, "converted": 0, "median_rad": None, "p05_rad": None}
    values = np.asarray(spacings)
    return {
        "attempts": attempts,
        "converted": int(values.size),
        "median_rad": round(float(np.median(values)), 5),
        "p05_rad": round(float(np.percentile(values, 5)), 5),
    }


def target_frames(method: str) -> tuple[np.ndarray, np.ndarray]:
    """Kumpulkan envelope target per frame untuk metode tertentu."""
    chunks = []
    for row in load_manifest():
        if row["category"] != TARGET_CATEGORY:
            continue
        y = load_mono(row["cached_path"], SR)
        stft = librosa.stft(y.astype(np.float64), n_fft=N_FFT, hop_length=HOP)
        magnitude = np.abs(stft)
        mask = frame_mask(row["file_id"], magnitude.shape[1])
        if method.startswith("cepstral"):
            lifter = 1.0 if method == "cepstral_1ms" else 2.0
            envelope = 20.0 * np.log10(cepstral_envelope(magnitude, lifter) + 1e-12)
            envelope = normalize_envelope_db(envelope)
            chunks.append(envelope[:, mask][:, ::TARGET_STRIDE])
        else:
            envelope = normalize_envelope_db(lpc_envelope_frames(y, TARGET_STRIDE))
            strided_mask = mask[::TARGET_STRIDE]
            frame_count = min(envelope.shape[1], strided_mask.size)
            chunks.append(envelope[:, :frame_count][:, strided_mask[:frame_count]])
    return np.hstack(chunks)


def main() -> int:
    y, sr, _ = load_audio(SOURCE_ID)
    stft = librosa.stft(y.astype(np.float64), n_fft=N_FFT, hop_length=HOP)
    magnitude = np.abs(stft)
    phase = np.angle(stft)
    mask = frame_mask(SOURCE_ID, magnitude.shape[1])
    from common import f0_contour

    source_f0 = f0_contour(y, sr)
    voiced = source_f0[: magnitude.shape[1]] > 0
    voiced = voiced & mask

    methods = ["cepstral_1ms", "cepstral_2ms", "lpc_40"]
    source_envelopes = {}
    target_envelopes = {}
    for method in methods:
        if method.startswith("cepstral"):
            lifter = 1.0 if method == "cepstral_1ms" else 2.0
            envelope = 20.0 * np.log10(cepstral_envelope(magnitude, lifter) + 1e-12)
        else:
            envelope = lpc_envelope_frames(y, 1)
        envelope = normalize_envelope_db(envelope)
        source_envelopes[method] = envelope
        target_envelopes[method] = target_frames(method)
        print(f"{method}: source {envelope.shape}, target {target_envelopes[method].shape}")

    target_rel = relative_band_db(target_band_frames(TARGET_CATEGORY))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics = []
    output_db = {}
    output_audio = {}
    for method in methods:
        source_median = np.median(source_envelopes[method][:, mask], axis=1)
        target_median = np.median(target_envelopes[method], axis=1)
        gain_db = np.clip(target_median - source_median, -CLAMP_DB, CLAMP_DB)
        new_magnitude = magnitude * (10.0 ** (gain_db[:, None] / 20.0))
        audio = librosa.istft(
            new_magnitude * np.exp(1j * phase),
            hop_length=HOP,
            length=len(y),
        ).astype(np.float32)
        audio = normalize_loudness(audio, -24.0, -0.1)
        output_audio[method] = audio
        band_db, out_stft = stft_band_db(audio, sr)
        output_db[method] = band_db
        output_rel = relative_band_db(band_db)
        item = {
            "method": method,
            "file": f"{SOURCE_ID.replace(' ', '_')}__d_{method}.wav",
            "ltas_mae_db": round(
                float(np.mean(np.abs(np.median(output_rel[mask], axis=0) - np.median(target_rel, axis=0)))), 3
            ),
            "wasserstein_db": round(
                float(np.mean([wasserstein_distance(output_rel[mask][:, b], target_rel[:, b]) for b in range(5)])),
                3,
            ),
            "spectral_flux": round(float(np.mean(np.abs(np.diff(np.log(np.abs(out_stft) + 1e-9), axis=1)))), 6),
            "peak_dbfs": round(float(20.0 * np.log10(max(float(np.max(np.abs(audio))), 1e-12))), 3),
            "rms_dbfs": round(float(20.0 * np.log10(max(float(np.sqrt(np.mean(audio.astype(np.float64) ** 2))), 1e-12))), 3),
            "clipping_ratio": round(float(np.mean(np.abs(audio) >= 0.999)), 8),
            "nan_inf": bool(not np.all(np.isfinite(audio))),
            "duration_s": round(audio.size / float(sr), 3),
            "envelope_smoothness_db": round(
                float(np.mean(np.abs(np.diff(source_median, n=2)))), 4
            ),
            "frame_stability_db": round(frame_stability(source_envelopes[method], voiced), 4),
            "false_peaks_per_frame": round(false_peak_count(source_envelopes[method], voiced), 3),
            "gain_min_db": round(float(np.min(gain_db)), 3),
            "gain_max_db": round(float(np.max(gain_db)), 3),
        }
        metrics.append(item)
        save_wav(OUT_DIR / item["file"], audio, sr)
        print(
            f"{method:14s} LTAS {item['ltas_mae_db']:5.3f}  Wass {item['wasserstein_db']:5.3f}  "
            f"smooth {item['envelope_smoothness_db']:5.3f}  peaks {item['false_peaks_per_frame']:4.2f}"
        )

    write_json(OUT_DIR / "metrics.json", {"source": SOURCE_ID, "target": TARGET_CATEGORY, "metrics": metrics})
    write_json(
        CONFIG_DIR / "exp_d_envelope_mapping.json",
        {
            "experiment": "D",
            "source": SOURCE_ID,
            "target": TARGET_CATEGORY,
            "methods": methods,
            "lifter_ms": {"cepstral_1ms": 1.0, "cepstral_2ms": 2.0},
            "lpc_order": LPC_ORDER,
            "clamp_db": CLAMP_DB,
            "target_stride": TARGET_STRIDE,
            "n_fft": N_FFT,
            "hop_length": HOP,
        },
    )

    # Gambar 1: perbandingan cepstral dan LPC pada frame voiced sumber dan target.
    voiced_indices = np.flatnonzero(voiced)
    frame_index = int(voiced_indices[voiced_indices.size // 2]) if voiced_indices.size else 0
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
    axes[0].semilogx(FREQS, source_envelopes["cepstral_1ms"][:, frame_index], label="Cepstral 1 ms", linewidth=1.2)
    axes[0].semilogx(FREQS, source_envelopes["lpc_40"][:, frame_index], label="LPC 40", linewidth=1.2)
    axes[0].set_title("Sumber 08.00, frame voiced")
    axes[1].semilogx(FREQS, np.median(target_envelopes["cepstral_1ms"], axis=1), label="Cepstral 1 ms", linewidth=1.2)
    axes[1].semilogx(FREQS, np.median(target_envelopes["lpc_40"], axis=1), label="LPC 40", linewidth=1.2)
    axes[1].set_title("Target Furina, median")
    for axis in axes:
        axis.set_xlim(80, 8000)
        axis.set_xlabel("Frekuensi (Hz)")
        axis.set_ylabel("Envelope ternormalisasi (dB)")
        axis.grid(alpha=0.2, which="both")
        axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_d_envelopes.png", dpi=150)
    plt.close(fig)

    # Gambar 2: gain curve per metode.
    fig, axis = plt.subplots(figsize=(9, 4.5))
    for method, color in zip(methods, ("#4c8dff", "#3fbf7f", "#e0a23f")):
        source_median = np.median(source_envelopes[method][:, mask], axis=1)
        target_median = np.median(target_envelopes[method], axis=1)
        gain_db = np.clip(target_median - source_median, -CLAMP_DB, CLAMP_DB)
        axis.semilogx(FREQS, gain_db, label=method, linewidth=1.2, color=color)
    axis.set_xlim(80, 8000)
    axis.set_xlabel("Frekuensi (Hz)")
    axis.set_ylabel("Gain mapping (dB)")
    axis.set_title("Eksperimen D: gain curve dari estimator envelope")
    axis.grid(alpha=0.2, which="both")
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_d_gain_curves.png", dpi=150)
    plt.close(fig)

    # Gambar 3: metrik.
    names = [item["method"] for item in metrics]
    colors = ["#4c8dff", "#3fbf7f", "#e0a23f"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 7))
    for axis, key, title in [
        (axes[0, 0], "ltas_mae_db", "LTAS MAE (dB)"),
        (axes[0, 1], "wasserstein_db", "Wasserstein (dB)"),
        (axes[1, 0], "envelope_smoothness_db", "Smoothness (dB)"),
        (axes[1, 1], "false_peaks_per_frame", "Puncak palsu per frame"),
    ]:
        axis.bar(names, [item[key] for item in metrics], color=colors)
        axis.set_title(title)
        axis.grid(alpha=0.2, axis="y")
        axis.tick_params(axis="x", rotation=15, labelsize=8)
    fig.suptitle("Eksperimen D: perbandingan estimator envelope")
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_d_metrics.png", dpi=150)
    plt.close(fig)

    lsf = lsf_spacing(y, 1)
    write_json(CONFIG_DIR / "exp_d_lsf_stability.json", lsf)
    print(f"LSF stability: {lsf}")
    print(f"Output: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
