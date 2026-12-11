# Laporan Pengujian V2: Formant, Timbre, Dinamika, dan Preset Karakter

**Tanggal:** 1 Desember 2026
**Lingkungan:** Windows 11 Pro, Python 3.11.6, venv `D:\voice_shifter_v2\.venv`
**Status:** seluruh suite lulus; acceptance pemilik untuk kualitas subjektif belum dilakukan.

## 1. Ringkasan

| Item | Hasil |
|---|---|
| Perintah | `.venv/Scripts/python.exe -m pytest -q` |
| Test dikumpulkan | 232 |
| Lulus | 232 |
| Gagal | 0 |
| Waktu | 36.68 s |
| Smoke test GUI | `app.py --smoke-test` → exit 0, screenshot tersimpan |
| Baseline sebelum perubahan | 178 test lulus |

Kenaikan 54 test berasal dari modul DSP baru, target F0, integrasi preset,
dan kontrol karakter di UI.

## 2. Cakupan test baru

| File | Jumlah | Yang diuji |
|---|---:|---|
| `tests/test_spectral_envelope.py` | 15 | identitas, bentuk/kanal, F0 tetap saat formant warp, arah centroid, tilt +/−, stereo, blok 61 s, validasi parameter |
| `tests/test_dynamics.py` | 13 | bypass amount 0, monotonisitas mapping, DR turun, bentuk/rate tetap, stereo-linked, silence, validasi setelan, NaN input |
| `tests/test_pitch.py` | +8 | `estimate_median_f0`, silence → None, target tercapai, target = input → identitas, clamp ±18 st, target invalid, silence ditolak |
| `tests/test_pipeline.py` | +7 | catatan formant, kompensasi β terhadap pitch, target F0 menimpa slider, catatan kompresi, kombinasi parameter finite + peak −1 dBFS, durasi tetap |
| `tests/test_presets.py` | +5 | daftar 2 preset built-in, rentang field karakter, roundtrip field baru, preset lama tanpa field karakter tetap termuat, validasi nilai invalid |
| `tests/test_preset_ui.py` | +7 | Lumine/Furina mengisi kontrol, perubahan karakter menghapus pilihan preset, toggle target F0 menonaktifkan slider pitch, `current_parameters`, reset |
| `tests/test_processing_ui.py` | +1 | end-to-end GUI: preset Lumine → target 322 Hz, status "target 322 Hz" |

## 3. Pemeriksaan DSP

| Kriteria | Bukti |
|---|---|
| Tidak ada NaN/Inf | `test_shape_preserves_length_and_channels`, `test_compression_reduces_dynamic_range`, `test_combined_character_params_are_finite_and_limited` |
| Tidak ada clipping tak tertangani | peak output pipeline ≤ −1 dBFS + 1e-3; kompresor membatasi peak 0.999 |
| Pitch bekerja | +12 st → 440 Hz (tone 220 Hz); target 400 Hz dari 200 Hz → 400 Hz |
| Formant stabil terhadap F0 | warp β 1.20 tidak menggeser F0 200 Hz lebih dari 2% |
| Kompresi aman | DR turun > 3 dB pada amount 1.0; silence tetap < 1e-6 |
| Durasi/rate tidak berubah | `test_character_pipeline_preserves_duration`, `test_compression_preserves_shape_and_rate` |
| Target F0 ekstrem | clamp +18 st diuji pada tone 100 Hz; hasil < 450 Hz |

## 4. Regresi

- Seluruh test lama (178) tetap lulus.
- `formant_ratio=None` mempertahankan jalur lama: `test_eq_runs_after_pitch`
  membandingkan hasil pipeline dengan rangkaian manual dan lolos `atol=1e-6`.
- Preset lama sudah dihapus; preset bawaan kini hanya `Lumine` dan `Furina`,
  dan test daftar preset diperbarui dari 4 ke 2.
- Tidak ada perubahan pada kontrak `AudioData`, loader, preprocessing, EQ, atau
  format output.

## 5. Uji komparatif

Lihat `docs/v2_experiment_report.md`. Ringkas:

- Baseline 164 Hz → Lumine 320.8 Hz, Furina 318.7 Hz.
- File 146.8 Hz → 321.7 / 319.8 Hz.
- File 112.5 Hz → 307.7 / 313.1 Hz (clamp +18 st; dijelaskan di laporan).
- Centroid dan tilt bergerak ke arah referensi; DR/crest turun moderat.
- Tidak ada NaN/Inf; peak output ≤ −0.93 dBFS.

## 6. Catatan flakiness

