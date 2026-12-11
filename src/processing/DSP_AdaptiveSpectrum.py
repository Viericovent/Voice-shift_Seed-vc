"""Adaptive spectral gain berbasis STFT untuk VoiceShift V2.1.1.

Modul ini mengimplementasikan metode B2 dari eksperimen L2: energi 5 pita
per frame, pemetaan kuantil pada frame speech, clamp gain, smoothing 250 ms,
dan penerapan blok per pita pada STFT. Modul ini tidak membaca atau menulis
file. Semua parameter masuk melalui argumen.

Stage ini opsional. Strength 0, profil None, audio pendek, audio hening, atau
mask yang gagal akan menghasilkan bypass dengan sampel yang tidak berubah.
"""

from __future__ import annotations

from dataclasses import dataclass

import librosa
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.stats import rankdata

from config.CONFIG_Settings import (
    ADAPTIVE_ATTENUATION_FLOOR_DB,
    ADAPTIVE_BANDS_HZ,
    ADAPTIVE_BOOST_CEILING_DB,
    ADAPTIVE_CLAMP_DB,
    ADAPTIVE_FADE_MS,
    ADAPTIVE_HOP,
    ADAPTIVE_MIN_DURATION_S,
    ADAPTIVE_N_FFT,
    ADAPTIVE_SMOOTHING_MS,
)
from src.core.CORE_AudioData import AudioData

BANDS_HZ = ADAPTIVE_BANDS_HZ
N_FFT = ADAPTIVE_N_FFT
HOP = ADAPTIVE_HOP
SMOOTHING_MS = ADAPTIVE_SMOOTHING_MS
CLAMP_DB = ADAPTIVE_CLAMP_DB
ATTENUATION_FLOOR_DB = ADAPTIVE_ATTENUATION_FLOOR_DB
BOOST_CEILING_DB = ADAPTIVE_BOOST_CEILING_DB
MIN_DURATION_S = ADAPTIVE_MIN_DURATION_S
FADE_MS = ADAPTIVE_FADE_MS


@dataclass(frozen=True)
class AdaptiveProfile:
    """Tabel persentil energi pita untuk satu karakter target."""

    name: str
    bands_hz: tuple[tuple[float, float], ...]
    percentiles: tuple[float, ...]
    band_db: np.ndarray
    experimental: bool = False

    def __post_init__(self) -> None:
        name = str(self.name).strip()
        if not name:
            raise ValueError("Nama profil adaptive tidak boleh kosong.")
        bands = tuple((float(low), float(high)) for low, high in self.bands_hz)
        if not bands:
            raise ValueError("Profil adaptive harus memiliki minimal satu pita.")
        for low, high in bands:
            if not 0.0 < low < high:
                raise ValueError(f"Batas pita tidak valid: {low}-{high} Hz")

        percentiles = tuple(float(value) for value in self.percentiles)
        if len(percentiles) < 2:
            raise ValueError("Profil adaptive membutuhkan minimal dua persentil.")
        steps = np.diff(np.asarray(percentiles, dtype=np.float64))
        if not np.all(steps > 0.0):
            raise ValueError("Persentil profil adaptive harus naik.")
        if percentiles[0] < 0.0 or percentiles[-1] > 100.0:
            raise ValueError("Persentil profil adaptive harus 0 sampai 100.")

        band_db = np.asarray(self.band_db, dtype=np.float64)
        if band_db.ndim != 2:
            raise ValueError("band_db profil adaptive harus 2 dimensi.")
        if band_db.shape != (len(percentiles), len(bands)):
            raise ValueError(
                "Bentuk band_db harus (jumlah persentil, jumlah pita), "
                f"bukan {band_db.shape}."
            )
        if not np.all(np.isfinite(band_db)):
            raise ValueError("band_db profil adaptive mengandung NaN atau Inf.")

        object.__setattr__(self, "name", name)
        object.__setattr__(self, "bands_hz", bands)
        object.__setattr__(self, "percentiles", percentiles)
        object.__setattr__(self, "band_db", band_db)


@dataclass(frozen=True)
class AdaptiveStats:
    """Ringkasan hasil stage adaptive untuk catatan dan pengujian."""

    applied: bool
    strength: float
    reason: str | None
    speech_ratio: float
    gain_min_db: float
    gain_max_db: float
    gain_median_db: float


