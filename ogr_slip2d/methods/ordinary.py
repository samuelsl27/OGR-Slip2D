# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Ordinary (Fellenius / Swedish) Method of Slices.

Simplest LEM method: ignores inter-slice forces entirely. Satisfies
moment equilibrium about the centre of a circular surface only.

Formulation (circular surface):

    FS = Σ [c'·l + (W cos α − u·l·cos²α) · tan φ'] / Σ (W sin α)

where
    l   = base length of slice
    α   = base inclination (positive if rising to the right)
    W   = slice weight
    u   = pore pressure at slice base midpoint
    c'  = effective cohesion at the base
    φ'  = effective friction angle at the base

Non-iterative → always returns converged=True.

The pore-pressure term uses the vertical projection of the base,
u·l·cos²α, which is the correction of Turnbull & Hvorslev (1967); with
u·l instead, the method disagrees with the reference by −24.7 % on the
Ej_2 piezometric benchmark and by nothing at all on a dry model.

Reference: Fellenius (1927); Turnbull, W.J. & Hvorslev, M.J. (1967),
"Special problems in slope stability", ASCE JSMFD 93(SM4), 499-528.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import math

from ogr_core.project import Project

from .. import messages as msg
from ..external_forces import seismic_vertical_load, slice_forces
from ..slicer import Slices
from ..surface import SlipCircle, SurfaceProtocol
from .base import (
    REASON_ACTIVE_SUPPORT_EXCEEDS_DRIVING,
    REASON_NON_PHYSICAL_FOS,
    REASON_ZERO_DRIVING,
    LEMMethod,
    LEMResult,
    readable_strength,
    register_method,
)

# v0.1.216 -- two module switches, so an A/B can rebuild the method as it
# was and a test can demand that each one moves its number (rule 7).
#
# D197: ``base_normal_force`` publishes the normal of this method's own
# solution, ``N' + u*l + T_N`` -- the one the Tensile Stress Check reads
# since v0.1.210 -- instead of the uncorrected ``N``, whose ``N/l - u`` is
# the form Eq. C-13 of USACE EM 1110-2-1902 (2003) and Eq. 6.48 of Duncan,
# Wright & Brandon (2014) warn against. The moment balance of the general
# path keeps reading its own list; only what is PUBLISHED changes.
PUBLISH_OWN_NORMAL = True
# D198: a support's normal force ``T_N`` joins the soil's effective normal
# BEFORE it is clipped at zero and before the envelope is linearised, as
# every known force resolved perpendicular to the base does in this method.
# Until v0.1.215 the envelope was read at the soil's stress alone and
# ``T_N*tan(phi')`` was added afterwards, so a support that lifts the base
# could take the strength below ``c*l``.
SUPPORT_IN_EFFECTIVE_NORMAL = True
# v0.1.217 (D199): the horizontal component of the ponded water's pressure
# on the slice top stays OUT of the base normal the strength is read at.
# Eq. C-12 takes the slice's effective weight, W - u*b, the VERTICAL part of
# the pore force on the base, and resolves it on the base; resolving the
# top's water pressure whole, P*cos(a - b) (Eq. C-14), keeps a horizontal
# component whose counterpart on the base C-12 already dropped. Kept
# consistently, the water enters by its vertical components only, W + P_v -
# u*b, which under a still reservoir is the buoyant weight: a submerged
# slope then has the factor of the same slope dry with gamma - gamma_w
# (Duncan, Wright & Brandon 2014, Section 14.6, and their Bishop, Eq. 6.77,
# which takes P*cos(beta) only). The moment side keeps every water force.
POND_THRUST_OUT_OF_NORMAL = True
# v0.1.564 (D537): and so does the water in a tension crack. It pushes on
# the crack's wall, the free side of the end slice, and this method
# neglects the forces on the sides of its slices (USACE EM 1110-2-1902,
# 2003, C-3 b: "the principal limitation of the OMS comes from neglecting
# the forces on the sides of the slice"); its N is the resolution of the
# forces on the slice's body and top (Eq. C-12, C-14). The thrust stays a
# force on the MASS, whole in the driving moment, as the pond's does. Until
# v0.1.563 it was resolved on the end slice's base, ``+Hw*sin(a)``: on the
# steep base behind a crest it pulled the slice off its base, put it in
# tension and took its friction (problem 2 of the 02 bank: sigma' = -5.09
# kPa on slice 24, where the reference's results file gives N = W cos a,
# and a factor -0.63 % off it that is 0.000 % with the thrust out).
CRACK_THRUST_OUT_OF_NORMAL = True
# v0.1.217 (D213): on a surface that is not a circle the base normals
# have a moment about the axis, and the one that moment is taken of is
# the soil's total normal of THIS method, N' + u*l: the effective normal
# its strength is read at plus the whole pore force, which acts normal to
# the base. Until v0.1.216 the moment took the uncorrected N, whose pore
# part is C-13's, so the moment balance and the strength described two
# different normals -- the inconsistency D197 removed from the published
# column. Bishop's general branch already takes its own normal. Measured
# on the submerged slope of Duncan & Wright (2005, Fig. 6.27) as a
# polyline: with only D199 the factor still grew with the water depth
# (1.749 at 30 ft, 1.981 at 60 ft); with this it is the buoyant one at
# both (1.514656 against 1.514655). The support stays out of it, as it
# always has on this path: its effect enters through its own terms, and
# putting it in N counted it twice (v0.1.115).
MOMENT_NORMAL_OWN = True
# v0.1.563 (D536) -- a base in tension resists along the Mohr-Coulomb line
# carried into tension, ``c*l + (N' + T_N)*tan(phi')`` with N' + T_N
# negative, and nothing below zero (``zero_strength_in_tension``), as
# the other eight methods have since v0.1.560-0.1.562. Until v0.1.562 this
# method alone clipped the effective normal at zero, so a base in tension
# kept its whole cohesion: c*l where the straight envelope gives less, and
# where the reference's results file gives less on every Fellenius base
# with N' < 0 (16 bases in problem 12, 5 in problem 13 of the 02 bank,
# with frictional strengths of -0.07 to -6.0 kPa and both parts at zero
# where the sum is negative). The clip was the only thing that kept a
# support lifting a base (D198) from taking the strength below c*l; with
# the straight envelope a lift costs friction like any other normal force.
SIGNED_EFFECTIVE_NORMAL = True

