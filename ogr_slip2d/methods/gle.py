# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
GLE / Morgenstern-Price Method of Slices.

Reference: Fredlund, D.G. & Krahn, J. (1977). "Comparison of slope
stability methods of analysis." Can. Geotech. J. 14(3), 429-439.

Generalises Spencer by allowing a non-constant inter-slice force
ratio:
        X_i / E_i = λ · f(x_i)

Common shape functions:
    f(x) = 1                 → reduces exactly to Spencer
    f(x) = sin(π·(x−x0)/L)   → Morgenstern-Price half-sine (default)
    trapezoidal              → ramp/flat/ramp
    user-defined             → arbitrary callable

Same outer-inner iteration structure as Spencer:
    outer secant on λ until F_f(λ) = F_m(λ)
    inner fixed-point on F at each λ.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import bisect
import math
from typing import Callable, Tuple

from ogr_core.project import Project

from .. import messages as msg
from ..external_forces import seismic_vertical_load, slice_forces
from ..slicer import Slices
from ..surface import SlipCircle, SurfaceProtocol
from . import base
from .base import (
    REASON_ALL_LAMBDA_DIVERGED,
    REASON_DIVERGENT_AT_LAMBDA,
    REASON_LAMBDA_NOT_CLOSED,
    REASON_NO_LAMBDA_BRACKET,
    REASON_NO_SLICES,
    LEMMethod,
    LEMResult,
    register_method,
    self_consistent_envelope,
)
from .bishop import BishopSimplified, driving_shear_forces


# ----------------------------------------------------------------------
def half_sine(x: float, x0: float, x1: float) -> float:
    if x1 <= x0:
        return 1.0
    return math.sin(math.pi * (x - x0) / (x1 - x0))


def constant(x: float, x0: float, x1: float) -> float:
    return 1.0


def trapezoidal(x: float, x0: float, x1: float) -> float:
    if x1 <= x0:
        return 1.0
    t = (x - x0) / (x1 - x0)
    if t < 0.25:
        return t / 0.25
    if t > 0.75:
        return (1.0 - t) / 0.25
    return 1.0


def clipped_sine(x: float, x0: float, x1: float) -> float:
    """Half sine with its ends lifted off zero.

    A function that reaches exactly zero at both ends forbids any
    interslice shear there. The clipped form keeps a fraction of it,
    which is what the reference offers when the end conditions matter.
    """
    if x1 <= x0:
        return 1.0
    t = (x - x0) / (x1 - x0)
    end = 0.2
    return end + (1.0 - end) * math.sin(math.pi * t)


# v0.1.74 — named so the interface can offer them and a project can
# store the choice. Until now GLE always used the half sine and the user
# had no way to say otherwise, even though the constructor had accepted
# a function since the method was written.
#
# The x coordinate is normalised over the slip surface, and x = 0 is
# always the LEFT-hand end whatever the failure direction is: the
# function is NOT mirrored when the direction is flipped. That is the
# reference's convention, and following it is what keeps a stored value
# meaning the same thing in both programs.
INTERSLICE_FUNCTIONS = {
    "half_sine": half_sine,
    "constant": constant,
    "trapezoidal": trapezoidal,
    "clipped_sine": clipped_sine,
}

#: v0.1.571 (D481) -- the id of the function defined by points, whose
#: points the project stores beside the id (``interslice_points``). Not in
#: ``INTERSLICE_FUNCTIONS``: it is not one function but a family, built by
#: :func:`points_function` from those points.
POINTS = "points"

#: Every id a project may store: the four named shapes and ``POINTS``.
INTERSLICE_IDS = (*INTERSLICE_FUNCTIONS, POINTS)


class InterslicePointsError(ValueError):
    """The points of an interslice function cannot define one."""


class UnknownInterslice(ValueError):
    """An interslice function id this version does not know."""


#: Why a list of points cannot define an interslice function: a stable id
#: (``interslice_points_problem`` returns it; the run's note is coded by it,
#: ``method.gle_points_<id>``) and the English said by the exception.
POINTS_PROBLEMS = {
    "none": "there are no points",
    "not_pairs": "they are not (x, f) pairs of numbers",
    "few": "there must be at least two",
    "not_finite": "every x and f must be a finite number",
    "not_increasing": "x must increase strictly from one point to the next",
    "not_0_1": "x must run from 0 to 1",
}


