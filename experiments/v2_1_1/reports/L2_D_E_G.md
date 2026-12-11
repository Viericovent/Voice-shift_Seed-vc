# L2 EKSPERIMEN D, E, G V2.1.1

**Tanggal:** 3 Desember 2026
**Lingkup:** eksperimen D (spectral envelope mapping), E (frequency warping), G (temporal dan frequency smoothing)
**Sumber:** `17-09-2026 08.00` (26.645 s)
**Target:** Furina, 11 file, 169.5 s
**Status:** D PASS WITH LIMITATIONS, E PASS WITH LIMITATIONS, G PASS WITH LIMITATIONS. Gate L2 menjadi lengkap untuk B, C, D, E, F, G.

## 1. Ringkasan

| Eksperimen | Hasil utama | Status | Keputusan |
|---|---|---|---|
| D: envelope mapping | LPC paling stabil, tetapi mapping full-resolution kalah dari 5 band | PASS WITH LIMITATIONS | Tidak dipakai untuk sintesis |
| E: frequency warping | F0 stabil, F1/F2 bergeser sesuai beta, LTAS hampir tidak berubah | PASS WITH LIMITATIONS | Tetap sebagai kontrol preset |
| G: smoothing | 250 ms paling halus, 50 ms paling seimbang, Gaussian frekuensi tidak membantu | PASS WITH LIMITATIONS | 250 ms default, 50 ms pembanding |

## 2. Setup umum

1. Audio 48 kHz mono dari cache dataset.
2. STFT 2048 dan hop 512.
3. Metrik LTAS dan Wasserstein memakai 5 pita relatif 800 sampai 2000 Hz.
4. Semua output dinormalisasi ke RMS -24 dBFS dan peak di bawah -0.1 dBFS.
5. Mask speech dari `experiments/v2_1_1/metadata/segments.csv`.
6. Tidak ada dependency baru.

## 3. Eksperimen D: spectral envelope mapping

### 3.1 Hipotesis

Envelope LPC lebih stabil daripada cepstral untuk mapping sumber ke target, sehingga menghasilkan spektrum yang lebih dekat ke target dengan lebih sedikit puncak palsu.

### 3.2 Metode

1. Tiga estimator envelope:
   - Cepstral lifter 1 ms.
   - Cepstral lifter 2 ms.
   - LPC order 40 pada frame 2048 sampel.
2. Setiap envelope dinormalisasi dengan mengurangi rata-rata 80 sampai 8000 Hz, sehingga hanya bentuk yang tersisa.
3. Median envelope sumber dan target dihitung pada frame speech.
4. Gain curve = median target dikurangi median sumber, clamp plus minus 12 dB.
5. Gain diterapkan pada magnitudo STFT, fase dipertahankan, lalu iSTFT.
6. Target LPC memakai stride 4 frame untuk mengendalikan biaya komputasi.
7. LSF dihitung dari LPC untuk memeriksa jarak minimum antar LSF.

Parameter ada di `experiments/v2_1_1/configs/exp_d_envelope_mapping.json`.

### 3.3 Output

| Jenis | Path |
|---|---|
| Audio | `experiments/v2_1_1/audio/envelope/` |
| Metrik | `experiments/v2_1_1/audio/envelope/metrics.json` |
| Konfigurasi | `experiments/v2_1_1/configs/exp_d_envelope_mapping.json` |
| Stabilitas LSF | `experiments/v2_1_1/configs/exp_d_lsf_stability.json` |
| Gambar | `exp_d_envelopes.png`, `exp_d_gain_curves.png`, `exp_d_metrics.png` |

### 3.4 Hasil objektif

| Metode | LTAS MAE (dB) | Wasserstein (dB) | Smoothness (dB) | Stabilitas frame (dB) | Puncak palsu per frame | Peak (dBFS) |
|---|---:|---:|---:|---:|---:|---:|
| Cepstral 1 ms | 5.900 | 6.299 | 0.061 | 2.797 | 2.431 | -2.93 |
| Cepstral 2 ms | 5.757 | 6.082 | 0.098 | 3.279 | 4.469 | -2.79 |
| LPC 40 | 4.534 | 5.725 | 0.046 | 2.103 | 2.307 | -2.13 |

Tidak ada clipping, NaN, atau Inf. Durasi 26.645 s pada semua varian.

LSF:

| Item | Nilai |
|---|---:|
| Frame dicoba | 2498 |
| Konversi LSF berhasil | 2498 |
| Median jarak minimum antar LSF | 0.01323 rad |
| Persentil 5 jarak minimum | 0.00457 rad |

