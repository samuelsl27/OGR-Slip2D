# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Bishop's Simplified Method of Slices.

Reference: Bishop, A.W. (1955). "The use of the slip circle in the
stability analysis of slopes." Géotechnique 5(1), 7-17.

The method assumes:
    - Inter-slice forces are horizontal only (zero vertical component
      between adjacent slices)
    - Moment equilibrium about the centre of a circular slip surface
    - Force equilibrium NOT enforced (only moment)

Implicit FoS equation (requires fixed-point iteration):

                   Σ [ c'·b + (W − u·b) · tan φ' ] / m_α
        F  =  ──────────────────────────────────────────────────
                          Σ W · sin α

with:
        m_α  =  cos α + sin α · tan φ' / F

For pseudo-static seismic analysis, both inertial forces on the static
weight (Terzaghi 1950; Kramer 1996), with ``kv`` positive DOWN:
    - W → W·(1 + kv)
    - kh adds a moment to the driving denominator:
        Σ kh · W · (y_centre − y_g) / R
    (``external_forces.slice_forces`` applies both; see its module
    docstring for the convention and for what it replaced in v0.1.214.)

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from ogr_core.materials import Material
from ogr_core.materials.strength_model import local_c_phi
from ogr_core.project import Project

from .. import messages as msg
from ..external_forces import seismic_vertical_load, slice_forces
from ..slicer import Slice, Slices
from ..surface import SlipCircle, SurfaceProtocol
from .base import (
    REASON_ACTIVE_SUPPORT_EXCEEDS_DRIVING,
    REASON_M_ALPHA_COLLAPSED,
    REASON_NON_PHYSICAL_FOS,
    REASON_NOT_CONVERGED,
    REASON_ZERO_DRIVING,
    LEMMethod,
    LEMResult,
    register_method,
    self_consistent_envelope,
)


