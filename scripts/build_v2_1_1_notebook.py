"""Bangun notebook analisis V2.1.1.

Notebook dijalankan terpisah dengan kernel `voiceshift-v2`. Skrip ini hanya
menulis struktur sel, bukan menjalankan analisis.

Jalankan:
    .venv\\Scripts\\python.exe scripts\\build_v2_1_1_notebook.py
"""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = PROJECT_ROOT / "notebooks" / "voice_characteristic_analysis_v2_1_1.ipynb"

md = nbf.v4.new_markdown_cell
code = nbf.v4.new_code_cell


def build() -> nbf.NotebookNode:
    notebook = nbf.v4.new_notebook()
    notebook["metadata"] = {
        "kernelspec": {
            "display_name": "voiceshift-v2",
            "language": "python",
            "name": "voiceshift-v2",
        },
        "language_info": {"name": "python", "version": "3.11.6"},
    }

    cells = []
    cells.append(
        md(
            """# Analisis Karakteristik Suara V2.1.1

Notebook ini memenuhi L1 kontrak VoiceShift V2.1.1. Fokusnya adalah analisis
terukur sebelum eksperimen Adaptive DSP. Semua audio dibaca dari cache
`data/derived/referensi_analysis/`, sehingga dataset asli tidak berubah.

Isi notebook:

1. Setup dan inventaris dataset.
2. Analisis dasar: waveform, RMS, spectrogram, FFT, silence, clipping.
3. Pitch dan prosodi: F0, kontur, rentang, voiced ratio.
4. Spectral envelope dan resonansi: LPC, cepstral, formant, frequency warping.
5. Filter bank dan Hilbert envelope.
6. Simulasi F0 contour mapping.
7. Ringkasan karakteristik dan keterbatasan.

Batasan yang dipegang:

- Formant LPC bukan ground truth.
- Perbedaan fonem dan rekaman tidak boleh dianggap perbedaan identitas.
- Musik latar dan reverb belum diverifikasi.
- Tidak ada klaim persentase kemiripan.
"""
        )
    )

    cells.append(
        code(
            """%matplotlib inline
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import librosa
import librosa.display
import matplotlib.pyplot as plt
import numpy as np
import scipy.signal as signal
import soundfile as sf
from IPython.display import Markdown, display

ROOT = Path.cwd()
if not (ROOT / "experiments" / "v2_1_1").exists():
    ROOT = ROOT.parent

sys.path.insert(0, str(ROOT))
from experiments.shared.ANALYSIS_HilbertEnvelope import BAND_LABELS, band_envelopes, envelope_statistics
from experiments.shared.ANALYSIS_ReferenceFeatures import (
    f0_statistics,
    f0_track,
    formant_statistics,
    formant_track,
    load_mono,
)

META_DIR = ROOT / "experiments" / "v2_1_1" / "metadata"
manifest = json.loads((META_DIR / "dataset_manifest.json").read_text(encoding="utf-8"))
files = manifest["files"]
with (META_DIR / "segments.csv").open(encoding="utf-8") as handle:
    segments = list(csv.DictReader(handle))
with (META_DIR / "band_envelope_summary.csv").open(encoding="utf-8") as handle:
    band_summary = list(csv.DictReader(handle))

SR = 16000
print("Python", sys.version.split()[0])
print("NumPy", np.__version__)
print("SciPy", signal.__name__ and __import__("scipy").__version__)
print("librosa", librosa.__version__)
print("soundfile", sf.__version__)
print("Jumlah file", len(files))
"""
        )
    )

    cells.append(md("## 1. Inventaris dataset"))
    cells.append(
        code(
            """def md_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(value) for value in row) + " |")
    return Markdown("\\n".join(lines))

by_category = defaultdict(list)
for row in files:
    by_category[row["category"]].append(row)

rows = []
for category in ("lumine", "furina", "saya"):
    items = by_category.get(category, [])
    rows.append(
        (
            category,
            len(items),
            f"{sum(float(item['duration_s']) for item in items):.1f}",
            Counter(item["original_format"] for item in items).most_common(1)[0][0],
            f"{np.median([float(item['f0_median_hz']) for item in items]):.1f}",
            f"{np.median([float(item['voiced_ratio']) for item in items]):.3f}",
        )
    )
display(md_table(["Kategori", "File", "Durasi total (s)", "Format", "F0 median (Hz)", "Voiced ratio"], rows))
"""
        )
    )

    cells.append(md("## 2. Analisis dasar"))
    cells.append(
        code(
            """def pick(category, file_id=None):
    items = [row for row in files if row["category"] == category]
    if file_id is not None:
        return next(row for row in items if row["file_id"] == file_id)
    return max(items, key=lambda row: float(row["duration_s"]))

selected = {
    "Lumine": pick("lumine"),
    "Furina": pick("furina"),
    "Sumber": pick("saya", "17-09-2026 08.00"),
}

fig, axes = plt.subplots(3, 1, figsize=(13, 8), sharex=False)
for axis, (label, row) in zip(axes, selected.items()):
    y = load_mono(row["cached_path"], SR)
    limit = min(y.size, int(8 * SR))
    y = y[:limit]
    t = np.arange(y.size) / SR
    axis.plot(t, y, color="#4c8dff", linewidth=0.6, label="Waveform")
    frame = int(0.025 * SR)
    hop = int(0.010 * SR)
    if y.size >= frame:
        frames = np.lib.stride_tricks.sliding_window_view(y, frame)[::hop]
        rms = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1))
        rms_db = 20 * np.log10(rms + 1e-12)
        rt = np.arange(rms_db.size) * hop / SR
        axis2 = axis.twinx()
        axis2.plot(rt, rms_db, color="#e06c9f", linewidth=1.0, alpha=0.8, label="RMS")
        axis2.set_ylim(-80, 0)
        axis2.set_ylabel("RMS (dBFS)")
    axis.set_title(f"{label}: {row['file_id']} ({float(row['duration_s']):.1f} s)")
    axis.set_ylabel("Amplitudo")
    axis.grid(alpha=0.2)
axes[-1].set_xlabel("Waktu (s)")
fig.tight_layout()
plt.show()
"""
        )
    )

    cells.append(
        code(
            """fig, axes = plt.subplots(3, 1, figsize=(13, 9))
for axis, (label, row) in zip(axes, selected.items()):
    y = load_mono(row["cached_path"], SR)
    y = y[: int(8 * SR)]
    stft = librosa.stft(y, n_fft=1024, hop_length=256)
    db = librosa.amplitude_to_db(np.abs(stft), ref=np.max)
    image = librosa.display.specshow(
        db, sr=SR, hop_length=256, x_axis="time", y_axis="log", ax=axis, cmap="magma"
    )
    axis.set_title(f"Spectrogram: {label}")
    axis.set_ylim(80, 8000)
fig.subplots_adjust(left=0.07, right=0.88, top=0.95, bottom=0.07, hspace=0.35)
cbar_axis = fig.add_axes([0.90, 0.15, 0.018, 0.70])
fig.colorbar(image, cax=cbar_axis, format="%+2.0f dB")
plt.show()
"""
        )
    )

    cells.append(
        code(
            """def ltas_db(y, sr, n_fft=2048, hop=512):
    stft = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop))
    power = np.mean(stft**2, axis=1)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    db = 10 * np.log10(power + 1e-12)
    reference = np.interp(1000.0, freqs, db)
    return freqs, db - reference

fig, axis = plt.subplots(figsize=(10, 4.5))
for label, row in selected.items():
    y = load_mono(row["cached_path"], SR)
    freqs, db = ltas_db(y[: int(20 * SR)], SR)
    axis.semilogx(freqs, db, label=label, linewidth=1.2)
axis.set_xlim(80, 8000)
axis.set_ylim(-50, 20)
axis.set_xlabel("Frekuensi (Hz)")
axis.set_ylabel("dB relatif 1 kHz")
axis.set_title("LTAS rata-rata")
axis.grid(alpha=0.2, which="both")
axis.legend()
plt.tight_layout()
plt.show()
"""
        )
    )

    cells.append(md("## 3. Pitch dan prosodi"))
    cells.append(
        code(
            """fig, axis = plt.subplots(figsize=(12, 4.5))
rows = []
for label, row in selected.items():
    y = load_mono(row["cached_path"], SR)
    f0 = f0_track(y[: int(12 * SR)], SR, method="yin")
    time = np.arange(f0.size) * 160 / SR
    axis.plot(time, np.where(f0 > 0, f0, np.nan), label=label, linewidth=1.0)
    stats = f0_statistics(f0)
    rows.append(
        (
            label,
            f"{stats['f0_median_hz']:.1f}",
            f"{stats['f0_p10_hz']:.1f}",
            f"{stats['f0_p90_hz']:.1f}",
            f"{stats['f0_range_st']:.2f}",
            f"{stats['voiced_ratio']:.3f}",
        )
    )
axis.set_xlabel("Waktu (s)")
axis.set_ylabel("F0 (Hz)")
axis.set_ylim(60, 500)
axis.set_title("Kontur F0 pada 12 detik pertama")
axis.grid(alpha=0.2)
axis.legend()
plt.tight_layout()
plt.show()
display(md_table(["Sampel", "Median", "P10", "P90", "Range (st)", "Voiced ratio"], rows))
"""
        )
    )

    cells.append(
        code(
            """rows = []
for category in ("lumine", "furina", "saya"):
    items = by_category[category]
    rows.append(
        (
            category,
            f"{np.median([float(item['f0_median_hz']) for item in items]):.1f}",
            f"{np.median([float(item['f0_range_st']) for item in items]):.2f}",
            f"{np.median([float(item['voiced_ratio']) for item in items]):.3f}",
            f"{np.median([float(item['speech_ratio']) for item in items]):.3f}",
            f"{np.median([float(item['speech_segments']) for item in items]):.1f}",
            f"{np.median([float(item['mean_speech_segment_s']) for item in items]):.2f}",
        )
    )
display(md_table(["Kategori", "F0 median", "Range F0 (st)", "Voiced ratio", "Speech ratio", "Segmen", "Durasi segmen (s)"], rows))
"""
        )
    )

    cells.append(md("## 4. Spectral envelope dan resonansi"))
    cells.append(
        code(
            """def lpc_envelope(frame, sr, order=16, n_fft=2048):
    windowed = frame * np.hamming(frame.size)
    coeffs = librosa.lpc(windowed, order=order)
    freqs, response = signal.freqz([1.0], coeffs, worN=n_fft, fs=sr)
    return freqs, 20 * np.log10(np.abs(response) + 1e-12)


def cepstral_envelope(frame, sr, n_fft=2048, lifter_ms=2.0):
    spectrum = np.abs(np.fft.rfft(frame * np.hanning(frame.size), n=n_fft))
    log_spectrum = np.log(spectrum + 1e-12)
    cepstrum = np.fft.irfft(log_spectrum, n=n_fft)
    cutoff = max(1, int(sr * lifter_ms / 1000))
    cepstrum[cutoff:-cutoff] = 0
    envelope = np.fft.rfft(cepstrum).real
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    return freqs, envelope


def voiced_frame(row):
    y = load_mono(row["cached_path"], SR)
    f0 = f0_track(y, SR, method="yin")
    voiced = np.flatnonzero(f0 > 0)
    if voiced.size == 0:
        return y[:1024]
    index = int(voiced[voiced.size // 2])
    start = max(0, index * 160 - 512)
    return y[start : start + 1024]

fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))
for axis, (label, row) in zip(axes, [("Sumber", selected["Sumber"]), ("Furina", selected["Furina"])]):
    frame = voiced_frame(row)
    freqs, lpc = lpc_envelope(frame, SR)
    freqs2, cep = cepstral_envelope(frame, SR)
    axis.semilogx(freqs, lpc, label="LPC orde 16", linewidth=1.2)
    axis.semilogx(freqs2, cep, label="Cepstral 2 ms", linewidth=1.2)
    axis.set_xlim(80, 8000)
    axis.set_ylim(-40, 40)
    axis.set_title(f"Envelope: {label}")
    axis.set_xlabel("Frekuensi (Hz)")
    axis.set_ylabel("dB")
    axis.grid(alpha=0.2, which="both")
    axis.legend(fontsize=8)
fig.tight_layout()
plt.show()
"""
        )
    )

    cells.append(
        code(
            """rows = []
for category in ("lumine", "furina", "saya"):
    items = by_category[category]
    rows.append(
        (
            category,
            f"{np.median([float(item['f1_hz']) for item in items]):.0f}",
            f"{np.median([float(item['f2_hz']) for item in items]):.0f}",
            f"{np.median([float(item['f3_hz']) for item in items]):.0f}",
            f"{np.median([float(item['centroid_hz']) for item in items]):.0f}",
            f"{np.median([float(item['tilt_db_per_oct']) for item in items]):.2f}",
        )
    )
display(md_table(["Kategori", "F1 LPC", "F2 LPC", "F3 LPC", "Centroid", "Tilt dB/okt"], rows))

fig, axis = plt.subplots(figsize=(7, 5))
colors = {"lumine": "#3fbf7f", "furina": "#e06c9f", "saya": "#4c8dff"}
for category in ("lumine", "furina", "saya"):
    items = by_category[category]
    axis.scatter(
        [float(item["f2_hz"]) for item in items],
        [float(item["f1_hz"]) for item in items],
        label=category,
        color=colors[category],
        alpha=0.7,
        s=28,
    )
axis.set_xlabel("F2 LPC (Hz)")
axis.set_ylabel("F1 LPC (Hz)")
axis.set_title("Sebaran F1 dan F2, indikator arah")
axis.grid(alpha=0.2)
axis.legend()
plt.tight_layout()
plt.show()
"""
        )
    )

    cells.append(
        code(
            """def warp_envelope(freqs, envelope_db, beta):
    return np.interp(freqs / beta, freqs, envelope_db)

frame = voiced_frame(selected["Sumber"])
freqs, lpc = lpc_envelope(frame, SR)
fig, axis = plt.subplots(figsize=(10, 4.5))
axis.semilogx(freqs, lpc, label="Beta 1.00", linewidth=1.4)
for beta, style in [(0.90, "--"), (1.10, ":")]:
    axis.semilogx(freqs, warp_envelope(freqs, lpc, beta), label=f"Beta {beta:.2f}", linewidth=1.2, linestyle=style)
axis.set_xlim(80, 8000)
axis.set_ylim(-40, 40)
axis.set_xlabel("Frekuensi (Hz)")
axis.set_ylabel("Envelope (dB)")
axis.set_title("Frequency warping pada frame voiced sumber")
axis.grid(alpha=0.2, which="both")
axis.legend()
plt.tight_layout()
plt.show()
"""
        )
    )

    cells.append(md("## 5. Filter bank dan Hilbert envelope"))
    cells.append(
        code(
            """y = load_mono(selected["Sumber"]["cached_path"], SR)
start = 0
window = y[start : start + int(6 * SR)]
raw, times = band_envelopes(window, SR, smoothing_ms=0.0)
smooth, _ = band_envelopes(window, SR, smoothing_ms=25.0)

fig, axes = plt.subplots(len(BAND_LABELS), 1, figsize=(12, 10), sharex=True)
for index, (axis, label) in enumerate(zip(axes, BAND_LABELS)):
    axis.plot(times, raw[:, index], color="#9aa4b2", linewidth=0.6, alpha=0.7, label="Mentah")
    axis.plot(times, smooth[:, index], color="#3fbf7f", linewidth=1.0, label="Smoothed 25 ms")
    axis.set_ylabel(label)
    axis.grid(alpha=0.2)
axes[0].legend(fontsize=8)
axes[-1].set_xlabel("Waktu (s)")
fig.suptitle("Hilbert envelope per pita, sumber 6 detik")
fig.tight_layout()
plt.show()
"""
        )
    )

    cells.append(
        code(
            """rows = []
for category in ("lumine", "furina", "saya"):
    items = [row for row in band_summary if row["category"] == category]
    for band in BAND_LABELS:
        subset = [row for row in items if row["band_hz"] == band]
        if not subset:
            continue
        rows.append(
            (
                category,
                band,
                f"{np.mean([float(row['mean_dbfs']) for row in subset]):.1f}",
                f"{np.mean([float(row['range_db']) for row in subset]):.1f}",
                f"{np.mean([float(row['modulation_hz']) for row in subset]):.2f}",
            )
        )
display(md_table(["Kategori", "Pita (Hz)", "Mean (dBFS)", "Range (dB)", "Modulasi (Hz)"], rows))
"""
        )
    )

    cells.append(md("## 6. Simulasi F0 contour mapping"))
    cells.append(
        code(
            """source_f0 = f0_track(load_mono(selected["Sumber"]["cached_path"], SR)[: int(12 * SR)], SR, method="yin")
target_f0 = f0_track(load_mono(selected["Furina"]["cached_path"], SR)[: int(20 * SR)], SR, method="yin")
source_voiced = source_f0[source_f0 > 0]
target_voiced = target_f0[target_f0 > 0]

source_log_raw = np.log2(source_voiced)
target_log = np.log2(target_voiced)
source_log = signal.medfilt(source_log_raw, kernel_size=5)
mapped_log = (source_log - source_log.mean()) * (target_log.std() / source_log.std()) + target_log.mean()
mapped = np.clip(2 ** mapped_log, 60.0, 500.0)

time = np.arange(source_f0.size) * 160 / SR
fig, axis = plt.subplots(figsize=(12, 4.5))
axis.plot(time, np.where(source_f0 > 0, source_f0, np.nan), label="Sumber", linewidth=1.0)
mapped_contour = np.full_like(source_f0, np.nan, dtype=float)
mapped_contour[source_f0 > 0] = mapped
axis.plot(time, mapped_contour, label="Mapping setelah median filter", linewidth=1.0)
axis.set_xlabel("Waktu (s)")
axis.set_ylabel("F0 (Hz)")
axis.set_ylim(60, 500)
axis.set_title("Simulasi mapping mean dan varians log-F0, bukan transfer intonasi")
axis.grid(alpha=0.2)
axis.legend()
plt.tight_layout()
plt.show()

jump_raw = int(np.sum(np.abs(np.diff(source_log_raw)) > 0.5))
jump_smooth = int(np.sum(np.abs(np.diff(source_log)) > 0.5))
print("Sumber median", float(np.median(source_voiced)), "Hz")
print("Target median", float(np.median(target_voiced)), "Hz")
print("Mapping median", float(np.median(mapped)), "Hz")
print("Lompatan lebih dari 6 st, mentah", jump_raw, "setelah median filter", jump_smooth)
"""
        )
    )

    cells.append(md("## 7. Ringkasan karakteristik"))
    cells.append(
        code(
            """rows = []
for category in ("lumine", "furina", "saya"):
    items = by_category[category]
    rows.append(
        (
            category,
            f"{np.median([float(item['f0_median_hz']) for item in items]):.1f}",
            f"{np.median([float(item['centroid_hz']) for item in items]):.0f}",
            f"{np.median([float(item['tilt_db_per_oct']) for item in items]):.2f}",
            f"{np.median([float(item['hnr_db']) for item in items]):.1f}",
            f"{np.median([float(item['dynamic_range_db']) for item in items]):.1f}",
            f"{np.median([float(item['speech_ratio']) for item in items]):.3f}",
        )
    )
display(md_table(["Kategori", "F0", "Centroid", "Tilt", "HNR", "DR", "Speech ratio"], rows))
"""
        )
    )

    cells.append(
        md(
            """## 8. Keterbatasan dan rencana L2

Keterbatasan:

1. Formant LPC hanya indikator arah, bukan pengukuran identitas.
2. Konten fonetik antar kategori berbeda.
3. Lumine sangat pendek, sehingga statistik per file mudah bias.
4. Musik latar dan reverb belum diverifikasi.
5. Segmentasi berbasis energi tidak mengenali jenis vokal atau emosi.
6. Simulasi F0 mapping hanya statistik, bukan transfer intonasi target.

Rencana L2:

1. Eksperimen B: STFT adaptive gain dibanding EQ statis.
2. Eksperimen C: filter bank dan Hilbert envelope, mentah dan smoothed.
3. Eksperimen D: LPC, LSF, atau cepstral envelope mapping.
4. Eksperimen E: frequency warping terkendali.
5. Eksperimen F: F0 contour mapping pada audio, bukan hanya simulasi.
6. Eksperimen G: smoothing temporal dan frekuensi.
7. Eksperimen H: kombinasi setelah metode individual lulus.

Setiap eksperimen harus menyimpan konfigurasi, audio, grafik, metrik, artefak,
dan keputusan. Tidak ada integrasi sebelum gate L2 disetujui.
"""
        )
    )

    notebook["cells"] = cells
    return notebook


def main() -> int:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    notebook = build()
    nbf.write(notebook, str(OUTPUT_PATH))
    print(f"Notebook ditulis: {OUTPUT_PATH} ({len(notebook['cells'])} sel)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
