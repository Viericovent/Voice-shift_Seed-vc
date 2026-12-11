"""Bangun notebook analisis referensi VoiceShift V2.

Jalankan dengan Python apa pun (hanya memakai json/pathlib):
    python scripts/build_analysis_notebook.py
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK_PATH = PROJECT_ROOT / "notebooks" / "voice_reference_character_analysis.ipynb"

cells: list[dict] = []


def md(text: str) -> None:
    cells.append(
        {
            "cell_type": "markdown",
            "metadata": {},
            "source": text.strip("\n").splitlines(keepends=True),
        }
    )


def code(text: str) -> None:
    cells.append(
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": text.strip("\n").splitlines(keepends=True),
        }
    )


md(
    """
# VoiceShift V2 — Analisis Karakter Suara Referensi Lumine & Furina

**Tanggal:** 1 Desember 2026  
**Dataset:** `data/input/referensi/` (Lumine, Furina, dan rekaman suara sumber)  
**Cache analisis:** `data/derived/referensi_analysis/` (dibuat oleh `scripts/prepare_reference_dataset.py`)  
**Tujuan:** mengukur karakteristik akustik referensi secara kuantitatif, lalu memetakan hasilnya ke parameter DSP yang tersedia di VoiceShift V2.

> Notebook ini adalah lingkungan eksperimen terpisah dari aplikasi. Ia tidak mengubah file dataset asli dan tidak dipanggil saat aplikasi berjalan.
"""
)

md(
    """
## Section 1 — Introduction & Objectives

### 1.1 Tujuan

1. Mengukur karakter suara **Lumine**, **Furina**, dan **suara sumber** pada domain waktu, frekuensi, formant, timbre, prosodi, dan dinamika.
2. Memisahkan **hasil pengukuran** dari **interpretasi subjektif**.
3. Menentukan parameter DSP mana yang benar-benar didukung data:
   - pitch register (target F0),
   - formant / ukuran rongga,
   - spectral tilt dan EQ,
   - kompresi dinamika,
   - prosodi (kontur, rentang, timing).
4. Menyusun dasar preset **Lumine** dan **Furina** yang dapat diaudit.

### 1.2 Hubungan dengan voice changer

VoiceShift adalah aplikasi DSP lokal: input → preprocessing → pitch → karakter spektral → EQ → dynamics → output. Notebook ini menjawab pertanyaan:

- Berapa perbedaan F0 median, dan berapa semitone yang dibutuhkan?
- Apakah perbedaan timbre cukup besar untuk dijelaskan oleh tilt/EQ, atau perlu formant?
- Apakah prosodi perlu diubah, atau cukup pitch register?
- Berapa besar kompresi yang wajar tanpa membuat suara tidak natural?

### 1.3 Batasan yang dipegang

- Tidak ada klaim **kloning identitas** atau persentase kemiripan.
- Tidak menyimpulkan emosi, kepribadian, atau maksud karakter dari satu parameter.
- Formant LPC tidak dianggap ground truth; estimasi dapat bias karena F0 tinggi, kompresi, reverb, dan campuran fonem.
- Perbandingan lintas file tidak dilakukan secara buta: durasi, isi fonetik, dan kualitas rekaman berbeda.
"""
)

code(
    """
%matplotlib inline
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import librosa
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments.shared.ANALYSIS_ReferenceFeatures import (
    F0_SR,
    SPECTRAL_SR,
    extract_file_features,
    f0_statistics,
    f0_track,
    formant_statistics,
    formant_track,
    frame_rms,
    load_mono,
    prosody_features,
    spectral_features,
)

