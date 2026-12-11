# Preset Lumine dan Furina (V2)

**Tanggal:** 1 Desember 2026
**Lokasi definisi:** `config/CONFIG_BuiltinPresets.py`
**Penyimpanan kustom:** `config/user_presets.json`

Kedua preset adalah **konfigurasi DSP**, bukan model kloning. Tidak ada suara
referensi yang disalin ke output; semua parameter dihitung dari statistik
dataset dan diterapkan pada suara pengguna.

## 1. Nilai preset

| Parameter | Lumine | Furina | Dasar |
|---|---:|---:|---|
| `pitch_semitone` | 0 | 0 | Diabaikan karena mode target F0 aktif |
| `target_f0_hz` | 322 | 320 | Median F0 kategori (Lumine 322.3; Furina 329.2, dipilih 320 agar tidak overshoot) |
| `formant_ratio` | 1.10 | 1.12 | Arah formant target lebih tinggi; nilai konservatif |
| `timbre_tilt_db_per_oct` | +4.0 | +4.5 | Selisih tilt sumber vs target (+5.05/+4.45) |
| `eq_gains_db` 80/250/1k/4k/12k | 0, −3, 0, 0, +2 | 0, −3, 0, +1, +1 | Kurangi boom 250 Hz; Lumine lebih terang di 12 kHz |
| `brightness_db` | +0.5 | +0.5 | Halus, hindari harshness |
| `hpf_enabled` | True | True | Buang rumble |
| `compression_amount` | 0.85 | 0.80 | Turunkan crest/DR tanpa pumping |

## 2. Perilaku saat dipilih

1. Panel Karakter terisi otomatis.
2. Mode **Target F0** aktif; slider Pitch dinonaktifkan.
3. Saat Proses, pipeline mengukur F0 input, menghitung semitone, lalu
   menerapkan formant relatif sumber dan tilt.
4. Status menampilkan target dan shift aktual, misalnya
   `Selesai: target 322 Hz (+13.2 st)`.
5. Perubahan manual pada kontrol karakter menghapus pilihan preset
   (status berubah menjadi "berubah").

## 3. Hasil eksperimen (baseline 164 Hz)

> Catatan: baris **Balanced** adalah kontrol netral yang didefinisikan lokal di
> `scripts/run_v2_experiment.py` untuk keperluan perbandingan. Preset tersebut
> sudah dihapus dari aplikasi; preset bawaan kini hanya Lumine dan Furina.

| Kondisi | F0 | Centroid | Tilt | DR | Crest |
|---|---:|---:|---:|---:|---:|
| Sumber | 164.0 Hz | 360 Hz | −9.82 dB/okt | 41.5 dB | 16.8 dB |
| Balanced | 164.3 Hz | 366 Hz | −9.66 dB/okt | 42.1 dB | 17.5 dB |
| Lumine | 320.8 Hz | 689 Hz | −5.60 dB/okt | 38.6 dB | 17.2 dB |
| Furina | 318.7 Hz | 986 Hz | −5.03 dB/okt | 37.8 dB | 17.4 dB |

Angka lengkap 3 file ada di `docs/v2_experiment_report.md`.

## 4. Generalisasi

| File | F0 sumber | Lumine | Furina |
|---|---:|---:|---:|
| `08.00` | 164.0 Hz | 320.8 Hz | 318.7 Hz |
| `08.03` | 146.8 Hz | 321.7 Hz | 319.8 Hz |
| `07.48(2)` | 112.5 Hz | 307.7 Hz | 313.1 Hz |

File F0 rendah tidak mencapai target karena shift dibatasi +18 st. Ini
disengaja; lihat `docs/v2_dsp_mapping.md` §2.

## 5. Cara memakai

1. Buka file atau rekam suara.
2. Pilih preset **Lumine** atau **Furina** dari dropdown.
3. Klik **Proses**; tunggu status selesai.
4. Putar hasil, lalu simpan WAV/FLAC bila cocok.
5. Untuk menyesuaikan, ubah slider Karakter; preset akan dilepas dan nilai
   baru berlaku. Simpan sebagai preset kustom bila ingin dipakai lagi.

## 6. Kompatibilitas

- Preset lama tanpa field karakter tetap termuat: `formant_ratio=None`,
  `tilt=0`, `compression=0`, `target_f0=None` → perilaku identik V1.
- JSON kustom lama tidak perlu dimigrasi manual; `Preset.from_dict` mengisi
  default.
- Preset kustom disimpan atomik di `config/user_presets.json`.
- Nama preset tidak unik secara case-sensitive; penyimpanan mengganti nama
  yang sama tanpa memperhatikan huruf besar/kecil.

## 7. Batasan

- Bukan kloning identitas; hanya perubahan register, formant, timbre, dan
  dinamika.
- Target F0 320–322 Hz adalah pilihan gaya, bukan satu-satunya register yang
  benar.
- Formant LPC tidak dipakai untuk pencocokan presisi.
- DR referensi tidak dicapai penuh.
- Kualitas subjektif belum dinilai; listening test disediakan di
  `data/output/eksperimen_v2/`.
