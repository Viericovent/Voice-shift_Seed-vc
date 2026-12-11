# L0 — Arsitektur VoiceShift

**Gate:** G1 Architecture Approval
**Status:** DISETUJUI (G1, alur B) — arsitektur final; seluruh gate G1–G10 diterima 25 November 2026
**Tanggal:** 25 November 2026
**Kontrak acuan:** KONTRAK KERJA AI AGENT v1.1.0 (25 November 2026)
**Platform:** Windows 11, laptop lokal
**Mode:** Offline, native desktop, tanpa browser/localhost/server

> **Catatan V2 (1 Desember 2026):** dokumen ini adalah arsitektur baseline V1.
> V2 menambahkan formant shifting, timbre tilt, kompresor dynamics, dan target F0
> tanpa mengubah prinsip satu pipeline. Batas pada §1 baris 24 karena itu tidak
> berlaku untuk V2. Lihat `docs/v2_dsp_mapping.md` dan `checkpoint.md`.

---

## 1. Ringkasan sistem

VoiceShift adalah aplikasi desktop PySide6 yang mengubah karakter suara melalui DSP:
pitch shifting, equalizer, noise reduction opsional, normalisasi, dan preset. Input
berasal dari file audio lokal atau rekaman mikrofon. Keduanya masuk ke satu
representasi audio dan satu pipeline DSP.

Batas sistem:

- Tidak ada jaringan, cloud, API, database, login, atau telemetri.
- Tidak ada pemrosesan real-time/streaming. Preview hanya dijalankan lewat tombol
  Proses (keputusan N4 = P3).
- Tidak ada neural voice conversion, formant shifting, compression, atau advanced EQ
  pada versi ini.

---

## 2. Prinsip arsitektur

1. **Satu pipeline.** File dan rekaman menghasilkan objek `AudioData` yang sama,
   lalu melewati fungsi pipeline yang sama.
2. **Arah dependensi satu arah:** `ui → pipeline → processing/analysis/output → core model`.
   Modul DSP tidak mengimpor PySide6. Modul UI tidak menghitung DSP.
3. **GUI tidak memblokir.** Semua DSP berjalan di `QThread` worker; hasil dikirim
   lewat signal Qt.
4. **Audio float32 di memori.** Konversi ke PCM 16-bit hanya saat ekspor.
5. **Sample rate dipertahankan.** Tidak ada resampling implisit.
6. **Semua klaim diuji.** Status `IMPLEMENTED`, `TESTED`, `ACCEPTED` dibedakan dan
   dicatat di `docs/testing_report.md`.

---

## 3. Struktur folder final

```text
voice_character_transform/
├── app.py                          # entry point: QApplication + MainWindow
├── README.md
├── requirements.txt
├── .gitignore
│
├── config/
│   ├── settings.py                 # konstanta: path, batas, default DSP
│   ├── presets.py                  # 4 preset bawaan (nilai parameter)
│   └── user_presets.json           # preset kustom (dibuat saat runtime)
│
├── src/
│   ├── core/
│   │   ├── audio_data.py           # dataclass AudioData
│   │   ├── params.py               # dataclass DSPParams + validasi
│   │   └── errors.py               # exception domain
│   │
│   ├── input/
│   │   ├── audio_loader.py         # baca file → AudioData
│   │   ├── microphone.py           # sounddevice InputStream + pause/resume
│   │   └── validator.py            # validasi file, format, durasi, silence
│   │
│   ├── processing/
│   │   ├── preprocessing.py        # channel, DC removal, NR opsional, headroom
│   │   ├── pitch.py                # librosa phase vocoder
│   │   ├── filters.py              # biquad: HPF/LPF, shelf, peaking
│   │   ├── equalizer.py            # 5 band + brightness macro
│   │   ├── noise_reduction.py      # spectral gate
│   │   └── postprocessing.py       # gain, peak normalize, safety clamp
│   │
│   ├── analysis/
│   │   ├── waveform.py             # envelope untuk plot
│   │   ├── fft.py                  # spektrum magnitude
│   │   ├── spectrogram.py          # STFT → dB
│   │   └── pitch_analysis.py       # f0 via autokorelasi (untuk uji)
│   │
│   ├── pipeline/
│   │   └── audio_pipeline.py       # orkestrasi urutan DSP
│   │
│   ├── output/
│   │   ├── audio_export.py         # WAV/FLAC via soundfile
│   │   └── audio_player.py         # QMediaPlayer wrapper (play/pause/seek)
│   │
│   └── ui/
│       ├── main_window.py          # QMainWindow, perakitan area
│       ├── layout.py               # susunan panel
│       ├── components.py           # widget kustom (drop zone, EQ panel, dll.)
│       ├── visualization.py        # 4 tab Matplotlib
│       ├── callbacks.py            # penghubung signal → pipeline/player
│       └── worker.py               # QThread worker DSP
│
├── assets/
│   ├── icons/
│   └── styles/
│       └── theme.qss               # stylesheet Qt
│
├── data/
│   ├── input/                      # file uji/demo (tidak menyalin file pengguna)
│   ├── output/                     # default folder dialog Save
│   └── temp/                       # rekaman & preview sementara
│
├── tests/
│   ├── test_input.py
│   ├── test_audio_loader.py
│   ├── test_preprocessing.py
│   ├── test_pitch.py
│   ├── test_filters.py
│   ├── test_equalizer.py
│   ├── test_pipeline.py
│   ├── test_export.py
│   └── test_presets.py
│
├── logs/
│   └── app.log
│
└── docs/
    ├── architecture.md             # dokumen ini
    ├── dsp_theory.md
    ├── development_log.md
    ├── testing_report.md
    ├── known_issues.md
    └── evidence/                   # screenshot & output uji
```