CACHE = PROJECT_ROOT / "data" / "derived" / "referensi_analysis"
FEATURES = json.loads((CACHE / "features.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((CACHE / "manifest.json").read_text(encoding="utf-8"))

CATEGORIES = ["lumine", "furina", "saya"]
LABELS = {"lumine": "Lumine", "furina": "Furina", "saya": "Sumber"}
COLORS = {"lumine": "#4f8cff", "furina": "#ff6fae", "saya": "#59c27a"}

plt.rcParams.update(
    {
        "figure.dpi": 120,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "font.size": 9,
    }
)


def by_cat(category: str) -> list[dict]:
    return [row for row in FEATURES if row["category"] == category]


def med(category: str, *keys: str) -> float:
    values = []
    for row in by_cat(category):
        value = row
        for key in keys:
            value = value[key]
        values.append(float(value))
    return float(np.nanmedian(values))


def cached_path(row: dict) -> Path:
    return PROJECT_ROOT / row["path"]


def short_name(row: dict) -> str:
    return Path(row["original"]).stem[:38]


print(f"Project root : {PROJECT_ROOT}")
print(f"File fitur   : {len(FEATURES)}")
print(f"Kategori     : {[(c, len(by_cat(c))) for c in CATEGORIES]}")
"""
)

md(
    """
## Section 2 — Dataset Discovery & Audio Validation

Dataset ditemukan otomatis dari `data/input/referensi/`:

- `lumine/` dan `furina/` berisi WAV 48 kHz mono.
- `saya/` berisi rekaman M4A dari video; didekode ke WAV 48 kHz mono di cache analisis memakai `QAudioDecoder` (FFmpeg bawaan PySide6), karena `soundfile` tidak mendukung M4A.
- File asli tidak diubah. Cache hanya untuk analisis.

Validasi mencakup sample rate, kanal, durasi, peak, RMS, DC offset, clipping, silence, dan sinyal tidak valid. File yang terlalu pendek atau silent ditandai, bukan langsung dibuang dari dataset.
"""
)

code(
    """
print(f"{'Kategori':8s} {'File':>4s} {'Total s':>9s} {'Median s':>9s} {'Peak dBFS':>10s} {'RMS dBFS':>9s} {'Silence':>8s} {'Clip>0.999':>11s}")
print("-" * 78)
for category in CATEGORIES:
    rows = by_cat(category)
    durations = [r["duration_s"] for r in rows]
    peaks = [r["dynamics"]["peak_dbfs"] for r in rows]
    rms = [r["dynamics"]["rms_dbfs"] for r in rows]
    silence = [r["dynamics"]["silence_ratio"] for r in rows]
    clip = [r["dynamics"].get("clipping_ratio", 0.0) for r in rows]
    print(
        f"{LABELS[category]:8s} {len(rows):4d} {sum(durations):9.1f} {np.median(durations):9.1f} "
        f"{np.median(peaks):10.1f} {np.median(rms):9.1f} {np.median(silence):8.3f} {np.median(clip):11.5f}"
    )

invalid = [r for r in FEATURES if r.get("warnings")]
print(f"\\nFile dengan peringatan otomatis: {len(invalid)}")
for row in invalid[:10]:
    print(f"- {short_name(row):40s} {row['warnings']}")
"""
)

code(
    """
fig, axes = plt.subplots(1, 2, figsize=(10, 3.2))

for index, category in enumerate(CATEGORIES):
    durations = [r["duration_s"] for r in by_cat(category)]
    axes[0].scatter(
        np.full(len(durations), index) + np.random.default_rng(0).normal(0, 0.04, len(durations)),
        durations,
        color=COLORS[category],
        alpha=0.8,
        s=28,
        label=LABELS[category],
    )
axes[0].set_xticks(range(3), [LABELS[c] for c in CATEGORIES])
axes[0].set_ylabel("Durasi (s)")
axes[0].set_title("Durasi per file")

for category in CATEGORIES:
    peaks = [r["dynamics"]["peak_dbfs"] for r in by_cat(category)]
    rms = [r["dynamics"]["rms_dbfs"] for r in by_cat(category)]
    axes[1].scatter(peaks, rms, color=COLORS[category], alpha=0.8, s=28, label=LABELS[category])
axes[1].set_xlabel("Peak (dBFS)")
axes[1].set_ylabel("RMS (dBFS)")
axes[1].set_title("Level peak vs RMS")
axes[1].legend(frameon=False, fontsize=8)

plt.tight_layout()
plt.show()
"""
)

md(
    """
**Catatan validasi.** Semua file berhasil didekode. Beberapa rekaman sumber memiliki peak mendekati 0 dBFS dan noise floor lebih tinggi; ini penting karena kompresi dan brightening akan ikut mengangkat noise. File referensi karakter relatif bersih tetapi sudah melalui pemrosesan game (kompresi, reverb ringan, dan kemungkinan EQ), sehingga bukan rekaman studio mentah.
"""
)

md(
    """
## Section 3 — Audio Preprocessing

Preprocessing di notebook **hanya untuk analisis**:

- Mono: rata-rata kanal (dataset referensi sudah mono; sumber didekode mono).
- Resampling di memori: 16 kHz untuk F0/formant, 24 kHz untuk fitur spektral.
- DC removal diterapkan pada sinyal analisis, bukan file asli.
- Silence tidak dibuang dari metrik durasi; untuk fitur spektral, frame berenergi rendah diabaikan.
- Tidak ada normalisasi level sebelum perbandingan, karena perbedaan level itu sendiri adalah data dinamika.

Dengan cara ini, perbandingan tidak diam-diam menormalkan perbedaan yang justru ingin diukur.
"""
)

code(
    """
examples = {
    "lumine": next(r for r in by_cat("lumine") if "Opening_Treasure" in r["path"]),
    "furina": next(r for r in by_cat("furina") if "Ascension_-_02" in r["path"]),
    "saya": next(r for r in by_cat("saya") if "08.00.wav" in r["path"]),
}

fig, axes = plt.subplots(3, 1, figsize=(11, 6.2), sharex=False)
for axis, category in zip(axes, CATEGORIES):
    row = examples[category]
    y = load_mono(cached_path(row), SPECTRAL_SR)
    limit = min(y.size, SPECTRAL_SR * 8)
    y = y[:limit]
    time = np.arange(y.size) / SPECTRAL_SR

    frames = librosa.util.frame(y, frame_length=1024, hop_length=256).T
    rms = frame_rms(frames)
    rms_time = (np.arange(rms.size) * 256 + 512) / SPECTRAL_SR

    axis.plot(time, y, color=COLORS[category], linewidth=0.5, alpha=0.75)
    axis.plot(rms_time, rms, color="black", linewidth=1.0, alpha=0.8, label="RMS envelope")
    axis.plot(rms_time, -rms, color="black", linewidth=1.0, alpha=0.8)
    axis.set_title(f"{LABELS[category]} — {short_name(row)}")
    axis.set_ylabel("Amplitudo")
    axis.set_xlim(0, time[-1])
    axis.legend(loc="upper right", frameon=False, fontsize=7)

axes[-1].set_xlabel("Waktu (s)")
plt.tight_layout()
plt.show()

print("DC offset sebelum/sesudah removal (contoh):")
for category in CATEGORIES:
    y = load_mono(cached_path(examples[category]), F0_SR)
    dc = float(np.mean(y))
    cleaned = y - dc
    print(f"- {LABELS[category]:7s} DC {dc:+.6f} -> {float(np.mean(cleaned)):+.6f}")
"""
)

md(
    """
## Section 4 — Time-Domain Analysis

Yang diukur: waveform, RMS envelope, variasi energi, dynamic range, crest factor, silence ratio, dan distribusi durasi. Dynamic range di sini adalah selisih persentil RMS frame (p90 − p10) pada frame non-silence, bukan LUFS.
"""
)

code(
    """
print(f"{'Kategori':8s} {'DR dB':>7s} {'Crest dB':>9s} {'RMS p10':>8s} {'RMS p90':>8s} {'Noise floor':>11s} {'SNR proxy':>9s}")
print("-" * 70)
for category in CATEGORIES:
    print(
        f"{LABELS[category]:8s} "
        f"{med(category, 'dynamics', 'dynamic_range_db'):7.1f} "
        f"{med(category, 'dynamics', 'crest_factor_db'):9.1f} "
        f"{med(category, 'dynamics', 'rms_p10_dbfs'):8.1f} "
        f"{med(category, 'dynamics', 'rms_p90_dbfs'):8.1f} "
        f"{med(category, 'dynamics', 'noise_floor_dbfs'):11.1f} "
        f"{med(category, 'dynamics', 'snr_proxy_db'):9.1f}"
    )
"""
)

code(
    """
fig, axes = plt.subplots(1, 3, figsize=(11, 3.0))
metrics = [
    ("dynamic_range_db", "Dynamic range (dB)"),
    ("crest_factor_db", "Crest factor (dB)"),
    ("silence_ratio", "Silence ratio"),
]
for axis, (key, title) in zip(axes, metrics):
    data = [[r["dynamics"][key] for r in by_cat(c)] for c in CATEGORIES]
    box = axis.boxplot(data, patch_artist=True, widths=0.55, showfliers=False)
    for patch, category in zip(box["boxes"], CATEGORIES):
        patch.set_facecolor(COLORS[category])
        patch.set_alpha(0.55)
    axis.set_xticks([1, 2, 3], [LABELS[c] for c in CATEGORIES])
    axis.set_title(title)
plt.tight_layout()
plt.show()
"""
)

md(
    """
**Interpretasi.** Rekaman sumber memiliki rentang dinamika lebih lebar dan crest factor lebih tinggi daripada kedua referensi. Ini konsisten dengan rekaman video mentah vs voice-over game yang sudah dikompresi. Kompresi DSP diperlukan, tetapi mengejar dynamic range referensi secara persis berisiko membuat suara tidak natural; target yang wajar adalah mengurangi crest dan menyamakan level, bukan menghilangkan dinamika.
"""
)

md(
    """
## Section 5 — Frequency-Domain Analysis

Analisis memakai STFT dan long-term average spectrum (LTAS). LTAS dinormalisasi pada 1 kHz agar perbedaan level keseluruhan tidak mendominasi bentuk spektrum. F0 diukur terpisah pada 16 kHz dengan YIN (cepat, seluruh dataset) dan PYIN (validasi file terpilih).
"""
)

code(
    """
def category_ltas(category: str, n_fft: int = 2048, hop: int = 512):
    spectra = []
    for row in by_cat(category):
        y = load_mono(cached_path(row), SPECTRAL_SR)
        stft = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop))
        energy = np.sqrt(np.mean(stft**2, axis=0))
        keep = energy >= max(1e-8, energy.max() * 0.08)
        if not keep.any():
            continue
        average = stft[:, keep].mean(axis=1)
        db = 20 * np.log10(average + 1e-9)
        freqs = librosa.fft_frequencies(sr=SPECTRAL_SR, n_fft=n_fft)
        reference = (freqs >= 800) & (freqs <= 1200)
        db -= np.mean(db[reference])
        spectra.append((freqs, db))
    grid = np.fft.rfftfreq(n_fft, 1 / SPECTRAL_SR)
    interpolated = [np.interp(grid, f, d) for f, d in spectra]
    return grid, np.median(np.vstack(interpolated), axis=0)


