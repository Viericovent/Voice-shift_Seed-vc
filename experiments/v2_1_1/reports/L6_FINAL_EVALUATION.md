# L6: Evaluasi Final dan Dokumentasi V2.1.1

**Status:** DISETUJUI PADA GATE L6, LISTENING PENDING
**Tanggal:** 5 Desember 2026
**Proyek:** `D:\voice_shifter_v2`
**Kontrak acuan:** `KONTRAK_KERJA_VOICESHIFT_V2.1.1.md`
**Laporan sebelumnya:** `L4_INTEGRATION.md`, `L5_REGRESSION.md`

---

## 1. Ringkasan eksekutif

L6 membandingkan baseline dan hasil akhir V2.1.1 pada kondisi aplikasi sebenarnya, yaitu pitch target preset aktif. Baseline adalah preset yang sama dengan adaptive strength 0 persen. Final adalah preset yang sama dengan adaptive strength 100 persen. Dengan definisi ini, perbedaan yang terukur hanya berasal dari stage adaptive B2.

Hasil utama:

1. Enam pasangan sumber dan preset diuji, yaitu 3 sumber x 2 preset.
2. Seluruh pasangan menunjukkan penurunan LTAS MAE dan Wasserstein.
3. Rata-rata delta LTAS MAE -2.712 dB dan rata-rata delta Wasserstein -2.667 dB. Nilai negatif berarti lebih dekat ke target profil.
4. Semua output final tetap peak -1.000 dBFS, tanpa clipping, NaN, Inf, atau perubahan durasi.
5. Paket A/B berisi 6 pasangan yang sudah disamakan loudness dan diberi kode buta.
6. Seluruh 286 test tetap lulus dan smoke test exit 0.
7. Listening test belum dilakukan, sehingga klaim naturalness dan intelligibility belum dibuat.

Status gate: **EVALUASI SELESAI, LISTENING PENDING**.

---

## 2. Definisi baseline dan final

| Istilah | Definisi | File |
|---|---|---|
| Baseline | Preset Lumine atau Furina dengan `adaptive_strength=0.0`; stage adaptive bypass | `audio/l4_integration/*__adaptive000.wav` |
| Final | Preset yang sama dengan `adaptive_strength=1.0`; stage adaptive aktif penuh | `audio/l4_integration/*__adaptive100.wav` |

Baseline bukan pipeline netral tanpa preset. Baseline sudah melewati pitch target, formant, tilt, EQ, dan kompresi yang sama. Ini disengaja agar perbandingan menjawab pertanyaan yang benar: apakah adaptive menambah nilai di atas pipeline V2 yang sudah ada.

Test `tests/test_pipeline_adaptive.py::test_default_params_match_pre_adaptive_baseline` membuktikan bahwa strength 0 menghasilkan output yang identik bit-per-bit dengan pipeline sebelum adaptive.

---

## 3. Konfigurasi final

### 3.1 Urutan pipeline

```
preprocess
  -> pitch (manual atau target F0)
  -> formant ratio dan timbre tilt
  -> adaptive spectral gain B2 (opsional)
  -> EQ 5 band
  -> compression
  -> finalize peak -1 dBFS
```

Alasan posisi adaptive setelah pitch dan formant: stage ini mengoreksi ketidakseimbangan pita residual sebelum EQ statis, sehingga EQ tetap menjadi kontrol karakter global yang dapat diprediksi. Risiko posisi ini dicatat di bagian 8.

### 3.2 Parameter preset

| Parameter | Lumine | Furina |
|---|---:|---:|
| `target_f0_hz` | 322.0 | 320.0 |
| `pitch_semitone` | 0.0 | 0.0 |
| `formant_ratio` | 1.10 | 1.12 |
| `timbre_tilt_db_per_oct` | 4.0 | 4.5 |
| `compression_amount` | 0.85 | 0.80 |
| `brightness_db` | 0.5 | 0.5 |
| `eq_gains_db` | (0, -3, 0, 0, 2) | (0, -3, 0, 1, 1) |
| `adaptive_profile` | lumine | furina |
| `adaptive_strength` | 1.0 | 1.0 |

### 3.3 Konstanta adaptive B2