### Penyimpangan dari baseline §10

| Baseline | Final | Alasan |
|---|---|---|
| `formant.py` | tidak dibuat | Formant ditunda (D6) |
| `noise_reduction.py` di `processing/` | tetap ada | NR masuk v1 (N3) |
| `ui/layout.py`, `components.py`, `callbacks.py` | ditambah `main_window.py`, `worker.py` | Pemisahan window vs worker |
| `output/audio_export.py` | ditambah `audio_player.py` | Playback QtMultimedia |
| `assets/styles/theme.css` | `theme.qss` | Qt memakai QSS |
| tanpa `data/temp` | ditambah | Rekaman & preview sementara |
| tanpa `src/core/` | ditambah | Model data dipakai lintas layer |

---

## 4. Dependency

| Paket | Fungsi | Rentang versi | Catatan |
|---|---|---|---|
| Python | Runtime | 3.11.6 | `C:\Users\user\AppData\Local\Programs\Python\Python311` |
| PySide6 | GUI + QtMultimedia | >=6.7,<7 | Termasuk QtMultimedia (Addons) |
| numpy | Komputasi array | >=1.26,<2.3 | Pin di bawah 2.3 untuk keamanan numba |
| scipy | Filter, STFT | >=1.11 | |
| librosa | Pitch shift, STFT | >=0.10.2 | Menarik numba |
| soundfile | I/O WAV/FLAC/OGG | >=0.12 | libsndfile dibundel |
| sounddevice | Rekaman + device | >=0.4.6 | Sudah terpasang global 0.5.2 |
| matplotlib | Waveform/FFT/spectrogram | >=3.8 | Backend `QtAgg` |
| pytest | Unit test | >=8 | Dev only |

Tanpa FFmpeg. Format M4A/AAC tidak didukung; file demo akan dikonversi ke WAV oleh
pemilik proyek.

Versi final dikunci saat instalasi dan ditulis ke `requirements.txt`.

---

## 5. Model data

```python
@dataclass
class AudioData:
    samples: np.ndarray      # float32, shape (n_samples, n_channels), [-1, 1]
    sample_rate: int
    source: str              # "file" | "microphone"
    source_path: Path | None
    duration: float          # detik, dihitung dari samples/sr
```

```python
@dataclass
class DSPParams:
    pitch_semitone: int = 0            # -12..+12
    brightness_db: float = 0.0         # -6..+6, macro
    eq_gains_db: list[float]           # 5 band, -12..+12
    eq_q: list[float]                  # hanya band peaking
    hpf_enabled: bool = False
    hpf_hz: int = 80
    nr_enabled: bool = False
    nr_strength: float = 0.5           # 0..1
    output_peak_dbfs: float = -1.0
```

Preset = nama + `DSPParams`. Preset bawaan di `config/CONFIG_BuiltinPresets.py`; preset kustom di
`config/user_presets.json` (skema: list `{name, params, created}`). File rusak
diabaikan dengan log, bukan crash.

---

## 6. Pipeline

```text
File / Mikrofon
      │
      ▼
[1] Validasi input ── gagal → error UI
      │
      ▼
[2] AudioData (float32, SR asli, kanal asli)
      │
      ▼
[3] Preprocessing
      ├─ channel handling (tidak downmix)
      ├─ DC offset removal
      ├─ noise reduction opsional (spectral gate)
      ├─ cek silence (max|x| < 1e-6 → error)
      └─ headroom normalize ke -6 dBFS
      │
      ▼
[4] Analisis awal (waveform, FFT, STFT) → UI
      │
      ▼
[5] Pitch shift (librosa, durasi dipertahankan)
      │
      ▼
[6] EQ 5 band + brightness macro
      │
      ▼
[7] Post-processing: gain, peak normalize -1 dBFS, clamp [-1, 1]
      │
      ▼
[8] Validasi output (NaN/Inf, peak, durasi, SR, kanal)
      │
      ▼
[9] Preview playback / ekspor
      │
      ▼
[10] Analisis akhir → perbandingan visual
```

