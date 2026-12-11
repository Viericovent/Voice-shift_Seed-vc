# Laporan Eksperimen V2: Preset Lumine dan Furina

Dokumen ini dihasilkan oleh `scripts/run_v2_experiment.py`. Semua angka berasal
dari file output yang benar-benar diproses dan dianalisis ulang, bukan estimasi.

## 1. Tujuan

Menguji apakah parameter DSP yang diturunkan dari analisis referensi (notebook
`voice_reference_character_analysis.ipynb`) menghasilkan perubahan terukur pada
suara sumber, serta menguji generalisasi pada beberapa file dengan F0 dan level
berbeda. Tidak ada klaim kloning identitas.

## 2. Metode

- Input: WAV hasil decode dataset referensi (tidak mengubah file asli).
- Preset: `Balanced` (kontrol netral lokal, bukan preset aplikasi), `Lumine`, `Furina`.
- Pipeline: preprocess → pitch/target F0 → spectral envelope (formant + tilt) →
  EQ/brightness/HPF → kompresi → finalize −1 dBFS.
- Output disimpan sebagai file WAV baru di `data/output/eksperimen_v2/`.
- Metrik dihitung ulang dari output memakai `experiments.shared.ANALYSIS_ReferenceFeatures`
  (YIN, LPC orde adaptif, LTAS, dinamika).

Perintah reproduksi:

```bash
.venv/Scripts/python.exe scripts/run_v2_experiment.py
```

## 3. File yang diuji

| File | Peran | Durasi (s) | F0 sumber (Hz) | Catatan |
|---|---|---:|---:|---|
| 17-09-2026 08.00.wav | Baseline | 26.6 | 164.0 | F0 tertinggi, dipilih sebagai baseline |
| 17-09-2026 08.03.wav | Peak tinggi | 21.8 | 146.8 | peak mendekati 0 dBFS; uji keamanan clipping |
| 17-09-2026 07.48(2).wav | F0 rendah | 4.1 | 112.5 | F0 terendah; uji clamp +18 st |

## 4. Hasil metrik

| File | Kondisi | F0 (Hz) | F1 (Hz) | F2 (Hz) | Centroid (Hz) | Tilt (dB/okt) | HNR (dB) | DR (dB) | Crest (dB) | Peak (dBFS) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 17-09-2026 08.00.wav | Sumber | 164.0 | 481 | 1689 | 360 | -9.82 | 6.8 | 41.5 | 16.8 | -0.18 |
| 17-09-2026 08.00.wav | Balanced | 164.3 | 483 | 1693 | 366 | -9.66 | 6.8 | 42.1 | 17.5 | -1.06 |
| 17-09-2026 08.00.wav | Lumine | 320.8 | 529 | 1952 | 689 | -5.60 | 7.7 | 38.6 | 17.2 | -1.37 |
| 17-09-2026 08.00.wav | Furina | 318.7 | 539 | 1975 | 986 | -5.03 | 6.7 | 37.8 | 17.4 | -0.93 |
| 17-09-2026 08.03.wav | Sumber | 146.8 | 498 | 1581 | 382 | -9.81 | 6.1 | 42.0 | 17.5 | -0.05 |
| 17-09-2026 08.03.wav | Balanced | 147.2 | 501 | 1592 | 390 | -9.67 | 6.0 | 42.5 | 18.8 | -1.01 |
| 17-09-2026 08.03.wav | Lumine | 321.7 | 584 | 1864 | 726 | -5.07 | 7.5 | 38.5 | 16.5 | -1.00 |
| 17-09-2026 08.03.wav | Furina | 319.8 | 580 | 1853 | 946 | -4.43 | 6.4 | 37.6 | 16.6 | -1.01 |
| 17-09-2026 07.48(2).wav | Sumber | 112.5 | 530 | 1589 | 304 | -9.36 | -0.3 | 32.6 | 18.4 | -9.81 |
| 17-09-2026 07.48(2).wav | Balanced | 112.7 | 535 | 1580 | 321 | -9.22 | -0.8 | 33.2 | 19.9 | -1.00 |
| 17-09-2026 07.48(2).wav | Lumine | 307.7 | 490 | 1701 | 776 | -4.09 | 3.5 | 31.4 | 18.0 | -1.11 |
| 17-09-2026 07.48(2).wav | Furina | 313.1 | 490 | 1736 | 992 | -3.52 | 2.4 | 31.4 | 18.1 | -1.02 |

Catatan: tabel memakai median YIN. Kontur pada gambar memakai PYIN; pada
baseline, median PYIN 326 Hz vs YIN 320.8 Hz (selisih < 0.3 st).

## 5. Visualisasi

![Perbandingan baseline](evidence/eksperimen_v2/fig_baseline_comparison.png)

![Metrik semua file](evidence/eksperimen_v2/fig_metrics_all_files.png)

![Formant F1-F2](evidence/eksperimen_v2/fig_formants.png)