plt.figure(figsize=(10, 4))
for category in CATEGORIES:
    freqs, ltas = category_ltas(category)
    mask = (freqs >= 80) & (freqs <= 12000)
    plt.plot(freqs[mask], ltas[mask], color=COLORS[category], label=LABELS[category], linewidth=1.4)
plt.xscale("log")
plt.xticks([100, 250, 500, 1000, 2000, 4000, 8000, 12000], ["100", "250", "500", "1k", "2k", "4k", "8k", "12k"])
plt.xlabel("Frekuensi (Hz)")
plt.ylabel("Level relatif 1 kHz (dB)")
plt.title("LTAS median per kategori")
plt.legend(frameon=False)
plt.tight_layout()
plt.show()
"""
)

code(
    """
fig, axes = plt.subplots(1, 2, figsize=(10, 3.2))
for axis, (key, title) in zip(
    axes,
    [("centroid_hz", "Spectral centroid (Hz)"), ("tilt_db_per_oct", "Spectral tilt (dB/okt)")],
):
    data = [[r["spectral"][key] for r in by_cat(c)] for c in CATEGORIES]
    box = axis.boxplot(data, patch_artist=True, widths=0.55, showfliers=False)
    for patch, category in zip(box["boxes"], CATEGORIES):
        patch.set_facecolor(COLORS[category])
        patch.set_alpha(0.55)
    axis.set_xticks([1, 2, 3], [LABELS[c] for c in CATEGORIES])
    axis.set_title(title)
plt.tight_layout()
plt.show()
"""
)

code(
    """
row = next(r for r in by_cat("furina") if "About_Furina" in r["path"])
y = load_mono(cached_path(row), SPECTRAL_SR)
f0 = f0_track(load_mono(cached_path(row), F0_SR), F0_SR, method="yin")
voiced = f0[np.isfinite(f0)]
median_f0 = float(np.median(voiced))

