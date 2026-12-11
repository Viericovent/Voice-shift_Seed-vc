"""Uji peluncur tunggal `main.py`."""

from __future__ import annotations

import main


def test_venv_python_exists() -> None:
    assert main.VENV_PYTHON.exists()


def test_running_inside_project_venv() -> None:
    assert main._in_project_venv() is True
