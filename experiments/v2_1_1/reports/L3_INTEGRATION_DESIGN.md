# L3: Desain Integrasi Adaptive DSP V2.1.1

**Status:** DESAIN SELESAI, MENUNGGU GATE L3
**Tanggal:** 5 Desember 2026
**Proyek:** `D:\voice_shifter_v2`
**Kontrak acuan:** `KONTRAK_KERJA_VOICESHIFT_V2.1.1.md`
**Keputusan pemilik:** 5 Desember 2026

---

## 1. Ringkasan eksekutif

L3 menetapkan desain integrasi metode **B2 adaptive block STFT** ke pipeline VoiceShift V2.1.1. Desain ini belum mengubah pipeline utama. Perubahan kode baru dilakukan pada L4 setelah gate ini disetujui.

Keputusan pemilik yang menjadi dasar desain:

| # | Keputusan | Nilai |
|---|---|---|
| 1 | Metode yang diintegrasikan | B2 adaptive block STFT saja |
| 2 | Profil target | Lumine dan Furina |
| 3 | Status profil Lumine | Eksperimental, 980 frame speech dari 6 file |
| 4 | Default Adaptive Strength manual | 0 persen, stage dilewati |
| 5 | Default Adaptive Strength preset | 100 persen untuk Lumine dan Furina |
| 6 | Listening test | Setelah prototipe L4 siap |

Metode C, D, E, dan F tidak diintegrasikan. C tetap menjadi pembanding dokumentasi, D tetap analisis, E tetap kontrol preset melalui `formant_ratio` yang sudah ada, dan F gagal sehingga tidak dipaksakan.

---

## 2. Dasar keputusan dari L2

### 2.1 File yang diperiksa

1. `KONTRAK_KERJA_VOICESHIFT_V2.1.1.md`.
2. `checkpoint.md`.
3. `experiments/v2_1_1/reports/L0_AUDIT.md`, `L2_EXPERIMENTS.md`, `L2_D_E_G.md`, dan `LISTENING_GUIDE.md`.
4. `src/pipeline/CORE_AudioPipeline.py`, `src/core/CORE_PresetStore.py`, dan `src/core/CORE_AudioData.py`.
5. `config/CONFIG_Settings.py` dan `config/CONFIG_BuiltinPresets.py`.
6. `src/ui/GUI_TransformControls.py` dan `src/ui/CORE_Controllers.py`.
7. `src/processing/DSP_SpectralEnvelope.py` dan `src/processing/DSP_Equalizer.py`.
8. `experiments/v2_1_1/scripts/common.py` dan `exp_b2_block_stft.py`.
9. `experiments/shared/ANALYSIS_HilbertEnvelope.py`.
10. `experiments/v2_1_1/metadata/dataset_manifest.json` dan `segments.csv`.

Tidak ada eksperimen DSP baru pada L3. Angka profil pada bagian 5.3 dihitung ulang dari metadata L1 untuk memeriksa kelayakan, bukan eksperimen baru.

### 2.2 Keputusan L2 yang menjadi dasar

| Metode | Hasil objektif | Keputusan L2 | Keputusan L3 |
|---|---|---|---|
| B2 adaptive block | LTAS 0.553 dB, Wasserstein 3.464 dB, flux 0.655, peak -0.91 dBFS | Kandidat integrasi | Diintegrasikan sebagai satu-satunya jalur adaptive |
| C filter bank Hilbert | Distribusi baik, error rekonstruksi -28.47 dB | Kandidat pembanding | Tidak diintegrasikan |
| D envelope mapping | LPC dan cepstral tidak mengalahkan 5 pita | Tidak dipakai untuk sintesis | Tidak diintegrasikan |
| E frequency warping | F0 stabil, formant bergeser terkendali | Tetap kontrol preset | Tidak ada modul baru |
| F F0 contour | Octave jump lebih buruk dari global shift | Gagal | Tidak diintegrasikan |
| G smoothing | 250 ms default, 50 ms pembanding | 250 ms default | 250 ms tetap, tidak diekspos ke UI |

Alasan memilih B2:

1. Memakai STFT yang sudah ada di pipeline.
2. Tidak menambah dependency.
3. Tidak memiliki error rekonstruksi filter bank.
4. Memberi perbaikan median dan distribusi terbaik di keluarga B.
5. Dapat dimatikan total dengan satu parameter sehingga pipeline lama dapat dipulihkan.

Keterbatasan yang diwarisi dari L2:

1. B2 diuji pada satu sumber, file 08.00, bukan seluruh 26 file sumber.
2. Profil Furina berasal dari 11 file, profil Lumine hanya 980 frame speech dari 6 file.
3. Belum ada listening test.
4. Metrik berbasis energi pita, bukan persepsi.
5. Batas pita keras belum diuji untuk ringing.
6. Profil target dihitung dari referensi mentah, sedangkan di aplikasi stage berjalan setelah pitch shift. Ini perlu kalibrasi pada L4.

---

## 3. Arsitektur saat ini dan titik integrasi

Pipeline aktual di `src/pipeline/CORE_AudioPipeline.py`:

```
preprocess
  -> pitch (manual atau target F0)
  -> shape_spectral_envelope (formant + tilt)
  -> apply_eq (EQ 5 band + brightness + HPF)
  -> compress
  -> finalize_output
```

Pipeline setelah integrasi L4:

```
preprocess
  -> pitch (manual atau target F0)
  -> shape_spectral_envelope (formant + tilt)
  -> adaptive_spectral_gain (opsional, default bypass)
  -> apply_eq
  -> compress
  -> finalize_output
```

Alasan posisi setelah pitch dan formant:

1. Pitch shift dan formant shift mengubah keseimbangan energi pita.
2. Adaptive gain ditempatkan setelah perubahan tersebut agar dapat mengoreksi sisa perbedaan timbre sebelum EQ statis.
3. EQ statis tetap menjadi kontrol tonal terakhir pengguna.
4. Kompresor tetap berada setelah EQ agar tidak mengubah keputusan gain adaptif.

Risiko posisi ini: profil target dihitung dari referensi mentah, bukan dari referensi yang sudah di-pitch. Pada L4, profil harus dikalibrasi dengan sumber yang sudah melewati pitch shift. Jika hasil kalibrasi menunjukkan koreksi berlebihan, strength preset diturunkan atau profil dihitung ulang.

Stage adaptive tidak boleh mengubah durasi, sample rate, jumlah kanal, atau fase secara sengaja. Stage ini hanya mengalikan STFT dengan gain real positif dan melakukan ISTFT dengan panjang asli.

---

## 4. Modul baru dan antarmuka

### 4.1 Modul DSP

File baru: `src/processing/DSP_AdaptiveSpectrum.py`

Modul ini murni DSP. Tidak membaca file, tidak menulis file, dan tidak mengetahui preset. Semua parameter masuk melalui argumen.

```python
from dataclasses import dataclass
import numpy as np
from src.core.CORE_AudioData import AudioData

BANDS_HZ: tuple[tuple[float, float], ...] = (
    (80.0, 300.0),
    (300.0, 800.0),
    (800.0, 2000.0),
    (2000.0, 4000.0),
    (4000.0, 8000.0),
)

@dataclass(frozen=True)
class AdaptiveProfile:
    name: str
    bands_hz: tuple[tuple[float, float], ...]
    percentiles: tuple[float, ...]          # 0 sampai 100, langkah 1
    band_db: np.ndarray                     # bentuk (len(percentiles), len(bands_hz))
    experimental: bool = False

@dataclass(frozen=True)
class AdaptiveStats:
    applied: bool
    strength: float
    reason: str | None
    speech_ratio: float
    gain_min_db: float
    gain_max_db: float
    gain_median_db: float

def apply_adaptive_gain(
    audio: AudioData,
    profile: AdaptiveProfile | None,
    strength: float,
    *,
    smoothing_ms: float = 250.0,
    clamp_db: float = 12.0,
    attenuation_floor_db: float = -15.0,
    boost_ceiling_db: float = 12.0,
) -> tuple[AudioData, AdaptiveStats]:
    ...
```

Fungsi internal yang dapat diuji terpisah:

```python
def band_energy_db(
    samples: np.ndarray,
    sample_rate: int,
    n_fft: int = 2048,
    hop: int = 512,
) -> np.ndarray:
    """Energi per pita per frame, bentuk (n_frames, 5), dB."""

def speech_frame_mask(
    samples: np.ndarray,
    sample_rate: int,
    n_frames: int,
    hop: int = 512,
) -> np.ndarray:
    """Mask speech otomatis, bentuk (n_frames,), bool."""

def quantile_gain_db(
    source_db: np.ndarray,
    mask: np.ndarray,
    profile: AdaptiveProfile,
    *,
    clamp_db: float = 12.0,
    attenuation_floor_db: float = -15.0,
    boost_ceiling_db: float = 12.0,
) -> np.ndarray:
    """Gain per frame dan pita, bentuk (n_frames, 5), dB."""

def smooth_gain_db(
    gain_db: np.ndarray,
    sample_rate: int,
    hop: int = 512,
    smoothing_ms: float = 250.0,
) -> np.ndarray:
    """Temporal smoothing simetris."""

def apply_block_gain(
    samples: np.ndarray,
    gain_db: np.ndarray,
    sample_rate: int,
    n_fft: int = 2048,
    hop: int = 512,
) -> np.ndarray:
    """Terapkan gain blok per pita pada STFT, fase asli dipertahankan."""
```

