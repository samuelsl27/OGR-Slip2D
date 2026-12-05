# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.543 (D473) — a minimum λ below the floor of the calibrated λ grid is
refused at every door, and never rewritten.

``LEMMethod.lambda_grid`` clips the calibrated shape ``_LAMBDA_SHAPE``
(−1.5 … 1.5) with the user's range AND with its own reach, and the lazy
extension sampled when the shape brackets nothing is positive only. So a
``min_lambda`` of −3 gave exactly what −1.5 gives: a setting that did
nothing (rule 7), and no door said so. Measured on 0.1.541 (the bank's
``_auditoria/P2_D473/``): the dialog took −10, the API and
``check_analysis_settings`` took −3 without a word, and a .ogr kept it.
A negative extension was measured and refused: the only roots below −1.5
it finds are GLE's spurious family of D143.

The owner's decision (2026-12-05, option (b) with refusal): the rule lives
in OGR-Core 0.2.21, ``ogr_core.project.rules.lambda_range_refusal``, with
the floor ``MIN_LAMBDA_FLOOR``, and the four doors ask it:

* the floor IS the low end of the engine's shape (one number, two places,
  held together here);
* ``check_analysis_settings`` refuses −3 with the core's message and passes
  −1.5 (the validation cases carry it exactly), −0.1 and 0;
* the API (``apply_changes``) refuses −3 and writes nothing;
* the dialog's minimum is the floor, and a file that already carries a
  lower value shows it as it is and keeps it (a clamp would rewrite a
  stored choice in silence: D182, D470);
* a .ogr with −3 opens with −3, and the analysis refuses it.
"""
from __future__ import annotations

from pathlib import Path

from ogr_core.project import Project
from ogr_core.project.demo import build_demo_project
from ogr_core.project.settings import MIN_LAMBDA_FLOOR

from ogr_slip2d.analysis_runner import check_analysis_settings
from ogr_slip2d.methods.base import LEMMethod
from ogr_slip2d.methods.gle import GLEMorgensternPrice
from ogr_slip2d.methods.spencer import Spencer

_ROOT = Path(__file__).resolve().parent.parent

#: The code's English starts like this (``rule.min_lambda_below_floor``)
_HEAD = "The minimum λ must be a finite number of at least"


def _with(min_lambda):
    p = build_demo_project()
    p.settings.advanced.min_lambda = min_lambda
    return p


def _refused(p):
    return [m for m in check_analysis_settings(p) if str(m).startswith(_HEAD)]


class TestOneFloor:

    def test_the_core_floor_is_the_low_end_of_the_shape(self):
        assert min(LEMMethod._LAMBDA_SHAPE) == MIN_LAMBDA_FLOOR == -1.5

    def test_at_the_floor_the_grid_starts_there(self):
        for cls in (Spencer, GLEMorgensternPrice):
            assert cls(min_lambda=MIN_LAMBDA_FLOOR).lambda_grid()[0] == -1.5
            assert cls().lambda_grid()[0] == -0.1          # D143, untouched


class TestTheAnalysis:

    def test_below_the_floor_is_refused_with_the_cores_message(self):
        for v in (-3.0, -1.5000001, float("nan"), float("-inf")):
            said = _refused(_with(v))
            assert len(said) == 1, (v, said)
        assert "-1.5" in _refused(_with(-3.0))[0]

    def test_the_floor_and_above_pass(self):
        for v in (-1.5, -0.1, 0.0, 1.0):
            assert not _refused(_with(v)), v

    def test_the_validation_cases_pass(self):
        """They carry −1.5 exactly, the floor itself."""
        cases = sorted((_ROOT / "validacion" / "casos").glob("*/modelo.ogr"))
        assert cases
        for f in cases:
            p = Project.load(f)
            assert p.settings.advanced.min_lambda >= -1.5, f
            assert not _refused(p), f


class TestTheApi:

    def test_below_the_floor_is_refused_and_nothing_written(self):
        from ogr_api.errors import InvalidArgument
        from ogr_api.settings_schema import apply_changes
        p = build_demo_project()
        try:
            apply_changes(p, {"advanced.min_lambda": -3.0})
        except InvalidArgument as e:
            assert _HEAD in str(e)
        else:
            raise AssertionError("advanced.min_lambda -3 was accepted")
        assert p.settings.advanced.min_lambda == -0.1

    def test_the_floor_is_accepted(self):
        from ogr_api.settings_schema import apply_changes
        p = build_demo_project()
        apply_changes(p, {"advanced.min_lambda": -1.5})
        assert p.settings.advanced.min_lambda == -1.5


class TestTheFile:

    def test_a_lower_value_is_kept_and_refused_at_the_analysis(self, tmp_path):
        p = _with(-3.0)
        f = tmp_path / "bajo.ogr"
        p.save(f)
        q = Project.load(f)
        assert q.settings.advanced.min_lambda == -3.0      # no migration
        assert _refused(q)


class TestTheDialog:

    def _page(self, min_lambda):
        from PySide6.QtWidgets import QApplication
        from ogr_gui.dialogs.project_settings_dialog import _AdvancedPage
        QApplication.instance() or QApplication([])
        return _AdvancedPage(_with(min_lambda).settings)

    def test_its_minimum_is_the_floor(self):
        page = self._page(-0.1)
        assert page.sp_lmin.minimum() == MIN_LAMBDA_FLOOR
        assert page.sp_lmin.toolTip()

    def test_a_stored_lower_value_is_shown_and_kept(self):
        page = self._page(-3.0)
        assert page.sp_lmin.value() == -3.0
        page.apply()
        assert page.s.min_lambda == -3.0
