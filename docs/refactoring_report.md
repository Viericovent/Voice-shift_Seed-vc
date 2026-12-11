# Laporan Audit dan Refactoring VoiceShift V2

## A. Ringkasan eksekutif

Audit mencakup entry point, import, antarmuka, controller, worker, audio I/O, DSP, model, preset, resource, dan alat eksperimen. Sebelum perubahan, logika formant dan tilt sudah berpusat pada satu modul dengan dua pembungkus terpisah. Dua modul analisis eksperimen juga berada dalam paket aplikasi. Penamaan file aktif mencampur nama teknis dan nama generik.

Refactor menyeragamkan nama modul milik proyek menjadi **KATEGORI_Fungsi.py**, memindahkan analisis eksperimen, dan menggabungkan kedua pembungkus ke lokasi implementasinya. Nama entry point, CLI runtime, konfigurasi JSON, bobot, serta referensi suara dipertahankan. Perbaikan tampilan mengembalikan format ribuan laju sampel yang diharapkan tes UI. Dua hasil DSP pada input yang sama identik per sampel dengan baseline.

### Inventaris dan pemeriksaan jalur penggunaan

Inventaris sebelum perubahan mencatat **60.591 file**. Klasifikasi file yang dimiliki proyek menggunakan tanggung jawab dan jalur penggunaannya. File paket terpasang, model, resource, cache, serta hasil instalasi dikelompokkan menurut perannya. Audit memeriksa import biasa, import dari paket, jalur yang diberikan ke subprocess, pemuatan model melalui Hydra, bobot lokal dan path referensi, registrasi signal Qt, manifest, serta rujukan dari tes, skrip, dan notebook.

| Kategori | Jumlah | Keputusan |
|---|---:|---|
| ACTIVE | 43.818 | Aplikasi, runtime aktif, resource, data, pengujian, atau materi pendukung. |
| EXPERIMENTAL | 168 | Analisis, notebook, skrip, dan hasil yang dipertahankan untuk reproduksi. |
| REDUNDANT | 16.605 | Dua pembungkus DSP digabung. Selebihnya terutama cache atau artefak provisioning yang dipertahankan untuk review atau kebutuhan instalasi. |
| DEAD CODE | 0 | Tidak ada file tambahan yang memiliki cukup bukti untuk dihapus dengan aman. |

[Inventaris per file](audit_inventory.csv) · [Pemetaan rename dan pemindahan](audit_rename_map.csv) · [Checkpoint arsip sebelum refactor](../backup/voiceshift_pre_refactor_20261209_165649.zip)

Git terdeteksi berakar di `D:/`. Checkpoint dibuat sebagai ZIP sumber, tes, konfigurasi, skrip, dan dokumen yang relevan. Integritas arsip diperiksa sebelum file dipindah. Bobot dan data audio di luar perubahan tetap berada pada lokasi awal.

## B. File yang dihapus

| File | Kategori | Alasan penghapusan | Validasi keamanan |
|---|---|---|---|
| `src/processing/formant.py` | REDUNDANT | Pembungkus yang meneruskan panggilan ke pembentukan selubung spektral. | Fungsi `shift_formant` dan konstanta tersedia dari modul gabungan. Pemanggil dalam proyek diperbarui, dan tes formant serta pipeline lulus. |
| `src/processing/timbre.py` | REDUNDANT | Pembungkus untuk tilt pada pembentukan selubung yang sama. | Fungsi `apply_spectral_tilt` dan konstanta tersedia dari modul gabungan. Tes tilt, baseline DSP, dan suite regresi lulus. |

## C. File yang dipindah atau digabung

| Asal | Tujuan | Alasan |
|---|---|---|
| `src/analysis/band_envelope.py` | `experiments/shared/ANALYSIS_HilbertEnvelope.py` | Dipakai untuk eksperimen Hilbert dan pengujian terkait. |
| `src/analysis/voice_features.py` | `experiments/shared/ANALYSIS_ReferenceFeatures.py` | Ekstraksi fitur digunakan saat menyiapkan profil dan mereproduksi analisis tanpa menjalankannya pada pipeline aplikasi. |
| `src/processing/formant.py` dan `src/processing/timbre.py` | `src/processing/DSP_SpectralEnvelope.py` | Menempatkan fungsi pembungkus dan algoritma yang dipanggil dalam satu modul. |

