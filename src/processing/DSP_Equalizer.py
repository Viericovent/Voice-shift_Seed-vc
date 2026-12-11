"""Equalizer 5 band + brightness macro + high-pass filter.

Semua filter dirancang dengan formula RBJ Audio EQ Cookbook, lalu dijalankan
sebagai second-order sections supaya stabil pada sample rate rendah.
"""

from __future__ import annotations

import logging
import math

import numpy as np
from scipy.signal import butter, sosfilt

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError

logger = logging.getLogger(__name__)

EQ_BANDS_HZ: tuple[float, ...] = (80.0, 250.0, 1000.0, 4000.0, 12000.0)
EQ_BAND_TYPES: tuple[str, ...] = ("lowshelf", "peaking", "peaking", "peaking", "highshelf")
EQ_Q = 0.7
EQ_GAIN_MIN = -12.0
EQ_GAIN_MAX = 12.0

BRIGHTNESS_HZ = 3000.0
BRIGHTNESS_SHELF_S = 0.8
BRIGHTNESS_MIN = -6.0
BRIGHTNESS_MAX = 6.0

HPF_HZ = 80.0
HPF_ORDER = 2
PEAK_LIMIT = 0.999


def _peaking(f0: float, gain_db: float, q: float, sr: int) -> np.ndarray:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / sr
    alpha = math.sin(w0) / (2.0 * q)
    cos_w0 = math.cos(w0)

    b0 = 1.0 + alpha * a
    b1 = -2.0 * cos_w0
    b2 = 1.0 - alpha * a
    a0 = 1.0 + alpha / a
    a1 = -2.0 * cos_w0
    a2 = 1.0 - alpha / a
    return np.array([b0, b1, b2, a0, a1, a2], dtype=np.float64)


def _low_shelf(f0: float, gain_db: float, slope: float, sr: int) -> np.ndarray:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / sr
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    alpha = sin_w0 / 2.0 * math.sqrt((a + 1.0 / a) * (1.0 / slope - 1.0) + 2.0)
    two_sqrt_a_alpha = 2.0 * math.sqrt(a) * alpha

    b0 = a * ((a + 1.0) - (a - 1.0) * cos_w0 + two_sqrt_a_alpha)
    b1 = 2.0 * a * ((a - 1.0) - (a + 1.0) * cos_w0)
    b2 = a * ((a + 1.0) - (a - 1.0) * cos_w0 - two_sqrt_a_alpha)
    a0 = (a + 1.0) + (a - 1.0) * cos_w0 + two_sqrt_a_alpha
    a1 = -2.0 * ((a - 1.0) + (a + 1.0) * cos_w0)
    a2 = (a + 1.0) + (a - 1.0) * cos_w0 - two_sqrt_a_alpha
    return np.array([b0, b1, b2, a0, a1, a2], dtype=np.float64)


def _high_shelf(f0: float, gain_db: float, slope: float, sr: int) -> np.ndarray:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * f0 / sr
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    alpha = sin_w0 / 2.0 * math.sqrt((a + 1.0 / a) * (1.0 / slope - 1.0) + 2.0)
    two_sqrt_a_alpha = 2.0 * math.sqrt(a) * alpha

    b0 = a * ((a + 1.0) + (a - 1.0) * cos_w0 + two_sqrt_a_alpha)
    b1 = -2.0 * a * ((a - 1.0) + (a + 1.0) * cos_w0)
    b2 = a * ((a + 1.0) + (a - 1.0) * cos_w0 - two_sqrt_a_alpha)
    a0 = (a + 1.0) - (a - 1.0) * cos_w0 + two_sqrt_a_alpha
    a1 = 2.0 * ((a - 1.0) - (a + 1.0) * cos_w0)
    a2 = (a + 1.0) - (a - 1.0) * cos_w0 - two_sqrt_a_alpha
    return np.array([b0, b1, b2, a0, a1, a2], dtype=np.float64)


def _to_section(coeffs: np.ndarray) -> list[float]:
    b0, b1, b2, a0, a1, a2 = coeffs
    return [b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]


