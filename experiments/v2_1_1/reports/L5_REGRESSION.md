# L5: Laporan Regression Test V2.1.1

**Status:** PASS WITH LIMITATIONS, MENUNGGU GATE L5
**Tanggal:** 5 Desember 2026
**Proyek:** `D:\voice_shifter_v2`
**Kontrak acuan:** `KONTRAK_KERJA_VOICESHIFT_V2.1.1.md`
**Laporan L4:** `experiments/v2_1_1/reports/L4_INTEGRATION.md`

---

## 1. Ringkasan eksekutif

L5 menguji regresi setelah integrasi adaptive B2. Seluruh 286 test lulus, smoke test exit 0, mikrofon default dapat merekam, preview file adaptive dapat dimuat, dan export WAV dari UI berhasil.

Tidak ada regresi fungsional yang ditemukan. Keterbatasan utama tetap pada evaluasi persepsi dan pengujian perangkat fisik, bukan pada pipeline.

Status gate: **PASS WITH LIMITATIONS**.

---

## 2. Cakupan pengujian

| Item kontrak | Cakupan | Bukti |
|---|---|---|
| Input file | WAV mono/stereo, FLAC, OGG, file rusak, 3 kanal, file kosong, ekstensi salah | `tests/test_audio_loader.py`, `tests/test_validator.py` |
| Mikrofon | Rekaman 1 detik dari device default | Uji manual, bagian 4 |
| Preview | Muat file adaptive 26.645 s di `AudioPlayer` | Uji manual, bagian 5 |
| Export | Export WAV dari UI setelah proses adaptive | `tests/test_l5_adaptive_regression.py`, `tests/test_output_ui.py` |
| Perubahan parameter | Slider adaptive menandai stale dan menonaktifkan export | `tests/test_l5_adaptive_regression.py`, `tests/test_processing_ui.py` |
| Silence | Input hening ditolak preprocessing | `tests/test_preprocessing.py`, `tests/test_pipeline.py` |
| Noise | Noise reduction dan input noisy | `tests/test_preprocessing.py`, `tests/test_l5_adaptive_regression.py` |
| Clipping | Input clipped diproses dan dinormalisasi | `tests/test_l5_adaptive_regression.py`, `tests/test_postprocess.py` |
| File tidak valid | Path hilang, direktori, file kosong, NaN | `tests/test_validator.py` |
| Kestabilan GUI | Smoke test dan proses adaptive berulang | `docs/evidence/smoke_v2_1_1_l5.png`, `tests/test_l5_adaptive_regression.py` |

---

## 3. Hasil test suite

```
286 passed in 32.21s
```

Rincian:

1. 283 kasus L4 tetap lulus.
2. 3 kasus regresi L5 baru lulus.
3. Tidak ada kegagalan playback FLAC pada run ini.
4. Tidak ada test yang di-skip.

Test L5 baru di `tests/test_l5_adaptive_regression.py`:

1. Input noisy dan clipped tetap finite, durasi tetap, peak -1 dBFS, catatan Adaptive 100 persen muncul.
2. Proses berulang dengan strength 0, 0.5, 1.0, 0.5, 0 stabil; output strength 0 pertama dan terakhir identik.
3. UI: preset Furina, proses adaptive, export WAV 2 detik 48 kHz, lalu slider adaptive diubah dan output menjadi stale dengan tombol export nonaktif.

---

## 4. Uji mikrofon

Device default: index 1, input 4 kanal, sample rate default 44100 Hz. Recorder menegosiasikan 48000 Hz dan 1 kanal.

Hasil:

```
recorded (47424, 1), sr 48000, peak 0.06192, finite True
```

Catatan:

1. Rekaman hanya di memori, tidak disimpan dan tidak diunggah.
2. Durasi sekitar 0.988 s karena timing buffer.
3. Isi rekaman tidak dinilai secara persepsi.
4. Perangkat virtual dan device eksternal tidak diuji.

---

## 5. Uji preview

File: `experiments/v2_1_1/audio/l4_integration/17-09-2026_08.00__furina__adaptive100.wav`.

Hasil:

```
Duration: 00:00:26.65, 48000 Hz, mono, pcm_s16le
duration_ms 26645, error kosong
```

Catatan: yang diuji adalah pemuatan dan durasi oleh QtMultimedia. Pemutaran dengan speaker fisik tidak diaudit dalam laporan ini. Test playback FLAC dan OGG yang ada tetap lulus.

---

## 6. Uji export

Skenario UI:

1. Muat tone 2 detik 48 kHz.
2. Pilih preset Furina, adaptive 100 persen.
3. Proses.
4. Export WAV ke folder sementara.

Hasil:

1. File WAV terbentuk.
2. Sample rate 48000 Hz.
3. Jumlah sampel 96000.
4. Peak sekitar 0.891, setara -1 dBFS.
5. Setelah slider adaptive diubah, status menampilkan "berubah" dan tombol WAV/FLAC nonaktif.

---

## 7. Uji perubahan parameter

| Perubahan | Hasil |
|---|---|
| Slider adaptive 100 ke 50 | Output lama menjadi stale, export nonaktif |
| Slider pitch | Test lama tetap lulus, output stale |
| Slider EQ | Test lama tetap lulus, output stale |
| Reset | Parameter dan profil adaptive kembali default |

Catatan: setelah preset berubah menjadi tidak terpilih karena parameter lain diubah, profil adaptive tetap tersimpan di panel. Ini sesuai desain L3.

---

## 8. Uji silence, noise, clipping, dan file tidak valid

| Kasus | Hasil |
|---|---|
| Audio hening | Ditolak dengan error validasi, tidak masuk pipeline |
| Audio hampir hening | Ditolak preprocessing |
| Noise reduction | Lulus test existing, noise hanya berkurang di segmen noise |
| Input noisy dan clipped | Diproses, finite, peak -1 dBFS, tanpa clipping |
| File rusak | Ditolak loader dengan pesan yang jelas |
| File 3 kanal | Ditolak validator |
| File NaN | Ditolak validator dan pipeline |

---

## 9. Kestabilan GUI

1. Smoke test `main.py --smoke-test` exit 0.
2. Screenshot: `docs/evidence/smoke_v2_1_1_l5.png`.
3. Proses adaptive berulang lima kali dalam test tanpa crash, memory leak tidak diukur.
4. Panel kiri tetap dapat digulir; slider adaptive berada di baris terakhir panel karakter.
5. Tidak ada perubahan pada drag-and-drop, rekaman, preview, atau export selain penambahan stage adaptive.

---

## 10. Masalah dan keterbatasan

| # | Masalah | Dampak | Status |
|---|---|---|---|
| 1 | Listening test belum | Kualitas persepsi belum terbukti | Terbuka |
| 2 | Uji mikrofon hanya 1 detik dan device default | Belum menguji device eksternal dan ucapan nyata | Terbatas |
| 3 | Preview hanya memuat dan membaca durasi | Belum ada audit speaker fisik | Terbatas |
| 4 | File 10 menit tidak dijalankan ulang | Jalur blok panjang tidak diuji pada L5 | Terbatas |
| 5 | Drag-and-drop dengan mouse fisik belum | Jalur UI belum terbukti lewat interaksi nyata | Terbuka |
| 6 | Playback FLAC flaky | Known issue #50 | Dipantau |
| 7 | Ringing adaptive belum dinilai | Artefak batas pita belum terbukti secara persepsi | Terbuka |
| 8 | Mask pada musik dan reverb belum | Fallback atau salah klasifikasi mungkin terjadi | Terbuka |

---

## 11. Keputusan teknis

1. L5 dinyatakan PASS WITH LIMITATIONS karena semua regresi fungsional lulus, tetapi evaluasi persepsi dan perangkat fisik belum lengkap.
2. Tidak ada perubahan kode pipeline pada L5. Hanya test regresi baru dan dokumen.
3. Default adaptive 100 persen pada preset dipertahankan sampai listening test memberi bukti lain.
4. Profil Lumine tetap eksperimental.

---

## 12. Rencana berikutnya

1. L6 evaluasi final: bandingkan baseline dan hasil akhir, sajikan audio A/B, dokumentasikan keterbatasan.
2. Listening test pemilik pada 18 file L4, minimal 6 pasangan baseline dan adaptive 100 persen.
3. Jika listening menunjukkan ringing atau ketajaman, uji strength 50 persen atau smoothing alternatif.
4. Uji file 10 menit dan drag-and-drop fisik bila diperlukan.
5. Perbarui checkpoint dan README setelah gate L6.

---

## 13. Persetujuan yang dibutuhkan

1. Apakah hasil L5 disetujui dan L6 boleh dimulai?
2. Apakah listening test dilakukan sebelum L6 atau bersamaan dengan L6?
3. Apakah perlu uji file 10 menit dan drag-and-drop fisik sebelum L6?
4. Apakah default strength 100 persen dipertahankan sampai listening selesai?
