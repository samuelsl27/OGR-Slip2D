# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D470 (v0.1.544) — accepting a dialog without touching anything does not
change a stored value.

The invariant
-------------
D462 (0.1.522) made the eleven combos of Project Settings keep a value they
do not list (``ogr_gui.combo_values.select_stored_value``: an entry of its
own, «Unknown value: <value>», selected). The same defect lived on in other
dialogs, with ``max(0, findData(value))`` or with ``if i >= 0``: the value
showed as the FIRST option, and OK wrote that option back although nobody
touched the combo. Measured with 0.1.541 (bank, ``_auditoria/P8_D470``):

* the Discrete Function's interpolation method became Inverse Distance,
  and OK accepted it as a change: a strength the engine refuses became one
  that computes;
* «Angle or Surface» kept its three values only while nothing else in the
  panel was touched: ticking «use the base where it is weaker» wrote
  ``mapping = 'ab'``, accepted;
* Back Analysis ran Bishop Simplified with a method nobody chose, which hid
  the run's own refusal of the stored one;
* the optimisation technique, the search method and the weak-layer handling
  were written back as ``monte_carlo``, ``grid`` and ``highest`` (the first
  two hid a refusal of the analysis too), and the water pressure grid's
  interpolation as ``tps``;
* a support type's text parameter (a Geosynthetic's anchorage, a pile's
  failure mode) as its first option, by file and by assignment (measured
  for 0.1.544).

Checked here, for each of those, with each dialog built as the window
builds it and never ``exec()``-ed: the combo shows the unknown value as
unknown, accepting without touching anything leaves it intact, and with each
value the combo lists nothing is added (the options a project of this
version sees are the same, in the same order). Plus the two cases the fix
had to get right: in «Angle or Surface», touching another control makes OK
refuse the unknown mapping instead of accepting ``'ab'``; and the unknown
search method survives switching the surface type there and back.

Each case fails on the code of 0.1.543. What the analysis does with the
value (refused, or read as something else) is the engine's and is not
tested here, except that the back analysis, now handed the stored method,
refuses it with its note.

Cost: one MainWindow for the file, shared; well under 1 s per case.
"""
from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

_UNKNOWN = "from_a_later_version"
_POINTS = [[0.0, 0.0, 20.0], [10.0, 0.0, 30.0], [0.0, 10.0, 25.0]]
_W = []


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _window(project):
    """The file's one MainWindow, with ``project`` attached."""
    _app()
    if not _W:
        from ogr_gui.main_window import MainWindow
        _W.append(MainWindow())
    w = _W[0]
    w._attach_project(project)
    w._back_analysis_last = None
    return w


def _release(w):
    w.project.is_dirty = False
    w._back_analysis_last = None


def _data(combo):
    return [combo.itemData(i) for i in range(combo.count())]


def _shows_unknown(combo):
    from ogr_gui.i18n import tr
    return (combo.currentData() == _UNKNOWN
            and combo.currentText() == tr("Unknown value: %s") % _UNKNOWN)


@contextmanager
def _swap(owner, name, value):
    raw = getattr(owner, name)
    setattr(owner, name, value)
    try:
        yield
    finally:
        setattr(owner, name, raw)


def _project(strength=None):
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    p = Project()
    p.materials = [Material(name="M", strength=strength or MohrCoulomb(
        cohesion=5.0, friction_angle=30.0))]
    return p


def _discrete(method):
    from ogr_core.materials.registry import REGISTRY
    return REGISTRY.get("discrete_function")(
        function_type="undrained", method=method, points=_POINTS)


def _angle_or_surface(**kw):
    from ogr_core.materials import MohrCoulomb
    from ogr_core.materials.registry import REGISTRY
    mc = MohrCoulomb(cohesion=5.0, friction_angle=30.0).to_dict()
    return REGISTRY.get("generalized_anisotropic")(
        input_type="angle_or_surface", base={"model": mc},
        joints=[{"angle": 0.0, "A": 10.0, "B": 20.0, "model": mc}], **kw)


#: «Angle or Surface»: (strength attribute, panel key, the values listed)
_GA = (("definition", "definition", ["angle", "surface"]),
       ("mapping", "mapping", ["ab", "cosine", "linear"]),
       ("joint_selection", "selection", ["worst_case", "closest"]))

_DISCRETE_METHODS = ["inverse_distance", "tin", "thin_plate_spline",
                     "linear_by_elevation"]