stft = np.abs(librosa.stft(y, n_fft=4096, hop_length=512))
energy = np.sqrt(np.mean(stft**2, axis=0))
frame = int(np.argmax(energy))
spectrum = stft[:, frame]
freqs = librosa.fft_frequencies(sr=SPECTRAL_SR, n_fft=4096)
mask = (freqs >= 60) & (freqs <= 4000)

plt.figure(figsize=(10, 3.6))
plt.plot(freqs[mask], 20 * np.log10(spectrum[mask] + 1e-9), color=COLORS["furina"], linewidth=1.0)
for harmonic in range(1, int(4000 / median_f0) + 1):
    frequency = harmonic * median_f0
    if frequency <= 4000:
        plt.axvline(frequency, color="black", alpha=0.12, linewidth=0.6)
plt.xlabel("Frekuensi (Hz)")
plt.ylabel("Magnitudo (dB)")
plt.title(f"Contoh struktur harmonik Furina — F0 median {median_f0:.1f} Hz")
plt.tight_layout()
plt.show()
"""
)

md(
    """
**Interpretasi.** Kedua karakter berada jauh di atas sumber pada F0 dan centroid. Furina memiliki centroid lebih tinggi dan tilt lebih landai (lebih terang) daripada Lumine pada median file; Lumine cenderung lebih banyak energi di pita atas relatif terhadap 1 kHz. Sumber memiliki tilt paling curam dan centroid paling rendah. Perbedaan ini cukup kuat untuk memetakan ke **target F0 + spectral tilt + EQ**, tetapi tidak cukup untuk mengklaim identitas timbre secara penuh.
"""
)

md(
    """
## Section 6 — Formant Analysis

Estimasi formant memakai LPC pada frame voiced (pre-emphasis 0.97, window 25 ms, hop 10 ms). Orde LPC memengaruhi hasil secara besar. Karena itu bagian ini menampilkan **sensitivitas orde** dan tidak memperlakukan median formant sebagai ground truth.

Keterbatasan:

- F0 tinggi (300+ Hz) membuat harmonik rapat dan dapat tertukar dengan formant.
- Audio game sudah dikompresi/diberi efek; LPC dapat membaca reverb atau artefak sebagai puncak.
- Median lintas file bercampur fonem berbeda (vokal Jepang vs Indonesia), sehingga perbandingan F1/F2 tidak setara secara fonetik.
"""
)

code(
    """
selected = {
    "Lumine": next(r for r in by_cat("lumine") if "Opening_Treasure" in r["path"]),
    "Furina": next(r for r in by_cat("furina") if "About_Furina" in r["path"]),
    "Sumber": next(r for r in by_cat("saya") if "08.00.wav" in r["path"]),
}

orders = [12, 14, 16, 18, 20]
print(f"{'File':8s} {'Order':>5s} {'F1':>6s} {'F2':>6s} {'F3':>6s} {'Disp':>6s} {'Frames':>7s}")
print("-" * 52)
for label, row in selected.items():
    y = load_mono(cached_path(row), F0_SR)
    f0 = f0_track(y, F0_SR, method="yin")
    for order in orders:
        formants = formant_track(y, F0_SR, f0, order=order, max_frames=900)
        stats = formant_statistics(formants)
        print(
            f"{label:8s} {order:5d} {stats['f1_hz']:6.0f} {stats['f2_hz']:6.0f} "
            f"{stats['f3_hz']:6.0f} {stats['formant_dispersion_hz']:6.0f} {stats['n_formant_frames']:7d}"
        )
    print()
"""
)

code(
    """
plt.figure(figsize=(6.2, 5.0))
for category in CATEGORIES:
    points = [(r["formants"]["f1_hz"], r["formants"]["f2_hz"]) for r in by_cat(category)]
    xs, ys = zip(*points)
    plt.scatter(xs, ys, color=COLORS[category], alpha=0.8, s=42, label=LABELS[category])
plt.xlabel("F1 (Hz)")
plt.ylabel("F2 (Hz)")
plt.title("Sebaran F1–F2 per file (LPC orde 18)")
plt.legend(frameon=False)
plt.tight_layout()
plt.show()
"""
)

code(
    """
fig, axes = plt.subplots(1, 2, figsize=(10, 3.2))
for axis, key, title in zip(
    axes,
    ["f1_hz", "formant_dispersion_hz"],
    ["F1 median (Hz)", "Formant dispersion (Hz)"],
):
    data = [[r["formants"][key] for r in by_cat(c)] for c in CATEGORIES]
    box = axis.boxplot(data, patch_artist=True, widths=0.55, showfliers=False)
    for patch, category in zip(box["boxes"], CATEGORIES):
        patch.set_facecolor(COLORS[category])
        patch.set_alpha(0.55)
    axis.set_xticks([1, 2, 3], [LABELS[c] for c in CATEGORIES])
    axis.set_title(title)
plt.tight_layout()
plt.show()
"""
)

md(
    """
**Kesimpulan formant.** Arah umumnya masuk akal (target perempuan cenderung memiliki formant lebih tinggi), tetapi angka absolut dan dispersion berubah cukup besar dengan orde LPC. Karena itu preset **tidak** memakai pencocokan F1/F2 presisi. Yang dipakai adalah parameter `formant_ratio` relatif terhadap suara sumber: nilai > 1 sedikit memperkecil rongga, dan kompensasi pitch dihitung otomatis agar hasil tidak chipmunk. Nilai akhir harus dinilai dengan pendengaran pemilik.
"""
)

md(
    """
## Section 7 — Timbre Analysis

