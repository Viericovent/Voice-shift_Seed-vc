# L2 EKSPERIMEN DSP TERISOLASI V2.1.1

**Tanggal:** 3 Desember 2026
**Lingkup:** eksperimen B, C, dan F (prioritas pengguna)
**Sumber utama:** `17-09-2026 08.00` (26.645 s)
**Sumber tambahan:** `17-09-2026 08.03` (21.781 s), `17-09-2026 07.48(2)` (4.139 s)
**Target:** Furina, 11 file, 169.5 s
**Status gate L2:** PASS WITH LIMITATIONS untuk B, B2, C, D, E, dan G; FAIL untuk F. Semua eksperimen B sampai G sudah dijalankan. Gate siap diajukan.

## 1. Ringkasan eksekusi

| Eksperimen | Varian resmi | Hasil terbaik | Status | Keputusan |
|---|---|---:|---|---|
| B: STFT adaptive gain | 4 | LTAS 1.249 dB, Wasserstein 4.577 dB | PASS WITH LIMITATIONS | Iterasi ke B2 |
| B2: ablasi penerapan gain | 5 | LTAS 0.553 dB, Wasserstein 3.464 dB | PASS WITH LIMITATIONS | Kandidat integrasi |
| C: filter bank dan Hilbert | 8 | LTAS 0.653 dB, Wasserstein 3.081 dB | PASS WITH LIMITATIONS | Kandidat pembanding |
| F: F0 contour mapping | 9 audio, 3 sumber | Tidak ada perbaikan konsisten | FAIL | Tidak diintegrasikan |
| D: envelope mapping | 3 | LTAS 4.534 dB, Wasserstein 5.725 dB (LPC) | PASS WITH LIMITATIONS | Tidak dipakai untuk sintesis |
| E: frequency warping | 3 | Deviasi F0 0.02 st, LTAS 10.978 dB (beta 1.10) | PASS WITH LIMITATIONS | Tetap kontrol preset |
| G: smoothing | 8 | LTAS 0.553/3.464 dB (250 ms), 0.606/3.172 dB (50 ms) | PASS WITH LIMITATIONS | 250 ms default |

Angka LTAS MAE dan Wasserstein di tabel adalah jarak ke target Furina pada domain energi pita relatif 800 sampai 2000 Hz. Semakin kecil semakin baik.

## 2. Setup umum

### 2.1 Data dan mask

1. Audio dibaca dari cache 48 kHz mono di `data/derived/referensi_analysis/`.
2. Segmen speech diambil dari `experiments/v2_1_1/metadata/segments.csv`.
3. Semua metrik pita hanya dihitung pada frame speech. Silence digital tidak ikut dihitung.
4. Durasi keluaran sama dengan durasi masukan pada semua varian.

### 2.2 STFT dan pita

| Parameter | Nilai |
|---|---|
| Sample rate | 48000 Hz |
| n_fft | 2048 |
| hop_length | 512 |
| Panjang frame | 42.7 ms |
| Hop | 10.7 ms |
| Pita | 80-300, 300-800, 800-2000, 2000-4000, 4000-8000 Hz |
| Energi pita | mean power per bin di dalam pita, lalu 10 log10 |
| Referensi LTAS | pita 800-2000 Hz |

### 2.3 Normalisasi kenyaringan

Semua varian dinormalisasi ke RMS -24 dBFS dengan batas peak -0.1 dBFS memakai `normalize_loudness`. Tujuannya agar perbandingan tidak didominasi perbedaan loudness. Peak dan clipping tetap dicatat.

### 2.4 Metrik

1. **LTAS MAE**: rata-rata selisih absolut median energi pita relatif terhadap target. Mengukur kedekatan bentuk spektrum median.
2. **Wasserstein**: rata-rata jarak Wasserstein per pita antara distribusi frame sumber dan target. Mengukur kedekatan distribusi, bukan hanya median.
3. **Spectral flux**: rata-rata perubahan log-magnitudo antar frame. Kenaikan besar dapat menandakan modulasi atau artefak.
4. **Octave jump**: perubahan F0 lebih dari 0.5 log2, setara 6 semitone, antar frame voiced.
5. **F0 range**: persentil 90 dikurangi persentil 10 dalam semitone.
6. **Safety**: peak, RMS, clipping ratio, NaN atau Inf, dan durasi.

### 2.5 Environment

| Komponen | Versi |
|---|---|
| Python | 3.11.6 |
| NumPy | 2.2.6 |
| SciPy | 1.17.1 |
| librosa | 0.11.0 |
| soundfile | 0.14.0 |
| Matplotlib | 3.11.2 |
| pytest | 9.2.0 |

pyworld sudah dihapus dari venv. Tidak ada dependency baru untuk eksperimen ini.

### 2.6 Catatan metodologis penting

Eksperimen B dan C versi pertama memberi peringkat kuantil pada seluruh frame, termasuk silence. Akibatnya frame speech selalu berada di persentil atas distribusi sumber, sehingga gain yang dipetakan terlalu tinggi. Gejalanya terlihat pada saturasi clamp yang besar di B.

