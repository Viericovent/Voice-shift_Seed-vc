# L1 ANALISIS KARAKTERISTIK SUARA V2.1.1

**Tanggal:** 3 Desember 2026
**Notebook:** `notebooks/voice_characteristic_analysis_v2_1_1.ipynb`
**Gambar:** `experiments/v2_1_1/analysis/notebook_fig_01.png` sampai `notebook_fig_09.png`
**Status gate L1:** PASS WITH LIMITATIONS

## 1. Hasil eksekusi notebook

| Item | Hasil |
|---|---|
| Jumlah sel | 23 |
| Sel kode | 14 |
| Sel kode tereksekusi | 14 |
| Error | 0 |
| Gambar | 9 |
| Kernel | `voiceshift-v2` |
| Data | manifest 43 file, cache 48 kHz mono |

Notebook tidak mengubah file audio. Semua input dibaca dari `data/derived/referensi_analysis/`.

## 2. Temuan analisis dasar

1. Waveform dan RMS menunjukkan perbedaan dinamika yang jelas. Sumber memiliki jeda panjang dan transient tajam. Furina memiliki lebih banyak segmen pendek. Lumine sangat pendek, sekitar 2.7 detik untuk file terpanjang.
2. Spectrogram menunjukkan sumber memiliki energi rendah di atas 4 kHz. Furina memiliki harmonic paling rapat dan energi 800 sampai 2000 Hz yang kuat. Lumine berada di antara keduanya.
3. LTAS relatif 1 kHz menunjukkan sumber turun lebih tajam di 2 sampai 8 kHz. Ini konsisten dengan tilt sumber -9.7 dB/okt, Lumine -4.65 dB/okt, dan Furina -5.25 dB/okt.
4. Tidak ada clipping berarti. Satu file sumber memiliki peak +0.13 dBFS dan akan ditangani preprocessing.
5. Silence digital terdeteksi pada beberapa file. Analisis envelope karena itu dibatasi pada segmen speech.

## 3. Temuan pitch dan prosodi

| Sampel | F0 median | F0 P10 | F0 P90 | Range | Voiced ratio |
|---|---:|---:|---:|---:|---:|
| Lumine | 353.7 Hz | 249.6 Hz | 450.1 Hz | 10.21 st | 0.925 |
| Furina | 308.8 Hz | 232.2 Hz | 435.3 Hz | 10.88 st | 0.702 |
| Sumber 08.00 | 164.0 Hz | 123.0 Hz | 218.4 Hz | 9.94 st | 0.699 |

Catatan:

1. Rentang F0 ketiga sampel mirip, sekitar 10 sampai 11 st. Ini memperkuat temuan V2 bahwa contour transfer penuh tidak didukung data.
2. Perbedaan utama adalah register, bukan lebar rentang.
3. Voiced ratio Lumine tinggi karena file pendek dan padat. Furina dan sumber memiliki jeda lebih banyak.
4. Segmentasi speech berbasis energi tidak mengenali jenis vokal, emosi, atau nyanyian.

## 4. Temuan spectral envelope dan formant

1. Envelope LPC orde 16 dan cepstral 2 ms sama-sama menghasilkan kurva halus, tetapi berbeda pada puncak 1 sampai 3 kHz. LPC lebih tajam dan dapat menambah puncak palsu pada F0 tinggi.
2. Frequency warping beta 0.90 dan 1.10 menggeser puncak envelope tanpa mengubah F0. Ini menunjukkan jalur yang bisa dipakai untuk eksperimen E.
3. Formant LPC median:

| Kategori | F1 | F2 | F3 | Centroid | Tilt |
|---|---:|---:|---:|---:|---:|
| Lumine | 694 Hz | 1213 Hz | 2510 Hz | 822 Hz | -4.65 dB/okt |
| Furina | 740 Hz | 1365 Hz | 2391 Hz | 1039 Hz | -5.25 dB/okt |
| Sumber | 494 Hz | 1600 Hz | 2525 Hz | 369 Hz | -9.70 dB/okt |

4. F1 sumber lebih rendah, tetapi ini tidak boleh dianggap ukuran identitas. Perbedaan fonem, F0, dan kualitas rekaman ikut memengaruhi.
5. F2 sumber lebih tinggi dari kedua target, sedangkan F1 sumber lebih rendah. Ini menunjukkan perbedaan distribusi resonansi tidak sederhana dan tidak boleh direduksi menjadi satu rasio.

## 5. Temuan filter bank dan Hilbert envelope

1. Envelope mentah memiliki jitter cepat pada transisi konsonan. Smoothing 25 ms mengurangi variasi tanpa menghilangkan pola utama.
2. Rasio standar deviasi setelah smoothing:

| Pita | Rasio std smoothed / raw |
|---|---:|
| 80-300 Hz | 0.928 |
| 300-800 Hz | 0.907 |
| 800-2000 Hz | 0.848 |
| 2000-4000 Hz | 0.815 |
| 4000-8000 Hz | 0.807 |

3. Pita tinggi lebih sensitif terhadap smoothing. Smoothing berlebihan berpotensi menghilangkan detail konsonan.
4. Envelope per pita dapat menjadi dasar adaptive gain, tetapi harus diuji pada voiced dan unvoiced secara terpisah.
5. Artefak yang perlu diwaspadai: ringing filter, transien di batas segmen, dan amplifikasi noise pada pita 4 sampai 8 kHz.

## 6. Temuan simulasi F0 contour mapping

1. Mapping mean dan varians log-F0 pada sumber 08.00 menghasilkan median 319.5 Hz, mendekati target Furina 325.3 Hz.
2. Track YIN mentah memiliki 37 lompatan lebih dari 6 st. Setelah median filter 5 frame, jumlahnya turun menjadi 14.
3. Spike masih terlihat pada sekitar 7 sampai 8 detik. Ini menunjukkan octave error dan transisi voiced/unvoiced belum tertangani.
4. Simulasi ini hanya statistik. Bukan transfer intonasi target dan belum menghasilkan audio.
5. Untuk eksperimen F, diperlukan:
   - deteksi voiced dan unvoiced yang lebih ketat,
   - koreksi octave,
   - interpolasi kontur pada gap pendek,
   - pembatasan rentang dan slope,
   - crossfade pada transisi.

## 7. Ringkasan karakteristik

| Kategori | F0 | Centroid | Tilt | HNR | DR | Speech ratio |
|---|---:|---:|---:|---:|---:|---:|
| Lumine | 322.3 Hz | 822 Hz | -4.65 dB/okt | 8.4 dB | 20.1 dB | 0.886 |
| Furina | 329.2 Hz | 1039 Hz | -5.25 dB/okt | 10.4 dB | 28.9 dB | 0.770 |
| Sumber | 140.3 Hz | 369 Hz | -9.70 dB/okt | 5.0 dB | 38.0 dB | 0.676 |

Interpretasi:

1. Perbedaan paling kuat adalah register F0 dan tilt spectral.
2. Furina lebih terang dari Lumine pada centroid, tetapi tilt Furina sedikit lebih curam.
3. Sumber memiliki HNR lebih rendah dan dinamika lebih lebar.
4. Perbedaan ini adalah dasar untuk adaptive gain, envelope mapping, dan voice-quality shaping, bukan dasar kloning.

## 8. Rekomendasi eksperimen L2

1. Eksperimen B: STFT adaptive gain harus dibandingkan dengan EQ statis pada segmen yang sama. Gunakan smoothing 10, 25, dan 50 ms.
2. Eksperimen C: filter bank dan Hilbert envelope diuji pada voiced dan unvoiced. Bandingkan envelope mentah, 10 ms, dan 25 ms.
3. Eksperimen D: LPC dan cepstral envelope dibandingkan pada frame voiced dan unvoiced. Catat puncak palsu dan stabilitas orde.
4. Eksperimen E: frequency warping diuji pada beta 0.90, 1.00, dan 1.10. Pastikan F0 tidak ikut bergeser.
5. Eksperimen F: F0 mapping memakai koreksi octave dan batas slope. Uji pada 08.00, 08.03, dan 07.48(2).
6. Eksperimen G: smoothing dibandingkan tanpa smoothing, ringan, dan kuat. Ukur efek pada naturalness dan kejelasan.
7. Eksperimen H: kombinasi hanya setelah B sampai G lulus.

## 9. Keterbatasan

1. Musik latar dan reverb belum diverifikasi.
2. Konten fonetik antar kategori berbeda.
3. Lumine sangat pendek.
4. Formant LPC bukan ground truth.
5. Belum ada listening test.
6. Notebook memakai sampel terpilih, bukan seluruh 43 file untuk setiap plot.
7. Simulasi F0 mapping belum berupa audio.

## 10. Status gate L1

**PASS WITH LIMITATIONS.**

Alasan:

1. Manifest, QC, segmentasi, dan notebook tersedia dan reproducible.
2. Notebook berjalan tanpa error dan menghasilkan 9 gambar.
3. Keterbatasan dataset dan metode dicatat.
4. Musik dan reverb belum diverifikasi.
5. Belum ada listening test.

Langkah berikutnya: menunggu persetujuan untuk masuk L2, eksperimen DSP terisolasi B sampai G.