### 4.2 Kontrak input dan output

| Aspek | Ketentuan |
|---|---|
| Input | `AudioData` float32, mono `(n, 1)` atau stereo `(n, 2)` |
| Output | `AudioData` float32, bentuk dan sample rate sama |
| Durasi | Tidak berubah |
| Kanal | Tidak berubah |
| Stereo | Gain dihitung dari downmix mono, gain yang sama diterapkan ke kedua kanal |
| Bypass | Jika strength 0, profil None, audio kurang dari 1 detik, atau speech tidak terdeteksi |
| Mutasi | Tidak mengubah `audio.samples` milik pemanggil |
| NaN dan Inf | Wajib ditolak atau di-bypass dengan alasan yang tercatat |

Fungsi publik `apply_adaptive_gain` tidak melempar exception untuk audio yang tidak valid. Ia mengembalikan `AudioData` asli dengan `AdaptiveStats.applied=False` dan `reason="invalid_samples"`. Exception hanya boleh terjadi pada kesalahan pemrograman, bukan pada input audio atau profil.

Alasan stereo memakai gain bersama: gain per kanal dapat menggeser stereo image dan membuat panning berubah antar frame. Downmix mono menjaga image tetap stabil. Konsekuensinya, koreksi timbre pada kanal yang sangat berbeda akan kurang tepat. Ini diterima untuk L4 dan dicatat sebagai keterbatasan.

### 4.3 Modul pemuat profil

File baru: `config/CONFIG_AdaptiveProfiles.py`

```python
from src.processing.DSP_AdaptiveSpectrum import AdaptiveProfile

def load_adaptive_profile(name: str) -> AdaptiveProfile | None:
    """Muat profil dari config/adaptive_profiles.json. None jika tidak valid."""

def available_profiles() -> tuple[str, ...]:
    """Nama profil yang tersedia, untuk test dan diagnostik."""
```

Aturan pemuatan:

1. Path dari `ADAPTIVE_PROFILES_PATH` di `config/CONFIG_Settings.py`.
2. File dibaca sekali dan di-cache.
3. JSON rusak, field hilang, bentuk array salah, nilai tidak finite, atau percentiles tidak naik: log warning, kembalikan `None`.
4. Nama profil tidak dikenal: log warning, kembalikan `None`.
5. Aplikasi tetap berjalan tanpa adaptive jika file tidak ada.

---

## 5. Profil target

### 5.1 Format file

File baru: `config/adaptive_profiles.json`

Contoh berikut dipersingkat. File sebenarnya berisi 101 persentil dan 101 baris `band_db` untuk setiap profil.

```json
{
  "version": 1,
  "generated": "2026-12-05",
  "bands_hz": [[80, 300], [300, 800], [800, 2000], [2000, 4000], [4000, 8000]],
  "percentiles": [0, 1, 2, "...", 100],
  "profiles": {
    "furina": {
      "label": "Furina",
      "source_files": 11,
      "speech_frames": 11609,
      "experimental": false,
      "band_db": [[0.0, 0.0, 0.0, 0.0, 0.0], "... 101 baris ..."]
    },
    "lumine": {
      "label": "Lumine",
      "source_files": 6,
      "speech_frames": 980,
      "experimental": true,
      "band_db": [[0.0, 0.0, 0.0, 0.0, 0.0], "... 101 baris ..."]
    }
  }
}
```

Ukuran perkiraan: 101 baris x 5 pita x 2 profil, sekitar 24 KB. Format JSON dipilih karena dapat diperiksa manusia, tidak menambah dependency, dan dapat diregenerasi.

### 5.2 Cara menghasilkan profil

File baru: `scripts/build_adaptive_profiles.py`

Alur:

1. Baca `experiments/v2_1_1/metadata/dataset_manifest.json` dan `segments.csv`.
2. Untuk setiap kategori, ambil file dengan `category` yang sesuai.
3. Decode file dari `cached_path` pada 48 kHz mono, tanpa mengubah file asli.
4. Hitung energi 5 pita per frame dengan STFT 2048 dan hop 512.
5. Pilih frame speech dari `segments.csv`.
6. Hitung persentil 0 sampai 100 untuk setiap pita.
7. Tulis `config/adaptive_profiles.json` lewat file sementara dan `os.replace`.
8. Cetak ringkasan jumlah file, jumlah frame, dan median per pita.

