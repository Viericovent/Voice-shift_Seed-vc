"""Measure delayed repetition and short-term pitch/level modulation per WAV."""

import argparse
import csv
from math import gcd
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.signal import butter, correlate, find_peaks, resample_poly, sosfiltfilt


RATE = 12000
PITCH_HOP = 120


def bandpass(signal, low, high, rate):
    return sosfiltfilt(butter(3, (low, high), btype="bandpass", fs=rate, output="sos"), signal)


def echo_candidate(signal):
    """Find consistent positive autocorrelation of band-limited speech."""
    window, step = RATE, RATE // 2
    first, last = int(.025 * RATE), int(.250 * RATE)
    filtered = bandpass(signal, 650, 3500, RATE)
    threshold = max(1e-9, np.max(filtered**2) * 1e-4)
    curves = []
    for start in range(0, len(filtered) - window + 1, step):
        frame = filtered[start:start + window]
        energy = np.dot(frame, frame)
        if energy / window < threshold:
            continue
        acf = correlate(frame, frame, method="fft")[window - 1 + first:window + last]
        cumulative = np.r_[0., np.cumsum(frame**2)]
        lags = np.arange(first, last + 1)
        norm = np.sqrt(cumulative[window - lags] * (cumulative[-1] - cumulative[lags]))
        curves.append(acf / np.maximum(norm, 1e-12))
    if not curves:
        return None, None, 0, None
    values = np.asarray(curves)
    median = np.median(values, axis=0)
    peaks, _ = find_peaks(median)
    if not len(peaks):
        return None, None, len(curves), None
    peak = peaks[np.argmax(median[peaks])]
    support = float(np.mean(values[:, peak] >= .10))
    score = float(median[peak])
    # A short clip cannot establish repetition across several windows.
    delay = (first + peak) * 1000 / RATE if len(curves) >= 3 and score >= .10 and support >= .60 else None
    return delay, score, len(curves), support


def voice_modulation(signal):
    frame_length = 768
    f0 = librosa.yin(signal, fmin=65, fmax=720, sr=RATE, frame_length=frame_length,
                     hop_length=PITCH_HOP)
    padded = np.pad(signal, frame_length // 2)
    frames = librosa.util.frame(padded, frame_length=frame_length, hop_length=PITCH_HOP).T.copy()
    frames -= frames.mean(axis=1, keepdims=True)
    rms = np.sqrt(np.mean(frames**2, axis=1))
    lag = np.rint(RATE / f0).astype(int)
    indices = np.arange(frame_length - int(np.ceil(RATE / 65)))
    left = frames[:, :len(indices)]
    right = np.take_along_axis(frames, indices + lag[:, None], axis=1)
    norm = np.sqrt(np.sum(left**2, axis=1) * np.sum(right**2, axis=1))
    correlation = np.sum(left * right, axis=1) / np.maximum(norm, 1e-12)
    voiced = (correlation >= .72) & (rms > max(1e-5, rms.max() * .055))
    edges = np.flatnonzero(np.diff(np.r_[False, voiced, False]))
    pitch_values, level_values = [], []
    for start, end in zip(edges[::2], edges[1::2]):
        if end - start < 45:
            continue
        pitch = 1200 * np.log2(f0[start:end])
        # Discard likely octave jumps rather than treating them as modulation.
        if np.max(np.abs(np.diff(pitch))) > 450:
            continue
        level = 20 * np.log10(rms[start:end])
        pitch_values.extend(bandpass(pitch, 3, 9, 100))
        level_values.extend(bandpass(level, 3, 9, 100))
    def rms_or_none(values):
        return float(np.sqrt(np.mean(np.square(values)))) if values else None

    return (float(np.median(f0[voiced])) if voiced.any() else None,
            len(pitch_values) / 100, rms_or_none(pitch_values), rms_or_none(level_values))


def analyze(path):
    samples, original_rate = sf.read(path, always_2d=True, dtype="float32")
    divisor = gcd(RATE, original_rate)
    signal = resample_poly(samples.mean(axis=1), RATE // divisor, original_rate // divisor)
    if len(signal) < RATE // 4 or not np.isfinite(signal).all():
        raise ValueError("audio terlalu pendek atau mengandung sampel tidak valid")
    delay, score, windows, support = echo_candidate(signal)
    f0, voiced_seconds, pitch, level = voice_modulation(signal)
    return dict(duration_s=len(samples) / original_rate, echo_candidate_ms=delay,
                echo_median_correlation=score, echo_window_support=support,
                echo_windows=windows, median_f0_hz=f0, modulation_voiced_s=voiced_seconds,
                pitch_modulation_3_9hz_rms_cents=pitch,
                level_modulation_3_9hz_rms_db=level)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", nargs=2, action="append", metavar=("LABEL", "FOLDER"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for label, folder in args.group:
        paths = sorted(Path(folder).rglob("*.wav"))
        if not paths:
            parser.error(f"folder tanpa WAV: {folder}")
        for path in paths:
            row = {"group": label, "file": str(path)}
            try:
                row.update(analyze(path))
            except (ValueError, RuntimeError) as exc:
                row["error"] = str(exc)
            rows.append(row)
        group = [row for row in rows if row["group"] == label]
        print(label, len(group), "files,", sum(row.get("echo_candidate_ms") is not None for row in group),
              "echo candidates,", sum("error" in row for row in group), "errors", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with args.output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({key: round(val, 5) if isinstance(val, float) else val for key, val in row.items()}
                         for row in rows)


if __name__ == "__main__":
    main()