Fitur yang dipakai: spectral centroid, spectral tilt, spectral flatness, HNR (proxy autokorelasi), LTAS per pita, dan MFCC sebagai deskriptor spektral. MFCC tidak diberi label semantik; ia hanya menunjukkan jarak bentuk spektral antar kelompok.

Pemisahan yang dipegang:

- **Pengukuran:** centroid, tilt, flatness, HNR, MFCC.
- **Interpretasi:** "lebih terang", "lebih gelap", "lebih berangin" — hanya bila didukung beberapa fitur sekaligus.
"""
)

code(
    """
print(f"{'Kategori':8s} {'Centroid':>9s} {'Tilt':>8s} {'Flatness':>9s} {'HNR dB':>8s}")
print("-" * 48)
for category in CATEGORIES:
    print(
        f"{LABELS[category]:8s} {med(category, 'spectral', 'centroid_hz'):9.0f} "
        f"{med(category, 'spectral', 'tilt_db_per_oct'):8.2f} "
        f"{med(category, 'spectral', 'flatness'):9.4f} "
        f"{med(category, 'hnr_db'):8.2f}"
    )

bands = list(by_cat("lumine")[0]["spectral"]["ltas_db_rel_1khz"].keys())
print("\\nLTAS relatif 1 kHz (median per kategori):")
print(f"{'Band':12s} " + " ".join(f"{LABELS[c]:>9s}" for c in CATEGORIES))
for band in bands:
    values = [med(c, "spectral", "ltas_db_rel_1khz", band) for c in CATEGORIES]
    print(f"{band:12s} " + " ".join(f"{v:9.1f}" for v in values))
"""
)

code(
    """
mfccs = {}
for category in CATEGORIES:
    rows = []
    for row in by_cat(category):
        y = load_mono(cached_path(row), F0_SR)
        mfcc = librosa.feature.mfcc(y=y, sr=F0_SR, n_mfcc=13, n_fft=1024, hop_length=160)
        rows.append(mfcc.mean(axis=1))
    mfccs[category] = np.vstack(rows)

fig, axes = plt.subplots(1, 2, figsize=(11, 3.4))
for axis, category in zip(axes, ["lumine", "furina"]):
    matrix = mfccs[category]
    image = axis.imshow(matrix.T, aspect="auto", origin="lower", cmap="magma")
    axis.set_yticks(range(13))
    axis.set_ylabel("MFCC index")
    axis.set_xlabel("File")
    axis.set_title(f"MFCC mean — {LABELS[category]}")
    plt.colorbar(image, ax=axis, fraction=0.046, pad=0.03)
plt.tight_layout()
plt.show()

# Jarak antar centroid MFCC (deskriptif, bukan similarity score).
centroids = {c: mfccs[c].mean(axis=0) for c in CATEGORIES}
for first in CATEGORIES:
    for second in CATEGORIES:
        if first < second:
            distance = float(np.linalg.norm(centroids[first] - centroids[second]))
            print(f"Jarak MFCC {LABELS[first]} vs {LABELS[second]}: {distance:.2f} (deskriptif)")
"""
)

md(
    """
**Interpretasi.** Furina paling terang (centroid tertinggi, tilt paling landai). Lumine berada di antara Furina dan sumber, dengan energi pita atas yang relatif kuat. Sumber paling gelap dan memiliki HNR proxy paling rendah, konsisten dengan rekaman ruangan/video. HNR proxy sensitif terhadap kemiringan spektrum dan kompresi, jadi jangan dibaca sebagai nilai SNR absolut.
"""
)

md(
    """
## Section 8 — Prosody Analysis

Prosodi diukur dari track F0/RMS: kontur F0, rentang p10–p90, IQR, voiced ratio, jumlah segmen voiced, laju segmen, jeda, dan kemiringan kontur. Tidak ada kesimpulan emosi atau maksud karakter.

Catatan: perubahan timing (time-stretch) akan melanggar jaminan durasi aplikasi. Karena itu prosodi hanya dipakai untuk **kalibrasi pitch register** dan dokumentasi batasan, bukan untuk transformasi kontur per fonem.
"""
)

code(
    """
print(f"{'Kategori':8s} {'F0 med':>7s} {'Range st':>8s} {'IQR st':>7s} {'Voiced':>7s} {'Seg/menit':>9s} {'Pause':>7s} {'Slope st/s':>10s}")
print("-" * 76)
for category in CATEGORIES:
    print(
        f"{LABELS[category]:8s} {med(category, 'f0', 'f0_median_hz'):7.1f} "
        f"{med(category, 'f0', 'f0_range_st'):8.2f} {med(category, 'f0', 'f0_iqr_st'):7.2f} "
        f"{med(category, 'f0', 'voiced_ratio'):7.3f} "
        f"{med(category, 'prosody', 'voiced_segment_rate_per_min'):9.1f} "
        f"{med(category, 'prosody', 'pause_ratio'):7.3f} "
        f"{med(category, 'prosody', 'f0_slope_median_st_per_s'):10.2f}"
    )
"""
)

code(
    """
contour_rows = {
    "Lumine": next(r for r in by_cat("lumine") if "Opening_Treasure" in r["path"]),
    "Furina": next(r for r in by_cat("furina") if "Ascension_-_02" in r["path"]),
    "Sumber": next(r for r in by_cat("saya") if "08.00.wav" in r["path"]),
}

fig, axes = plt.subplots(3, 1, figsize=(11, 6.0), sharex=False)
for axis, (label, row) in zip(axes, contour_rows.items()):
    y = load_mono(cached_path(row), F0_SR)
    f0 = f0_track(y, F0_SR, method="pyin")
    time = np.arange(f0.size) * 160 / F0_SR
    axis.plot(time, f0, color=COLORS[row["category"]], linewidth=0.9)
    axis.set_ylabel("F0 (Hz)")
    axis.set_title(f"{label} — kontur F0 (PYIN)")
    axis.set_ylim(60, 500)