Urutan NR menyimpang dari §7.1 (kontrak menaruhnya setelah EQ); sesuai permintaan
pemilik proyek, NR berada di preprocessing. Dicatat di `development_log.md`.

---

## 7. Threading dan playback

| Proses | Thread | Mekanisme |
|---|---|---|
| DSP (pitch/EQ/NR) | `QThread` worker | signal `progress`, `finished(AudioData)`, `failed(str)` |
| Rekaman | PortAudio callback | tulis ke buffer dengan lock; UI update via `QTimer` 100 ms |
| Playback | UI thread | `QMediaPlayer` + `QAudioOutput`, sumber file WAV di `data/temp` |
| Visualisasi | UI thread | array dihitung di worker, digambar Matplotlib `QtAgg` |

Aturan:

- Tombol Proses dinonaktifkan selama processing; tidak ada eksekusi ganda.
- Hanya satu player aktif; memutar yang satu menghentikan yang lain.
- Playback dinonaktifkan saat merekam.
- Rekaman: `InputStream` 48 kHz mono float32; pause = buang frame (stream tetap
  terbuka); resume = lanjut; stop = tutup stream lalu gabungkan buffer.
- Batas rekaman 5 menit (auto-stop), minimum 0,5 detik.
- File preview di `data/temp` dihapus saat aplikasi ditutup; sisa file >24 jam
  dibersihkan saat startup.

---

## 8. Layout UI

```text
┌────────────────────────────────────────────────────────────────────┐
│ VoiceShift · Transformasi karakter suara           Status: Idle    │
├──────────────────────────────┬─────────────────────────────────────┤
│ INPUT                        │ KONTROL TRANSFORMASI                │
│ [Buka File]  [Rekam]         │ Preset [Lumine ▾] [Simpan preset]   │
│ ┌──────────────────────────┐ │ Pitch      ────●────  +2 st         │
│ │  drag & drop area        │ │ Brightness ──●──────  +1.5 dB       │
│ └──────────────────────────┘ │ EQ  HPF [ ] 80 Hz                   │
│ nama.wav · 00:34 · 44.1k · 2ch│     Low  ──●──  -1 dB               │
│ Waveform asli                │     1 kHz ──●──  +1 dB              │
│ ▶ ⏸  ──────●────  00:12/00:34│     3 kHz ──●──  +2 dB              │
│                              │     High ──●──  +1 dB               │
│ REKAMAN                      │ NR [ ] Kekuatan ──●──               │
│ [● Rekam] [⏸] [■ Stop]       │                                     │
│ [▶ Preview] [Ulangi] [Buang] │ [Reset]              [Proses]       │
│ [Gunakan rekaman]            │                                     │
├──────────────────────────────┴─────────────────────────────────────┤
│ Tab: Waveform │ FFT │ Spectrogram │ Perbandingan                   │
│ ┌────────────────────────────────────────────────────────────────┐ │
│ │                 canvas Matplotlib (QtAgg)                      │ │
│ └────────────────────────────────────────────────────────────────┘ │
├────────────────────────────────────────────────────────────────────┤
│ HASIL  ▶ ⏸ ──────●──── 00:12/00:34   [Simpan WAV] [Simpan FLAC]   │
└────────────────────────────────────────────────────────────────────┘
```

Widget utama: `DropZone`, `MetadataLabel`, `PlayerBar`, `RecordingPanel`,
`PresetBar`, `PitchSlider`, `BrightnessSlider`, `EqPanel`, `NrPanel`,
`ProcessButton`, `VisualizationTabs`, `OutputBar`.

---

## 9. State machine

```text
IDLE
 ├─ file dipilih → FILE_SELECTED → READY
 ├─ rekam → RECORDING ⇄ RECORDING_PAUSED → RECORDING_STOPPED
 │             └─ preview → RECORDING_PREVIEW → CONFIRMED / RETAKE / DISCARD
 └─ device gagal → DEVICE_UNAVAILABLE

READY / CONFIRMED
 └─ Proses → PROCESSING → COMPLETED → OUTPUT_READY
                        └─ FAILED → READY (pesan error)

OUTPUT_READY
 ├─ ubah parameter → OUTPUT_STALE (hasil lama ditandai)
 ├─ putar preview
 └─ Simpan → dialog → sukses / gagal
```

`OUTPUT_STALE` mencegah pengguna menyimpan hasil yang tidak sesuai parameter
terakhir.

---

## 10. Error handling dan logging

Exception domain: `AudioValidationError`, `ProcessingError`, `ExportError`,
`DeviceError`. UI menampilkan `QMessageBox` dengan pesan Indonesia; traceback penuh
hanya ke `logs/app.log` (`RotatingFileHandler`, 2 MB × 3).

