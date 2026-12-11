# L4: Laporan Integrasi Adaptive DSP V2.1.1

**Status:** IMPLEMENTED + TESTED, PASS WITH LIMITATIONS, MENUNGGU GATE L4
**Tanggal:** 5 Desember 2026
**Proyek:** `D:\voice_shifter_v2`
**Kontrak acuan:** `KONTRAK_KERJA_VOICESHIFT_V2.1.1.md`
**Desain acuan:** `experiments/v2_1_1/reports/L3_INTEGRATION_DESIGN.md`

---

## 1. Ringkasan eksekutif

Stage adaptive spectral gain B2 sudah diintegrasikan ke pipeline VoiceShift V2.1.1. Stage ini opsional, default bypass pada mode manual, dan aktif 100 persen pada preset Lumine dan Furina. Profil target Lumine dan Furina tersedia di `config/adaptive_profiles.json`.

Hasil utama:

1. Seluruh 283 test lulus.
2. Smoke test aplikasi exit 0 dengan screenshot baru.
3. Eksperimen integrasi 3 sumber x 2 preset x 3 strength menghasilkan 18 file audio.
4. Adaptive 50 dan 100 persen menurunkan LTAS MAE dan Wasserstein pada keenam pasangan sumber dan preset.
5. Tidak ada clipping, NaN, Inf, atau perubahan durasi pada 18 output.
6. Listening test subjektif belum dilakukan, sehingga klaim kualitas persepsi belum dibuat.

Status gate: **PASS WITH LIMITATIONS**. Bukti objektif kuat, evaluasi perseptual masih menunggu pemilik.

---

## 2. File yang diperiksa dan diubah

### 2.1 Backup

Backup sebelum perubahan kode:

```
backup/pre_l4_adaptive_20261205/
  checkpoint.md
  config/CONFIG_BuiltinPresets.py
  config/CONFIG_Settings.py
  docs/development_log.md
  src/core/CORE_PresetStore.py
  src/pipeline/CORE_AudioPipeline.py
  src/ui/CORE_Controllers.py
  src/ui/GUI_TransformControls.py
  SHA256SUMS.txt
```

### 2.2 File baru

| File | Keterangan |
|---|---|
| `src/processing/DSP_AdaptiveSpectrum.py` | Modul DSP B2: band energy, speech mask, quantile gain, smoothing, block gain, bypass |
| `config/CONFIG_AdaptiveProfiles.py` | Pemuat dan validator profil JSON |
| `config/adaptive_profiles.json` | Tabel 101 persentil x 5 pita untuk Lumine dan Furina |
| `scripts/build_adaptive_profiles.py` | Generator profil offline dari metadata L1 |
| `tests/test_adaptive_spectral.py` | 14 test unit DSP |
| `tests/test_adaptive_profiles.py` | 8 test pemuat profil |
| `tests/test_pipeline_adaptive.py` | 10 test integrasi pipeline |
| `tests/fixtures/pipeline_baseline.npz` | Baseline pipeline sebelum adaptive |
| `experiments/v2_1_1/scripts/exp_l4_integration.py` | Skrip eksperimen integrasi |
| `experiments/v2_1_1/audio/l4_integration/` | 18 WAV, metrics.json, metrics.csv |
| `experiments/v2_1_1/reports/L4_INTEGRATION.md` | Laporan ini |

### 2.3 File yang diubah

| File | Perubahan |
|---|---|
| `config/CONFIG_Settings.py` | Path profil dan konstanta adaptive |
| `config/CONFIG_BuiltinPresets.py` | `adaptive_profile` dan `adaptive_strength` pada Lumine dan Furina |
| `src/core/CORE_PresetStore.py` | Field baru, validasi, serialisasi, kompatibilitas JSON lama |
| `src/pipeline/CORE_AudioPipeline.py` | Field `ProcessParams`, sisipan stage setelah formant, catatan hasil |
| `src/ui/GUI_TransformControls.py` | Slider Adaptive, label, `apply_values`, `current_parameters`, `apply_preset` |
| `src/ui/CORE_Controllers.py` | Wiring `ProcessParams` dan status proses |
| `tests/test_presets.py` | Test field adaptive dan validasi |
| `tests/test_preset_ui.py` | 8 test UI adaptive |
| `checkpoint.md` | Status L4 |
| `docs/development_log.md` | Entri L4 |
| `docs/known_issues.md` | Isu baru adaptive |

