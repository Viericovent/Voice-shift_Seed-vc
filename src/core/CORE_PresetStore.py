"""Model preset dan penyimpanan preset kustom."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from config.CONFIG_Settings import (
    COMPRESSION_MAX,
    COMPRESSION_MIN,
    FORMANT_RATIO_MAX,
    FORMANT_RATIO_MIN,
    PITCH_MAX_SEMITONE,
    PITCH_MIN_SEMITONE,
    TARGET_F0_MAX_HZ,
    TARGET_F0_MIN_HZ,
    TIMBRE_TILT_MAX_DB_PER_OCT,
    TIMBRE_TILT_MIN_DB_PER_OCT,
)
from src.processing.DSP_Equalizer import (
    BRIGHTNESS_MAX,
    BRIGHTNESS_MIN,
    EQ_BANDS_HZ,
    EQ_GAIN_MAX,
    EQ_GAIN_MIN,
)

logger = logging.getLogger(__name__)

MAX_NAME_LENGTH = 40


def _validate_name(name: str) -> str:
    cleaned = str(name).strip()
    if not cleaned:
        raise ValueError("Nama preset tidak boleh kosong.")
    if len(cleaned) > MAX_NAME_LENGTH:
        raise ValueError(f"Nama preset maksimal {MAX_NAME_LENGTH} karakter.")
    return cleaned


@dataclass(frozen=True)
class Preset:
    """Konfigurasi parameter DSP. Bukan algoritma baru."""

    name: str
    pitch_semitone: int = 0
    brightness_db: float = 0.0
    eq_gains_db: tuple[float, ...] = (0.0, 0.0, 0.0, 0.0, 0.0)
    hpf_enabled: bool = False
    nr_enabled: bool = False
    nr_strength: float = 0.5
    formant_ratio: float | None = None
    timbre_tilt_db_per_oct: float = 0.0
    compression_amount: float = 0.0
    target_f0_hz: float | None = None
    adaptive_profile: str | None = None
    adaptive_strength: float = 0.0
    created: str = ""
    builtin: bool = field(default=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _validate_name(self.name))
        if not PITCH_MIN_SEMITONE <= int(self.pitch_semitone) <= PITCH_MAX_SEMITONE:
            raise ValueError(f"Pitch preset {self.pitch_semitone} di luar rentang.")
        if not BRIGHTNESS_MIN <= float(self.brightness_db) <= BRIGHTNESS_MAX:
            raise ValueError(f"Brightness preset {self.brightness_db} di luar rentang.")
        gains = tuple(float(g) for g in self.eq_gains_db)
        if len(gains) != len(EQ_BANDS_HZ):
            raise ValueError(f"EQ preset harus {len(EQ_BANDS_HZ)} nilai.")
        for gain in gains:
            if not EQ_GAIN_MIN <= gain <= EQ_GAIN_MAX:
                raise ValueError(f"Gain EQ preset {gain} di luar rentang.")
        object.__setattr__(self, "eq_gains_db", gains)
        if not 0.0 <= float(self.nr_strength) <= 1.0:
            raise ValueError("nr_strength harus 0..1.")

        if self.formant_ratio is not None:
            formant = float(self.formant_ratio)
            if not FORMANT_RATIO_MIN <= formant <= FORMANT_RATIO_MAX:
                raise ValueError(
                    f"formant_ratio preset {formant} di luar rentang "
                    f"{FORMANT_RATIO_MIN}..{FORMANT_RATIO_MAX}."
                )
            object.__setattr__(self, "formant_ratio", formant)
        tilt = float(self.timbre_tilt_db_per_oct)
        if not TIMBRE_TILT_MIN_DB_PER_OCT <= tilt <= TIMBRE_TILT_MAX_DB_PER_OCT:
            raise ValueError(
                f"timbre_tilt preset {tilt} di luar rentang "
                f"{TIMBRE_TILT_MIN_DB_PER_OCT}..{TIMBRE_TILT_MAX_DB_PER_OCT}."
            )
        compression = float(self.compression_amount)
        if not COMPRESSION_MIN <= compression <= COMPRESSION_MAX:
            raise ValueError(
                f"compression_amount preset {compression} di luar rentang "
                f"{COMPRESSION_MIN}..{COMPRESSION_MAX}."
            )
        if self.target_f0_hz is not None:
            target = float(self.target_f0_hz)
            if not TARGET_F0_MIN_HZ <= target <= TARGET_F0_MAX_HZ:
                raise ValueError(
                    f"target_f0_hz preset {target} di luar rentang "
                    f"{TARGET_F0_MIN_HZ}..{TARGET_F0_MAX_HZ}."
                )
            object.__setattr__(self, "target_f0_hz", target)

        if self.adaptive_profile is not None:
            profile = str(self.adaptive_profile).strip()
            if not profile:
                raise ValueError("adaptive_profile preset tidak boleh kosong.")
            object.__setattr__(self, "adaptive_profile", profile)
        strength = float(self.adaptive_strength)
        if not 0.0 <= strength <= 1.0:
            raise ValueError(
                f"adaptive_strength preset {strength} di luar rentang 0..1."
            )
        object.__setattr__(self, "adaptive_strength", strength)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "params": {
                "pitch_semitone": int(self.pitch_semitone),
                "brightness_db": float(self.brightness_db),
                "eq_gains_db": [float(g) for g in self.eq_gains_db],
                "hpf_enabled": bool(self.hpf_enabled),
                "nr_enabled": bool(self.nr_enabled),
                "nr_strength": float(self.nr_strength),
                "formant_ratio": float(self.formant_ratio)
                if self.formant_ratio is not None
                else None,
                "timbre_tilt_db_per_oct": float(self.timbre_tilt_db_per_oct),
                "compression_amount": float(self.compression_amount),
                "target_f0_hz": float(self.target_f0_hz)
                if self.target_f0_hz is not None
                else None,
                "adaptive_profile": self.adaptive_profile,
                "adaptive_strength": float(self.adaptive_strength),
            },
            "created": self.created,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Preset":
        if not isinstance(data, dict):
            raise ValueError("Entri preset harus objek.")
        params = data.get("params")
        if not isinstance(params, dict):
            raise ValueError("Preset tidak memiliki objek params.")
        target = params.get("target_f0_hz")
        formant = params.get("formant_ratio")
        return cls(
            name=data.get("name", ""),
            pitch_semitone=int(params.get("pitch_semitone", 0)),
            brightness_db=float(params.get("brightness_db", 0.0)),
            eq_gains_db=tuple(float(g) for g in params.get("eq_gains_db", (0.0,) * 5)),
            hpf_enabled=bool(params.get("hpf_enabled", False)),
            nr_enabled=bool(params.get("nr_enabled", False)),
            nr_strength=float(params.get("nr_strength", 0.5)),
            formant_ratio=float(formant) if formant is not None else None,
            timbre_tilt_db_per_oct=float(params.get("timbre_tilt_db_per_oct", 0.0)),
            compression_amount=float(params.get("compression_amount", 0.0)),
            target_f0_hz=float(target) if target is not None else None,
            adaptive_profile=params.get("adaptive_profile"),
            adaptive_strength=float(params.get("adaptive_strength", 0.0)),
            created=str(data.get("created", "")),
        )


class PresetStore:
    """Baca/tulis preset kustom di `config/user_presets.json`.

    File rusak atau entri tidak valid diabaikan dengan log, bukan crash.
    """

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> list[Preset]:
        if not self._path.exists():
            return []
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Preset kustom tidak bisa dibaca (%s): %s", self._path, exc)
            return []
        if not isinstance(raw, list):
            logger.warning("Format preset kustom bukan list: %s", self._path)
            return []

        presets: list[Preset] = []
        for index, item in enumerate(raw):
            try:
                presets.append(Preset.from_dict(item))
            except (ValueError, TypeError, KeyError) as exc:
                logger.warning("Preset kustom #%d dilewati: %s", index + 1, exc)
        return presets

    def save(self, presets: list[Preset]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = [preset.to_dict() for preset in presets]
        tmp = self._path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        os.replace(tmp, self._path)

    @staticmethod
    def new_preset(name: str, **params) -> Preset:
        return Preset(
            name=name,
            created=datetime.now().strftime("%Y-%m-%d %H:%M"),
            **params,
        )

    @staticmethod
    def upsert(presets: list[Preset], preset: Preset) -> list[Preset]:
        result = [p for p in presets if p.name.casefold() != preset.name.casefold()]
        result.append(preset)
        return sorted(result, key=lambda p: p.name.casefold())

    @staticmethod
    def remove(presets: list[Preset], name: str) -> list[Preset]:
        return [p for p in presets if p.name.casefold() != name.casefold()]
