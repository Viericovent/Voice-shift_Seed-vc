"""Utilitas eksperimen L2 V2.1.1.

Semua fungsi di sini hanya dipakai skrip eksperimen di folder ini. Tidak ada
modul ini yang diimpor pipeline aplikasi.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from scipy.stats import rankdata

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from experiments.shared.ANALYSIS_ReferenceFeatures import f0_track, load_mono

META_DIR = PROJECT_ROOT / "experiments" / "v2_1_1" / "metadata"
AUDIO_DIR = PROJECT_ROOT / "experiments" / "v2_1_1" / "audio"
ANALYSIS_DIR = PROJECT_ROOT / "experiments" / "v2_1_1" / "analysis"
CONFIG_DIR = PROJECT_ROOT / "experiments" / "v2_1_1" / "configs"

BANDS_HZ = ((80.0, 300.0), (300.0, 800.0), (800.0, 2000.0), (2000.0, 4000.0), (4000.0, 8000.0))
BAND_LABELS = ("80-300", "300-800", "800-2000", "2000-4000", "4000-8000")
N_FFT = 2048
HOP = 512
SR = 48000


def load_manifest() -> list[dict]:
    path = META_DIR / "dataset_manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))["files"]


def load_segments() -> list[dict]:
    path = META_DIR / "segments.csv"
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def file_row(file_id: str, manifest: list[dict] | None = None) -> dict:
    rows = manifest if manifest is not None else load_manifest()
    return next(row for row in rows if row["file_id"] == file_id)


def load_audio(file_id: str) -> tuple[np.ndarray, int, dict]:
    row = file_row(file_id)
    y = load_mono(row["cached_path"], SR)
    return y.astype(np.float32), SR, row


def frame_mask(file_id: str, n_frames: int, hop: int = HOP, sr: int = SR) -> np.ndarray:
    mask = np.zeros(n_frames, dtype=bool)
    frame_times = np.arange(n_frames, dtype=np.float64) * hop / float(sr)
    for segment in load_segments():
        if segment["file_id"] != file_id or segment["label"] != "speech":
            continue
        start = float(segment["start_s"])
        end = float(segment["end_s"])
        mask |= (frame_times >= start) & (frame_times < end)
    return mask


def stft_band_db(
    y: np.ndarray,
    sr: int = SR,
    n_fft: int = N_FFT,
    hop: int = HOP,
    bands: tuple[tuple[float, float], ...] = BANDS_HZ,
) -> tuple[np.ndarray, np.ndarray]:
    """Energi per pita per frame dalam dB."""
    stft = librosa.stft(y.astype(np.float64), n_fft=n_fft, hop_length=hop)
    power = np.abs(stft) ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    columns = []
    for low, high in bands:
        selection = (freqs >= low) & (freqs < high)
        if not np.any(selection):
            columns.append(np.full(power.shape[1], -120.0))
            continue
        band_power = np.mean(power[selection, :], axis=0)
        columns.append(10.0 * np.log10(band_power + 1e-12))
    return np.stack(columns, axis=1), stft


def target_band_frames(category: str, manifest: list[dict] | None = None) -> np.ndarray:
    """Kumpulkan frame speech dari semua file target untuk distribusi pita."""
    rows = [row for row in (manifest or load_manifest()) if row["category"] == category]
    chunks = []
    for row in rows:
        y = load_mono(row["cached_path"], SR)
        band_db, _ = stft_band_db(y, SR)
        mask = frame_mask(row["file_id"], band_db.shape[0])
        if np.any(mask):
            chunks.append(band_db[mask])
    if not chunks:
        raise ValueError(f"Tidak ada frame speech untuk kategori {category}")
    return np.vstack(chunks)


def static_gain_db(source_db: np.ndarray, source_mask: np.ndarray, target_db: np.ndarray) -> np.ndarray:
    """Gain statis dari selisih median distribusi pita."""
    return np.median(target_db, axis=0) - np.median(source_db[source_mask], axis=0)


def quantile_gain_db(
    source_db: np.ndarray,
    source_mask: np.ndarray,
    target_db: np.ndarray,
    *,
    clamp_db: float = 12.0,
    rank_scope: str = "all",
) -> np.ndarray:
    """Pemetaan kuantil per pita, hanya pada frame speech.

    rank_scope="all" memberi peringkat pada semua frame termasuk silence.
    rank_scope="speech" memberi peringkat hanya pada frame speech sehingga
    distribusi sumber dan target dibandingkan pada domain yang sama.
    """
    if rank_scope not in {"all", "speech"}:
        raise ValueError(f"rank_scope tidak dikenal: {rank_scope}")
    n_frames, n_bands = source_db.shape
    gain = np.zeros_like(source_db)
    static = static_gain_db(source_db, source_mask, target_db)
    if rank_scope == "speech":
        n_speech = int(np.count_nonzero(source_mask))
        percentiles = rankdata(source_db[source_mask], method="average", axis=0) / float(n_speech)
        for band in range(n_bands):
            mapped = np.percentile(target_db[:, band], percentiles[:, band] * 100.0)
            raw = mapped - source_db[source_mask, band]
            gain[source_mask, band] = np.clip(raw, static[band] - clamp_db, static[band] + clamp_db)
        return gain
    percentiles = rankdata(source_db, method="average", axis=0) / float(n_frames)
    for band in range(n_bands):
        mapped = np.percentile(target_db[:, band], percentiles[:, band] * 100.0)
        raw = mapped - source_db[:, band]
        raw = np.clip(raw, static[band] - clamp_db, static[band] + clamp_db)
        gain[:, band] = raw
    gain[~source_mask, :] = 0.0
    return gain


def smooth_gain(gain_db: np.ndarray, sr: int = SR, hop: int = HOP, ms: float = 100.0) -> np.ndarray:
    frames = max(1, int(round(ms * sr / 1000.0 / hop)))
    if frames <= 1:
        return gain_db.copy()
    return uniform_filter1d(gain_db, size=frames, axis=0, mode="nearest")


def apply_band_gain(
    y: np.ndarray,
    gain_db: np.ndarray,
    sr: int = SR,
    n_fft: int = N_FFT,
    hop: int = HOP,
) -> np.ndarray:
    """Terapkan gain per frame dan pita pada STFT, fase asli dipertahankan."""
    stft = librosa.stft(y.astype(np.float64), n_fft=n_fft, hop_length=hop)
    freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
    centers = np.array([np.sqrt(low * high) for low, high in BANDS_HZ])
    n_frames = stft.shape[1]
    if gain_db.shape[0] != n_frames:
        gain_db = np.resize(gain_db, (n_frames, gain_db.shape[1]))
    shaped = np.empty_like(stft)
    for frame in range(n_frames):
        curve = np.interp(freqs, centers, gain_db[frame], left=gain_db[frame, 0], right=gain_db[frame, -1])
        shaped[:, frame] = stft[:, frame] * (10.0 ** (curve / 20.0))
    return librosa.istft(shaped, hop_length=hop, length=len(y)).astype(np.float32)


def safe_metrics(
    y: np.ndarray,
    sr: int,
    *,
    reference_db: np.ndarray | None = None,
    target_db: np.ndarray | None = None,
    file_id: str | None = None,
) -> dict:
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2))) if y.size else 0.0
    band_db, stft = stft_band_db(y, sr)
    mask = frame_mask(file_id, band_db.shape[0]) if file_id else np.ones(band_db.shape[0], dtype=bool)
    log_mag = np.log(np.abs(stft) + 1e-9)
    flux = float(np.mean(np.abs(np.diff(log_mag, axis=1)))) if log_mag.shape[1] > 1 else 0.0
    result = {
        "peak_dbfs": round(20.0 * np.log10(max(peak, 1e-12)), 3),
        "rms_dbfs": round(20.0 * np.log10(max(rms, 1e-12)), 3),
        "clipping_ratio": round(float(np.mean(np.abs(y) >= 0.999)), 8),
        "nan_inf": bool(not np.all(np.isfinite(y))),
        "duration_s": round(y.size / float(sr), 3),
        "spectral_flux": round(flux, 6),
    }
    if reference_db is not None and target_db is not None:
        source_median = np.median(reference_db[mask], axis=0)
        target_median = np.median(target_db, axis=0)
        result["ltas_mae_db"] = round(float(np.mean(np.abs(source_median - target_median))), 3)
    return result


def save_wav(path: Path, y: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.clip(y, -1.0, 1.0).astype(np.float32), sr, subtype="PCM_16")


def normalize_peak(y: np.ndarray, peak_dbfs: float = -1.0) -> np.ndarray:
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak <= 0.0:
        return y.astype(np.float32, copy=True)
    target = 10.0 ** (peak_dbfs / 20.0)
    return (y * (target / peak)).astype(np.float32)


def normalize_loudness(
    y: np.ndarray,
    target_rms_dbfs: float = -20.0,
    peak_dbfs: float = -1.0,
) -> np.ndarray:
    """Samakan RMS, tetapi jangan melewati batas peak."""
    data = y.astype(np.float64)
    rms = float(np.sqrt(np.mean(data**2))) if data.size else 0.0
    peak = float(np.max(np.abs(data))) if data.size else 0.0
    if rms <= 0.0 or peak <= 0.0:
        return y.astype(np.float32, copy=True)
    rms_gain = 10.0 ** ((target_rms_dbfs - 20.0 * np.log10(rms)) / 20.0)
    peak_gain = (10.0 ** (peak_dbfs / 20.0)) / peak
    gain = min(rms_gain, peak_gain)
    return (data * gain).astype(np.float32)


def relative_band_db(band_db: np.ndarray, reference_band: int = 2) -> np.ndarray:
    """Energi pita relatif terhadap pita referensi, biasanya 800-2000 Hz."""
    return band_db - band_db[:, [reference_band]]


def write_json(path: Path, payload: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def f0_contour(y: np.ndarray, sr: int = SR) -> np.ndarray:
    analysis = librosa.resample(y.astype(np.float64), orig_sr=sr, target_sr=16000)
    return f0_track(analysis, 16000, method="yin")


__all__ = [
    "ANALYSIS_DIR",
    "AUDIO_DIR",
    "BANDS_HZ",
    "BAND_LABELS",
    "CONFIG_DIR",
    "HOP",
    "META_DIR",
    "N_FFT",
    "PROJECT_ROOT",
    "SR",
    "apply_band_gain",
    "f0_contour",
    "file_row",
    "frame_mask",
    "load_audio",
    "load_manifest",
    "load_segments",
    "normalize_loudness",
    "normalize_peak",
    "quantile_gain_db",
    "relative_band_db",
    "safe_metrics",
    "save_wav",
    "smooth_gain",
    "static_gain_db",
    "stft_band_db",
    "target_band_frames",
    "write_json",
]