---

## 3. Implementasi

### 3.1 Modul DSP

`src/processing/DSP_AdaptiveSpectrum.py` mengimplementasikan:

1. `band_energy_db`: STFT 2048, hop 512, energi rata-rata 5 pita per frame.
2. `speech_frame_mask`: mask otomatis dari RMS frame.
3. `quantile_gain_db`: pemetaan kuantil per pita pada frame speech.
4. `smooth_gain_db`: moving average 250 ms.
5. `apply_block_gain`: gain blok per pita pada STFT, fase asli dipertahankan.
6. `apply_adaptive_gain`: orkestrasi, strength, fade tepi mask, bypass, dan statistik.

Batas gain:

| Parameter | Nilai | Alasan |
|---|---|---|
| `clamp_db` | 12 dB | Mencegah gain ekstrem relatif terhadap koreksi statis |
| `attenuation_floor_db` | -15 dB | Mencegah pita tenggelam seperti -26 dB |
| `boost_ceiling_db` | +12 dB | Mencegah penguatan berlebih dan noise |
| `smoothing_ms` | 250 ms | Default eksperimen G |
| `fade_ms` | 20 ms | Mencegah diskontinuitas gain di tepi mask |

Speech mask:

1. RMS frame dari `librosa.feature.rms`.
2. Noise floor persentil 20, peak persentil 95.
3. Jika rentang peak dan noise floor kurang dari 15 dB, audio dianggap speech padat dan semua frame dipakai.
4. Threshold = maksimum noise floor + 10 dB dan peak - 35 dB.
5. Hysteresis 3 dB.
6. Gap kurang dari 100 ms diisi, segmen speech kurang dari 100 ms dibuang.
7. Rasio speech kurang dari 5 persen menghasilkan bypass.
8. Rasio speech lebih dari 95 persen memakai semua frame dengan alasan `mask_dense`.

Catatan implementasi: ambang speech padat 15 dB adalah penyempurnaan dari desain awal. Tanpa ambang ini, sinyal kontinu tanpa silence dapat dianggap tidak memiliki speech dan stage akan bypass.

### 3.2 Profil target

File `config/adaptive_profiles.json` berukuran 24.8 KB, berisi 101 persentil untuk 5 pita.

| Profil | File | Frame speech | Median 80-300 | Median 300-800 | Median 800-2000 | Median 2000-4000 | Median 4000-8000 |
|---|---|---|---|---|---|---|---|
| Lumine | 6 | 980 | 1.25 dB | 21.67 dB | 12.99 dB | 3.99 dB | -1.88 dB |
| Furina | 11 | 11609 | 0.86 dB | 20.57 dB | 12.95 dB | -0.28 dB | -6.86 dB |

Profil Lumine tetap ditandai `experimental` karena jumlah frame jauh lebih sedikit.

### 3.3 Pipeline

Urutan stage:

```
preprocess
  -> pitch
  -> formant dan tilt
  -> adaptive spectral gain (opsional)
  -> EQ
  -> compression
  -> finalize
```

Alasan posisi: pitch dan formant mengubah keseimbangan pita, sehingga adaptive gain ditempatkan setelah keduanya untuk mengoreksi sisa perbedaan timbre sebelum EQ statis.

Perilaku:

1. Strength 0 atau profil None: bypass total.
2. Audio kurang dari 1 detik, hening, atau mengandung NaN/Inf: bypass.
3. Profil tidak dikenal: bypass dengan catatan `profile_missing`.
4. Strength 100 persen: gain penuh setelah clamp dan smoothing.
5. Catatan hasil: `Adaptive 100% (furina)` atau `Adaptive dilewati: <alasan>`.

### 3.4 Preset dan UI

Field baru:

```python
adaptive_profile: str | None = None
adaptive_strength: float = 0.0
```

Preset bawaan:

| Preset | Profil | Strength |
|---|---|---|
| Lumine | `lumine` | 1.0 |
| Furina | `furina` | 1.0 |

UI:

1. Slider Adaptive 0 sampai 100 persen di panel Karakter.
2. Default 0 persen dan nonaktif tanpa preset.
3. Preset Lumine atau Furina mengaktifkan slider pada 100 persen.
4. Perubahan parameter lain tidak menghapus profil adaptive dari panel.
5. Reset menghapus profil dan mengembalikan slider ke 0.
6. Preset kustom menyimpan kedua field.

### 3.5 Kompatibilitas

1. JSON preset lama tanpa field adaptive tetap termuat dengan default None dan 0.0.
2. Strength 0 menghasilkan sampel identik dengan baseline sebelum integrasi.
3. Tidak ada dependency baru.
4. Tidak ada modul lama yang dihapus atau diganti nama.
5. Perubahan yang disengaja: preset bawaan Lumine dan Furina terdengar berbeda karena adaptive 100 persen.

---

## 4. Eksperimen integrasi L4

### 4.1 Setup

| Aspek | Nilai |
|---|---|
| Sumber | 07.48(2) F0 112.5 Hz, 08.00 F0 164.0 Hz, 08.00(3) F0 175.4 Hz |
| Preset | Lumine target 322 Hz, Furina target 320 Hz |
| Strength | 0, 50, 100 persen |
| Baseline | Preset yang sama dengan adaptive 0 persen |
| Pipeline | Pipeline aplikasi sebenarnya, pitch target aktif |
| Output | 18 WAV PCM 16-bit, 48 kHz mono |

### 4.2 Metrik

| Sumber | Preset | LTAS 0 | LTAS 50 | LTAS 100 | Wass 0 | Wass 50 | Wass 100 | F0 0 | F0 100 |
|---|---|---|---|---|---|---|---|---|---|
| 07.48(2) | Lumine | 9.150 | 8.658 | 8.246 | 9.515 | 8.587 | 7.901 | 307.7 | 312.1 |
| 07.48(2) | Furina | 11.221 | 10.282 | 9.566 | 10.903 | 9.379 | 8.133 | 313.1 | 314.3 |
| 08.00 | Lumine | 9.612 | 8.130 | 6.661 | 9.604 | 8.432 | 7.486 | 320.8 | 322.6 |
| 08.00 | Furina | 11.298 | 9.304 | 7.290 | 10.729 | 8.981 | 7.544 | 318.7 | 318.7 |
| 08.00(3) | Lumine | 7.565 | 6.424 | 5.265 | 8.330 | 7.149 | 6.168 | 320.2 | 329.9 |
| 08.00(3) | Furina | 10.650 | 8.494 | 6.198 | 10.319 | 8.119 | 6.163 | 317.0 | 320.6 |

Satuan LTAS dan Wasserstein adalah dB. F0 dalam Hz.

### 4.3 Perubahan dari adaptive 0 ke 100

| Sumber | Preset | Delta LTAS | Delta Wasserstein |
|---|---|---|---|
| 07.48(2) | Lumine | -0.904 | -1.614 |
| 07.48(2) | Furina | -1.655 | -2.770 |
| 08.00 | Lumine | -2.951 | -2.118 |
| 08.00 | Furina | -4.008 | -3.185 |
| 08.00(3) | Lumine | -2.300 | -2.162 |
| 08.00(3) | Furina | -4.452 | -4.156 |