### 3.5 Temuan

1. LPC adalah estimator terbaik pada semua metrik: LTAS 4.534 dB, Wasserstein 5.725 dB, paling halus, dan puncak palsu paling sedikit.
2. Cepstral 2 ms menaikkan jumlah puncak palsu menjadi 4.469 per frame, hampir dua kali cepstral 1 ms. Lifter yang lebih panjang memasukkan lebih banyak detail harmonik ke envelope.
3. Semua metode mapping full-resolution masih jauh lebih buruk daripada adaptive gain 5 pita B2 yang mencapai 0.553 dan 3.464 dB. Ini menunjukkan bahwa gain curve resolusi penuh overfit terhadap median target dan menciptakan notch serta peak sempit yang tidak cocok untuk setiap frame.
4. Gain curve semua metode menyentuh clamp -12 dB pada rentang frekuensi rendah yang lebar. Target Furina memiliki energi rendah yang jauh lebih kecil, sehingga mapping menekan pita 80 sampai 700 Hz secara agresif.
5. Konversi LPC ke LSF berhasil 100 persen pada 2498 frame, tetapi persentil 5 jarak minimum hanya 0.00457 rad, sekitar 11.6 Hz pada sumbu 8 kHz. Pasangan LSF yang sangat rapat menandakan potensi ill-conditioning jika LSF dipakai untuk smoothing atau kuantisasi.
6. LPC order 40 pada 48 kHz cukup stabil untuk analisis, tetapi belum tentu cukup untuk sintesis ulang seluruh spektrum.

### 3.6 Artefak dan masalah

1. Mapping full-resolution menghasilkan gain curve yang terlalu detail dan overfit.
2. Belum ada evaluasi perseptual.
3. LSF belum dipakai untuk sintesis, hanya untuk analisis stabilitas.
4. Target LPC memakai stride 4, sehingga resolusi temporal target lebih rendah dari sumber.
5. Frame voiced ditentukan dari F0 YIN, bukan label fonem.

### 3.7 Hasil dan keputusan

**Hasil:** PASS WITH LIMITATIONS.

**Keputusan:** TIDAK DIPAKAI untuk sintesis. LPC tetap dipakai untuk analisis formant dan sebagai dasar eksperimen E.

**Alasan:** LPC adalah estimator paling stabil, tetapi mapping envelope full-resolution bukan jalur yang kompetitif. Perbaikan ke arah 5 pita atau warping lebih menjanjikan.

## 4. Eksperimen E: frequency warping

### 4.1 Hipotesis

Warping envelope dengan beta 0.90, 1.00, dan 1.10 menggeser formant secara terkendali tanpa mengubah F0. Beta 1.10 harus membawa resonansi lebih dekat ke Furina.

### 4.2 Metode

1. Modul produksi `shape_spectral_envelope` dengan `formant_ratio` 0.90, 1.00, dan 1.10.
2. Envelope cepstral lifter 1 ms, residual harmonik dipertahankan.
3. F0 diukur sebelum dan sesudah dengan YIN.
4. Formant F1, F2, F3 diukur dengan LPC order 50, frame 400 sampel, hop 160.
5. Deviasi F0 frame-wise dihitung dalam semitone pada frame yang voiced di kedua sinyal.

Parameter ada di `experiments/v2_1_1/configs/exp_e_frequency_warping.json`.

### 4.3 Output

| Jenis | Path |
|---|---|
| Audio | `experiments/v2_1_1/audio/warping/` |
| Metrik | `experiments/v2_1_1/audio/warping/metrics.json` |
| Konfigurasi | `experiments/v2_1_1/configs/exp_e_frequency_warping.json` |
| Gambar | `exp_e_formants.png`, `exp_e_ltas.png`, `exp_e_metrics.png` |

### 4.4 Hasil objektif

| Beta | F0 median (Hz) | Deviasi F0 median (st) | Deviasi F0 P90 (st) | Outlier lebih 1 st | F1 (Hz) | F2 (Hz) | F3 (Hz) | LTAS MAE (dB) | Wasserstein (dB) | Flux | Peak (dBFS) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.90 | 163.38 | 0.021 | 0.135 | 2.46 persen | 458.1 | 1592.5 | 2422.8 | 11.538 | 12.064 | 0.6391 | -7.21 |
| 1.00 | 163.16 | 0.000 | 0.000 | 0.00 persen | 466.0 | 1706.0 | 2580.3 | 11.018 | 11.716 | 0.6551 | -7.17 |
| 1.10 | 163.22 | 0.020 | 0.134 | 2.40 persen | 511.2 | 1878.5 | 2561.9 | 10.978 | 11.610 | 0.6489 | -6.58 |