Setelah gejala itu ditemukan, dibuat varian koreksi dengan peringkat hanya pada frame speech (`rank_scope="speech"`). Varian koreksi ini menjadi dasar keputusan. Angka versi lama tetap dilaporkan agar jejak eksperimen tidak hilang, tetapi tidak dipakai sebagai kesimpulan akhir.

## 3. Eksperimen B: STFT adaptive gain

### 3.1 Hipotesis

Gain yang berubah menurut waktu dan frekuensi dapat menurunkan jarak bentuk spektrum ke target dibanding EQ statis, tanpa menambah artefak yang berarti.

### 3.2 Metode

1. Hitung energi 5 pita per frame STFT.
2. Hitung gain statis dari selisih median distribusi sumber dan target.
3. Petakan kuantil distribusi sumber ke distribusi target per pita.
4. Batasi gain pada rentang static plus minus 12 dB.
5. Haluskan gain dengan moving average 250 ms.
6. Terapkan gain pada STFT, fase dipertahankan, lalu iSTFT.

Parameter lengkap ada di `experiments/v2_1_1/configs/exp_b_adaptive_gain.json`.

### 3.3 Output

| Jenis | Path |
|---|---|
| Audio | `experiments/v2_1_1/audio/adaptive_gain/` |
| Metrik | `experiments/v2_1_1/audio/adaptive_gain/metrics.json` |
| Konfigurasi | `experiments/v2_1_1/configs/exp_b_adaptive_gain.json` |
| Gambar | `exp_b_band_energy.png`, `exp_b_gain_over_time.png`, `exp_b_metrics.png` |

### 3.4 Hasil objektif

| Varian | LTAS MAE (dB) | Wasserstein (dB) | Flux | Peak (dBFS) |
|---|---:|---:|---:|---:|
| Sumber | 11.018 | 11.716 | 0.6551 | -7.17 |
| EQ statis | 1.878 | 4.428 | 0.6573 | -0.23 |
| Adaptive, rank semua frame | 1.249 | 4.577 | 0.6559 | -1.44 |
| Adaptive, rank speech | 1.830 | 4.151 | 0.6557 | -0.70 |

Tidak ada clipping, NaN, atau Inf. Durasi 26.645 s pada semua varian.

### 3.5 Temuan

1. Varian rank semua frame menurunkan LTAS MAE dari 1.878 menjadi 1.249 dB, turun 33.5 persen. Namun Wasserstein naik dari 4.428 menjadi 4.577 dB. Artinya median lebih dekat, distribusi tidak.
2. Varian rank speech menurunkan LTAS MAE menjadi 1.830 dB dan Wasserstein menjadi 4.151 dB. Keduanya lebih baik dari EQ statis, tetapi perbaikan median hanya 0.048 dB atau 2.6 persen.
3. Gain statis pita 80-300 Hz adalah -26.15 dB. Sumber memiliki energi relatif 27.05 dB di pita itu, sedangkan Furina -3.11 dB. Selisihnya 30.16 dB. Nilai ini sangat agresif dan berisiko menghilangkan resonansi dada.
4. Saturasi clamp pada varian rank semua frame sangat tinggi:
   - Pita 80-300 Hz: 51.2 persen frame speech berada di batas atas clamp, yaitu -14.15 dB.
   - Pita 300-800 Hz: 23.3 persen berada di batas atas.
   - Pita 4000-8000 Hz: 6.9 persen berada di batas atas.
5. Setelah rank dibatasi ke frame speech, saturasi pita 80-300 Hz turun menjadi 1.3 persen dan pita lain mendekati nol. Ini menunjukkan masalah utama ada pada konvensi peringkat, bukan pada ide adaptive gain.
6. Flux hampir tidak berubah pada semua varian B, sekitar 0.655 sampai 0.657. Tidak ada indikasi modulasi kasar dari metrik ini.

### 3.6 Artefak dan masalah

1. Interpolasi gain antar pusat pita terlalu halus. Perbedaan gain antar pita menyebar ke seluruh spektrum, sehingga kontras pita tidak tercapai.
2. Clamp 12 dB di sekitar gain statis mewarisi nilai statis yang ekstrem. Jika gain statis -26 dB, clamp masih mengizinkan -38 dB.
3. Mask speech berasal dari segmentasi energi, bukan label fonem. Batas segmen dapat bergeser pada konsonan lemah.
4. Belum ada listening test.

### 3.7 Evaluasi perseptual

Belum dilakukan. Tidak ada klaim naturalness atau intelligibility dari eksperimen ini.

### 3.8 Perbandingan baseline

Baseline yang dipakai adalah EQ statis pada segmen dan normalisasi yang sama. Pada metrik median, adaptive rank semua frame lebih baik 0.629 dB. Pada metrik distribusi, EQ statis lebih baik 0.149 dB. Pada varian rank speech, adaptive lebih baik pada kedua metrik, tetapi selisihnya kecil.

### 3.9 Hasil dan keputusan

**Hasil:** PASS WITH LIMITATIONS.

