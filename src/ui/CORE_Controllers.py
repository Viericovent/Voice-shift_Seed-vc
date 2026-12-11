"""Logika interaksi area input."""

from __future__ import annotations

import logging
import math
import time
from datetime import datetime
from dataclasses import replace
from enum import Enum
from pathlib import Path
from threading import Event
from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

import numpy as np

from src.analysis.ANALYSIS_PitchAutocorrelation import estimate_f0

from config.CONFIG_Settings import (
    APP_NAME,
    INPUT_DIR,
    OUTPUT_DIR,
    RECORDING_MAX_DURATION_S,
    RECORDING_MIN_DURATION_S,
    TEMP_DIR,
)
from src.core.CORE_AudioData import AudioData
from src.core.CORE_Errors import AudioValidationError, DeviceError, ExportError
from src.core.CORE_PresetStore import PresetStore
from src.input.AUDIO_FileLoader import load_audio
from src.input.AUDIO_Recording import Recorder, default_input_index, list_input_devices
from src.output.AUDIO_FileExport import export_audio, write_wav
from src.output.GUI_AudioPlayer import AudioPlayer
from src.pipeline.CORE_AudioPipeline import ProcessParams, process_audio
from src.processing.AUDIO_Preprocessing import preprocess
from src.processing.VC_SeedVC import convert_character
from src.processing.AUDIO_VocalSeparation import isolate_vocals, remix_vocals
from src.ui.GUI_InputLayout import InputView
from src.ui.WORKER_AudioProcessing import DspWorker

logger = logging.getLogger(__name__)


def _unlink_with_retry(path: Path, attempts: int = 10, delay_s: float = 0.05) -> bool:
    """Hapus file dengan percobaan ulang.

    QtMultimedia (backend FFmpeg) kadang masih memegang handle file sesaat
    setelah sumber dilepas, sehingga unlink pertama gagal dengan WinError 32.
    """
    for attempt in range(attempts):
        try:
            path.unlink(missing_ok=True)
            return True
        except OSError as exc:
            if attempt == attempts - 1:
                logger.warning("Gagal menghapus %s: %s", path, exc)
                return False
            time.sleep(delay_s)
    return False


class InputState(str, Enum):
    IDLE = "idle"
    READY = "ready"
    RECORDING = "recording"
    PAUSED = "paused"
    PREVIEW = "preview"