axes[-1].set_xlabel("Waktu (s)")
plt.tight_layout()
plt.show()

print("Validasi YIN vs PYIN pada file contoh (median F0):")
print(f"{'File':10s} {'YIN Hz':>8s} {'PYIN Hz':>8s} {'Selisih st':>10s}")
for label, row in contour_rows.items():
    y = load_mono(cached_path(row), F0_SR)
    yin = f0_statistics(f0_track(y, F0_SR, method="yin"))["f0_median_hz"]
    pyin = f0_statistics(f0_track(y, F0_SR, method="pyin"))["f0_median_hz"]
    diff = 12.0 * np.log2(pyin / yin) if yin > 0 and pyin > 0 else float("nan")
    print(f"{label:10s} {yin:8.1f} {pyin:8.1f} {diff:10.2f}")
"""
)

code(
    """
fig, axes = plt.subplots(1, 2, figsize=(10, 3.2))
for axis, key, title in zip(
    axes,
    ["f0_range_st", "f0_iqr_st"],
    ["Rentang F0 p10–p90 (st)", "IQR F0 (st)"],
):
    data = [[r["f0"][key] for r in by_cat(c)] for c in CATEGORIES]
    box = axis.boxplot(data, patch_artist=True, widths=0.55, showfliers=False)
    for patch, category in zip(box["boxes"], CATEGORIES):
        patch.set_facecolor(COLORS[category])
        patch.set_alpha(0.55)
    axis.set_xticks([1, 2, 3], [LABELS[c] for c in CATEGORIES])
    axis.set_title(title)
plt.tight_layout()
plt.show()
"""
)

md(
    """
**Interpretasi.** Rentang F0 ketiga kelompok mirip (sekitar 8–11 semitone). Perbedaan utama bukan pada lebar rentang, melainkan pada **register** (median F0). Karena itu tidak ada bukti kuat bahwa ekspansi/kompresi kontur F0 akan membawa hasil lebih dekat ke karakter; risiko artefaknya lebih besar daripada manfaatnya. Prosodi tetap didokumentasikan, tetapi tidak diaktifkan sebagai DSP pada preset.
"""
)

md(
    """
## Section 9 — Dynamic Analysis

Dinamika diukur dari RMS envelope. Bedakan:

- **Amplitude normalization:** satu gain agar peak menyentuh target (dilakukan `finalize_output`).
- **Loudness normalization:** penyesuaian level perseptual (tidak dilakukan; tidak ada LUFS meter di aplikasi).

Yang dilaporkan adalah peak, RMS, crest factor, dynamic range, noise floor, dan SNR proxy. Semua berbasis sampel, bukan LUFS.
"""
)

code(
    """
print(f"{'Kategori':8s} {'Peak':>7s} {'RMS':>7s} {'Crest':>7s} {'DR':>7s} {'Noise':>8s} {'SNRpx':>7s}")
print("-" * 58)
for category in CATEGORIES:
    print(
        f"{LABELS[category]:8s} "
        f"{med(category, 'dynamics', 'peak_dbfs'):7.1f} "
        f"{med(category, 'dynamics', 'rms_dbfs'):7.1f} "
        f"{med(category, 'dynamics', 'crest_factor_db'):7.1f} "
        f"{med(category, 'dynamics', 'dynamic_range_db'):7.1f} "
        f"{med(category, 'dynamics', 'noise_floor_dbfs'):8.1f} "
        f"{med(category, 'dynamics', 'snr_proxy_db'):7.1f}"
    )
"""
)

code(
    """
row = contour_rows["Sumber"]
y = load_mono(cached_path(row), SPECTRAL_SR)[: SPECTRAL_SR * 10]
frames = librosa.util.frame(y, frame_length=1024, hop_length=256).T
rms = 20 * np.log10(frame_rms(frames) + 1e-9)
time = (np.arange(rms.size) * 256 + 512) / SPECTRAL_SR

plt.figure(figsize=(10, 3.2))
plt.plot(time, rms, color=COLORS["saya"], linewidth=0.9)
for percentile, style in [(10, "--"), (50, "-"), (90, ":")]:
    value = float(np.percentile(rms, percentile))
    plt.axhline(value, color="black", linestyle=style, linewidth=0.8, alpha=0.6)
    plt.text(time[-1], value, f" p{percentile}={value:.1f}", va="bottom", fontsize=7)
plt.xlabel("Waktu (s)")
plt.ylabel("RMS frame (dBFS)")
plt.title("RMS envelope sumber — ilustrasi dynamic range")
plt.tight_layout()
plt.show()
"""
)

md(
    """
**Interpretasi.** Sumber memiliki dynamic range dan crest factor lebih tinggi; referensi karakter lebih padat. Kompresi moderat dapat mengurangi crest tanpa menghilangkan konsonan. Mengejar dynamic range referensi secara persis akan membutuhkan kompresi/limiting berat dan berpotensi menimbulkan pumping; karena itu preset memakai kompresi moderat dan hasilnya dilaporkan apa adanya.
"""
)

md(
    """
## Section 10 — Comparative Analysis

Perbandingan dilakukan pada median per file, bukan rata-rata seluruh sampel, untuk mengurangi bias file panjang. Tabel di bawah merangkum metrik yang paling relevan. Perbandingan tetap memiliki batasan: isi fonetik, durasi, dan proses rekaman berbeda.
"""
)

code(
    """