@register_method
class BishopSimplified(LEMMethod):
    METHOD_ID = "bishop_simplified"
    DISPLAY_NAME = "Bishop Simplified"
    SATISFIES_FORCE = False
    SATISFIES_MOMENT = True

    # ------------------------------------------------------------------
    # v0.1.345 (D337) -- the linearisation of the envelope at a stress is
    # the core's (``ogr_core.materials.strength_model.local_c_phi``): a
    # support's equivalent c and phi reads it too, and imported this class
    # for it. The name is BOUND to that function, not wrapped: a wrapper is
    # one more Python call per slice and iteration, measured at 0.25 us of
    # about 4 us a call, some 3 % of a Bishop solve (643 calls on 160
    # slices). Every method, and every spy of the tests and of the bank,
    # still goes through this name; its docstring -- where the methods
    # linearise, D84 -- is the function's, in the core.
    _local_c_phi = staticmethod(local_c_phi)

    # ------------------------------------------------------------------
    #: The two stresses [kPa] at which an envelope is asked whether it has
    #: any strength at all (:meth:`_zero_strength`). Two, because one point
    #: can sit on a flat stretch of a user-defined function.
    _STRENGTH_PROBES = (1.0, 100.0)

    @staticmethod
    def _zero_strength(slice_: Slice, raw_estimate: float, c: float,
                       tan_phi: float) -> bool:
        """True when the slice enters its solver with NO shear strength
        because the stress its envelope was read at is negative (v0.1.213,
        D84).

        Every method reads the envelope once per slice at an effective
        normal stress and clips a negative one to zero (see the docstring of
        :meth:`_local_c_phi`). With Mohr-Coulomb that is harmless, since c'
        and tan(phi') do not depend on the point. With a curve through the
        origin, a power curve with ``c = d = 0``, the tangent at zero is
        zero and the slice resists nothing. On a first pass that stress is
        the Fellenius estimate, which can be negative where the solution is
        not; on the passes of ``base.self_consistent_envelope`` it is the
        stress of the method's own solution, and a flagged slice is then a
        base in tension.

        ``raw_estimate`` is the stress (or force) BEFORE the clip; only its
        sign is read. ``c`` and ``tan_phi`` are what the linearisation
        returned, suction cohesion included. A material with no strength at
        either probe stress is strengthless by definition and is not
        flagged: the note this feeds is about strength LOST to the stress it
        was read at, not about a soil that never had any.

        v0.1.218 (D207) -- the probes set the VERTICAL effective stress too.
        SHANSEP and Vertical Stress Ratio read σ'v, not σ'ₙ, and since this
        version a slice whose σ'v is zero or negative (an artesian column)
        gets τ = A, or ``min_strength``, instead of the frictional su(σ'ₙ)
        SHANSEP used to fall back to. With both at zero that is no strength
        at all, and probing σ'ₙ alone would have read the soil as
        strengthless by definition and said nothing. The models that do not
        read σ'v ignore it, so their answer does not change.
        """
        if raw_estimate >= 0.0 or c > 0.0 or tan_phi > 0.0:
            return False
        material = getattr(slice_, "material", None)
        if material is None:
            return False
        for probe in BishopSimplified._STRENGTH_PROBES:
            c1, t1 = BishopSimplified._local_c_phi(slice_, material, probe,
                                                   sigma_v_probe=probe)
            if c1 > 0.0 or t1 > 0.0:
                return True
        return False

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    def _general_moment_fos(self, project, surface, slices, s_list,
                            kh, kv, slide_sign, sup) -> LEMResult:
        """Bishop on a surface that is not a circle: real moments about an
        axis, written as cross products by :mod:`ogr_slip2d.moment_balance`.

        Every sign in that module comes from the geometry rather than from a
        hand-derived arm, and the reason is recorded there: three earlier
        attempts at this got one wrong each time.

        v0.1.105 — two terms of this balance were wrong, and both only with
        loads the two reference surfaces do not carry, which is why v0.1.92
        published them marked "unvalidated" and nothing caught them:

        * the **horizontal water thrust had no moment at all**. On the
          non-circular surface of verification problem 42 the buoyant identity
          of Duncan and Wright (2005) — total weights plus u plus the boundary
          water forces must equal buoyant weights with no water — came out at
          −26.35 %, against −0.01 % on a circle. With the term: −0.51 %.
        * the **seismic force was applied in +x whatever the slope did**. It
          is a magnitude, so it needs the failure sense; see the module
          docstring for the mirrored-slope measurement.

        Reference for the method: Bishop (1955); the general form with a
        moment axis follows Abramson, Lee, Sharma & Boyce (2001), which the
        reference's documentation cites for the equations of every method.

        v0.1.390 (V11 of the compute audit) — the passes of one call share
        what does not read F, as the circular path's do since v0.1.384 (V6).
        The first pass keeps, per slice, its loads, the trigonometry, the
        envelope's linearisation and the zero-strength flag, the numerator
        of Q and the support's load and force; later passes form only
        m_alpha, Q and the base normal, with the same operations in the same
        order. The moment sum's geometry (``moment_balance.moment_geometry``,
        v0.1.389) is built once, at the end of the first pass, where the
        whole sum was. A slice a PASSIVE support crosses, whose load is
        ``t_passive / F``, is computed whole every pass. Both live in this
        call: each pass of the envelope and each drawdown stage has its own.
        Tutorial 20 made 59 510 passes in 6573 calls, 31.9 s of 57.5.
        """
        from ..moment_balance import axis_for, moment_geometry, moment_terms_at
        from ..support_integration import (support_failure_details,
                                           support_force_on_slice,
                                           support_moments,
                                           support_vertical_load)

        axis = axis_for(project, surface)
        rows = [None] * len(s_list)
        geometry = None

        fos = max(0.05, self.initial_fos)
        converged = False
        iterations = 0
        # v0.1.210 (D172) -- the support load each slice's stress estimate
        # carried in the LAST pass, published so the checks linearise the
        # envelope where this solver did. See the circular path.
        sigma_load = None
        support_force = None   # v0.1.221 (D212), as sigma_load
        # v0.1.213 (D84) -- the slices of the LAST pass that entered with no
        # strength because their estimate was clipped; see ``_zero_strength``.
        zero: list[int] = []
        # v0.1.561 (D536) -- the slices of the LAST pass whose strength was
        # floored at zero; see ``_floored_term``.
        floored: list[int] = []
        for it in range(1, self.max_iterations + 1):
            iterations = it
            forces = []
            weights = []
            resisting = []
            normals = []
            tangential = [0.0] * len(s_list) if sup.present else None
            tangential_passive = [0.0] * len(s_list) if sup.present else None
            sigma_load = [0.0] * len(s_list) if sup.present else None
            support_force = [None] * len(s_list) if sup.present else None
            zero = []
            floored = []
            for i_s, s in enumerate(s_list):
                row = rows[i_s]
                if row is not None:
                    (f, w, w_n, cos_a, sin_a, max_cos, mob, num, flagged,
                     load, sf) = row
                    if sup.present:
                        sigma_load[i_s] = load
                        support_force[i_s] = list(sf)
                    if flagged:
                        zero.append(i_s)
                    m_alpha = cos_a + mob / fos
                    if abs(m_alpha) < 1e-6:
                        return LEMResult(
                            fos=None, converged=False, iterations=iterations,
                            method_id=self.METHOD_ID, surface=surface,
                            slices=slices,
                            **msg.failure(msg.M_ALPHA_COLLAPSED,
                                          value=m_alpha, slice=s.index),
                            reason=REASON_M_ALPHA_COLLAPSED)
                    q = num / m_alpha
                    if (q < 0.0 and m_alpha > 0.0
                            and self.zero_strength_in_tension):
                        q = 0.0
                        floored.append(i_s)
                    normal = (w_n - (q / fos) * sin_a) / max_cos
                    forces.append(f)
                    weights.append(w)
                    resisting.append(q)
                    normals.append(normal)
                    if tangential is not None:
                        tangential[i_s] = sup.t_active[i_s]
                        tangential_passive[i_s] = sup.t_passive[i_s]
                    continue
                f = slice_forces(s, kh, kv)
                w = f.w_total
                alpha = slide_sign * s.base_angle
                # v0.1.137 — the support's line load joins the slice's own
                # vertical equilibrium, exactly as on the circular path and
                # as ``interslice.prepare_rows`` already did for the
                # complete-equilibrium methods. ``w`` itself stays the SOIL
                # weight: the driving moment below takes the support's
                # moment from ``sup`` and the two tangential lists, so
                # feeding it here as well would count that force twice.
                w_n = w
                load = sf = None
                if sup.present:
                    load = support_vertical_load(
                        sup, i_s, s.base_angle, slide_sign, fos)
                    w_n += load
                    sigma_load[i_s] = load
                    # v0.1.221 (D212) -- the same force, whole, at the same F.
                    sf = support_force_on_slice(
                        sup, i_s, s.base_angle, slide_sign, fos)
                    support_force[i_s] = list(sf)
                n_est = w_n * math.cos(s.base_angle)
                raw = n_est - s.pore_pressure * s.base_length
                sigma = max(0.0, raw)
                sigma /= max(s.base_length, 1e-9)
                # v0.1.213 (D84) -- or where the method's own solution put
                # this base, on the passes of ``self_consistent_envelope``.
                imposed = self._imposed_stress(i_s)
                if imposed is not None:
                    raw, sigma = imposed, max(0.0, imposed)
                c, tan_phi = self._local_c_phi(s, s.material, sigma)
                # v0.1.213 (D84) -- reported, not changed; see
                # ``_zero_strength``.
                flagged = (raw < 0.0
                           and self._zero_strength(s, raw, c, tan_phi))
                if flagged:
                    zero.append(i_s)
                # The F-free factors, then m_alpha with the operations of the
                # one-line form, in its order: cos a + (sin a * tan phi) / F.
                cos_a = math.cos(alpha)
                sin_a = math.sin(alpha)
                mob = sin_a * tan_phi
                m_alpha = cos_a + mob / fos
                if abs(m_alpha) < 1e-6:
                    return LEMResult(
                        fos=None, converged=False, iterations=iterations,
                        method_id=self.METHOD_ID, surface=surface,
                        slices=slices,
                        **msg.failure(msg.M_ALPHA_COLLAPSED, value=m_alpha,
                                      slice=s.index),
                        reason=REASON_M_ALPHA_COLLAPSED)
                # Q = S·F, the resisting force with the factor divided out.
                num = (c * s.width
                       + (w_n - s.pore_pressure * s.width) * tan_phi)
                q = num / m_alpha
                # v0.1.561 (D536) -- a base strength that would be negative
                # is zero; see ``_floored_term``.
                if (q < 0.0 and m_alpha > 0.0
                        and self.zero_strength_in_tension):
                    q = 0.0
                    floored.append(i_s)
                # N from the slice's own vertical equilibrium, the same one
                # m_alpha comes from. On a circle this force points at the
                # centre and takes no moment; on a polyline it does, and the
                # reference's documentation is explicit that it accounts for
                # it ("the normal force does not pass through the center of
                # rotation").
                max_cos = max(cos_a, 1e-9)
                normal = (w_n - (q / fos) * sin_a) / max_cos
                if not (sup.present and sup.t_passive[i_s]):
                    rows[i_s] = (f, w, w_n, cos_a, sin_a, max_cos, mob, num,
                                 flagged, load, sf)
                forces.append(f)
                weights.append(w)
                resisting.append(q)
                normals.append(normal)
                # A support's TANGENTIAL force acts along the base opposing
                # the slide — the same direction as the shear, so the same
                # sign — but Active and Passive land on OPPOSITE sides of the
                # balance, exactly as they do on the circular path.
                #
                # v0.1.115 — until then both went through ``tangential``,
                # i.e. both were treated as Active, and Bishop answered the
                # same figure for the two settings on every non-circular
                # surface. The claim that "a moment balance has one side" was
                # what justified it, and it is false: a moment balance has a
                # numerator and a denominator like any other, and the
                # reference publishes the pair for moment equilibrium
                # separately from the pair for force equilibrium.
                if tangential is not None:
                    tangential[i_s] = sup.t_active[i_s]
                    tangential_passive[i_s] = sup.t_passive[i_s]

            # v0.1.137 — ``sup`` IS passed now, and that is not a relaxation
            # of the anti-double-counting rule but what the rule asks for.
            # The support appears in this balance exactly once: its NORMAL
            # part as a force at its own application point (``sup``) and its
            # TANGENTIAL part through the two lists. What changed is that
            # ``resisting`` no longer smuggles a second copy of the normal
            # part in as a bolted-on ``T_N·tanφ'``; ``normals`` instead
            # carries the base normal at its true value, support included,
            # which is the force whose moment this axis needs. Spencer and
            # GLE have called ``moment_terms`` this way since v0.1.115.
            if geometry is None:
                geometry = moment_geometry(
                    axis, s_list, weights, kh=kh, kv=kv,
                    sup=sup if sup.present else None,
                    tangential=tangential,
                    tangential_passive=tangential_passive,
                    forces=forces,
                    couple=sup.couple if sup.present else 0.0)
            terms = moment_terms_at(geometry, resisting, normals)
            if abs(terms.driving) < 1e-9:
                return LEMResult(
                    fos=None, converged=False, iterations=iterations,
                    method_id=self.METHOD_ID, surface=surface, slices=slices,
                    **msg.failure(msg.ZERO_DRIVING_MOMENT),
                    reason=REASON_ZERO_DRIVING)
            new_fos = -terms.shear / terms.driving
            if not math.isfinite(new_fos) or new_fos <= 0.0:
                return LEMResult(
                    fos=None, converged=False, iterations=iterations,
                    method_id=self.METHOD_ID, surface=surface, slices=slices,
                    **msg.failure(msg.NON_PHYSICAL_FOS),
                    reason=REASON_NON_PHYSICAL_FOS)
            # v0.1.100 — never on the FIRST pass. The stopping rule is a
            # STEP between two successive iterates, and the initial guess is
            # not an iterate: comparing against it measures the distance from
            # a value chosen by the program, not the distance to a fixed
            # point. Where the map is slow near the guess the two look the
            # same and are not — on the ACADS 1(c) validation case a circle
            # daylighting at 90 deg mapped F = 1.0 to 0.995, inside the
            # model's own tolerance of 0.005, and was published as converged
            # with a factor of safety of 0.995 whose real fixed point is
            # 5.51. It then won the search, 29 % below the published value.
            #
            # The contraction argument that justifies this criterion (see
            # tests/test_convergence_tolerance_v198.py) is about ITERATES; it
            # says nothing about the first step, so the first step does not
            # get to end the iteration.
            #
            # v0.1.534 (D169) -- the step is ABSOLUTE on purpose: the
            # reference documents its tolerance as the difference of factor
            # of safety between two successive iterations, and the bank's
            # .ogr files carry the tolerance of each problem's statement. What
            # that lets through is a factor that approaches the tolerance
            # itself: on 0.0023 a step of 1e-3 is 43 %. The one surface known
            # to reach that (D168's scarp) did so because of the sense of
            # sliding, fixed in ``general_slide_sense``; a relative step
            # would not have given it a factor either (its relative step
            # stayed at 0.27 for ever). Measured over the bank's non-circular
            # populations (`_auditoria/D169_parada/` of manual 02): no
            # surface below 0.1, and of the ones below 1, a relative step
            # tol*min(1, F) moves a few by up to 0.11 % -- all in one model
            # at tolerance 0.005, none of them a minimum.
            if it > 1 and abs(new_fos - fos) < self.tolerance:
                fos = new_fos
                converged = True
                break
            fos = 0.5 * fos + 0.5 * new_fos

        # v0.1.213 (D81) -- the per-slice columns, which this branch left
        # EMPTY from v0.1.92, when it was split off the circular formula,
        # until now: every surface that is not a ``SlipCircle`` -- composite,
        # polyline, weak layer -- published no base normal. Three readers
        # noticed, one of them loudly. The interpretation windows showed a
        # dash, the verification bank published no maximum effective normal
        # stress for 32 of its archived Bishop surfaces, and
        # ``rapid_drawdown._stage1_state`` REFUSES a short list since
        # v0.1.108, so Bishop with a multi-stage drawdown on any non-circular
        # surface came out invalid ("drawdown_not_applicable") every time.
        # From v0.1.92 to v0.1.107, before that guard, it quietly re-solved
        # stage 1 instead.
        #
        # The same function as the circular branch and both Janbu, and not the
        # ``normals`` the loop above just used. They are the same force: the
        # vertical equilibrium of the slice with no inter-slice shear, which
        # is exactly what ``normal`` solves. Since v0.1.216 (D196) they
        # carry the same support load (the column used to leave it out, a
        # limitation all four callers shared; see the docstring below), and
        # they differ in one thing only: the loop's F is the one that
        # ENTERED the last pass, while this is the F returned. One function keeps one meaning for
        # the column on a circle and on a polyline. Fed back into the moment
        # balance about the same axis, Sigma N*f term included (Fredlund and
        # Krahn 1977), the published normals and strengths return the factor
        # of safety: tests/test_bishop_general_base_forces_v1213.py.
        pub_normals, pub_shears, pub_strengths = (
            base_forces_no_interslice_shear(
                s_list, kh, kv, slide_sign, fos,
                envelope_stress=self._envelope_stress,
                support_load=sigma_load, zero_shear=floored))

        return LEMResult(
            fos=fos, converged=converged, iterations=iterations,
            method_id=self.METHOD_ID, surface=surface, slices=slices,
            base_normal_force=pub_normals,
            base_shear_force=pub_shears,
            base_shear_strength=pub_strengths,
            details=support_failure_details(sup, {
                "moment_axis": axis,
                # v0.1.189 (D112). Here ``alpha`` was already turned by
                # ``slide_sign`` before m_alpha was formed (see above), so
                # in the TRUE frame the denominator is
                # ``cos a + slide_sign*sin a*tan phi/F`` -- the same
                # expression the circular branch writes out. The two keys
                # come from ONE local in ONE statement, because while they
                # were two expressions they could drift apart again: that
                # is the lesson D113 left.
                "slide_sign": slide_sign,
                "m_alpha_sign": slide_sign,
                # v0.1.191 (D167) -- the vertical seismic coefficient this
                # method APPLIED, read by ``checks._applied_kv``: the same
                # ``kv`` handed to ``slice_forces``, so the checks load each
                # slice base as the solver did.
                # v0.1.214 (D173) -- and the horizontal one, so the
                # interslice march of the interpretation applies the
                # loads this method did (``compute_interslice_state``).
                "kh": kh,
                "kv": kv,
                # v0.1.210 (D172) -- the support load the last pass added
                # to each slice's stress estimate, read by
                # ``checks._applied_support_load``; None without a support.
                "sigma_support_load": sigma_load,
                # v0.1.221 (D212) -- the whole force of the support on each
                # slice, at the F of the last pass, and its moment about the
                # base midpoint: read by the interslice march. None without
                # a support.
                "support_force": support_force,
                "support_moment": support_moments(sup, s_list),
                # v0.1.213 (D84) -- read by
                # ``analysis_runner.zero_strength_note``.
                "zero_strength_slices": zero,
                # v0.1.561 (D536) -- see ``base.strength_is_negative``.
                "tension_floor": self.zero_strength_in_tension,
                "tension_zero_strength": sorted(floored),
            }),
            **({} if converged else msg.failure(msg.NOT_CONVERGED)),
            reason="" if converged else REASON_NOT_CONVERGED,
        )

    @self_consistent_envelope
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

        kh = project.seismic.kh if project.seismic.enabled else 0.0
        kv = project.seismic.kv if project.seismic.enabled else 0.0

        # Detect sliding direction from the un-seismic driving moment
        slide_sign = slide_sense(slices, kv)
        # v0.1.534 (D168) -- off a circle, the sense the moment balance turns
        # in; see ``general_slide_sense``.
        if GENERAL_SENSE_FROM_ROTATION and not isinstance(surface, SlipCircle):
            slide_sign = general_slide_sense(project, surface, slices, kh, kv)

        # v0.1.64 — support terms, resolved with their SIGNS. The sliding
        # sense has to be known first, which is why this moved below the
        # detection above.
        from ..support_integration import (resolve_support_terms,
                                           support_failure_details,
                                           support_moments)
        sup = resolve_support_terms(project, surface, slices, slide_sign)

        s_list = slices.slices if hasattr(slices, "slices") else slices

        # v0.1.92 — a NON-CIRCULAR surface does not get the formula below.
        #
        # ``Σ W sinα`` over ``Σ Q`` is the driving-over-resisting moment
        # ratio only because a circle's radius is the same for every slice
        # and cancels top and bottom. On a polyline every slice base has its
        # own arm, and the base normal stops pointing at the axis, so it
        # contributes a moment of its own that this form has no term for.
        # The reference's documentation is explicit that it does compute
        # that arm: it states that the normal force does not pass through
        # the centre of rotation, and that a moment arm is calculated for
        # each normal force.
        #
        # Measured on the two reference non-circular surfaces, against the
        # values the reference reports for them:
        #
        #     Ej_1    Σ W sinα form  +2.01 %      full moments  -0.01 %
        #     Ej_2    Σ W sinα form  +4.06 %      full moments  -0.14 %
        #
        # The circular path below is left untouched rather than expressed
        # through the general one, so no circle can move: the two are not
        # bit-identical anyway, because the circular formula idealises each
        # slice base as an ARC of arm R while the general one takes the
        # straight CHORD the slicer actually built. That difference is
        # O(theta^2) per slice — 0.055 to 0.067 % over these models with 25
        # slices — and it is a real modelling choice, not an error. Applying
        # the general form to circles would therefore have moved every
        # validated result by half a per mil for no gain.
        #
        # v0.1.105 — the dispatch moved UP here, ahead of the circular
        # denominator it was sitting behind. That denominator is discarded
        # for a polyline, but the two guards it feeds were not: a
        # non-circular surface could be answered "zero driving moment", or
        # marked inadmissible for support, on the strength of a number
        # nothing was going to use. Both guards belong to the circular
        # formula, and ``_general_moment_fos`` has always carried its own.
        if not isinstance(surface, SlipCircle):
            return self._general_moment_fos(
                project, surface, slices, s_list, kh, kv, slide_sign, sup)

        # Driving moment (denominator of Bishop's FoS expression), without
        # and with the Active supports. v0.1.220 (D210) -- written once, in
        # :func:`circle_driving_sum`, for this solver and for the back
        # analysis, which rebuilt it by hand and drifted from it.
        driving_no_support, denominator = circle_driving_sum(
            s_list, surface, kh, kv, slide_sign, sup)
        # How much of the driving moment the Active supports have taken
        # away. Reported rather than judged: as T_S approaches D the
        # factor of safety grows without bound, which is arithmetically
        # right and physically meaningless, and no threshold separating
        # the two is defensible enough to hard-code.
        active_ratio = (
            sup.moment_active / driving_no_support
            if sup.present and abs(driving_no_support) > 1e-9 else 0.0
        )

        # The guard v0.1.15 worried about, made explicit. Reusing the
        # admissibility channel of v0.1.32 keeps the surface in the
        # evaluation list — search algorithms need the feedback — while
        # excluding it from the choice of critical surface.
        if sup.present and denominator <= 0.0:
            return LEMResult(
                fos=None,
                converged=False,
                iterations=0,
                method_id=self.METHOD_ID,
                surface=surface,
                slices=slices,
                admissible=False,
                **msg.inadmissible(msg.ACTIVE_SUPPORT_EXCEEDS_MOMENT),
                reason=REASON_ACTIVE_SUPPORT_EXCEEDS_DRIVING,
            )

        if abs(denominator) < 1e-9:
            return LEMResult(
                fos=None,
                converged=False,
                iterations=0,
                method_id=self.METHOD_ID,
                surface=surface,
                slices=slices,
                **msg.failure(msg.ZERO_DRIVING_MOMENT),
                reason=REASON_ZERO_DRIVING,
            )

        # Iterative fixed-point solve for FoS
        fos = self.initial_fos
        converged = False
        iterations = 0
        # v0.1.74 — the last iterates, for the optional Steffensen
        # acceleration. Kept as a short list rather than three variables
        # so the "clear after using them" step cannot half-happen.
        history: list[float] = []

        # v0.1.210 (D172) -- the support load each slice's stress estimate
        # carried in the LAST pass: the one whose sigma produced the factor
        # returned. Published so ``checks`` linearises the envelope where
        # this solver did; it depends on F only through a PASSIVE support
        # (``t_passive / F``), so it is captured, not recomputed at the end.
        sigma_load = None
        support_force = None   # v0.1.221 (D212), as sigma_load
        # v0.1.213 (D84) -- as in ``_general_moment_fos``.
        zero: list[int] = []
        floored: list[int] = []   # v0.1.561 (D536), as ``zero``
        imposed = self._imposed_reader()
        memo: dict = {}   # v0.1.384 (V6): what the passes of this solve share
        for it in range(1, self.max_iterations + 1):
            iterations = it
            # v0.1.220 (D210) -- the resisting sum at this F, from the one
            # function the back analysis also calls; see
            # :func:`x0_resisting_pass` for what enters each term.
            pas = x0_resisting_pass(s_list, kh, kv, slide_sign, sup, fos,
                                    imposed, memo=memo,
                                    floor=self.zero_strength_in_tension)
            sigma_load, zero = pas.sigma_load, pas.zero
            support_force = pas.support_force
            floored = pas.floored
            if pas.collapsed is not None:
                index, m_alpha = pas.collapsed
                return LEMResult(
                    fos=None,
                    converged=False,
                    iterations=iterations,
                    method_id=self.METHOD_ID,
                    surface=surface,
                    slices=slices,
                    **msg.failure(msg.M_ALPHA_COLLAPSED, value=m_alpha,
                                  slice=index),
                    reason=REASON_M_ALPHA_COLLAPSED,
                )

            # Passive supports add their resisting tangential component
            # to the numerator; the Active ones already came off the
            # denominator before the iteration started.
            numerator = pas.total + sup.moment_passive

            # ``new_fos <= 0`` has to stop the iteration, not just a
            # non-finite one. The next pass computes tan(phi)/F, so a zero
            # F raises ZeroDivisionError before the m_alpha guard below can
            # ever run — that is the crash a strengthless surface used to
            # cause, and this is the backstop for any OTHER route to the
            # same place (a cancelling numerator, a negative driving term).
            # ``_general_moment_fos`` has always had this guard; the
            # circular path is the one that was missing it.
            new_fos = numerator / denominator
            if not math.isfinite(new_fos) or new_fos <= 0.0:
                finite = math.isfinite(new_fos)
                return LEMResult(
                    fos=None,
                    converged=False,
                    iterations=iterations,
                    method_id=self.METHOD_ID,
                    surface=surface,
                    slices=slices,
                    **(msg.failure(msg.NON_PHYSICAL_FOS_ITERATION,
                                   value=new_fos) if finite
                       else msg.failure(msg.NON_FINITE_FOS_ITERATION)),
                    reason=REASON_NON_PHYSICAL_FOS,
                )

            # See the note in ``_general_moment_fos``: the first step is
            # measured from the initial guess, not from an iterate.
            if it > 1 and abs(new_fos - fos) < self.tolerance:
                fos = new_fos
                converged = True
                break
            fos = new_fos

            # Steffensen: extrapolate from every third iterate. The
            # convergence test above is unchanged, so the option changes
            # how fast the sequence gets there and not what it is
            # converging to.
            if self.iterate_steffensen:
                history.append(new_fos)
                if len(history) >= 3:
                    accelerated = self.aitken(*history[-3:])
                    history.clear()
                    if accelerated is not None:
                        fos = accelerated

        # ---- Post-processing per slice (diagnostics) ---------------
        normals, shears, strengths = base_forces_no_interslice_shear(
            s_list, kh, kv, slide_sign, fos,
            envelope_stress=self._envelope_stress,
            support_load=sigma_load, zero_shear=floored)

        return LEMResult(
            fos=fos,
            converged=converged,
            iterations=iterations,
            **({} if converged else msg.failure(msg.NOT_CONVERGED)),
            reason="" if converged else REASON_NOT_CONVERGED,
            method_id=self.METHOD_ID,
            surface=surface,
            slices=slices,
            base_normal_force=normals,
            base_shear_force=shears,
            base_shear_strength=strengths,
            details=support_failure_details(sup, {
                "active_support_ratio": active_ratio,
                # v0.1.189 (D112) -- read by ``checks._denominator_sign``.
                # This IS the sign the m_alpha of this iteration carried.
                "slide_sign": slide_sign,
                "m_alpha_sign": slide_sign,
                # v0.1.191 (D167) -- see the non-circular exit.
                # v0.1.214 (D173) -- and the horizontal one, so the
                # interslice march of the interpretation applies the
                # loads this method did (``compute_interslice_state``).
                "kh": kh,
                "kv": kv,
                # v0.1.210 (D172) -- see above; None without a support.
                "sigma_support_load": sigma_load,
                # v0.1.221 (D212) -- the whole force of the support on each
                # slice, at the F of the last pass, and its moment about the
                # base midpoint: read by the interslice march. None without
                # a support.
                "support_force": support_force,
                "support_moment": support_moments(sup, s_list),
                # v0.1.213 (D84) -- see the non-circular exit.
                "zero_strength_slices": zero,
                # v0.1.561 (D536) -- see ``base.strength_is_negative``.
                "tension_floor": self.zero_strength_in_tension,
                "tension_zero_strength": sorted(floored),
            }),
        )