#: v0.1.584 (D500) -- the two forms of the pore-water force the method takes,
#: the project's ``settings.advanced.ordinary_pore_force`` (OGR-Core 0.2.32,
#: ``ORDINARY_PORE_FORCES``). The first is the default and what the method
#: computed until now.
#:
#: ``"turnbull_hvorslev"``: N' = W cos a - u l cos^2 a (Turnbull & Hvorslev
#: 1967; USACE EM 1110-2-1902, 2003, Eq. C-12), the forces on the sides of
#: the slice neglected, the pond's and the crack's horizontal thrusts out of
#: the normal (``POND_THRUST_OUT_OF_NORMAL``, ``CRACK_THRUST_OUT_OF_NORMAL``).
#:
#: ``"side_water_thrusts"``: the equilibrium normal to the base of every
#: water force on the slice's boundary -- the pore force u l on the base,
#: the thrusts U_L and U_R on its two vertical sides
#: (``external_forces.interslice_water_thrust``), the water on its top and in
#: a tension crack whole -- with only the EFFECTIVE interslice forces
#: neglected: N' = W cos a - u l + (U_L - U_R) sin a. It is the form of the
#: other reference's verification manual (GEO5 VM03, its Fellenius by hand,
#: 1.424). Under a hydrostatic field the water forces on the closed boundary
#: of a slice add up to its buoyancy, which makes (U_L - U_R) sin a equal to
#: u l sin^2 a and the two forms identical; they part where the field is not
#: hydrostatic (an inclined water table, Hu < 1), where the first is the
#: approximation.
ORDINARY_PORE_FORCES = ("turnbull_hvorslev", "side_water_thrusts")


def _tension_strength(c: float, tan_phi: float, n_eff: float,
                      length: float, floor: bool) -> tuple[float, bool]:
    """Shear strength per unit length of a base whose effective normal
    force is ``n_eff`` (``SIGNED_EFFECTIVE_NORMAL``), and whether the floor
    at zero took it.

    ``c + (n_eff / l) tan(phi')`` is Mohr-Coulomb's line, Coulomb (1776),
    read on both sides of zero normal stress; it reaches zero shear strength
    at sigma' = -c / tan(phi'), where the line meets the normal-stress axis,
    and ``floor``, the method's ``zero_strength_in_tension``, keeps it
    there."""
    tau = c + n_eff / max(length, 1e-9) * tan_phi
    if tau < 0.0 and floor:
        return 0.0, True
    return tau, False


