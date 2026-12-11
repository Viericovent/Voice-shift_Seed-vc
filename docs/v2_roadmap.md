# VoiceShift V2: Roadmap Eksperimen

V2 adalah cabang dari VoiceShift V1. V1 (`D:\voice_character_transform`) berstatus **G10 ACCEPTED** dan dibekukan; seluruh eksperimen baru terjadi di folder ini.

| | V1 | V2 |
|---|---|---|
| Folder | `D:\voice_character_transform` | `D:\voice_shifter_v2` |
| `APP_NAME` | VoiceShift | VoiceShift V2 |
| `APP_VERSION` | 0.1.0 | 0.2.0 |
| Environment | `.venv` Python 3.11.6 | `.venv` salinan V1 (dependency identik) |
| Status | Final, beku | Eksperimen bertahap |

## Fase dan gate

| Fase | Isi | Gate | Status |
|---|---|---|---|
| F0 | Duplikasi proyek + venv, ganti identitas, verifikasi 178 test | - | **SELESAI** |
| F1 | Formant shifting + slider + preset karakter | G-F1 | **SELESAI** (implemented + tested; acceptance menunggu listening test) |
| F2 | Kompresor dynamics + timbre tilt | G-F2 | **SELESAI** (implemented + tested) |
| F3 | Breathiness (noise terfilter 2–8 kHz) | G-F3 | **DITUNDA**, di luar lingkup tugas ini |
| F4 | Integrasi akhir, preset karakter, demo, dokumentasi V2 | G-F4 | **SELESAI** (implemented + tested) |

Setiap fase berhenti dan dilaporkan sebelum fase berikutnya, sesuai alur B.

> **Catatan status (1 Desember 2026):** roadmap ini disusun sebelum analisis
> referensi. Implementasi aktual memakai lifter 1.0 ms (bukan 2 ms), tilt
> spektral ditambahkan di F2, dan target F0 otomatis ditambahkan di F4.
> Breathiness (F3) belum diimplementasikan dan tetap known issue. Rincian
> parameter ada di `docs/v2_dsp_mapping.md`; status terkini di `checkpoint.md`.

---

## F1: Formant shifting

### Tujuan

Memisahkan resonansi (formant F1–F3) dari tinggi nada (F0). Tanpa ini, setiap kenaikan pitch ikut menaikkan formant dan hasilnya terdengar seperti rekaman dipercepat ("chipmunk").

### Parameter

| Parameter | Nilai | Keterangan |
|---|---|---|
| `formant_ratio` (β) | 0.80 – 1.25, step 0.01, default 1.00 | β > 1 = rongga terasa lebih kecil (formant naik) |
| Posisi pipeline | setelah pitch, sebelum EQ | EQ tetap menjadi tahap tonal terakhir |
| Batas peringatan | β > 1.15 | artefak phasiness mulai terdengar |

### Metode

1. STFT per kanal: `n_fft=2048`, `hop_length=512`, window Hann.
2. Ambil magnitudo `|S|`, ubah ke log.
3. Estimasi **selubung spektral** dengan real cepstrum: `c = irfft(log|S|)`, lifter mempertahankan kuferensi rendah (≈ 0–2 ms), sisanya dinolkan, lalu `E = exp(rfft(c_lifter))`.
4. Warp sumbu frekuensi selubung: `E'(f) = E(f / β)` dengan interpolasi linear; β > 1 menggeser puncak formant ke atas.
5. Pisahkan struktur harmonik: `R = |S| / max(E, ε)`.
6. Magnitudo baru: `|S'| = R · E'`.
7. Rekonstruksi memakai fase asli, ISTFT, potong ke panjang semula, lalu peak guard.

F0 tidak berubah karena yang digeser hanya selubung; jarak antar-harmonik tetap.

### Strategi blok untuk file panjang

| Durasi | Strategi |
|---|---|
| ≤ 60 s | satu pass penuh |
| > 60 s | blok 30 s dengan overlap 2 s, crossfade 1 s di sambungan |

Alasan: satu STFT 10 menit mono ≈ 424 MB; dengan magnitudo, selubung, dan hasil, kebutuhan bisa melewati 1 GB. Blok 30 s menekan kebutuhan ke ≈ 25 MB per array.

### Perubahan berkas

| Berkas | Perubahan |
|---|---|
| `src/processing/DSP_SpectralEnvelope.py` | baru: `shift_formant(audio, ratio)` + helper cepstral |
| `src/pipeline/CORE_AudioPipeline.py` | `ProcessParams.formant_ratio`, panggil setelah `shift_pitch` |
| `src/ui/GUI_TransformControls.py` | slider Formant, label rasio, reset |
| `src/core/CORE_PresetStore.py` | field `formant_ratio` dengan default 1.0 (kompatibel JSON lama) |
| `config/CONFIG_BuiltinPresets.py` | preset karakter: Anime Bright, Anime Soft, Anime Cool, Chibi |
| `tests/test_formant.py` | baru |

### Kriteria penerimaan G-F1

| # | Kriteria | Ambang |
|---|---|---|
| 1 | Puncak formant bergeser sesuai β | selisih ≤ 1,5 poin persentase dari β |
| 2 | F0 tidak berubah | ≤ 2 % |
| 3 | Durasi terkunci | ≤ 1 ms |
| 4 | β = 1.00 identitas | selisih maksimum < 1×10⁻³ |
| 5 | Tidak ada NaN/Inf/clipping | 0 sampel |
| 6 | Kanal stereo independen | korelasi silang < 0,05 |
| 7 | Sambungan blok mulus | max \|Δx\| tidak melebihi 3× median file utuh |
| 8 | Preset lama tetap terbaca | JSON tanpa `formant_ratio` dimuat dengan 1.0 |
| 9 | Seluruh test lulus | 178 + test baru |

### Risiko yang diketahui

1. Dua kali resintesis (pitch lalu formant) menambah phasiness; konsonan letup dan desis paling terdampak.
2. β > 1.15 berpotensi terdengar "di dalam kaleng".
3. Sambungan blok bisa menimbulkan klik bila crossfade kurang.
4. Preset kustom lama harus dimigrasikan dengan default, bukan ditolak.

---

## Di luar cakupan V2

- **Prosody** (ritme, tekanan kata, kontur nada bebas): mengubah timing fonem, melanggar jaminan durasi terkunci. Didokumentasikan sebagai batasan metode DSP.
- **Voice conversion neural** (RVC/so-vits): di luar kontrak v1.1.0, butuh GPU dan dataset besar.
- **Kloning identitas pengisi suara**: tidak dilakukan.