# ======================================================================
# v0.1.220 (D210) -- the sums of the two methods with no inter-slice shear,
# at a FIXED factor of safety, written once.
#
# The back analysis of support force (``ogr_slip2d.back_analysis``) holds F
# at the target and solves the balance for a force. It used to rebuild the
# two sums by hand, and each rebuild drifted from the solver it copied: the
# earthquake's arm (D170), the n_alpha of Janbu (v0.1.202), where a curved
# envelope is read (D204) and, reported in D210, the ponded water and its
# thrust, Bishop's weight arm and Janbu's sense of sliding. Measured with
# Bishop at its own factor of safety: +3.40 kN/m on the circle of problem 41
# with a power curve and +7 kN/m on a 2:1 slope, where the force must be
# zero. So the solvers expose their sums here and the back analysis calls
# the same functions: what the method does is what the back analysis
# undoes, supports included (decision of the owner, 2026-09-28: the force
# found is the one ADDED to the model's own reinforcement).


def slide_sense(slices, kv: float) -> float:
    """Bishop's sense of sliding: the sign of ``sum W(1 + kv) sin a`` over
    the soil, loads included and ponded water not (v0.1.220, D210: out of
    ``compute_fos`` so the back analysis asks the method instead of
    guessing). Janbu has its own rule, :func:`janbu.slide_sense`."""
    driving_raw = sum(
        seismic_vertical_load(s, kv) * math.sin(s.base_angle)
        for s in slices
    )
    return 1.0 if driving_raw >= 0 else -1.0


