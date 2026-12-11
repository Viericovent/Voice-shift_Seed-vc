"""Eksperimen C: filter bank dan Hilbert envelope.

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_c_filterbank_hilbert.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, hilbert, sosfiltfilt
from scipy.stats import rankdata, wasserstein_distance

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    ANALYSIS_DIR,
    AUDIO_DIR,
    BAND_LABELS,
    BANDS_HZ,
    CONFIG_DIR,
    SR,
    file_row,
    frame_mask,
    load_audio,
    load_mono,
    load_manifest,
    load_segments,
    normalize_loudness,
    relative_band_db,
    save_wav,
    stft_band_db,
    target_band_frames,
    write_json,
)

SOURCE_ID = "17-09-2026 08.00"
TARGET_CATEGORY = "furina"
CONTROL_SR = 200
OUT_DIR = AUDIO_DIR / "filterbank"


def _bandpass(y: np.ndarray, sr: int, low: float, high: float, order: int = 4) -> np.ndarray:
    nyquist = 0.5 * sr
    sos = butter(order, (max(20.0, low) / nyquist, min(high, nyquist * 0.95) / nyquist), btype="bandpass", output="sos")
    return sosfiltfilt(sos, y.astype(np.float64))


def _downsample_envelope(env: np.ndarray, sr: int, control_sr: int = CONTROL_SR) -> np.ndarray:
    step = max(1, int(round(sr / control_sr)))
    count = env.size // step
    if count == 0:
        return np.array([float(np.mean(env))])
    return env[: count * step].reshape(count, step).mean(axis=1)


def _control_db(y: np.ndarray, sr: int) -> np.ndarray:
    columns = []
    for low, high in BANDS_HZ:
        filtered = _bandpass(y, sr, low, high)
        envelope = np.abs(hilbert(filtered))
        columns.append(20.0 * np.log10(_downsample_envelope(envelope, sr) + 1e-12))
    return np.stack(columns, axis=1)


def _control_mask(file_id: str, n_frames: int) -> np.ndarray:
    mask = np.zeros(n_frames, dtype=bool)
    times = np.arange(n_frames, dtype=np.float64) / CONTROL_SR
    for segment in load_segments():
        if segment["file_id"] != file_id or segment["label"] != "speech":
            continue
        mask |= (times >= float(segment["start_s"])) & (times < float(segment["end_s"]))
    return mask


def _target_control(category: str) -> np.ndarray:
    chunks = []
    for row in load_manifest():
        if row["category"] != category:
            continue
        y = load_mono(row["cached_path"], SR)
        control = _control_db(y, SR)
        mask = _control_mask(row["file_id"], control.shape[0])
        if np.any(mask):
            chunks.append(control[mask])
    if not chunks:
        raise ValueError("Target tidak memiliki frame speech")
    return np.vstack(chunks)


def _quantile_gain(
    source: np.ndarray,
    mask: np.ndarray,
    target: np.ndarray,
    clamp_db: float = 12.0,
    rank_scope: str = "all",
) -> np.ndarray:
    if rank_scope not in {"all", "speech"}:
        raise ValueError(f"rank_scope tidak dikenal: {rank_scope}")
    n_frames, n_bands = source.shape
    static = np.median(target, axis=0) - np.median(source[mask], axis=0)
    gain = np.zeros_like(source)
    if rank_scope == "speech":
        n_speech = int(np.count_nonzero(mask))
        percentiles = rankdata(source[mask], method="average", axis=0) / float(n_speech)
        for band in range(n_bands):
            mapped = np.percentile(target[:, band], percentiles[:, band] * 100.0)
            raw = mapped - source[mask, band]
            gain[mask, band] = np.clip(raw, static[band] - clamp_db, static[band] + clamp_db)
        return gain
    percentiles = rankdata(source, method="average", axis=0) / float(n_frames)
    for band in range(n_bands):
        mapped = np.percentile(target[:, band], percentiles[:, band] * 100.0)
        raw = mapped - source[:, band]
        gain[:, band] = np.clip(raw, static[band] - clamp_db, static[band] + clamp_db)
    gain[~mask, :] = 0.0
    return gain


def _smooth_control(gain: np.ndarray, ms: float) -> np.ndarray:
    frames = max(1, int(round(ms * CONTROL_SR / 1000.0)))
    if frames <= 1:
        return gain.copy()
    return uniform_filter1d(gain, size=frames, axis=0, mode="nearest")


def _apply_filterbank(y: np.ndarray, sr: int, gain_db: np.ndarray) -> np.ndarray:
    times = np.arange(y.size, dtype=np.float64) / sr
    control_times = np.arange(gain_db.shape[0], dtype=np.float64) / CONTROL_SR
    output = np.zeros_like(y, dtype=np.float64)
    for index, (low, high) in enumerate(BANDS_HZ):
        filtered = _bandpass(y, sr, low, high)
        gain = np.interp(times, control_times, gain_db[:, index])
        output += filtered * (10.0 ** (gain / 20.0))
    return output.astype(np.float32)


def main() -> int:
    y, sr, row = load_audio(SOURCE_ID)
    source_control = _control_db(y, sr)
    mask = _control_mask(SOURCE_ID, source_control.shape[0])
    target_control = _target_control(TARGET_CATEGORY)

    static = np.median(target_control, axis=0) - np.median(source_control[mask], axis=0)
    static_control = np.tile(static, (source_control.shape[0], 1))
    static_control[~mask, :] = 0.0

    raw_gain = _quantile_gain(source_control, mask, target_control)
    smooth_25 = _smooth_control(raw_gain, 25.0)
    smooth_100 = _smooth_control(raw_gain, 100.0)
    speech_raw = _quantile_gain(source_control, mask, target_control, rank_scope="speech")
    speech_25 = _smooth_control(speech_raw, 25.0)
    speech_100 = _smooth_control(speech_raw, 100.0)

    variants = {
        "source": y,
        "static_filterbank": _apply_filterbank(y, sr, static_control),
        "adaptive_raw": _apply_filterbank(y, sr, raw_gain),
        "adaptive_smooth_25": _apply_filterbank(y, sr, smooth_25),
        "adaptive_smooth_100": _apply_filterbank(y, sr, smooth_100),
        "adaptive_speech_rank_0": _apply_filterbank(y, sr, speech_raw),
        "adaptive_speech_rank_25": _apply_filterbank(y, sr, speech_25),
        "adaptive_speech_rank_100": _apply_filterbank(y, sr, speech_100),
    }
    variants = {name: normalize_loudness(audio, target_rms_dbfs=-24.0, peak_dbfs=-0.1) for name, audio in variants.items()}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics = []
    output_db: dict[str, np.ndarray] = {}
    target_rel = relative_band_db(target_band_frames(TARGET_CATEGORY))
    stft_mask = frame_mask(SOURCE_ID, stft_band_db(y, sr)[0].shape[0])
    for name, audio in variants.items():
        path = OUT_DIR / f"{SOURCE_ID.replace(' ', '_')}__c_{name}.wav"
        save_wav(path, audio, sr)
        band_db, stft = stft_band_db(audio, sr)
        output_db[name] = band_db
        output_rel = relative_band_db(band_db)
        item = {
            "variant": name,
            "file": path.name,
            "peak_dbfs": round(20.0 * np.log10(max(float(np.max(np.abs(audio))), 1e-12)), 3),
            "rms_dbfs": round(20.0 * np.log10(max(float(np.sqrt(np.mean(audio.astype(np.float64) ** 2))), 1e-12)), 3),
            "clipping_ratio": round(float(np.mean(np.abs(audio) >= 0.999)), 8),
            "nan_inf": bool(not np.all(np.isfinite(audio))),
            "duration_s": round(audio.size / float(sr), 3),
            "spectral_flux": round(float(np.mean(np.abs(np.diff(np.log(np.abs(stft) + 1e-9), axis=1)))), 6),
            "ltas_mae_db": round(
                float(np.mean(np.abs(np.median(output_rel[stft_mask], axis=0) - np.median(target_rel, axis=0)))), 3
            ),
            "wasserstein_db": round(
                float(np.mean([wasserstein_distance(output_rel[stft_mask][:, b], target_rel[:, b]) for b in range(5)])),
                3,
            ),
        }
        metrics.append(item)
        print(f"{name:20s} peak {item['peak_dbfs']:6.2f}  RMS {item['rms_dbfs']:6.2f}  LTAS {item['ltas_mae_db']:5.2f}  Wass {item['wasserstein_db']:5.2f}")

    write_json(OUT_DIR / "metrics.json", {"source": SOURCE_ID, "target": TARGET_CATEGORY, "metrics": metrics})
    reconstruction = sum(_bandpass(y, sr, low, high) for low, high in BANDS_HZ)
    reconstruction_error_db = 20.0 * np.log10(
        max(float(np.sqrt(np.mean((y.astype(np.float64) - reconstruction) ** 2))), 1e-12)
        / max(float(np.sqrt(np.mean(y.astype(np.float64) ** 2))), 1e-12)
    )
    print(f"Reconstruction error: {reconstruction_error_db:.2f} dB")

    write_json(
        CONFIG_DIR / "exp_c_filterbank_hilbert.json",
        {
            "experiment": "C",
            "source": SOURCE_ID,
            "target": TARGET_CATEGORY,
            "bands_hz": [[low, high] for low, high in BANDS_HZ],
            "control_rate_hz": CONTROL_SR,
            "filter": "Butterworth bandpass orde 4, sosfiltfilt",
            "envelope": "Hilbert Transform",
            "mapping": "quantile per pita",
            "clamp_db": 12.0,
            "smoothing_ms": [0.0, 25.0, 100.0],
            "rank_scope": ["all", "speech"],
            "static_gain_db": [round(float(value), 3) for value in static],
            "reconstruction_error_db": round(float(reconstruction_error_db), 3),
        },
    )

    control_times = np.arange(raw_gain.shape[0]) / CONTROL_SR
    fig, axis = plt.subplots(figsize=(11, 4.5))
    for gain, label, style in [
        (raw_gain, "Mentah", "-"),
        (smooth_25, "25 ms", "--"),
        (smooth_100, "100 ms", ":"),
        (speech_25, "Rank speech 25 ms", "-."),
    ]:
        axis.plot(control_times, gain[:, 2], label=label, linewidth=1.0, linestyle=style)
    axis.set_xlabel("Waktu (s)")
    axis.set_ylabel("Gain 800-2000 Hz (dB)")
    axis.set_title("Eksperimen C: gain dari Hilbert envelope")
    axis.grid(alpha=0.2)
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_c_gain_over_time.png", dpi=150)
    plt.close(fig)

    freqs = np.arange(len(BAND_LABELS))
    fig, axis = plt.subplots(figsize=(9, 4.5))
    axis.plot(freqs, np.median(relative_band_db(output_db["source"])[stft_mask], axis=0), "o-", label="Sumber", color="#9aa4b2")
    axis.plot(freqs, np.median(relative_band_db(output_db["static_filterbank"])[stft_mask], axis=0), "s--", label="Static filter bank", color="#4c8dff")
    axis.plot(freqs, np.median(relative_band_db(output_db["adaptive_smooth_25"])[stft_mask], axis=0), "^-", label="Adaptive 25 ms", color="#3fbf7f")
    axis.plot(
        freqs,
        np.median(relative_band_db(output_db["adaptive_speech_rank_25"])[stft_mask], axis=0),
        "d-.",
        label="Adaptive rank speech 25 ms",
        color="#e0a23f",
    )
    axis.plot(freqs, np.median(target_rel, axis=0), "x:", label="Target Furina", color="#e06c9f")
    axis.set_xticks(freqs, BAND_LABELS, rotation=20)
    axis.set_ylabel("Energi relatif 800-2000 Hz (dB)")
    axis.set_title("Eksperimen C: energi pita median")
    axis.grid(alpha=0.2)
    axis.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_c_band_energy.png", dpi=150)
    plt.close(fig)

    key_names = [
        "source",
        "static_filterbank",
        "adaptive_raw",
        "adaptive_smooth_25",
        "adaptive_speech_rank_25",
    ]
    key_metrics = [item for item in metrics if item["variant"] in key_names]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    names = [item["variant"] for item in key_metrics]
    colors = ["#9aa4b2", "#4c8dff", "#3fbf7f", "#e0a23f", "#e06c9f"]
    axes[0].bar(names, [item["ltas_mae_db"] for item in key_metrics], color=colors)
    axes[0].set_ylabel("LTAS MAE (dB)")
    axes[0].set_title("Jarak median")
    axes[1].bar(names, [item["wasserstein_db"] for item in key_metrics], color=colors)
    axes[1].set_ylabel("Wasserstein (dB)")
    axes[1].set_title("Jarak distribusi")
    for axis in axes:
        axis.grid(alpha=0.2, axis="y")
        axis.tick_params(axis="x", rotation=20, labelsize=8)
    fig.suptitle("Eksperimen C: metrik varian kunci")
    fig.tight_layout()
    fig.savefig(ANALYSIS_DIR / "exp_c_metrics.png", dpi=150)
    plt.close(fig)

    print(f"Output: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
