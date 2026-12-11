"""Separate a vocal stem and replace it while retaining the input's background."""

from dataclasses import replace
from math import gcd
from pathlib import Path
from threading import Event
import os
import subprocess
import tempfile

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from config.CONFIG_Settings import BASE_DIR, TEMP_DIR
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError


def _fit(samples, rate, audio):
    divisor = gcd(rate, audio.sample_rate)
    fitted = resample_poly(samples, audio.sample_rate // divisor, rate // divisor, axis=0)
    missing = max(0, audio.n_samples - len(fitted))
    return np.pad(fitted[:audio.n_samples], ((0, missing), (0, 0)))


def isolate_vocals(audio: AudioData, cancel: Event, *, dialogue: bool = False) -> AudioData:
    runtime = BASE_DIR / "runtime/seedvc"
    python = runtime / "venv/Scripts/python.exe"
    cache = runtime / "cache/torch"
    checkpoint = cache / "hub/torchaudio/models/hdemucs_high_musdbhq_only.pt"
    speech_checkpoint = cache / "hub/checkpoints/dns64-a7761ff99a7d5bb6.th"
    if not python.is_file() or not checkpoint.is_file() or (dialogue and not speech_checkpoint.is_file()):
        raise ProcessingError("Model pemisah vokal belum tersedia. Lihat bagian Pisahkan Vokal di README.md.")
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP_DIR, prefix="vocals_") as folder:
        source = Path(folder) / "input.wav"
        destination = Path(folder) / "vocals.wav"
        sf.write(source, audio.samples, audio.sample_rate, subtype="FLOAT")
        with (Path(folder) / "separator.log").open("w+", encoding="utf-8", errors="replace") as log:
            command = [str(python), str(BASE_DIR / "scripts/separate_vocals.py"), str(source), str(destination)]
            if dialogue:
                command.append("--dialogue")
            with subprocess.Popen(command, env={**os.environ, "TORCH_HOME": str(cache)},
                                  stdout=log, stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW) as process:
                while process.poll() is None:
                    if cancel.wait(.15):
                        process.kill()
                        raise ProcessingError("Pemisahan vokal dibatalkan.")
            if process.returncode or not destination.is_file():
                log.seek(0)
                detail = log.read().strip().splitlines()
                raise ProcessingError(f"Pemisahan vokal gagal. {detail[-1] if detail else ''}")
        samples, rate = sf.read(destination, dtype="float32", always_2d=True)
    if audio.channels == 1:
        samples = samples.mean(axis=1, keepdims=True)
    vocals = _fit(samples, rate, audio)
    if not np.isfinite(vocals).all():
        raise ProcessingError("Pemisah vokal menghasilkan sampel tidak valid.")
    if np.max(np.abs(vocals)) < max(1e-5, audio.peak * .003):
        raise ProcessingError("Vokal yang cukup jelas tidak terdeteksi.")
    return replace(audio, samples=vocals)


def remix_vocals(
    audio: AudioData, original_vocals: AudioData, converted: AudioData, *, background_gain: float = 1.0
) -> AudioData:
    """Add the processed vocal to the residual mix at approximately the original vocal level."""
    background = audio.samples - original_vocals.samples
    vocals = _fit(converted.samples, converted.sample_rate, audio)
    original_rms = np.sqrt(np.mean(original_vocals.samples**2, dtype=np.float64))
    converted_rms = np.sqrt(np.mean(vocals**2, dtype=np.float64))
    gain = original_rms / max(converted_rms, 1e-8)
    mix = background * background_gain + vocals * gain
    peak = float(np.max(np.abs(mix)))
    if peak > .999:
        mix *= .999 / peak
    return replace(audio, samples=np.asarray(mix, dtype=np.float32))