@register_method
class OrdinaryFellenius(LEMMethod):
    METHOD_ID = "ordinary_fellenius"
    DISPLAY_NAME = "Ordinary / Fellenius"
    SATISFIES_FORCE = False
    SATISFIES_MOMENT = True

    def __init__(self, *args, pore_force: str = ORDINARY_PORE_FORCES[0],
                 **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # v0.1.584 (D500) -- see ``ORDINARY_PORE_FORCES``. A value that is
        # none of them is the core's refusal, asked by the analysis
        # (``ordinary_pore_force_refusal``); here it raises, so that no door
        # that skipped the rule computes another form in silence.
        if pore_force not in ORDINARY_PORE_FORCES:
            raise ValueError("unknown pore-water force of the Ordinary "
                             "method: %r" % (pore_force,))
        self.pore_force = pore_force

    def _side_thrusts(self, project, slices):
        """The net horizontal water thrust of the two sides of each slice,
        +x, or None with the Turnbull-Hvorslev form (v0.1.584, D500)."""
        if self.pore_force != "side_water_thrusts":
            return None
        from ..external_forces import interslice_water_thrust
        ft = interslice_water_thrust(project, slices)
        return [ft[i] - ft[i + 1] for i in range(len(ft) - 1)]

    # ------------------------------------------------------------------
    def _general_moment_fos(self, project, surface, slices, s_list,
                            kh, kv, slide_sign, sup) -> LEMResult:
        """Fellenius on a surface that is not a circle.

        The cleanest of the four general paths, and the reason is the method's
        own defining assumption: Fellenius ignores the forces between slices
        entirely, so the base normal is simply the projection of the slice's
        EXTERNAL forces onto the base normal, with nothing implicit in it and
        no dependence on the factor of safety. There is no iteration either —
        the factor is a plain ratio of moments.

        That is also why it lands where the more elaborate methods do not.
        Against the two non-circular surfaces the reference program reports:

            Ej_1   published 0.897423    Σ W sinα form 0.891561    here 0.897423
            Ej_2   published 1.369210    Σ W sinα form 1.378300    here 1.369209

        Reference: Fellenius (1927); pore-pressure correction of Turnbull &
        Hvorslev (1967); the general form with a moment axis follows Abramson,
        Lee, Sharma & Boyce (2001).
        """
        from ..moment_balance import (axis_for, base_frame, moment_terms,
                                      rotation_sense)
        from ..support_integration import (support_failure_details,
                                           support_forces, support_moments)
        from .bishop import BishopSimplified as _B

        axis = axis_for(project, surface)
        forces = [slice_forces(s, kh, kv) for s in s_list]
        weights = [f.w_total for f in forces]
        # The rotation has to be known BEFORE the normals: the seismic force
        # is a magnitude and has to be pointed the right way first.
        rot = rotation_sense(axis, s_list, weights)

        ox, oy = axis
        # v0.1.584 (D500) -- the sides' water, with that form
        sides = self._side_thrusts(project, slices)
        normals: list[float] = []
        resisting: list[float] = []
        driving_forces: list[float] = []
        tangential = [0.0] * len(s_list) if sup.present else None
        tangential_passive = [0.0] * len(s_list) if sup.present else None
        n_negative_normal = 0
        # v0.1.213 (D84) -- see ``_B._zero_strength``.
        zero: list[int] = []
        # v0.1.563 (D536) -- the bases the floor at zero took.
        floored: list[int] = []
        # v0.1.210 (D172) -- the base normal of THIS method's own solution,
        # for the Tensile Stress Check; see where it is filled.
        solved: list[float] = []
        for i, s in enumerate(s_list):
            f = forces[i]
            xm, ym, tx, ty, nx, ny = base_frame(axis, s)
            # N = −(sum of external forces)·n̂, the Fellenius normal.
            fx = rot * f.h_seismic + f.h_water
            fy = -f.w_total
            # v0.1.115 — the support does NOT enter here, and until then it
            # did, WHOLE. Two things were wrong with that. Its normal part
            # landed inside ``N``, so the frictional resistance it mobilises
            # was already in ``strength`` below — and then ``T_N·tan φ'`` was
            # added a SECOND time a few lines down. Measured on a nail
            # perpendicular to a horizontal pile (T_N = −9.0 kN/m lifting,
            # tan φ' = 0.364) the polyline sampled from a circle answered
            # 1.530128 where the circle itself gave 1.552546, a −1.44 % gap
            # against the +0.14 % the same two paths differ by with no
            # support at all. And the CIRCULAR path of this same method has
            # never put the support in ``N``: it adds ``T_N·tan φ'`` to the
            # strength and nothing else. Two paths of one method disagreeing
            # about a free body is the defect, whichever of them is nicer.
            N = -(fx * nx + fy * ny)
            # v0.1.217 (D199) -- the normal the strength is read at leaves
            # the pond's horizontal thrust out (see
            # ``POND_THRUST_OUT_OF_NORMAL``); ``N`` itself stays the
            # resolution of every external force, as the published driving
            # force below needs.
            N_str = (N + f.h_pond * nx if POND_THRUST_OUT_OF_NORMAL
                     else N)
            # v0.1.564 (D537) -- and the crack's; see
            # ``CRACK_THRUST_OUT_OF_NORMAL``.
            if CRACK_THRUST_OUT_OF_NORMAL:
                N_str += f.h_crack * nx
            if sides is not None:
                # v0.1.584 (D500) -- every water force on the slice: the
                # pond and the crack whole, and the sides' thrusts.
                N_str = N - sides[i] * nx
            # The DOWNSLOPE tangent, for the reported driving force: the base
            # moves with the rotation, and the shear opposes that motion, so
            # downslope is the direction of the motion itself. Same rule as
            # ``moment_terms``; kept here because ``base_shear_force`` in a
            # LEMResult is defined as the driving force on the slice — the
            # circular path reports W·sin α — and it is a FORCE, so a moment
            # cannot be put in its place.
            vx, vy = -rot * (ym - oy), rot * (xm - ox)
            down = 1.0 if (vx * tx + vy * ty) >= 0.0 else -1.0
            driving_forces.append(down * (fx * tx + fy * ty))
            # The pore-pressure force over the base's VERTICAL PROJECTION,
            # u·l·cos²α — Turnbull & Hvorslev (1967). Same term as the
            # circular path; see the note there for what it cost to omit.
            cos_a = math.cos(s.base_angle)
            N_eff = N_str - s.pore_pressure * s.base_length * (
                1.0 if sides is not None else cos_a * cos_a)
            # v0.1.216 (D198) -- the support's normal force inside the
            # effective normal, before the clip and the linearisation; see
            # the circular path.
            t_n = (sup.n_press[i] if sup.present and sup.n_press[i]
                   else 0.0)
            n_eff = (N_eff + t_n if SUPPORT_IN_EFFECTIVE_NORMAL
                     else N_eff)
            if n_eff < 0.0:
                n_negative_normal += 1
            sigma_n_eff = max(0.0, n_eff) / max(s.base_length, 1e-9)
            # v0.1.120 — through ``_local_c_phi``, like the other eight
            # methods. It used to be ``self._shear_strength``, which asked
            # the model for tau WITHOUT a SliceContext: Ordinary was the
            # only method that did, and so the only one that ignored
            # SHANSEP, the four anisotropic models, the three depth
            # profiles and the matric-suction cohesion. See the note in
            # the circular path for the measurement.
            c_loc, tan_phi = _B._local_c_phi(s, s.material, sigma_n_eff)
            if n_eff < 0.0 and _B._zero_strength(s, n_eff, c_loc, tan_phi):
                zero.append(i)
            # v0.1.563 (D536) -- see ``SIGNED_EFFECTIVE_NORMAL``.
            if SIGNED_EFFECTIVE_NORMAL and n_eff < 0.0:
                tau, cut = _tension_strength(c_loc, tan_phi, n_eff,
                                             s.base_length,
                                             self.zero_strength_in_tension)
                if cut:
                    floored.append(i)
                strength = tau * s.base_length
            else:
                strength = (c_loc + sigma_n_eff * tan_phi) * s.base_length
            if sup.present:
                if t_n and not SUPPORT_IN_EFFECTIVE_NORMAL:
                    strength += t_n * tan_phi
                # Its own branch: a support can be purely tangential to the
                # base, and then ``n_press`` is zero while the force that
                # actually holds the slice back is not.
                #
                # v0.1.115 — split by Active/Passive, which is the whole of
                # the anomaly: until then the SUM went to the driving side,
                # so this path answered the same figure for both settings.
                tangential[i] = sup.t_active[i]
                tangential_passive[i] = sup.t_passive[i]
            normals.append(N_eff + s.pore_pressure * s.base_length
                           if MOMENT_NORMAL_OWN else N)
            resisting.append(strength)
            # v0.1.210 (D172) -- N' + u*l + T_N: the total normal whose
            # effective part, (N' + T_N)/l, is the stress this method's own
            # resistance is c*l + (N' + T_N)*tan(phi') of (the cos^2 form of
            # USACE EM 1110-2-1902 (2003), Eq. C-12; Turnbull & Hvorslev
            # 1967). NOT clipped: the check exists to see a tension.
            # ``normals`` is the normal whose moment ``moment_terms`` takes
            # below: since v0.1.217 (D213) the soil's own total N' + u*l, see
            # ``MOMENT_NORMAL_OWN``. Since v0.1.216 (D197) the PUBLISHED
            # column is ``solved``.
            solved.append(N_eff + s.pore_pressure * s.base_length
                          + (sup.n_press[i] if sup.present else 0.0))

        # ``sup`` is not passed: like Bishop, this path splits the support
        # into a normal part (inside ``resisting``) and a tangential one
        # (``tangential``), which is the same split the circular path makes.
        terms = moment_terms(axis, s_list, weights, resisting, normals,
                             kh=kh, kv=kv, tangential=tangential,
                             tangential_passive=tangential_passive,
                             rotation=rot, forces=forces,
                             couple=sup.couple if sup.present else 0.0)
        if abs(terms.driving) < 1e-9:
            return LEMResult(
                fos=None, converged=False, iterations=0,
                method_id=self.METHOD_ID, surface=surface, slices=slices,
                **msg.failure(msg.ZERO_DRIVING_MOMENT),
                reason=REASON_ZERO_DRIVING,
            )
        fos = -terms.shear / terms.driving
        if not math.isfinite(fos) or fos <= 0.0:
            return LEMResult(
                fos=None,
                converged=False, iterations=0, method_id=self.METHOD_ID,
                surface=surface, slices=slices,
                **msg.failure(msg.NON_PHYSICAL_FOS),
                reason=REASON_NON_PHYSICAL_FOS,
            )
        return LEMResult(
            fos=fos, converged=True, iterations=1,
            method_id=self.METHOD_ID, surface=surface, slices=slices,
            # v0.1.216 (D197) -- the normal of this method's own solution.
            base_normal_force=(list(solved) if PUBLISH_OWN_NORMAL
                               else normals),
            base_shear_force=driving_forces,
            base_shear_strength=resisting,
            details=support_failure_details(sup, {
                "negative_effective_normal": n_negative_normal,
                "zero_strength_slices": zero,
                "num_slices": len(normals),
                # v0.1.563 (D536) -- see ``SIGNED_EFFECTIVE_NORMAL``.
                "tension_floor": self.zero_strength_in_tension,
                "tension_zero_strength": sorted(floored),
                # v0.1.221 (D212) -- the whole force of the support on each
                # slice, at this F, and its moment about the base midpoint,
                # for the free body the interslice march draws.
                "support_force": support_forces(sup, slices, slide_sign,
                                                fos),
                "support_moment": support_moments(sup, slices),
                "moment_axis": terms.axis,
                # v0.1.189 (D112) -- the sense of sliding, yes; but NOT the
                # denominator-sign key that the screened methods publish.
                # This method forms no such denominator at all, and the
                # evidence is a token that occurs NOWHERE in this file --
                # a guard in the notes test asserts exactly that absence.
                # Which is why the token is spelled around here instead of
                # written out: a comment explaining its absence would end
                # it, and this comment did, once. Publishing a sign for a
                # quantity this method never computes would invent one.
                "slide_sign": slide_sign,
                # v0.1.191 (D167) -- but the vertical seismic coefficient
                # IS published: the Tensile Stress Check runs on this method
                # too, and loads each base with the ``kv`` handed to
                # ``slice_forces`` here (read by ``checks._applied_kv``).
                # v0.1.214 (D173) -- and the horizontal one, so the
                # interslice march of the interpretation applies the
                # loads this method did (``compute_interslice_state``).
                "kh": kh,
                "kv": kv,
                # v0.1.210 (D172) -- what the Tensile Stress Check tests for
                # this method: the normal of its own solution. There is no
                # ``sigma_support_load``: its stress estimate carries no
                # support (the support enters as T_N*tan(phi') only).
                "solved_base_normal": solved,
            }),
        )

    # v0.1.538 (D235) -- an unreadable strength is an invalid surface
    @readable_strength
    def compute_fos(
        self,
        project: Project,
        surface: SurfaceProtocol,
        slices: Slices,
    ) -> LEMResult:
        # A surface with no shear strength anywhere has F = 0 exactly and
        # no iteration to run; see LEMMethod.NO_SHEAR_STRENGTH_NOTE for why
        # this is answered here rather than left to the arithmetic.
        strengthless = self._no_shear_strength_result(surface, slices)
        if strengthless is not None:
            return strengthless

        numerator = 0.0
        denominator = 0.0

        normals: list[float] = []
        shears: list[float] = []
        strengths: list[float] = []
        n_negative_normal = 0
        # v0.1.213 (D84) -- see ``_B._zero_strength``.
        zero: list[int] = []
        # v0.1.563 (D536) -- the bases the floor at zero took.
        floored: list[int] = []
        # v0.1.210 (D172) -- the base normal of THIS method's own solution,
        # for the Tensile Stress Check; see where it is filled.
        solved: list[float] = []

        # Optional seismic load
        kh = project.seismic.kh if project.seismic.enabled else 0.0
        kv = project.seismic.kv if project.seismic.enabled else 0.0

        # Determine sliding direction from the un-seismic driving moment
        driving_raw = sum(
            seismic_vertical_load(s, kv) * math.sin(s.base_angle)
            for s in slices
        )
        slide_sign = 1.0 if driving_raw >= 0 else -1.0

        # v0.1.64 — supports reach every method now, not only Bishop. The
        # sliding sense has to be known first, because the resisting
        # tangential component is defined against it.
        from ..moment_balance import slice_cg_y
        from ..support_integration import (resolve_support_terms,
                                           support_failure_details,
                                           support_forces, support_moments)
        from .bishop import BishopSimplified as _B
        sup = resolve_support_terms(project, surface, slices, slide_sign)
        s_list = slices.slices if hasattr(slices, "slices") else slices

        # v0.1.105 — a surface with no centre gets a real moment balance
        # about the axis instead, exactly as Bishop has since v0.1.92. Until
        # now this method ran the circular formula on a polyline with
        # ``circle_R`` left at None, which silently deleted the water term
        # below and gave the weight ``sin α`` for a moment arm.
        if not isinstance(surface, SlipCircle):
            return self._general_moment_fos(
                project, surface, slices, s_list, kh, kv, slide_sign, sup)

        # v0.1.61 — the horizontal water forces act on the TOP of the
        # slice, not on its base, so they enter the driving side through
        # their MOMENT about the centre of rotation — the same normalised
        # form Bishop uses — and not as a tangential component at the base.
        # Ordinary/Fellenius is a moment method, so R cancels here too.
        circle_R = surface.radius
        circle_yc = surface.centre_y
        # v0.1.584 (D500) -- the sides' water, with that form
        sides = self._side_thrusts(project, slices)

        for i_s, s in enumerate(s_list):
            f = slice_forces(s, kh, kv)
            W = f.w_total
            # v0.1.105 — ``f.h_seismic``, the one definition every method
            # shares. This comment then said the inertial force was
            # proportional to the weight AFTER the vertical coefficient,
            # ``kh·W·(1 − kv)``, "what the pseudo-static formulation says".
            # It is not: the horizontal inertial force of a mass is ``kh·W``
            # on its static weight whatever its vertical acceleration, and
            # since v0.1.214 (D170) that is what ``h_seismic`` holds. With
            # kv = 0 — every seismic model in the benchmark — the two are
            # the same number, which is why it went unnoticed.
            H = f.h_seismic * slide_sign
            # A horizontal force resolved on the base: the inward normal
            # is (−sin α, cos α), so it adds ``+F_h·sin α`` to the base
            # reaction.
            Hw = f.h_water
            # v0.1.217 (D199) -- without the pond's horizontal thrust; see
            # ``POND_THRUST_OUT_OF_NORMAL``. Only the base normal: the
            # driving side below keeps the whole water moment.
            if POND_THRUST_OUT_OF_NORMAL:
                Hw = f.h_water - f.h_pond
            # v0.1.564 (D537) -- nor the crack's; see
            # ``CRACK_THRUST_OUT_OF_NORMAL``. A load's horizontal part
            # stays: it acts on the slice's top, as C-14's water does.
            if CRACK_THRUST_OUT_OF_NORMAL:
                Hw -= f.h_crack
            if sides is not None:
                # v0.1.584 (D500) -- every water force on the slice: the
                # pond and the crack whole, and the sides' thrusts.
                Hw = f.h_water + sides[i_s]
            # Base-normal effective stress
            N = (W * math.cos(s.base_angle)
                 - H * math.sin(s.base_angle)
                 + Hw * math.sin(s.base_angle))
            # v0.1.94 — the pore-pressure force is taken over the base's
            # VERTICAL PROJECTION, u·l·cos²α, and not over the whole base
            # length. This is the correction of Turnbull & Hvorslev (1967)
            # — Lambe & Whitman (1969) call it the Ordinary method with
            # corrected pore pressure — and it is what the reference
            # implements. Measured against its published slice table on the
            # Ej_2 piezometric model, u·l·cos²α reproduces the effective
            # normal stress of the 22 slices carrying water to within
            # 0.03 %, while u·l is out by up to 118 %.
            #
            # The two forms are IDENTICAL when u = 0, which is why eighty
            # versions of dry reference models never saw this: the whole
            # error is proportional to u·(1 − cos²α), so it needs both water
            # AND an inclined base to exist at all. On that circle it cost
            # −24.7 % on the factor of safety.
            cos_a = math.cos(s.base_angle)
            N_eff = N - s.pore_pressure * s.base_length * (
                1.0 if sides is not None else cos_a * cos_a)
            # v0.1.62 — count the slices whose effective normal force comes
            # out negative.
            #
            # v0.1.94 — and the explanation that stood here was WRONG, which
            # is the part worth keeping written down. It called this "THE
            # failure mode of the method, not of this implementation",
            # citing Whitman and Bailey (1967) and their errors of up to
            # 60 %. On the Ej_2 piezometric circle it was 5 slices of 25,
            # with σ' down to −7.3 kPa; with the correction above, NOT ONE
            # of the 25 comes out negative. The negative normals were made
            # by the uncorrected water term, and a citation was covering
            # for them.
            #
            # v0.1.216 (D198) -- and a support's normal force ``T_N`` is
            # resolved perpendicular to the base like every other known
            # force of this method (EM 1110-2-1902 derives Eq. C-12 by
            # resolving the effective weight in that direction; the note on
            # ``T_N`` further down says why no normalisation is needed), so
            # it belongs INSIDE the effective normal, before the clip and
            # before the envelope is read. Until v0.1.215 the envelope was
            # linearised at the soil's stress alone, already clipped, and
            # ``T_N*tan(phi')`` was added afterwards: where N' < 0 < N' +
            # T_N the resistance was not c*l + (N' + T_N)*tan(phi'); a
            # support that LIFTS the base (T_N < 0) could take it below
            # c*l, since nothing clipped the sum; and the counter below did
            # not see the support at all.
            t_n = (sup.n_press[i_s] if sup.present and sup.n_press[i_s]
                   else 0.0)
            n_eff = (N_eff + t_n if SUPPORT_IN_EFFECTIVE_NORMAL
                     else N_eff)
            if n_eff < 0.0:
                n_negative_normal += 1
            sigma_n_eff = max(0.0, n_eff) / max(s.base_length, 1e-9)

            # v0.1.120 — ORDINARY READS THE ENVELOPE THROUGH THE SAME
            # LINEARISATION AS EVERY OTHER METHOD.
            #
            # This was ``self._shear_strength(s.material, sigma_n_eff)``,
            # which calls ``shear_strength`` with no SliceContext. Eight of
            # the registered models need one — SHANSEP, the four
            # anisotropic ones and the three depth profiles of v0.1.120 —
            # and every one of them answers its no-context fallback
            # instead: SHANSEP takes sigma'v = sigma'n, the anisotropic
            # ones take their weakest direction, and a depth profile takes
            # the value at its own reference elevation. The suction
            # cohesion, which ``_local_c_phi`` adds, was not seen either,
            # against what the v0.1.28 changelog claims about "the seven
            # methods".
            #
            # Measured on one circle of a homogeneous slope, 50 slices,
            # against Bishop on the same circle:
            #
            #     mohr_coulomb (the control)          -11.1 %
            #     shansep                             -22.3 %
            #     anisotropic_linear                  -55.6 %
            #     undrained_depth_datum               -67.8 %
            #
            # Fellenius is the conservative member of the family, and the
            # control says by how much. What exceeded it was the strength
            # law going unread. It surfaced when verification problem 23
            # stopped approximating its depth profile with four bands:
            # Fellenius fell from 1.3674 to 1.1710 against a published
            # 1.370 while Bishop moved 0.3 %, because the bands were plain
            # ``undrained`` and needed no context.
            c_loc, tan_phi = _B._local_c_phi(s, s.material, sigma_n_eff)
            if n_eff < 0.0 and _B._zero_strength(s, n_eff, c_loc, tan_phi):
                zero.append(i_s)
            # v0.1.563 (D536) -- see ``SIGNED_EFFECTIVE_NORMAL``.
            if SIGNED_EFFECTIVE_NORMAL and n_eff < 0.0:
                tau, cut = _tension_strength(c_loc, tan_phi, n_eff,
                                             s.base_length,
                                             self.zero_strength_in_tension)
                if cut:
                    floored.append(i_s)
            else:
                tau = c_loc + sigma_n_eff * tan_phi
            strength = tau * s.base_length

            # v0.1.105 — the seismic term was ``H·cos α``, and it was wrong
            # twice over.
            #
            # THE SIGN. ``H`` carries ``slide_sign``, so on a slope descending
            # to the RIGHT — where ``slide_sign`` is −1 — that term SUBTRACTED
            # from the driving moment and the factor of safety GREW with the
            # earthquake. Homogeneous dry slope, one circle, on the CIRCULAR
            # path:
            #
            #     descending right    kh 0 → 0.10 → 0.20   1.46817  1.89347  2.74151
            #     mirrored            kh 0 → 0.10 → 0.20   1.46817  1.13791  0.91751
            #
            # Nothing caught it because no test in this suite checked the
            # seismic term numerically, and the three benchmark problems that
            # carry an earthquake all descend to the left, where the sign is
            # right by accident. ``H`` keeps its sign in ``N`` above, where it
            # belongs: there the force is resolved, not measured.
            #
            # THE FORM. ``cos α`` is the projection of a horizontal force on
            # the base, not a moment arm. Every other term of this driving sum
            # is a moment divided by R — the weight's, the water's — and the
            # same force in Bishop takes the arm ``(y_c − y_g)/R``. It does
            # here now, which is also what lets a polyline and the arc it was
            # sampled from give the same answer under an earthquake.
            driving = (
                # v0.1.100 — geometric moment arm, see
                # ``Slice.weight_arm_ratio``.
                slide_sign * W * s.weight_arm_ratio
                + f.h_seismic * (circle_yc - slice_cg_y(s)) / circle_R
                - slide_sign * f.water_moment_about(circle_yc) / circle_R
            )

            # v0.1.64 — frictional resistance mobilised by the support's
            # NORMAL component, T_N·tanφ'. Ordinary resolves everything on
            # the base already, so it lands naturally here.
            #
            # v0.1.137 — and it STAYS here, raw, now that Bishop has
            # stopped adding it this way. That is not an exception granted
            # to Fellenius, it is the same derivation: Bishop gets N by
            # resolving the slice VERTICALLY, which is where m_α comes
            # from, so an external force on the slice reaches the base
            # divided by it. Fellenius resolves PERPENDICULAR TO THE BASE,
            # so ``N = W·cos α + T_N`` is exact and the term needs no
            # normalisation at all. (The two Janbu no longer add it raw:
            # since v0.1.142 it joins their vertical equilibrium as it does
            # Bishop's, with a sec α on their driving side -- see the note
            # in ``janbu.py``; this comment said otherwise until v0.1.210.)
            # The measurement says the same thing:
            # on the published Bishop circles of the tiered geosynthetic
            # walls (verification problems 87, 92 and 94), where the bases
            # run 37° to 73°, Fellenius already sat within 1.4 % of the
            # published value while Bishop was 35 % high with the identical
            # support force.
            #
            # v0.1.216 (D198) -- the same derivation, taken one step
            # further: if ``N = W·cos α + T_N`` is exact, then ``T_N`` is
            # part of the effective normal the strength is read at, and it
            # now enters ``sigma_n_eff`` above, before the clip. For
            # Mohr-Coulomb where neither ``N'`` nor ``N' + T_N`` is negative
            # the number is the same up to rounding; what changes is the
            # clip, a curved envelope's tangent and the counter. Added here
            # only on the old path the switch rebuilds.
            if t_n and not SUPPORT_IN_EFFECTIVE_NORMAL:
                strength += t_n * tan_phi

            numerator += strength
            denominator += driving

            normals.append(N)
            shears.append(driving)
            strengths.append(strength)
            # v0.1.210 (D172) -- see the general path: N' + u*l + T_N.
            solved.append(N_eff + s.pore_pressure * s.base_length
                          + (sup.n_press[i_s] if sup.present else 0.0))

        # Reference formulation, as for every other method:
        #     F_act = (R + T_N·tanφ') / (D − T_S)
        #     F_pas = (R + T_N·tanφ' + T_S) / D
        if sup.present and sup.couple:
            # v0.1.122 -- the couple left over when a support's resultant
            # acts somewhere other than where it crosses the surface. Same
            # normalisation as the horizontal water moment two lines up: a
            # CCW moment enters the driving side as -slide_sign*M/R.
            denominator += -slide_sign * sup.couple / circle_R

        # v0.1.178 (D144) -- the MOMENT about the centre divided by R, like
        # every other term of these two sums, and not the projection on the
        # chord of the slice. See ``SupportTerms.moment_active``.
        numerator += sup.moment_passive
        driving_no_support = denominator
        denominator -= sup.moment_active
        active_ratio = (
            sup.moment_active / driving_no_support
            if sup.present and abs(driving_no_support) > 1e-9 else 0.0
        )
        if sup.present and denominator <= 0.0:
            return LEMResult(
                fos=None,
                converged=False,
                iterations=0,
                method_id=self.METHOD_ID,
                surface=surface,
                slices=slices,
                reason=REASON_ACTIVE_SUPPORT_EXCEEDS_DRIVING,
                admissible=False,
                **msg.inadmissible(msg.ACTIVE_SUPPORT_EXCEEDS_MOMENT),
            )

        if abs(denominator) < 1e-9:
            return LEMResult(
                fos=None,
                converged=False,
                iterations=0,
                method_id=self.METHOD_ID,
                surface=surface,
                slices=slices,
                reason=REASON_ZERO_DRIVING,
                **msg.failure(msg.ZERO_DRIVING_MOMENT),
            )

        fos = numerator / denominator
        return LEMResult(
            fos=fos,
            converged=True,
            iterations=1,
            method_id=self.METHOD_ID,
            surface=surface,
            slices=slices,
            # v0.1.216 (D197) -- the normal of this method's own solution;
            # see ``PUBLISH_OWN_NORMAL``.
            base_normal_force=(list(solved) if PUBLISH_OWN_NORMAL
                               else normals),
            base_shear_force=shears,
            base_shear_strength=strengths,
            details=support_failure_details(sup, {
                "negative_effective_normal": n_negative_normal,
                "zero_strength_slices": zero,
                "num_slices": len(normals),
                # v0.1.563 (D536) -- see ``SIGNED_EFFECTIVE_NORMAL``.
                "tension_floor": self.zero_strength_in_tension,
                "tension_zero_strength": sorted(floored),
                # v0.1.221 (D212) -- the whole force of the support on each
                # slice, at this F, and its moment about the base midpoint,
                # for the free body the interslice march draws.
                "support_force": support_forces(sup, slices, slide_sign,
                                                fos),
                "support_moment": support_moments(sup, slices),
                "active_support_ratio": active_ratio,
                # v0.1.189 (D112) -- sense of sliding only; no
                # denominator-sign key, for the reason at the other exit.
                "slide_sign": slide_sign,
                # v0.1.191 (D167) -- see the other exit.
                # v0.1.214 (D173) -- and the horizontal one, so the
                # interslice march of the interpretation applies the
                # loads this method did (``compute_interslice_state``).
                "kh": kh,
                "kv": kv,
                # v0.1.210 (D172) -- see the other exit.
                "solved_base_normal": solved,
            }),
        )