#: v0.1.534 (D168) -- the general branch takes its sense of sliding from the
#: rotation of the moment balance (``general_slide_sense``) instead of from
#: ``slide_sense``. Off, for the A/B: the v0.1.533 behaviour.
GENERAL_SENSE_FROM_ROTATION = True


def general_slide_sense(project, surface, slices, kh: float,
                        kv: float) -> float:
    """Bishop's sense of sliding on a surface that is NOT a circle: the
    sense the moment balance about the axis turns in (v0.1.534, D168).

    Bishop's base shear enters the general branch twice, and it is one
    force: in each slice's vertical equilibrium, ``N cos a + (S/F) sin a =
    W`` with ``a = slide_sign * base_angle``, which gives the normal and
    m_alpha; and in the moment balance about the axis (Fredlund and Krahn
    1977), where ``moment_balance.moment_geometry`` gives it a direction per
    slice from the rotation of the block, ``rotation_sense``. The two have
    to push the same way.

    ``slide_sense`` -- the sign of ``sum W(1 + kv) sin a`` -- is the CIRCLE's
    reading of that sense. On a circle ``sin a = (x - xc)/R``, so the sum is
    minus the weight's moment about the centre over R and the two readings
    are the same thing. On a polyline they are not, and they can disagree:
    on the phi = 0 scarp of the bank's D168 (36 m at beta, ends fixed at
    (20, 30) and (100, 10)) the sum changes sign between 76.445 and 76.45
    deg while the block keeps turning the same way. Up to v0.1.533 the
    shear of all 30 slices then pushed one way in the vertical equilibrium
    and the other in the moment balance, the equation had no positive root,
    and the iteration crawled to the spurious fixed point F = 0 (where the
    normals go as 1/F): 0.0044 at 76.45 deg after 0.8203 at 76.445, and
    0.002303 at 78 deg, converged and admitted by the m-alpha check. With
    this sense: 0.8205 and 0.8962. In the bank's non-circular Bishop
    searches 1001 of 160 185 evaluated surfaces had the two readings
    opposite, none of them a minimum, and none would have become one
    (`_auditoria/D168_normal/` of manual 02).

    The weights are the ones the moment balance itself is built with
    (``slice_forces(s, kh, kv).w_total``) and the axis the one it turns
    about (``axis_for``), so the sense returned is exactly ``-rotation`` of
    that balance. The sign convention: ``rotation_sense`` is +1 for a block
    whose weight turns it counter-clockwise, which for a base angle measured
    as ``atan(dy/dx)`` is ``slide_sign = -1`` -- the same pairing as on a
    circle.
    """
    from ..moment_balance import axis_for, rotation_sense
    s_list = slices.slices if hasattr(slices, "slices") else slices
    weights = [slice_forces(s, kh, kv).w_total for s in s_list]
    return -rotation_sense(axis_for(project, surface), s_list, weights)