def interslice_points_problem(points) -> "str | None":
    """The id (in :data:`POINTS_PROBLEMS`) of why ``points`` cannot define an
    interslice function, or None.

    ``points`` is a sequence of ``(x, f)`` pairs with x normalised over the
    slip surface as for the named shapes (0 at the LEFT end, 1 at the right,
    whatever the failure direction). They must be at least two, finite,
    with x strictly increasing from exactly 0 to exactly 1: the function is
    then defined over the whole surface by interpolation alone, and nothing
    is extrapolated, which no source would justify."""
    if points is None:
        return "none"
    try:
        pairs = [(float(x), float(f)) for x, f in points]
    except (TypeError, ValueError):
        return "not_pairs"
    if len(pairs) < 2:
        return "few"
    if not all(math.isfinite(x) and math.isfinite(f) for x, f in pairs):
        return "not_finite"
    if any(b[0] <= a[0] for a, b in zip(pairs, pairs[1:])):
        return "not_increasing"
    if pairs[0][0] != 0.0 or pairs[-1][0] != 1.0:
        return "not_0_1"
    return None


def points_function(points) -> Callable[[float, float, float], float]:
    """The interslice function interpolated linearly through ``points``.

    Morgenstern, N.R. & Price, V.E. (1965), "The analysis of the stability
    of general slip surfaces", *Géotechnique* 15(1), 79-93, leave the shape
    of f(x) to the analyst; a piecewise-linear f given by points is the
    general form, of which the named shapes are particular cases (a
    constant f is two points at the same height). Raises
    :class:`InterslicePointsError` with the reason when the points cannot
    define one (:func:`interslice_points_problem`)."""
    why = interslice_points_problem(points)
    if why is not None:
        raise InterslicePointsError(POINTS_PROBLEMS[why])
    xs = [float(x) for x, _ in points]
    fs = [float(f) for _, f in points]

    def by_points(x: float, x0: float, x1: float) -> float:
        if x1 <= x0:
            return 1.0
        t = min(1.0, max(0.0, (x - x0) / (x1 - x0)))
        k = bisect.bisect_right(xs, t) - 1
        if k >= len(xs) - 1:
            return fs[-1]
        w = (t - xs[k]) / (xs[k + 1] - xs[k])
        return fs[k] + w * (fs[k + 1] - fs[k])

    by_points.points = tuple(zip(xs, fs))
    return by_points


def interslice_function(name: str, points=None):
    """The function a project stores by its id (and, for ``POINTS``, its
    points).

    v0.1.571 (D481) -- an id this version does not know raises
    :class:`UnknownInterslice`. From v0.1.74 it fell back to the half sine
    in silence, and problem 25 of the verification bank, whose function is
    given by points, came out +7.2 % from the reference with nothing in the
    project or the result saying so. ``run_analysis`` leaves the method out
    with a note instead of aborting the run
    (``analysis_runner.gle_setting_problem``)."""
    name = str(name)
    if name == POINTS:
        return points_function(points)
    try:
        return INTERSLICE_FUNCTIONS[name]
    except KeyError:
        raise UnknownInterslice(name) from None