Semua delta negatif, yang berarti jarak ke target menurun.

### 4.4 Kualitas sinyal

Semua 18 output:

1. Peak -1.000 dBFS.
2. Clipping ratio 0.0.
3. NaN dan Inf false.
4. Durasi sama dengan input.
5. Sample rate 48 kHz dan mono.

### 4.5 Temuan

1. Adaptive 50 persen sudah menurunkan kedua metrik pada semua pasangan. Adaptive 100 persen memberi nilai objektif terbaik.
2. Penurunan terbesar terjadi pada 08.00(3) Furina, LTAS -4.452 dB dan Wasserstein -4.156 dB.
3. Penurunan terkecil terjadi pada 07.48(2) Lumine, LTAS -0.904 dB dan Wasserstein -1.614 dB. Sumber ini memiliki F0 112.5 Hz dan terkena clamp pitch +18 st, sehingga output hanya mencapai 307 sampai 312 Hz.
4. Pita 80-300 Hz masih di atas target pada semua output. Target relatif sekitar -12 dB, sedangkan output adaptive 0 persen berada sekitar +7 sampai +10 dB dan output 100 persen sekitar +1.5 sampai +3 dB. Penyebabnya adalah attenuation floor -15 dB yang sengaja mencegah pita tenggelam.
5. F0 median dengan YIN pada 08.00(3) Lumine naik dari 320.2 Hz ke 329.9 Hz. Pemeriksaan ulang dengan `pyin` pada baseline dan adaptive 100 persen memberi median identik 331.28 Hz. Kenaikan pada metrik YIN karena sensitivitas estimator terhadap perubahan timbre, bukan perubahan pitch yang nyata.
6. Semua output masih membutuhkan penilaian pendengaran. Metrik pita tidak mengukur ringing, roughness perseptual, atau kejelasan konsonan.

### 4.6 Artefak

| Artefak | Lokasi |
|---|---|
| Audio 18 file | `experiments/v2_1_1/audio/l4_integration/` |
| Metrics JSON | `experiments/v2_1_1/audio/l4_integration/metrics.json` |
| Metrics CSV | `experiments/v2_1_1/audio/l4_integration/metrics.csv` |
| Konfigurasi | `experiments/v2_1_1/configs/exp_l4_integration.json` |
| Grafik LTAS | `experiments/v2_1_1/analysis/l4_ltas_mae.png` |
| Grafik Wasserstein | `experiments/v2_1_1/analysis/l4_wasserstein.png` |
| Grafik energi pita | `experiments/v2_1_1/analysis/l4_band_energy.png` |

---

## 5. Hasil pengujian

### 5.1 Unit dan regression

```
283 passed in 29.70s
```

Rincian:

1. 241 kasus lama tetap lulus.
2. 42 kasus baru lulus.
3. Baseline pipeline sebelum adaptive disimpan di `tests/fixtures/pipeline_baseline.npz`.
4. Strength 0 dan parameter default menghasilkan sampel identik dengan baseline.
5. Profil tidak dikenal, audio pendek, audio hening, dan NaN/Inf menghasilkan bypass.

### 5.2 Smoke test

```
[SMOKE] screenshot=ok path=D:\voice_shifter_v2\docs\evidence\smoke_v2_1_1_l4.png
[SMOKE] exit_code=0
```

Screenshot panel setelah digulir: `docs/evidence/smoke_v2_1_1_l4_scrolled.png`.

### 5.3 Uji manual tambahan

| Kasus | Hasil |
|---|---|
| 44.1 kHz mono | Bentuk dan sample rate dipertahankan, finite, peak 0.8913, catatan Adaptive 100% (furina) |
| 48 kHz stereo | Bentuk (96000, 2) dipertahankan, finite, peak 0.8913, catatan Adaptive 100% (furina) |
| Preset kustom dengan adaptive | Tersimpan dan termuat dengan kedua field |
| Reset | Profil dan strength kembali None dan 0 |