def build_sections(
    gains_db: list[float] | tuple[float, ...],
    sample_rate: int,
    *,
    q: float = EQ_Q,
    brightness_db: float = 0.0,
    hpf_enabled: bool = False,
    hpf_hz: float = HPF_HZ,
) -> np.ndarray:
    """Bangun kumpulan SOS untuk 5 band, brightness, dan HPF."""
    sections: list[list[float]] = []
    nyquist = sample_rate / 2.0

    if hpf_enabled:
        sections.extend(butter(HPF_ORDER, hpf_hz / nyquist, btype="highpass", output="sos"))

    for freq, band_type, gain in zip(EQ_BANDS_HZ, EQ_BAND_TYPES, gains_db):
        if abs(gain) < 1e-6:
            continue
        if freq >= 0.45 * sample_rate:
            logger.info("Band %.0f Hz dilewati: di atas batas sample rate %d", freq, sample_rate)
            continue
        if band_type == "lowshelf":
            sections.append(_to_section(_low_shelf(freq, gain, 1.0, sample_rate)))
        elif band_type == "highshelf":
            sections.append(_to_section(_high_shelf(freq, gain, 1.0, sample_rate)))
        else:
            sections.append(_to_section(_peaking(freq, gain, q, sample_rate)))

    if abs(brightness_db) >= 1e-6 and BRIGHTNESS_HZ < 0.45 * sample_rate:
        sections.append(
            _to_section(_high_shelf(BRIGHTNESS_HZ, brightness_db, BRIGHTNESS_SHELF_S, sample_rate))
        )

    if not sections:
        return np.zeros((0, 6), dtype=np.float64)
    return np.asarray(sections, dtype=np.float64)


def _validate(
    gains_db: list[float] | tuple[float, ...], brightness_db: float, hpf_hz: float
) -> tuple[float, ...]:
    if len(gains_db) != len(EQ_BANDS_HZ):
        raise ProcessingError(f"EQ membutuhkan {len(EQ_BANDS_HZ)} nilai gain.")
    gains = tuple(float(value) for value in gains_db)
    for gain in gains:
        if not math.isfinite(gain) or not EQ_GAIN_MIN <= gain <= EQ_GAIN_MAX:
            raise ProcessingError(f"Gain EQ {gain} di luar rentang {EQ_GAIN_MIN}..{EQ_GAIN_MAX} dB.")
    if not math.isfinite(brightness_db) or not BRIGHTNESS_MIN <= brightness_db <= BRIGHTNESS_MAX:
        raise ProcessingError(
            f"Brightness {brightness_db} di luar rentang {BRIGHTNESS_MIN}..{BRIGHTNESS_MAX} dB."
        )
    if not 20.0 <= hpf_hz < 1000.0:
        raise ProcessingError(f"Frekuensi HPF {hpf_hz} Hz di luar rentang 20..1000 Hz.")
    return gains


def apply_eq(
    audio: AudioData,
    gains_db: list[float] | tuple[float, ...] = (0.0, 0.0, 0.0, 0.0, 0.0),
    *,
    q: float = EQ_Q,
    brightness_db: float = 0.0,
    hpf_enabled: bool = False,
    hpf_hz: float = HPF_HZ,
) -> AudioData:
    """Terapkan EQ ke salinan audio tanpa mengubah durasi, SR, atau kanal."""
    gains = _validate(gains_db, brightness_db, hpf_hz)
    sections = build_sections(
        gains,
        audio.sample_rate,
        q=q,
        brightness_db=brightness_db,
        hpf_enabled=hpf_enabled,
        hpf_hz=hpf_hz,
    )
    if sections.shape[0] == 0:
        return AudioData(
            samples=audio.samples.copy(),
            sample_rate=audio.sample_rate,
            source=audio.source,
            source_path=audio.source_path,
        )

    filtered = sosfilt(sections, audio.samples, axis=0).astype(np.float32, copy=False)
    if not np.isfinite(filtered).all():
        raise ProcessingError("EQ menghasilkan nilai tidak valid (NaN/Inf).")

    peak = float(np.max(np.abs(filtered)))
    if peak > PEAK_LIMIT:
        filtered = filtered * (PEAK_LIMIT / peak)
        logger.info("Output EQ di-scale dari peak %.3f agar tidak clipping", peak)

    return AudioData(
        samples=np.ascontiguousarray(filtered, dtype=np.float32),
        sample_rate=audio.sample_rate,
        source=audio.source,
        source_path=audio.source_path,
    )
