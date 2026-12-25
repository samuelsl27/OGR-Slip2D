# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""Define Materials stores the strength it shows (v0.1.619, D567).

**The invariant**: what the strength editor shows when the dialog is accepted
is what the material ends up with, whichever combos were moved on the way.
The editor keeps an untouched strength as it was (D217), and three ways of
moving a combo made it take a change for "untouched":

1. the strength type changed and put back: the defaults of the type were
   shown (c = 10, φ = 30) and the material's own numbers stored (5 and 11);
2. the kind of a Snowden strength function, the same;
3. the type of a Discrete Function, or the input of a Generalized Anisotropic
   one: the new form was shown, with every cell written before it, and the old
   one stored.
"""
from __future__ import annotations

import copy
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication                      # noqa: E402

_app = QApplication.instance() or QApplication([])


def _dialog(strength):
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_gui.dialogs.material_properties_dialog import (
        MaterialPropertiesDialog)
    return MaterialPropertiesDialog([
        Material(name="A", strength=strength),
        Material(name="B", strength=MohrCoulomb())])


def _close(d):
    d.close()
    d.deleteLater()


def _not_the_default(cls):
    """A strength of ``cls`` with no number equal to its default."""
    st = cls()
    for k in cls.PARAMETERS:
        st.params[k] = st.params[k] * 1.1 + 1.0 / 7.0
    for field in ("rows", "points"):
        table = getattr(st, field, None)
        if isinstance(table, list) and table:
            setattr(st, field, [tuple(r[:-1]) + (r[-1] + 1.0 / 7.0,)
                                for r in table])
    if hasattr(st, "cutoff_enabled"):
        st.cutoff_enabled = True
    return st


def _there_and_back(d):
    own = d.cbo_strength.currentIndex()
    other = "undrained" if d.cbo_strength.currentData() != "undrained" \
        else "mohr_coulomb"
    d.cbo_strength.setCurrentIndex(d.cbo_strength.findData(other))
    d.cbo_strength.setCurrentIndex(own)


class TestTheTypeChangedAndPutBack:

    def test_every_type_shows_what_it_stores(self):
        from ogr_core.materials import REGISTRY
        ids = list(REGISTRY.ids())
        assert len(ids) > 20
        for mid in ids:
            st = _not_the_default(REGISTRY.get(mid))
            before = copy.deepcopy(st.to_dict())
            d = _dialog(st)
            try:
                shown = d.param_panel.get_params()
                said = d.lbl_strength_problem.text()
                _there_and_back(d)
                assert d.param_panel.get_params() == shown, mid
                assert d.lbl_strength_problem.text() == said, mid
                d._store(0)
                assert d.materials[0].strength.to_dict() == before, mid
            finally:
                _close(d)

    def test_the_numbers_on_screen(self):
        """The case as it was found, by the boxes and not by get_params."""
        from ogr_core.materials import MohrCoulomb
        d = _dialog(MohrCoulomb(cohesion=5.0, friction_angle=11.0))
        try:
            _there_and_back(d)
            ed = d.param_panel._editors
            assert (ed["cohesion"].value(),
                    ed["friction_angle"].value()) == (5.0, 11.0)
        finally:
            _close(d)

    def test_an_edit_after_coming_back_is_stored(self):
        from ogr_core.materials import MohrCoulomb
        d = _dialog(MohrCoulomb(cohesion=5.0, friction_angle=11.0))
        try:
            _there_and_back(d)
            d.param_panel._editors["cohesion"].setValue(7.5)
            d._store(0)
            assert d.materials[0].strength.params == {
                "cohesion": 7.5, "friction_angle": 11.0}
        finally:
            _close(d)

    def test_another_type_still_starts_from_its_defaults(self):
        from ogr_core.materials import REGISTRY, MohrCoulomb
        d = _dialog(MohrCoulomb(cohesion=5.0, friction_angle=11.0))
        try:
            d.cbo_strength.setCurrentIndex(
                d.cbo_strength.findData("undrained"))
            want = REGISTRY.get("undrained")().params
            assert d.param_panel.get_params() == want
            d._store(0)
            assert d.materials[0].strength.MODEL_ID == "undrained"
            assert d.materials[0].strength.params == want
        finally:
            _close(d)


class TestTheKindOfAStrengthFunction:

    GIVEN = ({"model_id": "c_phi_function",
              "rows": [(0.0, 3.0, 12.0), (100.0, 4.0, 13.0)]},
             {"model_id": "shear_normal_function",
              "points": [(0.0, 1.0), (50.0, 21.0)]})

    def test_changed_and_put_back(self):
        from ogr_gui.dialogs.material_properties_dialog import (
            StrengthFunctionDialog)
        for given in self.GIVEN:
            key = "rows" if "rows" in given else "points"
            d = StrengthFunctionDialog(given)
            try:
                own = d.cbo_kind.currentIndex()
                d.cbo_kind.setCurrentIndex(1 - own)
                d.cbo_kind.setCurrentIndex(own)
                assert d.panel.get_params()[key] == given[key]
                assert d._accept_if_valid()
                assert d.result_function() == given
            finally:
                _close(d)


class TestTheCombosInsideTheEditor:

    def test_the_type_of_a_discrete_function(self):
        from ogr_core.materials.builtin_models import DiscreteFunction
        d = _dialog(DiscreteFunction())
        try:
            p = d.param_panel
            p._discrete["type"].setCurrentIndex(
                p._discrete["type"].findData("drained"))
            shown = p.get_params()
            d._store(0)
            st = d.materials[0].strength
            assert st.function_type == "drained" == shown["function_type"]
            assert [tuple(r) for r in st.points] == \
                [tuple(r) for r in shown["points"]]
        finally:
            _close(d)

    def test_what_was_edited_before_the_type_is_not_lost(self):
        from ogr_core.materials.builtin_models import DiscreteFunction
        d = _dialog(DiscreteFunction())
        try:
            p = d.param_panel
            p._table.item(0, 2).setText("123.5")
            p._discrete["method"].setCurrentIndex(
                p._discrete["method"].findData("tin"))
            for kind in ("drained", "undrained"):
                p._discrete["type"].setCurrentIndex(
                    p._discrete["type"].findData(kind))
            d.list.setCurrentRow(1)         # leaving the material stores it
            st = d.materials[0].strength
            assert st.method == "tin"
            assert st.points[0][2] == 123.5
        finally:
            _close(d)

    def test_the_input_and_the_definition_of_a_generalized(self):
        from ogr_core.materials.builtin_models import GeneralizedAnisotropic
        d = _dialog(GeneralizedAnisotropic())
        try:
            p = d.param_panel
            p._ga["input"].setCurrentIndex(
                p._ga["input"].findData("angle_or_surface"))
            p._ga["definition"].setCurrentIndex(
                p._ga["definition"].findData("surface"))
            d._store(0)
            st = d.materials[0].strength
            assert (st.input_type, st.definition) == (
                "angle_or_surface", "surface")
        finally:
            _close(d)

    def test_looking_still_changes_nothing(self):
        """D217: shown and left, the object itself is kept."""
        from ogr_core.materials.builtin_models import (
            DiscreteFunction, GeneralizedAnisotropic)
        for cls in (DiscreteFunction, GeneralizedAnisotropic):
            st = cls()
            d = _dialog(st)
            try:
                kept = d.materials[0].strength
                d.list.setCurrentRow(1)
                d.list.setCurrentRow(0)
                d._store(0)
                assert d.materials[0].strength is kept
            finally:
                _close(d)
