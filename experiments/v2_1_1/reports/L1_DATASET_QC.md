# L1 DATASET QC DAN SEGMENTASI V2.1.1

**Tanggal:** 3 Desember 2026
**Dataset:** `D:\voice_shifter_v2\data\input\referensi`
**Cache analisis:** `D:\voice_shifter_v2\data\derived\referensi_analysis`
**Output:** `experiments/v2_1_1/metadata/`
**Status:** L1 dataset selesai, notebook menyusul.

## 1. Metode

1. File asli tidak diubah. Semua pembacaan memakai cache WAV 48 kHz mono di `data/derived/referensi_analysis/`.
2. QC dasar dihitung dari cache: format, subtype, sample rate, channel, durasi, peak, RMS, DC offset, clipping, silence.
3. Segmentasi speech dan silence memakai frame 25 ms dengan hop 10 ms pada 16 kHz.
4. Ambang speech: nilai maksimum dari -55 dBFS, p95 dikurangi 35 dB, dan noise floor ditambah 8 dB.
5. F0 memakai YIN pada 16 kHz dengan rentang 65 sampai 500 Hz.
6. Voiced ratio dihitung dari frame dengan F0 lebih besar dari nol.
7. Filter bank memakai 5 pita: 80-300, 300-800, 800-2000, 2000-4000, dan 4000-8000 Hz.
8. Envelope setiap pita dihitung dengan Hilbert Transform, lalu dihaluskan 20 ms.
9. Statistik envelope hanya dihitung pada segmen speech, bukan pada silence digital.
10. Musik latar dan reverb belum diverifikasi karena tidak ada detektor yang tervalidasi.

## 2. Inventaris

| Kategori | File | Durasi total | Format asli | Sample rate | Channel |
|---|---:|---:|---|---:|---:|
| Lumine | 6 | 11.9 s | WAV | 48 kHz | mono |
| Furina | 11 | 169.5 s | WAV | 48 kHz | mono |
| Suara sumber | 26 | 376.4 s | M4A | 48 kHz | mono |
| Total | 43 | 557.8 s | campuran | 48 kHz | mono |

Catatan:

1. Folder asli berisi 44 file, termasuk satu arsip ZIP bersarang yang tidak diproses.
2. Cache memakai PCM_16 48 kHz mono.
3. Semua file berstatus ok pada manifest V2.
4. `gpt.m4a` dan `sdgs.m4a` tidak dapat diklasifikasikan dari konten, sehingga tetap berada di kategori sumber dengan catatan.

## 3. QC per kategori

Nilai pada tabel adalah median per kategori.

| Fitur | Lumine | Furina | Suara sumber |
|---|---:|---:|---:|
| Peak (dBFS) | -2.78 | -2.65 | -2.07 |
| RMS (dBFS) | -15.70 | -17.56 | -19.69 |
| Silence ratio | 0.10 | 0.26 | 0.25 |
| Noise floor (dBFS) | -31.5 | -40.8 | -53.6 |
| SNR proxy (dB) | 20.1 | 28.9 | 38.0 |
| Dynamic range (dB) | 20.1 | 28.9 | 38.0 |
| Crest factor (dB) | 12.9 | 14.7 | 17.3 |
| F0 median (Hz) | 322.3 | 329.2 | 140.3 |
| Voiced ratio | 0.947 | 0.758 | 0.643 |
| HNR (dB) | 8.4 | 10.4 | 5.0 |
| Centroid (Hz) | 822 | 1039 | 369 |
| Tilt (dB/okt) | -4.65 | -5.25 | -9.70 |
| F1 LPC (Hz) | 694 | 740 | 494 |
| F2 LPC (Hz) | 1213 | 1365 | 1600 |

Temuan QC:

1. Tidak ada clipping berarti. Rasio clipping maksimum 0.000001.
2. Satu file sumber, `17-09-2026 08.03`, memiliki peak +0.13 dBFS. Ini akan dinormalisasi oleh preprocessing headroom, tetapi perlu dicatat.
3. Lumine memiliki noise floor paling tinggi dan durasi paling pendek. File Lumine tidak sebanding durasinya dengan Furina dan sumber.
4. Furina memiliki rekaman lebih panjang dan noise floor lebih rendah.
5. Sumber memiliki noise floor paling rendah, tetapi SNR proxy tinggi karena rekaman memiliki jeda digital dan dinamika lebar.
6. HNR Lumine dan Furina lebih tinggi dari sumber, sesuai karakter suara yang lebih bersih dan terang.
7. Formant LPC hanya indikator arah. Perbedaan F1 dan F2 tidak boleh diperlakukan sebagai pengukuran identitas.

## 4. Segmentasi

