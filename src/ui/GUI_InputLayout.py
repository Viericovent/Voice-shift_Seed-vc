"""Penyusunan widget area input."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from src.output.GUI_AudioPlayer import AudioPlayer
from src.ui.GUI_TransformControls import DropZone, LevelMeter, PlayerBar

LEFT_COLUMN_WIDTH = 520
SCROLLBAR_ALLOWANCE = 18


@dataclass
class InputView:
    root: QWidget
    tabs: QTabWidget
    drop_zone: DropZone
    open_button: QPushButton
    file_meta: QLabel
    device_combo: QComboBox
    refresh_button: QPushButton
    record_button: QPushButton
    pause_button: QPushButton
    stop_button: QPushButton
    rec_time: QLabel
    level_meter: LevelMeter
    preview_button: QPushButton
    retake_button: QPushButton
    discard_button: QPushButton
    confirm_button: QPushButton
    source_meta: QLabel
    player_bar: PlayerBar


def _section_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("SectionTitle")
    return label


def _card() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("Card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(12)
    return frame, layout


def build_input_view(
    player: AudioPlayer,
    extra_left: QWidget | None = None,
    extra_right: QWidget | None = None,
) -> InputView:
    root = QWidget()
    root_layout = QHBoxLayout(root)
    root_layout.setContentsMargins(0, 0, 0, 0)
    root_layout.setSpacing(16)

    # ---------- Panel kiri: input ----------
    left_card, left_layout = _card()
    left_card.setFixedWidth(LEFT_COLUMN_WIDTH)
    left_layout.addWidget(_section_title("Input Audio"))

    tabs = QTabWidget()

    # Tab file
    file_tab = QWidget()
    file_layout = QVBoxLayout(file_tab)
    file_layout.setContentsMargins(0, 12, 0, 0)
    file_layout.setSpacing(10)

    drop_zone = DropZone()
    open_button = QPushButton("Buka File...")
    open_button.setObjectName("SecondaryButton")

    file_meta = QLabel("Belum ada file dipilih.")
    file_meta.setObjectName("MetaValue")
    file_meta.setWordWrap(True)

    file_layout.addWidget(drop_zone, 1)
    file_layout.addWidget(open_button)
    file_layout.addWidget(file_meta)

    # Tab rekam
    record_tab = QWidget()
    record_layout = QVBoxLayout(record_tab)
    record_layout.setContentsMargins(0, 12, 0, 0)
    record_layout.setSpacing(10)

    device_row = QHBoxLayout()
    device_row.setSpacing(8)
    device_label = QLabel("Device")
    device_label.setObjectName("FieldLabel")
    device_combo = QComboBox()
    device_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    device_combo.setMinimumContentsLength(18)
    refresh_button = QPushButton("Muat ulang")
    refresh_button.setObjectName("SmallButton")
    device_row.addWidget(device_label)
    device_row.addWidget(device_combo, 1)
    device_row.addWidget(refresh_button)

    rec_time = QLabel("00:00.0")
    rec_time.setObjectName("RecTime")
    rec_time.setAlignment(Qt.AlignmentFlag.AlignCenter)

    level_meter = LevelMeter()

    transport_row = QHBoxLayout()
    transport_row.setSpacing(8)
    record_button = QPushButton("Rekam")
    record_button.setObjectName("RecordButton")
    pause_button = QPushButton("Jeda")
    stop_button = QPushButton("Stop")
    pause_button.setEnabled(False)
    stop_button.setEnabled(False)
    transport_row.addWidget(record_button, 2)
    transport_row.addWidget(pause_button, 1)
    transport_row.addWidget(stop_button, 1)

    preview_row = QHBoxLayout()
    preview_row.setSpacing(8)
    preview_button = QPushButton("Putar Preview")
    retake_button = QPushButton("Ulangi")
    discard_button = QPushButton("Buang")
    confirm_button = QPushButton("Gunakan")
    confirm_button.setObjectName("PrimaryButton")
    for button in (preview_button, retake_button, discard_button, confirm_button):
        button.setEnabled(False)
        preview_row.addWidget(button)

    record_hint = QLabel(
        "Rekaman disimpan sementara di data/temp dan dihapus saat aplikasi ditutup."
    )
    record_hint.setObjectName("Hint")
    record_hint.setWordWrap(True)

    record_layout.addLayout(device_row)
    record_layout.addSpacing(4)
    record_layout.addWidget(rec_time)
    record_layout.addWidget(level_meter)
    record_layout.addLayout(transport_row)
    record_layout.addSpacing(8)
    record_layout.addLayout(preview_row)
    record_layout.addWidget(record_hint)
    record_layout.addStretch(1)

    tabs.addTab(file_tab, "File")
    tabs.addTab(record_tab, "Rekam")
    left_layout.addWidget(tabs, 1)

    # ---------- Panel kanan: sumber aktif ----------
    right_card, right_layout = _card()
    right_layout.addWidget(_section_title("Sumber Aktif"))

    source_meta = QLabel("Belum ada input aktif.")
    source_meta.setObjectName("MetaValue")
    source_meta.setWordWrap(True)
    source_meta.setAlignment(Qt.AlignmentFlag.AlignTop)

    player_bar = PlayerBar(player)
    player_bar.set_enabled(False)

    right_layout.addWidget(source_meta)
    right_layout.addSpacing(8)
    right_layout.addWidget(player_bar)
    right_layout.addStretch(1)

    left_column = QWidget()
    left_column.setFixedWidth(LEFT_COLUMN_WIDTH)
    left_column_layout = QVBoxLayout(left_column)
    left_column_layout.setContentsMargins(0, 0, 0, 0)
    left_column_layout.setSpacing(16)
    left_column_layout.addWidget(left_card, 1)
    if extra_left is not None:
        left_column_layout.addWidget(extra_left)

    left_scroll = QScrollArea()
    left_scroll.setObjectName("LeftScroll")
    left_scroll.setWidgetResizable(True)
    left_scroll.setFrameShape(QFrame.Shape.NoFrame)
    left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    left_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    left_scroll.setWidget(left_column)
    left_scroll.setMinimumWidth(LEFT_COLUMN_WIDTH + SCROLLBAR_ALLOWANCE)
    left_scroll.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

    right_column = QWidget()
    right_column_layout = QVBoxLayout(right_column)
    right_column_layout.setContentsMargins(0, 0, 0, 0)
    right_column_layout.setSpacing(16)
    right_column_layout.addWidget(right_card)
    if extra_right is not None:
        right_column_layout.addWidget(extra_right, 1)

    root_layout.addWidget(left_scroll)
    root_layout.addWidget(right_column, 1)

    return InputView(
        root=root,
        tabs=tabs,
        drop_zone=drop_zone,
        open_button=open_button,
        file_meta=file_meta,
        device_combo=device_combo,
        refresh_button=refresh_button,
        record_button=record_button,
        pause_button=pause_button,
        stop_button=stop_button,
        rec_time=rec_time,
        level_meter=level_meter,
        preview_button=preview_button,
        retake_button=retake_button,
        discard_button=discard_button,
        confirm_button=confirm_button,
        source_meta=source_meta,
        player_bar=player_bar,
    )