Profil adalah data turunan, bukan dataset. Skrip tidak boleh menulis ke `data/input/referensi`.

### 5.3 Ringkasan profil yang sudah diperiksa

Angka berikut dihitung dari metadata L1 pada 5 Desember 2026, bukan hasil integrasi:

| Profil | File | Frame speech | Median 80-300 | Median 300-800 | Median 800-2000 | Median 2000-4000 | Median 4000-8000 |
|---|---|---|---|---|---|---|---|
| Furina | 11 | 11609 | 0.9 dB | 20.6 dB | 13.0 dB | -0.3 dB | -6.9 dB |
| Lumine | 6 | 980 | 1.3 dB | 21.7 dB | 13.0 dB | 4.0 dB | -1.9 dB |

Interpretasi: Lumine memiliki energi 2000-4000 Hz dan 4000-8000 Hz lebih tinggi dari Furina pada median. Perbedaan ini konsisten dengan karakter Lumine yang lebih terang. Profil Lumine tetap ditandai eksperimental karena jumlah frame speech jauh lebih sedikit dan belum ada validasi listening.

---

## 6. Speech mask otomatis

Eksperimen L2 memakai `segments.csv` untuk memilih frame speech. Aplikasi tidak boleh bergantung pada CSV dataset saat runtime. Karena itu, L4 memakai segmentasi energi rule-based.

Aturan yang diusulkan:

1. Hitung RMS per frame dari downmix mono.
2. `noise_floor_db` = persentil 20 dari RMS frame.
3. `peak_db` = persentil 95 dari RMS frame.
4. `threshold_db` = maksimum dari `noise_floor_db + 10.0` dan `peak_db - 35.0`.
5. Hysteresis: frame masuk speech jika RMS lebih dari `threshold_db + 3.0`, bertahan jika masih di atas `threshold_db - 3.0`.
6. Gabungkan celah antar segmen yang lebih pendek dari 100 ms.
7. Hapus segmen speech yang lebih pendek dari 100 ms.
8. Jika rasio speech kurang dari 5 persen, bypass dengan `reason = "too_little_speech"`.
9. Jika rasio speech lebih dari 95 persen, pakai semua frame dan catat `reason = "mask_dense"`.
10. Jika audio hening atau kurang dari 1 detik, bypass.

Alasan:

1. Tidak membutuhkan label fonem atau file eksternal.
2. Dapat diuji dengan sinyal sintetis.
3. Hysteresis mencegah mask berkedip antar frame.
4. Fallback mencegah stage mematikan seluruh audio ketika segmentasi gagal.

Keterbatasan: musik latar, reverb, dan noise non-stasioner dapat salah diklasifikasi. Fallback semua frame lebih aman daripada memilih frame yang salah, tetapi gain di segmen noise dapat terdengar. Ini harus diuji pada rekaman nyata di L4.

---

## 7. Algoritma gain

### 7.1 Perhitungan gain

Untuk setiap pita `b`:

1. `source_db` = energi pita per frame.
2. `static_db[b]` = median profil target pita `b` dikurangi median `source_db` pada frame speech.
3. `rank` = peringkat `source_db` pada frame speech, dibagi jumlah frame speech.
4. `mapped_db` = interpolasi linear tabel profil target pada persentil `rank * 100`.
5. `raw_gain_db` = `mapped_db - source_db`.
6. Batas bawah = maksimum dari `static_db[b] - 12.0` dan `-15.0`.
7. Batas atas = minimum dari `static_db[b] + 12.0` dan `+12.0`.
8. `gain_db` = clamp `raw_gain_db` ke batas bawah dan batas atas.
9. Frame di luar speech mendapat gain 0.
10. Smoothing temporal 250 ms dengan `uniform_filter1d`, mode `nearest`.
11. Setelah smoothing, frame di luar speech dikembalikan ke 0.
12. Tepi mask diberi fade cosine 20 ms untuk mencegah diskontinuitas gain.
13. Strength: `gain_db = gain_db * strength`, dengan strength 0 sampai 1.

Alasan batas ganda:

1. `clamp_db` 12 dB mencegah gain ekstrem relatif terhadap koreksi statis.
2. `attenuation_floor_db` -15 dB mencegah pita tertentu tenggelam seperti -26 dB.
3. `boost_ceiling_db` +12 dB mencegah penguatan berlebih yang memperkuat noise.

### 7.2 Penerapan gain

