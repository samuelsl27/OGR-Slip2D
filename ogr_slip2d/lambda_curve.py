# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The two factors of safety of Spencer and GLE/Morgenstern-Price against the
inter-slice ratio λ, on one surface (spec 012, RF-7).

Both methods have a factor by the equilibrium of moments, ``F_m(λ)``, and one
by the equilibrium of forces, ``F_f(λ)``, and answer where the two are equal
(Fredlund and Krahn 1977; Spencer 1967). The plot of the two is how a reader
judges that answer: a clean crossing, or two lines that graze or never meet.

Nothing of it is kept by the search, which solves thousands of surfaces and
visits only the λ it needs. The curve is worked out here for ONE surface, on
its own slices, by the solver of the method itself: the surface is solved
again and the system it built is asked for more λ. There is no second
formulation to fall out of step with the first. If solving it again does not
give the factor the result published, the model is no longer the one it was
computed on, and there is no curve.

Author: Samuel Sáez López
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import Optional

#: The methods with a λ to solve for.
METHODS = ("spencer", "gle_morgenstern_price")

#: Why there is no curve.
NOT_A_LAMBDA_METHOD = "no_lambda"
NO_SURFACE = "no_surface"
NOT_REPRODUCED = "not_reproduced"

#: What the outer search takes for a factor of safety (``gle.compute_fos``).
_FOS_RANGE = (0.05, 50.0)
_POINTS = 41


@dataclass
class LambdaCurve:
    """``moment`` and ``force`` have a factor for each of ``lambdas``, or
    None where that branch has no solution."""

    method_id: str
    lambdas: list = field(default_factory=list)
    moment: list = field(default_factory=list)
    force: list = field(default_factory=list)
    #: the λ and the factor the method published
    lambda_star: float = math.nan
    fos: float = math.nan
    #: whether the two factors are equal there; without it the method had no
    #: crossing to answer with, and gave the λ at which they are nearest
    crosses: bool = False


class _Recorder:
    """Stands in for ``_inner_solve`` of ONE method object and keeps the last
    system it solved."""

    def __init__(self, solve) -> None:
        self._solve, self.system = solve, None

    def __call__(self, slices, lam, system):
        self.system = system
        return self._solve(slices, lam, system)


def lambda_curve(project, result, points: int = _POINTS):
    """The :class:`LambdaCurve` of ``result`` (a ``LEMResult``), or the
    reason there is none, one of the codes above.

    ``project`` is the user's, not a factored copy: the design standard is
    applied here as the run applied it.
    """
    mid = getattr(result, "method_id", None)
    if mid not in METHODS:
        return NOT_A_LAMBDA_METHOD
    lam_star = (result.details or {}).get("lambda")
    if result.fos is None or not result.slices or lam_star is None:
        return NO_SURFACE

    from ogr_core.project import prepare_analysis_project

    from .analysis_runner import build_method
    factored, _report = prepare_analysis_project(project)
    method = build_method(factored, mid)
    # a rapid drawdown wraps the method; its last stage is what it reports
    solver = getattr(method, "inner", method)
    recorder = _Recorder(solver._inner_solve)
    solver._inner_solve = recorder
    # a copy: solving writes on the slices, and they are the run's
    again = method.compute_fos(factored, result.surface,
                               copy.deepcopy(result.slices))
    system = recorder.system
    if (system is None or again.fos is None
            or not math.isclose(again.fos, result.fos, rel_tol=1e-6)):
        return NOT_REPRODUCED

    lam_star = float(again.details["lambda"])
    curve = LambdaCurve(mid, lambda_star=lam_star, fos=float(again.fos),
                        crosses=not again.details.get(
                            "lambda_search_fell_back", False))
    for lam in _span(lam_star, points):
        force, moment = system.states(lam)
        curve.lambdas.append(lam)
        curve.moment.append(_factor(moment))
        curve.force.append(_factor(force))
    return curve


def _span(lam_star: float, points: int) -> list:
    """From zero (Bishop's moments, Janbu's forces) to past λ*, which is one
    of the points."""
    pad = max(0.5 * abs(lam_star), 0.1)
    lo, hi = min(0.0, lam_star) - pad, max(0.0, lam_star) + pad
    step = (hi - lo) / (points - 1)
    return sorted({lo + k * step for k in range(points)} | {0.0, lam_star})


def _factor(state) -> Optional[float]:
    if state is None or not state.converged:
        return None
    fos = float(state.fos)
    return fos if _FOS_RANGE[0] < fos < _FOS_RANGE[1] else None
