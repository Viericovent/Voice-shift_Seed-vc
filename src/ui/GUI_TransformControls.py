"""Widget kustom untuk area input."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.output.GUI_AudioPlayer import AudioPlayer
from config.CONFIG_Settings import (
    COMPRESSION_MAX,
    COMPRESSION_MIN,
    FORMANT_RATIO_MAX,
    FORMANT_RATIO_MIN,
    TARGET_F0_MAX_HZ,
    TARGET_F0_MIN_HZ,
    TIMBRE_TILT_MAX_DB_PER_OCT,
    TIMBRE_TILT_MIN_DB_PER_OCT,
)


def format_ms(ms: int) -> str:
    seconds = max(0, int(ms)) // 1000
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class WheelGuardSlider(QSlider):
    """Slider yang tidak mencuri roda mouse saat panel digulir.

    Nilai hanya berubah lewat roda bila slider sedang fokus (mis. setelah diklik);
    selain itu event diabaikan agar diteruskan ke QScrollArea induk.
    """

    def wheelEvent(self, event) -> None:  # noqa: N802 (API Qt)
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class DropZone(QFrame):
    """Area drag-and-drop file audio."""

    file_dropped = Signal(str)
    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(110)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)

        title = QLabel("Tarik file audio ke sini")
        title.setObjectName("DropTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        sub = QLabel("atau klik untuk memilih file\nWAV, FLAC, OGG · maks 10 menit / 100 MB")
        sub.setObjectName("DropSub")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(title)
        layout.addWidget(sub)

    def dragEnterEvent(self, event) -> None:  # noqa: N802 (API Qt)
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self.update()

    def dropEvent(self, event) -> None:  # noqa: N802
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self.file_dropped.emit(urls[0].toLocalFile())
            event.acceptProposedAction()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class LevelMeter(QWidget):
    """Indikator level sederhana 0..1."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._level = 0.0
        self.setMinimumHeight(12)
        self.setMaximumHeight(12)

    def set_level(self, level: float) -> None:
        level = max(0.0, min(1.0, float(level)))
        if abs(level - self._level) > 0.005:
            self._level = level
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(0, 0, -1, -1)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#232833"))
        painter.drawRoundedRect(rect, 4, 4)

        if self._level > 0:
            width = int(rect.width() * self._level)
            if self._level > 0.9:
                color = QColor("#ff5c5c")
            elif self._level > 0.7:
                color = QColor("#ffb84d")
            else:
                color = QColor("#4f8cff")
            painter.setBrush(color)
            painter.drawRoundedRect(rect.adjusted(0, 0, -(rect.width() - width), 0), 4, 4)
        painter.end()