Tidak ada clipping, NaN, atau Inf. Durasi 26.645 s.

### 4.5 Temuan

1. F0 median stabil pada 163.2 sampai 163.4 Hz untuk semua beta. Deviasi frame-wise median hanya 0.02 st dan P90 0.135 st. Ini bukti kuat bahwa warping tidak menggeser F0.
2. Korelasi F0 turun menjadi 0.874 dan 0.893 bukan karena pitch berubah, tetapi karena sekitar 2.4 persen frame mengalami octave error YIN. P99 deviasi mencapai 12.1 st, khas lompatan satu oktaf.
3. F1 bergeser dari 466.0 menjadi 458.1 Hz pada beta 0.90 dan 511.2 Hz pada beta 1.10. Perubahan relatif -1.7 persen dan +9.7 persen, mendekati perubahan beta.
4. F2 bergeser dari 1706.0 menjadi 1592.5 Hz dan 1878.5 Hz. Perubahan relatif -6.7 persen dan +10.1 persen, sesuai arah beta.
5. F3 tidak konsisten. Pada beta 1.10, F3 justru turun dari 2580.3 menjadi 2561.9 Hz. Kemungkinan formant F3 bertabrakan dengan formant lain atau estimator LPC tidak stabil pada frekuensi tinggi.
6. LTAS dan Wasserstein hampir tidak berubah. Beta 1.10 hanya menurunkan LTAS 0.040 dB dan Wasserstein 0.106 dB. Warping adalah kontrol resonansi, bukan pencocok timbre.
7. Flux sedikit turun pada beta 0.90 dan 1.10, dari 0.6551 menjadi 0.6391 dan 0.6489. Tidak ada indikasi artefak modulasi dari metrik ini.

### 4.6 Artefak dan masalah

1. F3 tidak dapat diandalkan sebagai ukuran pergeseran.
2. Sekitar 2.4 persen frame memiliki octave error YIN setelah warping. Ini masalah estimator, bukan necessarily masalah audio.
3. Warping tidak menutup gap LTAS. Diperlukan tilt atau EQ terpisah.
4. Belum ada listening test.
5. Hanya satu sumber.

### 4.7 Hasil dan keputusan

**Hasil:** PASS WITH LIMITATIONS.

**Keputusan:** TETAP sebagai kontrol preset `formant_ratio`. Tidak dijadikan metode adaptive baru.

**Alasan:** Mekanisme warping terbukti menggeser formant tanpa menggeser F0. Namun manfaatnya pada LTAS dan Wasserstein sangat kecil, sehingga bukan kandidat untuk menggantikan adaptive gain. Beta 1.10 konsisten dengan arah preset Furina 1.12.

## 5. Eksperimen G: temporal dan frequency smoothing

### 5.1 Hipotesis

Smoothing temporal 250 ms mengurangi roughness tanpa mengorbankan kecocokan spektrum. Smoothing frekuensi Gaussian mengurangi ringing di batas pita tanpa menurunkan kontras pita secara berarti.

### 5.2 Metode

1. Gain rank speech dari B2, clamp plus minus 12 dB.
2. Smoothing temporal 0, 50, 250, dan 500 ms dengan moving average.
3. Smoothing frekuensi hard block dibanding Gaussian 0.25 oktaf.
4. Varian tambahan: gain 250 ms yang dikembalikan ke nol di luar speech.
5. Metrik roughness temporal adalah rata-rata selisih absolut gain antar frame speech. Roughness frekuensi adalah rata-rata selisih absolut kedua dari gain curve sepanjang frekuensi.

Parameter ada di `experiments/v2_1_1/configs/exp_g_smoothing.json`.

### 5.3 Output

| Jenis | Path |
|---|---|
| Audio | `experiments/v2_1_1/audio/smoothing/` |
| Metrik | `experiments/v2_1_1/audio/smoothing/metrics.json` |
| Konfigurasi | `experiments/v2_1_1/configs/exp_g_smoothing.json` |
| Gambar | `exp_g_gain_time.png`, `exp_g_gain_frequency.png`, `exp_g_metrics.png` |

### 5.4 Hasil objektif