Satu kali `tests/test_player_formats.py::test_playback_formats[FLAC-.flac]`
gagal saat suite penuh, lalu lulus saat dijalankan sendiri dan lulus pada
run penuh berikutnya. Penyebab paling mungkin: timing backend Qt Multimedia,
bukan perubahan DSP. Tidak ada test DSP yang flaky.

## 7. Yang belum diuji

- Listening test subjektif (formant, artefak metalik, pumping, kejelasan
  konsonan): file sudah disediakan di `data/output/eksperimen_v2/`.
- Persepsi identitas karakter; tidak ada klaim kloning.
- Uji pada perangkat audio eksternal / latensi playback.

## 8. Status gate V2

| Gate | Status | Catatan |
|---|---|---|
| F0: audit & baseline | ACCEPTED (V1) | diwarisi dari V1 |
| F1: formant | IMPLEMENTED + TESTED | acceptance menunggu listening test |
| F2: timbre | IMPLEMENTED + TESTED | acceptance menunggu listening test |
| F3: dynamics | IMPLEMENTED + TESTED | acceptance menunggu listening test |
| F4: preset + GUI | IMPLEMENTED + TESTED | acceptance menunggu listening test |

## 9. V2.1.1 L4 adaptive (5 Desember 2026)

- 283 test lulus dalam 29.70 s, terdiri dari 241 kasus lama dan 42 kasus baru.
- L5 menambah 3 test regresi, total menjadi 286 test lulus dalam 32.21 s.
- Test baru: 14 DSP adaptive, 8 pemuat profil, 10 integrasi pipeline, 8 UI adaptive, 2 validasi preset.
- Baseline pipeline sebelum adaptive disimpan di `tests/fixtures/pipeline_baseline.npz`; strength 0 dan parameter default menghasilkan sampel identik.
- Smoke test `main.py --smoke-test` exit 0. Screenshot: `docs/evidence/smoke_v2_1_1_l4.png`.
- Uji manual 44.1 kHz mono dan 48 kHz stereo mempertahankan bentuk, sample rate, dan nilai finite.
- Eksperimen integrasi 18 file: adaptive 50 dan 100 persen menurunkan LTAS MAE dan Wasserstein pada semua pasangan sumber dan preset.
- Semua output eksperimen peak -1.000 dBFS, clipping 0, NaN/Inf false, durasi tetap.
- Belum diuji: listening subjektif, ringing batas pita, mask pada musik/reverb.
- Detail: `experiments/v2_1_1/reports/L4_INTEGRATION.md`.

## 10. V2.1.1 L5 regression (5 Desember 2026)

- 286 test lulus dalam 32.21 s.
- Test L5 baru: input noisy dan clipped, proses adaptive berulang, serta export WAV dari UI diikuti status stale.
- Mikrofon default merekam 47424 sampel pada 48 kHz mono, peak 0.06192, finite.
- Preview file adaptive 26.645 s berhasil dimuat dengan durasi 26645 ms dan tanpa error.
- Export WAV dari UI menghasilkan 96000 sampel 48 kHz dengan peak sekitar 0.891.
- Smoke test exit 0. Screenshot: `docs/evidence/smoke_v2_1_1_l5.png`.
- Keterbatasan: file 10 menit, drag-and-drop fisik, speaker fisik, dan listening test belum diuji.
- Detail: `experiments/v2_1_1/reports/L5_REGRESSION.md`.

## 11. V2.1.1 L6 evaluasi final (5 Desember 2026)

- 286 test lulus, tidak ada perubahan kode pipeline pada L6.
- Enam pasangan baseline vs final diuji pada kondisi pitch target preset aktif.
- Seluruh pasangan menunjukkan penurunan LTAS MAE dan Wasserstein.
- Delta LTAS MAE berkisar -0.904 sampai -4.452 dB, rata-rata -2.712 dB.
- Delta Wasserstein berkisar -1.614 sampai -4.156 dB, rata-rata -2.667 dB.
- Semua output peak -1.000 dBFS, tanpa clipping, NaN, atau Inf.
- Paket A/B: 12 file WAV, loudness matched dengan penurunan RMS, penugasan A/B buta.
- Lembar penilaian: `experiments/v2_1_1/reports/L6_LISTENING_SHEET.csv`.
- Kunci jawaban: `experiments/v2_1_1/reports/L6_ANSWER_KEY.csv`.
- Smoke test exit 0. Screenshot: `docs/evidence/smoke_v2_1_1_l6.png`.
- Keterbatasan: listening test belum, metrik hanya jarak spektral, profil Lumine eksperimental.
- Detail: `experiments/v2_1_1/reports/L6_FINAL_EVALUATION.md`.
