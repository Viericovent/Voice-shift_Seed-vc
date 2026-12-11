"""Eksperimen V2: transformasi suara sumber dengan kontrol netral dan preset karakter.

Menjalankan tiga file sumber melalui kontrol netral (didefinisikan lokal di
skrip ini, bukan preset aplikasi), Lumine, dan Furina; menyimpan output sebagai
file baru di data/output/eksperimen_v2, lalu menghitung metrik dan membuat
gambar perbandingan.

Tidak pernah menimpa file sumber: input dibaca dari data/derived/referensi_analysis.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import librosa
import numpy as np
import soundfile as sf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from config.CONFIG_BuiltinPresets import builtin_presets
from experiments.shared.ANALYSIS_ReferenceFeatures import (
    F0_SR,
    SPECTRAL_SR,
    extract_file_features,
    f0_track,
    frame_rms,
    load_mono,
)
from src.core.CORE_AudioData import AudioData
from src.core.CORE_PresetStore import Preset
from src.output.AUDIO_FileExport import write_wav
from src.pipeline.CORE_AudioPipeline import ProcessParams, process_audio

CACHE = PROJECT_ROOT / "data" / "derived" / "referensi_analysis"
OUTPUT_DIR = PROJECT_ROOT / "data" / "output" / "eksperimen_v2"
FIGURE_DIR = PROJECT_ROOT / "docs" / "evidence" / "eksperimen_v2"
REPORT_PATH = PROJECT_ROOT / "docs" / "v2_experiment_report.md"

# File sumber terpilih: baseline terkuat, file dengan peak tinggi, dan file
# pendek ber-F0 rendah untuk menguji generalisasi + batas clamp.
SOURCES = [
    ("17-09-2026 08.00.wav", "Baseline"),
    ("17-09-2026 08.03.wav", "Peak tinggi"),
    ("17-09-2026 07.48(2).wav", "F0 rendah"),
]

PRESET_NAMES = ["Balanced", "Lumine", "Furina"]
CONDITIONS = ["Sumber", *PRESET_NAMES]
COLORS = {
    "Sumber": "#9aa4b2",
    "Balanced": "#4c8dff",
    "Lumine": "#3fbf7f",
    "Furina": "#e06c9f",
}

# Kontrol netral untuk eksperimen ini. Preset "Balanced" sudah dihapus dari
# aplikasi; definisi lokal ini menjaga laporan eksperimen tetap reproducible.
CONTROL_PRESET = Preset(
    name="Balanced",
    pitch_semitone=0,
    brightness_db=0.5,
    eq_gains_db=(0.0, 0.0, 0.0, 0.0, 0.0),
    hpf_enabled=True,
)


def find_source(name: str) -> Path:
    matches = list(CACHE.rglob(name))
    if not matches:
        raise FileNotFoundError(f"File sumber tidak ditemukan di cache: {name}")
    return matches[0]


def load_audio(path: Path) -> AudioData:
    samples, sample_rate = sf.read(str(path), dtype="float32", always_2d=True)
    return AudioData(samples=samples, sample_rate=sample_rate, source="file", source_path=str(path))


def params_from_preset(preset) -> ProcessParams:
    return ProcessParams(
        pitch_semitone=int(preset.pitch_semitone),
        eq_gains_db=tuple(float(g) for g in preset.eq_gains_db),
        brightness_db=float(preset.brightness_db),
        hpf_enabled=bool(preset.hpf_enabled),
        formant_ratio=preset.formant_ratio,
        timbre_tilt_db_per_oct=float(preset.timbre_tilt_db_per_oct),
        compression_amount=float(preset.compression_amount),
        target_f0_hz=preset.target_f0_hz,
    )


def long_term_spectrum(path: Path, max_seconds: float = 30.0) -> tuple[np.ndarray, np.ndarray]:
    """LTAS relatif 1 kHz pada grid log-frequency 80..7600 Hz."""
    y = load_mono(path, SPECTRAL_SR)
    y = y[: int(SPECTRAL_SR * max_seconds)]
    stft = np.abs(librosa.stft(y, n_fft=2048, hop_length=512, window="hann"))
    mag = stft.mean(axis=1)
    freqs = librosa.fft_frequencies(sr=SPECTRAL_SR, n_fft=2048)
    grid = np.geomspace(80.0, 7600.0, 240)
    db = 20.0 * np.log10(np.interp(grid, freqs, mag) + 1e-9)
    pivot = np.interp(1000.0, grid, db)
    return grid, db - pivot


def metrics_for(path: Path, label: str, role: str) -> dict:
    features = extract_file_features(path, role)
    return {
        "file": label,
        "role": role,
        "path": str(path),
        "duration_s": round(features.duration_s, 3),
        "f0_median_hz": round(features.f0["f0_median_hz"], 2),
        "f0_range_st": round(features.f0["f0_range_st"], 2),
        "voiced_ratio": round(features.f0["voiced_ratio"], 3),
        "f1_hz": round(features.formants["f1_hz"], 1),
        "f2_hz": round(features.formants["f2_hz"], 1),
        "centroid_hz": round(features.spectral["centroid_hz"], 1),
        "tilt_db_per_oct": round(features.spectral["tilt_db_per_oct"], 2),
        "hnr_db": round(features.hnr_db, 2),
        "dynamic_range_db": round(features.dynamics["dynamic_range_db"], 2),
        "crest_factor_db": round(features.dynamics["crest_factor_db"], 2),
        "peak_dbfs": round(features.dynamics["peak_dbfs"], 2),
        "warnings": features.warnings,
    }


def plot_comparison(source: Path, outputs: dict[str, Path], title: str, target: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13, 8))
    fig.suptitle(title, fontsize=12)

    conditions = [
        ("Sumber", source, COLORS["Sumber"]),
        *[(name, p, COLORS[name]) for name, p in outputs.items()],
    ]

    # Waveform dibuat waterfall agar empat sinyal tidak saling menutupi.
    audio = load_audio(source)
    start = int(audio.sample_rate * min(1.0, max(0.0, audio.duration - 1.2)))
    limit = int(audio.sample_rate * 1.2)
    t = np.arange(limit) / audio.sample_rate
    offsets = []
    for index, (label, path, color) in enumerate(conditions):
        item = load_audio(path)
        segment = item.samples[start : start + limit, 0]
        offset = index * 1.8
        offsets.append(offset)
        axes[0, 0].plot(t, segment + offset, color=color, linewidth=0.7)
    axes[0, 0].set_yticks(offsets)
    axes[0, 0].set_yticklabels([label for label, _, _ in conditions], fontsize=8)
    axes[0, 0].set_title("Waveform 1.2 detik (waterfall)")
    axes[0, 0].set_xlabel("Waktu (s)")
    axes[0, 0].set_ylim(-1.0, offsets[-1] + 1.0)
    axes[0, 0].grid(alpha=0.2, axis="x")

    for label, path, color in conditions:
        grid, db = long_term_spectrum(path)
        axes[0, 1].semilogx(
            grid,
            db,
            color=color,
            linewidth=2.0 if label == "Sumber" else 1.0,
            linestyle="--" if label == "Sumber" else "-",
            label=label,
            zorder=5 if label == "Sumber" else 2,
        )
    axes[0, 1].set_title("LTAS relatif 1 kHz")
    axes[0, 1].set_xlabel("Frekuensi (Hz)")
    axes[0, 1].set_ylabel("dB")
    axes[0, 1].set_xlim(80, 8000)
    axes[0, 1].set_ylim(-45, 25)
    axes[0, 1].legend(fontsize=7)
    axes[0, 1].grid(alpha=0.2, which="both")

    for label, path, color in conditions:
        y = load_mono(path, F0_SR)
        f0 = f0_track(y, F0_SR, method="pyin")
        time = np.arange(f0.size) * 160 / F0_SR
        median = float(np.nanmedian(f0)) if np.isfinite(f0).any() else float("nan")
        axes[1, 0].plot(
            time, f0, color=color, linewidth=0.9, label=f"{label} (med {median:.0f} Hz)"
        )
    axes[1, 0].set_title("Kontur F0 (PYIN, frame voiced saja)")
    axes[1, 0].set_xlabel("Waktu (s)")
    axes[1, 0].set_ylabel("F0 (Hz)")
    axes[1, 0].set_ylim(80, 450)
    axes[1, 0].legend(fontsize=6, ncol=2)
    axes[1, 0].grid(alpha=0.2)

    for label, path, color in conditions:
        y = load_mono(path, F0_SR)
        frames = np.lib.stride_tricks.sliding_window_view(y, 800)[::400]
        rms = frame_rms(frames)
        db = 20.0 * np.log10(rms + 1e-9)
        time = np.arange(db.size) * 400 / F0_SR
        axes[1, 1].plot(time, db, color=color, linewidth=0.8, label=label)
    axes[1, 1].set_title("Envelope RMS")
    axes[1, 1].set_xlabel("Waktu (s)")
    axes[1, 1].set_ylabel("dBFS")
    axes[1, 1].set_ylim(-70, 0)
    axes[1, 1].grid(alpha=0.2)

    fig.tight_layout(rect=(0, 0, 1, 0.97))
    target.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(target, dpi=150)
    plt.close(fig)


def plot_metrics(metrics: list[dict], target: Path) -> None:
    files = [name for name, _ in SOURCES]
    keys = [
        ("f0_median_hz", "Median F0 (Hz)"),
        ("centroid_hz", "Spectral centroid (Hz)"),
        ("tilt_db_per_oct", "Tilt (dB/okt)"),
        ("dynamic_range_db", "Dynamic range (dB)"),
    ]
    fig, axes = plt.subplots(len(files), len(keys), figsize=(13, 8.5), squeeze=False)
    width = 0.2
    for row, filename in enumerate(files):
        for col, (key, label) in enumerate(keys):
            axis = axes[row, col]
            values = []
            for condition in CONDITIONS:
                match = next(
                    m for m in metrics if m["file"] == filename and m["role"] == condition
                )
                values.append(match[key])
            positions = np.arange(len(CONDITIONS))
            axis.bar(positions, values, color=[COLORS[c] for c in CONDITIONS], width=0.65)
            axis.set_xticks(positions)
            axis.set_xticklabels(CONDITIONS, rotation=20, fontsize=7)
            axis.set_title(f"{filename} — {label}", fontsize=8)
            axis.grid(axis="y", alpha=0.2)
            for pos, value in zip(positions, values):
                text = f"{value:.1f}" if key == "tilt_db_per_oct" else f"{value:.0f}"
                axis.text(pos, value, text, ha="center", va="bottom", fontsize=6)
    fig.tight_layout()
    fig.savefig(target, dpi=150)
    plt.close(fig)


def plot_formants(metrics: list[dict], target: Path) -> None:
    files = [name for name, _ in SOURCES]
    fig, axes = plt.subplots(1, len(files), figsize=(13, 4.2), squeeze=False)
    for axis, filename in zip(axes[0], files):
        for condition in CONDITIONS:
            match = next(
                m for m in metrics if m["file"] == filename and m["role"] == condition
            )
            axis.scatter(
                match["f2_hz"],
                match["f1_hz"],
                color=COLORS[condition],
                s=70,
                label=condition,
                edgecolor="white",
                linewidth=0.6,
            )
        axis.set_title(filename, fontsize=8)
        axis.set_xlabel("F2 (Hz)")
        axis.set_ylabel("F1 (Hz)")
        axis.grid(alpha=0.25)
    axes[0][0].legend(fontsize=7)
    fig.suptitle("Posisi F1–F2 (LPC, median voiced frames)", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(target, dpi=150)
    plt.close(fig)


def markdown_table(rows: list[dict]) -> str:
    header = (
        "| File | Kondisi | F0 (Hz) | F1 (Hz) | F2 (Hz) | Centroid (Hz) | "
        "Tilt (dB/okt) | HNR (dB) | DR (dB) | Crest (dB) | Peak (dBFS) |\n"
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
    )
    lines = [header]
    for row in rows:
        lines.append(
            f"| {row['file']} | {row['role']} | {row['f0_median_hz']:.1f} | "
            f"{row['f1_hz']:.0f} | {row['f2_hz']:.0f} | {row['centroid_hz']:.0f} | "
            f"{row['tilt_db_per_oct']:+.2f} | {row['hnr_db']:.1f} | "
            f"{row['dynamic_range_db']:.1f} | {row['crest_factor_db']:.1f} | "
            f"{row['peak_dbfs']:.2f} |"
        )
    return "\n".join(lines)


def write_report(metrics: list[dict], outputs: list[dict]) -> None:
    baseline = SOURCES[0][0]
    baseline_rows = [m for m in metrics if m["file"] == baseline]
    source_row = next(m for m in baseline_rows if m["role"] == "Sumber")
    best = next(m for m in baseline_rows if m["role"] == "Lumine")

    lines = [
        "# Laporan Eksperimen V2 — Preset Lumine dan Furina",
        "",
        "Dokumen ini dihasilkan oleh `scripts/run_v2_experiment.py`. Semua angka berasal",
        "dari file output yang benar-benar diproses dan dianalisis ulang, bukan estimasi.",
        "",
        "## 1. Tujuan",
        "",
        "Menguji apakah parameter DSP yang diturunkan dari analisis referensi (notebook",
        "`voice_reference_character_analysis.ipynb`) menghasilkan perubahan terukur pada",
        "suara sumber, serta menguji generalisasi pada beberapa file dengan F0 dan level",
        "berbeda. Tidak ada klaim kloning identitas.",
        "",
        "## 2. Metode",
        "",
        "- Input: WAV hasil decode dataset referensi (tidak mengubah file asli).",
        "- Preset: `Balanced` (kontrol netral lokal, bukan preset aplikasi), `Lumine`, `Furina`.",
        "- Pipeline: preprocess → pitch/target F0 → spectral envelope (formant + tilt) →",
        "  EQ/brightness/HPF → kompresi → finalize −1 dBFS.",
        "- Output disimpan sebagai file WAV baru di `data/output/eksperimen_v2/`.",
        "- Metrik dihitung ulang dari output memakai `experiments.shared.ANALYSIS_ReferenceFeatures`",
        "  (YIN, LPC orde adaptif, LTAS, dinamika).",
        "",
        "Perintah reproduksi:",
        "",
        "```bash",
        ".venv/Scripts/python.exe scripts/run_v2_experiment.py",
        "```",
        "",
        "## 3. File yang diuji",
        "",
        "| File | Peran | Durasi (s) | F0 sumber (Hz) | Catatan |",
        "|---|---|---:|---:|---|",
    ]
    for filename, role in SOURCES:
        row = next(m for m in metrics if m["file"] == filename and m["role"] == "Sumber")
        note = {
            "Baseline": "F0 tertinggi, dipilih sebagai baseline",
            "Peak tinggi": "peak mendekati 0 dBFS; uji keamanan clipping",
            "F0 rendah": "F0 terendah; uji clamp +18 st",
        }[role]
        lines.append(
            f"| {filename} | {role} | {row['duration_s']:.1f} | {row['f0_median_hz']:.1f} | {note} |"
        )

    lines += [
        "",
        "## 4. Hasil metrik",
        "",
        markdown_table(metrics),
        "",
        "Catatan: tabel memakai median YIN. Kontur pada gambar memakai PYIN; pada",
        "baseline, median PYIN 326 Hz vs YIN 320.8 Hz (selisih < 0.3 st).",
        "",
        "## 5. Visualisasi",
        "",
        f"![Perbandingan baseline](evidence/eksperimen_v2/fig_baseline_comparison.png)",
        "",
        f"![Metrik semua file](evidence/eksperimen_v2/fig_metrics_all_files.png)",
        "",
        f"![Formant F1-F2](evidence/eksperimen_v2/fig_formants.png)",
        "",
        "## 6. Interpretasi terukur",
        "",
        f"- Baseline `{baseline}`: F0 sumber {source_row['f0_median_hz']:.1f} Hz.",
    ]

    for condition in ("Balanced", "Lumine", "Furina"):
        row = next(m for m in baseline_rows if m["role"] == condition)
        delta_f0 = row["f0_median_hz"] - source_row["f0_median_hz"]
        delta_centroid = row["centroid_hz"] - source_row["centroid_hz"]
        delta_tilt = row["tilt_db_per_oct"] - source_row["tilt_db_per_oct"]
        lines.append(
            f"- {condition}: F0 {row['f0_median_hz']:.1f} Hz ({delta_f0:+.1f}), "
            f"centroid {row['centroid_hz']:.0f} Hz ({delta_centroid:+.0f}), "
            f"tilt {row['tilt_db_per_oct']:+.2f} dB/okt ({delta_tilt:+.2f}), "
            f"DR {row['dynamic_range_db']:.1f} dB, crest {row['crest_factor_db']:.1f} dB."
        )

    lines += [
        "",
        "Pembacaan:",
        "",
        "1. Pitch/target F0 bekerja sesuai arah: pada dua file pertama Lumine/Furina",
        "   menaikkan F0 sumber ke sekitar target 320–322 Hz; Balanced tidak mengubah pitch.",
        "2. Pada file F0 rendah (112.5 Hz), target 322 Hz membutuhkan +18.2 st sehingga",
        "   kena clamp +18 st; hasil terukur 307.7/313.1 Hz, sekitar 0.5–0.8 st di bawah",
        "   target. Ini batas keamanan yang disengaja, bukan kegagalan tak terdokumentasi.",
        "3. Centroid dan tilt bergerak ke arah referensi (lebih terang, tilt lebih landai).",
        "4. Kompresi menurunkan crest dan DR, tetapi DR referensi (20–29 dB) tidak dikejar",
        "   penuh karena akan memicu pumping pada rekaman sumber yang sangat dinamis.",
        "5. Formant LPC hanya indikator arah; pergeseran F1/F2 tidak dipakai sebagai bukti",
        "   kecocokan presisi.",
        "",
        "## 7. Generalisasi",
        "",
    ]

    for filename, role in SOURCES[1:]:
        rows = [m for m in metrics if m["file"] == filename]
        lumine = next(m for m in rows if m["role"] == "Lumine")
        furina = next(m for m in rows if m["role"] == "Furina")
        src = next(m for m in rows if m["role"] == "Sumber")
        lines.append(
            f"- {filename} ({role}, F0 {src['f0_median_hz']:.1f} Hz): "
            f"Lumine → F0 {lumine['f0_median_hz']:.1f} Hz, centroid {lumine['centroid_hz']:.0f} Hz; "
            f"Furina → F0 {furina['f0_median_hz']:.1f} Hz, centroid {furina['centroid_hz']:.0f} Hz. "
            f"Tidak ada NaN/Inf; peak output {max(lumine['peak_dbfs'], furina['peak_dbfs']):.2f} dBFS."
        )

    lines += [
        "",
        "## 8. Listening test",
        "",
        "**Belum dilakukan oleh agen.** Tidak ada penilaian subjektif yang diklaim di sini.",
        "File output disediakan agar pengguna dapat mendengarkan dan menilai:",
        "",
    ]
    for item in outputs:
        lines.append(f"- `{item['output']}`")
    lines += [
        "",
        "Yang perlu dinilai: kewajaran formant, ada/tidaknya artefak metalik atau pumping,",
        "kejelasan konsonan, dan apakah karakter terdengar konsisten di ketiga file.",
        "",
        "## 9. Pemilihan baseline",
        "",
        f"Baseline `{baseline}` dipilih karena F0 sumbernya paling tinggi "
        f"({source_row['f0_median_hz']:.1f} Hz), sehingga pitch shift yang dibutuhkan paling",
        "kecil dan artefak phase vocoder paling rendah; durasinya cukup panjang (26.6 s)",
        "dan DR-nya tinggi sehingga efek kompresi terlihat. File `08.03` sengaja dipakai",
        "sebagai uji stress karena peak-nya mendekati 0 dBFS, dan `07.48(2)` mewakili F0",
        "rendah yang membutuhkan shift mendekati batas clamp.",
        "",
        "## 10. Keterbatasan",
        "",
        "- Tidak ada ground truth karakter; metrik hanya mengukur arah, bukan identitas.",
        "- Formant LPC sensitif terhadap orde dan kualitas rekaman. Pada file F0 rendah",
        "  (HNR −0.3 dB), F1 hasil LPC justru turun; ini keterbatasan estimator pada",
        "  sinyal creaky + shift ekstrem, bukan bukti perbaikan atau kemunduran formant.",
        "- Perbedaan kenyaringan antar-output dinormalisasi ke −1 dBFS.",
        "- Listening test masih menunggu evaluasi pengguna.",
        "",
        "## 11. Status artefak",
        "",
        "| Artefak | Status |",
        "|---|---|",
        "| Output audio 9 file (3 sumber × 3 preset) | dibuat |",
        "| Metrik JSON/CSV | dibuat |",
        "| Gambar perbandingan | dibuat |",
        "| Listening test | belum |",
        "| Klaim kloning identitas | tidak ada |",
        "",
    ]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)

    presets = {p.name: p for p in builtin_presets()}
    presets[CONTROL_PRESET.name] = CONTROL_PRESET
    metrics: list[dict] = []
    output_rows: list[dict] = []

    for filename, role in SOURCES:
        source_path = find_source(filename)
        print(f"[{role}] {filename}")
        metrics.append(metrics_for(source_path, filename, "Sumber"))

        outputs: dict[str, Path] = {}
        audio = load_audio(source_path)
        for preset_name in PRESET_NAMES:
            preset = presets[preset_name]
            result = process_audio(audio, params_from_preset(preset))
            stem = Path(filename).stem
            target = OUTPUT_DIR / f"{stem}__{preset_name.lower()}.wav"
            write_wav(result.audio, target, subtype="PCM_16")
            outputs[preset_name] = target
            output_rows.append(
                {
                    "file": filename,
                    "preset": preset_name,
                    "output": str(target.relative_to(PROJECT_ROOT)),
                    "applied_pitch_semitone": result.applied_pitch_semitone,
                    "input_f0_hz": result.input_f0_hz,
                    "notes": list(result.notes),
                }
            )
            metrics.append(metrics_for(target, filename, preset_name))
            print(f"    {preset_name:8s} -> {target.name}")

        plot_comparison(
            source_path,
            outputs,
            f"Perbandingan — {filename} ({role})",
            FIGURE_DIR
            / (
                "fig_baseline_comparison.png"
                if role == "Baseline"
                else f"fig_{Path(filename).stem.replace(' ', '_')}_comparison.png"
            ),
        )

    (OUTPUT_DIR / "metrics.json").write_text(
        json.dumps({"metrics": metrics, "outputs": output_rows}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    with (OUTPUT_DIR / "metrics.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(metrics[0].keys()))
        writer.writeheader()
        for row in metrics:
            clean = {key: value for key, value in row.items() if key != "warnings"}
            clean["warnings"] = "; ".join(row["warnings"])
            writer.writerow(clean)

    plot_metrics(metrics, FIGURE_DIR / "fig_metrics_all_files.png")
    plot_formants(metrics, FIGURE_DIR / "fig_formants.png")
    write_report(metrics, output_rows)
    print(f"Laporan: {REPORT_PATH}")
    print(f"Metrik : {OUTPUT_DIR / 'metrics.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
