"""Eksperimen integrasi L4: preset x adaptive strength pada 3 sumber.

Setiap kombinasi dijalankan melalui pipeline aplikasi yang sebenarnya dengan
pitch target preset. Baseline adalah preset yang sama dengan adaptive 0 persen,
sehingga perbedaan metrik hanya berasal dari stage adaptive.

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_l4_integration.py
"""

from __future__ import annotations

import csv
import re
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
    relative_band_db,
    save_wav,
    stft_band_db,
    write_json,
)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.CONFIG_AdaptiveProfiles import load_adaptive_profile
from config.CONFIG_BuiltinPresets import builtin_presets
from src.core.CORE_AudioData import AudioData
from src.pipeline.CORE_AudioPipeline import ProcessParams, process_audio

SOURCES = ("17-09-2026 07.48(2)", "17-09-2026 08.00", "17-09-2026 08.00(3)")
STRENGTHS = (0.0, 0.5, 1.0)
OUT_DIR = AUDIO_DIR / "l4_integration"


def safe_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value)
    return cleaned.strip("_")


def params_from_preset(preset, strength: float) -> ProcessParams:
    return ProcessParams(
        pitch_semitone=preset.pitch_semitone,
        eq_gains_db=preset.eq_gains_db,
        brightness_db=preset.brightness_db,
        hpf_enabled=preset.hpf_enabled,
        nr_enabled=preset.nr_enabled,
        nr_strength=preset.nr_strength,
        formant_ratio=preset.formant_ratio,
        timbre_tilt_db_per_oct=preset.timbre_tilt_db_per_oct,
        compression_amount=preset.compression_amount,
        target_f0_hz=preset.target_f0_hz,
        adaptive_profile=preset.adaptive_profile,
        adaptive_strength=strength,
    )


def score_audio(
    audio: AudioData,
    file_id: str,
    profile,
) -> dict:
    band_db, stft = stft_band_db(audio.samples[:, 0], audio.sample_rate)
    mask = frame_mask(file_id, band_db.shape[0])
    if not np.any(mask):
        mask = np.ones(band_db.shape[0], dtype=bool)

    output_rel = relative_band_db(band_db)
    target_median = np.median(profile.band_db, axis=0)
    target_rel = target_median - target_median[2]
    target_frames_rel = profile.band_db - profile.band_db[:, [2]]

    band_median = np.median(output_rel[mask], axis=0)
    ltas_mae = float(np.mean(np.abs(band_median - target_rel)))
    wasserstein = float(
        np.mean(
            [
                wasserstein_distance(output_rel[mask][:, band], target_frames_rel[:, band])
                for band in range(band_db.shape[1])
            ]
        )
    )
    flux = float(np.mean(np.abs(np.diff(np.log(np.abs(stft) + 1e-9), axis=1))))
    peak = float(np.max(np.abs(audio.samples)))
    rms = float(np.sqrt(np.mean(audio.samples.astype(np.float64) ** 2)))
    f0 = f0_contour(audio.samples[:, 0], audio.sample_rate)
    voiced = f0[np.isfinite(f0) & (f0 > 0.0)]
    return {
        "ltas_mae_db": round(ltas_mae, 3),
        "wasserstein_db": round(wasserstein, 3),
        "spectral_flux": round(flux, 6),
        "peak_dbfs": round(20.0 * np.log10(max(peak, 1e-12)), 3),
        "rms_dbfs": round(20.0 * np.log10(max(rms, 1e-12)), 3),
        "clipping_ratio": round(float(np.mean(np.abs(audio.samples) >= 0.999)), 8),
        "nan_inf": bool(not np.all(np.isfinite(audio.samples))),
        "duration_s": round(audio.duration, 3),
        "f0_median_hz": round(float(np.median(voiced)), 3) if voiced.size else 0.0,
        "speech_ratio": round(float(np.mean(mask)), 4),
        "band_median_rel": [round(float(value), 3) for value in band_median],
    }


def plot_metrics(metrics: list[dict], key: str, title: str, filename: str) -> None:
    sources = list(dict.fromkeys(item["source"] for item in metrics))
    presets = list(dict.fromkeys(item["preset"] for item in metrics))
    strengths = list(dict.fromkeys(item["strength"] for item in metrics))
    colors = {0.0: "#9aa4b2", 0.5: "#3fbf7f", 1.0: "#e0a23f"}

    fig, axes = plt.subplots(1, len(sources), figsize=(4.2 * len(sources), 4.0), sharey=True)
    if len(sources) == 1:
        axes = [axes]
    width = 0.8 / max(len(strengths), 1)
    for axis, source in zip(axes, sources):
        for index, strength in enumerate(strengths):
            values = []
            for preset in presets:
                item = next(
                    row
                    for row in metrics
                    if row["source"] == source
                    and row["preset"] == preset
                    and row["strength"] == strength
                )
                values.append(item[key])
            positions = np.arange(len(presets)) + (index - (len(strengths) - 1) / 2.0) * width
            axis.bar(
                positions,
                values,
                width=width,
                color=colors.get(strength, "#4c8dff"),
                label=f"Adaptive {int(strength * 100)}%",
            )
        axis.set_xticks(np.arange(len(presets)), presets)
        axis.set_title(source.replace("17-09-2026 ", ""))
        axis.grid(alpha=0.2, axis="y")
    axes[0].set_ylabel(key)
    fig.suptitle(title)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, fontsize=8)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    fig.savefig(ANALYSIS_DIR / filename, dpi=150)
    plt.close(fig)