| Konstanta | Nilai |
|---|---:|
| `ADAPTIVE_N_FFT` | 2048 |
| `ADAPTIVE_HOP` | 512 |
| `ADAPTIVE_SMOOTHING_MS` | 250.0 |
| `ADAPTIVE_CLAMP_DB` | 12.0 |
| `ADAPTIVE_ATTENUATION_FLOOR_DB` | -15.0 |
| `ADAPTIVE_BOOST_CEILING_DB` | 12.0 |
| `ADAPTIVE_FADE_MS` | 20.0 |
| `ADAPTIVE_MIN_DURATION_S` | 1.0 |
| Pita | 80-300, 300-800, 800-2000, 2000-4000, 4000-8000 Hz |

### 3.4 Lingkungan

| Item | Nilai |
|---|---|
| Versi aplikasi | 0.2.0 |
| Python | 3.11.6 |
| Sample rate proses | 48000 Hz |
| Format export WAV | PCM 16 bit |
| Peak output | -1.0 dBFS |

---

## 4. Metrik objektif baseline vs final

Metrik dihitung pada frame speech dari `segments.csv`. LTAS MAE adalah jarak rata-rata median 5 pita terhadap median profil target, dalam dB. Wasserstein adalah jarak distribusi energi pita per frame terhadap distribusi profil target, dalam dB. Semakin kecil semakin baik.

| Pair | Sumber | Preset | LTAS base | LTAS final | Delta LTAS | Wass base | Wass final | Delta Wass |
|---|---|---|---:|---:|---:|---:|---:|---:|
| L6-P01 | 07.48(2) | Lumine | 9.150 | 8.246 | -0.904 | 9.515 | 7.901 | -1.614 |
| L6-P02 | 07.48(2) | Furina | 11.221 | 9.566 | -1.655 | 10.903 | 8.133 | -2.770 |
| L6-P03 | 08.00 | Lumine | 9.612 | 6.661 | -2.951 | 9.604 | 7.486 | -2.118 |
| L6-P04 | 08.00 | Furina | 11.298 | 7.290 | -4.008 | 10.729 | 7.544 | -3.185 |
| L6-P05 | 08.00(3) | Lumine | 7.565 | 5.265 | -2.300 | 8.330 | 6.168 | -2.162 |
| L6-P06 | 08.00(3) | Furina | 10.650 | 6.198 | -4.452 | 10.319 | 6.163 | -4.156 |
| **Rata-rata** | | | | | **-2.712** | | | **-2.667** |

Catatan stabilitas:

1. Peak seluruh output -1.000 dBFS.
2. Clipping ratio 0 pada seluruh output.
3. Tidak ada NaN atau Inf.
4. Durasi tidak berubah.
5. Spectral flux berubah kurang dari 0.005 pada semua pasangan, dari 0.6915 menjadi 0.6915 pada P01 sampai 0.6782 menjadi 0.6747 pada P06. Tidak ada indikasi penambahan roughness global dari metrik ini.

---

## 5. Grafik

### 5.1 LTAS baseline vs final

`experiments/v2_1_1/analysis/l6_ltas_overlay.png`

Grafik ini menampilkan LTAS frame speech untuk sumber 08.00 pada kedua preset, dinormalkan ke 1 kHz. Garis putus-putus menandai batas pita. Kurva final lebih dekat ke bentuk target pada pita 300-800 Hz dan 4000-8000 Hz.

### 5.2 Median energi pita

`experiments/v2_1_1/analysis/l6_band_median.png`

Grafik ini menampilkan rata-rata median energi pita dari 3 sumber untuk baseline dan final, dibandingkan dengan target profil. Pita 80-300 Hz turun mendekati target, sedangkan pita 300-800 Hz juga turun. Pita 2000-4000 Hz dan 4000-8000 Hz bergerak lebih dekat ke target pada kedua preset.

### 5.3 Delta metrik per pasangan

`experiments/v2_1_1/analysis/l6_metric_delta.png`

Semua batang berada di sisi negatif, yang berarti final lebih dekat ke target daripada baseline pada kedua metrik. Delta terbesar terjadi pada Furina sumber 08.00(3), yaitu -4.452 dB untuk LTAS dan -4.156 dB untuk Wasserstein. Delta terkecil terjadi pada Lumine sumber 07.48(2), yaitu -0.904 dB dan -1.614 dB.

