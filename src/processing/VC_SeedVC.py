"""Konversi suara per file melalui proses Seed-VC V2 yang terisolasi."""

import logging
import os
import subprocess
import tempfile
import time
from pathlib import Path
from threading import Event

import numpy as np
import soundfile as sf

from config.CONFIG_Settings import BASE_DIR, DATA_DIR, TEMP_DIR
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import ProcessingError
from src.pipeline.CORE_AudioPipeline import ProcessResult
from src.processing.AUDIO_OutputNormalization import finalize_output
from src.processing.DSP_DeEsser import deess

LOGGER = logging.getLogger(__name__)
RUNTIME = BASE_DIR / "runtime/seedvc"
# Referensi tiap karakter dipakai bersama oleh mode Seed-VC V2 dan Hybrid.
REFERENCE_NAMES = {
    "furina": "VO_JA_Furina_Receiving_a_Gift_-_02.wav",
    "lumine": "VO_JA_Lumine_Opening_Treasure_Chest_01.wav",
}



def convert_character(
    audio: AudioData, character: str, cancel: Event, *, hybrid: bool = False
) -> ProcessResult:
    if character not in REFERENCE_NAMES:
        raise ProcessingError("Pilih karakter Furina atau Lumine.")
    reference = DATA_DIR / "derived/referensi_analysis" / character / REFERENCE_NAMES[character]
    python = RUNTIME / "venv/Scripts/python.exe"
    if not reference.is_file():
        raise ProcessingError(f"Sampel referensi tidak ditemukan: {reference.name}")
    if not python.is_file() or not (RUNTIME / "upstream/configs/v2/vc_wrapper.yaml").is_file():
        raise ProcessingError("Runtime Seed-VC belum siap. Lihat bagian Seed-VC di README.md.")
    mono = audio.to_mono()
    if not np.isfinite(mono).all() or np.max(np.abs(mono)) < 1e-6:
        raise ProcessingError("Input hening atau mengandung sampel tidak valid.")
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with tempfile.TemporaryDirectory(dir=TEMP_DIR, prefix="seedvc_") as tmp:
        source = Path(tmp) / "source.wav"
        output = Path(tmp) / "converted.wav"
        sf.write(source, mono, audio.sample_rate, subtype="FLOAT")
        env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
               "HF_HUB_DISABLE_TELEMETRY": "1", "PYTHONNOUSERSITE": "1", "PYTHONUTF8": "1",
               "MPLCONFIGDIR": str(RUNTIME / "cache/matplotlib"),
               "HF_HOME": str(RUNTIME / "cache/huggingface"), "NUMBA_CACHE_DIR": str(RUNTIME / "cache/numba")}
        cmd = [str(python), str(BASE_DIR / "scripts/seedvc_infer.py"), str(source), str(reference), str(output)]
        with (Path(tmp) / "infer.log").open("w+", encoding="utf-8", errors="replace") as log:
            with subprocess.Popen(cmd, cwd=RUNTIME, env=env, stdout=log, stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                while proc.poll() is None:
                    if cancel.wait(0.15):
                        proc.kill()
                        raise ProcessingError("Konversi Seed-VC dibatalkan.")
            log.seek(0)
            diagnostic = log.read()[-5000:]
        if proc.returncode or not output.is_file():
            LOGGER.error("Seed-VC: %s", diagnostic)
            if "out of memory" in diagnostic.lower():
                raise ProcessingError("Memori GPU penuh. Tutup aplikasi GPU lain atau gunakan klip lebih pendek.")
            reason = diagnostic.strip().splitlines()[-1:] or ["Audio keluaran tidak ditemukan."]
            raise ProcessingError(f"Seed-VC gagal. {reason[0]} (lihat logs/app.log)")
        samples, rate = sf.read(output, dtype="float32", always_2d=True)
    converted = AudioData(samples=samples, sample_rate=rate, source=audio.source, source_path=audio.source_path)
    if abs(converted.duration - audio.duration) > 0.1:
        raise ProcessingError("Durasi keluaran Seed-VC tidak sesuai dengan durasi input.")
    LOGGER.info("Seed-VC %s: %s", character, diagnostic.strip().splitlines()[-1:])
    notes = (f"Seed-VC V2 {character.title()}", f"{time.monotonic() - start:.1f} s proses")
    # Hybrid Lumine menambahkan de-esser pada hasil model. Hybrid Furina
    # memakai de-esser yang sama dengan panduan energi desis dari sumber.
    if hybrid:
        if cancel.is_set():
            raise ProcessingError("Konversi Hybrid dibatalkan.")
        guide = audio if character == "furina" else None
        shaped = deess(converted, guide=guide)
        detail = "desis direduksi" if shaped is not converted else "desis tidak terdeteksi"
        notes = (f"Hybrid {character.title()}", detail, notes[-1])
        if guide is not None:
            notes = (*notes, "Panduan artikulasi sumber")
        converted = shaped
    return ProcessResult(finalize_output(converted), notes=notes)
