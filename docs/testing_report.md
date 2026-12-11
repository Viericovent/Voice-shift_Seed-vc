# Laporan Pengujian — VoiceShift

**Tanggal:** 25 November 2026
**Kontrak:** v1.1.0
**Status keseluruhan:** L0–L9 selesai; G1–G10 diterima pemilik proyek (G10: 25 November 2026)

---

## 1. Lingkungan uji

| Item | Nilai |
|---|---|
| OS | Windows 11 Pro |
| Python | 3.11.6 (`D:\voice_character_transform\.venv`) |
| PySide6 | 6.12.0 (Qt 6.12.0) |
| NumPy | 2.2.6 |
| SciPy | 1.17.1 |
| Librosa | 0.11.0 |
| SoundFile | 0.14.0 |
| SoundDevice | 0.5.6 |
| Matplotlib | 3.11.2 |
| pytest | 9.2.0 |
| Platform plugin Qt | `windows` (native, bukan offscreen) |

Pin lengkap: `requirements.txt`; lock transitif: `requirements.lock.txt`.

---

## 2. Ringkasan gate

| Gate | Nama | Status | Catatan |
|---|---|---|---|
| G1 | Architecture Approval | LULUS | Disetujui pemilik, alur B |
| G2 | Environment Check | DITERIMA | Bukti di §3 |
| G3 | Input Validation | DITERIMA | Bukti di §4 |
| G4 | Preprocessing Integrity | DITERIMA | Bukti di §5 |
| G5 | Analysis Verification | DITERIMA | Bukti di §6 |
| G6 | Pitch Processing Test | DITERIMA | Bukti di §7; uji mendengar diserahkan ke pemilik |
| G7 | Tonal Integrity | DITERIMA | Bukti di §8 |
| G8 | Output Integrity | DITERIMA | Bukti di §10 |
| G9 | Application Integration | DITERIMA | Bukti di §11 |
| G10 | Final Acceptance | DITERIMA | Bukti di §12, penutupan §12.7 |

---

## 3. G2 — Environment Check

### 3.1 Kriteria

- Entry point dapat dijalankan.
- Seluruh dependency dapat di-import.
- Window desktop native terbuka tanpa browser/localhost/web server.
- Window dapat ditutup normal.
- Tidak ada proses tertinggal.

### 3.2 Perintah dan hasil

| Perintah | Hasil |
|---|---|
| `.venv\Scripts\python.exe -m pytest -q` | `11 passed in 1.38s` |
| `.venv\Scripts\python.exe app.py --smoke-test` | `screenshot=ok`, `exit_code=0`, proses berakhir |
| Cek `platformName()` | `windows` |
| `Get-CimInstance Win32_Process` setelah keluar | tidak ada `python.exe`/`pythonw.exe` tersisa |
| Uji runtime: `librosa.effects.pitch_shift` +2 st pada sinus 440 Hz | shape tetap 11025, durasi tidak berubah |
| Uji runtime: `scipy.signal.butter` + `sosfilt` | shape 11025, semua nilai finite |
| Uji runtime: SoundFile tulis/baca WAV PCM_16 | roundtrip 11025 sampel, SR 22050 |
| `sounddevice.query_devices()` | 58 device terdeteksi; default input 1, output 5 |
| `pip check` | `No broken requirements found` |

### 3.3 Bukti

- `docs/evidence/g2_window.png` — tangkapan window 1280×800, judul VoiceShift, tagline, status Idle.
- Log perintah pada sesi pengujian.
- `tests/test_environment.py` — 11 assertion/parametrization.

### 3.4 Status fitur

| Fitur | IMPLEMENTED | TESTED | ACCEPTED |
|---|---|---|---|
| Entry point `app.py` | Ya | Ya (smoke test, exit 0) | Menunggu G2 |
| Window desktop kosong | Ya | Ya (render + screenshot + plugin `windows`) | Menunggu G2 |
| Stylesheet tema gelap | Ya | Ya (terlihat pada screenshot) | Menunggu G2 |
| Struktur folder | Ya | Ya (inspeksi) | Menunggu G2 |
| Dependency terpasang | Ya | Ya (import + pytest) | Menunggu G2 |
| Fitur DSP | Tidak | Tidak | Tidak |

### 3.5 Kendala

1. Instalasi dependency memakan 14 menit 28 detik karena kecepatan unduh ±800 KB/s. Bukan kegagalan, tetapi perlu dicatat untuk reproduksi.
2. Muncul peringatan `qt.gui.icc: fromIccProfile: Failed to parse description` saat startup. Non-fatal; window tetap tampil dan aplikasi keluar normal.
3. Versi terpasang lebih baru dari batas minimum rencana: PySide6 6.12.0, pytest 9.2.0. Tidak ada konflik import.
4. `requests`, `urllib3`, `charset_normalizer`, `idna`, `certifi` masuk sebagai dependency transitif (pooch/librosa), bukan dipakai kode aplikasi. Relevan untuk audit offline L9 dan akan dicatat di `known_issues.md`.

### 3.6 Reproduksi

```bash
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe app.py --smoke-test
```

---

## 4. G3 — Input Validation

### 4.1 Kriteria

- Upload file dan drag-and-drop berfungsi.
- Mikrofon dapat merekam, pause/resume, stop, preview.
- Retake, discard, dan confirm berfungsi.
- Validasi menolak file kosong, rusak, format salah, terlalu besar, terlalu panjang.
- Metadata audio tampil.
- File dan rekaman menghasilkan `AudioData` yang sama.
- Device tidak tersedia ditangani tanpa crash.

### 4.2 Perintah dan hasil

