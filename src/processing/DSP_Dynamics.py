"""Kompresor dinamika feed-forward dengan detektor stereo-linked.

Tujuan: menstabilkan level dan mengurangi rentang dinamika tanpa membuat
clipping atau pumping berlebihan. Envelope dihitung per frame pendek lalu
diinterpolasi ke sampel, sehingga cukup cepat untuk file panjang.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import numpy as np

from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError

logger = logging.getLogger(__name__)

FRAME_SECONDS = 0.002
PEAK_LIMIT = 0.999

COMPRESSION_MIN = 0.0
COMPRESSION_MAX = 1.0

ATTACK_MS = 10.0
RELEASE_MS = 120.0
KNEE_DB = 6.0


@dataclass(frozen=True)
class CompressorSettings:
    threshold_db: float = -12.0
    ratio: float = 1.0
    attack_ms: float = ATTACK_MS
    release_ms: float = RELEASE_MS
    makeup_db: float = 0.0
    knee_db: float = KNEE_DB

    def __post_init__(self) -> None:
        if not math.isfinite(self.threshold_db) or not -60.0 <= self.threshold_db <= 0.0:
            raise ValueError("threshold_db harus -60..0 dB.")
        if not math.isfinite(self.ratio) or not 1.0 <= self.ratio <= 20.0:
            raise ValueError("ratio harus 1..20.")
        if not math.isfinite(self.attack_ms) or not 0.1 <= self.attack_ms <= 500.0:
            raise ValueError("attack_ms harus 0.1..500 ms.")
        if not math.isfinite(self.release_ms) or not 5.0 <= self.release_ms <= 5000.0:
            raise ValueError("release_ms harus 5..5000 ms.")
        if not math.isfinite(self.makeup_db) or not -12.0 <= self.makeup_db <= 24.0:
            raise ValueError("makeup_db harus -12..24 dB.")
        if not math.isfinite(self.knee_db) or not 0.0 <= self.knee_db <= 24.0:
            raise ValueError("knee_db harus 0..24 dB.")


def settings_from_amount(amount: float) -> CompressorSettings:
    """Peta satu kontrol 0..1 ke setelan kompresor yang dapat diaudit.

    0.0 = bypass (ratio 1, makeup 0)
    0.5 = threshold -21 dB, ratio 2.5:1, makeup +3 dB
    1.0 = threshold -30 dB, ratio 4:1, makeup +6 dB
    """
    value = float(np.clip(float(amount), COMPRESSION_MIN, COMPRESSION_MAX))
    return CompressorSettings(
        threshold_db=-12.0 - 18.0 * value,
        ratio=1.0 + 3.0 * value,
        attack_ms=ATTACK_MS,
        release_ms=RELEASE_MS,
        makeup_db=6.0 * value,
        knee_db=KNEE_DB,
    )


def _envelope(
    samples: np.ndarray, sample_rate: int, attack_ms: float, release_ms: float
) -> tuple[np.ndarray, int]:
    """Envelope peak stereo-linked per frame pendek."""
    frame_size = max(1, int(round(sample_rate * FRAME_SECONDS)))
    n_samples = samples.shape[0]
    n_frames = int(math.ceil(n_samples / frame_size))

    padded = np.zeros((n_frames * frame_size, samples.shape[1]), dtype=np.float32)
    padded[:n_samples] = samples
    frames = padded.reshape(n_frames, frame_size, samples.shape[1])
    frame_peak = np.max(np.abs(frames), axis=(1, 2)).astype(np.float64)

    attack_coeff = math.exp(-frame_size / (sample_rate * attack_ms / 1000.0))
    release_coeff = math.exp(-frame_size / (sample_rate * release_ms / 1000.0))

    envelope = np.empty(n_frames, dtype=np.float64)
    previous = 0.0
    for index, level in enumerate(frame_peak):
        coeff = attack_coeff if level > previous else release_coeff
        previous = coeff * previous + (1.0 - coeff) * level
        envelope[index] = previous
    return envelope, frame_size


def _gain_db(envelope: np.ndarray, settings: CompressorSettings) -> np.ndarray:
    level_db = 20.0 * np.log10(envelope + 1e-9)
    over = level_db - settings.threshold_db
    slope = 1.0 - 1.0 / settings.ratio

    reduction = np.zeros_like(level_db)
    knee = settings.knee_db / 2.0

    if knee > 0.0:
        below = over <= -knee
        above = over >= knee
        middle = ~(below | above)
        reduction[above] = over[above] * slope
        reduction[middle] = slope * (over[middle] + knee) ** 2 / (2.0 * knee)
    else:
        reduction = np.maximum(over, 0.0) * slope

    return -reduction + settings.makeup_db


def compress(audio: AudioData, settings: CompressorSettings) -> AudioData:
    """Terapkan kompresi ke salinan audio tanpa mengubah durasi/SR/kanal."""
    if settings.ratio <= 1.0001 and abs(settings.makeup_db) < 1e-6:
        return AudioData(
            samples=audio.samples.copy(),
            sample_rate=audio.sample_rate,
            source=audio.source,
            source_path=audio.source_path,
        )

    if not np.isfinite(audio.samples).all():
        raise ProcessingError("Input kompresor mengandung NaN/Inf.")

    envelope, frame_size = _envelope(
        audio.samples, audio.sample_rate, settings.attack_ms, settings.release_ms
    )
    gain_db = _gain_db(envelope, settings)

    frame_centers = (np.arange(envelope.size, dtype=np.float64) + 0.5) * frame_size
    sample_positions = np.arange(audio.samples.shape[0], dtype=np.float64)
    gain_db_samples = np.interp(sample_positions, frame_centers, gain_db)
    gain = (10.0 ** (gain_db_samples / 20.0)).astype(np.float32)[:, None]

    output = (audio.samples * gain).astype(np.float32, copy=False)
    if not np.isfinite(output).all():
        raise ProcessingError("Kompresor menghasilkan NaN/Inf.")

    peak = float(np.max(np.abs(output)))
    if peak > PEAK_LIMIT:
        output *= 0.99 / peak
        logger.info("Output kompresor di-scale dari peak %.3f", peak)

    logger.info(
        "Kompresi: threshold %.1f dB, ratio %.2f, attack %.0f ms, release %.0f ms, "
        "makeup %+.1f dB, gain reduction maks %.1f dB",
        settings.threshold_db,
        settings.ratio,
        settings.attack_ms,
        settings.release_ms,
        settings.makeup_db,
        float(np.max(-gain_db)) if gain_db.size else 0.0,
    )
    return AudioData(
        samples=np.ascontiguousarray(output, dtype=np.float32),
        sample_rate=audio.sample_rate,
        source=audio.source,
        source_path=audio.source_path,
    )


__all__ = [
    "CompressorSettings",
    "settings_from_amount",
    "compress",
    "COMPRESSION_MIN",
    "COMPRESSION_MAX",
]