def _as_mono_float(samples: np.ndarray) -> np.ndarray:
    data = np.asarray(samples, dtype=np.float64)
    if data.ndim == 2:
        data = data.mean(axis=1)
    if data.ndim != 1:
        raise ValueError("samples harus 1D atau 2D (n_samples, n_channels).")
    if data.size == 0:
        raise ValueError("samples tidak boleh kosong.")
    if not np.all(np.isfinite(data)):
        raise ValueError("samples mengandung NaN atau Inf.")
    return data


def _band_index_map(freqs: np.ndarray, bands: tuple[tuple[float, float], ...]) -> np.ndarray:
    index = np.zeros(freqs.size, dtype=int)
    for band, (low, high) in enumerate(bands):
        index[(freqs >= low) & (freqs < high)] = band
    index[freqs < bands[0][0]] = 0
    index[freqs >= bands[-1][1]] = len(bands) - 1
    return index


def band_energy_db(
    samples: np.ndarray,
    sample_rate: int,
    n_fft: int = N_FFT,
    hop: int = HOP,
    bands: tuple[tuple[float, float], ...] = BANDS_HZ,
) -> np.ndarray:
    """Energi per pita per frame dalam dB, bentuk (n_frames, n_bands)."""
    data = _as_mono_float(samples)
    stft = librosa.stft(data, n_fft=n_fft, hop_length=hop)
    power = np.abs(stft) ** 2
    freqs = librosa.fft_frequencies(sr=sample_rate, n_fft=n_fft)
    columns: list[np.ndarray] = []
    for low, high in bands:
        selection = (freqs >= low) & (freqs < high)
        if not np.any(selection):
            columns.append(np.full(power.shape[1], -120.0))
            continue
        band_power = np.mean(power[selection, :], axis=0)
        columns.append(10.0 * np.log10(band_power + 1e-12))
    return np.stack(columns, axis=1)


def _runs(mask: np.ndarray) -> list[tuple[int, int, bool]]:
    padded = np.concatenate(([False], np.asarray(mask, dtype=bool), [False]))
    changes = np.flatnonzero(padded[1:] != padded[:-1])
    if changes.size == 0:
        return []
    starts = changes[0::2]
    ends = changes[1::2]
    return [(int(start), int(end), bool(mask[start])) for start, end in zip(starts, ends)]


def _fill_short_false_runs(mask: np.ndarray, minimum: int) -> None:
    if minimum <= 1:
        return
    for start, end, value in _runs(mask):
        if value or start == 0 or end == mask.size:
            continue
        if end - start < minimum:
            mask[start:end] = True


def _remove_short_true_runs(mask: np.ndarray, minimum: int) -> None:
    if minimum <= 1:
        return
    for start, end, value in _runs(mask):
        if value and end - start < minimum:
            mask[start:end] = False


def speech_frame_mask(
    samples: np.ndarray,
    sample_rate: int,
    n_frames: int,
    hop: int = HOP,
) -> np.ndarray:
    """Mask speech otomatis berbasis energi frame.

    Aturan: noise floor persentil 20, peak persentil 95, hysteresis 3 dB,
    gap kurang dari 100 ms diisi, segmen speech kurang dari 100 ms dibuang.
    Jika rentang peak dan noise floor kurang dari 15 dB, audio dianggap
    speech padat dan semua frame dipakai.
    """
    data = _as_mono_float(samples)
    if n_frames <= 0:
        return np.zeros(0, dtype=bool)

    rms = librosa.feature.rms(
        y=data,
        frame_length=N_FFT,
        hop_length=hop,
        center=True,
    )[0]
    if rms.size != n_frames:
        rms = np.resize(rms, n_frames)
    rms_db = 20.0 * np.log10(np.maximum(rms, 1e-12))

    noise_floor = float(np.percentile(rms_db, 20))
    peak = float(np.percentile(rms_db, 95))
    if peak - noise_floor < 15.0:
        return np.ones(n_frames, dtype=bool)

    threshold = max(noise_floor + 10.0, peak - 35.0)
    high = threshold + 3.0
    low = threshold - 3.0

    mask = np.zeros(n_frames, dtype=bool)
    active = False
    for index, value in enumerate(rms_db):
        if active:
            if value < low:
                active = False
        elif value >= high:
            active = True
        mask[index] = active

    gap_frames = max(1, int(round(0.1 * sample_rate / float(hop))))
    min_frames = max(1, int(round(0.1 * sample_rate / float(hop))))
    _fill_short_false_runs(mask, gap_frames)
    _remove_short_true_runs(mask, min_frames)
    return mask


