# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Janbu's Generalized Procedure of Slices (GPS) -- v0.1.586 (D501).

The procedure (Janbu 1954, 1973) satisfies force equilibrium of every slice
and the equilibrium of moments of each slice, this one through an assumed
LINE OF THRUST: the height of the interslice force above the slip surface,
a fixed fraction of the height of each slice side
(``settings.advanced.janbu_gps_thrust_ratio``, 1/3 by default, "basically
compatible with the classical lateral earth pressure distribution", Cheng
& Lau 2014, p. 33).

The moment equilibrium of a slice of infinitesimal width about the middle of
its base gives the vertical component X of the interslice force from its
horizontal component E (Duncan, Wright & Brandon 2014, eq. 6.82):

    X = E tan(a_t) + h_t dE/dx

in this program's convention: x to the right; E the horizontal force the
mass on the left of a boundary exerts on the mass on its right (+x, so
compression is positive), X its vertical force (+y); h_t the height of the
line of thrust above the slip surface and a_t the inclination of the line
of thrust (positive rising to the right). Duncan, Wright & Brandon print it
with -E tan(theta_t) in their sign convention; the form here was derived
again from the moments of a slice with those signs, and it gives X = 0 for a
level line of thrust and a constant E, as it must. It is applied, as theirs
(eq. 6.83), in central differences at each interior boundary k:

    X_k = E_k (y_t,k+1 - y_t,k-1)/(x_k+1 - x_k-1)
          + h_t,k (E_k+1 - E_k-1)/(x_k+1 - x_k-1)

with y_t the elevation of the line of thrust and E = X = 0 at the two ends;
where the slices are narrower than the line of thrust is high, between
sides one h_t apart (``THRUST_HEIGHT_STENCIL``).
As Duncan, Wright & Brandon note (their footnote 5), the moments of external
loads on a slice add terms to eq. 6.82; their text leaves them out and so
does this program: such loads enter the force equilibrium, exactly, and the
estimate of X without their moment.

THE SOLUTION, as theirs (p. 100-101) and Cheng & Lau's (p. 40): first with
X = 0, which is the Simplified Janbu force equilibrium; then X from the E
of that solution, and the force equilibrium again with X as a known
vertical force on each slice (X_left - X_right, upward); and so on, until the
factor of safety changes by less than the tolerance and X is the estimate
of its own E to the tolerance. Where the plain iteration does not converge,
damped steps are tried (``RELAXATIONS``). The force equilibrium
is the recursion of the prescribed-inclination family
(``PrescribedInclinationMethod``) with horizontal resultants -- with
theta = 0 it IS Janbu Simplified (``test_modified_swedish_v198``) -- and
the vertical interslice forces as known loads
(``_known_vertical_loads``); so supports, water, seismic loads and the
floor of a base in tension are taken as in the rest of the family.

Not every surface converges: "a practical limitation of this method is the
relatively poor convergence in the analysis, particularly when the failure
surface is highly irregular or there are external loads" (Cheng & Lau 2014,
p. 33). One that does not is failed with its own code
(``THRUST_LINE_NOT_CONVERGED``), its last factor kept beside the reason.

Validated against Cheng & Lau (2014), Fig. 2.4 and Table 2.6: a simple slope
with a water table, on a given circle, "Janbu rigorous" 1.024
(``tests/test_janbu_generalized_v1586.py``).

References:
    Janbu, N. (1973). "Slope stability computations." In Hirschfeld, R.C.
    & Poulos, S.J. (eds.), Embankment-Dam Engineering, Casagrande Volume,
    Wiley, 47-86.
    Duncan, J.M., Wright, S.G. & Brandon, T.L. (2014). Soil Strength and
    Slope Stability, 2nd ed., Wiley, Section 6.6.1, eq. 6.79-6.83.
    Cheng, Y.M. & Lau, C.K. (2014). Slope Stability Analysis and
    Stabilization: New Methods and Insight, 2nd ed., CRC Press, Section
    2.2.3 and Table 2.6.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import math

from ogr_core.project import Project

from .. import messages as msg
from ..slicer import Slices
from ..surface import SurfaceProtocol
from .base import REASON_THRUST_LINE_NOT_CONVERGED, LEMResult, register_method
from .modified_swedish import PrescribedInclinationMethod

#: The fraction of the side's height the line of thrust is at by default,
#: OGR-Core's ``JANBU_GPS_THRUST_RATIO_DEFAULT``.
DEFAULT_THRUST_RATIO = 1.0 / 3.0

#: Outer iterations at least, per attempt, whatever the project's maximum:
#: the sources' example takes eight after the first solution (Cheng & Lau
#: 2014, p. 40); a damped attempt (``RELAXATIONS``) can take some tens.
MIN_OUTER_ITERATIONS = 60