| Pemeriksaan | Hasil |
|---|---|
| `pytest -q` | `39 passed in 1.13s` |
| Rekaman nyata 3 detik (device default 1) | 2,99 s · 48.000 Hz · mono · peak 0,0313 (−30,1 dBFS) |
| Pause/resume (1 s rekam, 1 s pause, 1 s rekam) | durasi audio 2,0 s; waktu pause tidak ikut |
| Auto-stop (ambang diuji 1 s) | state otomatis `preview` |
| Playback file 3 s | `playing=True`, posisi 557 ms, durasi 3000 ms |
| Seek ke 2000 ms | posisi terbaca 2092 ms |
| Alur UI | `recording → preview → idle → recording → preview → recording → preview → ready` |
| Drag-and-drop (QDropEvent lokal) | state `ready`, `source_path` sesuai |
| Tanpa device input (simulasi) | combo kosong, tombol Rekam nonaktif |
| Pembersihan temp setelah close | hanya `.gitkeep` tersisa |
| Validasi file | 8 kasus: hilang, folder, kosong, ekstensi salah, ukuran, durasi, 3 kanal, NaN |

### 4.3 Bukti

- `docs/evidence/g3_window.png` — file termuat, metadata dan player tampil.
- `docs/evidence/g3_recording_preview.png` — state preview, tombol Ulangi/Buang/Gunakan aktif.
- `docs/evidence/g3_mic_capture.wav` — rekaman mikrofon nyata 2,99 s.
- `docs/evidence/g3_empty.png` — kondisi awal aplikasi.

### 4.4 Status fitur

| Fitur | IMPLEMENTED | TESTED | ACCEPTED |
|---|---|---|---|
| Buka file audio | Ya | Ya (via controller) | Menunggu G3 |
| Dialog file native | Ya | Belum diklik manual | Belum |
| Drag-and-drop | Ya | Ya (event sintetis) | Menunggu G3 |
| Validasi input | Ya | Ya (unit test) | Menunggu G3 |
| Metadata audio | Ya | Ya (screenshot) | Menunggu G3 |
| Rekaman mikrofon | Ya | Ya (rekaman nyata) | Menunggu G3 |
| Pause/resume rekaman | Ya | Ya | Menunggu G3 |
| Stop rekaman | Ya | Ya | Menunggu G3 |
| Preview rekaman | Ya | Ya (playback + seek) | Menunggu G3 |
| Retake / discard / confirm | Ya | Ya (alur UI) | Menunggu G3 |
| Pilihan device input | Ya | Default terpilih; ganti device belum diuji | Belum |
| Device tidak tersedia | Ya | Ya (simulasi tanpa device) | Menunggu G3 |
| Auto-stop 5 menit | Ya | Ya dengan ambang 1 s; 5 menit nyata belum | Sebagian |
| AudioData terpadu | Ya | Ya (file dan rekaman) | Menunggu G3 |

### 4.5 Kendala

1. QtMultimedia memakai backend FFmpeg bawaan Qt 6.12, bukan WMF. Playback berjalan, tetapi pemuatan file tetap lewat soundfile sehingga M4A/AAC masih tidak bisa dimuat.
2. Saat event loop diblokir `QTest.qWait`, PortAudio melaporkan `input overflow`. Tidak terjadi pada alur normal berbasis timer.
3. Menghapus file preview saat player masih memegang handle menyebabkan `WinError 32`. Diperbaiki dengan `AudioPlayer.clear()` sebelum unlink.
4. QMediaPlayer sempat memancarkan `Could not open file` tanpa sumber; sekarang diabaikan bila tidak ada sumber aktif.
5. 27 device input terdeteksi, termasuk device virtual (VB-Audio, DroidCam). Device default 1 (Microphone Array) dipakai.
6. Dialog file native dan drag dari Explorer belum diuji dengan mouse fisik; jalur kode sudah diuji lewat controller dan QDropEvent.

---

## 5. G4 — Preprocessing Integrity

### 5.1 Kriteria

- Format internal tetap float32 (n, kanal).
- Sample rate tidak berubah.
- Kanal dipertahankan (mono/stereo).
- Level output valid dan tidak silent.
- DC offset ditangani.
- Noise reduction bekerja dan tidak merusak sinyal utama.
- Input silent/NaN ditolak dengan pesan jelas.

### 5.2 Perintah dan hasil

| Pemeriksaan | Hasil |
|---|---|
| `pytest -q` | `54 passed in 4.98s` |
| Rekaman mikrofon 2,99 s | −30,1 dBFS → −6,0 dBFS; 48 kHz; mono; gain +24,1 dB |
| File demo stereo 3 s | −10,5 dBFS → −6,0 dBFS; 44,1 kHz; 2 kanal; gain +13,2 dB |
| DC offset | 0,2 pada sinyal uji → rata-rata < 1e-5 |
| Silence (peak 0) | `AudioValidationError` |
| Near-silence (1e-7) | `AudioValidationError` |
| NaN | `AudioValidationError` |
| Peak output | tepat −6,0 dBFS (toleransi 1e-4) |
| Stereo balance | rasio 2:1 sebelum dan sesudah tetap 2:1 |
| NR pada segmen noise-only | RMS turun >30% |
| NR pada segmen tone | korelasi dengan sinyal bersih > 0,9 |
| NR strength 0 | identitas (tidak mengubah sampel) |
| Sinyal < n_fft | tidak crash, tidak berubah |
| Input asli | tidak dimodifikasi in-place |
| NR 60 s mono 44,1 kHz | 3,06 s; output finite |

### 5.3 Bukti

- `docs/evidence/g4_mic_preprocessed.wav` — rekaman mikrofon setelah NR + headroom.
- `docs/evidence/g4_tone_preprocessed.wav` — file stereo setelah NR + headroom.
- `tests/test_preprocessing.py` — 15 kasus uji.

### 5.4 Status fitur

| Fitur | IMPLEMENTED | TESTED | ACCEPTED |
|---|---|---|---|
| Channel handling | Ya | Ya | Menunggu G4 |
| Sample rate dipertahankan | Ya | Ya | Menunggu G4 |
| DC offset removal | Ya | Ya | Menunggu G4 |
| Silence handling | Ya | Ya | Menunggu G4 |
| Headroom normalization | Ya | Ya | Menunggu G4 |
| Noise reduction spectral gate | Ya | Ya (kuantitatif) | Menunggu G4 |
| Kualitas NR subjektif | Ya | Belum didengar | Belum |
| Integrasi preprocessing ke UI | Belum | Belum | L8 |

### 5.5 Kendala