def circle_driving_sum(slices, circle, kh: float, kv: float,
                       slide_sign: float, sup) -> tuple[float, float]:
    """Bishop's driving moment on a circle over R, as ``(without the Active
    supports, with them)`` (v0.1.220, D210; moved out of ``compute_fos``
    unchanged, so the solver's factor is bit for bit what it was).

        sum s*W_total*weight_arm_ratio + sum kh*W_soil*(y_c - y_g)/R
            - s*M_water/R - s*couple/R  [- moment_active]

    Only a circle reaches this, so the terms are never skipped. Before
    v0.1.105 they were guarded by ``circle_R is not None`` AND the
    non-circular surface still ran the loop, which is how a polyline came to
    lose its seismic and water moments without anything saying so.
    """
    denominator = 0.0
    circle_R = circle.radius
    circle_yc = circle.centre_y
    for s in slices:
        f = slice_forces(s, kh, kv)
        # v0.1.61 — the gravity driving term uses the TOTAL vertical
        # load (soil + ponded water); both act at the slice's x, so
        # they share the moment arm R·sin α.
        # v0.1.100 — the arm of this vertical load is a GEOMETRIC
        # quantity, not the sine of the base angle; the two coincide
        # only while the base is the tangent at the slice's own x.
        # See ``Slice.weight_arm_ratio``.
        denominator += slide_sign * f.w_total * s.weight_arm_ratio
        # v0.1.219 (D206) -- ``if kh``, not ``if kh > 0``: a negative
        # coefficient was skipped here while every force sum applied it,
        # so one model gave a method-dependent answer. The input refuses
        # kh < 0 (``rules.seismic_coefficient_refusal``); a value that
        # arrives anyway is applied the same way everywhere.
        if kh:
            y_cg = 0.5 * (
                0.5 * (s.top_y_left + s.top_y_right)
                + 0.5 * (s.base_y_left + s.base_y_right)
            )
            arm = (circle_yc - y_cg) / circle_R
            denominator += f.h_seismic * arm
        # v0.1.61 — horizontal water forces (ponded water on the slope,
        # water in a tension crack). A force F_h at elevation y has CCW
        # moment (y_c − y)·F_h about the centre; the driving moment is
        # measured as −slide_sign·M/R in the same normalised units as
        # Σ W sin α, which is what makes the seismic term above take the
        # form it has.
        denominator += (
            -slide_sign * f.water_moment_about(circle_yc) / circle_R
        )

    # v0.1.64 — Active supports subtract their resisting tangential
    # component from the DRIVING side, per the reference:
    #     F_act = (R + T_N·tanφ') / (D − T_S)
    #     F_pas = (R + T_N·tanφ' + T_S) / D
    # This replaces the v0.1.15 convention, which added abs(T_S) to
    # the numerator for both kinds. That was numerically stable but
    # it made the factor of safety symmetric under a 180° flip of the
    # support: a bolt pushing the mass downhill improved it by exactly
    # as much as one holding it back. The instability it was avoiding
    # is real, and is handled by the solver by marking the surface
    # INADMISSIBLE rather than by discarding the sign.
    if sup.present and sup.couple:
        # v0.1.122 -- the couple left over when a support's resultant
        # acts somewhere other than where it crosses the surface. Same
        # normalisation as the horizontal water moment two lines up: a
        # CCW moment enters the driving side as -slide_sign*M/R.
        denominator += -slide_sign * sup.couple / circle_R

    driving_no_support = denominator
    # v0.1.178 (D144) -- the MOMENT of the reinforcement and not its
    # projection on the chord. Everything else in this sum is a moment
    # about the centre divided by R -- the weight's, through
    # ``weight_arm_ratio``; the water's; the couple's -- and until this
    # version the support's was the one term formed from an angle
    # instead of from the geometry. See ``SupportTerms.moment_active``.
    denominator -= sup.moment_active
    return driving_no_support, denominator