#: The steps of the outer iteration, tried in turn. The plain fixed point --
#: X from the last E, all of it (omega = 1) -- is what the sources describe,
#: and on their example it converges at once; but it can oscillate and
#: diverge: on the gravity wall of GEO5's EM08 (bank G5 002, 50 slices on
#: its Bishop circle) the factor went 1.864, 1.845, 1.880, 1.899, 2.48, 3.53
#: and then the force balance found no root (with the neighbours' differences
#: of eq. 6.83; see ``THRUST_HEIGHT_STENCIL``). A damped step moves X by a
#: fraction omega of the way to its new estimate, X += omega (X_new - X).
#: Each omega is an attempt of its own from Simplified Janbu, and the first
#: that converges is the answer. Damping moves the path, not the fixed
#: point: on Cheng & Lau's example omega = 1, 0.5 and 0.3 give the same
#: factor to 2e-6. An adaptive omega (halved when the change of the factor
#: grew) was tried first and dropped: on the EM08 it fell to its floor and
#: crawled, unconverged after 100 steps.
RELAXATIONS = (1.0, 0.5, 0.3, 0.15)

#: The central differences of eq. 6.82 are taken between the nearest slice
#: sides at least one height of the line of thrust (h_t) apart, and not
#: always between the two neighbours of eq. 6.83. Where the slices are at
#: least that wide -- the hand computations of the sources -- it is eq. 6.83
#: itself (Cheng & Lau's slices: the same factor to the last digit). Where
#: they are much narrower than the side is tall, the neighbours' difference
#: is unstable: X takes h_t (E[k+1] - E[k-1]) / 2 dx, a gain on the short
#: modes of E of h_t / 2 dx, and no damped iteration converges. Measured on
#: a deep circle of an undrained embankment (``test_moment_axis_v1126``):
#: 1.3128 and 1.3053 with 20 and 50 slices (Spencer 1.3149, 1.3056), no
#: solution with 80 or 150; on the EM08 none with 150. With the span of one
#: h_t, 1.3146, 1.3075 and 1.3060 against Spencer's 1.3149, 1.3056 and
#: 1.3044, and the EM08 1.8445 with 50 slices and 1.8450 with 150: the same
#: continuum equation, and a factor that no longer depends on the slicing.
#: A span of 2 h_t was tried too: stable as well, but 1 % off eq. 6.83 on
#: the 20 tall slices, where the narrower one agrees with it. A module
#: switch, so a test can show both (rule 7).
THRUST_HEIGHT_STENCIL = True

#: A list to append ``(omega, iteration, F, change, residual)`` to, for a
#: measurement; None, nothing is kept.
TRACE = None