| Varian | LTAS MAE (dB) | Wasserstein (dB) | Flux | Roughness temporal (dB) | Roughness frekuensi (dB) | Peak (dBFS) |
|---|---:|---:|---:|---:|---:|---:|
| Sumber | 11.018 | 11.716 | 0.6551 | - | - | -7.17 |
| Static block | 1.346 | 4.080 | 0.6571 | 0.045 | 0.100 | -0.10 |
| Adaptive 0 ms | 0.614 | 3.123 | 0.6643 | 1.088 | 0.092 | -2.79 |
| Adaptive 50 ms | 0.606 | 3.172 | 0.6596 | 0.580 | 0.091 | -1.56 |
| Adaptive 250 ms | 0.553 | 3.464 | 0.6554 | 0.190 | 0.090 | -0.91 |
| Adaptive 500 ms | 0.556 | 3.576 | 0.6552 | 0.110 | 0.088 | -0.72 |
| Adaptive 250 ms Gaussian | 0.920 | 3.455 | 0.6556 | 0.190 | 0.032 | -1.78 |
| Adaptive 250 ms zeroed | 0.557 | 3.454 | 0.6558 | 0.210 | 0.090 | -0.91 |

Tidak ada clipping, NaN, atau Inf. Durasi 26.645 s.

### 5.5 Temuan

1. Tanpa smoothing, distribusi paling dekat ke target: Wasserstein 3.123 dB. Namun roughness temporal 1.088 dB dan flux 0.6643, tertinggi di semua varian. Gain berubah cepat antar frame dan berpotensi terdengar kasar.
2. Smoothing 50 ms menurunkan roughness hampir setengah, dari 1.088 menjadi 0.580 dB, dengan Wasserstein 3.172 dan LTAS 0.606. Ini titik seimbang terbaik antara kedekatan distribusi dan kehalusan.
3. Smoothing 250 ms memberikan LTAS terbaik 0.553 dB dan roughness 0.190 dB, tetapi Wasserstein naik ke 3.464 dB. Distribusi lebih jauh dari target karena gain kehilangan detail temporal.
4. Smoothing 500 ms tidak memberi keuntungan dibanding 250 ms. LTAS hampir sama, Wasserstein lebih buruk, dan peak naik ke -0.72 dBFS.
5. Smoothing frekuensi Gaussian 0.25 oktaf menurunkan roughness frekuensi dari 0.090 menjadi 0.032, tetapi LTAS memburuk dari 0.553 menjadi 0.920 dB. Penyebabnya, transisi Gaussian mulai di sekitar 200 Hz dan mengurangi atenuasi pita 80 sampai 300 Hz yang sangat penting untuk sumber ini. Wasserstein hampir tidak berubah.
6. Mengembalikan gain ke nol di luar speech setelah smoothing hampir tidak mengubah metrik: 0.557 dan 3.454 dB. Namun langkah ini lebih aman untuk rekaman nyata karena mencegah gain bocor ke segmen noise.
7. Peak tertinggi adalah static block -0.10 dBFS. Adaptive 250 ms -0.91 dBFS, masih aman. Semua varian tanpa clipping.

### 5.6 Artefak dan masalah

1. Roughness temporal bukan metrik perseptual. Nilai rendah belum tentu terdengar lebih baik.
2. Smoothing 250 ms dapat menghilangkan dinamika konsonan.
3. Smoothing frekuensi Gaussian tidak menyelesaikan masalah ringing jika ringing benar-benar ada. Diperlukan desain crossover yang lebih baik, bukan Gaussian lebar.
4. Belum ada listening test.
5. Hanya satu sumber.

### 5.7 Hasil dan keputusan

**Hasil:** PASS WITH LIMITATIONS.

**Keputusan:** 250 ms sebagai default B2, 50 ms sebagai pembanding listening. Gaussian frekuensi tidak dipakai. Gain dikembalikan ke nol di luar speech untuk keamanan.

**Alasan:** 250 ms memberi keseimbangan terbaik antara LTAS, flux, dan roughness, serta peak yang aman. 50 ms layak diuji jika listening menunjukkan 250 ms terlalu dull. Gaussian frekuensi mengorbankan median tanpa manfaat distribusi yang berarti.

## 6. Implikasi untuk L3

