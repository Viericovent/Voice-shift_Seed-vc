"""Rekaman mikrofon lokal dengan sounddevice."""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass

import numpy as np
import sounddevice as sd

from config.CONFIG_Settings import RECORDING_CHANNELS, RECORDING_SAMPLE_RATE
from src.core.CORE_Errors import DeviceError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class InputDevice:
    index: int
    name: str
    channels: int
    default_samplerate: float


def list_input_devices() -> list[InputDevice]:
    """Daftar device yang memiliki kanal input."""
    try:
        devices = sd.query_devices()
    except sd.PortAudioError as exc:
        raise DeviceError("PortAudio tidak tersedia di sistem ini.") from exc

    result: list[InputDevice] = []
    for index, device in enumerate(devices):
        channels = int(device.get("max_input_channels", 0))
        if channels > 0:
            result.append(
                InputDevice(
                    index=index,
                    name=str(device.get("name", f"Device {index}")),
                    channels=channels,
                    default_samplerate=float(device.get("default_samplerate", 0.0)),
                )
            )
    return result


def default_input_index() -> int | None:
    try:
        index = sd.default.device[0]
    except (sd.PortAudioError, TypeError):
        return None
    return int(index) if index is not None and int(index) >= 0 else None


class Recorder:
    """Perekam mono/stereo berbasis InputStream.

    Pause tidak menutup stream; frame yang masuk saat pause dibuang.
    """

    def __init__(
        self,
        sample_rate: int = RECORDING_SAMPLE_RATE,
        channels: int = RECORDING_CHANNELS,
    ) -> None:
        self._requested_sr = int(sample_rate)
        self._channels = int(channels)
        self._sr = int(sample_rate)
        self._frames: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._stream: sd.InputStream | None = None
        self._paused = False
        self._n_samples = 0
        self._peak = 0.0
        self._last_peak = 0.0

    @property
    def is_active(self) -> bool:
        return self._stream is not None

    @property
    def is_paused(self) -> bool:
        return self._paused

    @property
    def sample_rate(self) -> int:
        return self._sr

    @property
    def channels(self) -> int:
        return self._channels

    @property
    def elapsed(self) -> float:
        with self._lock:
            return self._n_samples / float(self._sr)

    @property
    def peak(self) -> float:
        """Peak maksimum sejak start (untuk validasi)."""
        with self._lock:
            return self._peak

    @property
    def last_peak(self) -> float:
        """Peak blok terakhir (untuk level meter)."""
        with self._lock:
            return self._last_peak

    def start(self, device: int | None = None) -> None:
        if self._stream is not None:
            raise DeviceError("Rekaman sudah berjalan.")

        self._sr = self._negotiate_sample_rate(device)
        with self._lock:
            self._frames = []
            self._n_samples = 0
            self._peak = 0.0
            self._last_peak = 0.0
        self._paused = False

        try:
            self._stream = sd.InputStream(
                device=device,
                samplerate=self._sr,
                channels=self._channels,
                dtype="float32",
                callback=self._callback,
            )
            self._stream.start()
        except sd.PortAudioError as exc:
            self._stream = None
            logger.error("Gagal membuka device input %s: %s", device, exc)
            raise DeviceError(f"Device input gagal dibuka: {exc}") from exc

        logger.info("Rekaman dimulai: device=%s, %d Hz, %d kanal", device, self._sr, self._channels)

    def _negotiate_sample_rate(self, device: int | None) -> int:
        try:
            sd.check_input_settings(
                device=device,
                samplerate=self._requested_sr,
                channels=self._channels,
                dtype="float32",
            )
            return self._requested_sr
        except Exception:
            pass

        try:
            info = sd.query_devices(device, "input")
            fallback = int(info["default_samplerate"])
            sd.check_input_settings(
                device=device,
                samplerate=fallback,
                channels=self._channels,
                dtype="float32",
            )
            logger.info("Sample rate %d tidak didukung; memakai %d", self._requested_sr, fallback)
            return fallback
        except Exception as exc:
            raise DeviceError("Device input tidak mendukung format rekaman yang diminta.") from exc

    def _callback(self, indata, frames, time_info, status) -> None:
        if status:
            logger.warning("Status PortAudio: %s", status)
        if self._paused:
            return

        block = indata.copy()
        block_peak = float(np.max(np.abs(block))) if block.size else 0.0
        with self._lock:
            self._frames.append(block)
            self._n_samples += block.shape[0]
            self._last_peak = block_peak
            if block_peak > self._peak:
                self._peak = block_peak

    def pause(self) -> None:
        if self._stream is None:
            raise DeviceError("Tidak ada rekaman yang berjalan.")
        self._paused = True

    def resume(self) -> None:
        if self._stream is None:
            raise DeviceError("Tidak ada rekaman yang berjalan.")
        self._paused = False

    def stop(self) -> np.ndarray:
        """Hentikan stream dan kembalikan sampel (n, kanal)."""
        stream = self._stream
        if stream is None:
            raise DeviceError("Tidak ada rekaman yang berjalan.")

        try:
            stream.stop()
            stream.close()
        except sd.PortAudioError as exc:
            logger.warning("Gagal menutup stream: %s", exc)
        finally:
            self._stream = None
            self._paused = False

        with self._lock:
            frames = self._frames
            self._frames = []

        if not frames:
            return np.zeros((0, self._channels), dtype=np.float32)

        data = np.concatenate(frames, axis=0).astype(np.float32, copy=False)
        logger.info("Rekaman selesai: %d sampel (%.2f s)", data.shape[0], data.shape[0] / self._sr)
        return data

    def close(self) -> None:
        if self._stream is None:
            return
        try:
            self._stream.stop()
            self._stream.close()
        except Exception as exc:  # jangan gagalkan penutupan aplikasi
            logger.warning("Gagal menutup stream saat exit: %s", exc)
        finally:
            self._stream = None
            self._paused = False