1. STFT dengan `n_fft=2048`, `hop_length=512`, window default librosa.
2. Setiap bin frekuensi dipetakan ke satu pita tetap:
   - 80 sampai 300 Hz
   - 300 sampai 800 Hz
   - 800 sampai 2000 Hz
   - 2000 sampai 4000 Hz
   - 4000 sampai 8000 Hz
   - Di bawah 80 Hz dan di atas 8000 Hz mengikuti pita terdekat.
3. Kalikan STFT dengan faktor `10 ** (gain_db / 20)`.
4. ISTFT dengan `length` sama dengan panjang input.
5. Kembalikan float32.

Penerapan blok per pita dipilih karena B2 menunjukkan hasil terbaik. Konsekuensinya, batas pita keras dapat menimbulkan ringing. L4 wajib menguji sine sweep dan file nyata. Jika ringing terukur, fallback ke interpolasi antar pusat pita hanya boleh dilakukan setelah dilaporkan, bukan diam-diam.

### 7.3 Bypass dan alasan

Stage di-bypass jika salah satu kondisi berikut:

| Kondisi | `reason` |
|---|---|
| `strength <= 0.001` | `"strength_zero"` |
| `profile is None` | `"profile_missing"` |
| durasi kurang dari 1 detik | `"too_short"` |
| audio hening | `"silent"` |
| rasio speech kurang dari 5 persen | `"too_little_speech"` |
| input mengandung NaN atau Inf | `"invalid_samples"` |

Bypass mengembalikan `AudioData` dengan sampel yang sama dan `AdaptiveStats.applied=False`. Pipeline menambahkan catatan yang dapat dibaca pengguna, misalnya "Adaptive dilewati: profil tidak tersedia".

---

## 8. Perubahan preset dan UI

### 8.1 Model preset

File: `src/core/CORE_PresetStore.py`

Field baru pada `Preset`:

```python
adaptive_profile: str | None = None
adaptive_strength: float = 0.0
```

Validasi:

1. `adaptive_strength` harus 0 sampai 1.
2. `adaptive_profile` boleh `None` atau string tidak kosong.
3. Nama profil tidak divalidasi terhadap file di `Preset`, karena file dapat berubah. Validasi dilakukan saat runtime.

Serialisasi:

1. `to_dict` menulis kedua field.
2. `from_dict` memakai default `None` dan 0.0 jika field tidak ada.
3. Preset kustom lama tetap termuat tanpa migrasi manual.

Preset bawaan di `config/CONFIG_BuiltinPresets.py`:

| Preset | `adaptive_profile` | `adaptive_strength` |
|---|---|---|
| Lumine | `"lumine"` | 1.0 |
| Furina | `"furina"` | 1.0 |

Alasan: pemilik memilih preset mengaktifkan adaptive 100 persen, sedangkan mode manual tetap 0 persen agar output lama identik.

### 8.2 ProcessParams dan pipeline

File: `src/pipeline/CORE_AudioPipeline.py`

Field baru pada `ProcessParams`:

```python
adaptive_profile: str | None = None
adaptive_strength: float = 0.0
```

Sisipan setelah `shape_spectral_envelope`:

```python
if params.adaptive_profile is not None and params.adaptive_strength > 0.001:
    profile = load_adaptive_profile(params.adaptive_profile)
    shaped, adaptive_stats = apply_adaptive_gain(
        shaped,
        profile,
        params.adaptive_strength,
    )
    if adaptive_stats.applied:
        notes.append(
            f"Adaptive {params.adaptive_strength * 100:.0f}% "
            f"({params.adaptive_profile})"
        )
    else:
        notes.append(f"Adaptive dilewati: {adaptive_stats.reason}")
```

Catatan: `load_adaptive_profile` dan `apply_adaptive_gain` tidak boleh melempar exception ke UI. Semua kegagalan profil menjadi bypass dengan catatan.

### 8.3 UI

File: `src/ui/GUI_TransformControls.py`, `CharacterPanel`

Baris baru setelah Kompresi:

1. Label "Adaptive".
2. `WheelGuardSlider` horizontal, rentang 0 sampai 100, nilai awal 0.
3. Label nilai "0%" atau "100%".
4. Tooltip: "Eksperimental. Menyesuaikan energi 5 pita mengikuti profil preset. 0% mematikan stage."
5. Slider hanya aktif jika profil adaptive tersedia. Mode manual tanpa preset menampilkan slider nonaktif dan label "Nonaktif".

Perubahan metode:

```python
def apply_values(
    self,
    formant_ratio: float | None,
    tilt_db_per_oct: float,
    compression_amount: float,
    target_f0_hz: float | None,
    adaptive_profile: str | None = None,
    adaptive_strength: float = 0.0,
) -> None:
    ...

@property
def adaptive_profile(self) -> str | None:
    ...

@property
def adaptive_strength(self) -> float:
    ...
```