**Keputusan:** ITERATE. Jangan integrasikan versi interpolasi. Lanjutkan ke eksperimen B2 dengan penerapan blok per pita dan rank speech.

**Alasan:** Mekanisme adaptive gain bekerja, tetapi implementasi interpolasi dan konvensi peringkat belum optimal. Perbaikan yang paling jelas adalah mengubah cara gain diterapkan, bukan menambah kompleksitas estimator.

## 4. Eksperimen B2: ablasi metode penerapan gain

### 4.1 Hipotesis

Penerapan gain konstan per pita dengan batas frekuensi tetap lebih efektif daripada interpolasi antar pusat pita, karena kontras antar pita tidak diredam oleh interpolasi.

### 4.2 Metode

1. Estimator dan gain sama dengan B varian rank speech.
2. Dua metode penerapan dibandingkan:
   - Interpolasi: gain diinterpolasi linear antar pusat pita, seperti B.
   - Blok: setiap bin STFT memakai gain pita tempat bin itu berada, tanpa interpolasi.
3. Gain statis juga diuji pada kedua metode untuk memisahkan efek penerapan dari efek adaptasi.

Parameter ada di `experiments/v2_1_1/configs/exp_b_block_stft.json`.

### 4.3 Output

| Jenis | Path |
|---|---|
| Audio | `experiments/v2_1_1/audio/block_stft/` |
| Metrik | `experiments/v2_1_1/audio/block_stft/metrics.json` |
| Konfigurasi | `experiments/v2_1_1/configs/exp_b_block_stft.json` |
| Gambar | `exp_b2_band_energy.png`, `exp_b2_metrics.png` |

### 4.4 Hasil objektif

| Varian | LTAS MAE (dB) | Wasserstein (dB) | Flux | Peak (dBFS) |
|---|---:|---:|---:|---:|
| Sumber | 11.018 | 11.716 | 0.6551 | -7.17 |
| Statis interpolasi | 1.878 | 4.428 | 0.6573 | -0.23 |
| Statis blok | 1.346 | 4.080 | 0.6571 | -0.10 |
| Adaptive interpolasi | 1.830 | 4.151 | 0.6557 | -0.70 |
| Adaptive blok | 0.553 | 3.464 | 0.6554 | -0.91 |

Tidak ada clipping, NaN, atau Inf. Durasi 26.645 s.

### 4.5 Temuan

1. Metode blok saja, tanpa adaptasi, sudah menurunkan LTAS MAE dari 1.878 menjadi 1.346 dB dan Wasserstein dari 4.428 menjadi 4.080 dB. Artinya sebagian besar perbaikan B berasal dari metode penerapan, bukan dari adaptasi gain.
2. Adaptive blok menurunkan LTAS MAE menjadi 0.553 dB, turun 69.8 persen dibanding adaptive interpolasi dan 58.9 persen dibanding statis blok.
3. Wasserstein adaptive blok 3.464 dB, turun 16.5 persen dibanding adaptive interpolasi dan 15.1 persen dibanding statis blok.
4. Flux adaptive blok 0.6554, hampir sama dengan sumber 0.6551. Tidak ada kenaikan flux yang berarti.
5. Peak -0.91 dBFS, tanpa clipping. Ini lebih aman daripada statis blok yang mencapai -0.10 dBFS.
6. Kurva energi pita menunjukkan adaptive blok paling dekat dengan target pada pita 80-300, 300-800, 2000-4000, dan 4000-8000 Hz.

### 4.6 Artefak dan masalah

1. Batas pita keras dapat menimbulkan ringing di sekitar 300, 800, 2000, dan 4000 Hz. Metrik flux tidak cukup untuk mendeteksi ringing pada domain waktu.
2. Belum diuji pada sumber lain.
3. Belum ada listening test.
4. Target profile masih berasal dari dataset Furina, bukan parameter preset yang dapat diedit pengguna.

### 4.7 Evaluasi perseptual

Belum dilakukan. Kandidat ini memerlukan listening test sebelum integrasi.

### 4.8 Perbandingan baseline

Dibanding EQ statis interpolasi, adaptive blok menurunkan LTAS MAE 70.5 persen dan Wasserstein 21.8 persen. Dibanding adaptive interpolasi, adaptive blok menurunkan LTAS MAE 69.8 persen dan Wasserstein 16.5 persen. Ini perbaikan objektif terbesar pada seluruh eksperimen B.

### 4.9 Hasil dan keputusan

**Hasil:** PASS WITH LIMITATIONS. Objektif kuat, perseptual belum diuji.

**Keputusan:** KANDIDAT INTEGRASI untuk L3, dengan syarat listening test dan pengujian batas pita keras.

**Alasan:** Metode ini paling sederhana, memakai STFT yang sudah ada, tidak menambah dependency, tidak menambah error rekonstruksi filter bank, dan memberikan perbaikan median serta distribusi terbaik di keluarga B.

## 5. Eksperimen C: filter bank dan Hilbert envelope

### 5.1 Hipotesis

