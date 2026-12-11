"""Uji environment L1/G2. Tidak menguji fitur audio."""

from __future__ import annotations

import sys

import numpy as np
import pytest


def test_python_version() -> None:
    assert sys.version_info[:2] == (3, 11), f"Python {sys.version_info[:3]} bukan 3.11"


@pytest.mark.parametrize(
    "module_name",
    ["numpy", "scipy", "librosa", "soundfile", "sounddevice", "matplotlib", "PySide6"],
)
def test_dependency_importable(module_name: str) -> None:
    __import__(module_name)


def test_qt_widgets_and_multimedia_importable() -> None:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer  # noqa: F401
    from PySide6.QtWidgets import QApplication  # noqa: F401


def test_numpy_upper_bound() -> None:
    major, minor = (int(part) for part in np.__version__.split(".")[:2])
    assert (major, minor) < (2, 3), f"numpy {np.__version__} melampaui batas <2.3"


def test_app_module_importable() -> None:
    import app

    assert callable(app.main)
