"""Ekstraksi fitur akustik untuk analisis referensi dan kalibrasi preset.

Modul ini hanya untuk analisis/eksperimen; tidak dipakai pipeline DSP aplikasi.
Semua fungsi bekerja pada array mono float32 dan tidak menulis file.

Resampling dilakukan hanya di memori:
- 16 kHz untuk F0 dan formant (cukup untuk 0–8 kHz).
- 24 kHz untuk fitur spektral/timbre (cukup untuk 0–12 kHz).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf

F0_SR = 16_000
SPECTRAL_SR = 24_000
F0_MIN = 65.0
F0_MAX = 500.0

FORMANT_MIN_HZ = 90.0
FORMANT_MAX_HZ = 5_000.0
FORMANT_MAX_BW_HZ = 500.0

LTAS_BANDS_HZ: tuple[tuple[float, float], ...] = (
    (80.0, 300.0),
    (300.0, 800.0),
    (800.0, 2_000.0),
    (2_000.0, 4_000.0),
    (4_000.0, 8_000.0),
    (8_000.0, 12_000.0),
)


def load_mono(path: str | Path, target_sr: int) -> np.ndarray:
    """Baca file menjadi mono float32 pada sample rate target (di memori)."""
    samples, sample_rate = sf.read(str(path), dtype="float32", always_2d=True)
    mono = samples.mean(axis=1).astype(np.float32)
    if sample_rate != target_sr:
        mono = librosa.resample(mono, orig_sr=sample_rate, target_sr=target_sr)
    return np.ascontiguousarray(mono, dtype=np.float32)


def frame_rms(frames: np.ndarray) -> np.ndarray:
    return np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1)).astype(np.float32)


def voiced_mask(
    rms: np.ndarray, f0: np.ndarray, rel_threshold: float = 0.05
) -> np.ndarray:
    """Frame dianggap voiced bila F0 valid dan energinya di atas ambang relatif."""
    if rms.size == 0:
        return np.zeros(0, dtype=bool)
    threshold = max(1e-5, float(np.max(rms)) * rel_threshold)
    return np.isfinite(f0) & (f0 >= F0_MIN) & (rms >= threshold)


def f0_track(
    samples: np.ndarray,
    sample_rate: int,
    *,
    method: str = "yin",
    frame_length: int = 1024,
    hop_length: int = 160,
) -> np.ndarray:
    """F0 per frame. Frame tidak bersuara = NaN.

    `yin` cepat untuk statistik seluruh dataset; `pyin` lebih stabil untuk
    pelaporan angka akhir pada file terpilih.
    """
    if method == "pyin":
        f0, _voiced, _prob = librosa.pyin(
            samples,
            fmin=F0_MIN,
            fmax=F0_MAX,
            sr=sample_rate,
            frame_length=frame_length,
            hop_length=hop_length,
            fill_na=np.nan,
        )
        return f0.astype(np.float32)

    f0 = librosa.yin(
        samples,
        fmin=F0_MIN,
        fmax=F0_MAX,
        sr=sample_rate,
        frame_length=frame_length,
        hop_length=hop_length,
    )
    # YIN tidak memberi voicing; frame tanpa energi ditandai NaN.
    frames = librosa.util.frame(
        samples, frame_length=frame_length, hop_length=hop_length
    ).T
    rms = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1))
    n = min(len(f0), len(rms))
    f0 = f0[:n].astype(np.float32)
    rms = rms[:n]
    threshold = max(1e-5, float(np.max(rms)) * 0.03) if rms.size else 1e-5
    f0[rms < threshold] = np.nan
    return f0


def f0_statistics(f0: np.ndarray) -> dict:
    """Statistik F0 dalam Hz dan semitone."""
    voiced = f0[np.isfinite(f0)]
    if voiced.size == 0:
        return {
            "f0_median_hz": float("nan"),
            "f0_mean_hz": float("nan"),
            "f0_p10_hz": float("nan"),
            "f0_p90_hz": float("nan"),
            "f0_range_st": float("nan"),
            "f0_iqr_st": float("nan"),
            "voiced_ratio": 0.0,
        }
    p10, p50, p90 = np.percentile(voiced, [10, 50, 90])
    q25, q75 = np.percentile(voiced, [25, 75])
    return {
        "f0_median_hz": float(p50),
        "f0_mean_hz": float(np.mean(voiced)),
        "f0_p10_hz": float(p10),
        "f0_p90_hz": float(p90),
        "f0_range_st": float(12.0 * np.log2(p90 / p10)) if p10 > 0 else float("nan"),
        "f0_iqr_st": float(12.0 * np.log2(q75 / q25)) if q25 > 0 else float("nan"),
        "voiced_ratio": float(voiced.size / f0.size) if f0.size else 0.0,
    }


def hnr_track(
    frames: np.ndarray,
    sample_rate: int,
    f0: np.ndarray,
    *,
    max_frames: int = 4000,
) -> np.ndarray:
    """Harmonic-to-noise ratio per frame (dB) dari puncak autokorelasi."""
    n = min(len(frames), len(f0))
    frames = frames[:n].astype(np.float64)
    f0 = f0[:n]
    if n == 0:
        return np.zeros(0, dtype=np.float32)

    indices = np.flatnonzero(np.isfinite(f0) & (f0 > 0))
    if indices.size > max_frames:
        indices = indices[np.linspace(0, indices.size - 1, max_frames).astype(int)]

    window = np.hanning(frames.shape[1])
    selected = frames[indices] * window
    selected = selected - selected.mean(axis=1, keepdims=True)

    n_fft = 1 << int(np.ceil(np.log2(2 * frames.shape[1] - 1)))
    spectrum = np.fft.rfft(selected, n=n_fft, axis=1)
    ac = np.fft.irfft(spectrum * np.conj(spectrum), n=n_fft, axis=1)[
        :, : frames.shape[1]
    ]
    ac = ac / (ac[:, :1] + 1e-12)

    lags = np.clip(np.round(sample_rate / f0[indices]).astype(int), 1, frames.shape[1] - 2)
    rows = np.arange(ac.shape[0])
    left = ac[rows, lags - 1]
    center = ac[rows, lags]
    right = ac[rows, lags + 1]
    # Interpolasi parabola di sekitar puncak autokorelasi; lag integer saja
    # bias pada F0 tinggi (periode ~50 sampel di 16 kHz).
    denominator = left - 2.0 * center + right
    offset = np.where(
        np.abs(denominator) > 1e-9, 0.5 * (left - right) / denominator, 0.0
    )
    peak = center - 0.25 * (left - right) * offset
    peak = np.clip(peak, 1e-4, 0.999)
    hnr = 10.0 * np.log10(peak / (1.0 - peak))
    return hnr.astype(np.float32)


def spectral_features(
    samples: np.ndarray,
    sample_rate: int,
    *,
    n_fft: int = 1024,
    hop_length: int = 256,
    max_frames: int = 4000,
) -> dict:
    """Fitur spektral pada frame bertenaga (centroid, rolloff, tilt, LTAS)."""
    stft = librosa.stft(
        samples, n_fft=n_fft, hop_length=hop_length, window="hann", center=True
    )
    mag = np.abs(stft)
    freqs = librosa.fft_frequencies(sr=sample_rate, n_fft=n_fft)

    rms = np.sqrt(np.mean(mag**2, axis=0))
    threshold = max(1e-7, float(np.max(rms)) * 0.05)
    indices = np.flatnonzero(rms >= threshold)
    if indices.size > max_frames:
        indices = indices[np.linspace(0, indices.size - 1, max_frames).astype(int)]
    if indices.size == 0:
        indices = np.arange(mag.shape[1])

    selected = mag[:, indices].T  # (frames, bins)
    power = selected**2
    total = power.sum(axis=1) + 1e-12

    centroid = (power * freqs).sum(axis=1) / total
    bandwidth = np.sqrt((power * (freqs[None, :] - centroid[:, None]) ** 2).sum(axis=1) / total)
    cumulative = np.cumsum(power, axis=1)
    rolloff_idx = np.argmax(cumulative >= 0.85 * cumulative[:, -1:], axis=1)
    rolloff = freqs[rolloff_idx]

    # Spectral flatness dari geometri/aritmetika power.
    flatness = np.exp(np.mean(np.log(power + 1e-12), axis=1)) / (
        np.mean(power, axis=1) + 1e-12
    )

    # Tilt: regresi 20*log10(mag) terhadap log2(f), 100 Hz .. 8 kHz.
    band = (freqs >= 100.0) & (freqs <= min(8000.0, sample_rate / 2.0 * 0.95))
    x = np.log2(freqs[band])
    y = 20.0 * np.log10(selected[:, band] + 1e-9)
    x_centered = x - x.mean()
    slope = (y - y.mean(axis=1, keepdims=True)) @ x_centered / (x_centered**2).sum()
    tilt_db_per_oct = slope

    # LTAS ternormalisasi pada 1 kHz (0 dB = rata-rata 800–1200 Hz).
    mean_power = power.mean(axis=0)
    mean_db = 10.0 * np.log10(mean_power + 1e-12)
    ref_band = (freqs >= 800.0) & (freqs <= 1200.0)
    ref = float(np.mean(mean_db[ref_band])) if ref_band.any() else float(np.mean(mean_db))
    ltas = {}
    for low, high in LTAS_BANDS_HZ:
        mask = (freqs >= low) & (freqs < high)
        if mask.any():
            ltas[f"{int(low)}-{int(high)}"] = float(np.mean(mean_db[mask]) - ref)
        else:
            ltas[f"{int(low)}-{int(high)}"] = float("nan")

    return {
        "centroid_hz": float(np.median(centroid)),
        "bandwidth_hz": float(np.median(bandwidth)),
        "rolloff85_hz": float(np.median(rolloff)),
        "flatness": float(np.median(flatness)),
        "tilt_db_per_oct": float(np.median(tilt_db_per_oct)),
        "ltas_db_rel_1khz": ltas,
        "n_spectral_frames": int(indices.size),
    }


def formant_track(
    samples: np.ndarray,
    sample_rate: int,
    f0: np.ndarray,
    *,
    frame_length: int = 400,
    hop_length: int = 160,
    order: int | None = None,
    max_frames: int = 2000,
) -> np.ndarray:
    """Estimasi F1–F4 per frame voiced dengan LPC.

    Mengembalikan array (n_frames, 4); baris tanpa 4 formant valid dibuang.
    Keterbatasan: LPC mengasumsikan all-pole; audio terkompresi/berefek dan
    F0 tinggi dapat menggeser atau menambah puncak palsu.
    """
    pre = np.append(samples[0], samples[1:] - 0.97 * samples[:-1]).astype(np.float32)
    frames = librosa.util.frame(pre, frame_length=frame_length, hop_length=hop_length).T
    n = min(len(frames), len(f0))
    frames = frames[:n]
    f0 = f0[:n]

    rms = frame_rms(frames)
    mask = voiced_mask(rms, f0, rel_threshold=0.10)
    indices = np.flatnonzero(mask)
    if indices.size > max_frames:
        indices = indices[np.linspace(0, indices.size - 1, max_frames).astype(int)]
    if indices.size == 0:
        return np.zeros((0, 4), dtype=np.float32)

    order = order or (2 + sample_rate // 1000)
    window = np.hamming(frame_length)
    results: list[np.ndarray] = []

    for index in indices:
        frame = frames[index].astype(np.float64) * window
        if not np.isfinite(frame).all() or np.max(np.abs(frame)) < 1e-7:
            continue
        try:
            coeffs = librosa.lpc(frame, order=order)
        except (np.linalg.LinAlgError, ValueError):
            continue
        roots = np.roots(coeffs)
        roots = roots[np.imag(roots) >= 0]
        if roots.size == 0:
            continue
        angles = np.arctan2(np.imag(roots), np.real(roots))
        frequencies = angles * sample_rate / (2.0 * np.pi)
        bandwidths = -0.5 * (sample_rate / (2.0 * np.pi)) * np.log(
            np.abs(roots) + 1e-12
        )
        valid = (
            (frequencies >= FORMANT_MIN_HZ)
            & (frequencies <= min(FORMANT_MAX_HZ, sample_rate / 2.0 * 0.95))
            & (bandwidths > 10.0)
            & (bandwidths < FORMANT_MAX_BW_HZ)
        )
        formants = np.sort(frequencies[valid])
        if formants.size >= 4:
            results.append(formants[:4])

    if not results:
        return np.zeros((0, 4), dtype=np.float32)
    return np.asarray(results, dtype=np.float32)


def formant_statistics(formants: np.ndarray) -> dict:
    if formants.size == 0:
        return {
            "f1_hz": float("nan"),
            "f2_hz": float("nan"),
            "f3_hz": float("nan"),
            "f4_hz": float("nan"),
            "formant_dispersion_hz": float("nan"),
            "f2_minus_f1_hz": float("nan"),
            "n_formant_frames": 0,
        }
    median = np.median(formants, axis=0)
    return {
        "f1_hz": float(median[0]),
        "f2_hz": float(median[1]),
        "f3_hz": float(median[2]),
        "f4_hz": float(median[3]),
        "formant_dispersion_hz": float((median[2] - median[0]) / 2.0),
        "f2_minus_f1_hz": float(median[1] - median[0]),
        "n_formant_frames": int(formants.shape[0]),
    }


def dynamic_features(
    samples: np.ndarray,
    sample_rate: int,
    *,
    frame_length: int = 1024,
    hop_length: int = 256,
    silence_dbfs: float = -80.0,
) -> dict:
    """Dinamika level: RMS envelope, crest factor, dynamic range.

    Frame di bawah `silence_dbfs` dianggap silence digital dan tidak dipakai
    untuk persentil, supaya dynamic range tidak meledak menjadi ratusan dB.
    """
    frames = librosa.util.frame(
        samples, frame_length=frame_length, hop_length=hop_length
    ).T
    rms = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1)) + 1e-12
    rms_db = 20.0 * np.log10(rms)
    peak = float(np.max(np.abs(samples))) + 1e-12
    overall_rms = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2))) + 1e-12

    active = rms_db[rms_db >= silence_dbfs]
    if active.size == 0:
        active = rms_db
    p10, p50, p90, p95 = np.percentile(active, [10, 50, 90, 95])
    noise_floor = float(np.percentile(active, 10))
    snr_proxy = float(p90 - noise_floor)
    silence_ratio = float(np.mean(rms_db < silence_dbfs))

    return {
        "peak_dbfs": float(20.0 * np.log10(peak)),
        "rms_dbfs": float(20.0 * np.log10(overall_rms)),
        "crest_factor_db": float(20.0 * np.log10(peak / overall_rms)),
        "rms_p10_dbfs": float(p10),
        "rms_median_dbfs": float(p50),
        "rms_p90_dbfs": float(p90),
        "rms_p95_dbfs": float(p95),
        "dynamic_range_db": float(p90 - p10),
        "noise_floor_dbfs": noise_floor,
        "snr_proxy_db": snr_proxy,
        "silence_ratio": silence_ratio,
        "n_dynamic_frames": int(rms.size),
    }


def prosody_features(
    f0: np.ndarray,
    rms: np.ndarray,
    sample_rate: int,
    hop_length: int,
    *,
    min_pause_ms: float = 50.0,
) -> dict:
    """Statistik prosodi dari track F0/RMS frame-level.

    Yang diukur hanya hal yang bisa dipertanggungjawabkan dari DSP: segmentasi
    voiced/unvoiced, jeda, laju segmen, dan kemiringan kontur F0. Emosi atau
    maksud karakter tidak disimpulkan dari fitur ini.
    """
    n = min(f0.size, rms.size)
    if n == 0:
        return {
            "n_voiced_segments": 0,
            "voiced_segment_rate_per_min": 0.0,
            "median_voiced_segment_ms": float("nan"),
            "pause_ratio": 1.0,
            "median_pause_ms": float("nan"),
            "f0_slope_median_st_per_s": float("nan"),
            "f0_contour_std_st": float("nan"),
        }

    f0 = f0[:n]
    rms = rms[:n]
    voiced = voiced_mask(rms, f0, rel_threshold=0.05)
    frame_seconds = hop_length / float(sample_rate)
    total_seconds = n * frame_seconds

    raw_segments: list[tuple[int, int]] = []
    start = None
    for index, flag in enumerate(voiced):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            raw_segments.append((start, index))
            start = None
    if start is not None:
        raw_segments.append((start, n))

    min_gap = max(1, int(round(min_pause_ms / 1000.0 / frame_seconds)))
    segments: list[tuple[int, int]] = []
    for begin, end in raw_segments:
        if segments and begin - segments[-1][1] < min_gap:
            segments[-1] = (segments[-1][0], end)
        else:
            segments.append((begin, end))

    durations_ms = [(end - begin) * frame_seconds * 1000.0 for begin, end in segments]
    pauses_ms = [
        (segments[i + 1][0] - segments[i][1]) * frame_seconds * 1000.0
        for i in range(len(segments) - 1)
    ]

    slopes: list[float] = []
    for begin, end in segments:
        segment = f0[begin:end]
        segment = segment[np.isfinite(segment) & (segment > 0)]
        if segment.size >= 5:
            times = np.arange(segment.size) * frame_seconds
            semitones = 12.0 * np.log2(segment / np.median(segment))
            slopes.append(float(np.polyfit(times, semitones, 1)[0]))

    voiced_values = f0[voiced & np.isfinite(f0) & (f0 > 0)]
    if voiced_values.size:
        contour = 12.0 * np.log2(voiced_values / np.median(voiced_values))
        contour_std = float(np.std(contour))
    else:
        contour_std = float("nan")

    return {
        "n_voiced_segments": len(segments),
        "voiced_segment_rate_per_min": float(len(segments) / total_seconds * 60.0)
        if total_seconds > 0
        else 0.0,
        "median_voiced_segment_ms": float(np.median(durations_ms))
        if durations_ms
        else float("nan"),
        "pause_ratio": float(1.0 - np.mean(voiced)),
        "median_pause_ms": float(np.median(pauses_ms)) if pauses_ms else float("nan"),
        "f0_slope_median_st_per_s": float(np.median(slopes))
        if slopes
        else float("nan"),
        "f0_contour_std_st": contour_std,
    }


@dataclass
class FileFeatures:
    path: str
    category: str
    duration_s: float
    f0: dict = field(default_factory=dict)
    formants: dict = field(default_factory=dict)
    spectral: dict = field(default_factory=dict)
    dynamics: dict = field(default_factory=dict)
    prosody: dict = field(default_factory=dict)
    hnr_db: float = float("nan")
    noise_floor_dbfs: float = float("nan")
    snr_proxy_db: float = float("nan")
    warnings: list[str] = field(default_factory=list)


def extract_file_features(
    path: str | Path,
    category: str,
    *,
    f0_method: str = "yin",
    max_formant_frames: int = 2000,
) -> FileFeatures:
    """Hitung semua fitur untuk satu file."""
    path = Path(path)
    warnings: list[str] = []

    y_f0 = load_mono(path, F0_SR)
    y_sp = load_mono(path, SPECTRAL_SR)
    duration = y_f0.size / float(F0_SR)

    f0 = f0_track(y_f0, F0_SR, method=f0_method)
    f0_stats = f0_statistics(f0)

    frames = librosa.util.frame(y_f0, frame_length=1024, hop_length=160).T
    hnr = hnr_track(frames, F0_SR, f0)
    hnr_db = float(np.median(hnr)) if hnr.size else float("nan")
    rms = frame_rms(frames)
    prosody = prosody_features(f0, rms, F0_SR, 160)

    formants = formant_track(
        y_f0, F0_SR, f0, max_frames=max_formant_frames
    )
    formant_stats = formant_statistics(formants)
    if formant_stats["n_formant_frames"] < 30:
        warnings.append("frame formant valid < 30; estimasi tidak stabil")

    spectral = spectral_features(y_sp, SPECTRAL_SR)
    dynamics = dynamic_features(y_sp, SPECTRAL_SR)

    noise_floor = dynamics["noise_floor_dbfs"]
    snr_proxy = dynamics["snr_proxy_db"]

    if dynamics["peak_dbfs"] > -0.1:
        warnings.append("peak mendekati/melewati 0 dBFS; kemungkinan clipping")
    if spectral["flatness"] > 0.25:
        warnings.append("spectral flatness tinggi; kemungkinan noise/BGM dominan")
    if f0_stats["voiced_ratio"] < 0.2:
        warnings.append("voiced ratio < 20%; audio banyak silence/noise")

    return FileFeatures(
        path=str(path),
        category=category,
        duration_s=duration,
        f0=f0_stats,
        formants=formant_stats,
        spectral=spectral,
        dynamics=dynamics,
        prosody=prosody,
        hnr_db=hnr_db,
        noise_floor_dbfs=noise_floor,
        snr_proxy_db=snr_proxy,
        warnings=warnings,
    )