Envelope Hilbert per pita memberikan gain yang lebih halus dan lebih stabil daripada energi STFT, sehingga distribusi energi lebih dekat ke target tanpa mengorbankan kejelasan ucapan.

### 5.2 Metode

1. Lima filter Butterworth orde 4, `sosfiltfilt`, pita 80 sampai 8000 Hz.
2. Envelope `abs(hilbert(x))` per pita.
3. Downsample ke control rate 200 Hz dengan rata-rata blok.
4. Pemetaan kuantil per pita, clamp plus minus 12 dB.
5. Smoothing 0, 25, dan 100 ms.
6. Rekonstruksi dengan menjumlahkan sinyal tiap pita setelah dikali gain.
7. Varian rank speech ditambahkan setelah masalah rank ditemukan.

Parameter ada di `experiments/v2_1_1/configs/exp_c_filterbank_hilbert.json`.

### 5.3 Output

| Jenis | Path |
|---|---|
| Audio | `experiments/v2_1_1/audio/filterbank/` |
| Metrik | `experiments/v2_1_1/audio/filterbank/metrics.json` |
| Pemeriksaan lintas sumber | `experiments/v2_1_1/audio/filterbank/multisource_check.json` |
| Konfigurasi | `experiments/v2_1_1/configs/exp_c_filterbank_hilbert.json` |
| Gambar | `exp_c_band_energy.png`, `exp_c_gain_over_time.png`, `exp_c_metrics.png` |

### 5.4 Hasil objektif

| Varian | LTAS MAE (dB) | Wasserstein (dB) | Flux | Peak (dBFS) |
|---|---:|---:|---:|---:|
| Sumber | 11.018 | 11.716 | 0.6551 | -7.17 |
| Static filter bank | 0.660 | 4.049 | 0.6479 | -0.61 |
| Adaptive mentah | 0.603 | 4.595 | 0.6487 | -3.07 |
| Adaptive 25 ms | 0.615 | 4.508 | 0.6463 | -3.27 |
| Adaptive 100 ms | 0.689 | 4.409 | 0.6566 | -1.88 |
| Rank speech 0 ms | 0.750 | 3.087 | 0.6732 | -1.98 |
| Rank speech 25 ms | 0.653 | 3.081 | 0.6742 | -2.31 |
| Rank speech 100 ms | 0.757 | 3.249 | 0.6620 | -1.73 |

Error rekonstruksi filter bank: -28.47 dB relatif terhadap RMS sumber. Tidak ada clipping, NaN, atau Inf. Durasi 26.645 s.

### 5.5 Pemeriksaan lintas sumber

| Sumber | Static filter bank (LTAS/Wass) | Rank speech 25 ms (LTAS/Wass) |
|---|---:|---:|
| 08.00 | 0.660 / 4.049 | 0.653 / 3.081 |
| 08.03 | 0.704 / 4.444 | 0.868 / 3.222 |
| 07.48(2) | 2.031 / 6.118 | 1.255 / 5.361 |

Pola yang terlihat: distribusi membaik pada ketiga sumber. Median membaik pada 08.00 dan 07.48(2), tetapi sedikit memburuk pada 08.03, dari 0.704 menjadi 0.868 dB.

### 5.6 Temuan

1. Varian rank semua frame menurunkan LTAS MAE, tetapi menaikkan Wasserstein. Pola ini sama dengan B dan berasal dari masalah rank yang sama.
2. Varian rank speech 25 ms memberikan hasil terbaik: LTAS 0.653 dB dan Wasserstein 3.081 dB. Ini adalah Wasserstein terbaik di seluruh eksperimen yang dijalankan.
3. Smoothing 25 ms adalah titik seimbang. Tanpa smoothing, LTAS 0.750 dan Wasserstein 3.087. Dengan 100 ms, LTAS 0.757 dan Wasserstein 3.249.
4. Varian rank speech menaikkan flux dari 0.655 menjadi 0.674, sekitar 2.9 persen. Artinya gain lebih dinamis dan berpotensi menambah roughness. Smoothing 100 ms menurunkan flux menjadi 0.662, tetapi mengorbankan sedikit kecocokan distribusi.
5. Static filter bank sudah sangat kuat: 0.660 dan 4.049. Ini lebih baik dari EQ statis B pada kedua metrik. Perbedaan ini konsisten dengan hipotesis bahwa estimator envelope memengaruhi hasil, tetapi belum dipisahkan secara eksperimen.
6. Error rekonstruksi -28.47 dB berarti filter bank tidak transparan. Sebagian error berasal dari ripple penjumlahan filter, bukan dari gain. Ini risiko tambahan jika filter bank dipakai sebagai jalur sintesis.
7. Saturasi clamp pada rank speech 25 ms kecil: 1.5 persen di pita 80-300, 4.7 persen di pita 800-2000, dan di bawah 4 persen di pita lain. Tidak ada saturasi di batas atas.

### 5.7 Artefak dan masalah