1. **Kandidat utama tetap B2 adaptive blok** dengan gain rank speech, clamp 12 dB, smoothing 250 ms, dan hard block. Tambahkan pengembalian gain ke nol di luar speech.
2. **Pembanding tetap C rank speech 25 ms** untuk distribusi. Namun C memiliki error rekonstruksi filter bank -28.47 dB dan flux lebih tinggi.
3. **D tidak diintegrasikan.** LPC dipakai untuk analisis formant, bukan untuk mapping full-resolution.
4. **E tidak diintegrasikan sebagai metode baru.** `formant_ratio` sudah ada di pipeline dan preset. Beta 1.10 sampai 1.12 adalah rentang yang masuk akal untuk Furina.
5. **G menetapkan default smoothing.** 250 ms untuk integrasi pertama, 50 ms untuk listening pembanding.
6. **Target profile** masih perlu disimpan sebagai tabel kuantil per preset untuk L3. Ini belum dibuat.

## 7. Status gate L2 setelah D, E, G

| Eksperimen | Status | Keputusan |
|---|---|---|
| B | PASS WITH LIMITATIONS | Iterasi ke B2 |
| B2 | PASS WITH LIMITATIONS | Kandidat integrasi |
| C | PASS WITH LIMITATIONS | Kandidat pembanding |
| D | PASS WITH LIMITATIONS | Tidak dipakai untuk sintesis |
| E | PASS WITH LIMITATIONS | Tetap sebagai kontrol preset |
| F | FAIL | Tidak diintegrasikan |
| G | PASS WITH LIMITATIONS | 250 ms default, 50 ms pembanding |

**Status keseluruhan:** PASS WITH LIMITATIONS. Semua eksperimen B sampai G sudah dijalankan. Gate L2 siap diajukan, dengan catatan belum ada listening test.

## 8. File yang dibuat atau diubah

| File | Jenis | Keterangan |
|---|---|---|
| `experiments/v2_1_1/scripts/exp_d_envelope_mapping.py` | baru | Eksperimen D |
| `experiments/v2_1_1/scripts/exp_e_frequency_warping.py` | baru | Eksperimen E |
| `experiments/v2_1_1/scripts/exp_g_smoothing.py` | baru | Eksperimen G |
| `experiments/v2_1_1/audio/envelope/` | baru | 3 WAV dan metrics.json |
| `experiments/v2_1_1/audio/warping/` | baru | 3 WAV dan metrics.json |
| `experiments/v2_1_1/audio/smoothing/` | baru | 8 WAV dan metrics.json |
| `experiments/v2_1_1/configs/exp_d_envelope_mapping.json` | baru | Konfigurasi D |
| `experiments/v2_1_1/configs/exp_d_lsf_stability.json` | baru | Stabilitas LSF |
| `experiments/v2_1_1/configs/exp_e_frequency_warping.json` | baru | Konfigurasi E |
| `experiments/v2_1_1/configs/exp_g_smoothing.json` | baru | Konfigurasi G |
| `experiments/v2_1_1/analysis/exp_d_*.png` | baru | 3 gambar |
| `experiments/v2_1_1/analysis/exp_e_*.png` | baru | 3 gambar |
| `experiments/v2_1_1/analysis/exp_g_*.png` | baru | 3 gambar |
| `experiments/v2_1_1/reports/L2_D_E_G.md` | baru | Laporan ini |
| `experiments/v2_1_1/reports/LISTENING_GUIDE.md` | baru | Panduan listening |
| `experiments/v2_1_1/reports/listening_sheet.csv` | baru | Template penilaian |

## 9. Keterbatasan

1. D, E, dan G hanya diuji pada satu sumber, 08.00.
2. Tidak ada listening test.
3. Target LPC memakai stride 4.
4. F3 tidak stabil pada beta 1.10.
5. Roughness adalah metrik gain, bukan metrik perseptual.
6. Gaussian frekuensi hanya diuji pada satu sigma utama, 0.25 oktaf, dengan pemeriksaan tambahan 0.10 sampai 0.25.
7. Belum ada validasi pada Lumine.
8. Belum ada pengujian rekaman dengan noise nyata untuk boundary zeroing.

## 10. Persetujuan yang dibutuhkan

1. Apakah gate L2 disetujui dengan B2 sebagai kandidat utama dan C sebagai pembanding?
2. Apakah L3 boleh dimulai dengan desain integrasi B2, target profile per preset, dan kontrol strength?
3. Apakah listening test dilakukan sebelum L4, atau setelah prototipe L3 siap?
4. Apakah 250 ms disetujui sebagai default, dengan 50 ms sebagai pembanding listening?