1. NR memakai spectral subtraction dengan floor, bukan model AI. Pada kekuatan tinggi dapat menimbulkan musical noise dan menumpulkan konsonan.
2. STFT dihitung untuk seluruh file. Pengukuran: 60 detik mono 44,1 kHz butuh 3,06 s; file 10 menit diperkirakan sekitar 30 s dan memori ratusan MB. NR default mati.
3. Headroom normalization menaikkan rekaman sangat pelan (contoh +24 dB), sehingga noise ikut naik bila NR tidak aktif.
4. Preprocessing belum terhubung ke tombol UI; modul baru dipanggil lewat kode dan uji. Integrasi di L8.
5. Penilaian subjektif kejernihan belum dilakukan; status kualitas NR = `BELUM_DIUJI` sampai pemilik mendengarkan.

---

## 6. G5 — Analysis Verification

### 6.1 Kriteria

- Waveform tampil dan memiliki data valid.
- FFT tampil dengan puncak frekuensi yang benar.
- Spectrogram tampil dengan sumbu waktu/frekuensi benar.
- Perbandingan sebelum/sesudah tersedia (hasil proses menyusul di L5).
- Visualisasi mengikuti tema gelap dan tidak membuat UI tidak responsif.

### 6.2 Perintah dan hasil

| Pemeriksaan | Hasil |
|---|---|
| `pytest -q` | `67 passed in 7.67s` |
| Waveform 2 s, 2000 titik | 200 titik hasil decimasi, `low <= high`, waktu naik |
| FFT sinus 440 Hz | puncak 440 Hz (±5 Hz), level −6 dBFS (±1 dB) |
| FFT sinyal pendek | zero-pad ke 4096, 2049 bin, finite |
| Spectrogram 2 s | 513 bin frekuensi, puncak 440 Hz (±10 Hz) |
| Batas bin waktu | 60 s → ≤300 bin saat `max_time_bins=300` |
| f0 sinus 220 Hz | median 220 Hz (±3 Hz) |
| f0 silence | semua 0 |
| Analisis 5 menit | total 0,55 s (waveform 0,05; FFT 0,05; spectrogram 0,44) |
| UI | 4 tab tampil; screenshot tiap tab |
| Perbandingan | waveform asli tampil; label "hasil belum tersedia" terbaca |

### 6.3 Bukti

- `docs/evidence/g5_waveform.png`
- `docs/evidence/g5_fft.png`
- `docs/evidence/g5_spectrogram.png`
- `docs/evidence/g5_comparison.png`
- `tests/test_analysis.py` (9 kasus), `tests/test_visualization.py` (4 kasus)

### 6.4 Status fitur

| Fitur | IMPLEMENTED | TESTED | ACCEPTED |
|---|---|---|---|
| Waveform | Ya | Ya | Menunggu G5 |
| FFT | Ya | Ya | Menunggu G5 |
| Spectrogram | Ya | Ya | Menunggu G5 |
| Perbandingan asli/hasil | Ya | Ya (asli; hasil via data sintetis) | Menunggu G5 |
| Analisis f0 | Ya | Ya (belum tampil di UI) | Menunggu G5 |
| Panel visual di UI | Ya | Ya (screenshot) | Menunggu G5 |
| Zoom/pan/toolbar | Tidak | Tidak | Tidak |

### 6.5 Kendala

1. Waveform stereo ditampilkan sebagai rata-rata kanal, bukan dua jalur terpisah.
2. FFT memakai satu segmen tengah 4096 sampel, bukan rata-rata seluruh file; cukup untuk demonstrasi, bukan analisis statistik.
3. Analisis berjalan di UI thread. File 5 menit butuh 0,55 s; 10 menit diperkirakan ±1,1 s dengan kursor tunggu. Belum dipindah ke worker.
4. Spectrogram memakai SciPy karena librosa 18× lebih lambat pada file 5 menit (5,23 s vs 0,29 s).
5. Tidak ada colorbar, zoom, atau toolbar Matplotlib.
6. Analisis f0 tersedia sebagai fungsi dan lulus uji, tetapi belum ditampilkan di UI (opsional §12 L4).

---

## 7. G6 — Pitch Processing Test

### 7.1 Kriteria

- Pitch bergeser sesuai rasio `2^(n/12)` dalam rentang −12…+12 semitone.
- Durasi dan sample rate tidak berubah.
- Jumlah kanal dan bentuk array dipertahankan.
- Output finite, tidak clipping.
- Pemrosesan berjalan di worker thread; UI tidak membeku dan tombol tidak bisa ditekan ganda.
- Hasil dapat diputar dan divisualisasikan di UI.

### 7.2 Perintah dan hasil

| Pemeriksaan | Hasil |
|---|---|
| `pytest -q` | `85 passed in 10.11s` |
| f0 asli (`pyin`, file demo 181,9 Hz) | 181,9 Hz |
| −12 st (`pyin`) | 90,9 Hz (harapan 90,95; galat 0,06%) |
| −5 st (`pyin`) | 136,3 Hz (harapan 136,4; galat 0,07%) |
| +5 st (`pyin`) | 242,8 Hz (harapan 242,9; galat 0,04%) |
| +12 st (`pyin`) | 363,8 Hz (harapan 363,8; galat 0,00%) |
| f0 estimator autokorelasi +12 | 361,5 Hz (galat 0,4%) |
| f0 estimator autokorelasi −12 | 95,7 Hz (galat 5,4%; lihat kendala 1) |
| Durasi | 3,0000 s untuk semua nilai −12, −5, 0, +5, +12 |
| Sample rate | 44.100 Hz tidak berubah |
| Stereo −7 st | (132300, 2) → (132300, 2), 3,0 s, finite |
| Peak output | −12: −6,77 dBFS; 0: −6,00; +12: −5,59 (tidak clipping) |
| Waktu proses, panggilan pertama (JIT numba) | 3,4 s untuk audio 3 s |
| Waktu proses, panggilan berikutnya | 0,08 s untuk audio 3 s |
| Waktu proses 60 s, +12 st (steady state) | 1,41 s |
| UI: saat memproses | tombol teks `Memproses...`, tombol & slider nonaktif |
| UI: setelah selesai | `Selesai: +9 st · 3.00 s`, tombol & slider aktif |
| UI: putar hasil | `is_playing=True`, posisi 835 ms / durasi 3000 ms |
| UI: ubah slider setelah hasil | status `Parameter berubah; proses ulang.` |
| UI: Proses tanpa input | dialog `Pilih file atau rekam suara terlebih dahulu.` |
| UI: klik Proses dua kali | proses kedua diabaikan (worker tunggal) |
| Tutup jendela saat memproses | menunggu worker ±2,3 s, keluar bersih, tanpa proses tersisa |
| Temp setelah keluar | `proc_*.wav` dihapus saat keluar; bila masih terkunci FFmpeg, dihapus saat aplikasi berikutnya dibuka |
| `app.py --smoke-test` | `exit_code=0`, tidak ada `python.exe` tersisa |