Skrip, sumber notebook, notebook, dan tes dalam proyek diarahkan ke jalur baru. Penggunaan import lama oleh skrip pribadi di luar folder proyek perlu mengikuti peta migrasi.

## D. File yang diganti nama

| Nama lama | Nama baru | Fungsi |
|---|---|---|
| `src/ui/main_window.py` | `src/ui/GUI_MainWindow.py` | Jendela utama |
| `src/ui/components.py` | `src/ui/GUI_TransformControls.py` | Widget dan kontrol transformasi |
| `src/ui/callbacks.py` | `src/ui/CORE_Controllers.py` | Pengendali input, pemrosesan, dan preset |
| `src/ui/worker.py` | `src/ui/WORKER_AudioProcessing.py` | Pekerjaan asinkron Qt |
| `src/pipeline/audio_pipeline.py` | `src/pipeline/CORE_AudioPipeline.py` | Orkestrasi DSP |
| `src/processing/seedvc.py` | `src/processing/VC_SeedVC.py` | Adaptor Seed‑VC dan tahap Hybrid |
| `src/processing/vocal_isolation.py` | `src/processing/AUDIO_VocalSeparation.py` | Pemisahan vokal dan penggabungan jalur |
| `src/processing/spectral_envelope.py` | `src/processing/DSP_SpectralEnvelope.py` | Formant, tilt, dan selubung spektral |

Ada **34 rename di lokasi yang sama, dua pemindahan**, dan dua modul lama yang digabung. Tabel lengkap nama lama, nama baru, dan aksi tersedia di [peta rename](audit_rename_map.csv).

## E. Modul dan batas arsitektur yang dipertahankan

- `main.py` tetap menjadi launcher, dengan `app.py` sebagai bootstrap Qt. `QThread` tetap menjalankan transformasi agar UI dapat menerima hasil lewat signal.
- Orkestrasi DSP tetap memanggil prapemrosesan, pitch, selubung, DSP adaptif, EQ, kompresi, lalu normalisasi dalam urutan yang sama. Float32, metadata audio, preset JSON, dan format ekspor dipertahankan.
- Seed‑VC dan Hybrid tetap memakai satu adaptor karena keduanya berbagi subprocess, bobot, referensi, dan pemeriksaan keluaran. Tahap de-esser berada di modul DSP tersendiri.
- Jalur Demucs dan DNS64 tetap memakai CLI runtime yang sama. Pemisahan dan remix tetap pada modul yang sama karena keduanya bertukar stem dan format audio.
- Tiga controller Qt tetap berbagi satu file. Pemisahan kelas lebih lanjut dapat dikerjakan pada perubahan terpisah karena controller saling berhubungan melalui state pemrosesan, callback, dan signal.
- Model, checkpoint, preset, tema, referensi aktif Furina dan Lumine, dataset, manifest, dan hasil eksperimen dipertahankan.

## F. Audit dependensi

| Kelompok | Keputusan dan alasan |
|---|---|
| PySide6, NumPy, SciPy, librosa | Dipertahankan untuk antarmuka, data, DSP, dan analisis. |
| soundfile, sounddevice, Matplotlib | Dipertahankan untuk baca/tulis audio, rekaman, dan grafik. |
| pytest | Dipertahankan untuk pengujian. |
| PyTorch, torchaudio, Transformers, Hydra, huggingface-hub, einops, munch, pydub | Dipertahankan di runtime model. Jalur aktif memuat konfigurasi dan bobot secara dinamis dan API upstream juga memuat sejumlah modul saat import. |
| denoiser 0.1.5 | Dipertahankan untuk DNS64. Instalasi yang ada menggunakan opsi `--no-deps`. |

Tidak ada paket yang dihapus atau dinaikkan versinya. `pip check` untuk lingkungan desktop bersih. Di runtime model, metadata `denoiser` mencatat lima dependensi bernama `hydra-colorlog`, `julius`, `pystoi`, `six`, dan `sounddevice` yang absen, serta batas versi Hydra yang bertentangan dengan `hydra-core 1.3.2`. Jalur inferensi DNS64 proyek tetap lulus pengujian nyata. Konflik deklarasi ini masih relevan untuk instalasi bersih.

## G. Hasil pengujian

