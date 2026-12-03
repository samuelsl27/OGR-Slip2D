# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Lowe-Karafiath Method of Slices.

Reference: Lowe, J. & Karafiath, L. (1960). "Stability of earth dams
upon drawdown." Proc. 1st Pan-American Conf. on Soil Mechanics and
Foundation Engineering, Mexico City, Vol. 2, 537-552.  See also the
review by Abramson, Lee, Sharma & Boyce (2001), "Slope Stability and
Stabilization Methods", 2nd ed., Wiley.

The Lowe-Karafiath procedure is a **force-equilibrium** method (it does
NOT satisfy moment equilibrium). Its single defining assumption is the
inclination of the inter-slice resultant at every internal boundary k:

        θ_k = ½ · ( β_k + α_k )

where β_k is the inclination of the *ground surface* and α_k that of the
*slip surface* at the boundary ("at each vertical interslice boundary",
USACE 2003, EM 1110-2-1902 Sec. C-4a). Since v0.1.536 (D465) each is the
angle whose tangent is the average of the SLOPES of the two slices that
meet there, which reproduces the inclinations the reference publishes for
Ej_2 at every contact; from v0.1.223 (D222) it was the average of their
angles, and until then the boundary took the slice on its left. The
inter-slice force ratio is therefore prescribed directly,

        X_k / E_k = tan θ_k

with no scalar λ to iterate on. Because only force equilibrium is
enforced, the Factor of Safety follows from a single fixed-point
iteration of the horizontal force-balance equation.

v0.1.98 — everything except that one line now lives in
:class:`ogr_slip2d.methods.modified_swedish.PrescribedInclinationMethod`,
which Corps of Engineers #1 and #2 share. The recursion did not change:
it was already, term by term, the numerical solution published as
EM 1110-2-1902 equation C-19, and this move is what made that checkable
against the manual's own worked example.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import math

from ..slicer import Slices
from .base import register_method
from .modified_swedish import PrescribedInclinationMethod


@register_method
class LoweKarafiath(PrescribedInclinationMethod):
    METHOD_ID = "lowe_karafiath"
    DISPLAY_NAME = "Lowe-Karafiath"
    SATISFIES_FORCE = True
    SATISFIES_MOMENT = False

    # ------------------------------------------------------------------
    def _theta_angles(self, slices: Slices) -> list[float]:
        # Per slice; the family averages two slices at each boundary
        # (v0.1.223, D222), where Lowe and Karafiath place the assumption:
        # "at each vertical interslice boundary" (EM 1110-2-1902, C-4a).
        return [self._interslice_tan_theta_angle(s, 1.0) for s in slices]

    # ------------------------------------------------------------------
    def _boundary_inclinations(self, slices: Slices, theta) -> list[float]:
        # v0.1.536 (D465) -- at an interior boundary, ½·(α_k + β_k) with α_k
        # and β_k the averages of the base and ground SLOPES of the two slices
        # that meet there; the ends keep their slice's own. See
        # ``modified_swedish.THETA_FROM_SLOPE_AVERAGE``.
        from . import modified_swedish as ms
        if (not (ms.THETA_AT_BOUNDARY and ms.THETA_FROM_SLOPE_AVERAGE)
                or not theta):
            return super()._boundary_inclinations(slices, theta)
        return ([theta[0]]
                + [0.5 * (a + b) for a, b in ms.slope_average_angles(slices)]
                + [theta[-1]])

    # ------------------------------------------------------------------
    @staticmethod
    def _interslice_tan_theta_angle(s, slide_sign: float) -> float:
        """Lowe-Karafiath inter-slice inclination θ (radians) for slice
        ``s``: the average of the ground-surface and base inclinations,
        both in the normalised (slide-sign flipped) frame."""
        alpha = slide_sign * s.base_angle
        b = max(s.width, 1e-9)
        beta = slide_sign * math.atan2(s.top_y_right - s.top_y_left, b)
        return 0.5 * (alpha + beta)