| Kategori | Speech ratio median | Segmen speech median | Segmen maksimum | Durasi segmen median |
|---|---:|---:|---:|---:|
| Lumine | 0.886 | 2 | 3 | 1.99 s |
| Furina | 0.770 | 3 | 21 | 1.73 s |
| Suara sumber | 0.676 | 4 | 21 | 1.74 s |

Catatan:

1. Beberapa file sumber memiliki speech ratio tinggi karena noise latar atau ucapan hampir terus menerus.
2. File dengan satu segmen panjang tidak boleh dianggap satu kalimat. Segmentasi hanya berbasis energi.
3. Segmentasi belum memisahkan singing, shouting, laughter, whisper, atau SFX. Label tersebut belum tersedia dan tidak boleh ditebak.
4. Segmentasi voiced dan unvoiced disimpan sebagai voiced ratio per segmen di `segments.csv`.

## 5. Envelope per pita

Rata-rata mean envelope dan range per kategori, hanya pada segmen speech.

| Pita (Hz) | Lumine mean | Furina mean | Sumber mean | Lumine range | Furina range | Sumber range |
|---|---:|---:|---:|---:|---:|---:|
| 80-300 | -33.0 | -41.2 | -21.9 | 33.2 | 33.0 | 22.3 |
| 300-800 | -20.7 | -23.7 | -21.9 | 33.0 | 34.8 | 35.7 |
| 800-2000 | -22.8 | -19.7 | -35.4 | 35.2 | 42.9 | 36.2 |
| 2000-4000 | -29.4 | -27.6 | -41.3 | 33.7 | 39.3 | 31.7 |
| 4000-8000 | -34.3 | -34.1 | -51.0 | 33.4 | 35.4 | 28.8 |

Interpretasi:

1. Sumber memiliki energi rendah di 800-8000 Hz dibanding kedua target.
2. Furina memiliki energi 800-2000 Hz paling tinggi.
3. Lumine memiliki energi 300-800 Hz lebih tinggi dari Furina, tetapi lebih rendah dari sumber di 80-300 Hz.
4. Range envelope Furina paling lebar di 800-2000 Hz, sesuai dinamika yang lebih tinggi.
5. Angka ini adalah statistik agregat, bukan bukti identitas. Perbedaan fonem dan rekaman tetap menjadi confound.

## 6. Pemilihan sampel evaluasi

Kandidat sampel dari kategori sumber:

| File | Durasi | F0 | Speech ratio | Segmen | Catatan |
|---|---:|---:|---:|---:|---|
| `17-09-2026 08.00` | 26.65 s | 164 Hz | 0.759 | 7 | baseline utama, durasi cukup, F0 menengah |
| `17-09-2026 08.03` | 21.78 s | 147 Hz | 0.680 | 4 | peak +0.13 dBFS, F0 lebih rendah |
| `17-09-2026 07.48(2)` | 4.14 s | 113 Hz | 0.529 | 2 | F0 rendah, durasi pendek, uji clamp |

Alasan:

1. Tiga file sudah dipakai pada eksperimen V2 sehingga perbandingan baseline tersedia.
2. F0 mencakup rentang 113 sampai 164 Hz.
3. Durasi 08.00 cukup untuk analisis segmen dan listening test.
4. 07.48(2) menguji batas target F0 dan artefak shift besar.

## 7. Keterbatasan

1. Musik latar dan reverb belum diverifikasi. Status di manifest adalah `belum diverifikasi`.
2. File sumber berasal dari M4A hasil ekstraksi video. Kualitas dan bandwidth dapat berbeda dari WAV.
3. Konten fonetik Lumine, Furina, dan sumber tidak sama. Perbandingan spektrum langsung tidak boleh dianggap perbedaan identitas.
4. Lumine sangat pendek, sehingga statistik per file mudah dipengaruhi satu fonem.
5. Formant LPC sensitif terhadap F0 tinggi, noise, dan orde model.
6. Segmentasi berbasis energi tidak mengenali jenis vokal atau emosi.
7. Tidak ada ground truth label untuk kategori suara.

## 8. Rekomendasi untuk L2

1. Gunakan `17-09-2026 08.00` sebagai baseline utama dan dua file lain sebagai evaluation samples.
2. Bandingkan metode pada segmen speech yang sama, bukan seluruh file.
3. Untuk eksperimen Hilbert dan filter bank, gunakan segmen voiced yang stabil dan segmen unvoiced terpisah.
4. Untuk adaptive gain, uji pada 3 kondisi: seluruh file, hanya voiced, dan voiced plus unvoiced dengan gain konservatif.
5. Untuk F0 contour, validasi voiced/unvoiced dan octave error sebelum mapping.
6. Untuk spectral envelope, bandingkan LPC, cepstral, dan warping pada file yang sama dengan EQ statis.
7. Jangan menilai keberhasilan dari satu metrik. Gunakan metrik sinyal, metrik karakter, dan listening test.