# ----------------------------------------------------------------------
@register_method
class GLEMorgensternPrice(LEMMethod):
    METHOD_ID = "gle_morgenstern_price"
    DISPLAY_NAME = "GLE / Morgenstern-Price"
    SATISFIES_FORCE = True
    SATISFIES_MOMENT = True

    def __init__(
        self,
        tolerance: float = 1e-3,
        max_iterations: int = 50,
        initial_fos: float = 1.0,
        interslice_func: Callable[[float, float, float], float] = half_sine,
        min_lambda: float = -0.1,
        # v0.1.90 — the reference's own upper default. It does not widen
        # the first sampling pass; see BaseSearch.lambda_grid.
        max_lambda: float = 6.0,
        iterate_steffensen: bool = False,
        *,
        zero_strength_in_tension: bool = True,
    ) -> None:
        # v0.1.74 — this signature has to accept EVERY argument the base
        # class does, because the caller hands the same configuration to
        # all five methods at once. Overriding __init__ and forgetting
        # one of them raised a TypeError while building the method map,
        # which the compute worker caught and turned into an empty
        # result — and an empty result reaches a modal QMessageBox that
        # blocks forever without a screen. Cost: one hung test suite.
        super().__init__(tolerance, max_iterations, initial_fos,
                         min_lambda, max_lambda, iterate_steffensen,
                         zero_strength_in_tension=zero_strength_in_tension)
        self.f_func = interslice_func

    @self_consistent_envelope
    def compute_fos(self, project: Project, surface, slices) -> LEMResult:
        # A surface with no shear strength anywhere has F = 0 exactly and
        # no iteration to run; see LEMMethod.NO_SHEAR_STRENGTH_NOTE for why
        # this is answered here rather than left to the arithmetic.
        strengthless = self._no_shear_strength_result(surface, slices)
        if strengthless is not None:
            return strengthless

        kh = project.seismic.kh if project.seismic.enabled else 0.0
        kv = project.seismic.kv if project.seismic.enabled else 0.0

        if not slices.slices:
            return LEMResult(
                fos=None, converged=False, iterations=0,
                method_id=self.METHOD_ID, surface=surface, slices=slices,
                **msg.failure(msg.NO_SLICES),
                reason=REASON_NO_SLICES,
            )

        driving_raw = sum(
            seismic_vertical_load(s, kv) * math.sin(s.base_angle)
            for s in slices
        )
        slide_sign = 1.0 if driving_raw >= 0 else -1.0

        # A circle has a centre; anything else gets an AXIS, and the moment
        # equation becomes a real sum of moments about it (v0.1.105).
        circle_R = surface.radius if isinstance(surface, SlipCircle) else None
        circle_yc = surface.centre_y if isinstance(surface, SlipCircle) else None
        axis = None
        if circle_R is None:
            from ..moment_balance import axis_for
            axis = axis_for(project, surface)

        # v0.1.64 — supports, resolved once for every inner solve below.
        from ..support_integration import (resolve_support_terms,
                                           support_failure_details,
                                           support_forces,
                                           support_moments,
                                           support_normal_load)
        sup = resolve_support_terms(project, surface, slices, slide_sign)

        x0 = slices.slices[0].base_x_left
        x1 = slices.slices[-1].base_x_right

        # v0.1.106 — the whole surface resolved ONCE, reused at every λ. The
        # shape function is evaluated at the slice BOUNDARIES and not at the
        # slice centres, because X_i lives on a boundary: it is the vertical
        # inter-slice force there, and ``_boundary_ratios`` has always
        # reported it that way. Until now the solver used f(x_centre) and the
        # report used f(x_boundary), so the two disagreed about the very
        # quantity the method is defined by.
        from ..interslice import (FALLBACK_RESIDUAL_LIMIT, GLESystem,
                                  branch_budget, branch_pair_ok,
                                  recover_thrust_edge,
                                  refine_lambda_gap,
                                  thrust_is_admissible, thrust_margin)
        from .. import interslice
        s_list = slices.slices
        shape = [self.f_func(x, x0, x1)
                 for x in self._boundary_x(slices)]
        system = GLESystem(
            s_list, shape, kh, kv, slide_sign, circle_R, circle_yc, sup, axis,
            # v0.1.535 (D254) -- see the twin line in spencer.py.
            tolerance=self.tolerance * self._inner_tolerance_factor,
            initial_fos=self.initial_fos,
            # v0.1.173 (D117) — see the twin line in spencer.py. The floor is
            # ``branch_budget``'s and not this call's, deliberately.
            max_passes=branch_budget(self.max_iterations),
            # v0.1.213 (D84) -- see ``base.self_consistent_envelope``.
            envelope_stress=self._envelope_stress,
            # v0.1.566 (D536) -- the project's setting, on every branch.
            floor=self.zero_strength_in_tension,
        )

        def solve(lam):
            """The inner solve at one λ, with the geometry already bound."""
            return self._inner_solve(slices, lam, system)

        # Outer: bracket and refine λ. Wider grid for difficult slopes;
        # v0.1.74 moved it to the base class so the configured range can
        # clip it. This method is the reason the shape reaches ±1.5: the
        # Ej1 reference circle converges here at λ = 1.4919.
        lam_grid = self.lambda_grid()
        samples: list[Tuple[float, float, float, float]] = []
        for lam in lam_grid:
            ff, fm = solve(lam)
            if (branch_pair_ok(ff, fm)
                    and 0.05 < ff < 50 and 0.05 < fm < 50):
                samples.append((lam, ff - fm, ff, fm))
                # v0.1.93 — stop at the FIRST sign change instead of
                # sampling the whole shape and looking afterwards. Neutral
                # by construction: ``_first_bracket`` scans consecutive
                # pairs in ascending λ and returns the first, and samples
                # are appended in that same order, so the bracket found
                # here is the one it would have found — hence the same
                # root. Measured on the Ej_2 reference grid, 82 % of
                # Spencer's inner solves were this sampling and only 3 per
                # surface were the bisection that actually finds λ.
                #
                # Only cut when a bracket EXISTS. The two paths that need
                # the whole grid are untouched, because both are reached
                # only when nothing bracketed: the "no bracket" fallback
                # picks ``min(samples, key=|g|)`` over every sample, and
                # the v0.1.90 λ-extension runs only after the shape is
                # exhausted.
                if len(samples) > 1 and samples[-2][1] * samples[-1][1] < 0:
                    break

        # v0.1.106 — nothing survived the strict pass. Before giving up,
        # sample again WITHOUT the inter-slice thrust criterion and say so:
        # a surface with no admissible λ anywhere is a real answer about the
        # stress state, but it is not a reason to hand back a NaN where the
        # previous version handed back a number. Measured on the reinforced
        # slope of verification problem 85, where 9000 kN/m of anchorage puts
        # the soil faces in net tension at every λ.
        inadmissible = False
        if not samples and system.n_thrust_rejected:
            inadmissible = True
            system.strict = False
            for lam in lam_grid:
                ff, fm = solve(lam)
                if (branch_pair_ok(ff, fm)
                        and 0.05 < ff < 50 and 0.05 < fm < 50):
                    samples.append((lam, ff - fm, ff, fm))

        if not samples:
            return LEMResult(
                fos=None, converged=False, iterations=0,
                method_id=self.METHOD_ID, surface=surface, slices=slices,
                **msg.failure(msg.ALL_LAMBDA_DIVERGED, method="GLE"),
                reason=REASON_ALL_LAMBDA_DIVERGED,
            )

        def _first_bracket(rows):
            for i in range(len(rows) - 1):
                if rows[i][1] * rows[i + 1][1] < 0:
                    return (rows[i], rows[i + 1])
            return None

        bracket = _first_bracket(samples)

        # v0.1.90 — the calibrated grid brackets nothing: reach further out
        # before giving up. F_f − F_m is monotone in λ for these surfaces,
        # so "no sign change" here usually means the root is beyond ±1.5,
        # not that there is none. Sampled lazily, so every surface that
        # brackets above is untouched. See BaseSearch._LAMBDA_EXTENSION.
        if bracket is None:
            for lam in self.lambda_grid_extension():
                ff, fm = solve(lam)
                if (branch_pair_ok(ff, fm)
                        and 0.05 < ff < 50 and 0.05 < fm < 50):
                    samples.append((lam, ff - fm, ff, fm))
            samples.sort(key=lambda r: r[0])
            bracket = _first_bracket(samples)

        # v0.1.181 (D148) — and, still with no bracket, look INSIDE the gap a
        # lost λ node left behind. The grid steps 0.8, 1.0, 1.5, so a root at
        # 1.31988 with 1.5 unsolvable is invisible to every sample above:
        # fixing the branch solver made 1.30 and 1.32 solvable and the sign
        # change is between them, but neither is a grid node. Only a surface
        # that bracketed nothing pays for this; see
        # ``interslice.GAP_REFINE_STEPS``.
        refinados = 0
        if bracket is None and interslice.LAMBDA_GAP_REFINE:
            extra = refine_lambda_gap(
                samples, solve,
                list(lam_grid) + list(self.lambda_grid_extension()))
            if extra:
                refinados = len(extra)
                samples.extend(extra)
                samples.sort(key=lambda r: r[0])
                bracket = _first_bracket(samples)

        # v0.1.182 (D149) -- and, still with no bracket, put back the lambdas
        # the thrust criterion set aside. Last of the four steps and by far
        # the cheapest: it re-solves NOTHING, because ``branches`` recorded
        # the pair it was about to throw away. AFTER the gap refinement and
        # not before, because the refinement only probes BETWEEN samples and
        # never sees a fuller set either way -- on success this sets
        # ``bracket`` and the refinement does not run, on failure the rows
        # are left untouched -- while putting it first would silently rewrite
        # ``lambda_gap_refined`` on the surfaces v0.1.181 already fixed.
        # See ``interslice.LAMBDA_EDGE_RECOVERY``.
        perdidos_traccion = len(system.thrust_rejected_pairs)
        recuperados = 0
        if (bracket is None and not inadmissible
                and interslice.LAMBDA_EDGE_RECOVERY):
            filas, b = recover_thrust_edge(samples,
                                           system.thrust_rejected_pairs)
            if b is not None:
                recuperados = len(filas) - len(samples)
                samples, bracket = filas, b
                # The secant has to be able to evaluate lambda on the side
                # the criterion rejected -- the bracket straddles it by
                # construction -- or every iterate there comes back
                # ``(None, None)`` and the bracket never closes.
                system.strict = False

        if bracket is None:
            best = min(samples, key=lambda r: abs(r[1]))
            lam_star, _, ff, fm = best
            # v0.1.106 — see ``Spencer.compute_fos``: this path discarded the
            # λ it had and returned an EMPTY ``details``, so a surface that
            # reaches here was drawn with zero inter-slice ratios.
            # v0.1.159 (D63) — the residual this fallback is handing back,
            # published rather than swallowed. See
            # ``interslice.FALLBACK_RESIDUAL_LIMIT`` for why the boundary is
            # not the caller's tolerance; this file keeps the same λ search
            # as ``spencer.py`` line for line, so it keeps this too.
            residual = abs(best[1])
            settled = residual < FALLBACK_RESIDUAL_LIMIT
            force, _moment = system.states(lam_star)
            # v0.1.185 (D156) — see ``Spencer.compute_fos``: the flag of this
            # exit comes from the state it RETURNS and no longer from which
            # pass produced the sample. See
            # ``interslice.THRUST_FLAG_FROM_STATE``.
            estado_inadmisible = (force is None
                                  or not thrust_is_admissible(force, system.thrust_exempt))
            flag_inadmisible = (estado_inadmisible
                                if interslice.THRUST_FLAG_FROM_STATE
                                else inadmissible)
            from .spencer import _base_forces
            normals, _mobilised, strengths = _base_forces(system, force)
            # v0.1.107 - ``base_shear_force`` is the DRIVING force in every
            # method now; it used to publish the MOBILISED shear here, which
            # is a factor of the safety factor away. The mobilised shear is
            # exactly ``base_shear_strength / fos``.
            driving = driving_shear_forces(slices, kh, kv, slide_sign)
            return LEMResult(
                fos=0.5 * (ff + fm),
                converged=settled,
                iterations=len(samples),
                method_id=self.METHOD_ID, surface=surface, slices=slices,
                base_normal_force=normals,
                base_shear_force=driving,
                base_shear_strength=strengths,
                # v0.1.176 (D125) — through ``support_failure_details``,
                # see ``Spencer.compute_fos``.
                details=support_failure_details(sup, {
                    "lambda": lam_star,
                    # v0.1.185 (D156) — this exit did not write the key at
                    # all, see ``Spencer.compute_fos``.
                    "thrust_admissible": not estado_inadmisible,
                    # v0.1.185 (D155) — see ``interslice.thrust_margin``.
                    "thrust_margin": thrust_margin(force, system.thrust_exempt),
                    "slide_sign": slide_sign,
                    # v0.1.189 (D112) -- the sign the denominator of
                    # ``interslice.py`` carried. It equals
                    # ``slide_sign`` here and that is not a
                    # coincidence: ``prepare_rows`` turns alpha by it
                    # before the recursion forms ``m_alpha``, so the
                    # expression in the true frame is Bishop's with
                    # this sign. Written from the same local, in the
                    # same statement, so the two cannot drift apart.
                    "m_alpha_sign": slide_sign,
                    # v0.1.191 (D167) -- the ``kv`` this method applied,
                    # read by ``checks._applied_kv``; see
                    # ``Spencer.compute_fos``.
                    # v0.1.214 (D173) -- and the horizontal one, so the
                    # interslice march of the interpretation applies the
                    # loads this method did (``compute_interslice_state``).
                    "kh": kh,
                    "kv": kv,
                    # v0.1.210 (D172) -- what the checks read to judge this
                    # surface as this solver solved it: the support load in the
                    # stress estimate (``-nf_v``, as ``w_total`` minus it is what
                    # the solver linearised at) and the base normal of its OWN
                    # solution, which the Tensile Stress Check tests.
                    "sigma_support_load": support_normal_load(sup),
                    # v0.1.221 (D212) -- the whole force of the support on each
                    # slice, at the F of the force branch that solved the
                    # per-slice equilibrium, and its moment about the base
                    # midpoint: read by the interslice march.
                    "support_force": support_forces(
                        sup, slices, slide_sign,
                        force.fos if force is not None else 0.5 * (ff + fm)),
                    "support_moment": support_moments(sup, slices),
                    "solved_base_normal": list(normals),
                    # v0.1.213 (D84) -- see ``zero_strength_note``.
                    "zero_strength_slices": system.zero_strength_slices(),
                    # v0.1.562 (D536) -- see ``base.strength_is_negative``.
                    "tension_floor": self.zero_strength_in_tension,
                    "tension_zero_strength":
                        system.tension_zero_strength(force),
                    # v0.1.159 (D63) — see ``Spencer.compute_fos``.
                    "lambda_search_fell_back": True,
                    "lambdas_lost_to_budget": system.n_passes_exhausted,
                    # v0.1.171 (D118) — and the lambdas whose inner
                    # iteration was cut for a runaway thrust, which is
                    # a different loss from the one above. See
                    # ``interslice.THRUST_SCALE_LIMIT``.
                    "lambdas_lost_to_thrust_overflow":
                        system.n_thrust_overflow,
                    # v0.1.176 (D125) — see ``Spencer.compute_fos``.
                    "lambdas_lost_to_stall": system.n_stalled,
                    # v0.1.181 (D148) — and the lambdas whose branch came
                    # back with no state at all, which until this version
                    # left every counter above reading zero. See
                    # ``interslice.GLESystem.n_inadmissible``.
                    "lambdas_lost_to_inadmissible": system.n_inadmissible,
                    "lambdas_rescued": system.n_rescued,
                    # v0.1.181 (D148) — how many extra lambdas were sampled
                    # inside the gap a lost node left. Zero on every surface
                    # that brackets, because the refinement only runs when
                    # nothing did. See ``interslice.GAP_REFINE_STEPS``.
                    "lambda_gap_refined": refinados,
                    "lambda_edge_recovered": recuperados,
                    # v0.1.182 (D149) -- how many INCLINATIONS the thrust
                    # criterion set aside, which is NOT ``n_thrust_rejected``:
                    # that counter increments outside the ``strict`` test, so
                    # the all-or-nothing sweep of v0.1.106 doubles it. See
                    # ``interslice.GLESystem.thrust_rejected_pairs``.
                    "lambdas_lost_to_thrust_tension": perdidos_traccion,
                    "lambda_residual": residual,
                    "lambda_tolerance": self.tolerance,
                    "boundary_ratios": [lam_star * fb for fb in system.shape],
                    "interslice_e": ([] if force is None else
                                     system.boundaries_in_slice_order(
                                         force.boundary_e)),
                    "interslice_x": ([] if force is None else
                                     system.boundaries_in_slice_order(
                                         force.boundary_x)),
                }),
                # v0.1.130 — the two judgements this field used to mix are
                # now separate, because they are not the same claim. "No
                # λ-bracket" stays in ``error_message``: there is no root,
                # the pair returned is the nearest crossing, and
                # ``converged`` above already says so. The relaxed-thrust
                # criterion moves to ``admissible`` for the reason given in
                # ``Spencer.compute_fos``. Verification problems 85 (GLE) and
                # 91 (Spencer) reach the engine by THIS branch and do not
                # converge, so what the bank publishes on their circle is a
                # fallback value, not a measurement.
                **({} if settled else
                   msg.failure(msg.NO_LAMBDA_BRACKET, method="GLE",
                               residual=residual)),
                reason=("" if settled else REASON_NO_LAMBDA_BRACKET),
                admissible=not flag_inadmisible,
                # v0.1.185 (D156) — the note follows the FLAG and its wording
                # is untouched; see ``Spencer.compute_fos`` for why re-wording
                # it would have measured something else.
                **({} if not flag_inadmisible else
                   msg.inadmissible(msg.RELAXED_THRUST, method="GLE")),
            )

        (lam_lo, g_lo, ff_lo, fm_lo), (lam_hi, g_hi, ff_hi, fm_hi) = bracket
        iterations = len(samples)
        converged = False

        for _ in range(self.max_iterations):
            iterations += 1
            if abs(g_hi - g_lo) < 1e-12:
                break
            # v0.1.184 (D153) - nothing is left between the two ends, so
            # every remaining turn would re-solve a lambda that rounds to
            # one of them and hand back the g it already has: the loop
            # state past this point is a FIXED POINT, not a slow descent.
            # The midpoint test carries no constant because the grid of the
            # doubles is itself relative to magnitude, and both ends have to
            # clear the tolerance first because a bracket end taken straight
            # from the grid was never tested against it. See
            # ``interslice.LAMBDA_BRACKET_FLOOR_CUT``.
            if interslice.LAMBDA_BRACKET_FLOOR_CUT:
                mid = 0.5 * (lam_lo + lam_hi)
                if ((mid == lam_lo or mid == lam_hi)
                        and abs(g_lo) >= self.tolerance
                        and abs(g_hi) >= self.tolerance):
                    break
            lam_new = lam_hi - g_hi * (lam_hi - lam_lo) / (g_hi - g_lo)
            if not (min(lam_lo, lam_hi) <= lam_new <= max(lam_lo, lam_hi)):
                lam_new = 0.5 * (lam_lo + lam_hi)
            ff, fm = solve(lam_new)
            if not (branch_pair_ok(ff, fm) and ff > 0 and fm > 0):
                lam_new = 0.5 * (lam_lo + lam_hi)
                ff, fm = solve(lam_new)
                if not (branch_pair_ok(ff, fm)):
                    break
            g_new = ff - fm
            if abs(g_new) < self.tolerance:
                lam_lo = lam_new
                g_lo = g_new
                ff_lo, fm_lo = ff, fm
                converged = True
                break
            if g_lo * g_new < 0:
                lam_hi, g_hi, ff_hi, fm_hi = lam_new, g_new, ff, fm
            else:
                lam_lo, g_lo, ff_lo, fm_lo = lam_new, g_new, ff, fm

        ff_final, fm_final = solve(lam_lo)
        if not (branch_pair_ok(ff_final, fm_final)):
            return LEMResult(
                fos=None, converged=False, iterations=iterations,
                method_id=self.METHOD_ID, surface=surface, slices=slices,
                **msg.failure(msg.DIVERGENT_AT_FINAL_LAMBDA,
                              method="GLE"),
                reason=REASON_DIVERGENT_AT_LAMBDA,
            )
        # v0.1.180 (D146) — see ``Spencer.compute_fos``: measured on the pair
        # that produces the factor being returned.
        # v0.1.186 (D159) — and see there too for why "and not on ``g_lo``,
        # which can be one refinement stale" is gone: ``ff_lo``/``fm_lo`` are
        # written in the same statement as ``lam_lo`` and cannot lag it. The
        # two re-solves these lines used to pay for are cache hits now; the
        # two CALLS stay, so no counter moves. See
        # ``interslice.LAMBDA_STATE_CACHE``.
        lam_residual = abs(ff_final - fm_final)
        lam_width = abs(lam_hi - lam_lo)
        force, moment = system.states(lam_lo)
        from .spencer import _base_forces
        normals, _mobilised, strengths = _base_forces(system, force)
        # v0.1.107 - ``base_shear_force`` is the DRIVING force in every
        # method now; it used to publish the MOBILISED shear here, which
        # is a factor of the safety factor away. The mobilised shear is
        # exactly ``base_shear_strength / fos``.
        driving = driving_shear_forces(slices, kh, kv, slide_sign)
        # v0.1.106 — see ``Spencer.compute_fos``: the flag is a property of
        # the state returned, not of the pass that found it.
        inadmissible = force is None or not thrust_is_admissible(force, system.thrust_exempt)
        result = LEMResult(
            fos=0.5 * (ff_final + fm_final),
            converged=converged,
            iterations=iterations,
            # v0.1.180 (D146) — see ``Spencer.compute_fos``: what failed here
            # is the OUTER search for λ, and it used to answer with the code
            # and the sentence of the factor-of-safety iteration of Bishop
            # and Janbu. See ``REASON_LAMBDA_NOT_CLOSED``.
            **({} if converged else
               msg.failure(msg.LAMBDA_NOT_CLOSED, method="GLE",
                           residual=lam_residual, lam=lam_lo,
                           width=lam_width, iterations=int(iterations))),
            reason="" if converged else REASON_LAMBDA_NOT_CLOSED,
            method_id=self.METHOD_ID, surface=surface, slices=slices,
            base_normal_force=normals,
            base_shear_force=driving,
            base_shear_strength=strengths,
            # v0.1.130 — see the note in ``Spencer.compute_fos``: this is a
            # PREFERENCE and ``error_message`` is a veto. Moved to
            # ``admissible``, which is where ``LEMResult`` says a converged
            # but physically unreliable answer belongs.
            admissible=not inadmissible,
            **({} if not inadmissible else
               msg.inadmissible(msg.RELAXED_THRUST, method="GLE")),
            details=support_failure_details(sup, {
                "lambda": lam_lo,
                "thrust_admissible": not inadmissible,
                # v0.1.185 (D155) — see ``interslice.thrust_margin``.
                "thrust_margin": thrust_margin(force, system.thrust_exempt),
                "slide_sign": slide_sign,
                # v0.1.189 (D112) -- the sign the denominator of
                # ``interslice.py`` carried. It equals
                # ``slide_sign`` here and that is not a
                # coincidence: ``prepare_rows`` turns alpha by it
                # before the recursion forms ``m_alpha``, so the
                # expression in the true frame is Bishop's with
                # this sign. Written from the same local, in the
                # same statement, so the two cannot drift apart.
                "m_alpha_sign": slide_sign,
                # v0.1.191 (D167) -- see the fallback exit.
                # v0.1.214 (D173) -- and the horizontal one, so the
                # interslice march of the interpretation applies the
                # loads this method did (``compute_interslice_state``).
                "kh": kh,
                "kv": kv,
                # v0.1.210 (D172) -- what the checks read to judge this
                # surface as this solver solved it: the support load in the
                # stress estimate (``-nf_v``, as ``w_total`` minus it is what
                # the solver linearised at) and the base normal of its OWN
                # solution, which the Tensile Stress Check tests.
                "sigma_support_load": support_normal_load(sup),
                # v0.1.221 (D212) -- the whole force of the support on each
                # slice, at the F of the force branch that solved the
                # per-slice equilibrium, and its moment about the base
                # midpoint: read by the interslice march.
                "support_force": support_forces(
                    sup, slices, slide_sign,
                    force.fos if force is not None else 0.5 * (ff_final + fm_final)),
                "support_moment": support_moments(sup, slices),
                "solved_base_normal": list(normals),
                # v0.1.213 (D84) -- see ``zero_strength_note``.
                "zero_strength_slices": system.zero_strength_slices(),
                # v0.1.562 (D536) -- see ``base.strength_is_negative``.
                "tension_floor": self.zero_strength_in_tension,
                "tension_zero_strength":
                    system.tension_zero_strength(force),
                # v0.1.159 (D63) — see ``Spencer.compute_fos``.
                "lambda_search_fell_back": False,
                "lambdas_lost_to_budget": system.n_passes_exhausted,
                # v0.1.171 (D118) — see the fallback branch above.
                "lambdas_lost_to_thrust_overflow":
                    system.n_thrust_overflow,
                # v0.1.176 (D125) — see the fallback branch above.
                "lambdas_lost_to_stall": system.n_stalled,
                "lambdas_lost_to_inadmissible": system.n_inadmissible,
                "lambdas_rescued": system.n_rescued,
                "lambda_gap_refined": refinados,
                "lambda_edge_recovered": recuperados,
                # v0.1.182 (D149) -- how many INCLINATIONS the thrust
                # criterion set aside, which is NOT ``n_thrust_rejected``:
                # that counter increments outside the ``strict`` test, so
                # the all-or-nothing sweep of v0.1.106 doubles it. See
                # ``interslice.GLESystem.thrust_rejected_pairs``.
                "lambdas_lost_to_thrust_tension": perdidos_traccion,
                # v0.1.180 (D146) — see ``Spencer.compute_fos`` for why the
                # residual is ``None`` when a root WAS closed.
                "lambda_residual": None if converged else lam_residual,
                "lambda_tolerance": self.tolerance,
                "lambda_bracket_width": lam_width,
                # Boundary ratios λ·f(x) evaluated at the n+1 slice
                # boundaries with x normalised over the surface span. The
                # solver uses exactly this list (v0.1.106).
                "boundary_ratios": [lam_lo * fb for fb in system.shape],
                "interslice_e": ([] if force is None else
                                 system.boundaries_in_slice_order(
                                     force.boundary_e)),
                "interslice_x": ([] if force is None else
                                 system.boundaries_in_slice_order(
                                     force.boundary_x)),
            }),
        )
        # v0.1.535 (D254) -- see the twin exit of ``Spencer.compute_fos``
        # and ``interslice.LAMBDA_UNCLOSED_REFINE``.
        if not converged:
            return interslice.refine_unclosed_lambda(
                self, _UNDECORATED_COMPUTE, project, surface, slices,
                result)
        return result

    # ------------------------------------------------------------------
    @staticmethod
    def _boundary_x(slices: Slices) -> list[float]:
        """The abscissa of each of the n+1 slice boundaries."""
        slist = slices.slices
        return [slist[0].base_x_left] + [s.base_x_right for s in slist]

    # ------------------------------------------------------------------
    def _boundary_ratios(self, slices: Slices, lam: float,
                         x0: float, x1: float) -> list[float]:
        """λ·f(x) at each of the n+1 slice boundaries."""
        return [lam * self.f_func(x, x0, x1)
                for x in self._boundary_x(slices)]

    # ==================================================================
    def _inner_solve(self, slices, lam: float, system) -> Tuple[float, float]:
        """Return ``(F_f, F_m)`` at the given inter-slice ratio λ.

        v0.1.106 — the arithmetic moved to :mod:`ogr_slip2d.interslice`, which
        this method now shares with Spencer line for line: GLE differs only in
        the shape function f(x), so "GLE with a constant f IS Spencer" became
        an identity of the code rather than of the documentation. See
        :meth:`Spencer._inner_solve` for the three things that changed, and
        ``docs/audits/spencer_gle_interslice_v179.md`` for the measurements.

        ``slices`` is unused and kept because the tests that watch the λ
        search read λ from the second positional argument.
        """
        return system.branches(lam)


#: v0.1.535 (D254) -- see the twin line at the end of spencer.py.
_UNDECORATED_COMPUTE = GLEMorgensternPrice.compute_fos.__wrapped__
