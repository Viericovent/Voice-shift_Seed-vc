# Audit Awal V2: Sebelum Pengembangan Preset Karakter

**Tanggal audit:** 1 Desember 2026
**Ruang lingkup:** `D:\voice_shifter_v2` (V2), checkpoint F0
**Sifat:** audit baca-saja; tidak ada perubahan kode pada tahap ini.

## 1. Metode

1. Membaca `checkpoint.md`, `docs/v2_roadmap.md`, `docs/development_log.md`,
   `docs/known_issues.md`, `README.md`, `docs/architecture.md`.
2. Membaca modul `config/`, `src/core/`, `src/pipeline/`, `src/processing/`,
   `src/ui/`, `src/analysis/`, dan daftar test.
3. Menjalankan suite test yang ada.
4. Memeriksa isi `data/input/referensi/` tanpa mengubah file.

## 2. Temuan status

| Area | Temuan |
|---|---|
| Checkpoint | F0 selesai; F1 formant “belum mulai”; F2–F4 belum |
| Test | 178 lulus, 0 gagal |
| Formant | Tidak ada `src/processing/DSP_SpectralEnvelope.py`; tidak ada parameter di pipeline/preset/UI |
| Timbre | Tidak ada tilt spektral; hanya EQ 5 band + brightness |
| Dynamics | Tidak ada kompresor |
| Prosody | Tidak ada parameter; D-V2-6 menyatakan tidak diimplementasikan |
| Target F0 | Belum ada; pitch hanya integer −12…+12 |
| Preset | 4 bawaan; skema belum punya field karakter |
| Dataset | Folder referensi disebut kosong di checkpoint |
| Dokumen V2 | Sebagian masih salinan V1; laporan uji V2 belum ada |

## 3. Arsitektur

Pemisahan lapisan sudah baik dan tidak perlu dirombak:

```
UI (PySide6) → controller/callback → DspWorker(QThread)
             → pipeline.process_audio
             → preprocessing → pitch → EQ → postprocess
             → AudioData → player/export
```

- `AudioData` konsisten float32 `(n_samples, n_channels)`.
- Worker thread mencegah UI freeze; ada guard satu proses aktif.
- `Preset`/`PresetStore` sudah punya validasi dan migrasi JSON.
- `src/analysis/` sudah menyediakan FFT, spektrogram, dan estimator F0.

**Kesimpulan:** tidak ada masalah arsitektur yang menghalangi penambahan
formant/timbre/dynamics. Perubahan harus memperluas pipeline yang ada, bukan
membuat jalur paralel.

## 4. Modul yang dapat dipakai ulang

| Modul | Fungsi | Rencana |
|---|---|---|
| `src/processing/AUDIO_Preprocessing.py` | DC removal, NR opsional, headroom | dipakai apa adanya |
| `src/processing/DSP_PitchShift.py` | phase vocoder | ditambah target F0 + float semitone |
| `src/processing/DSP_Equalizer.py` | EQ 5 band, brightness, HPF | tetap setelah formant |
| `src/processing/AUDIO_OutputNormalization.py` | normalisasi −1 dBFS, validasi | tetap terakhir |
| `src/core/CORE_PresetStore.py` | skema preset + validasi | ditambah field karakter |
| `src/analysis/ANALYSIS_PitchAutocorrelation.py` | estimator F0 | dipakai untuk verifikasi |
| `src/ui/GUI_TransformControls.py` | panel transformasi | ditambah panel karakter |

## 5. Masalah dan risiko yang dicatat

| # | Masalah | Dampak | Rencana |
|---|---|---|---|
| A1 | Checkpoint menyebut dataset kosong | Analisis tidak bisa dimulai | Periksa ulang isi folder; decode ke `data/derived` |
| A2 | M4A tidak didukung `soundfile` | Sebagian besar rekaman sumber tidak bisa dibaca langsung | Decode via `QAudioDecoder` ke WAV turunan |
| A3 | Belum ada formant/timbre/dynamics | Preset karakter hanya tebakan | Implementasi bertahap + test |
| A4 | Pitch absolut | Preset tidak mendarat di register yang sama untuk F0 berbeda | Mode target F0 otomatis |
| A5 | Dua resintesis (pitch lalu envelope) | Artefak phasiness mungkin bertambah | Batasi β efektif; ukur F0/peak; listening test |
| A6 | Formant LPC tidak presisi | Tidak boleh mengklaim pencocokan formant | Gunakan hanya arah; dokumentasikan batas |
| A7 | Prosody tidak didukung | Kontur intonasi tidak bisa ditransfer | Analisis saja; jangan implementasi |
| A8 | Kompresi agresif berisiko pumping | Kualitas turun | Amount 0–1 dengan mapping konservatif; uji DR/crest |
| A9 | Dokumen V2 masih salinan V1 | Status bisa menyesatkan | Tulis laporan V2 terpisah |

## 6. Keputusan yang diminta ke pemilik

| Pertanyaan | Pilihan yang diambil |
|---|---|
| Cara pitch | **Target F0 otomatis** (F0 input diukur, semitone dihitung, clamp ±18) |
| Acuan formant | **Relatif ke suara sumber** (β efektif = rasio target / rasio pitch) |
| Prosody | **Analisis saja + dokumentasi** (tidak ada transfer kontur) |
| Notebook | **Ya, ipykernel dev-only** (dijalankan end-to-end, output nyata) |

## 7. Rencana kerja setelah audit

1. Implementasi `spectral_envelope`, `formant`, `timbre`, `dynamics`.
2. Perluas `ProcessParams`, `Preset`, pipeline, dan UI.
3. Decode + analisis dataset; buat notebook 13 bagian.
4. Kalibrasi preset Lumine/Furina; eksperimen 3 file × 3 preset.
5. Test fungsional/DSP/regresi; perbarui dokumentasi dan checkpoint.

## 8. Status setelah audit (catatan penutup)

Audit ini ditulis sebelum implementasi. Per 1 Desember 2026 seluruh rencana
di atas sudah dijalankan; status terkini ada di `checkpoint.md` dan bukti di
`docs/v2_experiment_report.md`, `docs/v2_testing_report.md`, serta notebook
`notebooks/voice_reference_character_analysis.ipynb`.
