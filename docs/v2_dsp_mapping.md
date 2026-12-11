# Pemetaan Analisis → Parameter DSP (V2)

**Tanggal:** 1 Desember 2026
**Sumber angka:** `notebooks/voice_reference_character_analysis.ipynb` (output nyata),
`data/derived/referensi_analysis/features.json`, `docs/v2_experiment_report.md`.

Dokumen ini menjelaskan bagaimana setiap temuan analisis diterjemahkan menjadi
parameter DSP, termasuk yang **tidak** diimplementasikan dan alasannya.

## 1. Ringkasan pemetaan

| Temuan analisis | Parameter DSP | Nilai Lumine | Nilai Furina | Status |
|---|---|---:|---:|---|
| Median F0 karakter ≈ 322/329 Hz; sumber 140 Hz | `target_f0_hz` | 322 Hz | 320 Hz | implemented |
| Pitch shift menaikkan formant bersama F0 | `formant_ratio` relatif sumber | 1.10× | 1.12× | implemented |
| Tilt karakter lebih landai (Δ +5.05/+4.45 dB/okt) | `timbre_tilt_db_per_oct` | +4.0 | +4.5 | implemented |
| Centroid karakter 822/1039 Hz vs 369 Hz | EQ 12 kHz + brightness | +2 dB, +0.5 dB | +1 dB, +0.5 dB | implemented |
| Energi 250 Hz sumber berlebih | EQ 250 Hz | −3 dB | −3 dB | implemented |
| DR karakter 20–29 dB vs 38 dB sumber | `compression_amount` | 0.85 | 0.80 | implemented |
| Rentang F0 ketiga grup mirip | - (prosodi) | - | - | analysis only |
| Perbedaan timing/rate | - (time-stretch) | - | - | rejected |
| Formant LPC tidak presisi | - (β presisi) | - | - | rejected |

## 2. Target F0

Input: median F0 voiced dari maksimum 20 detik pertama (YIN, 65–500 Hz,
frame berenergi rendah diabaikan).

```
semitone = 12 · log2(target_f0 / input_f0)
semitone = clamp(semitone, −18, +18)
```

- Target di luar 80–450 Hz ditolak.
- Jika |semitone| < 0.05, phase vocoder dilewati (identitas).
- Alasan clamp: shift > 18 st pada rekaman nyata menghasilkan artefak berat.
- Konsekuensi: file 112.5 Hz membutuhkan +18.2 st → clamp; hasil 307.7 Hz,
  bukan 322 Hz. Ini didokumentasikan di laporan eksperimen.

Implementasi: `src/processing/DSP_PitchShift.py` (`estimate_median_f0`,
`shift_pitch_to_target`), dipanggil `src/pipeline/CORE_AudioPipeline.py`.

## 3. Formant relatif sumber

Formant dinyatakan relatif terhadap suara sumber, bukan relatif terhadap
sinyal setelah pitch shift:

```
pitch_ratio      = 2^(applied_semitone / 12)
effective_beta   = formant_ratio / pitch_ratio
effective_beta   = clamp(effective_beta, 0.25, 2.0)
```

Contoh: pitch +12 st (ratio 2.0) dan `formant_ratio = 1.00` → β efektif 0.50.
Artinya envelope diturunkan 0.5× agar formant kembali ke ukuran sumber
setelah pitch menaikkannya 2×.

Metode: STFT → real cepstrum → lifter 1 ms → envelope → warp sumbu frekuensi
`E'(f) = E(f/β)` → residual harmonik `R = |S|/E` → rekonstruksi dengan fase
asli → ISTFT.

- Lifter 1 ms (bukan 2 ms) karena lifter 2 ms menangkap harmonik F0 tinggi
  dan ikut menggeser F0 (terukur −40 Hz pada β 0.57).
- Batas preset 0.80–1.25; batas DSP efektif 0.25–2.0.
- File > 60 s diproses per blok 30 s, overlap 2 s, crossfade 1 s.

Implementasi: `src/processing/DSP_SpectralEnvelope.py`,
`src/processing/DSP_SpectralEnvelope.py`, `src/pipeline/CORE_AudioPipeline.py`.

## 4. Timbre (tilt + EQ)

Tilt spektral adalah kemiringan dB/oktaf pada sumbu log-frekuensi, pivot 1 kHz:

```
gain_db(f) = tilt_db_per_oct · log2(f / 1000)
gain_db    = clamp(gain_db, −18, +18)
```

- Tilt diterapkan pada envelope, bukan pada EQ, agar tidak mengubah fase
  harmonik dan tidak menambah resonansi baru.
- Batas preset ±6 dB/okt; DSP ±12 dB/okt.
- EQ 5 band + brightness tetap dipakai untuk koreksi kasar (250 Hz, 4 kHz,
  12 kHz).

Implementasi: `src/processing/DSP_SpectralEnvelope.py` (wrapper), inti di
`src/processing/DSP_SpectralEnvelope.py`.

## 5. Dinamika (kompresor)

Satu kontrol `compression_amount` 0–1 dipetakan ke setelan yang dapat diaudit:

| Amount | Threshold | Ratio | Makeup | Knee |
|---:|---:|---:|---:|---:|
| 0.0 | −12 dB | 1.0:1 | 0 dB | 6 dB |
| 0.5 | −21 dB | 2.5:1 | +3 dB | 6 dB |
| 1.0 | −30 dB | 4.0:1 | +6 dB | 6 dB |

- Detektor peak stereo-linked, frame 2 ms, attack 10 ms, release 120 ms.
- Soft knee 6 dB; gain reduction diinterpolasi ke sampel.
- Output dibatasi 0.999; pipeline menormalisasi akhir ke −1 dBFS.
- Target DR referensi (20–29 dB) **tidak** dikejar penuh; amount 0.80–0.85
  hanya menurunkan DR sumber 41.5 → 37.8–38.6 dB. Kompresi lebih agresif
  berisiko pumping pada rekaman dinamis.

Implementasi: `src/processing/DSP_Dynamics.py`.

## 6. Adaptive spectral gain (V2.1.1)

Stage opsional setelah formant/tilt dan sebelum EQ statis. Tujuannya mengoreksi ketidakseimbangan energi 5 pita per frame terhadap profil target preset, bukan menggantikan EQ statis.

- Pita: 80-300, 300-800, 800-2000, 2000-4000, 4000-8000 Hz.
- STFT 2048 sampel, hop 512, energi pita per frame.
- Speech mask: RMS frame, noise floor persentil 20, peak persentil 95, ambang `max(noise+10, peak-35)` dB, histeresis 3 dB, isi jeda kurang dari 100 ms, buang speech kurang dari 100 ms.
- Bypass jika speech ratio kurang dari 5 persen. Jika lebih dari 95 persen, semua frame dianggap speech dan alasan `mask_dense` dicatat.
- Gain kuantil per pita terhadap profil 101 persentil. Clamp ±12 dB, floor -15 dB, ceiling +12 dB, smoothing 250 ms, fade 20 ms di tepi mask.
- Gain diterapkan per blok pita pada STFT dengan fase asli dipertahankan.
- Profil: `config/adaptive_profiles.json`, Lumine 980 frame dari 6 file (eksperimental), Furina 11609 frame dari 11 file.
- Alasan bypass: `strength_zero`, `profile_missing`, `too_short`, `silent`, `too_little_speech`, `invalid_samples`, `invalid_strength`, `no_gain`, `invalid_output`, `mask_dense`.

Implementasi: `src/processing/DSP_AdaptiveSpectrum.py`, pemuat `config/CONFIG_AdaptiveProfiles.py`, integrasi `src/pipeline/CORE_AudioPipeline.py`.

Catatan: profil dihitung dari referensi mentah, sedangkan stage berjalan setelah pitch shift dan formant. Kalibrasi dan risiko koreksi berlebihan diuji pada L4.

## 7. Yang tidak diimplementasikan

| Metode | Alasan |
|---|---|
| Warp formant berbasis LPC langsung | Tidak stabil; orde mengubah F1 hingga ratusan Hz; tidak ada ground truth |
| Sintesis formant/additive | Terlalu besar, risiko artefak, di luar cakupan DSP |
| Transfer kontur prosodi | Rentang F0 ketiga grup mirip (9–10 st); tidak ada bukti; mengubah timing melanggar durasi |
| Time-stretch / speaking rate | Mengubah durasi; tidak diminta |
| Breathiness (F3 roadmap lama) | Tidak termasuk lingkup tugas ini; tetap known issue |
| Neural voice conversion | Butuh GPU/dataset besar; di luar kontrak dan bukan kloning |

## 8. Batas keamanan

| Parameter | Batas |
|---|---|
| Pitch manual | −12…+12 st (integer) |
| Target F0 | 80…450 Hz; shift maksimum ±18 st |
| Formant preset | 0.80…1.25 |
| β efektif pipeline | 0.25…2.0 |
| Tilt preset | ±6 dB/okt |
| Tilt DSP | ±12 dB/okt, gain clamp ±18 dB |
| Compression | 0…1 |
| Peak output | −1 dBFS |

## 9. Verifikasi

- Notebook: F0, formant, tilt, DR, HNR, prosodi per kategori; YIN vs PYIN
  berbeda ≤ 0.25 st pada file contoh.
- Eksperimen: 3 file × 3 preset; output dianalisis ulang; tidak ada NaN/Inf;
  peak ≤ −0.93 dBFS.
- Test: 286 lulus (V2.1.1); lihat `docs/v2_testing_report.md` dan
  `experiments/v2_1_1/reports/L6_FINAL_EVALUATION.md`.
- Adaptive: 6 pasangan baseline vs final, delta LTAS -0.904 sampai -4.452 dB,
  delta Wasserstein -1.614 sampai -4.156 dB; tanpa clipping, NaN, atau Inf.

## 10. Keterbatasan yang harus disebut di laporan

1. Tidak ada kloning identitas; ini transformasi gaya.
2. Formant LPC hanya indikator arah.
3. DR referensi tidak dicapai penuh.
4. File F0 sangat rendah tidak mencapai target karena clamp.
5. Ringing batas pita adaptive belum dinilai secara persepsi.
6. Profil Lumine eksperimental dan profil dihitung dari referensi mentah.
7. Listening test belum dilakukan; klaim naturalness belum dibuat.
5. Kualitas subjektif belum dinilai (listening test menunggu pemilik).