def _floored_term(num: float, den: float, i_s: int, out,
                  floor: bool) -> float:
    """One slice's term ``num / den`` of :func:`x0_resisting_pass`, which is
    its base strength ``c*l + (N - u*l)*tan phi`` (over cos a for Janbu),
    floored at zero when it would be negative (v0.1.561, D536) and
    ``floor``, the method's ``zero_strength_in_tension``, says so. Only where the denominator is
    positive: with m_alpha < 0 the quotient's sign says nothing about the
    strength's, and the m-alpha check is what speaks for that slice."""
    q = num / den
    if q < 0.0 and den > 0.0 and floor:
        out.floored.append(i_s)
        return 0.0
    return q


@dataclass(slots=True)
class X0Pass:
    """One pass of :func:`x0_resisting_pass` (v0.1.220, D210)."""

    #: The sum of the per-slice terms, WITHOUT the Passive supports' term,
    #: which each method writes in its own units (a moment over R in
    #: Bishop, a force over cos a in Janbu).
    total: float = 0.0
    #: The support load each slice's stress estimate carried, published as
    #: ``details["sigma_support_load"]`` (D172); None without a support.
    sigma_load: Optional[list] = None
    #: v0.1.221 (D212) -- the whole force the support put on each slice in
    #: this pass, ``[f_x, f_y]``, published as ``details["support_force"]``
    #: for the interslice march; None without a support.
    support_force: Optional[list] = None
    #: The slices that entered with no strength because the stress their
    #: envelope was read at is negative (D84).
    zero: list = field(default_factory=list)
    #: ``(slice index, denominator)`` when a denominator vanished; the sum
    #: is then incomplete, and each caller says so in its own words.
    collapsed: Optional[tuple] = None
    #: v0.1.561 (D536) -- the slices whose term was negative, a base whose
    #: strength c*l + (N - u*l)*tan phi would be negative, and was taken as
    #: zero (the method's ``zero_strength_in_tension``).
    floored: list = field(default_factory=list)