def quantile_gain_db(
    source_db: np.ndarray,
    mask: np.ndarray,
    profile: AdaptiveProfile,
    *,
    clamp_db: float = CLAMP_DB,
    attenuation_floor_db: float = ATTENUATION_FLOOR_DB,
    boost_ceiling_db: float = BOOST_CEILING_DB,
) -> np.ndarray:
    """Gain per frame dan pita dari pemetaan kuantil pada frame speech."""
    source = np.asarray(source_db, dtype=np.float64)
    active = np.asarray(mask, dtype=bool)
    if source.ndim != 2:
        raise ValueError("source_db harus 2 dimensi (n_frames, n_bands).")
    if active.ndim != 1 or active.size != source.shape[0]:
        raise ValueError("mask harus 1D dengan panjang sama dengan source_db.")
    if source.shape[1] != len(profile.bands_hz):
        raise ValueError("Jumlah pita source_db tidak sama dengan profil.")

    gain = np.zeros_like(source)
    n_speech = int(np.count_nonzero(active))
    if n_speech == 0:
        return gain

    percentiles = np.asarray(profile.percentiles, dtype=np.float64)
    for band in range(source.shape[1]):
        values = source[active, band]
        ranks = rankdata(values, method="average") / float(n_speech)
        mapped = np.interp(ranks * 100.0, percentiles, profile.band_db[:, band])
        raw = mapped - values
        static = float(np.median(profile.band_db[:, band]) - np.median(values))
        lower = max(static - float(clamp_db), float(attenuation_floor_db))
        upper = min(static + float(clamp_db), float(boost_ceiling_db))
        if lower > upper:
            lower = upper
        gain[active, band] = np.clip(raw, lower, upper)
    return gain


def smooth_gain_db(
    gain_db: np.ndarray,
    sample_rate: int,
    hop: int = HOP,
    smoothing_ms: float = SMOOTHING_MS,
) -> np.ndarray:
    """Temporal smoothing simetris pada gain per frame."""
    gain = np.asarray(gain_db, dtype=np.float64)
    frames = max(1, int(round(float(smoothing_ms) * sample_rate / 1000.0 / hop)))
    if frames <= 1:
        return gain.copy()
    return uniform_filter1d(gain, size=frames, axis=0, mode="nearest")


def _fade_mask_edges(
    gain_db: np.ndarray,
    mask: np.ndarray,
    sample_rate: int,
    hop: int = HOP,
    fade_ms: float = FADE_MS,
) -> np.ndarray:
    fade_frames = max(1, int(round(float(fade_ms) * sample_rate / 1000.0 / hop)))
    if fade_frames <= 1 or not np.any(mask):
        return gain_db
    window = np.hanning(2 * fade_frames + 1)
    if window.sum() <= 0.0:
        return gain_db
    window = window / window.sum()
    envelope = np.convolve(mask.astype(np.float64), window, mode="same")
    envelope = np.clip(envelope, 0.0, 1.0)
    return gain_db * envelope[:, None]


def apply_block_gain(
    samples: np.ndarray,
    gain_db: np.ndarray,
    sample_rate: int,
    n_fft: int = N_FFT,
    hop: int = HOP,
    bands: tuple[tuple[float, float], ...] = BANDS_HZ,
) -> np.ndarray:
    """Terapkan gain blok per pita pada STFT, fase asli dipertahankan."""
    data = _as_mono_float(samples)
    stft = librosa.stft(data, n_fft=n_fft, hop_length=hop)
    freqs = librosa.fft_frequencies(sr=sample_rate, n_fft=n_fft)
    index = _band_index_map(freqs, bands)

    gain = np.asarray(gain_db, dtype=np.float64)
    if gain.ndim != 2 or gain.shape[1] != len(bands):
        raise ValueError("gain_db harus berbentuk (n_frames, n_bands).")
    if gain.shape[0] != stft.shape[1]:
        gain = np.resize(gain, (stft.shape[1], gain.shape[1]))

    factor = 10.0 ** (gain[:, index] / 20.0)
    shaped = stft * factor.T
    return librosa.istft(shaped, hop_length=hop, length=data.size).astype(np.float32)


