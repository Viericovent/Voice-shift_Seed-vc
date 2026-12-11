# VoiceShift V2

Repositori ini memuat kode aplikasi, konfigurasi preset, pengujian, dan dokumentasi. Dataset audio, rekaman referensi, hasil konversi, lingkungan Python lokal, serta runtime dan bobot model disimpan terpisah. Mode Seed-VC V2 dan Hybrid memerlukan runtime dan klip referensi karakter di komputer yang menjalankan aplikasi. Rekaman contoh yang disebut dalam laporan eksperimen juga disimpan secara lokal.

Cabang eksperimen dari VoiceShift V1. Aplikasi desktop untuk transformasi karakter suara berbasis Digital Signal Processing, offline dan native.

**Status:** V2: F1 formant, F2 timbre, F3 dynamics, dan F4 preset/GUI **IMPLEMENTED + TESTED**. V2.1.1 L4 adaptive B2 **IMPLEMENTED + TESTED**, L5 regression **PASS WITH LIMITATIONS**, L6 evaluasi final **DISETUJUI** (286 test). V2.1.1 dinyatakan selesai; acceptance kualitas subjektif menunggu listening test pemilik pada 6 pasangan A/B. V1 di `D:\voice_character_transform` tetap menjadi versi final yang sudah **G10 ACCEPTED** dan tidak diubah.

## Hubungan dengan V1

| | V1 (`voice_character_transform`) | V2 (`voice_shifter_v2`) |
|---|---|---|
| Status | Final, G10 ACCEPTED | Eksperimen lanjutan |
| Fitur | Pitch, EQ, brightness, HPF, preset, ekspor | V1 + formant, tilt timbre, kompresi, target F0, preset karakter, adaptive B2 |
| Kode | Beku, tidak diubah lagi | Dikembangkan |
| Dokumen | `docs/testing_report.md` | Dokumen sendiri, diperbarui per fase |

Rencana fase dan kriteria penerimaan: `docs/v2_roadmap.md`.
Ringkasan status, kendala, dan langkah lanjutan: `checkpoint.md`.

## Fitur saat ini

Semua fitur V1 ikut tersalin dan tetap berjalan:

- Buka file WAV/FLAC/OGG dan drag-and-drop.
- Validasi format, ukuran, durasi, kanal, dan file rusak.
- Metadata: nama, durasi, sample rate, kanal, sumber.
- Rekaman mikrofon 48 kHz mono dengan pilihan device.
- Pause/resume rekaman, batas 5 menit, indikator level.
- Preview rekaman, retake, discard, confirm.
- Playback dengan play/pause dan seek.
- Preprocessing internal: DC offset removal, cek silence, headroom −6 dBFS, noise reduction spectral gate opsional.
- Visualisasi: waveform, FFT, spectrogram, dan tab perbandingan asli/hasil.
- Pitch shifting −12…+12 semitone di worker thread, hasil dapat diputar dan dibandingkan.
- EQ 5 band (80/250/1k/4k/12k Hz), brightness −6…+6 dB, dan HPF 80 Hz.
- Preset bawaan hanya **Lumine** dan **Furina**; preset lama telah dihapus.
- Panel Karakter: formant 0.80–1.25×, tilt ±6 dB/okt, kompresi 0–100%, target F0 80–450 Hz.
- Mode target F0 otomatis: F0 input diukur, pitch dihitung, dibatasi ±18 st.
- Simpan dan hapus preset kustom di `config/user_presets.json`.
- Normalisasi output ke −1 dBFS dan ekspor WAV/FLAC 16-bit dari panel Transformasi.
- Perubahan parameter menandai hasil sebagai kedaluwarsa (perlu proses ulang).

## Offline

Aplikasi berjalan tanpa internet setelah dependency terpasang. Tidak ada browser, localhost, server, atau pengiriman audio ke layanan luar. Audit: `docs/testing_report.md` §12.1.

## Teknologi

- Python 3.11.6
- PySide6 (GUI, QtMultimedia)
- NumPy, SciPy, Librosa, SoundFile, SoundDevice, Matplotlib
- pytest

