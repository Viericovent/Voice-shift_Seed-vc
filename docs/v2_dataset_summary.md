# Ringkasan Dataset Referensi V2

**Tanggal:** 1 Desember 2026
**Sumber:** `D:\voice_shifter_v2\data\input\referensi\`
**Turunan analisis:** `D:\voice_shifter_v2\data\derived\referensi_analysis\`
**File asli tidak diubah.** Semua pembacaan dilakukan pada salinan WAV turunan.

## 1. Isi folder

| Kategori | Jumlah file | Format asli | Total durasi | Median durasi | Rentang |
|---|---:|---|---:|---:|---|
| Lumine | 6 | WAV 48 kHz mono | 11.9 s | 2.0 s | 1.3–2.7 s |
| Furina | 11 | WAV 48 kHz mono | 169.5 s | 6.2 s | 0.9–46.8 s |
| Suara sumber (`saya`) | 26 | M4A (arsip video) | 376.4 s | 12.4 s | 4.1–33.4 s |
| **Total** | **43** | | **557.8 s** | | |

Satu arsip ZIP bersarang diabaikan karena bukan audio. Tidak ada file yang
gagal di-decode: 43/43 berstatus `ok`.

Catatan: `gpt.m4a` dan `sdgs.m4a` tidak dapat dipastikan kategori karakternya
dari isi/nama; keduanya dipertahankan di kategori `saya` dengan catatan.

## 2. Pemeriksaan kualitas

| Pemeriksaan | Hasil |
|---|---|
| Sample rate | 48 kHz untuk seluruh file |
| Kanal | mono untuk seluruh file |
| Clipping (`|x| > 0.999`) | 0 file; rasio clipping maksimum 0.000 |
| Peak tertinggi | +0.13 dBFS pada satu file sumber (`17-09-2026 08.03`) |
| Peak karakter | Lumine −1.38 dBFS; Furina −0.52 dBFS |
| DC offset | sangat kecil (|DC| < 0.001); dihapus saat preprocessing |
| Silence | Lumine 1.1%; Furina 15.4%; sumber 0.4% (rasio frame) |
| File bermasalah | 1 peringatan: peak sumber mendekati 0 dBFS |

Tidak ada file yang perlu ditolak. Satu file sumber berpotensi clipping dan
dipakai sebagai uji stress pada eksperimen.

## 3. Median fitur per kategori

Nilai dihitung dari 43 file; F0 memakai YIN, formant memakai LPC orde adaptif,
LTAS dinormalisasi pada 1 kHz. Angka ini yang menjadi dasar parameter DSP.

| Fitur | Lumine | Furina | Sumber |
|---|---:|---:|---:|
| Median F0 (Hz) | 322.3 | 329.2 | 140.3 |
| Rentang F0 p10–p90 (st) | 9.97 | 9.57 | 9.02 |
| IQR F0 (st) | 5.47 | 5.19 | 4.84 |
| Voiced ratio | 0.95 | 0.76 | 0.64 |
| F1 (Hz) | 694 | 740 | 494 |
| F2 (Hz) | 1213 | 1365 | 1600 |
| Dispersi formant (Hz) | 898 | 805 | 1008 |
| Spectral centroid (Hz) | 822 | 1039 | 369 |
| Tilt (dB/okt) | −4.65 | −5.25 | −9.70 |
| HNR proxy (dB) | 8.4 | 10.4 | 5.0 |
| Dynamic range (dB) | 20.1 | 28.9 | 38.0 |
| Crest factor (dB) | 12.9 | 14.7 | 17.3 |
| Segmen voiced/menit | 46.8 | 48.8 | 24.9 |
| Pause ratio | 0.067 | 0.274 | 0.398 |

## 4. Temuan yang dipakai

1. **Register** karakter jauh di atas sumber (≈ +14 st), sehingga mode target F0
   diperlukan; pitch absolut tidak cukup.
2. **Timbre** karakter lebih terang: centroid 2.2–2.8× sumber, tilt 4.5–5.1 dB/okt
   lebih landai.
3. **Dinamika** karakter lebih padat: DR 20–29 dB vs 38 dB sumber.
4. **Rentang F0** ketiga kelompok mirip (9–10 st), sehingga tidak ada bukti
   untuk transfer kontur prosodi.
5. **Formant** karakter lebih tinggi, tetapi estimasi LPC sensitif orde
   (F1 Furina bergeser 859→645 Hz antara orde 14 dan 20). Karena itu β dipilih
   konservatif, bukan hasil pencocokan presisi.

## 5. Keterbatasan

- Rekaman sumber berasal dari M4A/arsip video; kualitas dan noise bervariasi.
- Sebagian klip karakter sangat pendek (0.9–2.7 s) sehingga statistik formant
  dan prosodi kurang stabil.
- Tidak ada ground truth artikulasi; metrik hanya menggambarkan arah.
- `gpt.m4a` dan `sdgs.m4a` tidak dapat diklasifikasikan dengan yakin.
- Angka HNR adalah proxy dari autokorelasi, bukan HNR absolut.

## 6. Artefak

| Artefak | Lokasi |
|---|---|
| WAV turunan 48 kHz mono | `data/derived/referensi_analysis/<kategori>/` |
| Manifest + status kualitas | `data/derived/referensi_analysis/manifest.json` |
| Ringkasan CSV | `data/derived/referensi_analysis/summary.csv` |
| Fitur per file | `data/derived/referensi_analysis/features.json`, `features.csv` |
| Notebook analisis | `notebooks/voice_reference_character_analysis.ipynb` |