### 5.4 Grafik pendukung dari L4

1. `experiments/v2_1_1/analysis/l4_ltas_mae.png`
2. `experiments/v2_1_1/analysis/l4_wasserstein.png`
3. `experiments/v2_1_1/analysis/l4_band_energy.png`

---

## 6. Paket audio A/B

### 6.1 Isi paket

| Pair | Sumber | Preset | Urutan dengar | Target RMS (dBFS) |
|---|---|---|---|---:|
| L6-P01 | 07.48(2) | Lumine | BA | -20.000 |
| L6-P02 | 07.48(2) | Furina | BA | -20.037 |
| L6-P03 | 08.00 | Lumine | BA | -20.551 |
| L6-P04 | 08.00 | Furina | AB | -20.000 |
| L6-P05 | 08.00(3) | Lumine | AB | -21.050 |
| L6-P06 | 08.00(3) | Furina | AB | -21.556 |

File audio: `experiments/v2_1_1/audio/l6_final/L6-P01_A.wav` sampai `L6-P06_B.wav`.

### 6.2 Prosedur buta

1. Buka `experiments/v2_1_1/reports/L6_LISTENING_SHEET.csv`.
2. Dengarkan setiap pasangan sesuai kolom `order`. Jika `BA`, dengarkan B lebih dulu, lalu A.
3. Nilai setiap varian pada skala 1 sampai 7 untuk naturalness, intelligibility, timbre, pitch, resonance, prosody, dan artifacts.
4. Isi kolom `preference` dengan A, B, atau S jika seri.
5. Jangan membuka `L6_ANSWER_KEY.csv` sebelum seluruh penilaian selesai.

Kunci jawaban disimpan terpisah di `experiments/v2_1_1/reports/L6_ANSWER_KEY.csv`. Isinya menentukan varian mana yang baseline dan mana yang final untuk setiap A/B.

### 6.3 Penyamaan loudness

Setiap pasangan diturunkan ke RMS yang sama, yaitu minimum dari RMS baseline, RMS final, dan -20 dBFS. Tidak ada file yang dinaikkan levelnya. Metode ini dipilih agar perbedaan penilaian tidak didominasi perbedaan level. Batas peak -1 dBFS tetap dijaga.

Keterbatasan: RMS bukan LUFS. Penyamaan RMS tidak memperhitungkan weighting frekuensi persepsi. Untuk evaluasi ini, selisih RMS antar varian sudah dihilangkan, tetapi keseimbangan spektral tetap dapat memengaruhi persepsi loudness.

---

## 7. Checklist deliverables kontrak bagian 15

| # | Deliverable | Bukti | Status |
|---|---|---|---|
| 1 | Laporan audit kondisi awal | `experiments/v2_1_1/reports/L0_AUDIT.md` | Selesai |
| 2 | Inventarisasi dataset referensi | `experiments/v2_1_1/reports/L1_DATASET_QC.md`, `experiments/v2_1_1/metadata/dataset_manifest.csv`, `experiments/v2_1_1/metadata/segments.csv` | Selesai, 43 file |
| 3 | Notebook analisis karakteristik suara | `notebooks/voice_characteristic_analysis_v2_1_1.ipynb` | Selesai, 23 sel, 14 sel kode, 0 error |
| 4 | Grafik waveform, spectrogram, F0, spectral envelope, Hilbert envelope | `notebook_fig_01.png` sampai `notebook_fig_09.png`, `exp_d_envelopes.png`, `exp_e_formants.png`, `exp_f_contour_*.png` | Selesai |
| 5 | Hasil audio setiap eksperimen | `experiments/v2_1_1/audio/adaptive_gain/`, `block_stft/`, `filterbank/`, `envelope/`, `warping/`, `f0/`, `smoothing/`, `l4_integration/`, `l6_final/` | Selesai |
| 6 | Tabel perbandingan baseline dan metode baru | `L2_EXPERIMENTS.md` bagian 1, `L4_INTEGRATION.md` bagian 5, laporan ini bagian 4 | Selesai |
| 7 | Pipeline Adaptive DSP yang disetujui dan terintegrasi | `src/processing/DSP_AdaptiveSpectrum.py`, `src/pipeline/CORE_AudioPipeline.py` | Selesai |
| 8 | Unit test dan regression test | `tests/test_adaptive_spectral.py`, `test_adaptive_profiles.py`, `test_pipeline_adaptive.py`, `test_l5_adaptive_regression.py` | 286 test lulus |
| 9 | Dokumentasi modul yang dibuat atau diubah | Docstring modul, `docs/v2_dsp_mapping.md` bagian 6, `L3_INTEGRATION_DESIGN.md` | Selesai |
| 10 | Checkpoint pengembangan terbaru | `checkpoint.md` | Diperbarui |
| 11 | Laporan keterbatasan dan rekomendasi lanjutan | Bagian 8 dan 9 laporan ini, bagian 10 `L5_REGRESSION.md` | Selesai |