metrics = [
    ("F0 median (Hz)", ("f0", "f0_median_hz")),
    ("F0 range (st)", ("f0", "f0_range_st")),
    ("F1 (Hz)", ("formants", "f1_hz")),
    ("F2 (Hz)", ("formants", "f2_hz")),
    ("Formant disp. (Hz)", ("formants", "formant_dispersion_hz")),
    ("Centroid (Hz)", ("spectral", "centroid_hz")),
    ("Tilt (dB/okt)", ("spectral", "tilt_db_per_oct")),
    ("HNR proxy (dB)", ("hnr_db",)),
    ("Dynamic range (dB)", ("dynamics", "dynamic_range_db")),
    ("Crest (dB)", ("dynamics", "crest_factor_db")),
    ("Voiced ratio", ("f0", "voiced_ratio")),
]

print(f"{'Metrik':22s} {'Lumine':>8s} {'Furina':>8s} {'Sumber':>8s} {'L−S':>8s} {'F−S':>8s}")
print("-" * 70)
for label, keys in metrics:
    values = [med(c, *keys) for c in CATEGORIES]
    print(
        f"{label:22s} {values[0]:8.2f} {values[1]:8.2f} {values[2]:8.2f} "
        f"{values[0] - values[2]:+8.2f} {values[1] - values[2]:+8.2f}"
    )
"""
)

code(
    """
fig, axes = plt.subplots(1, 2, figsize=(11, 3.4))

for category in CATEGORIES:
    freqs, ltas = category_ltas(category)
    mask = (freqs >= 80) & (freqs <= 12000)
    axes[0].plot(freqs[mask], ltas[mask], color=COLORS[category], label=LABELS[category], linewidth=1.3)
axes[0].set_xscale("log")
axes[0].set_xticks([100, 250, 500, 1000, 2000, 4000, 8000, 12000], ["100", "250", "500", "1k", "2k", "4k", "8k", "12k"])
axes[0].set_xlabel("Frekuensi (Hz)")
axes[0].set_ylabel("dB rel 1 kHz")
axes[0].set_title("LTAS")
axes[0].legend(frameon=False, fontsize=8)

for category in CATEGORIES:
    values = [r["spectral"]["centroid_hz"] for r in by_cat(category)]
    axes[1].hist(values, bins=10, alpha=0.5, color=COLORS[category], label=LABELS[category])
axes[1].set_xlabel("Spectral centroid (Hz)")
axes[1].set_ylabel("Jumlah file")
axes[1].set_title("Distribusi centroid")
axes[1].legend(frameon=False, fontsize=8)

plt.tight_layout()
plt.show()
"""
)

md(
    """
**Cara membaca.** Selisih F0 median adalah bukti terkuat dan paling langsung bisa dimanipulasi (target F0). Selisih tilt/centroid mendukung brightening, tetapi sebagian dipengaruhi perbedaan F0 dan isi fonetik. Selisih formant cukup untuk menyimpulkan bahwa formant harus dipisahkan dari pitch, tetapi tidak cukup untuk menentukan nilai β secara presisi. Selisih dinamika mendukung kompresi moderat, bukan kompresi berat.
"""
)

md(
    """
## Section 11 — Findings & DSP Parameter Mapping

| Hasil analisis | Parameter DSP | Status |
|---|---|---|
| Median F0 Lumine/Furina jauh di atas sumber | `target_f0_hz` (pitch otomatis) | Didukung kuat; diimplementasikan |
| Pitch shift ikut menaikkan formant ~2× | `formant_ratio` relatif sumber + kompensasi pitch | Didukung arah; nilai presisi terbatas |
| Tilt target lebih landai, centroid lebih tinggi | `timbre_tilt_db_per_oct` + EQ/brightness | Didukung kuat untuk arah |
| Dynamic range/crest sumber lebih tinggi | `compression_amount` | Didukung; kompresi moderat |
| Rentang F0 ketiga kelompok mirip | Tidak ada parameter prosodi | Tidak didukung untuk transformasi kontur |
| Perbedaan timing/speaking rate | Time-stretch | Di luar cakupan; melanggar durasi terkunci |

### 11.1 Perhitungan yang dapat diaudit
"""
)

code(
    """
f0_source = med("saya", "f0", "f0_median_hz")
for category in ["lumine", "furina"]:
    target = med(category, "f0", "f0_median_hz")
    semitone = 12 * np.log2(target / f0_source)
    print(f"{LABELS[category]}: target {target:.1f} Hz dari sumber {f0_source:.1f} Hz -> {semitone:+.2f} st")

for category in ["lumine", "furina"]:
    delta_tilt = med(category, "spectral", "tilt_db_per_oct") - med("saya", "spectral", "tilt_db_per_oct")
    delta_crest = med(category, "dynamics", "crest_factor_db") - med("saya", "dynamics", "crest_factor_db")
    print(f"{LABELS[category]}: delta tilt {delta_tilt:+.2f} dB/okt, delta crest {delta_crest:+.2f} dB")
"""
)

md(
    """
**Catatan penting.** Angka pitch di atas dihitung dari median file sumber pada dataset ini, bukan resep universal. Preset aplikasi memakai `target_f0_hz`, sehingga pitch dihitung ulang dari F0 input pengguna. Formant ratio tidak dihitung dari pencocokan F1/F2 presisi karena estimasi LPC tidak stabil; nilainya dipilih konservatif dan harus divalidasi dengan pendengaran.
"""
)

md(
    """
## Section 12 — Preset Design Recommendations

Nilai berikut adalah nilai final yang diimplementasikan di `config/CONFIG_BuiltinPresets.py`. Semua parameter dapat diaudit dan diubah tanpa menyentuh kode DSP.
"""
)

code(
    """