def plot_band_energy(metrics: list[dict], profile_by_name: dict, source: str) -> None:
    presets = list(dict.fromkeys(item["preset"] for item in metrics if item["source"] == source))
    fig, axes = plt.subplots(1, len(presets), figsize=(5.0 * len(presets), 4.0), sharey=True)
    if len(presets) == 1:
        axes = [axes]
    x = np.arange(len(BAND_LABELS))
    colors = {0.0: "#9aa4b2", 0.5: "#3fbf7f", 1.0: "#e0a23f"}
    for axis, preset in zip(axes, presets):
        for strength in STRENGTHS:
            item = next(
                row
                for row in metrics
                if row["source"] == source
                and row["preset"] == preset
                and row["strength"] == strength
            )
            axis.plot(
                x,
                item["band_median_rel"],
                "o-" if strength == 0.0 else "^-",
                color=colors[strength],
                label=f"Adaptive {int(strength * 100)}%",
            )
        profile = profile_by_name[preset.lower()]
        target_median = np.median(profile.band_db, axis=0)
        target_rel = target_median - target_median[2]
        axis.plot(x, target_rel, "x:", color="#e06c9f", label="Target profil")
        axis.set_xticks(x, BAND_LABELS, rotation=20)
        axis.set_title(f"Preset {preset}")
        axis.grid(alpha=0.2)
    axes[0].set_ylabel("Energi relatif 800-2000 Hz (dB)")
    fig.suptitle(f"Energi pita setelah integrasi, sumber {source}")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=8)
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    fig.savefig(ANALYSIS_DIR / "l4_band_energy.png", dpi=150)
    plt.close(fig)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    presets = list(builtin_presets())
    profile_by_name = {}
    for preset in presets:
        if preset.adaptive_profile is None:
            continue
        profile = load_adaptive_profile(preset.adaptive_profile)
        if profile is None:
            raise RuntimeError(f"Profil adaptive '{preset.adaptive_profile}' tidak valid.")
        profile_by_name[preset.adaptive_profile] = profile

    metrics: list[dict] = []
    for source in SOURCES:
        y, sr, row = load_audio(source)
        audio = AudioData(
            samples=y.reshape(-1, 1).astype(np.float32),
            sample_rate=sr,
            source=source,
            source_path=Path(row["cached_path"]),
        )
        for preset in presets:
            for strength in STRENGTHS:
                params = params_from_preset(preset, strength)
                result = process_audio(audio, params)
                file_name = (
                    f"{safe_name(source)}__{safe_name(preset.name.lower())}"
                    f"__adaptive{int(strength * 100):03d}.wav"
                )
                save_wav(OUT_DIR / file_name, result.audio.samples[:, 0], sr)
                profile = profile_by_name[preset.adaptive_profile]
                item = score_audio(result.audio, source, profile)
                item.update(
                    {
                        "source": source,
                        "preset": preset.name,
                        "strength": strength,
                        "file": file_name,
                        "adaptive_profile": preset.adaptive_profile,
                        "notes": list(result.notes),
                    }
                )
                metrics.append(item)
                print(
                    f"{source:22s} {preset.name:7s} adaptive {int(strength * 100):3d}% "
                    f"LTAS {item['ltas_mae_db']:5.3f}  Wass {item['wasserstein_db']:5.3f}  "
                    f"F0 {item['f0_median_hz']:6.1f}"
                )

    write_json(
        OUT_DIR / "metrics.json",
        {
            "sources": list(SOURCES),
            "presets": [preset.name for preset in presets],
            "strengths": list(STRENGTHS),
            "metrics": metrics,
        },
    )
    with (OUT_DIR / "metrics.csv").open("w", newline="", encoding="utf-8") as handle:
        fieldnames = [
            "source",
            "preset",
            "strength",
            "file",
            "adaptive_profile",
            "ltas_mae_db",
            "wasserstein_db",
            "spectral_flux",
            "peak_dbfs",
            "rms_dbfs",
            "clipping_ratio",
            "nan_inf",
            "duration_s",
            "f0_median_hz",
            "speech_ratio",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(metrics)

    write_json(
        CONFIG_DIR / "exp_l4_integration.json",
        {
            "experiment": "L4 integration",
            "sources": list(SOURCES),
            "presets": [
                {
                    "name": preset.name,
                    "adaptive_profile": preset.adaptive_profile,
                    "adaptive_strength": preset.adaptive_strength,
                    "target_f0_hz": preset.target_f0_hz,
                }
                for preset in presets
            ],
            "strengths": list(STRENGTHS),
        },
    )

    plot_metrics(
        metrics,
        "ltas_mae_db",
        "L4: jarak median pita terhadap target",
        "l4_ltas_mae.png",
    )
    plot_metrics(
        metrics,
        "wasserstein_db",
        "L4: jarak distribusi pita terhadap target",
        "l4_wasserstein.png",
    )
    plot_band_energy(metrics, profile_by_name, SOURCES[1])
    print(f"Output: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