## Instalasi

```bash
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Menjalankan

```bash
python main.py
```

`main.py` adalah peluncur tunggal: seluruh fitur (input, preprocessing, pitch, EQ, preset, visualisasi, ekspor) terbuka dalam satu jendela. Skrip ini otomatis memakai interpreter `.venv`, jadi tetap benar walau dipanggil dengan `python` global atau `py main.py`.

Alternatif tanpa peluncur:

```bash
.venv\Scripts\python.exe app.py
```

### Pisahkan Vokal

Centang **Ubah vokal saja** sebelum menekan **Proses**. Hybrid Demucs memisahkan
vokal secara lokal. Opsi **Fokus dialog** memakai DNS64 untuk menyaring
sisa bunyi non-dialog dari stem tersebut.
DSP atau Seed-VC memproses stem dialog, lalu aplikasi
menggabungkannya kembali dengan audio latar. Rekaman dengan penutur bertumpuk
dapat menghasilkan pemisahan yang kurang bersih.

Jika bobot pemisah belum tersedia, jalankan PowerShell dari folder proyek
setelah runtime Seed-VC terpasang:

```powershell
$env:TORCH_HOME = Join-Path (Get-Location) 'runtime/seedvc/cache/torch'
& '.\runtime\seedvc\venv\Scripts\python.exe' -c "import torchaudio; torchaudio.pipelines.HDEMUCS_HIGH_MUSDB.get_model()"
& '.\runtime\seedvc\venv\Scripts\python.exe' -m pip install --no-deps denoiser==0.1.5
& '.\runtime\seedvc\venv\Scripts\python.exe' -c "from denoiser.pretrained import dns64; dns64()"
```

### Konversi karakter dengan Seed-VC V2

Buka rekaman atau konfirmasi rekaman mikrofon. Di panel **Transformasi**, pilih
**Seed-VC V2 · Furina** atau **Seed-VC V2 · Lumine**, lalu klik **Proses**.
Mode ini menggunakan ucapan asli dan satu cuplikan dialog referensi per
karakter. Model mengubah warna suara melalui konversi timbre lokal. Hasil
mono 22.050 Hz bisa dibandingkan, diputar, dan diekspor ke WAV atau FLAC.
Menu **DSP · preset dan kontrol manual** membuka kembali kontrol DSP.

Pilih **Hybrid · Furina** atau **Hybrid · Lumine** untuk menjalankan Seed-VC
dan meredam desis setelah sintesis. Hybrid hanya meredam pita frekuensi tinggi
saat energinya menonjol, dengan reduksi maksimum 3 dB sebelum normalisasi.
Noise Reduction tetap opsional pada input. Hybrid memakai model dan
referensi yang sama dengan mode Seed-VC V2.

Runtime model dimuat saat Proses dan dilepas sesudah tiap konversi. Bobot model,
PyTorch, dan cache berada di `runtime/seedvc/`, terpisah dari `.venv` GUI.
Unduhan hanya diperlukan ketika menyiapkan runtime. Untuk menyiapkan ulang di
Windows dengan Python 3.11 dan GPU NVIDIA yang kompatibel, dari akar proyek:

```powershell
git clone https://github.com/Plachtaa/seed-vc.git runtime/seedvc/upstream
git -C runtime/seedvc/upstream checkout 51383efd921027683c89e5348211d93ff12ac2a8
py -3.11 -m venv runtime/seedvc/venv
$seedPython = ".\runtime\seedvc\venv\Scripts\python.exe"
& $seedPython -m pip install torch==2.5.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cu121
& $seedPython -m pip install -r scripts/requirements-seedvc.txt
& $seedPython scripts/download_seedvc.py
```

Smoke test (membuka window, menyimpan screenshot, menutup sendiri):

```bash
python main.py --smoke-test
```

## Struktur

```text
main.py             peluncur tunggal (python main.py)
app.py              entry point aplikasi
config/             konstanta dan preset
src/core/           model data
src/input/          loader, validator, mikrofon
src/processing/     modul DSP
src/analysis/       waveform, FFT, spectrogram
src/pipeline/       orkestrasi DSP
src/output/         ekspor dan playback
src/ui/             window, komponen, worker
assets/             ikon dan stylesheet
data/               input, output, temp
tests/              unit test
docs/               arsitektur, log, laporan uji
```

## Batasan saat ini

- Kualitas subjektif (artefak, kewajaran formant, pumping) belum dinilai; file uji tersedia di `data/output/eksperimen_v2/`.
- Formant LPC hanya indikator arah, bukan pencocokan presisi.
- File F0 sangat rendah tidak mencapai target 320–322 Hz karena shift dibatasi ±18 st.
- Dynamic range referensi (20–29 dB) tidak dikejar penuh; kompresi dibatasi agar tidak pumping.
- Ekspor hanya 16-bit, tanpa metadata.
- Noise Reduction adalah pengaturan input terpisah dari preset karakter.
- Nilai preset dibulatkan ke 1 dB (EQ) dan 0,5 dB (brightness) saat diterapkan.
- Belum ada kurva respons EQ; penyetelan berdasarkan dengar.
- Noise Reduction tersedia di panel Transformasi untuk DSP dan Seed-VC. Pilih
  Mati, Ringan, Sedang, atau Kuat sebelum menekan Proses. Mode bawaan Mati.
  Spectral gate dapat memperlambat pemrosesan file panjang.
- Klik Proses pertama lebih lambat (3–4 s untuk audio 3 s) karena kompilasi JIT numba.
- Hasil proses disimpan sementara di `data/temp` dan dibersihkan saat aplikasi dibuka berikutnya.
- Format M4A/AAC tidak didukung loader aplikasi; dataset dianalisis lewat skrip decode Qt ke WAV.
- MP3 belum diuji.
- Belum ada packaging executable (di luar scope kontrak).
- Panel kiri (input + transformasi) dapat digulir vertikal; ukuran minimum jendela 1120×640.

## Dokumentasi

- `docs/v2_audit.md`: audit awal dan keputusan
- `docs/v2_dataset_summary.md`: ringkasan 43 file referensi
- `docs/v2_dsp_mapping.md`: pemetaan analisis ke parameter DSP
- `docs/v2_presets.md`: preset Lumine/Furina
- `docs/v2_experiment_report.md`: eksperimen 3 file × 3 preset
- `docs/v2_testing_report.md`: laporan uji V2 (232 test)
- `experiments/v2_1_1/reports/L0_AUDIT.md`: audit dan baseline V2.1.1
- `experiments/v2_1_1/reports/L1_ANALYSIS.md`: analisis dataset dan notebook V2.1.1
- `experiments/v2_1_1/reports/L2_EXPERIMENTS.md`: eksperimen DSP B, B2, C, dan F
- `experiments/v2_1_1/reports/L2_D_E_G.md`: eksperimen DSP D, E, dan G
- `experiments/v2_1_1/reports/LISTENING_GUIDE.md`: panduan listening A/B V2.1.1
- `experiments/v2_1_1/reports/L4_INTEGRATION.md`: laporan integrasi adaptive B2 dan 18 file eksperimen
- `experiments/v2_1_1/reports/L5_REGRESSION.md`: laporan regression test setelah integrasi adaptive
- `experiments/v2_1_1/reports/L6_FINAL_EVALUATION.md`: evaluasi final, paket A/B, dan rekomendasi V2.2
- `experiments/v2_1_1/reports/L6_LISTENING_SHEET.csv`: lembar penilaian A/B buta
- `experiments/v2_1_1/reports/L6_ANSWER_KEY.csv`: kunci jawaban, buka setelah penilaian selesai
- `notebooks/voice_characteristic_analysis_v2_1_1.ipynb`: notebook analisis V2.1.1
- `notebooks/voice_reference_character_analysis.ipynb`: analisis 13 bagian
- `docs/architecture.md`: arsitektur L0/G1
- `docs/development_log.md`: jejak pengembangan
- `docs/testing_report.md`: bukti pengujian V1