## 6. Interpretasi terukur

- Baseline `17-09-2026 08.00.wav`: F0 sumber 164.0 Hz.
- Balanced: F0 164.3 Hz (+0.4), centroid 366 Hz (+6), tilt -9.66 dB/okt (+0.16), DR 42.1 dB, crest 17.5 dB.
- Lumine: F0 320.8 Hz (+156.8), centroid 689 Hz (+329), tilt -5.60 dB/okt (+4.22), DR 38.6 dB, crest 17.2 dB.
- Furina: F0 318.7 Hz (+154.8), centroid 986 Hz (+626), tilt -5.03 dB/okt (+4.79), DR 37.8 dB, crest 17.4 dB.

Pembacaan:

1. Pitch/target F0 bekerja sesuai arah: pada dua file pertama Lumine/Furina
   menaikkan F0 sumber ke sekitar target 320–322 Hz; Balanced tidak mengubah pitch.
2. Pada file F0 rendah (112.5 Hz), target 322 Hz membutuhkan +18.2 st sehingga
   kena clamp +18 st; hasil terukur 307.7/313.1 Hz, sekitar 0.5–0.8 st di bawah
   target. Ini batas keamanan yang disengaja, bukan kegagalan tak terdokumentasi.
3. Centroid dan tilt bergerak ke arah referensi (lebih terang, tilt lebih landai).
4. Kompresi menurunkan crest dan DR, tetapi DR referensi (20–29 dB) tidak dikejar
   penuh karena akan memicu pumping pada rekaman sumber yang sangat dinamis.
5. Formant LPC hanya indikator arah; pergeseran F1/F2 tidak dipakai sebagai bukti
   kecocokan presisi.

## 7. Generalisasi

- 17-09-2026 08.03.wav (Peak tinggi, F0 146.8 Hz): Lumine → F0 321.7 Hz, centroid 726 Hz; Furina → F0 319.8 Hz, centroid 946 Hz. Tidak ada NaN/Inf; peak output -1.00 dBFS.
- 17-09-2026 07.48(2).wav (F0 rendah, F0 112.5 Hz): Lumine → F0 307.7 Hz, centroid 776 Hz; Furina → F0 313.1 Hz, centroid 992 Hz. Tidak ada NaN/Inf; peak output -1.02 dBFS.

## 8. Listening test

**Belum dilakukan oleh agen.** Tidak ada penilaian subjektif yang diklaim di sini.
File output disediakan agar pengguna dapat mendengarkan dan menilai:

- `data\output\eksperimen_v2\17-09-2026 08.00__balanced.wav`
- `data\output\eksperimen_v2\17-09-2026 08.00__lumine.wav`
- `data\output\eksperimen_v2\17-09-2026 08.00__furina.wav`
- `data\output\eksperimen_v2\17-09-2026 08.03__balanced.wav`
- `data\output\eksperimen_v2\17-09-2026 08.03__lumine.wav`
- `data\output\eksperimen_v2\17-09-2026 08.03__furina.wav`
- `data\output\eksperimen_v2\17-09-2026 07.48(2)__balanced.wav`
- `data\output\eksperimen_v2\17-09-2026 07.48(2)__lumine.wav`
- `data\output\eksperimen_v2\17-09-2026 07.48(2)__furina.wav`

Yang perlu dinilai: kewajaran formant, ada/tidaknya artefak metalik atau pumping,
kejelasan konsonan, dan apakah karakter terdengar konsisten di ketiga file.

## 9. Pemilihan baseline

Baseline `17-09-2026 08.00.wav` dipilih karena F0 sumbernya paling tinggi (164.0 Hz), sehingga pitch shift yang dibutuhkan paling
kecil dan artefak phase vocoder paling rendah; durasinya cukup panjang (26.6 s)
dan DR-nya tinggi sehingga efek kompresi terlihat. File `08.03` sengaja dipakai
sebagai uji stress karena peak-nya mendekati 0 dBFS, dan `07.48(2)` mewakili F0
rendah yang membutuhkan shift mendekati batas clamp.

## 10. Keterbatasan

- Tidak ada ground truth karakter; metrik hanya mengukur arah, bukan identitas.
- Formant LPC sensitif terhadap orde dan kualitas rekaman. Pada file F0 rendah
  (HNR −0.3 dB), F1 hasil LPC justru turun; ini keterbatasan estimator pada
  sinyal creaky + shift ekstrem, bukan bukti perbaikan atau kemunduran formant.
- Perbedaan kenyaringan antar-output dinormalisasi ke −1 dBFS.
- Listening test masih menunggu evaluasi pengguna.

## 11. Status artefak

| Artefak | Status |
|---|---|
| Output audio 9 file (3 sumber × 3 preset) | dibuat |
| Metrik JSON/CSV | dibuat |
| Gambar perbandingan | dibuat |
| Listening test | belum |
| Klaim kloning identitas | tidak ada |