---

## 8. Keterbatasan

| # | Keterbatasan | Dampak | Status |
|---|---|---|---|
| 1 | Listening test belum dilakukan | Naturalness, intelligibility, dan artifacts belum terbukti secara persepsi | Terbuka |
| 2 | Metrik hanya mengukur jarak spektral ke profil | Jarak lebih kecil tidak otomatis berarti lebih enak didengar | Melekat pada metode |
| 3 | Profil dihitung dari referensi mentah, stage berjalan setelah pitch | Kalibrasi dapat menghasilkan koreksi berlebihan pada sumber tertentu | Dipantau |
| 4 | Hanya 3 sumber dan 2 preset | Generalisasi ke suara lain belum diuji | Terbatas |
| 5 | Profil Lumine eksperimental | 980 frame dari 6 file, lebih rentan bias dibanding Furina 11609 frame | Dicatat |
| 6 | Mask belum diuji pada musik dan reverb | Salah klasifikasi speech dapat menghasilkan gain yang tidak diinginkan | Terbuka |
| 7 | Ringing pada batas pita belum dinilai | Gain blok per pita dengan fade 20 ms dapat menimbulkan artefak | Terbuka |
| 8 | File 10 menit dan drag-and-drop fisik belum diuji | Jalur UI dan pemrosesan panjang belum terbukti | Terbuka |
| 9 | Playback FLAC flaky | Known issue #50, bukan regresi DSP | Dipantau |
| 10 | F0 YIN sensitif terhadap timbre | Perubahan median F0 pada 08.00(3) Lumine terbukti bukan perubahan pitch saat diverifikasi dengan pyin | Dijelaskan |

Catatan untuk nomor 10: pada L4, YIN menunjukkan median F0 08.00(3) Lumine naik dari 320.2 Hz ke 329.9 Hz setelah adaptive. Verifikasi dengan `librosa.pyin` menunjukkan baseline dan final sama-sama 331.28 Hz. Perbedaan ini berasal dari sensitivitas estimator terhadap perubahan timbre, bukan dari perubahan pitch.

---

## 9. Rekomendasi versi berikutnya

Setiap rekomendasi menyertakan alasan teknis.

1. **Listening test pemilik pada 6 pasangan L6 sebelum mengubah default.**
   Alasan: metrik objektif hanya mengukur kedekatan distribusi spektral. Keputusan naturalness dan artifacts memerlukan telinga manusia. Jika listening menunjukkan ketajaman atau ringing, default strength 100 persen perlu diturunkan atau profil dikalibrasi ulang.

2. **Uji ringing dengan sine sweep dan vokal sustain.**
   Alasan: gain diterapkan per blok pita dengan fade 20 ms. Diskontinuitas pada batas pita dapat menghasilkan ringing yang tidak terlihat pada metrik LTAS. Sine sweep per pita memberi bukti langsung.

3. **Uji mask pada musik dan reverb.**
   Alasan: speech mask memakai noise floor p20, peak p95, dan ambang `max(noise+10, peak-35)`. Asumsi ini valid untuk rekaman speech bersih, tetapi musik dan reverb dapat membuat mask salah klasifikasi.