| Uji | Hasil aktual |
|---|---|
| Suite baseline sebelum refactor | **292 lulus, 1 gagal**. Label laju sampel memakai koma dan tes mengharapkan titik. |
| Koleksi awal setelah rename | Tiga import berbentuk `from paket import modul` tertinggal. Ketiganya diperbaiki sebelum pengujian ulang. |
| Suite setelah refactor | **293 lulus** dalam 47,24 detik. Lima belas tes selubung juga lulus setelah perapian import dan docstring. |
| Struktur | AST dan resolusi import lokal diperiksa pada 97 file Python. Tautan lokal pada dokumen implementasi dan Seed‑VC lulus pemeriksaan. |
| Regresi hasil DSP | Dua skenario pada input WAV yang sama lulus perbandingan identik per sampel. Skenario kedua mengaktifkan pitch, formant, tilt, kompresi, Noise Reduction, dan profil adaptif. |
| Launcher dan GUI | Smoke test Qt native melalui `main.py` berhasil. Tampilan screenshot diperiksa. |
| Mikrofon fisik | Perangkat default berhasil membuka stream, pause, resume, dan berhenti. Buffer berisi **46.176 sampel float32**, tanpa ekspor rekaman pengujian. |
| File, playback, ekspor, preset, grafik, dan worker | Cakupan suite otomatis lulus, termasuk pemuatan sumber, playback format, ekspor, analisis, serta antarmuka pemrosesan. |
| Hybrid Furina dengan Demucs, DNS64, dan Latar diperkecil | Uji GUI pada klip 3 detik berhasil mengekspor WAV stereo 44,1 kHz. |
| Seed‑VC V2 Lumine | Uji GUI dengan klip yang sama berhasil mengekspor WAV mono 22,05 kHz dengan durasi 2,995 detik. |
| Belum diuji | Kesamaan waveform neural secara deterministik sebelum dan sesudah, seluruh kombinasi preset dan opsi pada setiap format, serta instalasi baru dari nol. |

[Bukti smoke test GUI native](evidence/audit_refactor_smoke.png)

## H. Struktur direktori akhir

```text
voice_shifter_v2/
├── main.py, app.py
├── config/                      CONFIG_*.py dan profil JSON
├── src/
│   ├── core/                    CORE_*.py
│   ├── input/                   AUDIO_*.py
│   ├── output/                  AUDIO_FileExport.py dan GUI_AudioPlayer.py
│   ├── ui/                      GUI_*.py, CORE_Controllers.py, WORKER_AudioProcessing.py
│   ├── pipeline/                CORE_AudioPipeline.py
│   ├── processing/              DSP_*.py, VC_SeedVC.py, AUDIO_*.py
│   └── analysis/                ANALYSIS_*.py untuk fitur aplikasi
├── experiments/
│   ├── shared/                  analisis Hilbert dan fitur referensi
│   └── v2_1_1/                  eksperimen yang dapat direproduksi
├── scripts/                     CLI model, penyiapan, dan analisis
├── runtime/seedvc/              upstream, interpreter, bobot, dan cache
├── assets/, data/, notebooks/
├── tests/
├── backup/
└── docs/                        laporan audit, inventaris, peta rename, dan bukti
```

## I. Isu yang tersisa

- Qt Multimedia di Windows masih sempat menahan WAV pratinjau saat penutupan. Log uji Furina dan Lumine mencatat Windows Error 32 saat pembersihan file. Keduanya selesai dan ekspor tersimpan.
- Metadata dependensi DNS64 masih perlu dirapikan agar pemeriksaan paket pada instalasi bersih lulus.
- Arsip wheel, file staging unduhan, dan checkpoint upstream dipertahankan. Evaluasi penghematan penyimpanan perlu memastikan set yang dibutuhkan untuk pemasangan ulang offline.
- Kualitas teriakan Furina dan pemisahan efek yang tumpang tindih dengan dialog merupakan masalah kualitas audio yang sudah tercatat pada [riwayat eksperimen](../reportt.md).
- Path Python internal berubah. Skrip eksternal yang mengimpor nama modul lama memerlukan penyesuaian.

## J. Penilaian akhir

Codebase sudah lebih konsisten dan layak masuk tahap finalisasi internal. Bukti yang tersedia mencakup suite otomatis, kesamaan hasil DSP, GUI native, rekaman mikrofon, serta ekspor Seed‑VC dan Hybrid melalui model lokal. Untuk rilis yang harus bisa dipasang dari awal, verifikasi provisioning dan dependensi DNS64 masih menjadi pekerjaan terbuka.