def _bypass(
    audio: AudioData,
    strength: float,
    reason: str,
    speech_ratio: float = 0.0,
) -> tuple[AudioData, AdaptiveStats]:
    return audio, AdaptiveStats(
        applied=False,
        strength=float(strength),
        reason=reason,
        speech_ratio=float(speech_ratio),
        gain_min_db=0.0,
        gain_max_db=0.0,
        gain_median_db=0.0,
    )


def apply_adaptive_gain(
    audio: AudioData,
    profile: AdaptiveProfile | None,
    strength: float,
    *,
    smoothing_ms: float = SMOOTHING_MS,
    clamp_db: float = CLAMP_DB,
    attenuation_floor_db: float = ATTENUATION_FLOOR_DB,
    boost_ceiling_db: float = BOOST_CEILING_DB,
) -> tuple[AudioData, AdaptiveStats]:
    """Terapkan adaptive spectral gain. Mengembalikan audio dan statistik.

    Fungsi ini tidak melempar exception untuk audio atau profil yang tidak
    valid. Semua kondisi tersebut menghasilkan bypass dengan alasan yang
    dapat dibaca.
    """
    try:
        value = float(strength)
    except (TypeError, ValueError):
        return _bypass(audio, 0.0, "invalid_strength")
    if not np.isfinite(value):
        return _bypass(audio, 0.0, "invalid_strength")
    value = min(max(value, 0.0), 1.0)
    if value <= 0.001:
        return _bypass(audio, value, "strength_zero")
    if profile is None:
        return _bypass(audio, value, "profile_missing")
    if audio.n_samples / float(audio.sample_rate) < MIN_DURATION_S:
        return _bypass(audio, value, "too_short")
    if not np.all(np.isfinite(audio.samples)):
        return _bypass(audio, value, "invalid_samples")

    mono = audio.to_mono()
    if float(np.max(np.abs(mono))) < 1e-6:
        return _bypass(audio, value, "silent")

    source_db = band_energy_db(mono, audio.sample_rate)
    mask = speech_frame_mask(mono, audio.sample_rate, source_db.shape[0])
    speech_ratio = float(np.mean(mask)) if mask.size else 0.0
    if speech_ratio < 0.05:
        return _bypass(audio, value, "too_little_speech", speech_ratio)

    reason: str | None = None
    if speech_ratio > 0.95:
        mask = np.ones_like(mask, dtype=bool)
        reason = "mask_dense"

    gain = quantile_gain_db(
        source_db,
        mask,
        profile,
        clamp_db=clamp_db,
        attenuation_floor_db=attenuation_floor_db,
        boost_ceiling_db=boost_ceiling_db,
    )
    gain = smooth_gain_db(
        gain,
        audio.sample_rate,
        smoothing_ms=smoothing_ms,
    )
    gain[~mask] = 0.0
    gain *= value
    gain = _fade_mask_edges(gain, mask, audio.sample_rate)

    if float(np.max(np.abs(gain))) < 0.01:
        return _bypass(audio, value, "no_gain", speech_ratio)

    output = np.empty_like(audio.samples, dtype=np.float32)
    for channel in range(audio.channels):
        output[:, channel] = apply_block_gain(
            audio.samples[:, channel],
            gain,
            audio.sample_rate,
        )
    if not np.all(np.isfinite(output)):
        return _bypass(audio, value, "invalid_output", speech_ratio)

    active_gain = gain[mask]
    if active_gain.size == 0:
        active_gain = gain.reshape(-1)
    stats = AdaptiveStats(
        applied=True,
        strength=value,
        reason=reason,
        speech_ratio=speech_ratio,
        gain_min_db=float(np.min(active_gain)),
        gain_max_db=float(np.max(active_gain)),
        gain_median_db=float(np.median(active_gain)),
    )
    return (
        AudioData(
            samples=np.ascontiguousarray(output, dtype=np.float32),
            sample_rate=audio.sample_rate,
            source=audio.source,
            source_path=audio.source_path,
        ),
        stats,
    )


__all__ = [
    "ATTENUATION_FLOOR_DB",
    "BANDS_HZ",
    "BOOST_CEILING_DB",
    "CLAMP_DB",
    "FADE_MS",
    "HOP",
    "MIN_DURATION_S",
    "N_FFT",
    "SMOOTHING_MS",
    "AdaptiveProfile",
    "AdaptiveStats",
    "apply_adaptive_gain",
    "apply_block_gain",
    "band_energy_db",
    "quantile_gain_db",
    "smooth_gain_db",
    "speech_frame_mask",
]