1. Error rekonstruksi filter bank -28.47 dB. Belum diuji apakah terdengar pada segmen tenang.
2. Flux naik pada varian rank speech. Belum ada listening test untuk menilai roughness.
3. Filter bank 5 pita dengan `sosfiltfilt` dan Hilbert lebih mahal secara komputasi daripada STFT.
4. Pemeriksaan lintas sumber hanya pada 3 sumber, bukan seluruh 26 file sumber.
5. Target profile masih dari dataset Furina.

### 5.8 Evaluasi perseptual

Belum dilakukan. Kandidat ini memerlukan listening test, terutama untuk menilai error rekonstruksi dan kenaikan flux.

### 5.9 Perbandingan baseline

Dibanding static filter bank, rank speech 25 ms menurunkan LTAS MAE 0.007 dB, sangat kecil, tetapi menurunkan Wasserstein 0.968 dB atau 23.9 persen. Dibanding B2 adaptive blok, C lebih baik pada Wasserstein 0.383 dB, tetapi lebih buruk pada LTAS 0.100 dB dan lebih tinggi flux 0.0188.

### 5.10 Hasil dan keputusan

**Hasil:** PASS WITH LIMITATIONS.

**Keputusan:** KANDIDAT PEMBANDING untuk L3. Jangan jadikan satu-satunya jalur integrasi karena error rekonstruksi dan biaya komputasi.

**Alasan:** C memberikan kecocokan distribusi terbaik dan pola yang cukup konsisten di tiga sumber. Namun keunggulannya atas B2 kecil, sedangkan risiko artefak dan kompleksitasnya lebih tinggi.

### 5.11 Catatan desain: gain Hilbert melalui STFT blok

Sebagai diagnostik tambahan, gain dari envelope Hilbert diterapkan melalui STFT blok, bukan melalui filter bank. Hasilnya LTAS 0.981 dB dan Wasserstein 3.066 dB, dengan flux 0.6646 dan tanpa error rekonstruksi filter bank. Angka ini tidak disimpan sebagai varian resmi karena bukan bagian dari skrip C, tetapi menunjukkan jalur desain yang layak untuk L3: estimator Hilbert dengan sintesis STFT blok.

## 6. Eksperimen F: F0 contour mapping

### 6.1 Hipotesis

Pemetaan kontur F0 mempertahankan variasi intonasi dan menurunkan octave jump dibanding global pitch shift, sambil mencapai register target.

### 6.2 Metode

1. F0 YIN pada 16 kHz.
2. Median filter 5 frame pada log-F0 voiced.
3. Pemetaan median dan IQR log-F0 dengan `scale_strength=0.5`.
4. Batas F0 80 sampai 500 Hz.
5. Batas rasio 0.35 sampai 2.83, setara plus minus 18 semitone.
6. Frame unvoiced tidak digeser.
7. Pitch shift per chunk 0.20 s, hop 0.10 s, Hann overlap-add.
8. Shift per chunk adalah median dari plus minus 5 frame.

Parameter per sumber ada di `experiments/v2_1_1/configs/exp_f_f0_contour_*.json`.

### 6.3 Output

| Jenis | Path |
|---|---|
| Audio | `experiments/v2_1_1/audio/f0/` |
| Metrik | `experiments/v2_1_1/audio/f0/metrics.json` |
| Konfigurasi | `experiments/v2_1_1/configs/exp_f_f0_contour_*.json` |
| Gambar | `exp_f_contour_17-09-2026_08.00.png`, `08.03`, `07.48(2)` |

### 6.4 Hasil objektif

Target F0 Furina: median 319.63 Hz, P10 233.09 Hz, P90 440.54 Hz.

| Sumber | Varian | F0 median (Hz) | P10 | P90 | Range (st) | Voiced | Octave jump | Flux | Peak (dBFS) | Korelasi kontur |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 08.00 | Sumber | 163.99 | 122.99 | 218.38 | 9.94 | 0.6988 | 80 | 0.6551 | -7.17 | - |
| 08.00 | Global | 316.03 | 228.92 | 415.30 | 10.31 | 0.6942 | 121 | 0.7137 | -4.01 | 0.5681 |
| 08.00 | Contour | 313.43 | 218.95 | 433.76 | 11.84 | 0.6924 | 109 | 0.7189 | -4.65 | 0.6063 |
| 08.03 | Sumber | 146.85 | 114.13 | 200.27 | 9.74 | 0.6123 | 67 | 0.6421 | -6.46 | - |
| 08.03 | Global | 317.47 | 231.85 | 435.08 | 10.90 | 0.6188 | 83 | 0.7035 | -5.52 | 0.6398 |
| 08.03 | Contour | 316.99 | 229.27 | 430.42 | 10.90 | 0.6174 | 107 | 0.6797 | -3.99 | 0.5770 |
| 07.48(2) | Sumber | 112.52 | 93.00 | 145.91 | 7.80 | 0.4926 | 14 | 0.6331 | -5.62 | - |
| 07.48(2) | Global | 306.24 | 131.15 | 403.11 | 19.44 | 0.4902 | 25 | 0.6959 | -3.74 | -0.0366 |
| 07.48(2) | Contour | 300.50 | 90.96 | 401.24 | 25.69 | 0.5147 | 32 | 0.6798 | -2.68 | -0.0877 |