def format_duration(seconds: float, decimals: int = 1) -> str:
    minutes = int(seconds // 60)
    rest = seconds - minutes * 60
    width = 3 + decimals
    return f"{minutes:02d}:{rest:0{width}.{decimals}f}"


class InputController(QObject):
    state_changed = Signal(str)
    audio_changed = Signal(object)

    def __init__(
        self,
        view: InputView,
        player: AudioPlayer,
        parent,
        status_cb: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._view = view
        self._player = player
        self._parent = parent
        self._status_cb = status_cb
        self._recorder = Recorder()
        self._audio: AudioData | None = None
        self._preview_audio: AudioData | None = None
        self._preview_path: Path | None = None
        self._temp_files: set[Path] = set()
        self._state = InputState.IDLE

        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._on_tick)

        self._connect()
        self.refresh_devices()
        self._set_state(InputState.IDLE)

    # ------------------------------------------------------------------ setup
    def _connect(self) -> None:
        v = self._view
        v.drop_zone.file_dropped.connect(self.load_file)
        v.drop_zone.clicked.connect(self.open_file_dialog)
        v.open_button.clicked.connect(self.open_file_dialog)
        v.refresh_button.clicked.connect(self.refresh_devices)
        v.record_button.clicked.connect(self.start_recording)
        v.pause_button.clicked.connect(self.toggle_pause)
        v.stop_button.clicked.connect(self.stop_recording)
        v.preview_button.clicked.connect(self.toggle_preview)
        v.retake_button.clicked.connect(self.retake)
        v.discard_button.clicked.connect(self.discard)
        v.confirm_button.clicked.connect(self.confirm)
        self._player.state_changed.connect(self._on_player_state)
        self._player.error.connect(self._on_player_error)

    # -------------------------------------------------------------- properties
    @property
    def state(self) -> InputState:
        return self._state

    @property
    def audio(self) -> AudioData | None:
        return self._audio

    # ------------------------------------------------------------------ device
    def refresh_devices(self) -> None:
        combo = self._view.device_combo
        combo.clear()
        try:
            devices = list_input_devices()
        except DeviceError as exc:
            logger.error("Device input tidak tersedia: %s", exc)
            self._status("Device input tidak tersedia.")
            self._set_state(self._state)
            return

        for device in devices:
            combo.addItem(f"{device.name} · {device.channels} ch", device.index)

        default_index = default_input_index()
        if default_index is not None:
            position = combo.findData(default_index)
            if position >= 0:
                combo.setCurrentIndex(position)

        if combo.count() == 0:
            self._status("Tidak ada device input. Rekaman dinonaktifkan.")
        self._set_state(self._state)

    # -------------------------------------------------------------------- file
    def open_file_dialog(self) -> None:
        if self._state in (InputState.RECORDING, InputState.PAUSED):
            self._warn("Hentikan rekaman terlebih dahulu.")
            return
        path, _ = QFileDialog.getOpenFileName(
            self._parent,
            "Pilih file audio",
            str(INPUT_DIR),
            "Audio (*.wav *.flac *.ogg)",
        )
        if path:
            self.load_file(path)

    def load_file(self, path: str | Path) -> bool:
        if self._state in (InputState.RECORDING, InputState.PAUSED):
            self._warn("Hentikan rekaman terlebih dahulu.")
            return False

        try:
            audio = load_audio(path)
        except AudioValidationError as exc:
            logger.warning("Validasi gagal untuk %s: %s", path, exc)
            self._warn(str(exc))
            return False
        except Exception as exc:  # jangan tampilkan traceback ke pengguna
            logger.exception("Error tak terduga saat memuat %s", path)
            self._warn("File audio gagal dimuat.")
            return False

        self._discard_preview()
        self._audio = audio
        self._player.load(audio.source_path)  # type: ignore[arg-type]
        self._view.file_meta.setText(self._format_file_meta(audio))
        self._update_source_meta()
        self._set_state(InputState.READY)
        self.audio_changed.emit(audio)

        message = (
            f"File dimuat: {audio.source_path.name} · {format_duration(audio.duration, 2)} · "
            f"{audio.sample_rate:,} Hz · {audio.channel_label}"
        ).replace(",", ".")
        self._status(message)
        if audio.is_silent:
            self._status("Peringatan: audio hampir tanpa sinyal (silent).")
        return True

    # --------------------------------------------------------------- recording
    def start_recording(self) -> None:
        if self._state in (InputState.RECORDING, InputState.PAUSED):
            return
        if self._view.device_combo.count() == 0:
            self._warn("Tidak ada device input yang tersedia.")
            return

        self._discard_preview()
        self._update_source_meta()
        self._player.stop()

        device = self._view.device_combo.currentData()

        try:
            self._recorder.start(device)
        except DeviceError as exc:
            logger.error("Rekaman gagal dimulai: %s", exc)
            self._warn(str(exc))
            self._set_state(InputState.READY if self._audio else InputState.IDLE)
            return

        self._view.rec_time.setText("00:00.0")
        self._view.level_meter.set_level(0.0)
        self._set_state(InputState.RECORDING)
        self._timer.start()
        self._status("Merekam... tekan Stop untuk mengakhiri.")

    def toggle_pause(self) -> None:
        if self._state == InputState.RECORDING:
            self._recorder.pause()
            self._set_state(InputState.PAUSED)
            self._view.level_meter.set_level(0.0)
            self._status("Rekaman dijeda.")
        elif self._state == InputState.PAUSED:
            self._recorder.resume()
            self._set_state(InputState.RECORDING)
            self._status("Rekaman dilanjutkan.")

    def stop_recording(self) -> None:
        if self._state not in (InputState.RECORDING, InputState.PAUSED):
            return

        self._timer.stop()
        self._view.level_meter.set_level(0.0)
        try:
            samples = self._recorder.stop()
        except DeviceError as exc:
            logger.error("Gagal menghentikan rekaman: %s", exc)
            self._warn(str(exc))
            self._set_state(InputState.READY if self._audio else InputState.IDLE)
            return

        sample_rate = self._recorder.sample_rate
        duration = samples.shape[0] / float(sample_rate) if sample_rate else 0.0

        if samples.shape[0] == 0:
            self._warn("Rekaman kosong. Coba rekam ulang.")
            self._set_state(InputState.READY if self._audio else InputState.IDLE)
            return
        if duration < RECORDING_MIN_DURATION_S:
            self._warn(
                f"Rekaman terlalu pendek ({duration:.2f} s). Minimal "
                f"{RECORDING_MIN_DURATION_S:.1f} detik."
            )
            self._set_state(InputState.READY if self._audio else InputState.IDLE)
            return

        audio = AudioData(samples=samples, sample_rate=sample_rate, source="microphone")
        TEMP_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"rec_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
        path = TEMP_DIR / filename

        try:
            write_wav(audio, path)
        except ExportError as exc:
            logger.error("Gagal menulis rekaman sementara: %s", exc)
            self._warn(str(exc))
            self._set_state(InputState.READY if self._audio else InputState.IDLE)
            return

        self._preview_audio = audio
        self._preview_path = path
        self._temp_files.add(path)
        self._player.load(path)
        self._set_state(InputState.PREVIEW)
        self._update_preview_meta()
        self._status(f"Rekaman selesai: {format_duration(duration, 2)}. Putar preview atau gunakan.")

        if audio.is_silent:
            self._status("Peringatan: rekaman hampir tanpa sinyal. Periksa mikrofon.")

    # ----------------------------------------------------------------- preview
    def toggle_preview(self) -> None:
        if self._state != InputState.PREVIEW or self._preview_audio is None:
            return
        self._player.toggle()

    def retake(self) -> None:
        if self._state != InputState.PREVIEW:
            return
        self._player.stop()
        self._discard_preview()
        self._set_state(InputState.READY if self._audio else InputState.IDLE)
        self.start_recording()

    def discard(self) -> None:
        if self._state != InputState.PREVIEW:
            return
        self._player.stop()
        self._discard_preview()
        self._update_source_meta()
        self._set_state(InputState.READY if self._audio else InputState.IDLE)
        self._status("Rekaman dibuang.")

    def confirm(self) -> None:
        if self._state != InputState.PREVIEW or self._preview_audio is None:
            return

        self._audio = self._preview_audio
        self._preview_audio = None
        self._preview_path = None
        self._update_source_meta()
        self._set_state(InputState.READY)
        self.audio_changed.emit(self._audio)
        self._status("Rekaman digunakan sebagai input aktif.")

    # ------------------------------------------------------------------- timer
    def _on_tick(self) -> None:
        elapsed = self._recorder.elapsed
        self._view.rec_time.setText(format_duration(elapsed, 1))

        peak = self._recorder.last_peak
        if peak <= 1e-4:
            level = 0.0
        else:
            db = 20.0 * math.log10(peak)
            level = max(0.0, min(1.0, (db + 60.0) / 60.0))
        self._view.level_meter.set_level(level)

        if elapsed >= RECORDING_MAX_DURATION_S:
            self._status("Batas rekaman 5 menit tercapai; rekaman dihentikan otomatis.")
            self.stop_recording()

    # ------------------------------------------------------------------ helper
    def _discard_preview(self) -> None:
        self._player.clear()
        if self._preview_path is not None:
            _unlink_with_retry(self._preview_path)
            self._temp_files.discard(self._preview_path)
        self._preview_path = None
        self._preview_audio = None

    def _format_file_meta(self, audio: AudioData) -> str:
        name = audio.source_path.name if audio.source_path else "(tanpa nama)"
        size_mb = audio.source_path.stat().st_size / (1024 * 1024) if audio.source_path else 0.0
        return (
            f"{name}\n"
            f"{format_duration(audio.duration, 2)} · {audio.sample_rate:,} Hz · "
            f"{audio.channel_label} · {size_mb:.1f} MB"
        ).replace(",", ".")

    def _update_preview_meta(self) -> None:
        audio = self._preview_audio
        if audio is None:
            return
        self._view.source_meta.setText(
            (
                "Preview rekaman (belum dikonfirmasi)\n"
                f"Durasi  : {format_duration(audio.duration, 2)}\n"
                f"Rate    : {audio.sample_rate:,} Hz\n"
                f"Kanal   : {audio.channels} ({audio.channel_label})\n"
                "Sumber  : Mikrofon"
            ).replace(",", ".")
        )

    def _update_source_meta(self) -> None:
        if self._audio is None:
            self._view.source_meta.setText("Belum ada input aktif.")
            return

        audio = self._audio
        name = audio.source_path.name if audio.source_path else "Rekaman mikrofon"
        source_label = "File" if audio.source == "file" else "Mikrofon"
        self._view.source_meta.setText(
            f"Nama    : {name}\n"
            f"Durasi  : {format_duration(audio.duration, 2)}\n"
            f"Rate    : {audio.sample_rate:,} Hz\n"
            f"Kanal   : {audio.channels} ({audio.channel_label})\n"
            f"f0      : {self._estimate_f0_label(audio)}\n"
            f"Sumber  : {source_label}".replace(",", ".")
        )

    @staticmethod
    def _estimate_f0_label(audio: AudioData) -> str:
        limit = min(audio.samples.shape[0], int(audio.sample_rate * 10))
        _times, f0 = estimate_f0(audio.samples[:limit], audio.sample_rate)
        voiced = f0[f0 > 0]
        if voiced.size == 0:
            return "Tidak terdeteksi"
        return f"±{float(np.median(voiced)):.0f} Hz (perkiraan)"

    def _set_state(self, state: InputState) -> None:
        self._state = state
        v = self._view
        is_recording = state in (InputState.RECORDING, InputState.PAUSED)
        has_device = v.device_combo.count() > 0
        in_preview = state == InputState.PREVIEW

        v.record_button.setEnabled(not is_recording and not in_preview and has_device)
        v.pause_button.setEnabled(is_recording)
        v.pause_button.setText("Lanjutkan" if state == InputState.PAUSED else "Jeda")
        v.stop_button.setEnabled(is_recording)
        v.device_combo.setEnabled(not is_recording)
        v.refresh_button.setEnabled(not is_recording)
        v.open_button.setEnabled(not is_recording)
        v.drop_zone.setEnabled(not is_recording)
        v.tabs.setTabEnabled(0, not is_recording)

        for button in (
            v.preview_button,
            v.retake_button,
            v.discard_button,
            v.confirm_button,
        ):
            button.setEnabled(in_preview)

        v.player_bar.set_enabled(self._audio is not None or in_preview)
        if in_preview:
            v.preview_button.setText(
                "Jeda Preview" if self._player.is_playing else "Putar Preview"
            )
        self.state_changed.emit(state.value)

    def _on_player_state(self, state: str) -> None:
        if self._state == InputState.PREVIEW:
            self._view.preview_button.setText(
                "Jeda Preview" if state == "playing" else "Putar Preview"
            )

    def _on_player_error(self, message: str) -> None:
        logger.error("Player error: %s", message)
        self._status("Pemutaran audio gagal.")

    def _status(self, message: str) -> None:
        self._status_cb(message)

    def _warn(self, message: str) -> None:
        self._status(message)
        QMessageBox.warning(self._parent, APP_NAME, message)

    def close(self) -> None:
        self._timer.stop()
        self._recorder.close()
        self._player.stop()
        self._player.clear()

        for path in list(self._temp_files):
            _unlink_with_retry(path)
        self._temp_files.clear()
        self._preview_path = None


class ProcessingController(QObject):
    """Menjalankan pitch processing di worker thread dan menampilkan hasil."""

    processing_finished = Signal()

    def __init__(
        self,
        input_controller: InputController,
        panel,
        result_player: AudioPlayer,
        visualization,
        parent,
        status_cb: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._input = input_controller
        self._panel = panel
        self._result_player = result_player
        self._visualization = visualization
        self._parent = parent
        self._status_cb = status_cb
        self._worker: DspWorker | None = None
        self._job_id = 0
        self._running_job_id = None
        self._temp_path: Path | None = None
        self._result = None
        self._stale = False
        self._last_semitone = 0
        self._cancel_conversion = Event()

        panel.process_requested.connect(self.process)
        panel.parameters_changed.connect(self._on_parameters_changed)
        panel.engine_changed.connect(self._on_parameters_changed)
        panel.noise_reduction_changed.connect(self._on_parameters_changed)
        panel.output_bar.save_wav_clicked.connect(lambda: self._export("wav"))
        panel.output_bar.save_flac_clicked.connect(lambda: self._export("flac"))
        input_controller.audio_changed.connect(self._on_input_changed)

    def process(self, semitone: int) -> None:
        audio = self._input.audio
        if audio is None:
            self._warn("Pilih file atau rekam suara terlebih dahulu.")
            return
        if self._worker is not None:
            return

        self._job_id += 1
        job_id = self._job_id
        self._running_job_id = job_id
        noise_strength = self._panel.noise_reduction_combo.currentData()
        params = ProcessParams(
            nr_enabled=noise_strength > 0.0,
            nr_strength=noise_strength,
            pitch_semitone=int(semitone),
            eq_gains_db=self._panel.eq_gains,
            brightness_db=self._panel.brightness_db,
            hpf_enabled=self._panel.hpf_enabled,
            formant_ratio=self._panel.character.formant_ratio,
            timbre_tilt_db_per_oct=self._panel.character.timbre_tilt_db_per_oct,
            compression_amount=self._panel.character.compression_amount,
            target_f0_hz=self._panel.character.target_f0_hz,
            adaptive_profile=self._panel.character.adaptive_profile,
            adaptive_strength=self._panel.character.adaptive_strength,
        )

        self._panel.set_busy(True)
        self._panel.set_result_enabled(False)
        self._panel.output_bar.set_enabled(False)
        self._panel.set_status("Memproses...")
        engine = self._panel.engine_combo.currentData()
        hybrid = bool(engine and engine.startswith("hybrid_"))
        character = engine.removeprefix("hybrid_") if engine else None
        self._cancel_conversion.clear()
        if character:
            label = "Hybrid" if hybrid else "Seed-VC V2"
            self._panel.set_status(f"{label} · {character.title()} · memproses di komputer ini…")
            self._status(self._panel.status_label.text())
        else:
            self._show_dsp_status(params)

        vocal_only = self._panel.vocal_only_check.isChecked()
        dialogue = vocal_only and self._panel.dialogue_only_check.isChecked()
        background_gain = self._panel.background_combo.currentData()
        background_label = self._panel.background_combo.currentText()
        if vocal_only:
            self._panel.set_status("Memisahkan vokal dan audio latar…")

        def run_job():
            vocals = isolate_vocals(audio, self._cancel_conversion, dialogue=dialogue) if vocal_only else audio
            if character:
                source = vocals
                if params.nr_enabled:
                    source = preprocess(vocals, nr_enabled=True, nr_strength=params.nr_strength).audio
                result = convert_character(source, character, self._cancel_conversion, hybrid=hybrid)
            else:
                result = process_audio(vocals, params)
            if vocal_only:
                result = replace(
                    result, audio=remix_vocals(audio, vocals, result.audio, background_gain=background_gain),
                    notes=(*result.notes, "Fokus dialog" if dialogue else "Vokal saja", background_label),
                )
            return job_id, 0 if character else params.pitch_semitone, (
                None if character else params.target_f0_hz
            ), result

        worker = DspWorker(run_job, self)
        worker.result_ready.connect(self._on_result)
        worker.failed.connect(self._on_failed)
        worker.finished.connect(self._on_worker_finished)
        self._worker = worker
        worker.start()

    def _show_dsp_status(self, params: ProcessParams) -> None:
        if params.target_f0_hz is not None:
            detail = f"target F0 {params.target_f0_hz:.0f} Hz"
        else:
            detail = f"pitch {params.pitch_semitone:+d} semitone"
        adaptive = (
            "off"
            if params.adaptive_profile is None or params.adaptive_strength <= 0.0
            else f"{params.adaptive_strength * 100:.0f}% ({params.adaptive_profile})"
        )
        self._status(
            f"Memproses {detail}, "
            f"formant {'off' if params.formant_ratio is None else f'{params.formant_ratio:.2f}×'}, "
            f"tilt {params.timbre_tilt_db_per_oct:+.1f} dB/okt, "
            f"adaptive {adaptive}, "
            f"kompresi {params.compression_amount * 100:.0f}%..."
        )

    def _on_result(self, payload) -> None:
        job_id, semitone, target_f0, result = payload
        if job_id != self._job_id:
            return

        try:
            self._cleanup_temp()
            TEMP_DIR.mkdir(parents=True, exist_ok=True)
            path = TEMP_DIR / f"proc_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
            write_wav(result.audio, path)
        except ExportError as exc:
            logger.error("Gagal menulis hasil sementara: %s", exc)
            self._panel.set_status("Gagal menyimpan hasil sementara.")
            self._warn(str(exc))
            return

        applied = (
            float(result.applied_pitch_semitone)
            if result.applied_pitch_semitone is not None
            else float(semitone)
        )
        self._temp_path = path
        self._result = result
        self._stale = False
        self._last_semitone = int(round(applied))
        self._result_player.load(path)
        self._visualization.set_processed(result.audio)
        self._panel.set_result_enabled(True)
        rate_label = f"{result.audio.sample_rate:,}".replace(",", ".")
        self._panel.output_bar.set_info(
            f"{result.audio.duration:.2f} s · {rate_label} Hz · "
            f"peak {20 * math.log10(max(result.audio.peak, 1e-9)):.1f} dBFS"
        )
        self._panel.output_bar.set_enabled(True)
        if self._panel.engine_combo.currentData():
            self._panel.set_status("Selesai · " + " · ".join(result.notes))
        elif target_f0 is not None:
            self._panel.set_status(
                f"Selesai: target {target_f0:.0f} Hz ({applied:+.1f} st) · "
                f"{result.audio.duration:.2f} s"
            )
        else:
            self._panel.set_status(
                f"Selesai: {semitone:+d} st · {result.audio.duration:.2f} s"
            )
        self._status("Hasil siap diputar dan disimpan.")
        self.processing_finished.emit()

    def _on_failed(self, message: str) -> None:
        if self._running_job_id != self._job_id:
            return
        logger.error("Pemrosesan gagal: %s", message)
        self._panel.set_status("Pemrosesan gagal.")
        self._warn(message or "Pemrosesan gagal.")

    def _on_worker_finished(self) -> None:
        worker = self._worker
        self._worker = None
        self._running_job_id = None
        self._panel.set_busy(False)
        if worker is not None:
            worker.deleteLater()

    def _on_input_changed(self, _audio) -> None:
        self._cancel_conversion.set()
        self._job_id += 1
        self._cleanup_temp()
        self._result = None
        self._stale = False
        self._result_player.clear()
        self._visualization.set_processed(None)
        self._panel.set_result_enabled(False)
        self._panel.output_bar.set_enabled(False)
        self._panel.output_bar.set_info("Belum ada hasil")
        self._panel.set_status("Belum diproses")

    def _on_parameters_changed(self) -> None:
        if self._result is not None and not self._stale:
            self._stale = True
            self._panel.output_bar.set_enabled(False)
            self._panel.output_bar.set_info("Parameter berubah, proses ulang")
            self._panel.set_status("Parameter berubah; proses ulang.")

    def _export(self, fmt: str) -> None:
        if self._result is None:
            self._warn("Belum ada hasil untuk disimpan.")
            return
        if self._stale:
            self._warn("Parameter sudah berubah. Proses ulang sebelum menyimpan.")
            return

        source = self._input.audio
        stem = source.source_path.stem if source and source.source_path else "rekaman"
        engine = self._panel.engine_combo.currentData()
        suffix = f"pitch{self._last_semitone:+d}"
        if engine:
            suffix = engine if engine.startswith("hybrid_") else f"seedvc_{engine}"
        default = OUTPUT_DIR / f"{stem}_{suffix}.{fmt}"
        filters = "Audio WAV (*.wav)" if fmt == "wav" else "Audio FLAC (*.flac)"
        path, _selected = QFileDialog.getSaveFileName(
            self._parent,
            "Simpan Audio",
            str(default),
            filters,
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not path:
            return

        target = Path(path)
        if target.exists():
            reply = QMessageBox.question(
                self._parent,
                APP_NAME,
                f"File sudah ada. Timpa?\n{target.name}",
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        try:
            saved = export_audio(self._result.audio, path, fmt)
        except ExportError as exc:
            logger.error("Ekspor gagal: %s", exc)
            self._warn(str(exc))
            return

        self._status(f"Disimpan: {saved.name}")
        QMessageBox.information(self._parent, APP_NAME, f"Audio disimpan:\n{saved}")

    def _cleanup_temp(self) -> None:
        if self._temp_path is None:
            return
        self._result_player.clear()
        _unlink_with_retry(self._temp_path)
        self._temp_path = None

    def _status(self, message: str) -> None:
        self._status_cb(message)

    def _warn(self, message: str) -> None:
        self._status(message)
        QMessageBox.warning(self._parent, APP_NAME, message)

    def close(self) -> None:
        if self._worker is not None:
            self._cancel_conversion.set()
            self._worker.wait()
            self._worker = None
        self._cleanup_temp()
        self._result_player.stop()
        self._result_player.clear()


class PresetController(QObject):
    """Mengelola preset bawaan dan preset kustom."""

    def __init__(
        self,
        panel,
        store: PresetStore,
        builtins,
        parent,
        status_cb: Callable[[str], None],
    ) -> None:
        super().__init__(parent)
        self._panel = panel
        self._store = store
        self._builtins = list(builtins)
        self._custom = store.load()
        self._applying = False
        self._status_cb = status_cb

        panel.preset_bar.preset_selected.connect(self._on_preset_selected)
        panel.preset_bar.save_clicked.connect(self._on_save)
        panel.preset_bar.delete_clicked.connect(self._on_delete)
        panel.parameters_changed.connect(self._on_parameters_changed)
        panel.reset_performed.connect(self._on_reset)

        self._refresh()

    def presets(self) -> list:
        return [*self._builtins, *self._custom]

    def _refresh(self, select: str | None = None) -> None:
        self._panel.preset_bar.set_presets(self.presets())
        if select is not None:
            self._panel.preset_bar.select_name(select)

    def _on_preset_selected(self, preset) -> None:
        if preset is None or self._applying:
            return
        self._applying = True
        try:
            self._panel.apply_preset(preset)
        finally:
            self._applying = False
        self._status(
            f"Preset '{preset.name}' diterapkan. Parameter masih bisa diubah."
        )

    def _on_parameters_changed(self) -> None:
        if self._applying:
            return
        if self._panel.preset_bar.current_preset() is not None:
            self._panel.preset_bar.select_none()

    def _on_reset(self) -> None:
        self._panel.preset_bar.select_none()
        self._status("Parameter direset ke default.")

    def _on_save(self) -> None:
        name, ok = QInputDialog.getText(self._parent(), "Simpan Preset", "Nama preset:")
        if not ok:
            return
        name = name.strip()
        if not name:
            self._warn("Nama preset tidak boleh kosong.")
            return

        existing = next(
            (p for p in self._custom if p.name.casefold() == name.casefold()), None
        )
        if existing is not None:
            reply = QMessageBox.question(
                self._parent(),
                APP_NAME,
                f"Preset '{existing.name}' sudah ada. Timpa?",
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        try:
            preset = PresetStore.new_preset(name, **self._panel.current_parameters())
        except ValueError as exc:
            self._warn(str(exc))
            return

        self._custom = PresetStore.upsert(self._custom, preset)
        if not self._persist():
            return
        self._refresh(select=preset.name)
        self._status(f"Preset '{preset.name}' disimpan.")

    def _on_delete(self) -> None:
        preset = self._panel.preset_bar.current_preset()
        if preset is None or preset.builtin:
            return
        reply = QMessageBox.question(
            self._parent(), APP_NAME, f"Hapus preset '{preset.name}'?"
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        self._custom = PresetStore.remove(self._custom, preset.name)
        if not self._persist():
            return
        self._refresh()
        self._panel.preset_bar.select_none()
        self._status(f"Preset '{preset.name}' dihapus.")

    def _persist(self) -> bool:
        try:
            self._store.save(self._custom)
        except OSError as exc:
            logger.error("Gagal menyimpan preset: %s", exc)
            self._warn(f"Gagal menyimpan preset: {exc}")
            return False
        return True

    def _parent(self):
        return self.parent()

    def _warn(self, message: str) -> None:
        self._status(message)
        QMessageBox.warning(self._parent(), APP_NAME, message)

    def _status(self, message: str) -> None:
        self._status_cb(message)