Pesan wajib: file tidak terbaca, format tidak didukung, mikrofon tidak tersedia,
device dipakai aplikasi lain, rekaman terlalu pendek, audio silent, processing
gagal, penyimpanan gagal, file tujuan sudah ada (konfirmasi timpa).

---

## 11. Rencana pengujian per gate

| Gate | Bukti yang akan diserahkan | Status awal |
|---|---|---|
| G1 | Dokumen ini + persetujuan pemilik | DITERIMA |
| G2 | `python app.py` membuka window; import semua dependency; tutup bersih | DITERIMA |
| G3 | pytest `test_input`, `test_audio_loader`; rekaman nyata 3–5 detik (file WAV + screenshot); uji device tidak tersedia | DITERIMA |
| G4 | pytest `test_preprocessing`: SR, kanal, silence, normalisasi, NaN | DITERIMA |
| G5 | pytest shape FFT/STFT; screenshot 4 tab | DITERIMA |
| G6 | sinyal sinus 440 Hz: f0 sebelum/sesudah, selisih durasi <1%; uji -12, -5, 0, +5, +12; uji mendengar manual | DITERIMA (uji mendengar diserahkan ke pemilik) |
| G7 | respons frekuensi white noise per band; tidak ada NaN; screenshot | DITERIMA |
| G8 | ekspor WAV, buka ulang, cek peak ≤ -0,1 dBFS, SR/kanal/durasi, tidak menimpa tanpa konfirmasi | DITERIMA |
| G9 | checklist manual end-to-end + screenshot tiap state | DITERIMA |
| G10 | seluruh pytest, laporan uji, dokumentasi, pembersihan folder | DITERIMA (25 Nov 2026) |

Bukti rinci per gate ada di `docs/testing_report.md` §3–§12; ringkasan penutupan di §12.7.

Uji offline: audit statis (tidak ada token jaringan di `app.py`, `config/`, `src/`) dan
audit runtime (`socket.connect`/`create_connection` diblokir, sesi penuh tetap berhasil)
dijalankan di L9 — lihat `tests/test_offline.py` dan laporan §12.1.

---

## 12. Risiko

| Risiko | Dampak | Mitigasi |
|---|---|---|
| numpy 2.4.6 global bentrok dengan numba | librosa gagal import | venv terpisah, pin `numpy<2.3` |
| Matplotlib memakai backend salah | window terpisah/crash | `matplotlib.use("QtAgg")` sebelum pyplot |
| Mikrofon diblokir Windows Privacy | rekaman gagal | uji nyata, pesan error jelas, status BELUM_DIUJI |
| Device dipakai aplikasi lain | stream gagal dibuka | tangkap `PortAudioError`, tampilkan pesan |
| QtMultimedia tidak bisa seek WAV tertentu | playback terbatas | uji; fallback sounddevice playback dilaporkan |
| File 10 menit stereo 48 kHz | RAM ~230 MB | batas 10 menit/100 MB |
| Pitch shift ekstrem | artefak | range -12..+12, peringatan di UI |
| Path mengandung spasi/Unicode | file gagal dibuka | `pathlib` di seluruh kode |
| DPI scaling 125%/150% | layout berantakan | uji, gunakan layout Qt (bukan posisi absolut) |

---

## 13. Penyimpangan dan keputusan yang disetujui

| Kode | Keputusan | Status |
|---|---|---|
| D1 | NR di preprocessing, bukan setelah EQ | Disetujui (N3) |
| D2 | EQ 5 band + brightness macro | Disetujui (N6) |
| D3 | Preset kustom disimpan ke `config/user_presets.json` | Disetujui (N5c) |
| D4 | Playback QtMultimedia; sounddevice hanya rekaman | Disetujui (N1) |
| D5 | Tanpa preview live; preview hanya setelah Proses | Disetujui (N4 = P3) |
| D6 | Formant, compression, advanced EQ ditunda | Disetujui |
| D7 | M4A/AAC tidak didukung; MP3 tidak dijamin | Disetujui |
| D8 | Tanpa packaging exe | Disetujui |
| D9 | Uji offline berupa audit kode | Disetujui (opsi a) |

---

## 14. Checklist G1

- [x] Struktur folder dan penyimpangan §10 disetujui
- [x] Dependency dan pin versi disetujui
- [x] Urutan pipeline (termasuk posisi NR) disetujui
- [x] Layout UI dan 7 area disetujui
- [x] Threading dan batas rekaman disetujui
- [x] Rencana pengujian G2–G10 disetujui
- [x] Alur gate (A: lanjut otomatis / B: berhenti tiap gate) dipilih

Setelah checklist ini disetujui, pekerjaan berlanjut ke L1 (Environment & Foundation).