Tidak ada clipping, NaN, atau Inf. Durasi sama dengan sumber.

### 6.5 Distribusi shift

| Sumber | P1 | P10 | P50 | P90 | P99 | Min | Max | Di clamp +18 st |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 08.00 | 8.90 | 10.77 | 11.55 | 12.29 | 12.61 | 0.00 | 12.67 | 0.0 persen |
| 08.03 | 13.04 | 13.36 | 13.47 | 13.55 | 13.60 | 7.34 | 13.73 | 0.0 persen |
| 07.48(2) | 3.16 | 15.98 | 18.01 | 18.01 | 18.01 | 3.16 | 18.01 | 50.2 persen |

### 6.6 Temuan

1. Median F0 contour mapping sedikit lebih jauh dari target daripada global shift pada ketiga sumber: 313.43 vs 316.03 Hz, 316.99 vs 317.47 Hz, dan 300.50 vs 306.24 Hz. Selisihnya kecil, tetapi arahnya konsisten.
2. Korelasi kontur hanya membaik pada 08.00, dari 0.5681 menjadi 0.6063. Pada 08.03 turun dari 0.6398 menjadi 0.5770. Pada 07.48(2) kedua nilai mendekati nol dan negatif.
3. Total octave jump: sumber 161, global 229, contour 248. Contour lebih buruk 8.3 persen dibanding global. Contour hanya lebih baik pada 08.00, yaitu 109 vs 121.
4. Pada 08.03, distribusi shift hampir konstan: P10 13.36, P50 13.47, P90 13.55. Pemetaan kontur degenerasi menjadi global shift. Tidak ada nilai tambah.
5. Pada 07.48(2), 50.2 persen frame voiced berada di batas rasio +18.01 st. Sumber 112.52 Hz membutuhkan sekitar 19.4 st untuk mencapai target 319.63 Hz, melebihi batas 18 st. Pemetaan tidak dapat mencapai target, dan sisa frame membentuk distribusi shift bimodal dengan P1 3.16 st.
6. P10 output 07.48(2) turun ke 90.96 Hz dan range naik ke 25.69 st. Sebagian fenomena ini adalah octave error YIN pada sinyal hasil shift, bukan hanya perilaku pemetaan. Namun saturasi clamp 18 st adalah fakta dan tetap menjadi masalah.
7. Spectral flux naik dari 0.655 ke 0.714 atau 0.719 pada 08.00, dari 0.642 ke 0.704 atau 0.680 pada 08.03, dan dari 0.633 ke 0.696 atau 0.680 pada 07.48(2). Chunk pitch shift menambah perubahan spektrum antar frame.
8. Peak semua varian di bawah -2.6 dBFS. Tidak ada clipping.

### 6.7 Artefak dan masalah

1. Octave error YIN belum dikoreksi sebelum pemetaan.
2. Batas rasio 18 st terlalu kecil untuk sumber ber-F0 rendah.
3. Chunk 0.20 s dengan hop 0.10 s dan median plus minus 5 frame menghasilkan perubahan shift yang tidak selalu halus.
4. Tidak ada model voiced dan unvoiced yang eksplisit. Frame unvoiced hanya dilewati.
5. Belum ada crossfade panjang di batas chunk.
6. Belum ada listening test.

### 6.8 Evaluasi perseptual

Belum dilakukan. Namun metrik objektif sudah menunjukkan risiko artefak, sehingga listening test tidak akan mengubah keputusan untuk tidak mengintegrasikan versi ini.

### 6.9 Perbandingan baseline

Dibanding global shift, contour mapping tidak konsisten lebih baik. Pada 08.00, contour menurunkan octave jump 12 dan menaikkan korelasi 0.038. Pada 08.03 dan 07.48(2), contour menaikkan octave jump dan menurunkan korelasi. Secara total, contour lebih buruk.

### 6.10 Hasil dan keputusan

**Hasil:** FAIL.

**Keputusan:** TIDAK DIINTEGRASIKAN pada V2.1.1. Iterasi hanya jika ada kebutuhan riset khusus.

**Alasan:** Hipotesis tidak terpenuhi. Pemetaan kontur menambah artefak dan tidak mencapai target pada sumber ber-F0 rendah. Global shift yang sudah ada tetap menjadi baseline yang lebih aman.

## 7. Perbandingan lintas eksperimen

### 7.1 Ringkasan kandidat

| Kandidat | LTAS MAE (dB) | Wasserstein (dB) | Flux | Error rekonstruksi | Kompleksitas | Catatan |
|---|---:|---:|---:|---|---|---|
| B adaptive rank semua | 1.249 | 4.577 | 0.6559 | Tidak ada | Rendah | Median baik, distribusi buruk, clamp saturasi |
| B adaptive rank speech | 1.830 | 4.151 | 0.6557 | Tidak ada | Rendah | Seimbang, perbaikan kecil |
| B2 adaptive blok | 0.553 | 3.464 | 0.6554 | Tidak ada | Rendah | Kandidat utama |
| C static filter bank | 0.660 | 4.049 | 0.6479 | -28.47 dB | Sedang | Baseline kuat |
| C rank speech 25 ms | 0.653 | 3.081 | 0.6742 | -28.47 dB | Sedang | Distribusi terbaik, flux naik |
| C gain + STFT blok | 0.981 | 3.066 | 0.6646 | Tidak ada | Sedang | Diagnostik, seimbang |
| F contour | Tidak berlaku | Tidak berlaku | 0.680 sampai 0.719 | Tidak ada | Tinggi | FAIL |

