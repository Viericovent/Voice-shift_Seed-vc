"""Siapkan cache analisis dataset referensi tanpa mengubah file asli.

- WAV/FLAC/OGG dibaca lewat soundfile.
- M4A/AAC didekode lewat QAudioDecoder (FFmpeg bawaan PySide6), karena
  soundfile tidak mendukung kontainer tersebut.
- Semua audio disalin/didekode ke `data/derived/referensi_analysis/` sebagai
  WAV PCM_16 48 kHz mono, lalu diukur metrik dasarnya.
- Hasil: `manifest.json` + `summary.csv` di folder yang sama.

Jalankan:
    .venv\\Scripts\\python.exe scripts\\prepare_reference_dataset.py
"""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer, QUrl
from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_ROOT = PROJECT_ROOT / "data" / "input" / "referensi"
CACHE_ROOT = PROJECT_ROOT / "data" / "derived" / "referensi_analysis"

AUDIO_SUFFIXES = {".wav", ".flac", ".ogg", ".m4a", ".aac", ".mp3"}
DECODE_SUFFIXES = {".m4a", ".aac", ".mp3"}
TARGET_SR = 48_000


@dataclass
class AudioRecord:
    category: str
    original: str
    cached: str
    status: str
    duration_s: float
    sample_rate: int
    channels: int
    peak: float
    peak_dbfs: float
    rms: float
    rms_dbfs: float
    dc_offset: float
    clipping_ratio: float
    silence_ratio: float
    note: str = ""


def _category_for(path: Path) -> str:
    try:
        rel = path.relative_to(DATASET_ROOT)
    except ValueError:
        return "unclassified"
    first = rel.parts[0].casefold() if rel.parts else ""
    if first in {"furina", "lumine", "saya"}:
        return first
    return "unclassified"


def _decode_with_qt(source: Path) -> np.ndarray:
    """Dekode audio (termasuk track audio di dalam video) menjadi mono 48 kHz."""
    app = QCoreApplication.instance() or QCoreApplication(sys.argv)

    decoder = QAudioDecoder()
    fmt = QAudioFormat()
    fmt.setSampleRate(TARGET_SR)
    fmt.setChannelCount(1)
    fmt.setSampleFormat(QAudioFormat.SampleFormat.Float)
    decoder.setAudioFormat(fmt)
    decoder.setSource(QUrl.fromLocalFile(str(source)))

    chunks: list[np.ndarray] = []
    errors: list[str] = []

    def on_buffer() -> None:
        buffer = decoder.read()
        if buffer.isValid() and buffer.byteCount() > 0:
            chunks.append(np.frombuffer(buffer.data(), dtype=np.float32).copy())

    def on_error(error) -> None:
        errors.append(str(error))

    decoder.bufferReady.connect(on_buffer)
    decoder.error.connect(on_error)

    loop = QEventLoop()
    decoder.finished.connect(loop.quit)
    timeout = QTimer()
    timeout.setSingleShot(True)
    timeout.timeout.connect(loop.quit)
    timeout.start(120_000)
    decoder.start()
    loop.exec()
    timeout.stop()

    if errors:
        raise RuntimeError(f"Decoder error: {'; '.join(errors)}")
    if not chunks:
        raise RuntimeError("Decoder tidak menghasilkan sampel")
    return np.concatenate(chunks).astype(np.float32, copy=False)


def _load_audio(path: Path) -> tuple[np.ndarray, int]:
    if path.suffix.casefold() in DECODE_SUFFIXES:
        return _decode_with_qt(path), TARGET_SR

    data, sample_rate = sf.read(str(path), dtype="float32", always_2d=True)
    mono = data.mean(axis=1).astype(np.float32)
    if sample_rate != TARGET_SR:
        import librosa

        mono = librosa.resample(mono, orig_sr=sample_rate, target_sr=TARGET_SR)
        sample_rate = TARGET_SR
    return mono, int(sample_rate)


