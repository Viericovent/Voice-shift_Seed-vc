"""Window utama VoiceShift."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from config.CONFIG_Settings import (
    APP_NAME,
    APP_TAGLINE,
    USER_PRESETS_PATH,
    WINDOW_DEFAULT_HEIGHT,
    WINDOW_DEFAULT_WIDTH,
    WINDOW_MIN_HEIGHT,
    WINDOW_MIN_WIDTH,
)
from config.CONFIG_BuiltinPresets import builtin_presets
from src.core.CORE_PresetStore import PresetStore
from src.output.GUI_AudioPlayer import AudioPlayer
from src.ui.CORE_Controllers import InputController, PresetController, ProcessingController
from src.ui.GUI_TransformControls import TransformPanel
from src.ui.GUI_InputLayout import build_input_view
from src.ui.GUI_AudioAnalysis import VisualizationPanel


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.resize(self._initial_size())

        self.player = AudioPlayer(self)
        self.result_player = AudioPlayer(self)
        self.visualization = VisualizationPanel()
        self.transform_panel = TransformPanel(self.result_player)

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(18)

        # Header
        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.setSpacing(2)

        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        tagline = QLabel(APP_TAGLINE)
        tagline.setObjectName("AppTagline")

        title_block.addWidget(title)
        title_block.addWidget(tagline)

        self.status_label = QLabel("Status: Idle")
        self.status_label.setObjectName("AppStatus")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        header.addLayout(title_block)
        header.addStretch(1)
        header.addWidget(self.status_label)

        self.view = build_input_view(
            self.player, extra_left=self.transform_panel, extra_right=self.visualization
        )
        self.controller = InputController(self.view, self.player, self, self._show_status)
        self.controller.state_changed.connect(self._on_state_changed)
        self.controller.audio_changed.connect(self.visualization.show_audio)

        self.processing = ProcessingController(
            self.controller,
            self.transform_panel,
            self.result_player,
            self.visualization,
            self,
            self._show_status,
        )

        self.presets = PresetController(
            self.transform_panel,
            PresetStore(USER_PRESETS_PATH),
            builtin_presets(),
            self,
            self._show_status,
        )

        root.addLayout(header)
        root.addWidget(self.view.root, 1)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Siap. Pilih file atau rekam suara.", 6000)

    def _initial_size(self) -> QSize:
        """Ukuran awal yang muat di layar, tanpa melewati batas minimum."""
        width, height = WINDOW_DEFAULT_WIDTH, WINDOW_DEFAULT_HEIGHT
        screen = QApplication.primaryScreen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(width, available.width() - 40)
            height = min(height, available.height() - 60)
        return QSize(max(width, WINDOW_MIN_WIDTH), max(height, WINDOW_MIN_HEIGHT))

    def _show_status(self, message: str) -> None:
        self.statusBar().showMessage(message, 8000)

    def _on_state_changed(self, state: str) -> None:
        labels = {
            "idle": "Idle",
            "ready": "Input siap",
            "recording": "Merekam",
            "paused": "Rekaman dijeda",
            "preview": "Preview rekaman",
        }
        self.status_label.setText(f"Status: {labels.get(state, state)}")

    def closeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        self.processing.close()
        self.controller.close()
        super().closeEvent(event)
