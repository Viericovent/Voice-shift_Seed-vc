"""Uji bar preset dan penyimpanan dari UI."""

from __future__ import annotations

import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from config.CONFIG_BuiltinPresets import builtin_presets
from src.core.CORE_PresetStore import PresetStore
from src.ui.CORE_Controllers import PresetController
from src.ui.GUI_TransformControls import TransformPanel


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture()
def setup(qapp, tmp_path):
    from src.output.GUI_AudioPlayer import AudioPlayer

    panel = TransformPanel(AudioPlayer())
    statuses: list[str] = []
    store = PresetStore(tmp_path / "user_presets.json")
    controller = PresetController(panel, store, builtin_presets(), None, statuses.append)
    yield panel, controller, store, statuses

    controller.deleteLater()
    panel.deleteLater()
    from PySide6.QtCore import QCoreApplication, QEvent

    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()


def test_preset_bar_lists_builtins(setup) -> None:
    panel, _controller, _store, _statuses = setup
    bar = panel.preset_bar
    assert bar.combo.count() == 3
    assert bar.combo.itemText(0) == bar.PLACEHOLDER
    assert bar.combo.itemText(1) == "Lumine"
    assert bar.current_preset() is None


def test_selecting_builtin_applies_parameters(setup) -> None:
    panel, _controller, _store, statuses = setup
    bar = panel.preset_bar
    index = next(i for i in range(bar.combo.count()) if bar.combo.itemText(i) == "Lumine")
    bar.combo.setCurrentIndex(index)

    assert panel.pitch == 0
    assert panel.brightness_db == 0.5
    assert panel.eq_gains == (0.0, -3.0, 0.0, 0.0, 2.0)
    assert panel.hpf_enabled is True
    assert bar.current_name() == "Lumine"
    assert any("Lumine" in message for message in statuses)


def test_manual_change_clears_preset_selection(setup) -> None:
    panel, _controller, _store, _statuses = setup
    bar = panel.preset_bar
    bar.select_name("Lumine")
    assert bar.current_name() == "Lumine"

    panel.slider.setValue(4)
    assert bar.current_preset() is None