def _metrics(samples: np.ndarray, sample_rate: int) -> dict:
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    rms = float(np.sqrt(np.mean(samples**2))) if samples.size else 0.0
    dc = float(np.mean(samples)) if samples.size else 0.0
    clipping = float(np.mean(np.abs(samples) >= 0.999)) if samples.size else 0.0

    frame = max(1, int(sample_rate * 0.02))
    n_frames = samples.size // frame
    if n_frames > 0:
        frames = samples[: n_frames * frame].reshape(n_frames, frame)
        frame_rms = np.sqrt(np.mean(frames**2, axis=1))
        threshold = max(1e-5, float(np.max(frame_rms)) * 10 ** (-40 / 20))
        silence = float(np.mean(frame_rms < threshold))
    else:
        silence = 1.0

    return {
        "duration_s": samples.size / float(sample_rate),
        "sample_rate": sample_rate,
        "channels": 1,
        "peak": peak,
        "peak_dbfs": 20 * np.log10(max(peak, 1e-12)),
        "rms": rms,
        "rms_dbfs": 20 * np.log10(max(rms, 1e-12)),
        "dc_offset": dc,
        "clipping_ratio": clipping,
        "silence_ratio": silence,
    }


def main() -> int:
    if not DATASET_ROOT.exists():
        print(f"Dataset tidak ditemukan: {DATASET_ROOT}")
        return 1

    CACHE_ROOT.mkdir(parents=True, exist_ok=True)

    files = [
        p
        for p in sorted(DATASET_ROOT.rglob("*"))
        if p.is_file() and p.suffix.casefold() in AUDIO_SUFFIXES
    ]
    if not files:
        print("Tidak ada file audio di dataset.")
        return 1

    records: list[AudioRecord] = []
    for source in files:
        category = _category_for(source)
        rel = source.relative_to(DATASET_ROOT)
        cached = CACHE_ROOT / category / f"{rel.stem}.wav"
        cached.parent.mkdir(parents=True, exist_ok=True)

        status = "ok"
        note = ""
        try:
            samples, sample_rate = _load_audio(source)
            if samples.size == 0:
                raise RuntimeError("audio kosong")
            if not np.isfinite(samples).all():
                raise RuntimeError("mengandung NaN/Inf")
            sf.write(str(cached), samples, sample_rate, subtype="PCM_16")
        except Exception as exc:  # noqa: BLE001 - laporan dataset
            status = "invalid"
            note = f"{type(exc).__name__}: {exc}"
            records.append(
                AudioRecord(
                    category=category,
                    original=str(source.relative_to(PROJECT_ROOT)),
                    cached="",
                    status=status,
                    duration_s=0.0,
                    sample_rate=0,
                    channels=0,
                    peak=0.0,
                    peak_dbfs=-240.0,
                    rms=0.0,
                    rms_dbfs=-240.0,
                    dc_offset=0.0,
                    clipping_ratio=0.0,
                    silence_ratio=1.0,
                    note=note,
                )
            )
            print(f"[INVALID] {rel} -> {note}")
            continue

        metrics = _metrics(samples, sample_rate)
        if metrics["duration_s"] < 0.5:
            status = "too_short"
            note = "durasi < 0,5 s; tidak dipakai untuk statistik utama"
        elif metrics["peak"] < 1e-4:
            status = "silent"
            note = "peak < -80 dBFS"

        records.append(
            AudioRecord(
                category=category,
                original=str(source.relative_to(PROJECT_ROOT)),
                cached=str(cached.relative_to(PROJECT_ROOT)),
                status=status,
                **metrics,
                note=note,
            )
        )
        print(
            f"[{status:9s}] {category:5s} {rel.name[:58]:58s} "
            f"{metrics['duration_s']:7.2f}s  peak {metrics['peak_dbfs']:6.1f} dBFS"
        )

    manifest = {
        "dataset_root": str(DATASET_ROOT.relative_to(PROJECT_ROOT)),
        "cache_root": str(CACHE_ROOT.relative_to(PROJECT_ROOT)),
        "target_sample_rate": TARGET_SR,
        "files": [asdict(record) for record in records],
    }
    (CACHE_ROOT / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    csv_path = CACHE_ROOT / "summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(asdict(records[0]).keys()))
        writer.writeheader()
        for record in records:
            writer.writerow(asdict(record))

    ok = sum(1 for r in records if r.status == "ok")
    print(f"\nSelesai: {len(records)} file, {ok} ok, cache di {CACHE_ROOT}")
    print(f"Manifest: {CACHE_ROOT / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