@register_method
class JanbuGeneralized(PrescribedInclinationMethod):
    """Janbu's Generalized Procedure of Slices; see the module docstring."""

    METHOD_ID = "janbu_generalized"
    DISPLAY_NAME = "Janbu Generalized"
    SATISFIES_FORCE = True
    # Moment equilibrium of each slice, through the line of thrust, in the
    # difference form of eq. 6.83 -- "only in an approximate way" (Duncan,
    # Wright & Brandon 2014, p. 101); Cheng & Lau's Table 2.5 marks it.
    SATISFIES_MOMENT = True

    def __init__(self, *args, thrust_ratio: float = DEFAULT_THRUST_RATIO,
                 **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # Validity is the core's rule (``janbu_gps_thrust_ratio_refusal``,
        # 0 < r < 1), asked by the analysis.
        self.thrust_ratio = float(thrust_ratio)
        self._upward = None

    # ------------------------------------------------------------------
    def _theta_angles(self, slices: Slices) -> list[float]:
        # The resultants of the recursion are horizontal: the vertical
        # interslice forces enter as known loads, not as an inclination.
        return [0.0] * len(list(slices))

    def _known_vertical_loads(self, n: int):
        up = self._upward
        return up if up is not None and len(up) == n else None

    # ------------------------------------------------------------------
    def _boundaries(self, slist):
        """``(x, y_base, height)`` of the n+1 slice sides, left to right."""
        out = [(s.base_x_left, s.base_y_left,
                max(0.0, s.top_y_left - s.base_y_left)) for s in slist]
        last = slist[-1]
        out.append((last.base_x_right, last.base_y_right,
                    max(0.0, last.top_y_right - last.base_y_right)))
        return out

    def _horizontal_forces(self, slist):
        """E at the n+1 boundaries of the solution just solved, in the true
        frame (+x), with the two ends 0; None if there is none."""
        solved = self._solved_ctx
        if solved is None:
            return None
        F, ctx, orient = solved
        alpha_n, theta, kh, kv, h_water, v_sup, t_act, t_pas = ctx
        t_sup = [t_act[i] + t_pas[i] / F for i in range(len(t_act))]
        zs = self._march(slist, theta, alpha_n, kh, kv, F, h_water=h_water,
                         v_support=v_sup, t_support=t_sup)
        if zs is None:
            return None
        # The march mirrors x when ``orient`` is -1: a force +x there is -x
        # here. Z on the right face of slice i is E of boundary i+1.
        return [0.0] + [orient * z for z in zs[:-1]] + [0.0]

    def _interslice_shear(self, slist, E) -> list[float]:
        """X at the n+1 boundaries by eq. 6.82 in central differences
        (module docstring), each between the nearest sides at least one
        height of the line of thrust apart (``THRUST_HEIGHT_STENCIL``)."""
        b = self._boundaries(slist)
        n = len(b)
        r = self.thrust_ratio
        y_t = [yb + r * h for _x, yb, h in b]
        X = [0.0] * n
        for k in range(1, n - 1):
            h_t = r * b[k][2]
            lo, hi = k - 1, k + 1
            if THRUST_HEIGHT_STENCIL:
                while (b[hi][0] - b[lo][0] < h_t
                       and (lo > 0 or hi < n - 1)):
                    lo, hi = max(lo - 1, 0), min(hi + 1, n - 1)
            dx = b[hi][0] - b[lo][0]
            if abs(dx) <= 1e-12:
                continue
            X[k] = (E[k] * (y_t[hi] - y_t[lo]) / dx
                    + h_t * (E[hi] - E[lo]) / dx)
        return X

    # ------------------------------------------------------------------
    def _attempt(self, project, surface, slices, slist, first, omega,
                 limit, tol):
        """One damped iteration from Simplified Janbu (``first``):
        ``(result, converged, iterations, change, E, X)``. It stops at the
        first force balance with no root, or after ``limit`` steps."""
        n = len(slist)
        res = first
        E_good = self._horizontal_forces_of(first)
        X_used = [0.0] * (n + 1)
        change, it = math.inf, 0
        for it in range(1, limit + 1):
            if E_good is None:
                break
            target = self._interslice_shear(slist, E_good)
            trial = [a + omega * (b - a) for a, b in zip(X_used, target)]
            self._upward = [trial[i] - trial[i + 1] for i in range(n)]
            new = super().compute_fos(project, surface, slices)
            if new.fos is None or not new.converged:
                return res, False, it, change, E_good, X_used
            E_new = self._horizontal_forces(slist)
            if E_new is None:
                return res, False, it, change, E_good, X_used
            change = abs(new.fos - res.fos)
            res, E_good, X_used = new, E_new, trial
            again = self._interslice_shear(slist, E_good)
            scale = max(1.0, max(abs(x) for x in again))
            residual = max(abs(a - b) for a, b in zip(again, X_used)) / scale
            if TRACE is not None:
                TRACE.append((omega, it, new.fos, change, residual))
            if change <= tol and residual <= tol:
                return res, True, it, change, E_good, X_used
        return res, False, it, change, E_good, X_used

    def _horizontal_forces_of(self, result):
        """E of ``result``, the last surface this method solved."""
        return (self._horizontal_forces(list(result.slices))
                if result.slices is not None else None)

    def compute_fos(self, project: Project, surface: SurfaceProtocol,
                    slices: Slices) -> LEMResult:
        slist = list(slices)
        n = len(slist)
        self._upward = None
        first = super().compute_fos(project, surface, slices)
        if first.fos is None or not first.converged or n < 2:
            return first
        tol = max(float(self.tolerance), 1e-9)
        limit = max(int(self.max_iterations), MIN_OUTER_ITERATIONS)
        state = None
        total = 0
        for omega in RELAXATIONS:
            # every attempt starts from Simplified Janbu, solved again so
            # that the march context is the one of X = 0
            self._upward = None
            start = super().compute_fos(project, surface, slices)
            state = self._attempt(project, surface, slices, slist, start,
                                  omega, limit, tol)
            total += state[2]
            if state[1]:
                break
        res, converged, _it, change, E_good, X_used = state
        if not converged:
            res.converged = False
            if not res.error_message:
                res.set_error(msg.THRUST_LINE_NOT_CONVERGED,
                              REASON_THRUST_LINE_NOT_CONVERGED,
                              method=self.DISPLAY_NAME,
                              change=change, iterations=total)
        details = dict(res.details or {})
        details["thrust_ratio"] = self.thrust_ratio
        details["outer_iterations"] = total
        details["relaxation"] = omega
        # The interslice forces this procedure solved: the ratio X/E of
        # each boundary, which the interslice march of the interpretation
        # rebuilds the state from, in place of the family's tan(theta) = 0.
        if E_good is not None:
            big = 1e-9 * max(1.0, max(map(abs, E_good)))
            details["boundary_ratios"] = [
                (x / e if abs(e) > big else 0.0)
                for x, e in zip(X_used, E_good)]
        res.details = details
        self._upward = None
        return res
