# Known Issues: VoiceShift

Diperbarui: 5 Desember 2026 (setelah L4 adaptive)

| # | Isu | Dampak | Status | Rencana |
|---|---|---|---|---|
| 1 | `qt.gui.icc: fromIccProfile: Failed to parse description` saat startup | Tidak ada; hanya log | Terbuka, non-fatal | Biarkan; catat bila muncul terus |
| 2 | M4A/AAC tidak bisa dimuat soundfile di aplikasi | File `.m4a` tidak bisa dibuka langsung lewat tombol Buka File | Diketahui | Dataset V2 di-decode lewat `QAudioDecoder` ke WAV turunan (`scripts/prepare_reference_dataset.py`); loader aplikasi belum mendukung M4A |
| 3 | MP3 tidak dijamin (baca/tulis) | Sebagian file MP3 mungkin ditolak | Belum diuji | Diuji di L2, hasil dicatat |
| 4 | Formant, tilt, dan compression sudah tersedia di V2 | Kontrol karakter ada di panel Transformasi; preset Lumine/Furina memakainya | Selesai (V2) | Kualitas subjektif menunggu listening test |
| 5 | Uji offline nyata belum dijalankan | Status §14.5 "berjalan tanpa internet" = BELUM_DIUJI | Selesai di L9 | Audit statis + runtime `socket` diblokir; lihat §12.1 |
| 6 | `requests`/`urllib3`/`ssl` dimuat sebagai dependency transitif librosa/pooch | Tidak ada koneksi keluar; dibuktikan dengan memblokir `socket.connect` | Diketahui | Dijelaskan di laporan §12.1 |
| 7 | Kualitas noise reduction subjektif belum dinilai | Kejernihan belum terbukti di telinga pemilik | Ditutup atas keputusan pemilik (G10) | Penilaian telinga tidak dilakukan agen; bukti objektif §12.7 |
| 8 | ~~Playback WAV sudah diuji; format lain belum~~ | FLAC/OGG load + playback diuji di L9 (`test_player_formats.py`) | Selesai | - |
| 9 | Artefak pitch shift pada nilai ekstrem | Kualitas menurun di ±12 semitone | Diharapkan | Peringatan UI, diuji di L5 |
| 10 | QtMultimedia 6.12 memakai backend FFmpeg bawaan, bukan WMF | Format playback berbeda dari dugaan awal | Diketahui | Dicatat di laporan uji |
| 11 | Dialog file native dan drag dari Explorer belum diuji dengan mouse fisik | Jalur UI belum terbukti lewat interaksi nyata | Terbuka | Uji manual saat G3 review |
| 12 | Auto-stop 5 menit diuji dengan ambang 1 detik, bukan durasi nyata | Batas nyata belum dijalankan | Sebagian | Dapat diuji saat demo |
| 13 | Ganti device input belum diuji | Hanya device default yang terbukti | Terbuka | Uji manual bila diperlukan |
| 14 | `QTest.qWait` memicu `input overflow` PortAudio | Hanya pada skrip uji, bukan alur aplikasi | Diketahui | Tidak memakai qWait untuk uji rekaman |
| 15 | NR kekuatan tinggi dapat menimbulkan musical noise | Suara terdengar "berair" atau konsonan tumpul | Diharapkan | Batasi kekuatan, uji mendengar |
| 16 | NR memproses STFT seluruh file | 60 s mono = 3,06 s; 10 menit ≈ 30 s dan memori ratusan MB | Diketahui | Default mati; catat di README |
| 17 | Headroom +24 dB pada rekaman pelan ikut menguatkan noise | Noise terdengar lebih jelas bila NR mati | Diharapkan | Aktifkan NR bila perlu |
| 18 | Preprocessing berjalan otomatis di pipeline, belum punya kontrol UI | NR hanya bisa diaktifkan lewat parameter kode, belum ada toggle | Sementara | Toggle NR di L8 |
| 19 | Analisis visual berjalan di UI thread | File 10 menit dapat membekukan UI ±1,1 s | Diketahui | Pindah ke worker bila perlu |
| 20 | Waveform stereo ditampilkan sebagai mono mix | Kanal kiri/kanan tidak terlihat terpisah | Diketahui | Cukup untuk demo; dapat diubah |
| 21 | FFT memakai satu segmen 4096 sampel | Bukan rata-rata seluruh file | Diketahui | Bisa ditingkatkan nanti |
| 22 | ~~Estimasi f0 belum tampil di UI~~ | Selesai di L9: f0 perkiraan tampil di metadata sumber | Selesai | - |
| 23 | Tidak ada zoom/pan/colorbar di visualisasi | Analisis visual terbatas | Diketahui | Toolbar Matplotlib dapat ditambah |
| 24 | Panggilan pitch pertama memicu kompilasi numba | Klik Proses pertama 3,4 s (pernah ±20 s saat CPU sibuk) untuk audio 3 s | Diketahui | Pemanasan JIT saat startup direncanakan L8 |
| 25 | ~~Peak hasil pitch bergeser di atas −6 dBFS~~ | Selesai di L8: semua output dinormalisasi −1 dBFS | Selesai | - |
| 26 | File hasil dapat bertahan di `data/temp` sampai aplikasi dibuka lagi | Backend FFmpeg Qt menahan handle >10 s setelah window ditutup | Diketahui | `proc_*.wav` dihapus saat startup |
| 27 | Tutup jendela saat memproses membekukan UI ±2,3 s | Menunggu worker selesai; tidak ada pembatalan | Diketahui | Tambah tombol Batal bila diperlukan |
| 28 | Belum ada A/B sinkron asli vs hasil | Perbandingan hanya visual dan pemutaran terpisah | Diketahui | Dapat ditambah di L8 |
| 29 | Estimator f0 autokorelasi bias pada nada rendah | −12 st: 95,7 Hz vs 90,9 Hz sebenarnya | Diketahui | Pakai `pyin` untuk pengukuran; estimator hanya internal |
| 30 | Shelf EQ hanya setengah gain di frekuensi corner | +12 dB di 80 Hz berarti +6 dB @ 80 Hz, +12 dB di bawahnya | Diharapkan (RBJ) | Dijelaskan di laporan; kurva respons bisa ditambah |
| 31 | Q band peaking tetap 0,7 | Tidak bisa menyetel lebar pita | Diketahui | Bisa ditambah slider Q di versi berikutnya |
| 32 | Band 12 kHz dilewati pada SR ≤ 26,6 kHz | Tidak ada indikator di UI | Diketahui | Tampilkan status bila file 16 kHz diproses |
| 33 | Slider bipolar terisi dari kiri | Nilai negatif tetap terlihat "terisi" | Diketahui | Fill dari titik nol belum diimplementasikan |
| 34 | Belum ada kurva respons EQ di UI | Penyetelan hanya berdasarkan dengar | Diketahui | Dapat ditambah di L8 |
| 35 | Kualitas tonal EQ belum dinilai subjektif | Syarat §7.5 "tidak tipis/tajam" belum terbukti | Ditutup atas keputusan pemilik (G10) | Verifikasi objektif §12.7; penilaian telinga ada pada pemilik |
| 36 | Nilai preset dibulatkan saat diterapkan | EQ 1 dB, brightness 0,5 dB; JSON bisa lebih halus | Diharapkan | Dokumentasikan di README |
| 37 | Preset tidak menyimpan NR | `nr_enabled` ada di skema tetapi belum ada kontrol UI | Sementara | NR UI menyusul bila diminta |
| 38 | ~~Window minimum 1280×920~~ | Panel kiri kini berada di `QScrollArea`; minimum 1120×640 | Selesai | Scrollbar vertikal muncul otomatis saat layar pendek |
| 39 | Semua output dinormalisasi ke −1 dBFS | Perbedaan kenyaringan antar-preset hilang | Diharapkan (arsitektur §6) | Dapat dibuat opsi tanpa normalisasi |
| 40 | Ekspor hanya 16-bit | Tidak ada pilihan 24-bit | Diketahui | Cukup untuk kontrak saat ini |
| 41 | Tidak ada metadata di file hasil | Judul/artist tidak ditulis | Diketahui | Dapat ditambah bila diminta |
| 42 | Noise reduction belum bisa diaktifkan dari UI | Fitur ada di pipeline tetapi tidak terjangkau pengguna | Terbuka | Tambah toggle bila diminta |
| 43 | Perbandingan waveform memakai level absolut | Hasil terlihat lebih besar karena normalisasi −1 dBFS | Diharapkan | Asli digambar di atas hasil agar tetap terlihat |
| 44 | f0 perkiraan hanya dari 10 detik pertama | Nada di bagian akhir file tidak tercermin | Diketahui | Cukup sebagai informasi |

