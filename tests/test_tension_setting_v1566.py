# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.566 (D536): the floor of a base in tension is a PROJECT SETTING,
``settings.advanced.zero_strength_in_tension`` (OGR-Core 0.2.27), and every
limit-equilibrium method but Sarma's applies the one its project says.

From 0.1.560 to 0.1.565 the rule ``tau = max(0, c + sigma' tan phi)`` was a
module switch, ``ogr_slip2d.methods.base.ZERO_STRENGTH_IN_TENSION``: a
user could not turn it off, a saved model could not say which way it was
computed, and an A/B that flipped it in one process never reached the
spawned workers of a parallel search.

The invariants
--------------
1. ``build_method`` hands the project's value to every method but Sarma's,
   and the value travels with the method object (pickled into a worker).
2. Rule 7, against the reference: on the given circle of verification
   problem 51 (Zhu 2003; the model of ``test_tension_zero_strength_v1560``)
   Corps of Engineers #2 gives 1.42216 with the setting on, against the
   reference program's 1.42211, and 1.39766 with it off, the factor OGR gave
   before 0.1.560. The value comes from the project and survives the
   ``.ogr``: a file saved before OGR-Core 0.2.27, with no key, reads as on.
3. The back analysis reads the same setting: at a target just above a
   Bishop or Janbu result's own factor, the force it asks of the model the
   result was computed on is small, and the one it asks of the same model
   with the setting the other way is not (the identity of
   ``back_analysis.required_force_of_result``: zero at the result's own
   factor, with the data it was computed with).
4. ``ogr_api`` sets it by its dotted path, the run says when it is off
   (and only then, and not for Sarma alone), and the Methods page of
   Project Settings shows it, writes it to ``advanced`` and greys it out
   while no method that reads it is ticked.

Cost: four evaluations of a 100-slice circle and four of a 30-slice one,
one Qt page; about two seconds.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import test_tension_zero_strength_v1560 as zhu  # noqa: E402
import test_tension_zero_strength_v1561 as artesian  # noqa: E402

#: Corps #2 on problem 51's circle with 100 slices: on, measured with
#: 0.1.560-0.1.566 (the reference program gives 1.42211), and off, as OGR
#: gave it until 0.1.559.
_CORPS2_ON = 1.42216
_CORPS2_OFF = 1.39766


def _rel(a, b):
    return abs(a - b) / abs(b)


def _ids():
    from ogr_slip2d.methods import method_registry
    return sorted(m for m in method_registry() if m != "sarma")


class TestTheSettingReachesTheMethods:
    def test_every_method_but_sarma_takes_the_project_value(self):
        from ogr_slip2d.analysis_runner import build_method
        p = zhu._zhu()
        for on in (True, False):
            p.settings.advanced.zero_strength_in_tension = on
            for mid in _ids():
                m = build_method(p, mid)
                inner = getattr(m, "inner", m)
                assert inner.zero_strength_in_tension is on, (mid, on)

    def test_the_value_travels_with_the_method(self):
        """What a spawned worker of a parallel search receives."""
        from ogr_slip2d.analysis_runner import build_method
        p = zhu._zhu()
        p.settings.advanced.zero_strength_in_tension = False
        m = pickle.loads(pickle.dumps(build_method(p, "spencer")))
        assert getattr(m, "inner", m).zero_strength_in_tension is False

    def test_the_default_is_on(self):
        from ogr_slip2d.methods import method_registry
        for mid in _ids():
            assert method_registry()[mid]().zero_strength_in_tension is True


class TestItMovesTheNumber:
    def test_corps_2_on_and_off_on_problem_51(self):
        """Rule 7, with the reference program's 1.42211 for the side it
        takes by default."""
        on = zhu._evaluate("corps_engineers_2", on=True)
        off = zhu._evaluate("corps_engineers_2", on=False)
        assert _rel(on.fos, _CORPS2_ON) < 1e-5, on.fos
        assert _rel(on.fos, zhu._REF["corps_engineers_2"]) < 5e-4, on.fos
        assert _rel(off.fos, _CORPS2_OFF) < 1e-5, off.fos
        assert on.details["tension_floor"] is True
        assert off.details["tension_floor"] is False

    def test_the_value_comes_from_the_saved_file(self):
        from ogr_core.project import Project
        d = zhu._zhu().to_dict()
        d["settings"]["advanced"]["zero_strength_in_tension"] = False
        off = zhu._evaluate("corps_engineers_2", Project.from_dict(d),
                            on=False)
        assert _rel(off.fos, _CORPS2_OFF) < 1e-5, off.fos
        # A file saved before OGR-Core 0.2.27 carries no key: on.
        d["settings"]["advanced"].pop("zero_strength_in_tension")
        old = Project.from_dict(d)
        assert old.settings.advanced.zero_strength_in_tension is True

    def test_the_file_keeps_it_in_advanced(self):
        p = zhu._zhu()
        p.settings.advanced.zero_strength_in_tension = False
        d = p.to_dict()["settings"]
        assert d["advanced"]["zero_strength_in_tension"] is False
        assert "zero_strength_in_tension" not in d["methods"]


class TestTheBackAnalysisReadsIt:
    def test_the_force_is_the_method_s_own_only_with_the_same_setting(self):
        from ogr_slip2d.back_analysis import required_force_of_result
        for mid in ("bishop_simplified", "janbu_simplified"):
            r = artesian._run(mid, on=True)
            assert r.details["tension_zero_strength"], mid
            forces = {}
            for on in (True, False):
                p = artesian._slope(1.3)
                p.settings.advanced.zero_strength_in_tension = on
                ba = required_force_of_result(r, r.fos * 1.001, 5.0, p)
                forces[on] = ba.active_force
            # Measured: 1.10 against 12.77 kN/m (Bishop), 0.99 against
            # 15.60 (Janbu).
            assert forces[True] < 0.15 * forces[False], (mid, forces)


class TestTheDoorsToIt:
    def test_the_api_sets_it_by_its_path(self):
        from ogr_api.settings_schema import apply_changes
        from ogr_slip2d.analysis_runner import build_method
        p = zhu._zhu()
        apply_changes(p, {"advanced.zero_strength_in_tension": False})
        assert p.settings.advanced.zero_strength_in_tension is False
        assert build_method(
            p, "bishop_simplified").zero_strength_in_tension is False

    def test_the_run_says_when_it_is_off(self):
        from ogr_slip2d.analysis_runner import settings_warnings
        p = zhu._zhu()
        key = "Zero shear strength for a base in tension is off"
        on = settings_warnings(p, ["corps_engineers_2"])
        assert not any(key in str(n) for n in on)
        p.settings.advanced.zero_strength_in_tension = False
        off = settings_warnings(p, ["corps_engineers_2"])
        assert sum(key in str(n) for n in off) == 1
        sarma = settings_warnings(p, ["sarma"])
        assert not any(key in str(n) for n in sarma)

    def test_the_methods_page_shows_and_writes_it(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from ogr_core.project.settings import ProjectSettings
        from ogr_gui.dialogs.project_settings_dialog import _MethodsPage
        s = ProjectSettings()
        s.advanced.zero_strength_in_tension = False
        page = _MethodsPage(s)
        try:
            chk = page.chk_tension_floor
            assert chk.isChecked() is False
            chk.setChecked(True)
            page.apply()
            assert s.advanced.zero_strength_in_tension is True
            # Greyed out with only Sarma ticked: it would move nothing.
            for mid, cb in page.checkboxes.items():
                cb.setChecked(mid == "sarma" and cb.isEnabled())
            assert not chk.isEnabled()
            page.checkboxes["bishop_simplified"].setChecked(True)
            assert chk.isEnabled()
        finally:
            page.deleteLater()
