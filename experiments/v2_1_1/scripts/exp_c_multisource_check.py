"""Pemeriksaan lintas sumber untuk eksperimen C dengan rank speech.

Skrip ini tidak menghasilkan audio baru. Tujuannya memeriksa apakah pola
perbaikan distribusi pada 08.00 juga muncul pada 08.03 dan 07.48(2).

Jalankan:
    .venv\\Scripts\\python.exe experiments\\v2_1_1\\scripts\\exp_c_multisource_check.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, wasserstein_distance

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    AUDIO_DIR,
    SR,
    frame_mask,
    load_audio,
    normalize_loudness,
    relative_band_db,
    stft_band_db,
    target_band_frames,
    write_json,
)
from exp_c_filterbank_hilbert import (
    CONTROL_SR,
    TARGET_CATEGORY,
    _apply_filterbank,
    _control_db,
    _control_mask,
    _smooth_control,
    _target_control,
)

SOURCES = ["17-09-2026 08.00", "17-09-2026 08.03", "17-09-2026 07.48(2)"]
OUT_PATH = AUDIO_DIR / "filterbank" / "multisource_check.json"


def _speech_rank_gain(source: np.ndarray, mask: np.ndarray, target: np.ndarray) -> np.ndarray:
    static = np.median(target, axis=0) - np.median(source[mask], axis=0)
    percentiles = rankdata(source[mask], method="average", axis=0) / float(np.count_nonzero(mask))
    gain = np.zeros_like(source)
    for band in range(source.shape[1]):
        mapped = np.percentile(target[:, band], percentiles[:, band] * 100.0)
        raw = mapped - source[mask, band]
        gain[mask, band] = np.clip(raw, static[band] - 12.0, static[band] + 12.0)
    return gain


def _score(audio: np.ndarray, sr: int, file_id: str, target_rel: np.ndarray) -> tuple[float, float]:
    band_db, _ = stft_band_db(audio, sr)
    mask = frame_mask(file_id, band_db.shape[0])
    output_rel = relative_band_db(band_db)
    mae = float(np.mean(np.abs(np.median(output_rel[mask], axis=0) - np.median(target_rel, axis=0))))
    wass = float(
        np.mean([wasserstein_distance(output_rel[mask][:, band], target_rel[:, band]) for band in range(5)])
    )
    return round(mae, 3), round(wass, 3)


def main() -> int:
    target_control = _target_control(TARGET_CATEGORY)
    target_rel = relative_band_db(target_band_frames(TARGET_CATEGORY))
    rows = []
    for source_id in SOURCES:
        y, sr, _ = load_audio(source_id)
        source_control = _control_db(y, sr)
        mask = _control_mask(source_id, source_control.shape[0])
        static = np.median(target_control, axis=0) - np.median(source_control[mask], axis=0)
        static_control = np.tile(static, (source_control.shape[0], 1))
        static_control[~mask, :] = 0.0

        speech_gain = _smooth_control(_speech_rank_gain(source_control, mask, target_control), 25.0)
        static_audio = normalize_loudness(_apply_filterbank(y, sr, static_control), -24.0, -0.1)
        speech_audio = normalize_loudness(_apply_filterbank(y, sr, speech_gain), -24.0, -0.1)

        static_mae, static_wass = _score(static_audio, sr, source_id, target_rel)
        speech_mae, speech_wass = _score(speech_audio, sr, source_id, target_rel)
        rows.append(
            {
                "source": source_id,
                "static_filterbank": {"ltas_mae_db": static_mae, "wasserstein_db": static_wass},
                "adaptive_speech_rank_25": {
                    "ltas_mae_db": speech_mae,
                    "wasserstein_db": speech_wass,
                    "peak_dbfs": round(float(20.0 * np.log10(max(float(np.max(np.abs(speech_audio))), 1e-12))), 3),
                },
            }
        )
        print(
            f"{source_id:20s} static {static_mae:5.3f}/{static_wass:5.3f}  "
            f"speech25 {speech_mae:5.3f}/{speech_wass:5.3f}"
        )

    write_json(
        OUT_PATH,
        {
            "target": TARGET_CATEGORY,
            "control_rate_hz": CONTROL_SR,
            "smoothing_ms": 25.0,
            "rank_scope": "speech",
            "rows": rows,
        },
    )
    print(f"Output: {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