class TestOtherDialogsKeepUnknownValues:
    # -- Define Materials ---------------------------------------------
    def test_discrete_function_method(self):
        w = _window(_project(_discrete(_UNKNOWN)))
        try:
            dlg = w._materials_dialog()
            combo = dlg.param_panel._discrete["method"]
            assert _shows_unknown(combo), (combo.currentText(),
                                           combo.currentData())
            assert _data(combo) == _DISCRETE_METHODS + [_UNKNOWN]
            dlg._ok()
            assert dlg.result() == 1
            got = dlg.result_materials()[0].strength.method
            assert got == _UNKNOWN, got
            dlg.reject()
            for known in _DISCRETE_METHODS:
                w._attach_project(_project(_discrete(known)))
                dlg = w._materials_dialog()
                combo = dlg.param_panel._discrete["method"]
                assert _data(combo) == _DISCRETE_METHODS, known
                assert combo.currentData() == known
                dlg.reject()
        finally:
            _release(w)

    def test_angle_or_surface_three_combos(self):
        try:
            for attr, key, listed in _GA:
                w = _window(_project(_angle_or_surface(**{attr: _UNKNOWN})))
                dlg = w._materials_dialog()
                combo = dlg.param_panel._ga[key]
                assert _shows_unknown(combo), (attr, combo.currentText())
                assert _data(combo) == listed + [_UNKNOWN], attr
                dlg._ok()
                assert dlg.result() == 1, attr
                got = getattr(dlg.result_materials()[0].strength, attr)
                assert got == _UNKNOWN, (attr, got)
                dlg.reject()
                for known in listed:
                    if known == "surface":
                        continue   # needs a surface in the model to follow
                    w._attach_project(_project(_angle_or_surface(
                        **{attr: known})))
                    dlg = w._materials_dialog()
                    combo = dlg.param_panel._ga[key]
                    assert _data(combo) == listed, (attr, known)
                    assert combo.currentData() == known, (attr, known)
                    dlg.reject()
        finally:
            _release(w)

    def test_touching_another_control_does_not_accept_ab(self):
        w = _window(_project(_angle_or_surface(mapping=_UNKNOWN)))
        try:
            dlg = w._materials_dialog()
            weaker = dlg.param_panel._ga["weaker"]
            weaker.setChecked(not weaker.isChecked())
            dlg._ok()
            # OK judges the unknown mapping, which the strength refuses with
            # its reason: the user chooses. It used to accept 'ab'.
            assert dlg.result() != 1
            assert "mapping" in dlg.lbl_strength_problem.text().lower(), \
                dlg.lbl_strength_problem.text()
            assert dlg.param_panel.get_params()["mapping"] == _UNKNOWN
            dlg.reject()
        finally:
            _release(w)

    # -- Back Analysis of Support Force ---------------------------------
    def test_back_analysis_runs_the_stored_method(self):
        from PySide6.QtWidgets import QComboBox, QDialog
        import ogr_slip2d.analysis_runner as runner
        from ogr_slip2d.back_analysis import SUPPORTED_METHODS
        p = _project()
        p.settings.back_analysis.method_id = _UNKNOWN
        w = _window(p)
        calls, said, shown = [], [], []
        real = runner.run_configured_back_analysis

        def run(project, **kw):
            calls.append(kw)
            return real(project, **kw)

        def press_ok(self):
            combo = self.findChild(QComboBox)
            shown.append((_shows_unknown(combo), _data(combo)))
            return QDialog.DialogCode.Accepted
        try:
            # through the menu's path, which 0.1.543 has too
            with _swap(runner, "run_configured_back_analysis", run), \
                    _swap(QDialog, "exec", press_ok), \
                    _swap(w, "_info", lambda *a: said.append(a[-1])):
                w._back_analysis()
            assert shown == [(True, list(SUPPORTED_METHODS) + [_UNKNOWN])], \
                shown
            # the stored method reaches the run, which refuses it with its
            # note; it used to run Bishop Simplified
            assert calls and calls[0]["method_id"] == _UNKNOWN, calls
            assert said and _UNKNOWN in said[0], said
            # D292: the dialog writes nothing to the project
            assert p.settings.back_analysis.method_id == _UNKNOWN
            # the dialog the menu opens, reached without exec
            w._back_analysis_last = None
            dlg = w._back_analysis_dialog()
            assert _shows_unknown(dlg.cbo_method)
            dlg.reject()
            for known in SUPPORTED_METHODS:
                w._back_analysis_last = None
                p.settings.back_analysis.method_id = known
                dlg = w._back_analysis_dialog()
                assert _data(dlg.cbo_method) == list(SUPPORTED_METHODS)
                assert dlg.cbo_method.currentData() == known
                dlg.reject()
        finally:
            _release(w)

    # -- Search and optimisation ----------------------------------------
    def test_optimize_technique(self):
        from ogr_core.project import Project
        from ogr_gui.dialogs.optimize_settings_dialog import (
            OptimizeSettingsDialog)
        from ogr_gui.labels import OPTIMIZE_TECHNIQUE
        _app()
        listed = list(OPTIMIZE_TECHNIQUE)
        p = Project()
        p.settings.search.optimize_technique = _UNKNOWN
        dlg = OptimizeSettingsDialog(p)
        assert _shows_unknown(dlg.cb_technique)
        assert _data(dlg.cb_technique) == listed + [_UNKNOWN]
        dlg.apply()
        assert p.settings.search.optimize_technique == _UNKNOWN
        for known in listed:
            p = Project()
            p.settings.search.optimize_technique = known
            dlg = OptimizeSettingsDialog(p)
            assert _data(dlg.cb_technique) == listed, known
            dlg.apply()
            assert p.settings.search.optimize_technique == known

    def test_weak_layer_handling(self):
        from ogr_core.project import Project
        from ogr_gui.dialogs.grid_dialogs import SurfaceOptionsDialog
        _app()
        listed = ["highest", "auto_cases"]
        p = Project()
        p.settings.search.weak_layer_handling = _UNKNOWN
        dlg = SurfaceOptionsDialog(p)
        assert _shows_unknown(dlg.cb_weak)
        assert _data(dlg.cb_weak) == listed + [_UNKNOWN]
        dlg.apply()
        assert p.settings.search.weak_layer_handling == _UNKNOWN
        for known in listed:
            p = Project()
            p.settings.search.weak_layer_handling = known
            dlg = SurfaceOptionsDialog(p)
            assert _data(dlg.cb_weak) == listed, known
            dlg.apply()
            assert p.settings.search.weak_layer_handling == known

    def test_search_method(self):
        from ogr_core.project import Project
        from ogr_core.project.settings import SearchMethod
        from ogr_gui.dialogs.grid_dialogs import SurfaceOptionsDialog
        _app()
        p = Project()
        p.settings.search.search_method = _UNKNOWN
        dlg = SurfaceOptionsDialog(p)
        assert _shows_unknown(dlg.cb_method), dlg.cb_method.currentText()
        circular = _data(dlg.cb_method)[:-1]
        # the value survives switching the surface type there and back
        dlg.rb_non_circular.setChecked(True)
        assert _shows_unknown(dlg.cb_method)
        dlg.rb_circular.setChecked(True)
        assert _shows_unknown(dlg.cb_method)
        assert _data(dlg.cb_method) == circular + [_UNKNOWN]
        dlg.apply()
        assert p.settings.search.search_method == _UNKNOWN
        # with each known method, the combo lists its family as before and
        # the method goes back as it came
        for m in circular:
            p = Project()
            p.settings.search.search_method = m.value
            dlg = SurfaceOptionsDialog(p)
            assert _data(dlg.cb_method) == circular, m
            assert dlg.cb_method.currentData() is m
            dlg.apply()
            assert p.settings.search.search_method == m.value
        assert all(isinstance(m, SearchMethod) for m in circular)

    # -- Water pressure grid --------------------------------------------
    def test_water_pressure_grid_interpolation(self):
        import shiboken6
        from ogr_core.hydraulic.water_pressure_grid import WaterPressureGrid
        from ogr_core.project import Project
        from ogr_gui.dialogs.water_pressure_grid_dialog import (
            WaterPressureGridDialog)
        _app()
        for value in (_UNKNOWN, "tps", "idw"):
            p = Project()
            g = WaterPressureGrid(points=[(0.0, 0.0, 1.0), (1.0, 0.0, 2.0),
                                          (0.0, 1.0, 3.0)])
            g.interpolation = value
            p.water_pressure_grid = g
            dlg = WaterPressureGridDialog(p)
            try:
                if value == _UNKNOWN:
                    assert _shows_unknown(dlg.cbo_interp)
                    assert _data(dlg.cbo_interp) == ["tps", "idw", _UNKNOWN]
                else:
                    assert _data(dlg.cbo_interp) == ["tps", "idw"]
                dlg._accept()
                assert p.water_pressure_grid.interpolation == value, value
            finally:
                # left alive, this dialog ends the process with 139 at exit
                # (measured with a known value too: not this fix's)
                shiboken6.delete(dlg)

    # -- Define Support Properties ----------------------------------------
    def test_support_text_parameters(self):
        from ogr_core.project import Project
        from ogr_core.support.support import (Geosynthetic, PileMicropile,
                                              PARAMETER_CHOICES)
        from ogr_gui.dialogs.define_support_dialog import DefineSupportDialog
        _app()
        for cls, field in ((Geosynthetic, "anchorage"),
                           (PileMicropile, "failure_mode")):
            listed = list(PARAMETER_CHOICES[field])
            for value in [_UNKNOWN] + listed:
                st = cls()
                st.id = "st1"
                setattr(st, field, value)
                p = Project()
                # through the reader, as a file brings it
                p.support_types = [st]
                p = Project.from_dict(p.to_dict())
                dlg = DefineSupportDialog(p, None)
                combo = dlg.param_panel._editors[field]
                if value == _UNKNOWN:
                    assert _shows_unknown(combo), (field, combo.currentText())
                    assert _data(combo) == listed + [_UNKNOWN], field
                else:
                    assert _data(combo) == listed, (field, value)
                dlg.accept()
                got = getattr(p.support_types[0], field)
                assert got == value, (field, value, got)