from config.CONFIG_BuiltinPresets import builtin_presets

for preset in builtin_presets():
    if preset.name not in {"Lumine", "Furina"}:
        continue
    print(f"=== {preset.name} ===")
    print(f"target F0        : {preset.target_f0_hz:.0f} Hz")
    print(f"formant ratio    : {preset.formant_ratio:.2f}x (relatif sumber)")
    print(f"timbre tilt      : {preset.timbre_tilt_db_per_oct:+.1f} dB/okt")
    print(f"compression      : {preset.compression_amount * 100:.0f}%")
    print(f"EQ 80/250/1k/4k/12k: {preset.eq_gains_db}")
    print(f"brightness       : {preset.brightness_db:+.1f} dB")
    print(f"HPF              : {preset.hpf_enabled}")
    print()
"""
)

md(
    """
### 12.1 Rasional parameter

| Parameter | Lumine | Furina | Dasar |
|---|---:|---:|---|
| Target F0 | 322 Hz | 320 Hz | Lumine ≈ median kategori (322.3 Hz); Furina 320 Hz dipilih di dalam rentang antar-file 293–352 Hz (median 329.2 Hz), sedikit di bawah median agar tidak overshoot. Pitch dihitung dari F0 input |
| Formant ratio | 1.10× | 1.12× | Arah formant target lebih tinggi; nilai konservatif, bukan hasil pencocokan presisi |
| Tilt | +4.0 dB/okt | +4.5 dB/okt | Tilt sumber lebih curam; target lebih terang |
| EQ 250 Hz | −3 dB | −3 dB | Mengurangi boominess sumber |
| EQ 4 kHz | 0 dB | +1 dB | Presence Furina sedikit lebih tinggi |
| EQ 12 kHz | +2 dB | +1 dB | Lumine lebih banyak energi pita atas |
| Brightness | +0.5 dB | +0.5 dB | Halus, menghindari harshness |
| Compression | 85% | 80% | Menurunkan crest; tidak dikejar sampai DR referensi |
| HPF | aktif | aktif | Membuang rumble |

### 12.2 Parameter yang masih estimasi/eksperimental

- `formant_ratio`: arah didukung, nilai presisi tidak. Wajib listening test.
- `compression_amount`: nilai dipilih untuk mengurangi crest tanpa pumping; target DR referensi tidak dicapai penuh.
- `timbre_tilt`: nilai dipilih dari selisih tilt; interaksi dengan EQ dan F0 membuat hasil per file bervariasi.

### 12.3 Batasan pendekatan DSP

- Tidak ada kloning identitas atau artikulasi.
- Formant LPC tidak reliable untuk matching presisi.
- Prosodi/timing tidak diubah.
- Semua output dinormalisasi ke −1 dBFS, sehingga perbedaan kenyaringan antar-preset hilang.
"""
)

md(
    """
## Section 13 — Conclusion

1. **Perbedaan paling kuat** antara sumber dan kedua karakter adalah **register F0** (sekitar 140 Hz vs 320–330 Hz) dan **kecerahan spektral** (tilt/centroid).
2. **Formant** harus dipisahkan dari pitch. Tanpa kompensasi, pitch +12 st menaikkan formant ~2× dan menghasilkan karakter chipmunk. Estimasi LPC cukup untuk arah, tidak untuk pencocokan presisi.
3. **Prosodi** ketiga kelompok mirip pada rentang F0; tidak ada bukti kuat untuk transformasi kontur. Perubahan timing berada di luar cakupan karena melanggar jaminan durasi.
4. **Dinamika** sumber lebih lebar; kompresi moderat didukung, tetapi mengejar dynamic range referensi secara persis berisiko tidak natural.
5. Preset Lumine/Furina menggunakan **target F0 otomatis**, **formant relatif sumber**, **tilt + EQ**, dan **kompresi moderat**. Klaim kualitas harus mengikuti hasil pengujian objektif dan listening test pemilik, bukan klaim kemiripan identik.

### Langkah berikutnya

- Listening test pemilik untuk naturalness dan karakter.
- Evaluasi generalization pada file sumber lain (sudah diuji terbatas; lihat `docs/v2_experiment_report.md`).
- Jika formant masih terdengar muffled/phasy, pertimbangkan formant-preserving pitch shift satu pass.
"""
)

md(
    """
## Appendix — Reproducibility

```bat
cd /d D:\\voice_shifter_v2
.venv\\Scripts\\python.exe scripts\\prepare_reference_dataset.py
.venv\\Scripts\\python.exe scripts\\extract_reference_features.py
.venv\\Scripts\\python.exe -m jupyter nbconvert --to notebook --execute --inplace ^
  notebooks\\voice_reference_character_analysis.ipynb ^
  --ExecutePreprocessor.kernel_name=voiceshift-v2
```

File yang dihasilkan:

- `data/derived/referensi_analysis/manifest.json`
- `data/derived/referensi_analysis/summary.csv`
- `data/derived/referensi_analysis/features.json`
- `data/derived/referensi_analysis/features.csv`

Dataset asli tidak diubah.
"""
)

notebook = {
    "cells": cells,
    "metadata": {
        "kernelspec": {
            "display_name": "Python (VoiceShift V2)",
            "language": "python",
            "name": "voiceshift-v2",
        },
        "language_info": {
            "name": "python",
            "version": "3.11.6",
        },
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

NOTEBOOK_PATH.parent.mkdir(parents=True, exist_ok=True)
NOTEBOOK_PATH.write_text(json.dumps(notebook, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"Notebook ditulis: {NOTEBOOK_PATH} ({len(cells)} cells)")
