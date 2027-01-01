# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Force-equilibrium methods with a PRESCRIBED inter-slice inclination.

Three methods share one engine and differ in a single line: where the
inter-slice inclination θ comes from. The engine is the numerical
solution of the **Modified Swedish Method** as published by the U.S. Army
Corps of Engineers:

    USACE (2003). "Slope Stability", EM 1110-2-1902, Appendix C,
    equations C-19, C-20a-d and C-21 (the recursion), and Appendix G,
    equation G-16 (the base normal force). The original statement of the
    procedure is USACE (1970), EM 1110-2-1902, "Stability of Earth and
    Rock-Fill Dams".

    Z_{i+1} = Z_i + (C1 + C2 + C3 + C4) / n_α

    C1 = W · [ sin α − (tan φ'/F) · cos α ]
    C2 = (U_i − U_{i+1}) · [ cos α + (tan φ'/F) · sin α ]
    C3 = P · [ sin(α − β) − (tan φ'/F) · cos(α − β) ]
    C4 = − (c'·Δℓ − u·Δℓ·tan φ') / F
    n_α = cos(α − θ) + (tan φ'/F) · sin(α − θ)

This program marches with the geometry mirrored in x when the mass slides
towards −x (``orient`` below), which maps α → −α and θ → −θ; under that
mirror the four terms above are term-by-term identical to :meth:`_march`,
including the surface-water load C3, which is carried here as a vertical
part inside ``w_total`` and a horizontal part inside ``h_water`` (the two
decompositions are algebraically the same force).

Verified against the manual's own worked example: driving :meth:`_march`
with the twelve published slices of EM Figure G-9 reproduces the
published inter-slice force column within the rounding of the table and
gives F = 1.3435 against the published **1.35**. See
``tests/test_modified_swedish_v198.py``.

The θ assumptions, and where each one comes from:

    Lowe-Karafiath        θ_i = ½·(β_i + α_i)      varies per slice
    Corps of Engineers #1 θ   = chord of the slip surface   constant
    Corps of Engineers #2 θ_i = β_i                varies per slice

Each method defines θ per SLICE; the force on a boundary is inclined from
its two slices since v0.1.223 (D222; see ``THETA_AT_BOUNDARY``), which is
where the assumption places it ("at each vertical interslice boundary",
EM 1110-2-1902 Sec. C-4a): for Lowe-Karafiath, from the average of their
slopes since v0.1.536 (D465; see ``THETA_FROM_SLOPE_AVERAGE``).

References for the assumptions:

    Lowe, J. & Karafiath, L. (1960). "Stability of earth dams upon
    drawdown." Proc. 1st Pan-American Conf. on Soil Mechanics and
    Foundation Engineering, Mexico City, Vol. 2, 537-552.
    USACE (2003), EM 1110-2-1902, §C-4a, for the Corps assumption: "the
    side forces should be assumed to be parallel to the average
    embankment slope ... usually taken to be the slope of a straight line
    drawn between the crest and toe of the slope".

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from typing import Optional

from ogr_core.project import Project

from .. import messages as msg
from ..external_forces import (interslice_water_thrust,
                               seismic_vertical_load, slice_forces)
from ..slicer import Slices
from ..surface import SurfaceProtocol
from . import base
from .base import (
    REASON_FORCE_BALANCE_DIVERGED,
    REASON_NO_FORCE_BRACKET,
    REASON_NO_SLICES,
    LEMMethod,
    LEMResult,
    register_method,
    self_consistent_envelope,
)
from .bishop import BishopSimplified, driving_shear_forces

#: Accepted values of ``interslice_forces``.
EFFECTIVE_INTERSLICE = "effective"
TOTAL_INTERSLICE = "total"

# v0.1.222 (D220) -- the interslice ratios this family publishes are the
# ones its recursion solved with. ``details["boundary_ratios"]`` gave every
# interior boundary the tangent of the AVERAGE of the θ of its two slices,
# while ``_march`` inclines the force on that boundary at the θ of the slice
# on its left. With θ constant (Corps #1) the two are the same number bit
# for bit; with θ varying (Corps #2, Lowe-Karafiath) the interslice march of
# the interpretation (``postprocess.compute_interslice_state``) rebuilt a
# state that is not the method's: on the slope of
# ``test_support_normal_v1137`` its normals parted from the method's by 5.95
# and 2.79 (in units of max(1, |N|)) and it closed only to 2e-2 and 2e-3;
# with the solver's ratios it reproduces them to 1e-15. No factor reads the
# ratios. A module switch, like ``postprocess.SUPPORT_IN_MARCH``, so an A/B
# can rebuild the old ratios and a test can demand that they move (rule 7).
BOUNDARY_RATIOS_AS_SOLVED = True

# v0.1.223 (D222) -- the interslice force on a boundary is inclined at the
# average of the inclinations of the two slices that share it. Each method of
# the family defines theta per SLICE (``_theta_angles``), and until this
# version the recursion gave each boundary the theta of the slice on its
# LEFT in index order, which always runs left to right in x: the mirror of
# the march (``orient``) negates alpha and theta but keeps the order. Three
# things said that was wrong:
#
# * The definition. Lowe and Karafiath (1960) incline the interslice forces
#   at "the average of the inclinations of the slope (ground surface) and
#   shear surface at each vertical interslice boundary" (USACE 2003,
#   EM 1110-2-1902, Sec. C-4a); Duncan, Wright & Brandon (2014, Table 6.1)
#   say the inclination varies "depending on where the slice boundaries are
#   located", and their Fig. 6.14c draws the ground-slope variant of the
#   Corps assumption (Corps #2 here) the same way: "interslice force here is
#   parallel to average slope here". The inclination belongs to the vertical
#   section the force acts on. Taking the slice on one side evaluates it
#   half a slice away.
# * Symmetry. The same problem reflected about a vertical line gave another
#   factor: the slope of ``test_support_normal_v1137`` and its mirror image,
#   50 slices, Corps #2 1.923682 against 1.906777 (-0.88 %), Lowe-Karafiath
#   1.861010 against 1.859092 (-0.10 %); halving with every doubling of the
#   slices, as a one-sided evaluation does. The average is symmetric by
#   construction; measured, the two factors agree to 1e-10, the tolerance
#   of the root.
# * Accuracy. On a ground and a slip surface whose inclinations vary
#   smoothly the one-sided choice converges at first order in the slice
#   width (observed order 0.97 to 1.03 up to 1 600 slices, with the left
#   and the right one missing on opposite sides) and the average at second
#   order (observed 2.00), to the same limit: the Richardson extrapolation
#   of the old factors lands on the new ones.
#
# External check: the given circle of verification problem 27 (Malkawi,
# Hassan & Sarma 2001, published by the reference program and by XSTABL),
# where the two programs agree that Lowe-Karafiath equals Corps #1 and
# Corps #2 is 0.003 above it. With the average at each boundary OGR gives
# -0.0005 and +0.0023; with the left slice, -0.0020 and +0.0033 (see
# ``test_prescribed_theta_boundary_v1223``).
#
# Why the average of the two slices and not the geometry at the boundary
# (the tangent of a circle, the ground slope at that x): the slices are the
# geometry the method solves -- their chords carry its base angles and their
# tops its weights -- and on that polygon the inclination AT a boundary is
# undefined where two chords meet, the symmetric choice being their
# bisector, which is the average of the two angles. Both converge at second
# order to the same limit (measured); with a ground drawn as a polyline the
# exact one picks up the slope of whichever segment the boundary falls on.
# With theta constant (Corps #1) nothing moves by a bit. A module switch, so
# an A/B can rebuild the old factors and a test can demand that they move.
THETA_AT_BOUNDARY = True

# v0.1.224 (D223) -- Corps of Engineers #1 draws its line to the TOP of a
# tension crack. Its assumption is interpretation 1 of Duncan, Wright &
# Brandon (2014, Fig. 6.14a): a line joining the points where the failure
# surface meets the ground. A tension crack truncates the mass at its crest
# end, and the failure surface -- the slip surface and the crack -- reaches
# the ground at the top of the crack; the line was drawn to its BOTTOM, a
# point of the slip surface below the ground. On the given circle of
# verification problem 27 with its 11 ft crack, whose values the reference
# program and XSTABL publish with the same differences between methods
# (Corps #2 0.007 above Corps #1 dry and 0.006 wet, Lowe-Karafiath 0.010
# below), OGR gave +0.026 and +0.010: Corps #1 fell 1.3 % against the
# offset every other method of that model shares. To the top of the crack,
# +0.0066 / -0.0101 dry and +0.0060 / -0.0098 wet. An end with no crack is
# where the slip surface meets the ground -- which is not the end slice's
# own top when the surface leaves through a vertical face, the reason the
# crack is read from its wall -- and does not move by a bit. A module
# switch, so an A/B can rebuild the old line and a test can demand that it
# moves.
CHORD_TO_CRACK_TOP = True

# v0.1.653 (D581) -- the force balance is solved only in the sense the mass
# slides in, the ``slide_sign`` the method derives, publishes and hands to
# its supports. The recursion was marched in the two mirrors and the first
# one with a root of Z_n(F) gave the factor; where the method's own sense has
# no root, that was the factor of a mass sliding UPHILL, returned as
# converged and eligible as the minimum of a search.
#
# Two ways to get there, both measured:
#
# * A strong horizontal earthquake gives BOTH senses a root, and the sense
#   tried first won: the slope facing one way got its factor and its mirror
#   image the uphill one, which is larger. On a plane (the slope of Loukidis
#   et al. 2003, kh = 0.5) 2.65 where the closed form of the wedge is 1.10.
#   In a search those surfaces hid: on bank problem 62 (kh = 0.432, the
#   coefficient that leaves F = 1) the worst ones carried 3.3 to 4.6.
# * Total interslice forces under standing water leave the right sense with
#   no root. On the submerged slope of Duncan and Wright (2005) Fig. 6.27,
#   the circle of centre (50, 60) and radius 50 ft gave Corps #1 1.488,
#   where the same method with EFFECTIVE forces gives 1.832 and Spencer
#   1.755: a water thrust made to lie at theta invents a vertical load
#   (EM 1110-2-1902, 2003, G-8). That surface now says ``no_force_bracket``.
#
# A solution in the right sense has ``orient == -slide_sign`` (the march
# with ``orient`` +1 takes the strength towards -x), and it is the same root
# bit for bit: the mirror that is dropped never touched it. A module switch,
# so an A/B can rebuild the old factors and a test can demand that they move.
SOLVE_IN_SLIDE_SENSE = True

# v0.1.584 (D544) -- a user angle for the interslice forces of Corps of
# Engineers #1 (``AdvancedSettings.corps1_interslice_angle_deg``, OGR-Core
# 0.2.32), the same for every surface, in place of the chord. USACE EM
# 1110-2-1902 (2003) puts the side forces of the method "parallel to the
# average embankment slope" (C-4a), and its own worked example takes one
# angle for the whole embankment: 19.4 degrees (2.84:1), Appendix G, p. G-9,
# where F = 1.35. The value is the inclination of the embankment, positive,
# and it is mirrored with the direction of failure as the chord is: a mass
# sliding towards -x (``slide_sign`` +1, the embankment rising to the right)
# takes +theta, one sliding towards +x takes -theta. A module switch, so a
# test can demand that the setting moves the number (rule 7).
USER_ANGLE_FOR_CORPS1 = True

# v0.1.536 (D465) -- on an interior boundary, Lowe-Karafiath reads the ground
# and the slip surface as the AVERAGE OF THE SLOPES (the tangents) of the two
# slices that meet there: alpha_k = atan((tan a_a + tan a_b)/2) for the base
# chords, beta_k likewise for the tops, and theta_k = (alpha_k + beta_k)/2. It
# is the gradient of the geometry at the boundary read from its two sides --
# "the inclinations of the slope (ground surface) and shear surface at each
# vertical interslice boundary" (Lowe and Karafiath 1960, as restated in USACE
# 2003, EM 1110-2-1902 Sec. C-4a). Neither source says how to read a ground
# with a vertex inside a slice; this rule is what the reference's published
# table does, measured:
#
# * Ej_2 (the second worked example of the bank's manual 02, D201/D465): with
#   the average of the two slices' ANGLES (D222) the contacts next to the crest
#   left the published inclinations by up to -1.749 deg (contact 24) and the
#   others by up to 0.033 deg. With the average of the slopes, contacts 2 to 25
#   land within 4e-4 deg of the table, every one. The two averages differ
#   where the two slopes do: the tangent grows faster than the angle, so a
#   steep side counts for more than in the average of the angles.
# * A path that came close and is not it: the chord over the two slices, which
#   weights each slope by its slice's width. With equal widths it is the same
#   number; at contact 20, where the slices change from 1.047 to 1.0152 wide,
#   it misses by 0.012 deg, and the unweighted average does not.
# * What it does not do: the 3.1 kPa gap of sigma' near the crest (D201) is where
#   the published table itself does not close the slices' equilibrium, and it
#   stays; the factor moves from 0.706731 to 0.706737 (published 0.703504).
#
# NOT FOR CORPS #2, by decision of the owner (2026-12-03). The adversarial
# review of 0.1.536 found what that steepness does next to a dry vertical face
# of the ground inside a slice (the slicer cuts only at faces with water against
# them, D468; D474 is the cut at dry ones): the slice's top chord reads some
# 79 deg, the average of the tangents carries both of its boundaries to about
# 70 deg, and Corps #2, whose inclination IS the ground's, went from 2.310 to
# 4.796 on one circle of a slope with a dry 3 m step and lost another to the
# ceiling of its F grid. Lowe-Karafiath, which takes half of it from the base,
# moved +1.2 % and +0.3 % there. Corps #2 has no published inclinations to
# settle it, so it keeps the average of the angles of D222.
#
# v0.1.546 (D474) -- that steepness is gone at its root: a dry vertical face is
# a slice boundary (``slicer.DRY_FACE_CUTS``) and no top reads it. On the same
# two circles the steepest top is 23.20 deg, and Corps #2 gives 2.179571 and
# 2.934252 with the average of the angles against 2.180037 and 2.934918 with
# that of the slopes (+0.02 % both). Corps #2 still keeps D222's: that is the
# owner's decision to take, not a consequence of the cut.
#
# The free ends keep their end slice's own inclination, as since D222.
# Reflection symmetry holds by construction (both tangents change sign). Only
# with ``THETA_AT_BOUNDARY`` on; off, the left slice of v0.1.222. A module
# switch, so an A/B can rebuild the averages of v0.1.535 and a test can demand
# that the published inclination of contact 24 moves (rule 7).
THETA_FROM_SLOPE_AVERAGE = True


def slope_average_angles(slices):
    """``(alpha_k, beta_k)`` at each of the n-1 interior boundaries, in the
    true frame: the angles whose tangents are the averages of the base and
    of the top slopes of the two slices that meet there (v0.1.536, D465; see
    ``THETA_FROM_SLOPE_AVERAGE``)."""
    s = list(slices)
    out = []
    for a, b in zip(s, s[1:]):
        wa, wb = max(a.width, 1e-9), max(b.width, 1e-9)
        alpha = math.atan(0.5 * ((a.base_y_right - a.base_y_left) / wa
                                 + (b.base_y_right - b.base_y_left) / wb))
        beta = math.atan(0.5 * ((a.top_y_right - a.top_y_left) / wa
                                + (b.top_y_right - b.top_y_left) / wb))
        out.append((alpha, beta))
    return out


class SliceTheta(list):
    """The n per-slice inclinations, carrying the n+1 boundary inclinations
    the method settled on (v0.1.536, D465).

    The recursion takes per-slice angles and has :func:`boundary_theta` form
    the boundary ones; a rule that reads the geometry of two slices at once
    cannot be formed from the angles alone, so ``_force_balance`` hands the
    march this list, oriented like the angles. A plain list -- what the tests
    of the worked example pass -- keeps the average of D222."""

    def __init__(self, per_slice, boundary):
        super().__init__(per_slice)
        self.boundary = list(boundary)


def boundary_theta(theta):
    """The inclination of each of the n+1 slice boundaries, from the n
    per-slice values ``theta``: the average of the two slices of an
    interior boundary, and the end slice's own at the two free ends, where
    no force acts. With ``THETA_AT_BOUNDARY`` off, the slice on the LEFT of
    each boundary, as the recursion had it until v0.1.222.

    The one place the rule lives: the recursion (``_march``), the base
    normals (``_base_forces``) and the published ratios
    (``_boundary_ratios``) all read it, so what the interpretation shows is
    what was solved (D220). A negated ``theta`` -- the mirrored march --
    gives the negated inclinations exactly.

    v0.1.536 (D465) -- a :class:`SliceTheta` carries the boundaries its
    method settled on (``_boundary_inclinations``), and those are returned
    as they are: for Lowe-Karafiath, the average of the slopes."""
    if not theta:
        return []
    if not THETA_AT_BOUNDARY:
        return [theta[0]] + list(theta)
    # v0.1.536 (D465) -- the boundaries the method settled on, if it did.
    settled = getattr(theta, "boundary", None)
    if settled is not None:
        return list(settled)
    return ([theta[0]]
            + [0.5 * (a + b) for a, b in zip(theta, theta[1:])]
            + [theta[-1]])


# ======================================================================
class PrescribedInclinationMethod(LEMMethod):
    """Force equilibrium with θ fixed by a geometric rule, not solved for.

    Subclasses implement :meth:`_theta_angles` and nothing else.
    """

    SATISFIES_FORCE = True
    SATISFIES_MOMENT = False

    def __init__(self, *args,
                 interslice_forces: str = TOTAL_INTERSLICE,
                 **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # v0.1.98 — whether the resultant Z whose inclination is prescribed
        # is the EFFECTIVE inter-slice force (the water pressure on the
        # vertical faces separated out and applied as its own horizontal
        # load) or the TOTAL one. EM 1110-2-1902 §C-4a treats both as
        # legitimate and says the computed factor of safety differs
        # between them; its OWN worked example in Appendix G uses total
        # forces, and §G-5a says so.
        #
        # v0.1.144 — the default is TOTAL here as well, and deliberately
        # the SAME value ``MethodsSettings.interslice_forces`` carries.
        # Two defaults that disagree is the failure this project has paid
        # for three times over (the frozen method list of v0.1.78, the two
        # Auto Refine questions of D33): whoever instantiates the class
        # directly would silently get a different analysis from whoever
        # goes through ``build_method``. The reasoning for the value, and
        # what it costs, is in ``MethodsSettings.interslice_forces``.
        self.interslice_forces = (
            TOTAL_INTERSLICE if str(interslice_forces).strip().lower()
            == TOTAL_INTERSLICE else EFFECTIVE_INTERSLICE
        )
        # v0.1.584 (D544) -- see ``compute_fos``; +1 until a surface is
        # solved (the mass moving towards -x).
        self._slide_sign = 1.0
        # v0.1.590 (D544) -- the project of the surface being solved, for a
        # theta that reads the water standing on the slices (Corps of
        # Engineers #2, ``CORPS2_PONDED_TOP``). None until a surface is
        # solved.
        self._solving_project = None
        # v0.1.586 (D501) -- the marching context that solved the last
        # surface, ``(fos, ctx)``, kept by ``_force_balance`` for a subclass
        # that reads the interslice forces of its own solution (Janbu's
        # generalized procedure).
        self._solved_ctx = None

    # ------------------------------------------------------------------
    def _known_vertical_loads(self, n: int):
        """Known UPWARD forces on each of the ``n`` slices besides their
        loads and supports, or None. None here, which leaves the family bit
        for bit; Janbu's generalized procedure gives the net vertical
        interslice force of each slice, X_left - X_right (v0.1.586, D501).
        Vertical, so the mirror of the march (in x) does not touch them."""
        return None

    # ------------------------------------------------------------------
    def _theta_angles(self, slices: Slices) -> list[float]:
        """θ for each slice, in radians and in the TRUE (unmirrored) frame.

        The one thing that distinguishes the methods of this family.
        """
        raise NotImplementedError

    # ------------------------------------------------------------------
    def _boundary_inclinations(self, slices: Slices, theta) -> list[float]:
        """The n+1 boundary inclinations, in the true frame, from the slices
        and their per-slice ``theta``: :func:`boundary_theta` here, and the
        slope-average rule in Lowe-Karafiath (v0.1.536, D465). Read by the recursion, the base forces and
        the published ratios alike, so all three see one rule (D220)."""
        return boundary_theta(theta)

    # ------------------------------------------------------------------
    @self_consistent_envelope
    def compute_fos(
        self, project: Project, surface: SurfaceProtocol, slices: Slices,
    ) -> LEMResult:
        # A surface with no shear strength anywhere has F = 0 exactly and
        # no iteration to run; see LEMMethod.NO_SHEAR_STRENGTH_NOTE for why
        # this is answered here rather than left to the arithmetic.
        strengthless = self._no_shear_strength_result(surface, slices)
        if strengthless is not None:
            return strengthless

        if not slices.slices:
            return LEMResult(
                fos=None, converged=False, iterations=0,
                method_id=self.METHOD_ID, surface=surface, slices=slices,
                **msg.failure(msg.NO_SLICES),
                reason=REASON_NO_SLICES,
            )

        kh = project.seismic.kh if project.seismic.enabled else 0.0
        kv = project.seismic.kv if project.seismic.enabled else 0.0

        # Detect sliding direction from the raw driving moment so the
        # up-slope side is consistently positive (same convention as the
        # rigorous methods).
        driving_raw = sum(
            seismic_vertical_load(s, kv) * math.sin(s.base_angle)
            for s in slices
        )
        slide_sign = 1.0 if driving_raw >= 0 else -1.0
        # v0.1.584 (D544) -- the sense of this surface, for an angle that is
        # not read from its geometry (the user angle of Corps of Engineers
        # #1). Set here, before ``_force_balance`` and ``_boundary_ratios``
        # ask ``_theta_angles``; a method solves one surface at a time.
        self._slide_sign = slide_sign
        # v0.1.590 (D544) -- and its project, for the same reason.
        self._solving_project = project

        # v0.1.61 — a method that PRESCRIBES the inter-slice inclination
        # cannot be fed a total inter-slice force without saying so: the
        # water part of it is horizontal, and forcing a resultant
        # dominated by it to lie at θ invents a large vertical component.
        # Separating it is what makes Z the EFFECTIVE force; leaving it in
        # is what makes Z the total one. See ``interslice_water_thrust``
        # and EM 1110-2-1902 §C-4a.
        face_thrust = (
            interslice_water_thrust(project, slices)
            if self.interslice_forces == EFFECTIVE_INTERSLICE else None
        )

        # v0.1.64 — supports, as an external force on each slice.
        from ..support_integration import (resolve_support_terms,
                                           support_failure_details,
                                           support_forces,
                                           support_moments,
                                           support_normal_load)
        sup = resolve_support_terms(project, surface, slices, slide_sign)

        fos, converged, iters, ctx = self._force_balance(
            slices, kh, kv, slide_sign, face_thrust, sup,
        )

        if fos is None or not (math.isfinite(fos) and fos > 0):
            return LEMResult(
                fos=None, converged=False, iterations=iters,
                method_id=self.METHOD_ID, surface=surface, slices=slices,
                **msg.failure(msg.FORCE_BALANCE_DIVERGED,
                              method=self.DISPLAY_NAME),
                reason=REASON_FORCE_BALANCE_DIVERGED,
            )

        floored: list[int] = []
        normals, _mobilised, strengths = self._base_forces(
            list(slices), ctx, fos, floored_out=floored)
        reversal = self._thrust_reversal(list(slices), ctx, fos)
        # v0.1.107 - ``base_shear_force`` is the DRIVING force in every
        # method now. This one used to publish the MOBILISED shear there,
        # which is a factor of the safety factor away and was 2.58 against
        # 41.0 on the same slice - under an interface row that reads
        # "Driving shear W*sin(alpha)". The mobilised shear is not lost:
        # it is exactly ``base_shear_strength / fos``, which is what the
        # interpretation window already divides for its own row.
        driving = driving_shear_forces(slices, kh, kv, slide_sign)

        return LEMResult(
            fos=fos,
            converged=converged,
            iterations=iters,
            method_id=self.METHOD_ID, surface=surface, slices=slices,
            # v0.1.152 (D56) - sin bracket, ``_force_balance`` devuelve el
            # F muestreado de menor residuo. Es un valor de reserva, no una
            # solucion, y hasta ahora salia con ``converged=False`` y sin
            # una palabra que lo dijera: sobre una masa simetrica los tres
            # metodos de inclinacion prescrita respondian 5.0 -el TECHO de
            # su propia rejilla- con el motivo vacio.
            **({} if converged else
               msg.failure(msg.NO_FORCE_BRACKET, method=self.DISPLAY_NAME)),
            reason="" if converged else REASON_NO_FORCE_BRACKET,
            base_normal_force=normals,
            base_shear_force=driving,
            base_shear_strength=strengths,
            details=support_failure_details(sup, {
                "boundary_ratios": self._boundary_ratios(slices),
                "interslice_forces": self.interslice_forces,
                "thrust_reversal": reversal,
                # v0.1.189 (D112). ``slide_sign`` is what this method
                # derived and what it handed to the support resolution and
                # to ``driving_shear_forces``. There is deliberately NO
                # ``m_alpha_sign``, and the reason is a sign trap that runs
                # the other way from the obvious one: with
                # ``alpha_n = orient*a`` and ``theta_n = orient*t``, the
                # denominator ``_march`` forms is, back in the true frame,
                #
                #     D = cos(a - t) - orient*(tan phi/F)*sin(a - t)
                #
                # because this family writes a MINUS where Bishop writes a
                # plus. So ``cos a + s*sin a*tan phi/F`` is not a quantity
                # this family forms for ANY ``s``: writing ``slide_sign``
                # there would be false, and writing ``orient`` would be
                # false the other way round. The march orientation itself
                # is reported and not written; see the changelog.
                "slide_sign": slide_sign,
                # v0.1.191 (D167) -- the vertical seismic coefficient IS
                # published: the Tensile Stress Check runs on this family
                # too, and loads each base with the ``kv`` handed to
                # ``slice_forces`` here (read by ``checks._applied_kv``).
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
                # slice, at this method's F (its tangential part enters the
                # recursion through ``k0`` mobilised the same way), and its
                # moment about the base midpoint: read by the interslice
                # march.
                "support_force": support_forces(sup, slices, slide_sign, fos),
                "support_moment": support_moments(sup, slices),
                "solved_base_normal": list(normals),
                # v0.1.213 (D84) -- see ``_zero_strength_slices``.
                "zero_strength_slices": self._zero_strength_slices(
                    list(slices), ctx),
                # v0.1.560 (D536) -- see ``base.strength_is_negative``.
                "tension_floor": self.zero_strength_in_tension,
                "tension_zero_strength": sorted(floored),
            }),
        )

    # ------------------------------------------------------------------
    def _zero_strength_slices(self, slist, ctx) -> list[int]:
        """The slices ``_march`` linearised at a clipped estimate that left
        them with no strength (v0.1.213, D84; see
        ``BishopSimplified._zero_strength``).

        Counted here once, not inside ``_march``, which runs dozens of times
        per surface: its estimate does not depend on F, so every march of a
        surface clips the same slices. The expression is the one in
        ``_march``, term for term, with the same loads from ``ctx``.
        """
        if ctx is None:
            return []
        alpha_n, _theta, kh, kv, _h_water, v_sup, _t_act, _t_pas = ctx
        out: list[int] = []
        for i, s in enumerate(slist):
            W_eff = slice_forces(s, kh, kv).w_total - v_sup[i]
            l = s.base_length
            raw = W_eff * math.cos(alpha_n[i]) - s.pore_pressure * l
            imposed = self._imposed_stress(i)
            if imposed is not None:
                raw = imposed
            if raw >= 0.0:
                continue
            c_loc, tan_phi = BishopSimplified._local_c_phi(
                s, s.material, max(0.0, raw) / (
                    1.0 if imposed is not None else max(l, 1e-9)))
            if BishopSimplified._zero_strength(s, raw, c_loc, tan_phi):
                out.append(i)
        return out

    # ------------------------------------------------------------------
    def _boundary_ratios(self, slices: Slices) -> list[float]:
        """tan θ at each of the n+1 slice boundaries, in the raw frame.

        The inclination :meth:`_march` gave each boundary
        (:meth:`_boundary_inclinations`; since v0.1.536, D465, the average of
        the slopes for Lowe-Karafiath): since v0.1.223 (D222) the
        average of its two slices, which is also what this published until v0.1.221,
        while the recursion took the slice on the left (D220 made the
        publication follow the recursion; D222 moved the recursion). The
        mirror of the march (``orient``) negates α and θ but keeps the
        order of the slices, so the rule is the same in both senses. The
        free ends carry no force and take their end slice's θ. See
        ``BOUNDARY_RATIOS_AS_SOLVED``.
        """
        th = self._theta_angles(slices)
        if not th:
            return []
        if BOUNDARY_RATIOS_AS_SOLVED:
            # v0.1.536 (D465) -- the method's own boundary rule.
            return [math.tan(t)
                    for t in self._boundary_inclinations(slices, th)]
        out = [math.tan(th[0])]
        for i in range(len(th) - 1):
            out.append(math.tan(0.5 * (th[i] + th[i + 1])))
        out.append(math.tan(th[-1]))
        return out

    # ==================================================================
    def _march(self, slices_list, theta, alpha_n, kh, kv, F: float,
               h_water=None, v_support=None, t_support=None, floored=None):
        """The inter-slice resultant ``Z`` on the right face of every slice.

        Each slice carries a resultant inter-slice force ``Z_i`` on its
        right face, inclined to the horizontal at the angle ``θ_{i+1}`` of
        that boundary, and receives ``Z_{i-1}`` on its left face at the
        angle ``θ_i`` of its left boundary (``boundary_theta``: the n
        per-slice angles ``theta`` give the n+1 boundary ones, v0.1.223,
        D222). Eliminating the base normal ``N`` and the mobilised
        shear ``S = [c·l + (N − u·l)·tanφ]/F`` from the two force
        equilibrium equations of the slice gives the linear recursion

            Z_i = ( Z_{i-1}·D⁻ + const_i ) / D_i

        with
            a       = tanφ / F
            D_i     = cos(α_i − θ_{i+1}) − a·sin(α_i − θ_{i+1})
            D⁻      = cos(α_i − θ_i)     − a·sin(α_i − θ_i)
            const_i = (kh·W − k0·cosα)(cosα − a·sinα)
                      − (W + k0·sinα)(sinα + a·cosα)
            k0      = (c·l − u·l·tanφ) / F

        v0.1.115 — ``t_support`` is a reinforcement force ALONG THE BASE, in
        the sense that resists sliding, already mobilised. It enters through
        ``k0`` and that is exact rather than an analogy: the mobilised shear
        of this recursion is ``S/F = k0 + N·a``, so a resisting tangential
        force ``T`` is literally ``k0 + T``. The caller decides what to pass
        — ``T_S`` for an ACTIVE support, ``T_S/F`` for a PASSIVE one — which
        is the whole of the Active/Passive distinction in a method that never
        forms a ratio to move a term across.

        Until v0.1.114 the support arrived instead as a Cartesian force in
        ``h_water``/``v_support``, whole. For an ACTIVE support that is the
        same statement — ``k0 += T`` changes ``const_i`` by exactly ``−T``,
        and so does the Cartesian pair that represents the same tangential
        force — which is why the Active answers of this family do not move a
        digit in v0.1.115. What a Cartesian load cannot express is a PASSIVE
        support, because ``T/F`` is not a load: it is a resistance that
        develops only as far as the rest of the slope mobilises. That is why
        all three methods of this family answered the same number for both
        settings until now.

        ``D⁻`` is what generalises EM 1110-2-1902 equation C-19 from a
        constant θ to one that varies from slice to slice: with θ constant
        ``D⁻ = D_i`` and the recursion collapses to the manual's
        ``Z_{i+1} = Z_i + (…)/n_α`` exactly.

        Both free ends require Z = 0; starting from ``Z_0 = 0`` the
        residual ``Z_n`` is driven to zero by the correct ``F``.

        Returns ``None`` when the march hits an inadmissible state.

        v0.1.560 (D536) -- a slice whose base strength at the state of the
        march would be negative is marched with no soil shear on its base
        (the method's ``zero_strength_in_tension``); its index goes into
        ``floored`` when the caller passes a list.
        """
        Z = 0.0
        out: list[float] = []
        # v0.1.223 (D222) -- the inclination of each BOUNDARY: the force on
        # the left face of slice i is the one boundary i carries, and the
        # force on its right face the one boundary i+1 carries.
        theta_b = boundary_theta(theta)
        if h_water is None:
            h_water = [0.0] * len(slices_list)
        if v_support is None:
            v_support = [0.0] * len(slices_list)
        if t_support is None:
            t_support = [0.0] * len(slices_list)

        for i, (s, alpha, hw, vs, ts) in enumerate(zip(
                slices_list, alpha_n, h_water, v_support, t_support)):
            theta_prev, th = theta_b[i], theta_b[i + 1]
            # v0.1.61 — the ponded water rides in the vertical term (it is
            # a load the base has to carry) and its horizontal thrust joins
            # the seismic force in the horizontal slot. This is a
            # force-equilibrium method, so the point of application does
            # not enter: only the resultant does.
            # v0.1.64 — the support's vertical component joins the load
            # the base carries (``f_v`` is +y, ``W_eff`` is +down), so the
            # friction it mobilises comes out of the recursion itself.
            fx = slice_forces(s, kh, kv)
            W_eff = fx.w_total - vs
            l = s.base_length
            u = s.pore_pressure

            sigma_est = max(0.0, W_eff * math.cos(alpha) - u * l) / max(l, 1e-9)
            # v0.1.213 (D84) -- or where the method's own solution put this
            # base; see ``base.self_consistent_envelope``.
            imposed = self._imposed_stress(i)
            if imposed is not None:
                sigma_est = max(0.0, imposed)
            c_loc, tan_phi = BishopSimplified._local_c_phi(
                s, s.material, sigma_est
            )

            a = tan_phi / F
            ca, sa = math.cos(alpha), math.sin(alpha)
            k0 = (c_loc * l - u * l * tan_phi) / F
            # The reinforcement, already mobilised: see the note above on why
            # a base-tangential force is exactly an addition to ``k0``.
            if ts:
                k0 += ts

            D_i = math.cos(alpha - th) - a * math.sin(alpha - th)
            D_prev = math.cos(alpha - theta_prev) - a * math.sin(alpha - theta_prev)
            # Admissibility: the base term must stay positive (analogous
            # to Bishop's mα > 0). When F is small, tanφ/F grows and this
            # denominator can vanish or flip sign, producing a pole in
            # Z(F) and a *spurious* low-F root. Reject those states so the
            # only sign change left in the residual is the physical one.
            if D_i <= 1e-6 or D_prev <= 1e-6:
                return None

            # v0.1.214 (D170) -- the seismic force from ``slice_forces``,
            # ``kh·W`` on the static weight, and not written out here: this
            # was ``kh·W·(1 − kv)``, the last copy of a coupling the
            # pseudo-static formulation does not have.
            const_i = (
                (fx.h_seismic + hw - k0 * ca) * (ca - a * sa)
                - (W_eff + k0 * sa) * (sa + a * ca)
            )
            Z_new = (Z * D_prev + const_i) / D_i
            # v0.1.560 (D536) -- a base whose strength at this state would be
            # negative resists nothing: the slice is solved again with no
            # soil shear on its base (the reinforcement's tangential force,
            # which is not soil strength, stays). The base normal is the one
            # ``_base_forces`` reads, from the vertical equilibrium with the
            # full strength. See ``base.strength_is_negative``.
            if self.zero_strength_in_tension:
                den = ca - a * sa
                N = (W_eff + Z_new * math.sin(th) - Z * math.sin(theta_prev)
                     + k0 * sa) / (den if abs(den) > 1e-9 else 1e-9)
                if base.strength_is_negative(
                        c_loc, tan_phi, N, u, l,
                        self.zero_strength_in_tension):
                    k0 = ts or 0.0
                    c0, s0 = math.cos(alpha - th), math.cos(alpha - theta_prev)
                    if c0 <= 1e-6 or s0 <= 1e-6:
                        return None
                    const_i = ((fx.h_seismic + hw - k0 * ca) * ca
                               - (W_eff + k0 * sa) * sa)
                    Z_new = (Z * s0 + const_i) / c0
                    if floored is not None:
                        floored.append(i)
            Z = Z_new
            out.append(Z)

        return out

    # ------------------------------------------------------------------
    def _z_end(self, slices_list, theta, alpha_n, kh, kv, F: float,
               h_water=None, v_support=None, t_support=None) -> float:
        """Residual inter-slice force left at the down-slope free end.

        Thin wrapper over :meth:`_march`; kept as its own name because it
        is what the root finder reads and what the validation tests drive.
        """
        zs = self._march(slices_list, theta, alpha_n, kh, kv, F,
                         h_water=h_water, v_support=v_support,
                         t_support=t_support)
        return math.nan if zs is None else zs[-1]

    # ==================================================================
    def _thrust_reversal(self, slist, ctx, F: float) -> float:
        """How far the inter-slice thrust turns against its own sense.

        ``0`` when every interior boundary pushes the same way, ``1`` when
        the largest reversed force is as large as the largest force of the
        dominant sense. It is a DIAGNOSTIC published in ``details``, not a
        veto — what it is for is written below.

        WHY IT EXISTS. On the submerged slope of Duncan and Wright (2005)
        figure 6.27, analysed with TOTAL inter-slice forces and the water
        60 ft above the crest, Lowe-Karafiath converged — ``converged =
        True``, no warning — to F = 0.220 where every other method says
        1.60. v0.1.653 (D581) found what that root was: the one of the mass
        sliding UPHILL, which is no longer solved for
        (``SOLVE_IN_SLIDE_SENSE``). The diagnostic stays, for the roots of
        the right sense. The residual there was
        a genuine zero (|Z_n|/max|Z_i| = 9e-12), so it is not a pole the
        admissibility guard in :meth:`_march` could have caught, and the
        net thrust is compressive, so the criterion Spencer and GLE use
        (:func:`ogr_slip2d.interslice.thrust_is_admissible`) does not catch
        it either: both were measured before this one and both are blind
        here. What WAS visible is that the thrust reversed along the
        surface: 23 of 49 boundaries pushed the opposite way, the largest of
        them 28 % of the peak, where every root that reproduces a published
        factor of safety stays under 2.2 %.

        Reference:
            Ching, R.K.H. & Fredlund, D.G. (1983). "Some difficulties
            associated with the limit equilibrium method of slices." Can.
            Geotech. J. 20(4), 661-672 — on multiple and spurious roots of
            the limit-equilibrium system and on rejecting them by the sign
            of the inter-slice forces.

        SIGN-AGNOSTIC ON PURPOSE. ``Z`` comes out of a march whose
        orientation follows the sense of sliding, and the mirrored
        one negates it, so "compression is negative" is a property of the
        march and not of the soil. Measuring the reversal against the
        DOMINANT sense of the same march is what keeps a legitimate
        solution from reading as fully reversed merely because it was
        marched from the other end — the failure ``prepare_rows`` documents
        for the GLE recursion, where it put all 39 boundaries of
        verification problem 26 in false tension.

        Costs one extra march per surface, against the sixteen-plus the
        root finder already spends and the one :meth:`_base_forces` spends:
        about 1 %.
        """
        if ctx is None or not slist:
            return 0.0
        alpha_n, theta, kh, kv, h_water, v_sup, t_act, t_pas = ctx
        t_sup = [t_act[i] + t_pas[i] / F for i in range(len(t_act))]
        zs = self._march(slist, theta, alpha_n, kh, kv, F,
                         h_water=h_water, v_support=v_sup, t_support=t_sup)
        # The last entry is the closure residual, driven to zero by F; it
        # is not a boundary force and must not set the scale.
        interior = zs[:-1] if zs else []
        if not interior:
            return 0.0
        peak = max(abs(z) for z in interior)
        if peak <= 0.0:
            return 0.0
        dominant = 1.0 if math.fsum(interior) >= 0.0 else -1.0
        return max(0.0, max(-dominant * z for z in interior)) / peak

    # ==================================================================
    def _base_forces(self, slist, ctx, F: float, floored_out=None):
        """Per-slice base normal, mobilised shear and available strength.

        The base normal comes from the VERTICAL equilibrium of the slice
        alone, which is EM 1110-2-1902 equation G-16:

            N = [ W + P·cosβ − ΔZ_v − ((c'Δℓ − u·Δℓ·tanφ')/F)·sinα ]
                / [ cosα + (tanφ'·sinα)/F ]

        with ``ΔZ_v = Z_i·sinθ_{i+1} − Z_{i-1}·sinθ_i`` the net vertical
        component of the two inter-slice forces, each at the angle of its
        boundary (``boundary_theta``, v0.1.223). Horizontal loads —
        seismic, water thrust, the horizontal part of a surface water
        load — do not appear, because they have no vertical component.

        Validated against the manual's own published column: EM Figure
        G-7b lists N for the twelve slices of its worked example and this
        expression reproduces it within the rounding of the table.

        v0.1.107 - the MIDDLE value is the mobilised shear and no longer
        travels to ``LEMResult.base_shear_force``, which is the driving force
        in every method now. It is kept because it is the quantity the
        recursion solved for, and it is reachable from outside as
        ``base_shear_strength / fos``.

        **Why this matters beyond reporting.** Until v0.1.98 only Bishop
        and Ordinary filled the base normal, and ``rapid_drawdown._stage1_
        state`` reads it to recover the stage-1 consolidation state. With
        an empty list the two-stage drawdown applied undrained strength to
        ZERO slices and silently degraded to a re-run of stage 1.
        """
        if ctx is None:
            return [], [], []
        alpha_n, theta, kh, kv, h_water, v_sup, t_act, t_pas = ctx
        t_sup = [t_act[i] + t_pas[i] / F for i in range(len(t_act))]
        # v0.1.560 (D536) -- and the slices the march solved with no soil
        # shear on the base, which keep it here: their N, their mobilised
        # shear and their strength are those of that state.
        floored: list[int] = []
        zs = self._march(slist, theta, alpha_n, kh, kv, F,
                         h_water=h_water, v_support=v_sup,
                         t_support=t_sup, floored=floored)
        if zs is None:
            return [], [], []
        if floored_out is not None:
            floored_out.extend(floored)
        no_shear = set(floored)

        normals: list[float] = []
        shears: list[float] = []
        strengths: list[float] = []
        z_prev = 0.0
        # v0.1.223 (D222) -- the boundary inclinations ``_march`` used.
        theta_b = boundary_theta(theta)
        for i, s in enumerate(slist):
            alpha = alpha_n[i]
            th_prev, th = theta_b[i], theta_b[i + 1]
            W_eff = slice_forces(s, kh, kv).w_total - v_sup[i]
            l = max(s.base_length, 1e-9)
            u = s.pore_pressure
            sigma_est = max(0.0, W_eff * math.cos(alpha) - u * l) / l
            imposed = self._imposed_stress(i)       # v0.1.213 (D84)
            if imposed is not None:
                sigma_est = max(0.0, imposed)
            c_loc, tan_phi = BishopSimplified._local_c_phi(
                s, s.material, sigma_est)
            a = tan_phi / F
            ca, sa = math.cos(alpha), math.sin(alpha)
            k0 = (c_loc * l - u * l * tan_phi) / F
            # The reinforcement, already mobilised: see the note above on why
            # a base-tangential force is exactly an addition to ``k0``.
            if t_sup[i]:
                k0 += t_sup[i]
            if i in no_shear:
                a, k0 = 0.0, t_sup[i] or 0.0
            dz_v = zs[i] * math.sin(th) - z_prev * math.sin(th_prev)
            den = ca - a * sa
            N = (W_eff + dz_v + k0 * sa) / (den if abs(den) > 1e-9 else 1e-9)

            # Reported with its sign, exactly as Bishop does since
            # v0.1.96: clamping σ' at zero hands a base in tension the
            # full cohesion.
            sigma_eff = N / l - u
            c_rep, tan_phi_rep = BishopSimplified._local_c_phi(
                s, s.material, sigma_eff)
            tau = max(0.0, c_rep + sigma_eff * tan_phi_rep)
            normals.append(N)
            if i in no_shear:
                shears.append(0.0)
                strengths.append(0.0)
                z_prev = zs[i]
                continue
            # The shear force that force equilibrium actually mobilises,
            # S = [c·l + (N − u·l)·tanφ]/F, and not the driving W·sinα
            # Bishop reports: for a force method this is the quantity
            # the recursion solved for.
            shears.append((c_rep * l + (N - u * l) * tan_phi_rep) / F)
            strengths.append(tau * l)
            z_prev = zs[i]
        return normals, shears, strengths

    # ==================================================================
    def _force_balance(
        self, slices: Slices, kh: float, kv: float, slide_sign: float,
        face_thrust=None, sup=None,
    ):
        """Root-find the Factor of Safety such that the inter-slice force
        recursion closes (``Z_n = 0``).

        The recursion uses the *true* signed base angles (the slide-sign
        flip used by the moment methods would destroy the active/passive
        structure the force recursion relies on), mirrored in x when the
        mass slides towards +x. Only the mirror of ``slide_sign`` is
        marched: the other one answers for a mass sliding uphill
        (``SOLVE_IN_SLIDE_SENSE``, v0.1.653, D581; until then both were
        tried and the first with a root was used).

        Returns ``(fos, converged, iterations, ctx)``, where ``ctx`` is the
        marching context that solved it, so the base forces can be
        recovered without guessing it again.
        """
        slist = list(slices)
        if not slist:
            return math.nan, False, 0, None
        ft = face_thrust if face_thrust else [0.0] * (len(slist) + 1)
        theta_true = self._theta_angles(slices)
        # v0.1.536 (D465) -- settled once, mirrored with the angles below.
        theta_b_true = self._boundary_inclinations(slices, theta_true)

        grid = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0,
                1.2, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]
        total_iters = 0
        best_fallback = None  # (|residual|, F, ctx)

        sense = -1.0 if slide_sign >= 0.0 else 1.0
        for orient in ((sense,) if SOLVE_IN_SLIDE_SENSE else (1.0, -1.0)):
            alpha_n = [orient * s.base_angle for s in slist]
            theta = SliceTheta([orient * t for t in theta_true],
                               [orient * t for t in theta_b_true])
            # v0.1.61 — ``orient`` mirrors the geometry in x, so a
            # horizontal force signed in the true +x direction flips with
            # it. The seismic term needs no such factor because it is
            # already expressed as a magnitude along the marching sense.
            # Each slice also receives the NET water thrust of its two
            # vertical faces: the left face pushes it towards +x, the
            # right face towards −x.
            # v0.1.64 — the support's horizontal component is signed in
            # the true +x direction, exactly like the water thrust, so it
            # takes the same ``orient`` mirror.
            # v0.1.115 — and it is the NORMAL part only. The tangential part
            # is not a Cartesian load on the slice: it is reinforcement on
            # the base, so it goes to ``t_support`` and thence to ``k0``.
            has_sup = sup is not None and sup.present
            h_water = [
                orient * (slice_forces(s, kh, kv).h_water
                          + ft[i] - ft[i + 1]
                          + (sup.nf_h[i] if has_sup else 0.0))
                for i, s in enumerate(slist)
            ]
            v_sup = [(sup.nf_v[i] if has_sup else 0.0)
                     for i in range(len(slist))]
            # v0.1.586 (D501) -- see ``_known_vertical_loads``
            known = self._known_vertical_loads(len(slist))
            if known is not None:
                v_sup = [v_sup[i] + known[i] for i in range(len(slist))]
            # ACTIVE at face value, PASSIVE divided by the factor of safety.
            # The two are the reference's Eqn. 2 and Eqn. 4: ``F = R/(D − T)``
            # is ``D − T = R/F``, and ``F = (R+T)/D`` is ``D = R/F + T/F``,
            # so the only difference is whether the reinforcement is factored
            # alongside the soil strength. Duncan and Wright (2005) call them
            # Method A and Method B.
            t_act = [(sup.t_active[i] if has_sup else 0.0)
                     for i in range(len(slist))]
            t_pas = [(sup.t_passive[i] if has_sup else 0.0)
                     for i in range(len(slist))]
            ctx = (alpha_n, theta, kh, kv, h_water, v_sup, t_act, t_pas)

            def residual(F, alpha_n=alpha_n, theta=theta, hw=h_water,
                         vs=v_sup, ta=t_act, tp=t_pas):
                ts = [ta[i] + tp[i] / F for i in range(len(ta))]
                return self._z_end(slist, theta, alpha_n, kh, kv, F,
                                   h_water=hw, v_support=vs, t_support=ts)

            samples = []
            for F in grid:
                r = residual(F)
                if math.isfinite(r):
                    samples.append((F, r))
            total_iters += len(samples)
            if len(samples) < 2:
                continue

            # Track a global fallback (smallest |residual|).
            F_b, r_b = min(samples, key=lambda t: abs(t[1]))
            if best_fallback is None or abs(r_b) < best_fallback[0]:
                best_fallback = (abs(r_b), F_b, ctx, orient)

            bracket = None
            for i in range(len(samples) - 1):
                if samples[i][1] * samples[i + 1][1] < 0:
                    bracket = (samples[i], samples[i + 1])
                    break
            if bracket is None:
                continue

            (F_lo, r_lo), (F_hi, r_hi) = bracket
            F_mid = 0.5 * (F_lo + F_hi)
            converged = False
            for _ in range(max(self.max_iterations, 60)):
                total_iters += 1
                if abs(r_hi - r_lo) > 1e-15:
                    F_mid = F_hi - r_hi * (F_hi - F_lo) / (r_hi - r_lo)
                if not (min(F_lo, F_hi) <= F_mid <= max(F_lo, F_hi)):
                    F_mid = 0.5 * (F_lo + F_hi)
                r_mid = residual(F_mid)
                if not math.isfinite(r_mid):
                    F_mid = 0.5 * (F_lo + F_hi)
                    r_mid = residual(F_mid)
                    if not math.isfinite(r_mid):
                        break
                if abs(r_mid) < 1e-6 or abs(F_hi - F_lo) < self.tolerance:
                    converged = True
                    break
                if r_lo * r_mid < 0:
                    F_hi, r_hi = F_mid, r_mid
                else:
                    F_lo, r_lo = F_mid, r_mid
            self._solved_ctx = (F_mid, ctx, orient)    # v0.1.586 (D501)
            return F_mid, converged, total_iters, ctx

        # No bracket — return nearest-residual F.
        if best_fallback is not None:
            self._solved_ctx = (best_fallback[1], best_fallback[2],
                                best_fallback[3])
            return best_fallback[1], False, total_iters, best_fallback[2]
        return math.nan, False, total_iters, None


# ======================================================================
def _ground_angle(s) -> float:
    """Inclination of the ground surface over slice ``s`` (radians)."""
    return math.atan2(s.top_y_right - s.top_y_left, max(s.width, 1e-9))


#: v0.1.590 (D544, cause H2) -- the "ground surface at the top of the
#: slice" of Corps of Engineers #2 is, where water stands on the slope, the
#: free surface of that water: the top of each slice is max(ground, ponded
#: level) at both of its sides. The side forces of this family are TOTAL by
#: default, and under a reservoir the total force on a vertical side is
#: mostly the water's, which is horizontal; inclining it with the
#: submerged ground invents a vertical component that the base then has to
#: carry (the same mechanism EM 1110-2-1902, 2003, G-8 names for the
#: Modified Swedish method with inclined total side forces). The water
#: surface makes the submerged boundaries horizontal and leaves every dry
#: one bit for bit. The convention of the reference's results: on its
#: circle of bank problem 099_3 (Duncan-Wright-Wong with this method, the
#: reservoir at 285 ft on nearly the whole upstream face in stage 1) the
#: undrained strength of every slice of stage 2 is the reference's to the
#: tenth of a kPa, and its final inclinations on the two boundaries under
#: the drawn-down level, 0.00 and 3.21 degrees, are reproduced (0.00 and
#: 3.20; the ground gives 5.22 and 5.81). Stage 1 went from F = 3.61 to
#: 2.44 (Spencer 2.66), and the factor from +3.12 to -0.47 % with the
#: effective drained cap of v0.1.588. No scientific source states the rule
#: either way: Krahn (2004) and Duncan, Wright & Brandon (2014, Fig. 6.14c)
#: speak of the ground surface of a dry slope. A module switch, read at
#: call time; off, the ground alone.
CORPS2_PONDED_TOP = True


def _top_angle(project, s) -> float:
    """Inclination of the top of slice ``s`` with the ponded water on it:
    max(ground, ponded level) at each side (``CORPS2_PONDED_TOP``)."""
    from ogr_core.hydraulic.ponded_water import ponded_water_level_at
    yl, yr = s.top_y_left, s.top_y_right
    wl = ponded_water_level_at(project, s.base_x_left)
    wr = ponded_water_level_at(project, s.base_x_right)
    if wl is not None and wl > yl:
        yl = wl
    if wr is not None and wr > yr:
        yr = wr
    return math.atan2(yr - yl, max(s.width, 1e-9))


# ======================================================================
@register_method
class CorpsOfEngineers1(PrescribedInclinationMethod):
    """Corps of Engineers #1 — Modified Swedish, side forces parallel to
    the line joining the two ends of the slip surface.

    Reference: USACE (1970), EM 1110-2-1902, "Stability of Earth and
    Rock-Fill Dams"; restated in USACE (2003), EM 1110-2-1902 §C-4a,
    where the assumption is described as side forces "parallel to the
    average embankment slope ... usually taken to be the slope of a
    straight line drawn between the crest and toe of the slope". All side
    forces have the same inclination.

    The crest and the toe here are the **entry and exit points of the slip
    surface**, which is how the assumption is drawn and implemented in
    practice, and which coincides with the crest-to-toe line whenever the
    surface daylights at both. The angle is taken from the first and last
    slice rather than from the surface object so that a tension crack,
    which truncates the sliding mass, moves the end with it.

    Since v0.1.224 (D223) a cracked end is the TOP of the crack, where the
    failure surface -- the slip surface and the crack -- meets the ground;
    it was the bottom, which is not on the ground at all. See
    ``CHORD_TO_CRACK_TOP``.
    """

    METHOD_ID = "corps_engineers_1"
    DISPLAY_NAME = "Corps of Engineers #1"

    def __init__(self, *args,
                 interslice_angle_deg: Optional[float] = None,
                 **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # v0.1.584 (D544) -- the user angle, or None for the chord; see
        # ``USER_ANGLE_FOR_CORPS1``. Validity is the core's rule
        # (``corps1_interslice_angle_refusal``), asked by the analysis.
        self.interslice_angle_deg = interslice_angle_deg

    def _theta_angles(self, slices: Slices) -> list[float]:
        slist = list(slices)
        if not slist:
            return []
        if self.interslice_angle_deg is not None and USER_ANGLE_FOR_CORPS1:
            # The sense of the surface being solved, which ``compute_fos``
            # derived before it asked for the angles (``_slide_sign``).
            sense = 1.0 if self._slide_sign >= 0.0 else -1.0
            return ([sense * math.radians(float(self.interslice_angle_deg))]
                    * len(slist))
        x0, y0 = slist[0].base_x_left, slist[0].base_y_left
        x1, y1 = slist[-1].base_x_right, slist[-1].base_y_right
        # v0.1.224 (D223) -- the end a tension crack closes is the top of
        # the crack. The wall travels with the slices; it is taken only at
        # the end it closes (a mass the crack did not truncate -- one of
        # two disjoint ones -- does not end there).
        wall = (getattr(slices, "tension_crack_wall", None)
                if CHORD_TO_CRACK_TOP else None)
        if wall is not None:
            x_wall, _y_bottom, y_top = wall
            tol = 1e-9 * max(abs(x1 - x0), 1.0)
            if abs(x_wall - x1) <= tol:
                y1 = y_top
            elif abs(x_wall - x0) <= tol:
                y0 = y_top
        dx = x1 - x0
        dy = y1 - y0
        # A vertical chord has no inclination to speak of; a slip surface
        # that degenerate is rejected upstream, and 0 keeps the recursion
        # finite instead of handing it a pole.
        theta = math.atan2(dy, dx) if abs(dx) > 1e-12 else 0.0
        return [theta] * len(slist)


# ======================================================================
@register_method
class CorpsOfEngineers2(PrescribedInclinationMethod):
    """Corps of Engineers #2 — Modified Swedish, side forces parallel to
    the ground surface above each slice.

    Unlike #1 the inclination VARIES from slice to slice, and it is zero
    wherever the ground surface is horizontal, so the inter-slice shear
    vanishes there. That consequence is the distinguishing mark of the
    assumption and is stated as such by Krahn (2004), whose table gives "inclination of ground surface at top of
    slice" for this variant against "inclination of a line from crest to
    toe" for #1.

    Not to be confused with the *average* embankment slope of USACE
    (2003) §C-4a, which is a single constant for the whole surface and is
    what #1 implements: the two coincide only on a slope of uniform
    inclination.

    The angle is the ground's over each slice; a boundary takes the average
    of its two slices (v0.1.223, D222), which is Duncan, Wright & Brandon's
    (2014) Fig. 6.14c -- "interslice force here is parallel to average
    slope here" -- and, where the ground has a vertex on the boundary, the
    bisector of its two sides. Not the average of the slopes Lowe-Karafiath
    takes since v0.1.536 (D465): next to a dry vertical face inside a slice
    it carried this method's boundaries towards the vertical (see
    ``THETA_FROM_SLOPE_AVERAGE``). Since v0.1.546 (D474) such a face is a
    slice boundary and no slice top holds it (``slicer.DRY_FACE_CUTS``).

    Since v0.1.590 (D544) the top of a slice under ponded water is the
    water's free surface (``CORPS2_PONDED_TOP``).
    """

    METHOD_ID = "corps_engineers_2"
    DISPLAY_NAME = "Corps of Engineers #2"

    def _theta_angles(self, slices: Slices) -> list[float]:
        p = self._solving_project if CORPS2_PONDED_TOP else None
        if p is None:
            return [_ground_angle(s) for s in slices]
        # v0.1.590 (D544) -- the water standing on the slice is its top.
        return [_top_angle(p, s) for s in slices]
