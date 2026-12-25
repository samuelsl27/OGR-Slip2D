# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D525 (v0.1.615) — the new form proposed for an old strength can be adopted as
it is, and OK does not discard it in silence.

The invariant
-------------
A Snowden material saved before 0.1.229, or an anisotropic table saved as
points before 0.1.218, is refused by the analysis until it is reviewed. The
dialog shows the nearest new form, but OK with nothing edited kept the old one
(on purpose: looking at a material does not convert it, D217) and said
nothing, so a proposal that was right could only be stored by inventing a
change. What is protected:

* *Adopt This Form* stores what is shown, with whatever else was edited, and
  the analysis stops refusing the material;
* a form the analysis would refuse is not adopted, and the reason is shown;
* without it OK keeps the old material exactly, and the window names it;
* the button is there only for a material in an old form.

Cost: dialogs and one MainWindow, no analysis.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SNOWDEN = {"model_id": "snowden_anisotropic_linear",
           "params": {"c1": 5.0, "phi1": 15.0, "c2": 20.0, "phi2": 30.0,
                      "B": 10.0}}
#: As it was written then: strengths AT -90, 0 and 90 degrees.
POINTS = {"model_id": "anisotropic_strength_function", "params": {},
          "points": [[-90.0, 20.0, 30.0], [0.0, 5.0, 15.0],
                     [90.0, 20.0, 30.0]]}

_W: list = []


def _material(data, name="Old"):
    from ogr_core.materials import Material
    from ogr_core.materials.strength_model import StrengthModel
    import copy
    return Material(name=name, unit_weight=20.0,
                    strength=StrengthModel.from_dict(copy.deepcopy(data)))


def _dialog(*materials):
    from PySide6.QtWidgets import QApplication
    from ogr_gui.dialogs.material_properties_dialog import (
        MaterialPropertiesDialog)
    QApplication.instance() or QApplication([])
    return MaterialPropertiesDialog(list(materials))


def _refusal(m):
    from ogr_core.project.rules import strength_model_refusal
    why = strength_model_refusal(m.strength, m.name)
    return why and why.code


class TestAdopting:

    def test_snowden_as_it_is_proposed(self):
        m = _material(SNOWDEN)
        assert _refusal(m) == "snowden_legacy"
        dlg = _dialog(m)
        assert not dlg.btn_adopt.isHidden()
        dlg.ed_name.setText("Renamed")
        dlg.btn_adopt.click()
        assert dlg.btn_adopt.isHidden()
        assert dlg.lbl_strength_problem.isHidden()
        dlg._ok()
        got = dlg.result_materials()[0]
        assert got.name == "Renamed" and _refusal(got) is None
        assert got.strength.params == {
            "bedding_angle": 0.0, "A1": 0.0, "B1": 10.0,
            "A2": 0.0, "B2": 10.0}
        assert got.strength.bedding["rows"] == [[0.0, 5.0, 15.0]]
        assert got.strength.rock_mass["rows"] == [[0.0, 20.0, 30.0]]
        assert "c1" not in got.strength.to_dict()["params"]
        assert dlg.names_in_old_form() == []

    def test_a_table_of_points_is_refused_until_it_is_one_of_ranges(self):
        m = _material(POINTS)
        dlg = _dialog(m)
        dlg.btn_adopt.click()
        assert "-90" in dlg.lbl_strength_problem.text()
        assert not dlg.btn_adopt.isHidden()
        assert dlg.materials[0].strength.legacy_points is not None
        dlg.param_panel._table.removeRow(0)
        dlg.btn_adopt.click()
        dlg._ok()
        got = dlg.result_materials()[0]
        assert _refusal(got) is None
        assert [list(r) for r in got.strength.rows] == [
            [0.0, 5.0, 15.0], [90.0, 20.0, 30.0]]

    def test_a_table_that_is_right_as_it_stands(self):
        """The rows that were points at -30, 0 and 90 are ranges already."""
        dlg = _dialog(_material({**POINTS, "points": [
            [-30.0, 10.0, 35.0], [0.0, 1.0, 20.0], [90.0, 5.0, 10.0]]}))
        dlg.btn_adopt.click()
        assert _refusal(dlg.materials[0]) is None

    def test_it_is_offered_only_for_an_old_form(self):
        from ogr_core.materials import Material, MohrCoulomb
        dlg = _dialog(Material(name="New", unit_weight=20.0,
                               strength=MohrCoulomb()), _material(SNOWDEN))
        assert dlg.btn_adopt.isHidden()
        dlg.list.setCurrentRow(1)
        assert not dlg.btn_adopt.isHidden()
        dlg.cbo_strength.setCurrentIndex(
            dlg.cbo_strength.findData("mohr_coulomb"))
        assert dlg.btn_adopt.isHidden()


class TestAcceptingWithoutIt:

    def _accept(self, act):
        """*Define Materials* accepted after ``act(dialog)``."""
        from PySide6.QtWidgets import QApplication
        from ogr_core.project import Project
        from ogr_gui.main_window import MainWindow
        if not _W:
            QApplication.instance() or QApplication([])
            _W.append(MainWindow())
        w = _W[0]
        p = Project("D525")
        p.materials = [_material(SNOWDEN, "Bedded clay")]
        w._attach_project(p)
        w.command_stack.clear()
        w.statusBar().clearMessage()
        real = type(w)._materials_dialog

        def opened():
            dlg = real(w)

            def run():
                act(dlg)
                dlg._ok()
                return dlg.result()
            dlg.exec = run
            return dlg
        w._materials_dialog = opened
        try:
            w.act_define_materials()
        finally:
            del w._materials_dialog
        return w

    def test_the_old_one_is_kept_and_named(self):
        w = self._accept(lambda dlg: None)
        assert w.project.materials[0].strength.to_dict() == SNOWDEN
        said = w.statusBar().currentMessage()
        assert "old form" in said and "Bedded clay" in said, said
        assert not w.command_stack.can_undo

    def test_adopted_it_is_one_undo_step_and_nothing_is_said(self):
        w = self._accept(lambda dlg: dlg.btn_adopt.click())
        assert _refusal(w.project.materials[0]) is None
        assert "old form" not in w.statusBar().currentMessage()
        w.act_undo()
        assert w.project.materials[0].strength.to_dict() == SNOWDEN