Parameter baru diberi default agar pemanggil lama dan test lama tetap berjalan.

Perilaku:

1. `reset()` memanggil `apply_values(..., None, 0.0)`.
2. `apply_preset()` meneruskan `preset.adaptive_profile` dan `preset.adaptive_strength`.
3. `current_parameters()` menambahkan `adaptive_profile` dan `adaptive_strength` agar preset kustom menyimpan keduanya.
4. Saat pengguna mengubah slider lain, `preset_bar` memang menjadi tidak terpilih. Profil adaptive tetap tersimpan di `CharacterPanel` sampai reset atau preset lain dipilih. Ini disengaja agar pengguna tidak kehilangan profil saat menyetel parameter lain.
5. `set_busy()` menonaktifkan slider saat proses berjalan.

File: `src/ui/CORE_Controllers.py`

1. `process()` meneruskan `adaptive_profile` dan `adaptive_strength` ke `ProcessParams`.
2. Status proses menampilkan "adaptive 100% (furina)" atau "adaptive off".
3. Tidak ada perubahan pada alur export, playback, atau stale output.

Alasan UI hanya satu slider: kontrak meminta parameter lanjutan tidak membanjiri pengguna. Satu slider strength cukup untuk mengontrol kontribusi adaptive. Profil dipilih melalui preset, bukan dropdown terpisah.

---

## 9. Kompatibilitas dan rollback

### 9.1 Kompatibilitas

| Item | Jaminan |
|---|---|
| Preset kustom lama | Field baru default `None` dan 0.0, JSON lama tetap termuat |
| Parameter default | `adaptive_strength=0.0` sehingga pipeline lama identik |
| Output lama | Tidak berubah saat adaptive 0 persen |
| API publik | Tidak ada fungsi lama yang dihapus atau diganti nama |
| Dependency | Tidak ada dependency baru |
| Dataset | Tidak ada file asli yang diubah |
| GUI | Input, rekaman, preview, export, dan drag-and-drop tetap |

Perubahan yang disengaja: preset bawaan Lumine dan Furina akan terdengar berbeda karena adaptive 100 persen. Ini harus dicatat di changelog dan dijelaskan di UI.

### 9.2 Rollback

Tidak ada repositori git di `D:\voice_shifter_v2`. Sebelum L4, buat backup:

```
backup/pre_l4_adaptive_20261205/
  audio_pipeline.py
  preset.py
  presets.py
  components.py
  callbacks.py
  settings.py
  checkpoint.md
```

Rollback cepat:

1. Set `adaptive_strength=0.0` pada preset atau slider. Pipeline kembali ke perilaku lama tanpa menghapus kode.
2. Jika perlu rollback kode, kembalikan file dari folder backup.
3. Hapus `config/adaptive_profiles.json` jika profil bermasalah. Aplikasi tetap berjalan dengan bypass.
4. Tidak ada migrasi data yang tidak dapat dibalik.

---

## 10. Rencana L4 bertahap

L4 dikerjakan dalam urutan berikut. Setiap langkah harus lulus test sebelum langkah berikutnya.

| Langkah | Pekerjaan | Kriteria lulus |
|---|---|---|
| L4.1 | Buat backup file yang akan diubah | Folder backup lengkap, hash file tercatat |
| L4.2 | Buat `scripts/build_adaptive_profiles.py` dan `config/adaptive_profiles.json` | Profil Furina dan Lumine valid, 101 persentil, 5 pita, nilai finite |
| L4.3 | Buat `src/processing/DSP_AdaptiveSpectrum.py` dan unit test sintetis | Bypass, clamp, mask, smoothing, stereo, durasi lulus |
| L4.4 | Buat `config/CONFIG_AdaptiveProfiles.py` dan test pemuatan | File valid, file hilang, JSON rusak, bentuk salah tertangani |
| L4.5 | Tambah field preset, `ProcessParams`, dan sisipan pipeline | Strength 0 menghasilkan sampel identik dengan baseline |
| L4.6 | Tambah slider UI, wiring preset, dan test UI | Preset Lumine/Furina mengaktifkan 100 persen, reset ke 0 |
| L4.7 | Jalankan eksperimen integrasi 3 file x 2 preset, adaptive 0 dan 100 | Audio, metrik, dan grafik tersimpan di `experiments/v2_1_1/audio/l4_integration/` |
| L4.8 | Uji regresi penuh dan smoke test | Semua test lulus, smoke exit 0 |
| L4.9 | Tulis laporan L4 dan update checkpoint | Laporan memuat metrik, artefak, keputusan, dan keterbatasan |