def x0_resisting_pass(slices, kh: float, kv: float, slide_sign: float, sup,
                      fos: float, imposed=None, *,
                      janbu: bool = False, memo: Optional[dict] = None,
                      floor: bool = True
                      ) -> X0Pass:
    """The resisting sum of Bishop (1955) or Janbu (1954) at the factor of
    safety ``fos``, held fixed:

        sum [c*b + (W - u*b)*tan phi] / m_alpha        (Bishop)
        sum [c*b + (W - u*b)*tan phi] / n_alpha        (Janbu, ``janbu``)

    with ``W`` the slice's total vertical load (soil, loads and ponded
    water, ``SliceForces.w_total``) plus the vertical load its supports put
    on it (``support_vertical_load``: a line load joins the vertical
    equilibrium m_alpha comes from, v0.1.137), and the envelope linearised
    at the Fellenius estimate of the stress, or where ``imposed`` says.

    ``imposed(i, slice, W, sigma)`` returns the signed stress to linearise
    slice ``i`` at, or None to keep the estimate ``sigma``; the solvers pass
    the point of their own fixed point (``base.self_consistent_envelope``)
    and the back analysis the slice's own point at ``fos``. It may raise:
    that is the caller's way out, and it propagates.

    v0.1.220 (D210) -- the loops of the two solvers, moved here unchanged so
    that the back analysis evaluates the very sum the method solves.

    v0.1.384 (V6 of the compute audit) -- ``memo``, a dict the caller keeps
    for the passes of ONE solve (a fresh one per ``compute_fos``, so each
    pass of the envelope and each drawdown stage has its own). The first
    pass fills it with what does not read F, per slice: the numerator term,
    the trigonometry, the envelope's linearisation and the zero-strength
    flag, the support's load and force. Later passes form only the
    denominator and the quotient, with the same operations in the same
    order, so every float is the one a full pass would give. Not stored: a
    slice a PASSIVE support crosses, whose load is ``t_passive / F`` (the
    test of ``support_vertical_load``, mirrored), which is computed whole
    every pass. It relies on ``imposed`` answering the same for a slice in
    every pass of the solve, as ``LEMMethod._imposed_reader`` does; the back
    analysis, whose ``imposed`` may raise, passes no memo.
    """
    s_list = slices.slices if hasattr(slices, "slices") else slices
    out = X0Pass(sigma_load=[0.0] * len(s_list) if sup.present else None,
                 support_force=[None] * len(s_list) if sup.present else None)
    if sup.present:
        # Only a reinforced surface pays for the import (every pass).
        from ..support_integration import (support_force_on_slice,
                                           support_vertical_load)
    rows = None
    if memo is not None:
        rows = memo.get("rows")
        if rows is None:
            rows = memo["rows"] = [None] * len(s_list)
    total = 0.0
    for i_s, s in enumerate(s_list):
        row = rows[i_s] if rows is not None else None
        if row is not None:
            num, trig, mob, flagged, load, force = row
            if sup.present:
                out.sigma_load[i_s] = load
                out.support_force[i_s] = list(force)
            if flagged:
                out.zero.append(i_s)
            den = trig * (1.0 + mob / fos) if janbu else trig + mob / fos
            if abs(den) < 1e-6:
                out.collapsed = (s.index, den)
                out.total = total
                return out
            total += _floored_term(num, den, i_s, out, floor)
            continue
        # v0.1.61 — the base normal follows from the VERTICAL
        # equilibrium of the slice, so it carries the ponded-water
        # weight but not the horizontal thrust, exactly as the
        # horizontal seismic force is absent from this side too.
        W_eff = slice_forces(s, kh, kv).w_total
        b = s.width

        # v0.1.137 — the support is a LINE LOAD on this slice, so it
        # joins the vertical equilibrium m_alpha comes from instead of
        # being bolted on outside it. See
        # ``support_integration.support_vertical_load``.
        load = force = None
        if sup.present:
            load = support_vertical_load(
                sup, i_s, s.base_angle, slide_sign, fos)
            W_eff += load
            out.sigma_load[i_s] = load
            # v0.1.221 (D212) -- the same force, whole, at the same F.
            force = support_force_on_slice(
                sup, i_s, s.base_angle, slide_sign, fos)
            out.support_force[i_s] = list(force)

        N_est = W_eff * math.cos(s.base_angle)
        raw = N_est - s.pore_pressure * s.base_length
        N_eff_est = max(0.0, raw)
        sigma_n_eff = N_eff_est / max(s.base_length, 1e-9)
        # v0.1.213 (D84) -- or where the method's own solution put this
        # base, on the passes of ``self_consistent_envelope``.
        if imposed is not None:
            forced = imposed(i_s, s, W_eff, sigma_n_eff)
            if forced is not None:
                raw, sigma_n_eff = forced, max(0.0, forced)

        c, tan_phi = BishopSimplified._local_c_phi(s, s.material,
                                                   sigma_n_eff)
        # v0.1.213 (D84) -- reported, not changed; see ``_zero_strength``.
        flagged = (raw < 0.0
                   and BishopSimplified._zero_strength(s, raw, c, tan_phi))
        if flagged:
            out.zero.append(i_s)

        # The F-free factors of the denominator, then the denominator with
        # the operations of the one-line form, in its order:
        # (sign * trig(a) * tan phi) / F. A memo row keeps the factors.
        if janbu:
            # n_α = cos²α · (1 + tan α · tan φ' / F)  (with sliding sign)
            trig = math.cos(s.base_angle) ** 2
            mob = slide_sign * math.tan(s.base_angle) * tan_phi
            den = trig * (1.0 + mob / fos)
        else:
            trig = math.cos(s.base_angle)
            mob = slide_sign * math.sin(s.base_angle) * tan_phi
            den = trig + mob / fos
        if abs(den) < 1e-6:
            out.collapsed = (s.index, den)
            out.total = total
            return out

        # [c'·b + (W − u·b)·tan φ'] / m_α   (or / n_α)
        num = c * b + (W_eff - s.pore_pressure * b) * tan_phi
        if rows is not None and not (sup.present and sup.t_passive[i_s]):
            rows[i_s] = (num, trig, mob, flagged, load, force)
        total += _floored_term(num, den, i_s, out, floor)
    out.total = total
    return out


# ======================================================================
# v0.1.216 (D196) -- whether the published normal carries the vertical load
# a support puts on the slice, the load the method's own iteration and, since
# v0.1.210, its checks put there (``sigma_support_load``). A module switch,
# like ``base.ENVELOPE_AT_OWN_STRESS``, so an A/B can rebuild the column as
# it was and a test can demand that it moves (rule 7).
SUPPORT_IN_PUBLISHED_NORMAL = True