### 7.3 Bukti

- `docs/evidence/g6_result.png` — panel Transformasi (+12 st) dan tab Perbandingan dengan waveform asli vs hasil.
- `docs/evidence/g6_pitch_-12.wav`, `g6_pitch_+0.wav`, `g6_pitch_+5.wav`, `g6_pitch_+12.wav` — hasil untuk didengarkan.
- `tests/test_pitch.py` (10 kasus), `tests/test_pipeline.py` (4 kasus), `tests/test_processing_ui.py` (4 kasus).

### 7.4 Status fitur

| Fitur | IMPLEMENTED | TESTED | ACCEPTED |
|---|---|---|---|
| Pitch shift −12…+12 | Ya | Ya (f0, durasi, stereo) | Menunggu G6 |
| Pipeline preprocessing → pitch | Ya | Ya | Menunggu G6 |
| Worker thread | Ya | Ya | Menunggu G6 |
| Tombol Proses + slider | Ya | Ya (UI) | Menunggu G6 |
| Pemutaran hasil | Ya | Ya | Menunggu G6 |
| Perbandingan asli/hasil | Ya | Ya (screenshot) | Menunggu G6 |
| Kualitas suara di telinga | Ya | Belum | Belum |
| EQ, preset, ekspor | Tidak | Tidak | L6–L9 |

### 7.5 Analisis artefak +12 semitone

File `g6_pitch_+12.wav` dibandingkan dengan `voice_like_3s.wav` (sinyal uji harmonik dengan envelope suku kata):

| Metrik | Asli | +12 st | Tafsiran |
|---|---|---|---|
| f0 segmen 0,35–0,45 s | 199,5 Hz | 399,0 Hz | rasio 2,000, tepat |
| Envelope RMS antar-frame | — | korelasi 0,9977 | dinamika suku kata terjaga |
| Noise floor di jeda antar-suku kata | −68,39 dBFS | −65,43 dBFS | naik 2,96 dB |
| RMS keseluruhan | −20,35 dBFS | −16,59 dBFS | naik 3,76 dB (gain preprocessing) |
| SNR relatif (jeda vs sinyal) | 48,0 dB | 48,8 dB | praktis tidak berubah |
| Spectral flatness | 0,0006 | 0,0018 | 3× lebih "noise-like" |
| Spectral centroid | 832 Hz | 1.284 Hz | naik sesuai pergeseran harmonik |
| Energi 4–10 kHz | 0,0011% | 0,0004% | tidak ada penambahan broadband |

Spektrogram pembanding: `docs/evidence/g6_pitch12_spectrogram.png`. Struktur harmonik identik dan hanya bergeser 2×; terlihat kabut tipis dan garis vertikal samar di sekitar onset suku kata (0,9 s dan 2,4 s), khas phase vocoder. Tidak ada noise broadband yang menyebar.

Catatan: sinyal uji bersifat sintetis (3 harmonik + envelope). Artefak phase vocoder jauh lebih terasa pada suara manusia nyata, terutama desis /s/ dan /ʃ/ serta vibrato. Angka di atas tidak menggantikan penilaian pendengaran.

### 7.6 Kendala

1. Estimator f0 autokorelasi (`estimate_f0`) bias +5,4% pada 90 Hz; `pyin` akurat. Estimator dipakai hanya untuk pengukuran internal, bukan keputusan DSP.
2. Panggilan pitch pertama dalam satu proses memicu kompilasi numba: 3,4 s untuk audio 3 detik (pernah terukur sampai ±20 s saat CPU sibuk). Panggilan berikutnya 0,08 s. UI tetap responsif karena worker thread, tetapi klik Proses pertama terasa lambat.
3. Headroom diterapkan sebelum pitch, sehingga peak hasil bergeser sedikit di atas target (maksimum +0,41 dB pada +12 st). Belum clipping; normalisasi akhir akan diputuskan di L9 (ekspor).
4. Backend FFmpeg Qt memegang handle file hasil lebih dari 10 detik setelah `setSource(QUrl())`, sehingga `unlink` gagal meski sudah dicoba ulang. Solusi: hapus `proc_*.wav` saat startup berikutnya.
5. `QSignalSpy.wait()` dan `QTest.qWait()` tidak memproses slot queued dari worker thread di PySide6 6.12 (Windows/offscreen). Uji memakai `QEventLoop` + `QTimer`.
6. Menutup jendela saat pemrosesan berjalan membekukan UI ±2,3 s (menunggu worker selesai). Tidak ada pembatalan proses.
7. Belum ada A/B sinkron antara audio asli dan hasil; keduanya diputar terpisah.
8. Penilaian subjektif kualitas pitch (artefak phase vocoder) berstatus `BELUM_DIUJI`.

---

## 8. G7 — Tonal Integrity

### 8.1 Kriteria

- EQ 5 band mengubah pita yang dimaksud dan tidak mengubah durasi, SR, atau kanal.
- Brightness macro bekerja pada pita tinggi saja.
- HPF meredam frekuensi rendah tanpa menyentuh mid.
- Output finite, tidak clipping, input asli tidak berubah.
- Parameter dari UI benar-benar sampai ke pipeline.

### 8.2 Respons frekuensi (SOS, 44,1 kHz)