L4.7 harus memakai pitch target preset, bukan pitch 0, karena kondisi aplikasi sebenarnya. Perbandingan yang diminta:

1. Baseline pipeline lama.
2. Adaptive 50 persen.
3. Adaptive 100 persen.
4. Profil Furina pada sumber yang sama.
5. Profil Lumine pada sumber yang sama.

Metrik: LTAS MAE, Wasserstein, spectral flux, peak, RMS, clipping, durasi, NaN/Inf, dan jumlah frame speech. Tidak ada klaim persepsi sebelum listening test.

---

## 11. Rencana pengujian

### 11.1 Unit test baru

File: `tests/test_adaptive_spectral.py`

1. `band_energy_db` menghasilkan bentuk `(n_frames, 5)` dan nilai finite.
2. `speech_frame_mask` mendeteksi tone di antara silence.
3. `speech_frame_mask` memberi fallback semua frame untuk audio terus-menerus.
4. `quantile_gain_db` menghormati clamp 12 dB, floor -15 dB, dan ceiling +12 dB.
5. `quantile_gain_db` memberi gain 0 di luar mask.
6. `smooth_gain_db` mengurangi variasi antar frame.
7. `apply_block_gain` mempertahankan panjang dan fase.
8. `apply_adaptive_gain` bypass pada strength 0 dengan sampel identik.
9. `apply_adaptive_gain` bypass pada profil None.
10. `apply_adaptive_gain` bypass pada audio kurang dari 1 detik.
11. `apply_adaptive_gain` menolak NaN dan Inf.
12. Stereo memakai gain yang sama untuk kedua kanal.

File: `tests/test_adaptive_profiles.py`

1. Profil valid termuat.
2. File hilang mengembalikan None.
3. JSON rusak mengembalikan None.
4. Bentuk `band_db` salah mengembalikan None.
5. Percentiles tidak naik mengembalikan None.
6. Nama tidak dikenal mengembalikan None.
7. Cache tidak membaca file berulang kali.

File: `tests/test_pipeline_adaptive.py`

1. `ProcessParams()` default menghasilkan output identik dengan baseline.
2. `adaptive_strength=0.0` menghasilkan output identik dengan baseline.
3. `adaptive_strength=1.0` dengan profil valid mengubah output tetapi panjang, sample rate, dan jumlah kanal tetap.
4. Profil tidak dikenal di-bypass dan catatan muncul.
5. Peak output tetap -1 dBFS setelah finalize.
6. Tidak ada NaN atau Inf.

File: `tests/test_preset_ui.py` dan `tests/test_presets.py` (perluasan)

1. Slider adaptive default 0 dan nonaktif tanpa preset.
2. Preset Lumine mengaktifkan slider 100 dan profil `lumine`.
3. Preset Furina mengaktifkan slider 100 dan profil `furina`.
4. Reset mengembalikan slider ke 0 dan profil None.
5. `current_parameters` menyertakan kedua field.
6. Simpan dan muat preset kustom mempertahankan kedua field.
7. JSON lama tanpa field baru tetap termuat.

### 11.2 Regression test

1. Simpan output baseline dari pipeline saat ini untuk audio sintetis tetap sebelum L4.
2. Setelah perubahan, jalankan pipeline dengan parameter default dan bandingkan sampel.
3. Jalankan seluruh test suite yang ada, minimal 241 kasus.
4. Jalankan smoke test `python main.py` sampai exit 0.
5. Uji file stereo, file 44.1 kHz, file 10 menit, dan file dengan silence.

### 11.3 Uji artefak

1. Sine sweep 80 Hz sampai 8000 Hz untuk melihat ringing di batas pita.
2. White noise untuk melihat penguatan noise.
3. Rekaman dengan musik latar untuk melihat mask fallback.
4. File dengan clipping dan file hening untuk memastikan bypass.

---

## 12. Risiko dan keterbatasan