4. **Uji file 10 menit dan drag-and-drop fisik.**
   Alasan: pemrosesan panjang menguji stabilitas memori dan respons UI. Drag-and-drop fisik menguji jalur event Qt yang tidak tercakup test offscreen.

5. **Kalibrasi ulang profil setelah pitch bila listening menunjukkan koreksi berlebihan.**
   Alasan: profil dihitung dari referensi mentah, sedangkan stage berjalan setelah pitch shift dan formant. Pergeseran formant dapat mengubah distribusi pita sumber sebelum adaptive.

6. **Dukung loader M4A.**
   Alasan: dataset referensi memuat M4A dan pengguna dapat membawa file M4A. Loader saat ini bergantung pada soundfile yang tidak mendukung M4A secara native.

7. **Siapkan paket exe dengan PyInstaller.**
   Alasan: aplikasi desktop offline perlu dapat dijalankan tanpa venv. Ini juga menguji dependensi runtime Qt Multimedia dan sounddevice di mesin bersih.

---

## 10. Keputusan teknis

1. Baseline L6 didefinisikan sebagai preset yang sama dengan adaptive 0 persen, bukan pipeline netral. Ini memisahkan efek adaptive dari efek preset.
2. Paket A/B disamakan loudness dengan penurunan RMS, tanpa boost, agar tidak menambah risiko clipping.
3. Penilaian A/B dilakukan buta. Kunci jawaban dipisahkan dari lembar penilaian.
4. L6 tidak mengubah kode pipeline. Hanya skrip evaluasi, audio A/B, grafik, dan dokumen.
5. Klaim kualitas persepsi tetap ditunda sampai listening selesai.
6. Rekomendasi versi berikutnya disusun sebagai backlog, bukan komitmen implementasi.

---

## 11. Verifikasi akhir

| Item | Hasil | Bukti |
|---|---|---|
| Test suite | 286 passed | `pytest -q` |
| Smoke test | exit 0 | `main.py --smoke-test --screenshot smoke_v2_1_1_l6.png` |
| Audio A/B | 12 file, 6 pasangan | `experiments/v2_1_1/audio/l6_final/` |
| Lembar listening | 6 baris, 16 kolom penilaian | `experiments/v2_1_1/reports/L6_LISTENING_SHEET.csv` |
| Kunci jawaban | 6 baris | `experiments/v2_1_1/reports/L6_ANSWER_KEY.csv` |
| Grafik | 3 gambar baru | `l6_ltas_overlay.png`, `l6_band_median.png`, `l6_metric_delta.png` |

---

## 12. Rencana setelah gate L6

1. Pemilik mengisi lembar listening L6.
2. Hasil listening dianalisis dan dibandingkan dengan metrik objektif.
3. Jika hasil konsisten, V2.1.1 dinyatakan selesai dan rekomendasi masuk backlog V2.2.
4. Jika hasil tidak konsisten, default strength atau profil ditinjau ulang sebelum rilis.
5. Checkpoint dan README diperbarui dengan status final.

---

## 13. Persetujuan yang dibutuhkan

1. Apakah evaluasi final L6 disetujui?
2. Apakah pemilik akan melakukan listening test dengan 6 pasangan L6 sekarang?
3. Jika listening menunjukkan ringing atau ketajaman, apakah prioritas perbaikan adalah menurunkan strength preset atau mengkalibrasi ulang profil?
4. Apakah tujuh rekomendasi di bagian 9 disetujui sebagai backlog V2.2?

---

## 14. Keputusan gate L6 (5 Desember 2026)

| Pertanyaan | Keputusan pemilik |
|---|---|
| Evaluasi final L6 | Disetujui. V2.1.1 dinyatakan selesai. |
| Waktu listening | Panduan diberikan lebih dulu, listening dilakukan setelah pemilik siap. |
| Arah perbaikan bila hasil negatif | Ditinjau setelah data listening terkumpul. |
| Backlog V2.2 | Tujuh rekomendasi disetujui sebagai backlog. |

Konsekuensi:

1. Status V2.1.1 menjadi selesai dengan satu keterbatasan terbuka, yaitu listening test pemilik.
2. Tidak ada perubahan kode setelah gate L6.
3. Pekerjaan berikutnya mengikuti backlog V2.2 dan menunggu hasil listening.
