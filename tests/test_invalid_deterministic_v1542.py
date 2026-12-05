# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.542 (D477) — a statistical run never publishes, as the deterministic
factor of safety, the factor of a result the engine declares invalid.

``run_global_minimum``, ``run_sensitivity`` and ``run_overall_slope`` take a
deterministic result per method and copied its ``fos`` without asking
``LEMResult.is_valid`` (converged, a positive factor, no ``error_message``).
Measured on 0.1.541 (the bank's ``_auditoria/P1_D477/``): the example slope,
Bishop on the circle (25, 35) R 25 with 30 slices, the cohesion of the first
material as a normal variable (10 %), Monte Carlo with seed 7. The valid
result, the same with ``converged = False`` and the same with an
``error_message`` were published alike in the three runs: deterministic
factor 2.717554, every sample with a factor, and not one note.

The program's door (``run_configured_statistics``) hands these runs
``SearchResult.critical``, which is never invalid, so the window, the API and
the command line were safe. The callers that were not: the bank, a script,
``python_exec``.

The owner's decision (2026-12-05), ONE rule for the three runs,
``probabilistic._invalid_deterministic``:

* Global Minimum and the sensitivity sample ON the deterministic surface:
  the method is skipped, and its note names it with the engine's reason;
* Overall Slope searches anew in every sample and its probability of failure
  does not depend on that result: the method is published with
  ``deterministic_fos`` NaN and the same reason, as a warning.

The control is the valid result, which publishes what it always did. The
invariant is the engine's own verdict, not a stored number: an invalid
result is never shown as a factor of safety.
"""
from __future__ import annotations

import copy
import math

from ogr_core.project.demo import build_demo_project
from ogr_core.statistics import (Distribution, DistributionType,
                                 SamplingMethod, available_variables)

from ogr_slip2d import messages as msg
from ogr_slip2d.analysis_runner import build_evaluator, build_search
from ogr_slip2d.methods.base import REASON_NOT_CONVERGED
from ogr_slip2d.probabilistic import run_global_minimum, run_overall_slope
from ogr_slip2d.sensitivity import run_sensitivity
from ogr_slip2d.surface import SlipCircle

_MID = "bishop_simplified"

#: The codes as literals, so that against 0.1.541 (which has none of them)
#: the behaviour fails on its assertions and not on an import.
_SKIPPED = "stat.invalid_deterministic"
_SHOWN = "stat.invalid_deterministic_shown"
_NOT_CONVERGED = "stat.did_not_converge"

# Shared: the evaluation is the expensive part of building the three.
_P = build_demo_project()
_VALID = build_evaluator(_P, _MID, num_slices=30).evaluate_circle(
    _P, SlipCircle(25.0, 35.0, 25.0))


def _not_converged():
    r = copy.copy(_VALID)
    r.converged = False
    return r


def _with_error():
    r = copy.copy(_VALID)
    r.set_error(msg.NOT_CONVERGED, REASON_NOT_CONVERGED)
    return r


def _model():
    """A fresh example slope and its cohesion as a normal variable."""
    q = build_demo_project()
    q.settings.search.grid_nx = q.settings.search.grid_ny = 2
    v = [x for x in available_variables(q) if x.param == "cohesion"][0]
    base = float(v.distribution.mean)
    v.distribution = Distribution(DistributionType.NORMAL, mean=base,
                                  std_dev=0.1 * base, rel_min=0.3 * base,
                                  rel_max=0.3 * base)
    return q, v


def _gm(det):
    q, v = _model()
    return run_global_minimum(q, {_MID: det}, [v], num_samples=10,
                              sampling=SamplingMethod.MONTE_CARLO, seed=7,
                              num_slices=30)


def _sens(det):
    q, v = _model()
    return run_sensitivity(q, {_MID: det}, [v], intervals=2, num_slices=30)


def _os(det):
    q, v = _model()
    return run_overall_slope(q, lambda m: build_search(q, m), [v], [_MID],
                             num_samples=3,
                             sampling=SamplingMethod.MONTE_CARLO, seed=7,
                             deterministic={_MID: det})


def _lines_about(res):
    return [ln for ln in res.note_lines
            if getattr(ln, "args", {}).get("method_id") == _MID]


def _reason_code(note):
    """The code of the reason nested in an ``invalid_deterministic`` note."""
    return note.args["reason"]["code"]


# Built once: each run is the cost of the file.
_GM = {k: _gm(d) for k, d in (("valid", _VALID), ("nc", _not_converged()),
                               ("err", _with_error()))}
_SENS = {k: _sens(d) for k, d in (("valid", _VALID), ("nc", _not_converged()))}
_OS = {k: _os(d) for k, d in (("valid", _VALID), ("nc", _not_converged()))}


def _invalid_deterministic(det, **kw):
    from ogr_slip2d.probabilistic import _invalid_deterministic as rule
    return rule(det, **kw)


class TestTheRule:

    def test_a_valid_result_passes(self):
        assert _VALID.is_valid
        assert _invalid_deterministic(_VALID) is None

    def test_not_converged_is_said_with_its_own_code(self):
        note = _invalid_deterministic(_not_converged())
        assert note.code == _SKIPPED
        assert _reason_code(note) == _NOT_CONVERGED

    def test_an_error_is_said_with_the_engines_own_message(self):
        note = _invalid_deterministic(_with_error())
        assert _reason_code(note) == msg.NOT_CONVERGED
        assert _with_error().error_message in note

    def test_the_overall_slope_wording_keeps_the_reason(self):
        note = _invalid_deterministic(_not_converged(), sampled=False)
        assert note.code == _SHOWN
        assert _reason_code(note) == _NOT_CONVERGED


class TestGlobalMinimum:

    def test_the_control_publishes_its_factor(self):
        m = _GM["valid"].by_method[_MID]
        assert m.deterministic_fos == _VALID.fos
        assert len(m.statistics.values) == 10
        assert not _lines_about(_GM["valid"])

    def test_an_invalid_result_skips_the_method_and_says_why(self):
        for key in ("nc", "err"):
            res = _GM[key]
            assert _MID not in res.by_method, key
            assert res.notes[_MID].code == _SKIPPED, key
            assert _lines_about(res), key


class TestSensitivity:

    def test_the_control_publishes_its_factor(self):
        sweeps = _SENS["valid"].by_method[_MID]
        assert all(s.deterministic_fos == _VALID.fos
                   for s in sweeps.values())

    def test_an_invalid_result_skips_the_method_and_says_why(self):
        res = _SENS["nc"]
        assert _MID not in res.by_method
        assert res.notes[_MID].code == _SKIPPED
        assert _lines_about(res)


class TestOverallSlope:

    def test_the_control_publishes_its_factor(self):
        m = _OS["valid"].by_method[_MID]
        assert m.deterministic_fos == _VALID.fos
        assert not _lines_about(_OS["valid"])

    def test_an_invalid_result_is_published_without_its_factor(self):
        res = _OS["nc"]
        m = res.by_method[_MID]
        assert math.isnan(m.deterministic_fos)
        lines = _lines_about(res)
        assert lines and (lines[0].args["note"]["code"]
                          == _SHOWN)

    def test_its_samples_do_not_depend_on_that_result(self):
        valid = _OS["valid"].by_method[_MID].statistics.values
        assert _OS["nc"].by_method[_MID].statistics.values == valid