## V2 dan V2.1.1: isu baru (5 Desember 2026)

| # | Isu | Dampak | Status | Rencana |
|---|---|---|---|---|
| 45 | Target F0 dibatasi ±18 st | File F0 sangat rendah (mis. 112 Hz) tidak mencapai 322 Hz; hasil 307–313 Hz | Diharapkan | Batas keamanan; jelaskan di UI/laporan |
| 46 | Formant LPC tidak presisi | F1 bisa turun pada sinyal creaky + shift ekstrem; bukan bukti kualitas | Diketahui | Hanya indikator arah; listening test |
| 47 | DR referensi tidak tercapai penuh | Output DR 37–39 dB vs referensi 20–29 dB | Diharapkan | Hindari pumping; amount 0.80–0.85 |
| 48 | Listening test belum dilakukan | Kualitas subjektif (artefak, kewajaran formant) belum terbukti | Terbuka | Pengguna menilai file di `data/output/eksperimen_v2/` |
| 49 | `nbconvert` hanya dev-only | Menambah paket di venv, bukan runtime aplikasi | Diketahui | Tidak dijadikan dependency aplikasi |
| 50 | Playback FLAC kadang flaky di suite penuh | Satu kegagalan intermiten Qt Multimedia; lulus saat diulang | Diketahui | Bukan regresi DSP; pantau |
| 51 | Preset Furina memakai 320 Hz, median referensi 329 Hz | Register sedikit lebih rendah dari median | Diharapkan | Dipilih agar tidak overshoot; dapat diubah di `config/CONFIG_BuiltinPresets.py` |
| 52 | Breathiness belum diimplementasikan | Kesan berangin belum tersedia | Terbuka | Di luar lingkup tugas ini |
| 53 | Dataset sumber berasal dari M4A | Kualitas/noise bervariasi; HF bisa terpotong | Diketahui | Catat di laporan; gunakan WAV bila ada |
| 54 | Adaptive 100 persen mengubah YIN median pada satu file | 08.00(3) Lumine 320.2 ke 329.9 Hz; pyin baseline dan adaptive identik 331.28 Hz | Diketahui, bukan perubahan pitch | Gunakan pyin untuk verifikasi F0 |
| 55 | Pita 80-300 Hz belum mencapai target adaptive | Target relatif sekitar -12 dB, output 0 persen +7 sampai +10 dB, output 100 persen +1.5 sampai +3 dB | Diharapkan | Floor -15 dB mencegah pita tenggelam |
| 56 | Ringing batas pita adaptive belum dinilai | Artefak di sekitar 300, 800, 2000, 4000 Hz belum terbukti secara persepsi | Terbuka | Uji sine sweep dan listening |
| 57 | Listening test adaptive belum | Kualitas subjektif 18 file L4 belum terbukti | Terbuka | Pemilik menilai file di `experiments/v2_1_1/audio/l4_integration/` |
| 58 | Preset bawaan berubah suara karena adaptive 100 persen | Lumine dan Furina terdengar berbeda dari V2 | Diharapkan | Slider Adaptive 0 persen mematikan stage |
| 59 | L5 belum menguji file 10 menit, drag-and-drop fisik, dan speaker fisik | Jalur panjang dan interaksi nyata belum terbukti | Terbuka | Uji bila diperlukan sebelum L6 |
| 60 | Uji mikrofon L5 hanya device default 1 detik | Device eksternal dan ucapan nyata belum diuji | Terbatas | Uji manual dengan mikrofon pengguna bila perlu |
| 61 | Listening test L6 belum | 6 pasangan A/B belum dinilai; klaim naturalness belum dibuat | Terbuka | Pemilik mengisi `experiments/v2_1_1/reports/L6_LISTENING_SHEET.csv` |
| 62 | Penyamaan loudness L6 memakai RMS, bukan LUFS | RMS tidak memperhitungkan weighting persepsi | Diketahui | Cukup untuk menghilangkan selisih level; LUFS dapat ditambah bila diperlukan |