---

## 6. Masalah yang ditemukan

| # | Masalah | Dampak | Status |
|---|---|---|---|
| 1 | YIN median berubah pada 08.00(3) Lumine | Metrik F0 terlihat naik, padahal pyin identik | Diketahui, bukan perubahan pitch |
| 2 | Pita 80-300 Hz belum mencapai target | Target relatif -12 dB tidak tercapai karena floor -15 dB | Diharapkan, batas keamanan |
| 3 | Ringing batas pita belum dinilai | Artefak di sekitar 300, 800, 2000, 4000 Hz belum terbukti secara persepsi | Terbuka, perlu listening |
| 4 | Lumine hanya 980 frame speech | Profil kurang stabil | Eksperimental |
| 5 | Listening test belum | Klaim naturalness dan intelligibility belum sah | Terbuka |
| 6 | Preset bawaan berubah suara | Pengguna lama perlu tahu | Didokumentasikan |
| 7 | Mask pada musik dan reverb belum diuji | Fallback atau salah klasifikasi mungkin terjadi | Terbuka |
| 8 | B2 awalnya diuji pada satu sumber | Generalisasi baru diuji pada 3 sumber | Sebagian teratasi |

---

## 7. Keputusan teknis

| # | Keputusan | Alasan |
|---|---|---|
| 1 | Stage setelah formant, sebelum EQ | Mengoreksi sisa timbre sebelum kontrol tonal akhir |
| 2 | Gain blok per pita | Hasil B2 terbaik dan tanpa error rekonstruksi filter bank |
| 3 | Speech mask otomatis | Aplikasi tidak boleh bergantung pada CSV dataset |
| 4 | Profil JSON 101 persentil | Dapat diperiksa manusia, tanpa dependency, dapat diregenerasi |
| 5 | Default 0 manual dan 100 preset | Output lama identik, preset langsung mendapat efek |
| 6 | Profil tetap tersimpan saat preset lain diubah | Pengguna tidak kehilangan profil saat menyetel parameter |
| 7 | Bypass pada strength 0, profil hilang, audio pendek, hening, NaN/Inf | Keamanan dan kompatibilitas |
| 8 | Tidak mengintegrasikan C, D, E, F | Tidak ada bukti yang cukup atau gagal |

---

## 8. Rollback

1. Set `adaptive_strength=0.0` pada preset atau slider. Pipeline kembali ke perilaku lama tanpa menghapus kode.
2. Kembalikan file dari `backup/pre_l4_adaptive_20261205/` bila perlu rollback kode.
3. Hapus `config/adaptive_profiles.json` jika profil bermasalah. Aplikasi tetap berjalan dengan bypass.
4. Tidak ada migrasi data yang tidak dapat dibalik.

---

## 9. Rencana berikutnya

1. Listening test pemilik pada 18 file L4, minimal 6 pasangan baseline dan adaptive 100 persen.
2. L5 regression: input file, mikrofon, preview, export, perubahan parameter, silence, noise, clipping, file tidak valid, dan kestabilan GUI.
3. Jika listening menunjukkan ringing atau suara terlalu tajam, uji ulang dengan strength 50 persen, smoothing 250 ms, atau batas pita yang lebih halus.
4. L6 evaluasi final dan dokumentasi.
5. Menjaga profil Lumine sebagai eksperimental sampai ada validasi listening.

---

## 10. Persetujuan yang dibutuhkan

1. Apakah hasil L4 disetujui dan L5 boleh dimulai?
2. Apakah listening test dilakukan sekarang pada 18 file L4, atau cukup 6 pasangan perwakilan?
3. Apakah strength preset dipertahankan 100 persen, atau diturunkan ke 50 persen sampai listening selesai?
4. Apakah profil Lumine tetap ditandai eksperimental?
5. Apakah uji ringing pada sine sweep perlu dilakukan sebelum L5?
