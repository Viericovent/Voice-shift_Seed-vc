"""Worker thread untuk pemrosesan DSP."""

from __future__ import annotations

import logging
from typing import Callable

from PySide6.QtCore import QThread, Signal

logger = logging.getLogger(__name__)


class DspWorker(QThread):
    result_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, task: Callable[[], object], parent=None) -> None:
        super().__init__(parent)
        self._task = task

    def run(self) -> None:  # noqa: D401 (API Qt)
        try:
            result = self._task()
        except Exception as exc:
            logger.exception("Worker DSP gagal: %s", exc)
            self.failed.emit(str(exc) or "Pemrosesan gagal.")
            return
        self.result_ready.emit(result)