| # | Risiko | Dampak | Mitigasi |
|---|---|---|---|
| 1 | Profil dihitung dari referensi mentah, stage setelah pitch | Koreksi berlebihan atau dobel | Kalibrasi L4.7 dengan pitch aktif, bandingkan 50 dan 100 persen |
| 2 | Batas pita keras menimbulkan ringing | Artefak di sekitar 300, 800, 2000, 4000 Hz | Uji sine sweep, siapkan fallback interpolasi |
| 3 | Mask speech salah pada musik atau reverb | Gain masuk ke segmen noise | Fallback semua frame, uji rekaman nyata, batas attenuation |
| 4 | Profil Lumine hanya 980 frame | Profil tidak stabil | Tandai eksperimental, validasi listening |
| 5 | Belum ada listening test | Klaim persepsi belum sah | Listening setelah prototipe L4 |
| 6 | Strength linear dB | Efek tidak terasa pada nilai kecil | Uji 50 persen pada L4.7 |
| 7 | Preset bawaan berubah | Pengguna lama terkejut | Catat di changelog, slider 0 untuk mematikan |
| 8 | Stereo memakai gain bersama | Koreksi kanal berbeda kurang tepat | Pertahankan image, catat keterbatasan |
| 9 | B2 hanya diuji satu sumber | Generalisasi belum terbukti | Uji 3 file x 2 preset pada L4.7 |
| 10 | Profil target absolut | Perbedaan level rekaman memengaruhi gain | Rank mapping bersifat relatif, finalize menormalkan peak |

---

## 13. File yang akan dibuat dan diubah

### 13.1 Dibuat pada L3

| File | Jenis | Keterangan |
|---|---|---|
| `experiments/v2_1_1/reports/L3_INTEGRATION_DESIGN.md` | baru | Dokumen ini |

### 13.2 Akan dibuat pada L4

| File | Jenis | Keterangan |
|---|---|---|
| `src/processing/DSP_AdaptiveSpectrum.py` | baru | Modul DSP B2 |
| `config/CONFIG_AdaptiveProfiles.py` | baru | Pemuat profil |
| `config/adaptive_profiles.json` | baru | Tabel persentil Lumine dan Furina |
| `scripts/build_adaptive_profiles.py` | baru | Generator profil offline |
| `tests/test_adaptive_spectral.py` | baru | Unit test DSP |
| `tests/test_adaptive_profiles.py` | baru | Unit test pemuat |
| `tests/test_pipeline_adaptive.py` | baru | Regression test pipeline |
| `experiments/v2_1_1/audio/l4_integration/` | baru | Audio eksperimen integrasi |
| `experiments/v2_1_1/reports/L4_INTEGRATION.md` | baru | Laporan gate L4 |

### 13.3 Akan diubah pada L4

| File | Perubahan | Alasan |
|---|---|---|
| `config/CONFIG_Settings.py` | Path profil dan konstanta adaptive | Parameter terpusat, tidak tersebar |
| `config/CONFIG_BuiltinPresets.py` | Field adaptive pada Lumine dan Furina | Preset mengaktifkan adaptive |
| `src/core/CORE_PresetStore.py` | Field, validasi, serialisasi | Preset kustom dapat menyimpan adaptive |
| `src/pipeline/CORE_AudioPipeline.py` | Sisipan stage dan catatan | Integrasi pipeline |
| `src/ui/GUI_TransformControls.py` | Slider, label, apply_values, current_parameters | Kontrol pengguna |
| `src/ui/CORE_Controllers.py` | ProcessParams dan status | Wiring UI ke pipeline |
| `tests/test_presets.py` | Test field baru | Cakupan preset |
| `tests/test_preset_ui.py` | Test slider dan preset | Cakupan UI |
| `checkpoint.md` | Status L3 dan L4 | Riwayat proyek |
| `docs/development_log.md` | Entri L3 dan L4 | Riwayat perubahan |

Tidak ada modul DSP lama yang dihapus, diganti nama, atau diubah logikanya.

---

## 14. Persetujuan yang dibutuhkan

Gate L3 meminta persetujuan atas desain berikut sebelum pipeline utama diubah:

1. Modul baru `src/processing/DSP_AdaptiveSpectrum.py` dengan antarmuka pada bagian 4.
2. Profil target Lumine dan Furina dalam `config/adaptive_profiles.json`, Lumine ditandai eksperimental.
3. Posisi stage setelah pitch dan formant, sebelum EQ statis.
4. Speech mask otomatis berbasis energi dengan fallback semua frame.
5. Batas gain: clamp 12 dB, attenuation floor -15 dB, boost ceiling +12 dB, smoothing 250 ms.
6. Slider Adaptive Strength 0 sampai 100 persen di `CharacterPanel`, default 0 untuk manual dan 100 untuk preset bawaan.
7. Field baru `adaptive_profile` dan `adaptive_strength` pada `Preset` dan `ProcessParams`.
8. Rencana L4 bertahap dan kriteria lulus pada bagian 10 dan 11.
9. Backup `backup/pre_l4_adaptive_20261205/` sebelum perubahan kode.

Jika disetujui, L4 dimulai dari L4.1 dan berhenti lagi setelah laporan L4 untuk gate berikutnya. Jika ada yang perlu diubah, sebutkan nomor butir dan keputusan yang diinginkan.
