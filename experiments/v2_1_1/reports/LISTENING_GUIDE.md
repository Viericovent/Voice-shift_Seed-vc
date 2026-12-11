# PANDUAN LISTENING TEST A/B V2.1.1

**Tanggal:** 3 Desember 2026
**Tujuan:** menilai kandidat adaptive gain dan F0 contour secara perseptual, bukan hanya dari metrik objektif.
**Status:** panduan siap dipakai. Hasil listening belum ada.

## 1. File yang dibandingkan

Semua file sudah dinormalisasi ke RMS -24 dBFS dan peak di bawah -0.1 dBFS. Jangan mengubah volume pemutar di tengah sesi.

| Pair | Fokus | File A | File B |
|---|---|---|---|
| P01 | B2 source vs adaptive block | `audio/block_stft/17-09-2026_08.00__b2_source.wav` | `audio/block_stft/17-09-2026_08.00__b2_adaptive_block.wav` |
| P02 | B2 static block vs adaptive block | `audio/block_stft/17-09-2026_08.00__b2_static_block.wav` | `audio/block_stft/17-09-2026_08.00__b2_adaptive_block.wav` |
| P03 | C source vs rank speech 25 ms | `audio/filterbank/17-09-2026_08.00__c_source.wav` | `audio/filterbank/17-09-2026_08.00__c_adaptive_speech_rank_25.wav` |
| P04 | C static filter bank vs rank speech 25 ms | `audio/filterbank/17-09-2026_08.00__c_static_filterbank.wav` | `audio/filterbank/17-09-2026_08.00__c_adaptive_speech_rank_25.wav` |
| P05 | B2 vs C, head to head | `audio/block_stft/17-09-2026_08.00__b2_adaptive_block.wav` | `audio/filterbank/17-09-2026_08.00__c_adaptive_speech_rank_25.wav` |
| P06 | F global vs contour, 08.00 | `audio/f0/17-09-2026_08.00__f_global_shift.wav` | `audio/f0/17-09-2026_08.00__f_contour_mapping.wav` |
| P07 | F global vs contour, 08.03 | `audio/f0/17-09-2026_08.03__f_global_shift.wav` | `audio/f0/17-09-2026_08.03__f_contour_mapping.wav` |
| P08 | F global vs contour, 07.48(2) | `audio/f0/17-09-2026_07.48(2)__f_global_shift.wav` | `audio/f0/17-09-2026_07.48(2)__f_contour_mapping.wav` |
| P09 | B2 source vs C source, kontrol | `audio/block_stft/17-09-2026_08.00__b2_source.wav` | `audio/filterbank/17-09-2026_08.00__c_source.wav` |

Pair P09 adalah kontrol. Kedua file berasal dari sumber yang sama dan dinormalisasi dengan cara yang sama. Jika terdengar berbeda, catat sebagai kemungkinan perbedaan pemrosesan atau bug.

## 2. Persiapan

1. Gunakan headphone yang cukup netral. Hindari speaker laptop.
2. Dengarkan di ruangan tenang.
3. Set volume pada tingkat nyaman dan tidak berubah selama sesi.
4. Tutup aplikasi lain yang menghasilkan suara.
5. Untuk setiap pair, dengarkan A lalu B, lalu ulangi B lalu A. Jangan melihat nama file saat menilai.
6. Beri jeda 5 sampai 10 detik antar stimulus untuk mengurangi kelelahan pendengaran.

## 3. Skala penilaian

Gunakan skala 1 sampai 7 untuk setiap kriteria.

| Nilai | Arti umum |
|---|---|
| 1 | Sangat buruk, jelas tidak wajar atau tidak dapat dipahami |
| 2 | Buruk, banyak masalah |
| 3 | Kurang, masalah masih jelas |
| 4 | Cukup, ada masalah tetapi masih dapat diterima |
| 5 | Baik, masalah kecil |
| 6 | Sangat baik, hampir tidak ada masalah |
| 7 | Sangat baik, tidak ada masalah yang terdengar |

Kriteria:

1. **Naturalness:** apakah suara terdengar seperti manusia nyata, bukan hasil proses.
2. **Intelligibility:** apakah kata dan konsonan jelas dan mudah dipahami.
3. **Timbre similarity:** seberapa dekat karakter timbre ke Furina, bukan sekadar pitch.
4. **Pitch character:** apakah register dan gerak pitch terasa wajar untuk karakter target.
5. **Resonance character:** apakah resonansi dada, hidung, dan kepala terasa wajar, tidak terlalu tipis atau terlalu berat.
6. **Prosody:** apakah intonasi, stres, dan ritme terasa alami.
7. **Noise dan artefak:** tidak adanya ringing, roughness, metallic, warble, klik, atau modulasi aneh. Nilai 7 berarti tidak terdengar artefak.

Untuk kriteria 7, nilai tinggi berarti artefak sedikit. Untuk kriteria lain, nilai tinggi berarti kualitas baik.

## 4. Preferensi

Setelah menilai kedua file, pilih:

- `A` jika A lebih disukai.
- `B` jika B lebih disukai.
- `S` jika seri atau tidak ada perbedaan yang berarti.

Tulis alasan singkat di kolom `notes`, misalnya "B lebih jelas, tetapi ada ringing di 4 kHz" atau "A terdengar lebih natural, B terlalu tipis".

## 5. Cara mengisi

Buka `listening_sheet.csv` di Excel atau editor teks. Satu baris untuk satu pair. Isi kolom:

- `order`: urutan yang dipakai saat menilai, `AB` atau `BA`.
- `naturalness_a`, `naturalness_b`, dan seterusnya: nilai 1 sampai 7.
- `preference`: `A`, `B`, atau `S`.
- `notes`: catatan bebas.

Jika ingin menilai urutan AB dan BA secara terpisah, duplikasi baris pair tersebut dan isi `order` yang berbeda.

## 6. Hal yang perlu diperhatikan

1. Fokus pada perbedaan, bukan pada kenyaringan. Semua file sudah disamakan RMS.
2. Jangan menilai berdasarkan satu kata saja. Dengarkan minimal 10 sampai 15 detik per stimulus.
3. Untuk P06 sampai P08, perhatikan apakah contour mapping menimbulkan pitch yang melompat atau tidak stabil, terutama pada file 07.48(2).
4. Untuk P01 sampai P05, perhatikan apakah adaptive gain menimbulkan pumping, ringing, atau perubahan timbre yang berlebihan.
5. Jika telinga mulai lelah, berhenti. Kelelahan menurunkan reliabilitas.
6. Hasil listening tidak boleh diubah menjadi klaim persentase kemiripan tanpa protokol buta dan beberapa pendengar.

## 7. Setelah listening

Simpan `listening_sheet.csv` yang sudah diisi. Hasil akan dipakai untuk:

1. Memilih kandidat integrasi L3.
2. Menentukan apakah B2 atau C yang lebih layak.
3. Menentukan apakah F contour perlu diiterasi atau dihentikan.
4. Menulis bagian evaluasi perseptual di laporan L6.