| Filter | Nilai | Respons terukur |
|---|---|---|
| Low shelf 80 Hz | +12 dB | +5,90 dB @ 80 Hz, +12,00 dB di DC |
| Peaking 250 Hz | +12 dB | +12,00 dB @ 250 Hz |
| Peaking 1 kHz | +12 dB | +12,00 dB @ 1 kHz |
| Peaking 4 kHz | +12 dB | +12,00 dB @ 4 kHz |
| High shelf 12 kHz | +12 dB | +6,00 dB @ 12 kHz, +12,00 dB di Nyquist |
| Brightness (high shelf 3 kHz) | +6 dB | +3,00 dB @ 3 kHz, +5,88 dB @ 10 kHz, +0,23 dB @ 1 kHz |
| HPF Butterworth orde 2, 80 Hz | on | −2,9 dB @ 80 Hz, −12,2 dB @ 40 Hz, 0,00 dB @ 1 kHz |

### 8.3 Efek pada audio nyata (relatif terhadap pipeline flat)

| Pengujian | Pita | Perubahan |
|---|---|---|
| EQ 1 kHz +9 dB, `voice_like_3s.wav` | 800–1200 Hz | +8,76 dB |
| | 200–400 Hz | +2,32 dB (ekor Q 0,7) |
| | 3–6 kHz | +1,10 dB |
| HPF 80 Hz, rekaman mikrofon | 20–80 Hz | −5,01 dB |
| | 200 Hz–2 kHz | −0,01 dB |
| | 3–10 kHz | 0,00 dB |
| Brightness +6 dB, rekaman mikrofon | 1–2 kHz | +0,50 dB |
| | 3–6 kHz | +3,94 dB |
| | 6–12 kHz | +5,59 dB |
| EQ 250 Hz −6 dB, rekaman mikrofon | 150–400 Hz | −5,18 dB |
| | 2–4 kHz | −0,13 dB |
| Kombinasi (+12 st, EQ, brightness, HPF) | — | durasi 3,000 s, peak 0,547, finite |

### 8.4 Perintah dan hasil

| Pemeriksaan | Hasil |
|---|---|
| `pytest -q` | `112 passed in 12.00s` |
| EQ flat | identitas (selisih < 1e-7) |
| Input asli | tidak berubah in-place |
| Stereo | kanal diproses terpisah; low shelf 40 Hz hanya menaikkan kanal kiri |
| Band 12 kHz pada SR 16 kHz | dilewati, sinyal tidak berubah |
| Peak guard | output ≤ 0,999 meski semua band +12 dB |
| Gain di luar rentang / jumlah band salah / HPF tidak wajar | `ProcessingError` |
| UI: 5 slider + brightness + HPF | nilai terbaca (`+6.0 dB`, `+1.5 dB`) |
| UI: Reset | pitch, brightness, EQ, HPF kembali default |
| UI: parameter sampai ke pipeline | `ProcessParams` menangkap pitch 4, EQ −6 @ 250 Hz, brightness +1,5 dB, HPF true |
| UI: ubah EQ setelah hasil | status `Parameter berubah; proses ulang.` |
| `app.py --smoke-test` | `exit_code=0`, temp bersih |

### 8.5 Bukti

- `docs/evidence/g7_result.png` — panel dengan +12 st, brightness +3, EQ 80 Hz −3, 4 kHz +6, HPF aktif; tab Perbandingan.
- `docs/evidence/g7_eq_1k_boost.wav`, `g7_hpf.wav`, `g7_brightness.wav`, `g7_combined.wav`.
- `tests/test_equalizer.py` (21 kasus), `tests/test_pipeline.py` (7), `tests/test_processing_ui.py` (7).

### 8.6 Status fitur

| Fitur | IMPLEMENTED | TESTED | ACCEPTED |
|---|---|---|---|
| EQ 5 band | Ya | Ya (respons + audio nyata) | Menunggu G7 |
| Brightness macro | Ya | Ya | Menunggu G7 |
| HPF 80 Hz | Ya | Ya | Menunggu G7 |
| Panel EQ di UI | Ya | Ya (screenshot) | Menunggu G7 |
| Parameter UI → pipeline | Ya | Ya | Menunggu G7 |
| Kurva respons di UI | Tidak | Tidak | Tidak |
| Preset | Tidak | Tidak | L7 |

### 8.7 Kendala

1. Shelf RBJ mencapai setengah gain di frekuensi corner: +12 dB di 80 Hz berarti +6 dB pada 80 Hz dan +12 dB di bawahnya. Pengguna bisa salah menafsirkan angka slider.
2. Q tetap 0,7 untuk ketiga band peaking; belum bisa diatur.
3. Band 12 kHz dilewati tanpa pemberitahuan bila sample rate ≤ 26,6 kHz (mis. 16 kHz); tidak ada indikator di UI.
4. HPF adalah Butterworth orde 2, jadi −3 dB tepat di 80 Hz, bukan pemotongan tajam.
5. Slider bipolar mengisi track dari kiri (bukan dari titik nol), sehingga nilai negatif tetap terlihat "terisi".
6. EQ berjalan setelah pitch; boost tinggi pada +12 st dapat terdengar lebih tajam daripada saat pitch 0.
7. Belum ada kurva respons EQ di UI; pengguna menyetel berdasarkan dengar.
8. Penilaian subjektif "tidak membuat suara tipis/tajam" (syarat §7.5) berstatus `BELUM_DIUJI`.

---

## 9. L7 — Preset (bagian G9)

### 9.1 Kriteria

- Empat preset bawaan sesuai kontrak §8: Balanced, Soft / Airy, Bright / Expressive, Cute / High.
- Preset adalah konfigurasi parameter, bukan algoritma DSP baru.
- Pengguna dapat mengubah parameter setelah preset dipilih.
- Reset ke default tersedia.
- Nilai preset dapat diperiksa dan disesuaikan di file konfigurasi.
- Preset kustom tersimpan di `config/user_presets.json`; file rusak tidak membuat aplikasi crash.

### 9.2 Perintah dan hasil