def base_forces_no_interslice_shear(
    slices,
    kh: float,
    kv: float,
    slide_sign: float,
    fos: float,
    envelope_stress: Optional[list] = None,
    support_load: Optional[list] = None,
    zero_shear=(),
) -> tuple[list[float], list[float], list[float]]:
    """Per-slice base normal, driving shear and available strength, with X = 0.

    Not "Bishop's block", which is why it does not live inside the class:
    it is the VERTICAL equilibrium of one slice when the inter-slice shear
    is neglected, and that assumption is shared by Bishop (1955) and by
    Janbu (1954, 1973). Eliminating the mobilised base shear
    ``S = [c'*l + (N - u*l)*tan(phi')] / F`` from

        N*cos(alpha) + s*S*sin(alpha) = W

    gives the expression both methods use for the base normal:

        N = [ W - (c'*l*sin(alpha) - u*l*tan(phi')*sin(alpha)) / F ] / m_alpha
        m_alpha = cos(alpha) + s*sin(alpha)*tan(phi') / F

    ``slide_sign`` is a PARAMETER and is deliberately not recomputed here.
    Bishop takes it from ``sign(sum W*(1+kv)*sin alpha)`` and Janbu from
    ``sign(sum W_total*tan alpha)``; each has to hand over the one its own
    iteration used, because ``m_alpha`` is not symmetric in alpha and only
    means something read in the same sense of sliding (the v0.1.82
    anomaly, recorded in AGENTS.md).

    Returns ``(normals, driving_shears, strengths)``, all three FORCES in
    kN/m: the base normal N, the driving force ``s*W*sin(alpha)`` and the
    available shear resistance ``tau_f*l``.

    Four callers since v0.1.213: Bishop on a circle and on any other surface
    (D81), and both Janbu.

    ``support_load`` (v0.1.216, D196) is the vertical load each support put
    on each slice in the method's last pass, the list it publishes as
    ``details["sigma_support_load"]``. It is handed over, never recomputed
    here, because a passive support's load depends on F. With
    ``SUPPORT_IN_PUBLISHED_NORMAL`` it joins ``W`` in the stress estimate
    and in ``N``, so the column is the normal of the method's own
    equilibrium and the one the checks read. Until v0.1.215 "support forces
    do not enter N" was a known limitation carried over from where this
    code used to live: on a nail at -15 deg the crossed slice published
    ``N/l - u`` = 12.83 kPa where the method's own normal gives 32.35. The
    driving column keeps the soil's ``W*sin(alpha)``: the support's
    tangential effect is in the method's own terms, not in a slice's shear.

    ``zero_shear`` (v0.1.561, D536) are the slices the method solved with
    no strength on the base because it would have been negative
    (the method's ``zero_strength_in_tension``): their N is the vertical
    equilibrium with no base shear, ``W / cos(alpha)``, and their strength
    0.

    References: Bishop, A.W. (1955), Geotechnique 5(1), 7-17; Janbu, N.
    (1954, 1973).
    """
    normals: list[float] = []
    shears: list[float] = []
    strengths: list[float] = []
    # v0.1.67 - this block reports what the iteration computed, so it has
    # to use the SAME load. It used to use ``s.weight``, the soil alone,
    # while the iteration uses ``w_total``, soil plus the ponded water
    # standing on the slice. With a reservoir over the slope the reported
    # base normal came out about a THIRD of the one the factor of safety
    # was built from, and that number is what the tensile-stress
    # admissibility check judges.
    #
    # Second correction in the same block: the effective normal stress on
    # the base is ``N/l - u``, with l the BASE LENGTH. It was computed as
    # ``N/b - u`` with b the slice width, which differs by a factor
    # cos alpha - and disagreed with ``checks.base_effective_stresses``,
    # which had it right. Note that the ``u*b`` inside Bishop's FoS
    # numerator is NOT the same quantity and is correct as it stands: it
    # comes from the equilibrium algebra, not from a stress definition.
    with_support = (SUPPORT_IN_PUBLISHED_NORMAL and support_load is not None)
    for i, s in enumerate(slices):
        f = slice_forces(s, kh, kv)
        W_eff = f.w_total
        # v0.1.216 (D196) -- the load the iteration and the checks carry.
        W_n = W_eff
        if with_support and i < len(support_load) and support_load[i]:
            W_n = W_eff + support_load[i]
        l = max(s.base_length, 1e-9)
        alpha = s.base_angle
        N_est = W_n * math.cos(alpha)
        N_eff_est = max(0.0, N_est - s.pore_pressure * l)
        sigma_n_eff = N_eff_est / l
        # v0.1.213 (D84) -- the point the solver itself linearised at, when
        # ``self_consistent_envelope`` imposed one: this N has to be the one
        # of the same straight line.
        imposed = (envelope_stress[i] if envelope_stress is not None
                   and i < len(envelope_stress) else None)
        if imposed is not None:
            sigma_n_eff = max(0.0, imposed)
        c, tan_phi = BishopSimplified._local_c_phi(s, s.material, sigma_n_eff)
        m_alpha = math.cos(alpha) + (
            slide_sign * math.sin(alpha) * tan_phi / fos
        )
        # v0.1.213 (D81) - divided by m_alpha WITH ITS SIGN. It was
        # ``max(abs(m_alpha), 1e-6)``, carried over without a reason from
        # where this code used to live. On a slice with m_alpha < 0, a steep
        # toe base with a large tan(phi')/F, that published a normal of the
        # OPPOSITE sign to the one the vertical equilibrium in the docstring
        # gives. It was also opposite to the one ``checks.base_effective_
        # stresses`` rebuilds, and to the one ``_general_moment_fos`` puts in
        # its own moment balance. The stage-1 state of the multi-stage
        # drawdown reads this column, so there the flipped sign turned a
        # base in tension into a consolidated one. The floor keeps its size
        # and takes the sign; the solvers stop well before it, on
        # |m_alpha| < 1e-6.
        N = (W_n
             - slide_sign * (c * l * math.sin(alpha)) / fos
             + slide_sign * (s.pore_pressure * l * tan_phi
                             * math.sin(alpha)) / fos
             ) / math.copysign(max(abs(m_alpha), 1e-6), m_alpha)
        # v0.1.96 - sigma' is reported WITH ITS SIGN, and the envelope is
        # read at that signed value. It used to be clamped at zero here,
        # and again inside ``MohrCoulomb.shear_strength``, so a base in
        # tension was published with the full cohesion:
        #
        #   Ej_2 piezometrica, dovela 25, sigma' = -11.27 kPa
        #     reference   tau = 15 + (-11.27)*tan 28 deg =  9.005 kPa
        #     clamped     tau = 15 + max(0, -11.27)*... = 15.000 kPa (+66 %)
        #
        # Only water can drive sigma' negative, which is why two dry
        # benchmarks never showed it. The FACTOR OF SAFETY does not move:
        # this runs after convergence and reports, and Bishop's numerator
        # uses ``(W - u*b)*tanphi``, which never passed through here.
        # ``checks.base_effective_stresses`` - the one the Tensile Stress
        # Check reads - has always returned sigma' signed, so the two
        # agree now instead of only one of them being right.
        #
        # The envelope is evaluated through the LINEARISATION rather than
        # through ``shear_strength`` so this stays correct for the
        # non-linear models too: for Mohr-Coulomb it is exact, and for
        # Hoek-Brown it is the tangent at σ' = 0 extended into tension,
        # which is the natural reading and beats truncating. Since v0.1.357
        # (D171) that tangent starts at the envelope's own τ(0) > 0, so in
        # [σt, 0) the extended line runs a little above the exact envelope;
        # measured on the slopes of Hammah et al. (2005), linearising at the
        # base's own σ' instead does not move the factor.
        # Floored at zero because a negative shear STRENGTH is not a
        # physical quantity - that is what the Tensile Stress Check is for.
        sigma_eff = N / l - s.pore_pressure
        c_rep, tan_phi_rep = BishopSimplified._local_c_phi(
            s, s.material, sigma_eff)
        tau = max(0.0, c_rep + sigma_eff * tan_phi_rep)
        if i in zero_shear:
            N = W_n / max(math.cos(alpha), 1e-9)
            tau = 0.0
        normals.append(N)
        shears.append(slide_sign * W_eff * math.sin(alpha))
        strengths.append(tau * l)
    return normals, shears, strengths


# ======================================================================
def driving_shear_forces(
    slices, kh: float, kv: float, slide_sign: float,
) -> list[float]:
    """``s*W_total*sin(alpha)`` on every slice base, in kN/m.

    v0.1.107 - the one meaning ``LEMResult.base_shear_force`` now carries
    in every method. It used to be this in Bishop and Ordinary and the
    MOBILISED shear in the other five that filled it, which is a factor of
    the safety factor apart and was 2.58 against 41.0 on the same slice of
    the same surface - printed under an interface row that says "Driving
    shear W*sin(alpha)". The mobilised shear is not lost: it is exactly
    ``base_shear_strength / fos``, which is what the interpretation window
    already divides for its own "Mobilised shear" row.
    """
    return [slide_sign * slice_forces(s, kh, kv).w_total * math.sin(s.base_angle)
            for s in slices]