class PlayerBar(QWidget):
    """Play/pause, seek, dan waktu untuk satu AudioPlayer."""

    def __init__(self, player: AudioPlayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._player = player
        self._seeking = False

        self.play_button = QPushButton("Putar")
        self.play_button.setObjectName("PlayButton")
        self.play_button.setFixedWidth(84)

        self.slider = WheelGuardSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.setEnabled(False)

        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setObjectName("TimeLabel")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(self.play_button)
        layout.addWidget(self.slider, 1)
        layout.addWidget(self.time_label)

        self.play_button.clicked.connect(self._player.toggle)
        self._player.position_changed.connect(self._on_position)
        self._player.duration_changed.connect(self._on_duration)
        self._player.state_changed.connect(self._on_state)
        self.slider.sliderPressed.connect(self._on_slider_pressed)
        self.slider.sliderReleased.connect(self._on_slider_released)

    def set_enabled(self, enabled: bool) -> None:
        self.play_button.setEnabled(enabled)
        self.slider.setEnabled(enabled and self.slider.maximum() > 0)

    def reset(self) -> None:
        self._seeking = False
        self.slider.setRange(0, 0)
        self.slider.setValue(0)
        self.time_label.setText("00:00 / 00:00")
        self.play_button.setText("Putar")
        self.set_enabled(False)

    def _on_position(self, position: int) -> None:
        if not self._seeking:
            self.slider.setValue(position)
        self.time_label.setText(f"{format_ms(position)} / {format_ms(self.slider.maximum())}")

    def _on_duration(self, duration: int) -> None:
        self.slider.setRange(0, max(0, duration))
        self.slider.setEnabled(duration > 0)
        self.time_label.setText(
            f"{format_ms(self._player.position)} / {format_ms(max(0, duration))}"
        )

    def _on_state(self, state: str) -> None:
        self.play_button.setText("Jeda" if state == "playing" else "Putar")

    def _on_slider_pressed(self) -> None:
        self._seeking = True

    def _on_slider_released(self) -> None:
        self._seeking = False
        self._player.seek(self.slider.value())


class EqPanel(QWidget):
    """5 band EQ, brightness macro, dan toggle HPF."""

    changed = Signal()

    BAND_LABELS = ("80", "250", "1k", "4k", "12k")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("EqPanel")

        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        header = QLabel("Equalizer")
        header.setObjectName("FieldLabel")
        header.setMinimumHeight(20)
        self.hpf_check = QCheckBox("HPF 80 Hz")
        grid.addWidget(header, 0, 0)
        grid.setRowMinimumHeight(0, 24)
        grid.addWidget(self.hpf_check, 0, 1, 1, 2, Qt.AlignmentFlag.AlignRight)

        self.sliders: list[QSlider] = []
        self.value_labels: list[QLabel] = []

        for row, name in enumerate(self.BAND_LABELS, start=1):
            band_label = QLabel(f"{name} Hz")
            band_label.setObjectName("Hint")
            band_label.setFixedWidth(52)
            band_label.setMinimumHeight(20)

            slider = WheelGuardSlider(Qt.Orientation.Horizontal)
            slider.setRange(-12, 12)
            slider.setValue(0)
            slider.setObjectName("EqSlider")
            slider.setFixedHeight(20)

            value = QLabel("0.0 dB")
            value.setObjectName("MetaValue")
            value.setFixedWidth(58)
            value.setMinimumHeight(20)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            grid.addWidget(band_label, row, 0)
            grid.addWidget(slider, row, 1)
            grid.addWidget(value, row, 2)

            slider.valueChanged.connect(self._on_band_changed)
            self.sliders.append(slider)
            self.value_labels.append(value)

        grid.setColumnStretch(1, 1)

        self.hpf_check.toggled.connect(lambda _checked: self.changed.emit())

    @property
    def gains(self) -> tuple[float, ...]:
        return tuple(float(slider.value()) for slider in self.sliders)

    @property
    def hpf_enabled(self) -> bool:
        return bool(self.hpf_check.isChecked())

    def _on_band_changed(self, value: int) -> None:
        index = self.sliders.index(self.sender())
        self.value_labels[index].setText(f"{value:+.1f} dB" if value else "0.0 dB")
        self.changed.emit()

    def reset(self) -> None:
        for slider in self.sliders:
            slider.blockSignals(True)
            slider.setValue(0)
            slider.blockSignals(False)
        for label in self.value_labels:
            label.setText("0.0 dB")
        self.hpf_check.blockSignals(True)
        self.hpf_check.setChecked(False)
        self.hpf_check.blockSignals(False)
        self.changed.emit()

    def set_enabled(self, enabled: bool) -> None:
        for slider in self.sliders:
            slider.setEnabled(enabled)
        self.hpf_check.setEnabled(enabled)


class CharacterPanel(QWidget):
    """Kontrol formant, tilt timbre, kompresi, dan target F0."""

    changed = Signal()
    auto_f0_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("CharacterPanel")

        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        header = QLabel("Karakter")
        header.setObjectName("FieldLabel")
        header.setMinimumHeight(20)
        grid.addWidget(header, 0, 0, 1, 3)
        grid.setRowMinimumHeight(0, 24)

        # Formant
        self.formant_check = QCheckBox("Formant")
        self.formant_check.setToolTip(
            "Aktifkan pergeseran formant relatif terhadap suara sumber. "
            "1.00× mempertahankan ukuran rongga sumber."
        )
        self.formant_slider = WheelGuardSlider(Qt.Orientation.Horizontal)
        self.formant_slider.setRange(
            int(round(FORMANT_RATIO_MIN * 100)), int(round(FORMANT_RATIO_MAX * 100))
        )
        self.formant_slider.setValue(100)
        self.formant_slider.setObjectName("EqSlider")
        self.formant_slider.setFixedHeight(20)
        self.formant_slider.setEnabled(False)
        self.formant_label = QLabel("1.00×")
        self.formant_label.setObjectName("MetaValue")
        self.formant_label.setFixedWidth(58)
        self.formant_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        grid.addWidget(self.formant_check, 1, 0)
        grid.addWidget(self.formant_slider, 1, 1)
        grid.addWidget(self.formant_label, 1, 2)

        # Timbre tilt
        tilt_label = QLabel("Tilt")
        tilt_label.setObjectName("Hint")
        tilt_label.setFixedWidth(64)
        self.tilt_slider = WheelGuardSlider(Qt.Orientation.Horizontal)
        self.tilt_slider.setRange(
            int(round(TIMBRE_TILT_MIN_DB_PER_OCT * 2)),
            int(round(TIMBRE_TILT_MAX_DB_PER_OCT * 2)),
        )
        self.tilt_slider.setValue(0)
        self.tilt_slider.setObjectName("EqSlider")
        self.tilt_slider.setFixedHeight(20)
        self.tilt_label = QLabel("0.0 dB/okt")
        self.tilt_label.setObjectName("MetaValue")
        self.tilt_label.setFixedWidth(58)
        self.tilt_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        grid.addWidget(tilt_label, 2, 0)
        grid.addWidget(self.tilt_slider, 2, 1)
        grid.addWidget(self.tilt_label, 2, 2)

        # Compression
        comp_label = QLabel("Kompresi")
        comp_label.setObjectName("Hint")
        comp_label.setFixedWidth(64)
        self.compression_slider = WheelGuardSlider(Qt.Orientation.Horizontal)
        self.compression_slider.setRange(
            int(round(COMPRESSION_MIN * 100)), int(round(COMPRESSION_MAX * 100))
        )
        self.compression_slider.setValue(0)
        self.compression_slider.setObjectName("EqSlider")
        self.compression_slider.setFixedHeight(20)
        self.compression_label = QLabel("0%")
        self.compression_label.setObjectName("MetaValue")
        self.compression_label.setFixedWidth(58)
        self.compression_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        grid.addWidget(comp_label, 3, 0)
        grid.addWidget(self.compression_slider, 3, 1)
        grid.addWidget(self.compression_label, 3, 2)

        # Target F0
        self.auto_f0_check = QCheckBox("Target F0")
        self.auto_f0_check.setToolTip(
            "Hitung pitch otomatis dari F0 input agar mendekati target. "
            "Slider Pitch dinonaktifkan saat mode ini aktif."
        )
        self.f0_spin = QDoubleSpinBox()
        self.f0_spin.setRange(TARGET_F0_MIN_HZ, TARGET_F0_MAX_HZ)
        self.f0_spin.setDecimals(0)
        self.f0_spin.setSingleStep(1.0)
        self.f0_spin.setSuffix(" Hz")
        self.f0_spin.setValue(320.0)
        self.f0_spin.setFixedWidth(90)
        self.f0_spin.setEnabled(False)
        grid.addWidget(self.auto_f0_check, 4, 0)
        grid.addWidget(self.f0_spin, 4, 1)

        # Adaptive strength
        adaptive_label = QLabel("Adaptive")
        adaptive_label.setObjectName("Hint")
        adaptive_label.setFixedWidth(64)
        self.adaptive_slider = WheelGuardSlider(Qt.Orientation.Horizontal)
        self.adaptive_slider.setRange(0, 100)
        self.adaptive_slider.setValue(0)
        self.adaptive_slider.setObjectName("EqSlider")
        self.adaptive_slider.setFixedHeight(20)
        self.adaptive_slider.setEnabled(False)
        self.adaptive_slider.setToolTip(
            "Eksperimental. Menyesuaikan energi 5 pita mengikuti profil preset. "
            "0% mematikan stage. Pilih preset Lumine atau Furina untuk mengaktifkan."
        )
        self.adaptive_value_label = QLabel("0%")
        self.adaptive_value_label.setObjectName("MetaValue")
        self.adaptive_value_label.setFixedWidth(58)
        self.adaptive_value_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        grid.addWidget(adaptive_label, 5, 0)
        grid.addWidget(self.adaptive_slider, 5, 1)
        grid.addWidget(self.adaptive_value_label, 5, 2)

        self._adaptive_profile: str | None = None
        grid.setColumnStretch(1, 1)

        self.formant_check.toggled.connect(self._on_formant_toggled)
        self.formant_slider.valueChanged.connect(self._on_formant_changed)
        self.tilt_slider.valueChanged.connect(self._on_tilt_changed)
        self.compression_slider.valueChanged.connect(self._on_compression_changed)
        self.auto_f0_check.toggled.connect(self._on_auto_f0_toggled)
        self.f0_spin.valueChanged.connect(self._on_f0_value_changed)
        self.adaptive_slider.valueChanged.connect(self._on_adaptive_changed)

    @property
    def formant_ratio(self) -> float | None:
        if not self.formant_check.isChecked():
            return None
        return float(self.formant_slider.value()) / 100.0

    @property
    def timbre_tilt_db_per_oct(self) -> float:
        return float(self.tilt_slider.value()) / 2.0

    @property
    def compression_amount(self) -> float:
        return float(self.compression_slider.value()) / 100.0

    @property
    def target_f0_hz(self) -> float | None:
        if not self.auto_f0_check.isChecked():
            return None
        return float(self.f0_spin.value())

    @property
    def auto_f0_enabled(self) -> bool:
        return bool(self.auto_f0_check.isChecked())

    @property
    def adaptive_profile(self) -> str | None:
        return self._adaptive_profile

    @property
    def adaptive_strength(self) -> float:
        return float(self.adaptive_slider.value()) / 100.0

    def _on_formant_toggled(self, enabled: bool) -> None:
        self.formant_slider.setEnabled(enabled and self.isEnabled())
        if not enabled:
            self.formant_slider.blockSignals(True)
            self.formant_slider.setValue(100)
            self.formant_slider.blockSignals(False)
            self.formant_label.setText("1.00×")
        self.changed.emit()

    def _on_formant_changed(self, value: int) -> None:
        self.formant_label.setText(f"{value / 100.0:.2f}×")
        self.changed.emit()

    def _on_tilt_changed(self, value: int) -> None:
        tilt = value / 2.0
        self.tilt_label.setText(f"{tilt:+.1f} dB/okt" if value else "0.0 dB/okt")
        self.changed.emit()

    def _on_compression_changed(self, value: int) -> None:
        self.compression_label.setText(f"{value}%" if value else "0%")
        self.changed.emit()

    def _on_auto_f0_toggled(self, enabled: bool) -> None:
        self.f0_spin.setEnabled(enabled and self.isEnabled())
        self.auto_f0_changed.emit(enabled)
        self.changed.emit()

    def _on_f0_value_changed(self, _value: float) -> None:
        if self.auto_f0_check.isChecked():
            self.changed.emit()

    def _on_adaptive_changed(self, value: int) -> None:
        self.adaptive_value_label.setText(f"{value}%" if value else "0%")
        self.changed.emit()

    def apply_values(
        self,
        formant_ratio: float | None,
        tilt_db_per_oct: float,
        compression_amount: float,
        target_f0_hz: float | None,
        adaptive_profile: str | None = None,
        adaptive_strength: float = 0.0,
    ) -> None:
        widgets = [
            self.formant_check,
            self.formant_slider,
            self.tilt_slider,
            self.compression_slider,
            self.auto_f0_check,
            self.f0_spin,
            self.adaptive_slider,
        ]
        for widget in widgets:
            widget.blockSignals(True)
        try:
            if formant_ratio is None:
                self.formant_check.setChecked(False)
                self.formant_slider.setValue(100)
                self.formant_slider.setEnabled(False)
                self.formant_label.setText("1.00×")
            else:
                self.formant_check.setChecked(True)
                self.formant_slider.setValue(int(round(formant_ratio * 100)))
                self.formant_slider.setEnabled(True)
                self.formant_label.setText(f"{formant_ratio:.2f}×")

            tilt_step = int(round(float(tilt_db_per_oct) * 2))
            self.tilt_slider.setValue(tilt_step)
            self.tilt_label.setText(
                f"{tilt_db_per_oct:+.1f} dB/okt" if tilt_step else "0.0 dB/okt"
            )

            comp_step = int(round(float(compression_amount) * 100))
            self.compression_slider.setValue(comp_step)
            self.compression_label.setText(f"{comp_step}%" if comp_step else "0%")

            if target_f0_hz is None:
                self.auto_f0_check.setChecked(False)
                self.f0_spin.setEnabled(False)
            else:
                self.auto_f0_check.setChecked(True)
                self.f0_spin.setValue(float(target_f0_hz))
                self.f0_spin.setEnabled(True)

            self._adaptive_profile = adaptive_profile
            if adaptive_profile is None:
                self.adaptive_slider.setValue(0)
                self.adaptive_slider.setEnabled(False)
                self.adaptive_value_label.setText("0%")
                self.adaptive_slider.setToolTip(
                    "Pilih preset Lumine atau Furina untuk mengaktifkan adaptive."
                )
            else:
                step = int(round(float(adaptive_strength) * 100))
                self.adaptive_slider.setValue(step)
                self.adaptive_slider.setEnabled(self.isEnabled())
                self.adaptive_value_label.setText(f"{step}%")
                self.adaptive_slider.setToolTip(
                    f"Profil adaptive: {adaptive_profile}. "
                    "0% mematikan stage."
                )
        finally:
            for widget in widgets:
                widget.blockSignals(False)

        self.auto_f0_changed.emit(self.auto_f0_check.isChecked())

    def reset(self) -> None:
        self.apply_values(None, 0.0, 0.0, None)
        self.changed.emit()

    def set_enabled(self, enabled: bool) -> None:
        self.formant_check.setEnabled(enabled)
        self.formant_slider.setEnabled(enabled and self.formant_check.isChecked())
        self.tilt_slider.setEnabled(enabled)
        self.compression_slider.setEnabled(enabled)
        self.auto_f0_check.setEnabled(enabled)
        self.f0_spin.setEnabled(enabled and self.auto_f0_check.isChecked())
        self.adaptive_slider.setEnabled(
            enabled and self._adaptive_profile is not None
        )


class PresetBar(QWidget):
    """Pemilih preset, tombol simpan, dan tombol hapus."""

    preset_selected = Signal(object)
    save_clicked = Signal()
    delete_clicked = Signal()

    PLACEHOLDER = "Pilih preset"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PresetBar")

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        label = QLabel("Preset")
        label.setObjectName("FieldLabel")
        label.setFixedWidth(64)

        self.combo = QComboBox()
        self.combo.setMinimumWidth(170)

        self.save_button = QPushButton("Simpan")
        self.save_button.setObjectName("SmallButton")
        self.delete_button = QPushButton("Hapus")
        self.delete_button.setObjectName("SmallButton")
        self.delete_button.setEnabled(False)

        row.addWidget(label)
        row.addWidget(self.combo, 1)
        row.addWidget(self.save_button)
        row.addWidget(self.delete_button)

        self.combo.currentIndexChanged.connect(self._on_index_changed)
        self.save_button.clicked.connect(self.save_clicked)
        self.delete_button.clicked.connect(self.delete_clicked)

    def set_presets(self, presets) -> None:
        current = self.current_name()
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItem(self.PLACEHOLDER, None)
        for preset in presets:
            self.combo.addItem(preset.name, preset)
        self.combo.blockSignals(False)
        if current is not None:
            self.select_name(current)
        else:
            self.delete_button.setEnabled(False)

    def current_preset(self):
        return self.combo.currentData()

    def current_name(self) -> str | None:
        preset = self.combo.currentData()
        return preset.name if preset is not None else None

    def select_none(self) -> None:
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(0)
        self.combo.blockSignals(False)
        self.delete_button.setEnabled(False)

    def select_name(self, name: str) -> None:
        for index in range(self.combo.count()):
            preset = self.combo.itemData(index)
            if preset is not None and preset.name == name:
                self.combo.setCurrentIndex(index)
                self.delete_button.setEnabled(not preset.builtin)
                return

    def _on_index_changed(self, _index: int) -> None:
        preset = self.combo.currentData()
        self.delete_button.setEnabled(preset is not None and not preset.builtin)
        self.preset_selected.emit(preset)


class OutputBar(QWidget):
    """Info hasil dan tombol simpan WAV/FLAC."""

    save_wav_clicked = Signal()
    save_flac_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("OutputBar")

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        label = QLabel("Hasil")
        label.setObjectName("FieldLabel")
        label.setFixedWidth(64)

        self.info = QLabel("Belum ada hasil")
        self.info.setObjectName("Hint")

        self.wav_button = QPushButton("Simpan WAV")
        self.wav_button.setObjectName("SmallButton")
        self.flac_button = QPushButton("Simpan FLAC")
        self.flac_button.setObjectName("SmallButton")
        self.wav_button.setEnabled(False)
        self.flac_button.setEnabled(False)

        row.addWidget(label)
        row.addWidget(self.info, 1)
        row.addWidget(self.wav_button)
        row.addWidget(self.flac_button)

        self.wav_button.clicked.connect(self.save_wav_clicked)
        self.flac_button.clicked.connect(self.save_flac_clicked)

    def set_info(self, text: str) -> None:
        self.info.setText(text)

    def set_enabled(self, enabled: bool) -> None:
        self.wav_button.setEnabled(enabled)
        self.flac_button.setEnabled(enabled)


class TransformPanel(QFrame):
    """Kontrol preset, pitch, brightness, EQ, dan tombol proses."""

    process_requested = Signal(int)
    pitch_changed = Signal(int)
    parameters_changed = Signal()
    engine_changed = Signal()
    noise_reduction_changed = Signal()
    reset_performed = Signal()

    def __init__(self, player: AudioPlayer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self._busy = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        title = QLabel("Transformasi")
        title.setObjectName("SectionTitle")

        self.preset_bar = PresetBar()

        self.engine_combo = QComboBox()
        self.engine_combo.setAccessibleName("Metode transformasi")
        # ID Seed-VC V2 berisi nama karakter. Awalan hybrid_ memilih
        # jalur tambahan de-esser untuk karakter yang sama.
        self.engine_combo.addItem("DSP · preset dan kontrol manual", None)
        self.engine_combo.addItem("Seed-VC V2 · Furina", "furina")
        self.engine_combo.addItem("Seed-VC V2 · Lumine", "lumine")
        self.engine_combo.addItem("Hybrid · Furina", "hybrid_furina")
        self.engine_combo.addItem("Hybrid · Lumine", "hybrid_lumine")

        self.vocal_only_check = QCheckBox("Ubah vokal saja")
        self.vocal_only_check.setToolTip("Pisahkan vokal dan gabungkan hasilnya kembali dengan audio latar.")
        self.dialogue_only_check = QCheckBox("Fokus dialog")
        self.dialogue_only_check.setEnabled(False)
        self.dialogue_only_check.setToolTip("Saring efek suara yang masih ikut jalur vokal.")
        self.background_combo = QComboBox()
        self.background_combo.setAccessibleName("Volume latar")
        self.background_combo.addItem("Latar normal", 1.0)
        self.background_combo.addItem("Latar diperkecil", 0.25)
        self.background_combo.addItem("Tanpa latar", 0.0)
        self.background_combo.setEnabled(False)
        self.noise_reduction_combo = QComboBox()
        self.noise_reduction_combo.setAccessibleName("Noise Reduction")
        self.noise_reduction_combo.setToolTip("Redam noise latar sebelum audio diproses.")
        self.noise_reduction_combo.addItem("Noise Reduction · Mati", 0.0)
        self.noise_reduction_combo.addItem("Noise Reduction · Ringan", 0.25)
        self.noise_reduction_combo.addItem("Noise Reduction · Sedang", 0.5)
        self.noise_reduction_combo.addItem("Noise Reduction · Kuat", 0.8)

        slider_row = QHBoxLayout()
        slider_row.setSpacing(10)
        pitch_label = QLabel("Pitch")
        pitch_label.setObjectName("FieldLabel")
        pitch_label.setFixedWidth(64)

        self.slider = WheelGuardSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(-12, 12)
        self.slider.setValue(0)
        self.slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.slider.setTickInterval(3)

        self.value_label = QLabel("0 st")
        self.value_label.setObjectName("MetaValue")
        self.value_label.setFixedWidth(52)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        slider_row.addWidget(pitch_label)
        slider_row.addWidget(self.slider, 1)
        slider_row.addWidget(self.value_label)

        bright_row = QHBoxLayout()
        bright_row.setSpacing(10)
        bright_label = QLabel("Brightness")
        bright_label.setObjectName("FieldLabel")
        bright_label.setFixedWidth(64)

        self.brightness_slider = WheelGuardSlider(Qt.Orientation.Horizontal)
        self.brightness_slider.setRange(-12, 12)  # 0.5 dB per langkah
        self.brightness_slider.setValue(0)

        self.brightness_label = QLabel("0.0 dB")
        self.brightness_label.setObjectName("MetaValue")
        self.brightness_label.setFixedWidth(52)
        self.brightness_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        bright_row.addWidget(bright_label)
        bright_row.addWidget(self.brightness_slider, 1)
        bright_row.addWidget(self.brightness_label)

        self.eq = EqPanel()
        self.character = CharacterPanel()

        button_row = QHBoxLayout()
        button_row.setSpacing(8)
        self.reset_button = QPushButton("Reset")
        self.process_button = QPushButton("Proses")
        self.process_button.setObjectName("PrimaryButton")
        button_row.addWidget(self.reset_button)
        button_row.addStretch(1)
        button_row.addWidget(self.process_button)

        self.player_bar = PlayerBar(player)
        self.player_bar.set_enabled(False)

        self.output_bar = OutputBar()

        self.status_label = QLabel("Belum diproses")
        self.status_label.setObjectName("Hint")

        layout.addWidget(title)
        layout.addWidget(self.engine_combo)
        layout.addWidget(self.noise_reduction_combo)
        layout.addWidget(self.vocal_only_check)
        layout.addWidget(self.dialogue_only_check)
        layout.addWidget(self.background_combo)
        self.dsp_controls = QWidget()
        dsp_layout = QVBoxLayout(self.dsp_controls)
        dsp_layout.setContentsMargins(0, 0, 0, 0)
        dsp_layout.setSpacing(12)
        dsp_layout.addWidget(self.preset_bar)
        dsp_layout.addLayout(slider_row)
        dsp_layout.addLayout(bright_row)
        dsp_layout.addWidget(self.eq)
        dsp_layout.addWidget(self.character)
        layout.addWidget(self.dsp_controls)
        layout.addLayout(button_row)
        layout.addWidget(self.player_bar)
        layout.addWidget(self.output_bar)
        layout.addWidget(self.status_label)

        self.slider.valueChanged.connect(self._on_value_changed)
        self.brightness_slider.valueChanged.connect(self._on_brightness_changed)
        self.eq.changed.connect(self.parameters_changed)
        self.character.changed.connect(self.parameters_changed)
        self.character.auto_f0_changed.connect(self._on_auto_f0_changed)
        self.reset_button.clicked.connect(self.reset)
        self.process_button.clicked.connect(lambda: self.process_requested.emit(self.pitch))
        self.engine_combo.currentIndexChanged.connect(self._on_engine_changed)
        self.vocal_only_check.toggled.connect(self.dialogue_only_check.setEnabled)
        self.vocal_only_check.toggled.connect(self.background_combo.setEnabled)
        self.background_combo.currentIndexChanged.connect(lambda _index: self.parameters_changed.emit())
        self.dialogue_only_check.toggled.connect(lambda _checked: self.parameters_changed.emit())
        self.vocal_only_check.toggled.connect(lambda _checked: self.parameters_changed.emit())
        self.noise_reduction_combo.currentIndexChanged.connect(
            lambda _index: self.noise_reduction_changed.emit()
        )

    def _on_engine_changed(self, _index: int) -> None:
        dsp_mode = self.engine_combo.currentData() is None
        self.dsp_controls.setVisible(dsp_mode)
        self.reset_button.setVisible(dsp_mode)
        self.engine_changed.emit()

    @property
    def pitch(self) -> int:
        return int(self.slider.value())

    @property
    def brightness_db(self) -> float:
        return float(self.brightness_slider.value()) / 2.0

    @property
    def eq_gains(self) -> tuple[float, ...]:
        return self.eq.gains

    @property
    def hpf_enabled(self) -> bool:
        return self.eq.hpf_enabled

    def _on_value_changed(self, value: int) -> None:
        self.value_label.setText(f"{value:+d} st" if value else "0 st")
        self.pitch_changed.emit(int(value))
        self.parameters_changed.emit()

    def _on_brightness_changed(self, value: int) -> None:
        self.brightness_label.setText(f"{value / 2.0:+.1f} dB" if value else "0.0 dB")
        self.parameters_changed.emit()

    def set_pitch(self, value: int) -> None:
        self.slider.setValue(int(value))

    def reset(self) -> None:
        self.noise_reduction_combo.setCurrentIndex(0)
        self.vocal_only_check.setChecked(False)
        self.dialogue_only_check.setChecked(False)
        self.background_combo.setCurrentIndex(0)
        self.slider.setValue(0)
        self.brightness_slider.setValue(0)
        self.eq.reset()
        self.character.reset()
        self.reset_performed.emit()

    def current_parameters(self) -> dict:
        return {
            "pitch_semitone": self.pitch,
            "brightness_db": self.brightness_db,
            "eq_gains_db": self.eq_gains,
            "hpf_enabled": self.hpf_enabled,
            "formant_ratio": self.character.formant_ratio,
            "timbre_tilt_db_per_oct": self.character.timbre_tilt_db_per_oct,
            "compression_amount": self.character.compression_amount,
            "target_f0_hz": self.character.target_f0_hz,
            "adaptive_profile": self.character.adaptive_profile,
            "adaptive_strength": self.character.adaptive_strength,
        }

    def apply_preset(self, preset) -> None:
        widgets = [self.slider, self.brightness_slider, self.eq.hpf_check, *self.eq.sliders]
        for widget in widgets:
            widget.blockSignals(True)
        try:
            self.slider.setValue(int(preset.pitch_semitone))
            self.value_label.setText(f"{preset.pitch_semitone:+d} st" if preset.pitch_semitone else "0 st")

            brightness_step = int(round(float(preset.brightness_db) * 2))
            self.brightness_slider.setValue(brightness_step)
            self.brightness_label.setText(
                f"{preset.brightness_db:+.1f} dB" if brightness_step else "0.0 dB"
            )

            for slider, label, gain in zip(self.eq.sliders, self.eq.value_labels, preset.eq_gains_db):
                value = int(round(gain))
                slider.setValue(value)
                label.setText(f"{value:+.1f} dB" if value else "0.0 dB")

            self.eq.hpf_check.setChecked(bool(preset.hpf_enabled))
        finally:
            for widget in widgets:
                widget.blockSignals(False)

        self.character.apply_values(
            preset.formant_ratio,
            preset.timbre_tilt_db_per_oct,
            preset.compression_amount,
            preset.target_f0_hz,
            preset.adaptive_profile,
            preset.adaptive_strength,
        )
        self._on_auto_f0_changed(self.character.auto_f0_enabled)
        self.parameters_changed.emit()

    def _on_auto_f0_changed(self, enabled: bool) -> None:
        self.slider.setEnabled(not enabled and not self._busy)

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.engine_combo.setEnabled(not busy)
        self.noise_reduction_combo.setEnabled(not busy)
        self.vocal_only_check.setEnabled(not busy)
        self.dialogue_only_check.setEnabled(not busy and self.vocal_only_check.isChecked())
        self.background_combo.setEnabled(not busy and self.vocal_only_check.isChecked())
        self.process_button.setEnabled(not busy)
        self.process_button.setText("Memproses..." if busy else "Proses")
        self.slider.setEnabled(not busy and not self.character.auto_f0_enabled)
        self.brightness_slider.setEnabled(not busy)
        self.eq.set_enabled(not busy)
        self.character.set_enabled(not busy)
        self.preset_bar.setEnabled(not busy)
        self.reset_button.setEnabled(not busy)

    def set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def set_result_enabled(self, enabled: bool) -> None:
        self.player_bar.set_enabled(enabled)