| Pemeriksaan | Hasil |
|---|---|
| `pytest -q` | `141 passed in 13.25s` |
| Preset bawaan | 4, nama sesuai kontrak, semua nilai dalam rentang |
| Pilih "Cute / High" | pitch +7, brightness +2,0, EQ (−3,−1,+2,+2,+1), HPF aktif |
| Ubah slider setelah preset | combo kembali ke `— Preset —` |
| Reset | pitch, brightness, EQ, HPF default; combo kosong |
| Simpan preset kustom | JSON berisi nama, params, `created`; combo menampilkan nama |
| Simpan nama sama | dialog konfirmasi; entri ditimpa, tidak duplikat |
| Hapus preset kustom | entri hilang dari JSON dan combo |
| Hapus preset bawaan | tombol nonaktif |
| Nama kosong | ditolak, file tidak dibuat |
| Batal simpan | tidak ada file dibuat |
| File JSON rusak | `load()` mengembalikan list kosong, log warning |
| Entri tidak valid | dilewati, entri valid tetap dimuat |
| Penulisan file | atomik (`*.json.tmp` → `os.replace`), tidak menyisakan tmp |
| Persistensi | controller baru membaca file yang sama dan menampilkan preset kustom |
| `app.py --smoke-test` | `exit_code=0`, temp bersih |

### 9.3 Bukti

- `docs/evidence/g8_preset.png` — combo "Bright / Expressive", parameter terisi, tombol Hapus nonaktif.
- `tests/test_presets.py` (19 kasus), `tests/test_preset_ui.py` (10 kasus).
- `config/CONFIG_BuiltinPresets.py` — nilai preset bawaan yang dapat disesuaikan.

### 9.4 Status fitur

| Fitur | IMPLEMENTED | TESTED | ACCEPTED |
|---|---|---|---|
| 4 preset bawaan | Ya | Ya | Menunggu G9 |
| Terapkan preset ke parameter | Ya | Ya | Menunggu G9 |
| Simpan preset kustom | Ya | Ya (UI + JSON) | Menunggu G9 |
| Hapus preset kustom | Ya | Ya | Menunggu G9 |
| Reset ke default | Ya | Ya | Menunggu G9 |
| Preset kustom bertahan antar sesi | Ya | Ya | Menunggu G9 |
| Preset untuk NR | Tidak | Tidak | NR belum punya kontrol UI |

### 9.5 Kendala

1. Nilai preset dibulatkan saat diterapkan: EQ ke 1 dB, brightness ke 0,5 dB, karena resolusi slider. Nilai di JSON bisa lebih halus tetapi tidak akan tampil persis.
2. Preset hanya menyimpan parameter yang ada di UI (pitch, brightness, EQ, HPF). `nr_enabled`/`nr_strength` ada di skema JSON tetapi belum bisa diatur pengguna.
3. Tidak ada penanda visual bahwa preset sudah dimodifikasi selain combo kembali ke placeholder.
4. Ukuran minimum window naik dari 1280×800 ke 1280×900 agar panel Transformasi tidak terpotong. Pada layar 768 px tinggi, jendela tidak akan muat.
5. Preset kustom tidak divalidasi terhadap versi aplikasi; skema baru di masa depan harus kompatibel atau dimigrasikan.
6. Penilaian subjektif apakah preset terdengar sesuai namanya berstatus `BELUM_DIUJI`.

---

## 10. G8 — Output Integrity

### 10.1 Kriteria

- Output tidak clipping berlebihan dan tidak mengandung NaN/Inf.
- Peak output terkendali pada target −1,0 dBFS.
- Durasi, sample rate, dan jumlah kanal tidak berubah.
- Output dapat diputar dan disimpan sebagai WAV serta FLAC.
- File hasil dapat dibaca ulang dengan nilai yang benar.

### 10.2 Perintah dan hasil

| Pemeriksaan | Hasil |
|---|---|
| `pytest -q` | `164 passed in 20.24s` |
| Peak setelah pitch +12, semua EQ +12, brightness +6, HPF | 0,891251 (−1,00 dBFS), tidak ada sampel > 1,0 |
| NaN/Inf pada output | ditolak `ProcessingError` |
| Silence | ditolak `ProcessingError` |
| Durasi / SR / kanal | 3,000 s · 44.100 Hz · mono, tidak berubah |
| Stereo | (132300, 2) dipertahankan, peak 0,8913 |
| WAV 16-bit | 44.100 Hz, 132.300 sampel, peak 0,8912 |
| FLAC 16-bit | 44.100 Hz, 132.300 sampel, peak 0,8913 |
| Selisih WAV vs FLAC | 3,1 × 10⁻⁵ (di bawah 1 LSB 16-bit) |
| Format tidak dikenal | `ExportError` |
| Amplitudo > 1,0 | `ExportError` |
| Suffix salah | diganti otomatis (`.wav` / `.flac`) |
| Folder tujuan belum ada | dibuat otomatis |
| Putar hasil | `is_playing=True`, posisi 371 ms |
| `app.py --smoke-test` | `exit_code=0` |

### 10.3 Bukti

- `docs/evidence/g9_output.wav`, `g9_output.flac` — hasil sesi nyata (Cute / High, +7 st).
- `docs/evidence/g9_extreme.wav`, `g9_extreme.flac` — kondisi ekstrem semua boost.
- `tests/test_postprocess.py` (8 kasus), `tests/test_export.py` (9 kasus), `tests/test_output_ui.py` (7 kasus).

### 10.4 Status fitur

| Fitur | IMPLEMENTED | TESTED | ACCEPTED |
|---|---|---|---|
| Normalisasi peak −1 dBFS | Ya | Ya | Menunggu G8 |
| Validasi output | Ya | Ya | Menunggu G8 |
| Simpan WAV 16-bit | Ya | Ya (UI + roundtrip) | Menunggu G8 |
| Simpan FLAC 16-bit | Ya | Ya (UI + roundtrip) | Menunggu G8 |
| Tombol simpan aktif hanya saat hasil segar | Ya | Ya | Menunggu G8 |
| Pilihan bit depth / sample rate | Tidak | Tidak | Tidak |

### 10.5 Kendala