### 7.2 Interpretasi

1. Metode penerapan gain lebih menentukan daripada estimator gain. B2 menunjukkan bahwa blok per pita menurunkan LTAS MAE dari 1.878 ke 1.346 dB bahkan tanpa adaptasi.
2. Tidak ada metode yang unggul pada semua metrik. B2 unggul pada median dan flux. C rank speech 25 ms unggul pada distribusi. Pilihan akhir bergantung pada tujuan perseptual dan hasil listening.
3. Perbaikan C atas B2 kecil: Wasserstein 0.383 dB lebih baik, tetapi LTAS 0.100 dB lebih buruk dan flux 0.0188 lebih tinggi. Untuk risiko yang lebih rendah, B2 lebih menarik.
4. Dataset target memiliki 169.5 s dari 11 file. Distribusinya lebar. Mencocokkan median belum tentu mencocokkan distribusi. Ini keterbatasan data, bukan hanya metode.
5. Semua hasil B dan C berasal dari satu sumber utama. Pemeriksaan C pada tiga sumber menunjukkan pola distribusi yang konsisten, tetapi belum cukup untuk klaim generalisasi.
6. Belum ada listening test. Metrik objektif tidak dapat memutuskan naturalness, intelligibility, atau timbre similarity.

## 8. Status gate L2

| Item | Status |
|---|---|
| B | PASS WITH LIMITATIONS |
| B2 | PASS WITH LIMITATIONS, kandidat integrasi |
| C | PASS WITH LIMITATIONS, kandidat pembanding |
| F | FAIL |
| D | PASS WITH LIMITATIONS, tidak dipakai untuk sintesis |
| E | PASS WITH LIMITATIONS, tetap kontrol preset |
| G | PASS WITH LIMITATIONS, 250 ms default |
| Listening test | BELUM |

**Status keseluruhan:** PASS WITH LIMITATIONS. Semua eksperimen B sampai G sudah dijalankan. Gate L2 siap diajukan dengan catatan belum ada listening test.

Alasan:

1. Eksperimen B, C, dan F dijalankan dengan audio, konfigurasi, metrik, dan gambar yang tersimpan.
2. B2 memberikan kandidat integrasi dengan bukti objektif terbaik dan risiko rendah.
3. C memberikan pembanding yang kuat, tetapi belum cukup untuk menggantikan B2.
4. F gagal dan tidak dipaksakan.
5. D, E, dan G sudah dijalankan. Hasil lengkap ada di `experiments/v2_1_1/reports/L2_D_E_G.md`.
6. Belum ada A/B listening, sehingga klaim perseptual belum bisa dibuat.

## 9. Rekomendasi untuk L3

Jika gate L2 disetujui, desain integrasi yang diusulkan:

1. **Kandidat utama:** B2 adaptive blok.
   - Modul baru opsional setelah pitch shift dan sebelum EQ statis.
   - Estimasi energi 5 pita dari STFT yang sudah ada.
   - Mask speech otomatis dari segmentasi energi, bukan CSV dataset.
   - Pemetaan kuantil rank speech, clamp plus minus 12 dB.
   - Smoothing 250 ms default, 50 ms sebagai pembanding listening.
   - Gain dikembalikan ke nol di luar speech setelah smoothing.
   - Penerapan blok per pita, tanpa Gaussian frekuensi lebar.
   - Kontrol pengguna berupa satu slider strength 0 sampai 100 persen. Pada 0 persen, stage dilewati.
   - Target profile per preset disimpan sebagai tabel kuantil di config, bukan dihitung ulang saat runtime.
   - Batas attenuation statis 12 sampai 15 dB untuk mencegah nilai ekstrem seperti -26 dB.
   - Bypass otomatis jika audio lebih pendek dari 1 detik atau target profile tidak tersedia.
2. **Pembanding:** C rank speech 25 ms.
   - Dapat dipertimbangkan sebagai mode advanced jika listening menunjukkan distribusi lebih baik secara perseptual.
   - Jalur sintesis filter bank tidak direkomendasikan karena error rekonstruksi -28.47 dB.
   - Alternatif yang lebih aman adalah estimator Hilbert dengan sintesis STFT blok.
3. **Tidak diintegrasikan:** F contour mapping.
4. **Eksperimen D, E, G:** sudah dijalankan. D tidak dipakai untuk sintesis, E tetap sebagai kontrol preset, dan G menetapkan 250 ms sebagai default dengan 50 ms sebagai pembanding listening. Detail ada di `experiments/v2_1_1/reports/L2_D_E_G.md`.

