# L0 AUDIT V2.1.1: VoiceShift

**Tanggal:** 3 Desember 2026
**Proyek:** `D:\voice_shifter_v2`
**Kontrak acuan:** `KONTRAK_KERJA_VOICESHIFT_V2.1.1.md`
**Status:** L0 selesai, menunggu persetujuan sebelum perubahan pipeline inti.

## 1. Ringkasan

VoiceShift adalah aplikasi desktop native PySide6 untuk transformasi karakter suara dengan DSP. V1 dibekukan pada G1 sampai G10 ACCEPTED. V2 menambahkan formant, tilt, kompresi, target F0, dan dua preset karakter. V2.1.1 meminta pendekatan Adaptive DSP yang mengubah parameter menurut waktu dan frekuensi, bukan pitch shift seragam atau EQ statis.

Audit ini tidak mengubah kode pipeline. Temuan utama:

1. Pipeline saat ini sudah memisahkan preprocessing, pitch, spectral envelope, EQ, dynamics, dan finalisasi.
2. Transformasi masih global per file: pitch global atau target F0 global, EQ statis 5 band, envelope cepstral global, kompresi statis.
3. Belum ada modul filter bank, Hilbert envelope, time-varying spectral gain, atau F0 contour mapping.
4. Judul aplikasi belum sesuai kontrak: `APP_NAME` masih "VoiceShift V2" dan tagline masih memuat frasa "eksperimen formant".
5. Test suite berjumlah 232 kasus. Pada run penuh, 231 lulus dan 1 test playback FLAC gagal. Test yang sama lulus saat dijalankan sendiri. Ini isu flaky Qt Multimedia yang sudah tercatat, bukan regresi DSP.
6. `pyworld 0.3.5` terpasang saat persiapan kontrak V2.1, tetapi belum dipakai oleh V2.1.1.

## 2. Checkpoint dan status fitur

| Item | Status | Bukti |
|---|---|---|
| V1 G1 sampai G10 | ACCEPTED, beku | `D:\voice_character_transform\docs\testing_report.md` |
| V2 F1 formant | IMPLEMENTED + TESTED | `src/processing/DSP_SpectralEnvelope.py` |
| V2 F2 timbre tilt | IMPLEMENTED + TESTED | `src/processing/DSP_SpectralEnvelope.py` |
| V2 F3 dynamics | IMPLEMENTED + TESTED | `src/processing/DSP_Dynamics.py` |
| V2 F4 target F0, preset, GUI | IMPLEMENTED + TESTED | `src/ui/GUI_TransformControls.py`, `config/CONFIG_BuiltinPresets.py` |
| Listening test | BELUM | hanya pemilik yang dapat menilai |
| Dataset | 43 file audio, manifest tersedia | `data/derived/referensi_analysis/manifest.json` |
| Notebook V2 | 13 bagian, 23 sel kode, 0 error | `notebooks/voice_reference_character_analysis.ipynb` |
| Preset bawaan | Lumine dan Furina | `config/CONFIG_BuiltinPresets.py` |
| Test suite | 232 kasus | `tests/` |

Status gate V2.1.1: L0 selesai, L1 sampai L6 belum dimulai.

## 3. Struktur proyek

```text
app.py, main.py              entry point dan smoke test
config/
  settings.py                batas parameter, nama aplikasi, tagline
  presets.py                 preset Lumine dan Furina
src/
  core/                      AudioData, Preset, errors
  input/                     loader file dan mikrofon
  processing/                preprocessing, pitch, spectral_envelope, formant,
                             timbre, dynamics, equalizer, noise_reduction,
                             postprocess
  pipeline/                  process_audio
  analysis/                  fft, spectrogram, pitch_analysis, voice_features,
                             waveform
  output/                    AudioPlayer, ekspor WAV/FLAC
  ui/                        main_window, layout, components, callbacks,
                             visualization
scripts/                     decode dataset, ekstraksi fitur, notebook, eksperimen V2
tests/                       23 berkas, 232 kasus
docs/                        audit, dataset, DSP mapping, preset, laporan
notebooks/                   notebook analisis V2
data/
  input/referensi/           dataset asli, read-only
  derived/                   hasil decode dan fitur
  output/                    hasil eksperimen V2
experiments/v2_1_1/          folder kerja V2.1.1 (baru, masih kosong)
```

## 4. Pipeline aktual

Urutan di `src/pipeline/CORE_AudioPipeline.py`:

```text
validasi file
  -> AudioData float32, mono atau stereo
  -> preprocessing:
       DC removal, noise reduction opsional, cek silence, headroom -6 dBFS
  -> pitch:
       manual: librosa phase vocoder, integer -12 sampai +12 st
       target F0: YIN 20 detik, semitone float, clamp -18 sampai +18 st
  -> spectral envelope:
       formant_ratio relatif sumber
       beta efektif = formant_ratio / pitch_ratio
       cepstral envelope, frequency warping, tilt, residual harmonik, ISTFT
       blok 30 detik, overlap 2 detik, crossfade 1 detik untuk file > 60 detik
  -> EQ 5 band statis, brightness, HPF 80 Hz
  -> kompresor feed-forward, stereo-linked, attack 10 ms, release 120 ms
  -> finalize_output: peak -1 dBFS, clamp, validasi
  -> preview dan ekspor
```

Modul utama:

| Modul | Fungsi | Sifat |
|---|---|---|
| `src/processing/DSP_PitchShift.py` | phase vocoder dan target F0 | global per file |
| `src/processing/DSP_SpectralEnvelope.py` | cepstral envelope, warping, tilt | global per frame, tanpa adaptasi statistik target |
| `src/processing/DSP_Equalizer.py` | 5 band peaking, shelf, HPF | statis sepanjang file |
| `src/processing/DSP_Dynamics.py` | kompresor | statis, amount 0 sampai 1 |
| `src/processing/AUDIO_Preprocessing.py` | DC, headroom, NR | opsional |
| `experiments/shared/ANALYSIS_ReferenceFeatures.py` | F0, HNR, LTAS, formant LPC, dinamika, prosodi | analisis, belum dipakai untuk transformasi adaptif |

## 5. Bagian yang sudah berfungsi

1. Pemisahan lapisan UI, pipeline, processing, analysis, dan output cukup jelas.
2. Kontrak `AudioData` konsisten: float32, shape `(n_samples, n_channels)`, validasi NaN dan Inf.
3. Pemrosesan berat berjalan di `DspWorker(QThread)`, UI tidak diblokir.
4. Perubahan parameter menandai hasil lama sebagai stale.
5. Preview dan ekspor memakai hasil proses yang sama.
6. Validasi output, normalisasi peak, dan penanganan clipping sudah ada.
7. Preset Lumine dan Furina dapat dipilih, disimpan, dan dimuat.
8. Dataset asli tidak diubah. Semua turunan disimpan di `data/derived/`.
9. Notebook V2 sudah reproducible dan menyimpan output nyata.
10. Test DSP dasar, pipeline, preset, dan UI tersedia.

## 6. Temuan awal: sumber potensial suara tidak natural

Bagian ini berisi hipotesis yang harus diuji, bukan kesimpulan.

| # | Temuan | Bukti awal | Dampak yang mungkin |
|---|---|---|---|
| 1 | Pitch masih global atau seragam | `shift_pitch` dan `shift_pitch_to_target` memakai satu faktor untuk seluruh file | intonasi sumber ikut berubah secara seragam, terdengar kaku |
| 2 | EQ statis | `apply_eq` memakai gain tetap untuk semua frame | konsonan dan vokal mendapat warna yang sama, detail fonem hilang |
| 3 | Envelope global | `shape_spectral_envelope` memakai beta dan tilt tetap | karakter resonansi tidak mengikuti perubahan fonem |
| 4 | Belum ada pemisahan voiced dan unvoiced pada transformasi | pitch tracker hanya dipakai untuk target F0 | konsonan bisa ikut terproses dan terdengar smear |
| 5 | Belum ada smoothing parameter adaptif | hanya crossfade antar blok | perubahan gain berpotensi klik atau pumping jika dibuat adaptif |
| 6 | Artefak phase vocoder pada shift ekstrem | clamp +18 st pada file F0 rendah | kualitas menurun pada shift besar |
| 7 | Kompresi statis | amount tetap untuk seluruh file | dinamika ucapan tidak mengikuti konteks |

Belum dapat dipastikan tanpa listening test:

- Apakah penyebab dominan adalah pitch, envelope, EQ, atau artefak phase vocoder.
- Apakah formant LPC cukup akurat untuk evaluasi.
- Apakah intelligibility turun pada shift besar.
- Apakah dataset referensi memiliki konten fonetik yang sebanding.

## 7. Dataset

Lokasi: `D:\voice_shifter_v2\data\input\referensi`.

| Kategori | Jumlah audio | Format | Sample rate | Channel |
|---|---:|---|---:|---:|
| Lumine | 6 | WAV | 48 kHz | mono |
| Furina | 11 | WAV | 48 kHz | mono |
| Suara sumber | 26 | M4A dan WAV turunan | 48 kHz | mono |
| Total | 43 | campuran | 48 kHz | mono |

Catatan:

1. Terdapat 44 file di folder asli, termasuk satu arsip ZIP bersarang yang tidak diproses.
2. Total durasi audio sekitar 557.8 detik.
3. Tidak ada clipping. Satu file sumber memiliki peak +0.13 dBFS.
4. `gpt.m4a` dan `sdgs.m4a` tidak dapat diklasifikasikan dari konten, sehingga tetap berada di kategori sumber dengan catatan.
5. File asli tidak diubah. Decode dan analisis dilakukan pada salinan di `data/derived/referensi_analysis/`.
6. Perbedaan konten fonetik antar kategori membatasi perbandingan spektrum langsung.

## 8. Environment dan dependency

| Komponen | Versi |
|---|---|
| Python | 3.11.6 |
| NumPy | 2.2.6 |
| SciPy | 1.17.1 |
| librosa | 0.11.0 |
| soundfile | 0.14.0 |
| sounddevice | 0.5.6 |
| Matplotlib | 3.11.2 |
| PySide6 | 6.12.0 |
| pytest | 9.2.0 |
| pyworld | 0.3.5, terpasang, belum dipakai V2.1.1 |

Catatan dependency:

1. `pyworld` diinstal saat persiapan kontrak V2.1. V2.1.1 tidak mewajibkan WORLD, sehingga statusnya perlu diputuskan.
2. Tidak ada dependency ML, cloud, atau API eksternal.
3. `nbconvert` dan `ipykernel` hanya untuk eksekusi notebook, bukan runtime aplikasi.

## 9. Pengujian

| Pemeriksaan | Hasil |
|---|---|
| `pytest --collect-only` | 232 kasus |
| Run penuh pertama | 231 lulus, 1 gagal |
| Run penuh kedua | 231 lulus, 1 gagal |
| Test FLAC dijalankan sendiri | lulus |
| Smoke test GUI | exit 0, screenshot `docs/evidence/l0_smoke.png` |
| Import aplikasi | berhasil |

Test yang gagal: `tests/test_player_formats.py::test_playback_formats[FLAC-.flac]`. Assertion memeriksa posisi pemutaran lebih dari 200 ms. Kegagalan hanya muncul saat suite penuh, konsisten dengan isu timing Qt Multimedia yang sudah tercatat di `docs/known_issues.md` nomor 50. Tidak ada test DSP yang gagal.

## 10. Ketidaksesuaian judul aplikasi

Kontrak V2.1.1 menetapkan:

- Nama: `VoiceShift`
- Subjudul: `Transformasi Karakter Suara Berbasis DSP`

Kondisi aktual:

- `config/CONFIG_Settings.py` baris 7: `APP_NAME = "VoiceShift V2"`.
- `config/CONFIG_Settings.py` baris 8: tagline masih memuat frasa "eksperimen formant" dan karakter em dash.
- `src/ui/GUI_MainWindow.py` memakai `APP_NAME` untuk judul window dan label header.

Perubahan ini belum dilakukan karena L0 melarang perubahan kode sebelum persetujuan.

## 11. Risiko dan blocker

| # | Risiko | Dampak | Rencana |
|---|---|---|---|
| 1 | Tidak ada repository git dengan commit | rollback sulit | buat backup folder `src`, `config`, `tests` sebelum L4 |
| 2 | Test FLAC flaky | suite penuh tidak selalu hijau | catat sebagai isu Qt, jalankan ulang test terpisah |
| 3 | Listening test belum ada | naturalness dan intelligibility belum terbukti | sediakan A/B, minta penilaian pemilik |
| 4 | Formant LPC tidak presisi | evaluasi resonansi bisa bias | gunakan sebagai indikator arah, bukan ground truth |
| 5 | Dataset M4A berasal dari video | noise dan bandwidth bervariasi | catat di manifest, pilih segmen bersih |
| 6 | pyworld tidak terpakai | dependency tambahan | putuskan apakah dipertahankan atau dihapus |
| 7 | Perbedaan konten fonetik | perbandingan spektrum tidak adil | prioritaskan segmen ucapan yang sebanding |

## 12. Rencana V2.1.1

### L1: Audit dataset dan notebook

1. Buat manifest dataset lengkap dalam CSV dan JSON.
2. Tambahkan QC: format, sample rate, channel, durasi, peak, RMS, DC, clipping, silence, noise, musik, reverb.
3. Segmentasi speech dan silence, voiced dan unvoiced.
4. Buat notebook `notebooks/voice_characteristic_analysis_v2_1_1.ipynb`.
5. Isi analisis dasar, pitch, prosodi, spectral envelope, filter bank dan Hilbert, ringkasan karakteristik.
6. Simpan grafik dan tabel di `experiments/v2_1_1/analysis/`.

Gate L1: tampilkan hasil analisis dan rekomendasi eksperimen.

### L2: Eksperimen DSP terisolasi