1. Semua output dinormalisasi ke −1,0 dBFS, sehingga kenyaringan hasil selalu sama dan perbedaan level antar-preset hilang.
2. Ekspor selalu 16-bit; belum ada pilihan 24-bit atau sample rate lain.
3. Tidak ada penulisan metadata (judul, artist) ke file.
4. File hasil di `data/temp` masih dapat bertahan sampai aplikasi dibuka lagi (keterbatasan handle FFmpeg, sudah dicatat).
5. Ekspor menimpa file tanpa konfirmasi tambahan; konfirmasi hanya dari dialog sistem.

---

## 11. G9 — Application Integration

### 11.1 Kriteria

- Semua fitur inti dapat dijalankan dari satu window tanpa browser/localhost.
- Alur lengkap: input → parameter/preset → proses → putar → simpan.
- Status dan tombol konsisten pada setiap tahap.
- Tidak ada proses yang tertinggal setelah window ditutup.

### 11.2 Skenario end-to-end

Satu sesi tanpa restart:

1. Buka `voice_like_3s.wav` (drag/dialog).
2. Pilih preset "Cute / High" → pitch +7, brightness +2,0, EQ (−3,−1,+2,+2,+1), HPF aktif.
3. Klik Proses → worker selesai, status `Selesai: +7 st · 3.00 s`.
4. Putar hasil → `is_playing=True`, posisi 371 ms.
5. Simpan WAV → `g9_output.wav` (44,1 kHz, 3,000 s, peak −1,0 dBFS).
6. Simpan FLAC → `g9_output.flac` (nilai sama).
7. Tutup window → tidak ada proses tersisa, temp bersih setelah aplikasi dibuka lagi.

| Pemeriksaan | Hasil |
|---|---|
| `pytest -q` | `164 passed` |
| Parameter preset sampai ke pipeline | +7 st, EQ, brightness, HPF terbukti di output |
| Tombol Simpan | nonaktif sebelum proses, aktif setelah hasil, nonaktif saat parameter berubah |
| Info hasil | `3.00 s · 44.100 Hz · peak −1.0 dBFS` |
| Status bar | `Disimpan: g9_output.wav` |
| Window | 1280×920, native, tanpa browser/localhost |
| Proses setelah close | tidak ada `python.exe` tersisa |

### 11.3 Bukti

- `docs/evidence/g9_integration.png` — sesi lengkap dengan preset, hasil, dan tombol simpan aktif.
- `docs/evidence/g9_window.png` — window kosong 1280×920.

### 11.4 Status fitur

| Fitur | IMPLEMENTED | TESTED | ACCEPTED |
|---|---|---|---|
| Input file / rekam | Ya | Ya | G3 |
| Preprocessing | Ya | Ya | G4 |
| Pitch | Ya | Ya | G6 |
| EQ / brightness / HPF | Ya | Ya | G7 |
| Preset | Ya | Ya | Menunggu G9 |
| Visualisasi | Ya | Ya | G5 |
| Putar hasil | Ya | Ya | Menunggu G9 |
| Simpan WAV/FLAC | Ya | Ya | Menunggu G9 |
| Noise reduction dari UI | Tidak | Tidak | Di luar scope UI saat ini |
| Batal pemrosesan | Tidak | Tidak | Tidak wajib (§7.8) |

### 11.5 Kendala

1. Noise reduction hanya bisa diaktifkan lewat parameter kode; belum ada toggle di UI.
2. Tidak ada tombol Batal; menutup window saat memproses menunggu worker selesai.
3. Belum ada A/B sinkron antara audio asli dan hasil.
4. Analisis visualisasi masih berjalan di UI thread (±1,1 s untuk file 10 menit).
5. Window minimum 1280×920; layar 768 px tidak muat.

---

## 12. G10 — Final Acceptance

### 12.1 Audit offline (§14.5)

| Pemeriksaan | Hasil |
|---|---|
| Kata kunci jaringan di `app.py`, `config/`, `src/` (`localhost`, `127.0.0.1`, `http://`, `webbrowser`, `import requests`, `import socket`, `urllib`, `http.client`) | tidak ditemukan |
| Uji runtime: `socket.socket.connect` dan `create_connection` dibuat melempar error | sesi penuh (muat → proses → ekspor) tetap berhasil |
| Browser / localhost / web server | tidak dipakai; `platformName() = windows` |
| Remote processing | tidak ada; seluruh DSP lokal |
| Dependency jaringan | `requests`, `urllib3`, `ssl` dimuat sebagai dependency transitif librosa/pooch, tetapi tidak ada koneksi keluar |
| Kesimpulan | aplikasi berjalan tanpa internet setelah dependency terpasang |

### 12.2 Checklist kontrak §14

| Kategori | Cakupan | Bukti |
|---|---|---|
| §14.1 Input | WAV valid, FLAC/OGG, file kosong, file rusak, mono, stereo, rekaman, rekaman pendek, retake, discard, confirm, device tidak tersedia | §4 (G3), `tests/test_validator.py`, `test_audio_loader.py`, `test_input_ui.py` |
| §14.2 DSP | Pitch 0/positif/negatif/ekstrem, filter, EQ, normalisasi, pipeline kombinasi, input silent, array invalid, durasi, amplitudo | §7, §8, §10, `tests/test_pitch.py`, `test_equalizer.py`, `test_pipeline.py`, `test_postprocess.py` |
| §14.3 Output | Durasi, SR, kanal, peak, clipping, NaN/Inf, putar, ekspor, timpa file, cleanup temp | §10, `tests/test_export.py`, `test_output_ui.py` |
| §14.4 UI | Launch, close, input switching, buka file, drag-drop, rekam, stop, preview, retake, discard, confirm, parameter, preset, proses, putar, simpan, visualisasi, error, responsivitas, worker | §3–§11 |
| §14.5 Offline | Lihat 12.1 | `tests/test_offline.py` |
| §14.6 Kualitas | Metrik tersedia; penilaian subjektif | `BELUM_DIUJI` — butuh pendengaran pemilik |

### 12.3 Hard failure check (§13.1)

