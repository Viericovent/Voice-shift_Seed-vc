"""Uji tata letak: panel kiri dapat digulir dan tidak terpotong."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QScrollArea


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def window(qapp):
    from src.ui.GUI_MainWindow import MainWindow

    win = MainWindow()
    win.show()
    qapp.processEvents()
    yield win
    win.close()


def test_left_column_has_vertical_scroll(window, qapp) -> None:
    scroll = window.findChild(QScrollArea, "LeftScroll")
    assert scroll is not None
    assert scroll.widgetResizable() is True
    assert scroll.verticalScrollBarPolicy().name == "ScrollBarAsNeeded"
    assert scroll.horizontalScrollBarPolicy().name == "ScrollBarAlwaysOff"

    window.resize(1120, 640)
    qapp.processEvents()
    assert scroll.verticalScrollBar().maximum() > 0


def test_transform_panel_not_compressed(window, qapp) -> None:
    panel = window.transform_panel
    qapp.processEvents()
    assert panel.height() >= panel.minimumSizeHint().height()

    eq = panel.eq
    assert eq.height() >= eq.minimumSizeHint().height()


def test_scroll_reaches_bottom_of_transform_panel(window, qapp) -> None:
    scroll = window.findChild(QScrollArea, "LeftScroll")
    panel = window.transform_panel
    window.resize(1120, 640)
    qapp.processEvents()

    bar = scroll.verticalScrollBar()
    bar.setValue(bar.maximum())
    qapp.processEvents()

    bottom = panel.mapTo(scroll.viewport(), QPoint(0, panel.height())).y()
    assert bottom <= scroll.viewport().height() + 1


def _wheel(delta_y: int) -> QWheelEvent:
    return QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, delta_y),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )


def test_wheel_over_slider_does_not_change_value(window, qapp) -> None:
    slider = window.transform_panel.slider
    slider.clearFocus()
    before = slider.value()

    event = _wheel(-120)
    QApplication.sendEvent(slider, event)

    assert slider.value() == before
    assert event.isAccepted() is False


def test_wheel_over_panel_scrolls(window, qapp) -> None:
    scroll = window.findChild(QScrollArea, "LeftScroll")
    bar = scroll.verticalScrollBar()
    window.resize(1120, 640)
    qapp.processEvents()
    bar.setValue(0)

    QApplication.sendEvent(scroll.viewport(), _wheel(-120))
    qapp.processEvents()

    assert bar.value() > 0