## 10. File yang dibuat atau diubah

| File | Jenis | Keterangan |
|---|---|---|
| `experiments/v2_1_1/scripts/common.py` | diubah | Tambah `rank_scope` pada `quantile_gain_db` |
| `experiments/v2_1_1/scripts/exp_b_adaptive_gain.py` | diubah | Tambah varian rank speech dan gambar |
| `experiments/v2_1_1/scripts/exp_c_filterbank_hilbert.py` | diubah | Tambah varian rank speech 0, 25, 100 ms |
| `experiments/v2_1_1/scripts/exp_c_multisource_check.py` | baru | Pemeriksaan lintas sumber |
| `experiments/v2_1_1/scripts/exp_b2_block_stft.py` | baru | Ablasi penerapan gain |
| `experiments/v2_1_1/audio/adaptive_gain/` | diperbarui | 4 WAV dan metrics.json |
| `experiments/v2_1_1/audio/filterbank/` | diperbarui | 8 WAV, metrics.json, multisource_check.json |
| `experiments/v2_1_1/audio/block_stft/` | baru | 5 WAV dan metrics.json |
| `experiments/v2_1_1/configs/exp_b_adaptive_gain.json` | diperbarui | Tambah rank scope |
| `experiments/v2_1_1/configs/exp_c_filterbank_hilbert.json` | diperbarui | Tambah rank scope |
| `experiments/v2_1_1/configs/exp_b_block_stft.json` | baru | Konfigurasi B2 |
| `experiments/v2_1_1/analysis/exp_b_*.png` | diperbarui | Gambar B |
| `experiments/v2_1_1/analysis/exp_c_*.png` | diperbarui | Gambar C |
| `experiments/v2_1_1/analysis/exp_b2_*.png` | baru | Gambar B2 |
| `experiments/v2_1_1/scripts/exp_d_envelope_mapping.py` | baru | Eksperimen D |
| `experiments/v2_1_1/scripts/exp_e_frequency_warping.py` | baru | Eksperimen E |
| `experiments/v2_1_1/scripts/exp_g_smoothing.py` | baru | Eksperimen G |
| `experiments/v2_1_1/audio/envelope/` | baru | 3 WAV dan metrics.json |
| `experiments/v2_1_1/audio/warping/` | baru | 3 WAV dan metrics.json |
| `experiments/v2_1_1/audio/smoothing/` | baru | 8 WAV dan metrics.json |
| `experiments/v2_1_1/configs/exp_d_*.json` | baru | Konfigurasi D dan LSF |
| `experiments/v2_1_1/configs/exp_e_frequency_warping.json` | baru | Konfigurasi E |
| `experiments/v2_1_1/configs/exp_g_smoothing.json` | baru | Konfigurasi G |
| `experiments/v2_1_1/analysis/exp_d_*.png` | baru | Gambar D |
| `experiments/v2_1_1/analysis/exp_e_*.png` | baru | Gambar E |
| `experiments/v2_1_1/analysis/exp_g_*.png` | baru | Gambar G |
| `experiments/v2_1_1/reports/L2_D_E_G.md` | baru | Laporan D, E, G |
| `experiments/v2_1_1/reports/LISTENING_GUIDE.md` | baru | Panduan listening |
| `experiments/v2_1_1/reports/listening_sheet.csv` | baru | Template penilaian |
| `experiments/v2_1_1/reports/L2_EXPERIMENTS.md` | baru | Laporan ini |

## 11. Keterbatasan

1. B dan B2 hanya diuji pada satu sumber, 08.00.
2. C diuji pada tiga sumber, bukan seluruh 26 file sumber.
3. Target profile berasal dari 11 file Furina. Belum ada validasi pada Lumine.
4. Tidak ada label fonem, sehingga analisis voiced dan unvoiced masih kasar.
5. Tidak ada listening test, baik tunggal maupun buta.
6. Metrik berbasis energi pita, bukan metrik perseptual.
7. YIN masih menghasilkan octave error pada sinyal hasil shift.
8. Error rekonstruksi filter bank belum diuji secara perseptual.
9. Batas pita keras pada B2 belum diuji untuk ringing.
10. Dataset musik dan reverb belum diverifikasi.
11. D, E, dan G hanya diuji pada satu sumber, 08.00.
12. LSF hanya dipakai untuk analisis stabilitas, bukan sintesis.
13. Gaussian frekuensi hanya diuji pada sigma 0.10 sampai 0.25 oktaf.

## 12. Persetujuan yang dibutuhkan

1. Apakah B2 adaptive blok disetujui sebagai kandidat integrasi L3?
2. Apakah C rank speech 25 ms tetap dipertahankan sebagai pembanding, atau cukup B2?
3. Apakah hasil D, E, dan G diterima sebagai pelengkap gate L2?
4. Apakah 250 ms disetujui sebagai default smoothing, dengan 50 ms sebagai pembanding listening?
5. Siapa yang melakukan listening test, dan pada file mana?
6. Apakah target profile per preset boleh disimpan sebagai tabel kuantil di config?