| Kondisi | Status |
|---|---|
| Aplikasi tidak dapat dijalankan | Tidak terjadi — `app.py --smoke-test` exit 0 |
| Membuka browser / butuh localhost | Tidak |
| Audio input tidak terbaca | Tidak — WAV/FLAC/OGG dan mikrofon terbukti |
| Processing menghasilkan audio kosong | Tidak — silence ditolak, output selalu bersinyal |
| Output NaN/Inf | Tidak — divalidasi di `finalize_output` |
| Output tidak dapat diekspor | Tidak — WAV/FLAC terbukti |
| Recording tidak berfungsi | Tidak — rekaman nyata 3 s terbukti |
| Modul pipeline tidak terhubung | Tidak — preprocessing, pitch, EQ, postprocess, ekspor terhubung; `pitch_analysis` kini tampil sebagai f0 di metadata |
| Core feature hanya placeholder | Tidak |
| Gagal pada penggunaan normal | Tidak |
| Dependency tidak terdokumentasi | Tidak — `requirements.txt`, `requirements.lock.txt`, README |
| Klaim testing tanpa eksekusi | Tidak — semua angka berasal dari perintah yang dijalankan |
| Butuh internet / remote service | Tidak — audit 12.1 |
| GUI freeze berlebihan | Tidak pada proses normal; DSP di worker thread |

### 12.4 Demo final

Satu sesi tanpa restart, window 1280×920:

1. Buka `voice_like_3s.wav` → metadata menampilkan `f0 : ±181 Hz (perkiraan)`.
2. Pilih preset "Soft / Airy" → +2 st, brightness +1,5, EQ (−2,−1,0,+1,+2), HPF aktif.
3. Proses → `Selesai: +2 st · 3.00 s`, info hasil `3.00 s · 44.100 Hz · peak −1.0 dBFS`.
4. Putar hasil → `is_playing=True`, posisi 743 ms.
5. Simpan WAV → `g10_demo.wav`, status bar `Disimpan: g10_demo.wav`.
6. Tutup → tidak ada proses tersisa, temp bersih setelah aplikasi dibuka lagi.

### 12.5 Bukti

- `docs/evidence/g10_start.png`, `g10_loaded.png`, `g10_demo.png`, `g10_demo.wav`.
- `tests/test_offline.py` (2 kasus), total suite `178 passed` (termasuk `tests/test_player_formats.py` untuk pemutaran FLAC/OGG dan `tests/test_launcher.py` untuk peluncur `main.py`).
- Audit statis dan runtime dijalankan pada 25 November 2026.

### 12.6 Kendala dan peringatan (§13.2)

1. Penilaian subjektif kualitas suara (naturalness, artifacts, kenyamanan dengar) tidak dapat dilakukan agen (tanpa kemampuan mendengar); dialihkan ke pemilik dan ditutup atas keputusan pemilik — lihat §12.7.
2. Noise reduction belum punya kontrol UI.
3. Semua output dinormalisasi ke −1 dBFS; perbedaan kenyaringan antar-preset hilang.
4. Ekspor 16-bit tanpa metadata.
5. Belum ada packaging executable (di luar scope).
6. File hasil di `data/temp` dapat bertahan sampai aplikasi dibuka lagi.
7. Window minimum 1120×640; panel kiri dapat digulir vertikal bila layar pendek.
8. Klik Proses pertama lebih lambat karena kompilasi JIT numba.

### 12.7 Penutupan G10

**Status: ACCEPTED — 25 November 2026, atas keputusan pemilik proyek.**

Agen tidak memiliki kemampuan mendengar audio, sehingga penilaian subjektif (naturalness, artefak, kenyamanan dengar) tidak dapat dilakukan oleh agen dan tetap menjadi tanggung jawab pemilik. Sebagai gantinya, artefak demo diperiksa dengan metrik objektif sebelum penutupan:

| Pemeriksaan | Sumber | Hasil | Kesimpulan |
|---|---|---|---|
| Durasi | 3,000 s | 3,000 s | terkunci |
| Peak | −10,31 dBFS | −1,00 dBFS | normalisasi sesuai target |
| Clipping (sampel ≥ 0,999) | 0 | 0 | tidak ada |
| DC offset | −4,5×10⁻⁵ | −7,1×10⁻⁵ | dapat diabaikan |
| f0 | ±187 Hz | ±207 Hz | rasio 1,107 ≈ 2^(2/12) = 1,122 → +2 st sesuai |
| Porsi energi harmonik 60–4000 Hz | 89,1 % | 88,5 % | tidak ada kenaikan noise antar-harmonik |
| Diskontinuitas sampel (max \|Δx\|) | 0,0172 | 0,0599 | masih di bawah 20× rata-rata → halus, tanpa klik |
| Variasi envelope RMS antar-frame | 0,850 | 0,896 | tidak ada pumping berlebih |
| Centroid spektral | 235 Hz | 251 Hz | pergeseran wajar untuk +2 st |

Selisih bentuk spektrum setelah level-match terkonsentrasi di atas 1 kHz (+16 dB relatif), tetapi energi absolut di sana tetap di bawah −82 dBFS karena sumber sintetis memang nyaris tidak memiliki kandungan HF. Tidak ada indikasi artefak yang terukur.

Catatan: `g10_demo.wav` berasal dari sinyal uji sintetis (`voice_like_3s.wav`), bukan rekaman suara manusia. Penilaian kualitas pada suara manusia nyata tetap perlu dilakukan pemilik dengan rekaman sendiri.

---

## 13. Catatan metodologi

- Screenshot diambil dengan `QWidget.grab()` di dalam proses, bukan alat tangkap layar eksternal. Ini membuktikan widget ter-render oleh Qt, dan `platformName() = windows` membuktikan plugin native yang dipakai, bukan offscreen.
- Smoke test menutup window lewat `QApplication.quit()`, bukan `kill`, sehingga exit code 0 dan tidak ada proses tertinggal.
- Status `LULUS` di sini berarti kriteria teknis terpenuhi dan bukti tersedia. `ACCEPTED` berarti pemilik proyek telah menyetujui gate tersebut; G10 diterima pada 25 November 2026 (§12.7).
