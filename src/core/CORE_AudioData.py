"""Representasi audio internal tunggal untuk file dan mikrofon."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class AudioData:
    """Audio float32 dengan bentuk (n_samples, n_channels).

    Aturan bentuk array:
    - 2 dimensi, selalu (samples, channels)
    - mono = (n, 1), stereo = (n, 2)
    - dtype float32, rentang nominal [-1.0, 1.0]
    - sample rate disimpan sebagai metadata, tidak diubah implisit
    """

    samples: np.ndarray
    sample_rate: int
    source: str
    source_path: Path | None = None
    duration: float = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.samples, np.ndarray):
            raise ValueError("samples harus numpy.ndarray")
        if self.samples.ndim != 2:
            raise ValueError("samples harus 2 dimensi (n_samples, n_channels)")
        if self.samples.dtype != np.float32:
            raise ValueError(f"dtype harus float32, bukan {self.samples.dtype}")
        if self.samples.shape[1] not in (1, 2):
            raise ValueError("jumlah kanal harus 1 (mono) atau 2 (stereo)")
        if self.samples.shape[0] == 0:
            raise ValueError("audio tidak memiliki sampel")
        if not isinstance(self.sample_rate, int) or self.sample_rate <= 0:
            raise ValueError("sample rate harus bilangan bulat positif")

        object.__setattr__(self, "duration", self.samples.shape[0] / float(self.sample_rate))

    @property
    def channels(self) -> int:
        return self.samples.shape[1]

    @property
    def n_samples(self) -> int:
        return self.samples.shape[0]

    @property
    def peak(self) -> float:
        if self.samples.size == 0:
            return 0.0
        return float(np.max(np.abs(self.samples)))

    @property
    def is_silent(self) -> bool:
        return self.peak < 1e-6

    @property
    def channel_label(self) -> str:
        return "mono" if self.channels == 1 else "stereo"

    def to_mono(self) -> np.ndarray:
        """Rata-rata kanal; hanya untuk analisis, bukan untuk output."""
        if self.channels == 1:
            return self.samples[:, 0]
        return self.samples.mean(axis=1, dtype=np.float32)