1. Eksperimen B: STFT adaptive gain dibanding EQ statis.
2. Eksperimen C: filter bank dan Hilbert envelope, mentah dan smoothed.
3. Eksperimen D: spectral envelope mapping dengan LPC, LSF, atau cepstral.
4. Eksperimen E: frequency warping terkendali.
5. Eksperimen F: F0 contour mapping, bukan global shift.
6. Eksperimen G: temporal dan frequency smoothing.
7. Eksperimen H: kombinasi hanya setelah metode individual lulus.

Setiap eksperimen menyimpan konfigurasi, input, output audio, grafik, artefak, metrik, dan keputusan.

Gate L2: ajukan metode yang layak diintegrasikan beserta bukti.

### L3: Desain integrasi

1. Tentukan modul yang berubah dan antarmuka input-output.
2. Pastikan pipeline lama dapat dipulihkan.
3. Rencanakan parameter UI dan label experimental.
4. Minta persetujuan sebelum mengubah pipeline utama.

Gate L3: persetujuan desain integrasi.

### L4: Integrasi bertahap

1. Integrasikan satu komponen per perubahan.
2. Jalankan test setelah setiap perubahan.
3. Pertahankan baseline dan opsi rollback.
4. Ubah judul dan tagline sesuai kontrak.

### L5: Regression testing

1. Input file dan mikrofon jika tersedia.
2. Preview, export, perubahan parameter, stale state.
3. Silence, noise, clipping, file tidak valid.
4. Kestabilan GUI dan worker.
5. Test preset kandidat.

### L6: Evaluasi final dan dokumentasi

1. Bandingkan baseline dan hasil akhir.
2. Sajikan grafik, konfigurasi, dan audio A/B.
3. Dokumentasikan keterbatasan dan rekomendasi.
4. Perbarui checkpoint dan changelog.

## 13. Hal yang membutuhkan persetujuan

1. Persetujuan L0 untuk melanjutkan ke L1.
2. Keputusan status `pyworld`: dipertahankan sebagai dependency eksperimen atau dihapus.
3. Persetujuan perubahan judul dan tagline aplikasi. Perubahan ini kecil dan tidak menyentuh pipeline, tetapi tetap menunggu L0.
4. Konfirmasi bahwa eksperimen B sampai G dikerjakan semua, atau ada prioritas tertentu.

## 14. File yang diperiksa

- `checkpoint.md`
- `README.md`
- `docs/architecture.md`
- `docs/v2_roadmap.md`
- `docs/v2_audit.md`
- `docs/v2_dataset_summary.md`
- `docs/v2_dsp_mapping.md`
- `docs/v2_presets.md`
- `docs/v2_experiment_report.md`
- `docs/v2_testing_report.md`
- `docs/known_issues.md`
- `docs/development_log.md`
- `config/CONFIG_Settings.py`
- `config/CONFIG_BuiltinPresets.py`
- `src/pipeline/CORE_AudioPipeline.py`
- `src/processing/*.py`
- `src/analysis/*.py`
- `src/ui/GUI_MainWindow.py`
- `src/ui/GUI_TransformControls.py`
- `tests/`
- `data/derived/referensi_analysis/manifest.json`

## 15. File yang dibuat atau diubah

Dibuat:

- `experiments/v2_1_1/reports/L0_AUDIT.md`
- folder `experiments/v2_1_1/`

Diubah:

- tidak ada file kode atau dataset.

## 16. Kesimpulan

Fondasi aplikasi cukup sehat untuk dilanjutkan. Pipeline sudah terpisah dan teruji, tetapi transformasi masih global dan statis. V2.1.1 perlu membuktikan apakah adaptive gain, filter bank dan Hilbert envelope, envelope mapping, frequency warping, F0 contour mapping, dan smoothing benar-benar meningkatkan karakter suara tanpa merusak naturalness dan intelligibility. Belum ada klaim keberhasilan sebelum eksperimen dan listening test selesai.

## 17. Addendum setelah persetujuan L0 (3 Desember 2026)

Perubahan yang dilakukan setelah L0 disetujui:

1. `config/CONFIG_Settings.py`: `APP_NAME` menjadi `VoiceShift`, `APP_TAGLINE` menjadi `Transformasi Karakter Suara Berbasis DSP`.
2. `app.py` dan `main.py`: seluruh teks `VoiceShift V2` diganti menjadi `VoiceShift`.
3. `src/ui/GUI_TransformControls.py`: placeholder preset diganti dari karakter em dash menjadi `Pilih preset`.
4. `src/ui/CORE_Controllers.py`: label F0 tanpa suara menjadi `Tidak terdeteksi`, dan status stale menjadi `Parameter berubah, proses ulang`.
5. `pyworld 0.3.5` dihapus dari venv karena V2.1.1 tidak memerlukannya.
6. Smoke test GUI exit 0. Test UI terkait lulus 49 kasus.

Tidak ada perubahan pada pipeline DSP pada addendum ini.
