# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""What the review of 0.1.612-0.1.617 found (v0.1.618).

**The invariants**

1. A combo that rebuilds the strength editor it is in keeps the keyboard
   focus. It went to the list of materials, so the second press of an arrow
   key changed the material on screen.
2. A material in an old form shows its proposal, its notice and *Adopt This
   Form* whenever its own type is the one chosen, also after trying another:
   OK keeps the old form there, so the defaults of the type, with nothing
   said, were not what was stored.
3. The Spanish reason of the refusal names the way out that works.
4. A whole number past the end of its box, from a file, survives an OK with
   nothing touched, as 0.1.617 promised for every number of these dialogs.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt                                   # noqa: E402
from PySide6.QtTest import QTest                                # noqa: E402
from PySide6.QtWidgets import QApplication                      # noqa: E402

import test_adopt_old_strength_v1615 as OLD                     # noqa: E402


def _close(d):
    d.close()
    d.deleteLater()


class TestTheFocus:

    def _dialog(self, strength, others=2):
        from ogr_core.materials import Material, MohrCoulomb
        d = OLD._dialog(*(
            [Material(name="A", strength=MohrCoulomb()),
             Material(name="M", strength=strength)]
            + [Material(name="Z", strength=MohrCoulomb())]))
        d.show()
        d.activateWindow()
        d.list.setCurrentRow(1)
        QApplication.processEvents()        # the layout shows its editors
        return d

    def _two_keys(self, d, combo):
        """Two arrows typed where the focus is; the material stays."""
        combo().setFocus()
        assert d.focusWidget() is combo()
        for key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
            QTest.keyClick(d.focusWidget(), key)
            assert d.list.currentRow() == 1, "the key changed the material"
            assert d.focusWidget() is combo(), d.focusWidget()

    def test_a_discrete_function(self):
        from ogr_core.materials.builtin_models import DiscreteFunction
        d = self._dialog(DiscreteFunction())
        try:
            self._two_keys(d, lambda: d.param_panel._discrete["type"])
        finally:
            _close(d)

    def test_a_generalized_anisotropic(self):
        from ogr_core.materials.builtin_models import GeneralizedAnisotropic
        d = self._dialog(GeneralizedAnisotropic())
        try:
            self._two_keys(d, lambda: d.param_panel._ga["input"])
            # by now it is the input with joints, which has a second one
            ga = d.param_panel._ga
            if "definition" not in ga:
                ga["input"].setCurrentIndex(
                    ga["input"].findData("angle_or_surface"))
            QApplication.processEvents()
            d.param_panel._ga["definition"].setFocus()
            d.param_panel._ga["definition"].currentIndexChanged.emit(0)
            assert d.focusWidget() is d.param_panel._ga["definition"]
        finally:
            _close(d)

    def test_the_focus_is_not_taken_from_elsewhere(self):
        from ogr_core.materials.builtin_models import DiscreteFunction
        d = self._dialog(DiscreteFunction())
        try:
            d.ed_name.setFocus()
            c = d.param_panel._discrete["type"]
            c.setCurrentIndex(1 - c.currentIndex())
            assert d.focusWidget() is d.ed_name
        finally:
            _close(d)


class TestAnOldFormShownAgain:

    def test_the_type_changed_and_back(self):
        for data in (OLD.SNOWDEN, OLD.POINTS):
            m = OLD._material(data)
            d = OLD._dialog(m)
            try:
                own = d.cbo_strength.currentIndex()
                shown = d.param_panel.get_params()
                d.ed_name.setText("renamed")
                d.cbo_strength.setCurrentIndex(
                    d.cbo_strength.findData("undrained"))
                assert d.btn_adopt.isHidden()
                d.cbo_strength.setCurrentIndex(own)
                assert not d.btn_adopt.isHidden()
                assert d.param_panel.get_params() == shown
                assert d.lbl_strength_problem.text()
                assert d.ed_name.text() == "renamed", "the rest stays"
            finally:
                _close(d)

    def test_the_spanish_refusal_names_the_button(self):
        from ogr_core.project.rules import strength_model_refusal
        from ogr_gui.core_messages import note_text
        from ogr_gui.i18n import current_language, set_language, tr
        before = current_language()
        set_language("es")
        try:
            button = tr("Adopt This Form")
            for data in (OLD.SNOWDEN, OLD.POINTS):
                m = OLD._material(data)
                why = strength_model_refusal(m.strength, m.name)
                said = note_text(why.message)
                assert "«%s»" % button in said, said
        finally:
            set_language(before)


class TestWholeNumbersPastTheirBox:

    def test_the_neighbours_of_a_grid(self):
        from ogr_core.hydraulic import WaterPressureGrid
        from ogr_core.project import Project
        from ogr_gui.dialogs.water_pressure_grid_dialog import (
            WaterPressureGridDialog)
        OLD._dialog(OLD._material(OLD.SNOWDEN)).deleteLater()   # the app
        p = Project()
        p.water_pressure_grid = WaterPressureGrid(
            points=[(0.0, 0.0, 1.0)], idw_neighbours=100)
        p.is_dirty = False
        d = WaterPressureGridDialog(p)
        try:
            d._accept()
        finally:
            _close(d)
        assert p.water_pressure_grid.idw_neighbours == 100
        assert p.is_dirty is False

    def test_the_iterations_of_a_transient(self):
        from ogr_core.project import Project
        from ogr_gui.dialogs.transient_stages_dialog import (
            TransientStagesDialog)
        OLD._dialog(OLD._material(OLD.SNOWDEN)).deleteLater()
        gw = Project().settings.groundwater
        gw.transient_max_iterations = 5000
        gw.transient_time_steps = 200000
        d = TransientStagesDialog(gw)
        try:
            d._accept()
        finally:
            _close(d)
        assert gw.transient_max_iterations == 5000
        assert gw.transient_time_steps == 200000