def test_reset_clears_preset_selection(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Furina")
    panel.reset()
    assert panel.preset_bar.current_preset() is None
    assert panel.pitch == 0
    assert panel.eq_gains == (0.0, 0.0, 0.0, 0.0, 0.0)


def test_save_custom_preset(setup, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb

    panel, _controller, store, statuses = setup
    monkeypatch.setattr(cb.QInputDialog, "getText", lambda *a, **k: ("Suara Saya", True))

    panel.slider.setValue(5)
    panel.eq.sliders[3].setValue(4)
    panel.preset_bar.save_clicked.emit()

    data = json.loads(store.path.read_text(encoding="utf-8"))
    assert len(data) == 1
    assert data[0]["name"] == "Suara Saya"
    assert data[0]["params"]["pitch_semitone"] == 5
    assert data[0]["params"]["eq_gains_db"][3] == 4.0

    assert panel.preset_bar.current_name() == "Suara Saya"
    assert panel.preset_bar.delete_button.isEnabled() is True
    assert any("disimpan" in message for message in statuses)


def test_save_duplicate_overwrites(setup, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb
    from PySide6.QtWidgets import QMessageBox

    panel, _controller, store, _statuses = setup
    monkeypatch.setattr(cb.QInputDialog, "getText", lambda *a, **k: ("Sama", True))
    monkeypatch.setattr(
        cb.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )

    panel.slider.setValue(2)
    panel.preset_bar.save_clicked.emit()
    panel.slider.setValue(9)
    panel.preset_bar.save_clicked.emit()

    data = json.loads(store.path.read_text(encoding="utf-8"))
    assert len(data) == 1
    assert data[0]["params"]["pitch_semitone"] == 9


def test_delete_custom_preset(setup, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb
    from PySide6.QtWidgets import QMessageBox

    panel, _controller, store, _statuses = setup
    monkeypatch.setattr(cb.QInputDialog, "getText", lambda *a, **k: ("Hapus Aku", True))
    monkeypatch.setattr(
        cb.QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes
    )

    panel.preset_bar.save_clicked.emit()
    assert panel.preset_bar.current_name() == "Hapus Aku"

    panel.preset_bar.delete_clicked.emit()

    assert json.loads(store.path.read_text(encoding="utf-8")) == []
    names = [panel.preset_bar.combo.itemText(i) for i in range(panel.preset_bar.combo.count())]
    assert "Hapus Aku" not in names
    assert panel.preset_bar.current_preset() is None


def test_builtin_delete_disabled(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Furina")
    assert panel.preset_bar.delete_button.isEnabled() is False


def test_empty_name_is_rejected(setup, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb

    panel, _controller, store, statuses = setup
    monkeypatch.setattr(cb.QInputDialog, "getText", lambda *a, **k: ("   ", True))
    monkeypatch.setattr(cb.QMessageBox, "warning", lambda *a, **k: None)

    panel.preset_bar.save_clicked.emit()

    assert not store.path.exists()
    assert any("tidak boleh kosong" in message for message in statuses)


def test_cancel_save_does_nothing(setup, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb

    panel, _controller, store, _statuses = setup
    monkeypatch.setattr(cb.QInputDialog, "getText", lambda *a, **k: ("Batal", False))

    panel.preset_bar.save_clicked.emit()
    assert not store.path.exists()


def test_lumine_preset_applies_character_values(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Lumine")

    assert panel.character.formant_ratio == pytest.approx(1.10)
    assert panel.character.timbre_tilt_db_per_oct == pytest.approx(4.0)
    assert panel.character.compression_amount == pytest.approx(0.85)
    assert panel.character.target_f0_hz == pytest.approx(322.0)
    assert panel.character.auto_f0_enabled is True
    assert panel.slider.isEnabled() is False


def test_furina_preset_applies_character_values(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Furina")

    assert panel.character.formant_ratio == pytest.approx(1.12)
    assert panel.character.timbre_tilt_db_per_oct == pytest.approx(4.5)
    assert panel.character.compression_amount == pytest.approx(0.80)
    assert panel.character.target_f0_hz == pytest.approx(320.0)


def test_character_change_clears_preset_selection(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Lumine")
    assert panel.preset_bar.current_name() == "Lumine"

    panel.character.tilt_slider.setValue(panel.character.tilt_slider.value() + 2)
    assert panel.preset_bar.current_preset() is None


def test_auto_f0_toggle_disables_pitch_slider(setup) -> None:
    panel, _controller, _store, _statuses = setup
    assert panel.slider.isEnabled() is True

    panel.character.auto_f0_check.setChecked(True)
    assert panel.slider.isEnabled() is False

    panel.character.auto_f0_check.setChecked(False)
    assert panel.slider.isEnabled() is True


def test_current_parameters_include_character_fields(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.character.formant_check.setChecked(True)
    panel.character.formant_slider.setValue(115)
    panel.character.tilt_slider.setValue(7)
    panel.character.compression_slider.setValue(60)
    panel.character.auto_f0_check.setChecked(True)
    panel.character.f0_spin.setValue(310.0)

    params = panel.current_parameters()
    assert params["formant_ratio"] == pytest.approx(1.15)
    assert params["timbre_tilt_db_per_oct"] == pytest.approx(3.5)
    assert params["compression_amount"] == pytest.approx(0.60)
    assert params["target_f0_hz"] == pytest.approx(310.0)


def test_reset_clears_character_fields(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Furina")
    panel.reset()

    assert panel.character.formant_ratio is None
    assert panel.character.timbre_tilt_db_per_oct == 0.0
    assert panel.character.compression_amount == 0.0
    assert panel.character.target_f0_hz is None
    assert panel.slider.isEnabled() is True


def test_adaptive_defaults_off_without_preset(setup) -> None:
    panel, _controller, _store, _statuses = setup
    assert panel.character.adaptive_profile is None
    assert panel.character.adaptive_strength == 0.0
    assert panel.character.adaptive_slider.isEnabled() is False
    assert panel.character.adaptive_value_label.text() == "0%"


def test_lumine_preset_applies_adaptive_profile(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Lumine")
    assert panel.character.adaptive_profile == "lumine"
    assert panel.character.adaptive_strength == pytest.approx(1.0)
    assert panel.character.adaptive_slider.isEnabled() is True
    assert panel.character.adaptive_value_label.text() == "100%"


def test_furina_preset_applies_adaptive_profile(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Furina")
    assert panel.character.adaptive_profile == "furina"
    assert panel.character.adaptive_strength == pytest.approx(1.0)
    assert panel.character.adaptive_slider.isEnabled() is True


def test_reset_clears_adaptive_profile(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Furina")
    panel.reset()
    assert panel.character.adaptive_profile is None
    assert panel.character.adaptive_strength == 0.0
    assert panel.character.adaptive_slider.isEnabled() is False


def test_adaptive_change_keeps_profile_after_preset_clears(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Lumine")
    panel.character.adaptive_slider.setValue(50)
    assert panel.preset_bar.current_preset() is None
    assert panel.character.adaptive_profile == "lumine"
    assert panel.character.adaptive_strength == pytest.approx(0.5)
    assert panel.character.adaptive_value_label.text() == "50%"


def test_character_change_keeps_adaptive_profile(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Lumine")
    panel.character.tilt_slider.setValue(panel.character.tilt_slider.value() + 2)
    assert panel.preset_bar.current_preset() is None
    assert panel.character.adaptive_profile == "lumine"
    assert panel.character.adaptive_slider.isEnabled() is True


def test_current_parameters_include_adaptive_fields(setup) -> None:
    panel, _controller, _store, _statuses = setup
    panel.preset_bar.select_name("Furina")
    panel.character.adaptive_slider.setValue(75)
    params = panel.current_parameters()
    assert params["adaptive_profile"] == "furina"
    assert params["adaptive_strength"] == pytest.approx(0.75)


def test_save_custom_preset_with_adaptive_fields(setup, monkeypatch) -> None:
    import src.ui.CORE_Controllers as cb

    panel, _controller, store, _statuses = setup
    monkeypatch.setattr(cb.QInputDialog, "getText", lambda *a, **k: ("Adaptive Saya", True))
    panel.preset_bar.select_name("Lumine")
    panel.character.adaptive_slider.setValue(60)
    panel.preset_bar.save_clicked.emit()

    data = json.loads(store.path.read_text(encoding="utf-8"))
    assert data[0]["params"]["adaptive_profile"] == "lumine"
    assert data[0]["params"]["adaptive_strength"] == pytest.approx(0.60)
