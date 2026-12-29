# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Support integration into LEM solvers.

This module computes the force contribution of each support (bolt /
geosynthetic / pile / etc.) on a slip surface, and produces a list of
``SupportEffect`` records that the LEM solver can sum into its
equilibrium equations.

Implementation follows the reference's convention:

  - Each support intersects the slip surface at a single point (if at
    all). At that point we evaluate ``force_at(distance_from_head)``
    which returns the MINIMUM of all applicable failure-mode capacities
    in kN per unit width of slope.

  - The support force orientation is decided by ``ForceOrientation``:

      * tangent_to_slip:    along the slip-surface tangent, in the sense
        that RESISTS sliding
      * parallel_to_support: along the support axis, HEAD → TAIL, i.e.
        from the slope face towards the anchor — the direction a bolt in
        tension pulls the sliding mass
      * bisector:           halfway between tangent and parallel
      * horizontal:         opposing the sliding direction
      * perpendicular_to_pile: perpendicular to the support axis, on the
        side that resists sliding
      * user_defined:       at ``user_angle_deg`` from horizontal

    Only the first, the fourth and the fifth consult the sliding sense.
    The parallel direction is pure geometry: a bolt whose anchor lies
    downhill of the slip surface genuinely pushes the mass, and saying so
    is the point of publishing the angle.

  - v0.1.124 — a type that declares ``SUPPORTS_SHEAR`` contributes a
    SECOND vector: ``shear_at`` perpendicular to its own axis, on the side
    that opposes the slide, added to the axial one. The reference states
    it in words: "the vector perpendicular to the bolt direction, and
    opposite to the direction of failure, is added to the overall bolt
    capacity vector [...] the support force at the base of the slice is no
    longer parallel to the support but angled in a direction opposite to
    the slip direction". Until this version ``shear_at`` was declared by
    three types, editable and serialised, and read by nobody.

  - The force is then decomposed into HORIZONTAL (H_s) and VERTICAL
    (V_s) components. The slice into whose base x-range the intersection
    falls receives those components, plus a flag for Active vs Passive.

  - Solver-side, for the RATIO methods (Ordinary/Fellenius, Bishop,
    Janbu simplified and corrected), the reference writes one pair of
    equations and OGR follows it literally:

        Active   F = (R + T_N·tan φ') / (D − T_S)
        Passive  F = (R + T_N·tan φ' + T_S) / D

    ``T_S`` is the support force projected ON THE BASE of the slice it
    crosses, and ``T_N`` the projection on the base normal. Both are
    added OUTSIDE the per-slice ``m_α`` / ``n_α`` normalisation, which
    is how the reference writes them.

    v0.1.115 — the SAME split now governs the methods that solve complete
    equilibrium (Spencer, GLE, the two Corps of Engineers, Lowe-Karafiath).
    Until then those five took the support's whole Cartesian resultant as an
    external force on the slice, which had two consequences:

      * Active and Passive came out BIT FOR BIT EQUAL in all five — the
        reference's own Active/Passive case, verification problem 85, gave
        the same six digits either way while Bishop separated them by 20 %.
        A configurable control that cannot move the number is worse than no
        control at all;
      * a PASSIVE support cannot be a Cartesian load at all. Passive
        reinforcement develops only as far as the rest of the slope
        mobilises, so what acts is ``T_S/F`` — and that is exactly what turns
        ``F = R/(D − T)`` into ``F = (R + T)/D``. A resultant stored as
        ``f_h`` / ``f_v`` has nowhere to put that F, which is why one number
        came out for both settings.

    So the support arrives here SPLIT, and every solver reads the split:

      * the NORMAL part is a Cartesian load on the slice (``nf_h`` /
        ``nf_v``) and enters the equilibrium whole in both cases, so
        ``T_N·tan φ'`` falls out of it instead of being added by hand;
      * the TANGENTIAL part is a RESISTANCE on the base, mobilised at
        ``t_active + t_passive/F``, which is the only place the Active /
        Passive flag has any arithmetic effect.

    The ACTIVE answer barely moves under this, and that is the honest
    result: applying ``t_active`` at face value on the base is algebraically
    the same statement as applying the whole resultant as a Cartesian load.
    On the published circle of verification problem 85 the two Corps methods
    and Lowe-Karafiath do not move a digit and Spencer moves 0.07 %. It is
    PASSIVE that changes — from equal-to-Active to within 1.2 % (GLE) and
    4.3 % (Spencer) of what a φ' = 0 circle forces, against 18.6 % and
    27.7 % before.

    The normal part is resolved INSIDE the equilibrium rather than bolted on
    outside ``m_α`` as Bishop does; the difference is second-order and is
    the same modelling choice ``bishop.py`` already documents.

    v0.1.137 — that last sentence was WRONG, and it was wrong in the same way
    the comment it pointed at was: the difference is second-order only while
    the bases are near-horizontal, and between 37° and 81° it is worth 35 %.
    Bishop no longer bolts anything on; it resolves the normal part inside the
    equilibrium exactly as this paragraph describes for the five methods
    above, which is what closed D39/D42/D44.

    v0.1.142 — and neither do the two Janbu, which closes D46. They needed the
    same move plus one more that is theirs alone: their balance is
    ``Σ S·sec α = Σ W·tan α``, so the driving side owes ``T_S·sec α`` where it
    subtracted ``T_S`` raw. All NINE methods now resolve a support the same
    way, and the proof is a closed form rather than a published value — on a
    PLANE the sliding mass is one free body, so every method that closes global
    force equilibrium owes the Coulomb wedge. See
    ``tests/test_janbu_wedge_v1142.py``.

    The reference publishes FOUR equations, not two — one pair for moment
    equilibrium and one for force equilibrium — which is precisely what says
    the distinction is defined for the complete-equilibrium methods too:

        Active   moment  F = M_resisting / (M_overturning − M_reinforcement)
        Active   force   F = τ_available / (τ_required − T_reinforcement)
        Passive  moment  F = (M_resisting + M_reinforcement) / M_overturning
        Passive  force   F = (τ_available + T_reinforcement) / τ_required

    and it attributes the pair to Methods A and B of Duncan & Wright (2005),
    chapter 8. In both of them ``T_N·tan φ'`` is in the NUMERATOR; only the
    tangential term changes sides.

    NOT divided by F. Method B of Duncan & Wright (2005) factors the
    reinforcement by F as well as the soil strength, and this module's
    docstring claimed as much until v0.1.113 — but measured against the
    reference it is wrong: on problem 85, which is the reference's own
    Active/Passive case (Duncan & Wright fig. 6.34), dividing moves the
    published passive value from +0.23 % to −5.91 %.

v0.1.64 — ``resolve_support_terms`` below turns those raw effects into
the two quantities the equilibrium equations actually need, T_S and T_N,
with their SIGNS. Until then only Bishop consumed the effects, and it did
so through ``abs(projection)``, which made a support that pushed the mass
downhill improve the factor of safety exactly as much as one holding it
back — see the header of ``tests/test_supports_all_methods_v164.py``.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional

# Not deferred like the rest of the ``ogr_core.support`` names in this
# module: an ``except`` clause evaluates its expression on every call, and
# ``ogr_core.support`` is already imported by the time any surface is
# priced -- the project that owns the supports came through it.
from ogr_core.support import SupportEvaluationError
from ogr_core.messages import as_nested
from ogr_core.project.rules import support_has_no_length

from . import method_note_messages as MN

#: v0.1.348 (D335) -- the notes of this module carry their codes
_mnote = MN.method_note_text

if TYPE_CHECKING:
    from ogr_core.project import Project
    from ogr_core.support import SupportInstance, SupportType

    from .surface import SurfaceProtocol


@dataclass(frozen=True)
class SupportTerms:
    """Support contributions resolved onto each slice base.

    Every list is indexed by slice. Signs follow the slicer's conventions
    (``+x`` right, ``+y`` up) and the sliding sense passed in:

        t_active   resisting TANGENTIAL force from Active supports [kN/m].
                   Positive opposes sliding. Enters the DRIVING side of
                   the factor of safety as a subtraction.
        t_passive  the same for Passive supports, but it enters the
                   RESISTING side as an addition.
        n_press    NORMAL force pressing the slice onto its base [kN/m].
                   Positive presses, negative lifts. Multiplied by tan φ'
                   it is the frictional resistance the support mobilises,
                   which the previous implementation dropped entirely.
        nf_h, nf_v the NORMAL part alone, back in Cartesian components
                   (+x, +y) [kN/m]. This is the Cartesian LOAD a solver
                   hands to the slice's own equilibrium; the tangential part
                   travels separately through ``t_active`` / ``t_passive``,
                   because only there can it be mobilised at T/F.
                   Identically ``n_press·(sin α, −cos α)``.
        f_h, f_v   the WHOLE resultant per slice, +x and +y [kN/m]. No
                   solver reads it since v0.1.115 — it is what a report or
                   a data tip shows, and what locates the slice a support
                   crossed.
        x_app,     where the resultant acts, force-magnitude weighted when
        y_app      several supports cross the same slice. Needed for the
                   moment of the normal part about a general axis; about a
                   circle's centre that moment is exactly zero, because a
                   base normal passes through the centre.

    The distinction between Active and Passive is, as the reference
    itself admits, partly arbitrary — it is a modelling choice about
    whether a reinforcement is pre-tensioned. What is NOT arbitrary is
    that both must be signed.

    v0.1.115 — ``t_active`` and ``t_passive`` are no longer only the ratio
    methods' business. Every method now takes the tangential part from one
    of these two lists, and the ONLY thing Active and Passive change is
    which side of the fraction bar it lands on. See the module docstring
    for the four published equations that say so.

    v0.1.113 — there used to be a third pair, ``h_active`` / ``h_passive``,
    holding the HORIZONTAL projection, and Janbu was its only consumer.
    The reference resolves a support into exactly two numbers, and writes
    the same two equations for every ratio method:

        Active   F = (R + T_N·tanφ') / (D − T_S)
        Passive  F = (R + T_N·tanφ' + T_S) / D

    ``T_S`` is the component ON THE BASE. Janbu taking the horizontal one
    instead put a 15 % systematic error into every reinforced Janbu run —
    see ``tests/test_support_projection_v1113.py`` for the six published
    planes that measure it. The pair is gone rather than left unused: a
    dead field is an invitation to route a method through it again.
    """

    t_active: list
    t_passive: list
    n_press: list
    nf_h: list
    nf_v: list
    f_h: list
    f_v: list
    x_app: list
    y_app: list
    present: bool = False
    #: v0.1.122 -- the COUPLE left over from applying a resultant somewhere
    #: other than the point where the support crosses the surface. Zero for
    #: every support that acts at its own intersection, which is all seven
    #: types that existed before. One scalar for the whole surface because a
    #: couple is independent of the axis it is measured about; only the four
    #: methods that write a moment equation can honour it, and the ones that
    #: cannot say so rather than ignoring it silently.
    couple: float = 0.0
    #: v0.1.161 -- why a support could not be priced on this surface, empty
    #: when every one of them could. Defect D94: until this version the
    #: answer to an exception was ``_EMPTY_TERMS``, which is the answer to
    #: "this model carries no reinforcement", and no method could tell the
    #: two apart. Last in the field order so the positional ``_EMPTY_TERMS``
    #: below keeps working, and a ``str`` rather than ``Optional[str]`` for
    #: the same reason ``LEMResult.error_message`` is one: a caller that
    #: tests it should not have to know about None as well as "".
    failure: str = ""
    #: v0.1.178 (D144) -- the ACTIVE supports' MOMENT about the surface's
    #: centre of rotation, divided by R, so that it sits in the same
    #: normalised units as every other term of the circular driving sum.
    #:
    #: Why this is not ``total_active_t()``, and why it does not replace
    #: it. The pair above is the force resolved on the CHORD of the slice,
    #: and on the chord it is EXACT: the decomposition is a rotation,
    #: ``nf_h``/``nf_v`` recompose the force bit for bit, the slice's force
    #: equilibrium is written on that same chord since v0.1.100, and the
    #: force branch telescopes because of it (``Σ t_active·sec a = F_h``
    #: whatever the angle). What is NOT exact is the ARM: a circular
    #: moment path multiplies that projection by R, and the chord is not
    #: the tangent of the arc at the point where the support crosses it.
    #: Measured on the reference's verification problem 85 at 50 slices,
    #: chord 50.8600 deg against tangent 50.3024 deg, the moment came out
    #: 1.170 % short and the factor of safety 0.84 % low.
    #:
    #: This is the same split ``Slice.base_angle`` and
    #: ``Slice.weight_arm_ratio`` already make for the WEIGHT, and for the
    #: same reason, written there in v0.1.100: "the chord's own angle is no
    #: longer the tangent at xc, so the moment arm is taken from the
    #: geometry instead of from the angle". The weight got that treatment
    #: and the reinforcement did not.
    #:
    #: On a surface with no centre these hold the chord sum instead, so the
    #: field always means "what the driving side owes this reinforcement".
    #: Zero would have deleted it in silence, which is the lesson of D94.
    moment_active: float = 0.0
    #: The PASSIVE half of the same quantity; it joins the resisting side.
    moment_passive: float = 0.0
    #: v0.1.214 (D150) -- per slice, the COUPLE the normal parts of the
    #: supports crossing it leave about ``(x_app, y_app)``, CCW. The normal
    #: parts of one slice are parallel (all normal to its chord), so their
    #: resultant ``(nf_h, nf_v)`` applied at the |F|-weighted mean point is
    #: the right FORCE but not the right MOMENT: the arm of a sum of forces
    #: is not the sum of the arms unless the weights are the moments. This
    #: is the difference, ``Σ (P_j − P_app) × n_j``, and a couple has the
    #: same value about every axis, so ``moment_terms`` adds it whatever axis
    #: it was given. Filled only for slices crossed by two or more supports
    #: (one support: ``P_j`` IS ``P_app`` and the list stays empty, bit for
    #: bit as before) and only while ``NORMAL_PART_PER_EFFECT`` is on.
    normal_couple: list = field(default_factory=list)
    #: v0.1.221 (D212) -- ``couple`` split by the slice each support acts on:
    #: a couple has the same value about every axis, but a SLICE's own moment
    #: balance (the line of thrust of ``postprocess``) must receive only the
    #: couples of the supports that act on it. Empty when every couple is
    #: zero, which is every support that acts at its own crossing.
    slice_couple: list = field(default_factory=list)
    #: v0.1.559 (D492) -- ``((k, h), ...)``: the interior slice boundaries
    #: (slice order: ``k`` is the face between slices ``k-1`` and ``k``) that
    #: a support's bar crosses between the point where it crosses the slip
    #: surface and its head, when the head is on the sliding mass's side, and
    #: ``h`` the horizontal force the bars carry across that face, positive
    #: against the sliding. See ``HELD_BY_SUPPORT``.
    held_boundaries: tuple = ()
    #: v0.1.624 (spec 012, RF-10) -- ``((|F|, is active), ...)``, one per
    #: support that crosses the surface: what the data tip over a factor of
    #: safety reports of them. Without the support's id, which is drawn at
    #: random: two runs of one model have to publish the same.
    forces: tuple = ()

    def total_active_t(self) -> float:
        """The ACTIVE tangential force on the bases, for FORCE equilibrium.

        Not for a moment: see ``moment_active``.
        """
        return sum(self.t_active)

    def total_passive_t(self) -> float:
        """The PASSIVE tangential force on the bases, for FORCE equilibrium."""
        return sum(self.t_passive)


# ======================================================================
# v0.1.214 (D151) -- a support declared tangent to the slip surface is, on a
# circle, one more BASE SHEAR.
#
# WHAT WAS WRONG, AND WHAT THE RECORD HAD WRONG. D144 (v0.1.178) took the
# moment of every support about the centre as the cross product at its
# crossing, which fixed a first-order error for inclined supports. For a
# ``TANGENT_TO_SLIP`` support it left a second-order one: the force runs
# along the slice's CHORD, the crossing lies ON the chord (``|P − C| < R``),
# and the moment came out ``|F|·a`` with ``a`` the chord's apothem. The
# record read that as a DIRECTION error; measured on the tangential fixture
# of ``tests/test_support_active_passive_v1115.py`` at 40 slices, the arm
# accounts for −3.45e-5 of the moment and the direction for −6.4e-7, so
# pointing the force along the arc's tangent would have left it at
# ``|F|·|P − C|`` and given it a component normal to the chord.
#
# WHAT IT DOES (the owner's decision, 2026-09-27). The circular moment
# equation (Bishop 1955) takes every base shear with arm R — on the arc the
# shear is tangent at every point, so its moment is R times its magnitude
# wherever it acts — while the slice's force balance is written on the
# chord. A support tangent to the surface gets exactly that treatment: its
# axial part keeps the chord's direction in the force balance
# (``n_press = 0``, ``t_active = |F|``) and gets the arm R in the moment,
# ``|F|·R``, which is what the pre-v0.1.178 code gave by the cancellation
# of two errors. A shear vector added to it (``SUPPORTS_SHEAR``) is not
# tangent and keeps the cross product at the crossing, and so does every
# other orientation, bit for bit.
#
# Read at call time by :func:`resolve_support_terms`. Off, the tangent part
# takes D144's cross product again.
TANGENT_AS_BASE_SHEAR = True

# v0.1.214 (D150) -- on a surface with no centre, the moment of the NORMAL
# part of the reinforcement is taken support by support, each at its own
# crossing, through ``SupportTerms.normal_couple``. Off, from the |F|-
# weighted mean of the crossings of each slice, as before v0.1.214. Only a
# slice crossed by two or more supports can differ, and no critical surface
# of the verification bank has one.
NORMAL_PART_PER_EFFECT = True


# Shared "there is no reinforcement here" answer. Immutable in practice:
# every consumer guards on ``present`` before indexing, and the empty
# lists make ``total_*`` return 0.0 without a special case.
_EMPTY_TERMS = SupportTerms([], [], [], [], [], [], [], [], [],
                            False, 0.0)


#: v0.1.553 (D498) -- a surface with no sense of sliding of its own gets no
#: support terms (``_no_sense_of_its_own``). Off, for the A/B: v0.1.552.
NO_SENSE_NO_SUPPORT = True

#: Relative to the sum of the magnitudes: well above the rounding of a sum of
#: a few dozen terms (1e-17 of it on bank problem 85) and far below any
#: surface that slides.
_NO_SENSE_REL = 1e-12


def _no_sense_of_its_own(project, s_list) -> bool:
    """True when the surface has no sense of sliding without its supports.

    The sense every method resolves the supports with is the sign of
    ``sum W(1 + kv) sin a`` (``bishop.slide_sense``, Spencer, GLE, the
    Ordinary). Here that sum vanishes to rounding: the weight drives the
    mass neither way. Only without a horizontal seismic coefficient: ``kh``
    drives a symmetric mass by itself, and the senses the methods read with
    it differ (``janbu.slide_sense`` counts it, ``bishop.slide_sense`` does
    not), so that case is left as it was.
    """
    from .external_forces import seismic_vertical_load

    seismic = getattr(project, "seismic", None)
    if seismic is not None and seismic.enabled:
        if seismic.kh:
            return False
        kv = seismic.kv
    else:
        kv = 0.0
    total = scale = 0.0
    for s in s_list:
        term = seismic_vertical_load(s, kv) * math.sin(s.base_angle)
        total += term
        scale += abs(term)
    return abs(total) <= _NO_SENSE_REL * scale


def _failed_terms(reason: str) -> SupportTerms:
    """The same empty answer, but saying why it is empty (defect D94).

    A separate instance and not a mutation of ``_EMPTY_TERMS``:
    :class:`SupportTerms` is frozen and that one is a SHARED singleton, so
    writing a reason onto it would put this surface's failure on every
    other surface of the run.

    Reached only when the failure happens OUTSIDE the per-support loop --
    the slip polyline, the bond profiles, the type registry -- where there
    is no single support to blame and every one of them is lost. A support
    that cannot be priced on its own is dropped alone, inside
    :func:`compute_support_effects`, and the rest still count.
    """
    return SupportTerms([], [], [], [], [], [], [], [], [],
                        False, 0.0, reason)


def _failure_text(failures) -> str:
    """One sentence for the supports that could not be priced (defect D94).

    Aggregated and not one line per support, for the reason
    ``uncontributing_support_notes`` gives about its own count: the walls
    of the verification bank carry fifteen sheets each, and a per-support
    line would be a wall of warnings where a single line is the same shape
    as every other note in ``warnings``.
    """
    if not failures:
        return ""
    # v0.1.348 (D335) -- with its code; ``why`` is the exception's own
    # message, which is data and is shown as it is
    # v0.1.436 (D415) -- each support with its id kept, so the window names
    # it by its name (or by its class and its head) and never by the id; the
    # English is the same text. ``refs`` of the entries pairs each support
    # with its reason, which the window shows as it is.
    from ogr_core.messages import Joined, joined_name
    if len(failures) == 1:
        sid, why = failures[0]
        return _mnote(MN.SUPPORT_FAILURE_ONE,
                      sid=joined_name(sid or "?", sid), why=str(why))
    return _mnote(MN.SUPPORT_FAILURE_MANY, n=len(failures),
                  entries=Joined(["%s (%s)" % (sid or "?", why)
                                  for sid, why in failures], sep="; ",
                                 refs=[(sid, str(why))
                                       for sid, why in failures]))


#: v0.1.559 (D492) -- the inter-slice thrust test does not count the faces a
#: support's bar holds. The engine puts the whole force of a support on the
#: ONE slice whose base it crosses, as the reference does with its default
#: ("Apply Support Forces to Interslice Boundaries" off: "the support force is
#: only applied at the intersection point of the slip surface and the support
#: (i.e. on the base of a single slice)"; off in all 290 originals of the
#: bank's manual 02). The slices between that point and the plate at the
#: face then hang from the force concentrated on that one slice, and their
#: faces come out in tension: that tension is carried by the bar, which runs
#: through them, and says nothing about whether the SOIL is pulled apart. On
#: the reference's critical circle of bank problem 059 (slope 5, one active
#: tieback from the face at (0, 12)), Spencer's mass from x = 0 to 12.58 had
#: E < 0 on the 18 faces between the face and the slice of the anchor and a
#: jump of +9932 on that slice, margin -0.42: inadmissible, and the search
#: published another mass of the same circle at 0.9758 against the 0.5958 of
#: the reference, whose F_f(lambda) and F_m(lambda) OGR reproduces to 0.05 %.
#: So the thrust test reads, on those faces, the SOIL's normal force: the
#: inter-slice thrust plus the horizontal force the bar carries across the
#: face (the plate pushes the face in and the bar pulls the anchor slice, so
#: the soil between is compressed by it). Only the faces strictly between the
#: crossing and the head, on a support whose head lies on the mass's side of
#: the slip surface: a bolt drawn into the stable ground holds nothing there.
#: Leaving those faces out of the test instead was tried and rejected: it lets
#: spurious lambda roots through (bank 085 active non-circular, Spencer
#: 1.6586 -> 2.2566 against the reference's 1.6736). A module switch, read at
#: call time, for the A/B.
HELD_BY_SUPPORT = True


def _held_boundaries(project, s_list, effects, slide_sign) -> tuple:
    """``((k, h), ...)``: the interior boundaries (slice order) a support's
    bar crosses between the slip surface and its head, and the horizontal
    force it carries across each, positive against the sliding; see
    ``HELD_BY_SUPPORT`` (v0.1.559, D492)."""
    n = len(s_list)
    if n < 2 or not effects:
        return ()
    by_id = {getattr(s, "id", None): s for s in (project.supports or [])}
    # v0.1.568 -- a sheet whose sense the sliding decides (D480) has no
    # head: its end on the mass's side plays that part, whichever end was
    # drawn first. Reading ``head`` here made Spencer's and GLE's thrust
    # test depend on the drawing order that D480 had taken out of the force.
    from ogr_core.support import support_type_pairs
    headless = {id(sup) for sup, st in support_type_pairs(project)
                if sense_from_sliding(st)}
    x0, x1 = s_list[0].base_x_left, s_list[-1].base_x_right
    width = max(x1 - x0, 1e-12)
    tol = 1e-9 * width
    edges = [s_list[k].base_x_left for k in range(1, n)]
    held: dict = {}
    for eff in effects:
        sup = by_id.get(eff.support_id)
        if sup is None or eff.at_head:
            # v0.1.584 (D500) -- a force given at the head enters the mass
            # there: no bar carries it across a boundary.
            continue
        # The head on the sliding mass's side of the slip surface, measured
        # at the crossing with the surface's own slope there, as
        # ``reversed_support_notes`` does: a bolt drawn into the stable
        # ground holds nothing between the surface and its head.
        slope = _slip_tangent_at_x(s_list, eff.intersection_x)
        if slope is None:
            continue
        ends = ((sup.head, sup.tail) if id(sup) in headless
                else (sup.head,))
        on_mass = [e for e in ends
                   if _side_of_slip(e.x, e.y, eff.intersection_x,
                                    eff.intersection_y, slope) > tol]
        if not on_mass:
            continue
        hx = on_mass[0].x
        # The downslope tangent is -slide_sign*(cos a, sin a), so a force's
        # horizontal part resists the sliding with the sign of slide_sign.
        h = slide_sign * eff.force_h
        lo, hi = sorted((eff.intersection_x, hx))
        for k, xk in enumerate(edges, start=1):
            if lo + tol < xk < hi - tol:
                held[k] = held.get(k, 0.0) + h
    return tuple(sorted(held.items()))


def resolve_support_terms(
    project: "Project",
    surface: "SurfaceProtocol",
    slices,
    slide_sign: float,
) -> SupportTerms:
    """Resolve every support onto the base of the slice it crosses.

    ``slide_sign`` is the sense of sliding the caller derived from the
    driving moment: the DOWNSLOPE unit tangent of a base at angle α is

        t_d = −slide_sign · (cos α, sin α)

    which is the vector that makes the weight ``(0, −W)`` produce the
    driving term ``+slide_sign · W · sin α`` every method already uses.
    A support force **F** then contributes ``F · t_d`` to driving, so its
    RESISTING tangential component is ``−F · t_d``.

    The inward base normal is ``n = (−sin α, cos α)``; a force presses the
    slice onto its base by ``−F · n``. A nail perpendicular to the surface
    and pointing into the slope therefore presses (positive), and one
    pointing out of it lifts (negative) — which is the sign the previous
    implementation had no way of expressing, since it kept only
    ``abs`` of the tangential part.

    v0.1.178 (D144) — and the MOMENT is a separate quantity, not that
    projection times an arm. The pair above is exact on the chord, because
    the decomposition is a rotation and the slice's force equilibrium is
    written on the chord; what is not exact is treating the chord as the
    tangent of an arc. So a circular surface also gets

        moment_active / moment_passive = slide_sign ·
            [(x_P − x_c)·F_v − (y_P − y_c)·F_h] / R

    accumulated per effect at its own crossing point ``P``. The sign is not
    invented: the circular driving sum adds ``slide_sign·W·weight_arm_ratio``
    for a weight ``(0, −W)`` at abscissa ``x``, which is ``−slide_sign·M_z/R``
    with ``M_z`` anticlockwise about the centre, and the couple and the
    water moment enter the same way. Only the three circular moment paths
    read it — ``bishop``, ``ordinary`` and ``GLESystem``'s circular branch;
    the force branches and the slice's vertical equilibrium keep the chord
    pair, and a surface with no centre gets the chord sum in these fields
    so that they always mean "what the driving side owes this
    reinforcement".
    """
    # Every method calls this for every trial surface, so the no-support
    # case — which is most models, and all of the validation suite — must
    # cost nothing. Checking before allocating the eight per-slice lists
    # is the difference between a free call and eight allocations per
    # surface per method.
    if not (getattr(project, "supports", None) or ()):
        return _EMPTY_TERMS

    s_list = slices.slices if hasattr(slices, "slices") else slices
    n = len(s_list)
    if n == 0:
        return _EMPTY_TERMS
    # v0.1.553 (D498) -- a reinforcement resists a sense of sliding; it does
    # not supply one. ``slide_sign`` comes from the sign of the surface's own
    # driving sum, and on a surface that has none -- an arc symmetric about
    # its centre on a level crest -- that sign is rounding noise. Bank
    # problem 85 (active tieback): sum W sin(a) = 1.8e-13 on the arc
    # (42.556, 31.0) R 11.101, the noise said -1, the tieback was resolved
    # as ADDING to the driving moment, and an arc that "does not slide"
    # without it won the Bishop search at 1.288 against the reference's
    # 1.558. Ordinary, both Janbus, Spencer and GLE did the same. Such a
    # surface is priced as what it is without the reinforcement, so it gets
    # the method's own verdict on a surface with no driving: the same, with
    # supports or without.
    if NO_SENSE_NO_SUPPORT and _no_sense_of_its_own(project, s_list):
        return _EMPTY_TERMS
    # v0.1.161 -- defect D94. This was ``except Exception: return
    # _EMPTY_TERMS``, and ``_EMPTY_TERMS`` is the answer to "this model
    # carries no reinforcement": every support vanished at once, the
    # surface was priced as a bare slope, and the ``LEMResult`` came back
    # valid, admissible and silent. Measured on the published circle of
    # the reference's verification problem 91 (15 sheets, 30 slices): the
    # factor fell from 0.9835740 to 0.9492211 with Bishop and from
    # 0.9641449 to 0.9295735 with Spencer, which are BIT FOR BIT the two
    # factors of the same model with its supports deleted.
    #
    # Now only ``SupportEvaluationError`` is caught -- what the support
    # layer raises ON PURPOSE where the model cannot be priced -- and the
    # reason travels back on the terms. Anything else raises, which is the
    # policy ``BaseSearch._analyse`` states for the solve it wraps
    # (``ArithmeticError`` and not ``Exception``, because a TypeError is a
    # defect in the code and hiding one costs more than it saves) and the
    # one ``rapid_drawdown`` states for a degradation: it "has to fail
    # loudly rather than quietly analyse something else".
    #
    # ``failures`` is allocated on every reinforced surface, which is one
    # empty list against the eight this function is about to allocate
    # anyway and a solve of a few milliseconds. Counted rather than timed,
    # for the reason v0.1.65 wrote down: an A/B at this size measures the
    # machine, not the change.
    failures: list = []
    try:
        effects = compute_support_effects(project, surface, slices,
                                          failures=failures)
    except SupportEvaluationError as exc:
        return _failed_terms(str(exc))
    if not effects:
        # Still says so when the ONLY reason the list is empty is that
        # every support failed to price: an empty answer and an empty
        # answer with a cause are not the same fact.
        if failures:
            return _failed_terms(_failure_text(failures))
        return _EMPTY_TERMS

    from ogr_core.support import ForceApplication

    # v0.1.178 (D144) -- the centre of rotation, read the way the slicer
    # reads it for ``weight_arm_ratio`` (``getattr``, not
    # ``isinstance(SlipCircle)``): a composite surface carries a centre too
    # and takes the general moment path, so the guard that matters is the
    # caller's, not a type test here. ``None`` means "no centre", and then
    # the moment fields fall back to the chord sum below.
    _cx = getattr(surface, "centre_x", None)
    _cy = getattr(surface, "centre_y", None)
    _radius = getattr(surface, "radius", 0.0) or 0.0
    _circular = _cx is not None and _cy is not None and _radius > 0.0

    t_active = [0.0] * n
    t_passive = [0.0] * n
    moment_active = 0.0
    moment_passive = 0.0
    n_press = [0.0] * n
    f_h = [0.0] * n
    f_v = [0.0] * n
    x_app = [0.0] * n
    y_app = [0.0] * n
    w_app = [0.0] * n  # |F| weights for the application point
    crossings = [0] * n  # supports per slice, for ``normal_couple`` (D150)
    couple = 0.0
    slice_couple = [0.0] * n   # the same, per slice (D212)

    for eff in effects:
        i = eff.slice_index
        if i < 0 or i >= n:
            continue
        a = s_list[i].base_angle
        ca, sa = math.cos(a), math.sin(a)
        # Resisting tangential: −F·t_d  with  t_d = −slide_sign·(cos, sin)
        t_r = slide_sign * (eff.force_h * ca + eff.force_v * sa)
        # Pressing normal: −F·n  with  n = (−sin, cos)
        t_n = eff.force_h * sa - eff.force_v * ca
        # v0.1.178 (D144) -- the MOMENT of this force about the centre,
        # divided by R. The sign convention is not invented here, it is the
        # one the weight already fixes: the circular driving sum adds
        # ``slide_sign*W*weight_arm_ratio`` for a weight ``(0, -W)`` at
        # abscissa ``x``, which is ``-slide_sign*M_z/R`` with ``M_z`` the
        # anticlockwise moment about the centre. The couple below and the
        # water moment in ``bishop``/``ordinary`` enter the same way.
        #
        # Taken PER EFFECT and at ``intersection_*``, and both halves of
        # that matter. Per effect because ``x_app``/``y_app`` is a mean
        # weighted by |F|, and the arm of a sum of forces is not the sum of
        # arms unless the weights are the moments themselves -- with two
        # supports of different orientation on one slice that mean is not
        # where any force acts. At the CROSSING because ``couple`` already
        # carries the move to ``application_*``, and taking it here too
        # would count it twice.
        #
        # The whole cross product is taken, so the NORMAL part is inside
        # it: a force normal to the CHORD is not normal to the ARC and does
        # have a moment about the centre. Adding ``nf_h``/``nf_v`` on top
        # would count that half twice.
        if _circular and TANGENT_AS_BASE_SHEAR and (eff.tangent_h
                                                    or eff.tangent_v):
            # v0.1.214 (D151) -- the part along the slip surface is a base
            # shear: its projection on the chord, which is ±|F|, times the
            # shear's arm R (over R, as everything here). Whatever is left
            # (a nail's dowel vector) is not tangent and keeps the cross
            # product at the crossing.
            m_r = slide_sign * (eff.tangent_h * ca + eff.tangent_v * sa)
            rest_h = eff.force_h - eff.tangent_h
            rest_v = eff.force_v - eff.tangent_v
            if rest_h or rest_v:
                m_r += slide_sign * ((eff.intersection_x - _cx) * rest_v
                                     - (eff.intersection_y - _cy) * rest_h
                                     ) / _radius
        elif _circular:
            m_r = slide_sign * ((eff.intersection_x - _cx) * eff.force_v
                                - (eff.intersection_y - _cy) * eff.force_h
                                ) / _radius
        else:
            m_r = t_r
        if eff.is_active:
            t_active[i] += t_r
            moment_active += m_r
        else:
            t_passive[i] += t_r
            moment_passive += m_r
        n_press[i] += t_n
        f_h[i] += eff.force_h
        f_v[i] += eff.force_v
        # v0.1.115 — weighted by the force MAGNITUDE, not by |F_h| as it was
        # until v0.1.114. The old weight had no answer for a support with no
        # horizontal component: it fell through to the base midpoint, which
        # is not where a vertical anchor acts. The two agree whenever every
        # support crossing a slice is horizontal, which is every case of the
        # validation bank that this weight reaches.
        w = abs(eff.force_magnitude)
        x_app[i] += w * eff.intersection_x
        y_app[i] += w * eff.intersection_y
        w_app[i] += w
        crossings[i] += 1
        c_eff = eff.couple()
        couple += c_eff
        slice_couple[i] += c_eff

    # The normal part alone, back in Cartesian components. Written from
    # ``n_press`` rather than accumulated per effect on purpose: every effect
    # in a slice shares that slice's base direction, so the sum of the normal
    # parts IS the normal part of the sum, and saying it once is one place
    # for the sign convention to live.
    nf_h = [0.0] * n
    nf_v = [0.0] * n
    for i in range(n):
        if n_press[i]:
            a = s_list[i].base_angle
            nf_h[i] = n_press[i] * math.sin(a)
            nf_v[i] = -n_press[i] * math.cos(a)
        if w_app[i] > 0.0:
            x_app[i] /= w_app[i]
            y_app[i] /= w_app[i]
        else:
            # Nothing crossed this slice: the base midpoint is the honest
            # place to report a point that no force is applied at.
            x_app[i] = 0.5 * (s_list[i].base_x_left + s_list[i].base_x_right)
            y_app[i] = 0.5 * (s_list[i].base_y_left + s_list[i].base_y_right)

    # v0.1.214 (D150) -- the couple the normal parts leave about the mean
    # point, support by support, on the slices crossed by more than one.
    # Each normal part is ``t_n·(sin a, −cos a)``, the decomposition above;
    # its moment about ``(x_app, y_app)`` is the cross product from there to
    # its own crossing. See ``SupportTerms.normal_couple``.
    normal_couple: list = []
    if NORMAL_PART_PER_EFFECT and any(k > 1 for k in crossings):
        normal_couple = [0.0] * n
        for eff in effects:
            i = eff.slice_index
            if i < 0 or i >= n or crossings[i] < 2:
                continue
            a = s_list[i].base_angle
            ca, sa = math.cos(a), math.sin(a)
            t_n = eff.force_h * sa - eff.force_v * ca
            nfh_k, nfv_k = t_n * sa, -t_n * ca
            normal_couple[i] += ((eff.intersection_x - x_app[i]) * nfv_k
                                 - (eff.intersection_y - y_app[i]) * nfh_k)

    return SupportTerms(t_active, t_passive, n_press, nf_h, nf_v,
                        f_h, f_v, x_app, y_app, True, couple,
                        _failure_text(failures),
                        moment_active=moment_active,
                        moment_passive=moment_passive,
                        normal_couple=normal_couple,
                        slice_couple=(slice_couple if any(slice_couple)
                                      else []),
                        held_boundaries=(_held_boundaries(project, s_list,
                                                          effects, slide_sign)
                                         if HELD_BY_SUPPORT else ()),
                        forces=tuple(
                            (abs(eff.force_magnitude),
                             bool(eff.is_active)) for eff in effects
                            if 0 <= eff.slice_index < n))


def support_failure_details(sup: "SupportTerms", details=None) -> dict:
    """Put the support failure of ``sup`` into a method's ``details`` dict.

    Defect D94. The reason has to travel on the RESULT and not be
    re-derived by whoever reports it: ``uncontributing_support_notes``
    re-ran the whole computation inside its own ``try`` to find out, which
    made it a note that only the critical surface of a search ever got.
    A surface evaluated by hand, by the CLI or by the verification bank
    went through none of that and came back mute.

    Returns the dict to hand to ``LEMResult(details=...)``; the key is
    absent -- not empty -- when every support could be priced, so "no key"
    and "a failure with no text" cannot be confused.

    v0.1.624 (spec 012) -- and, with a support, ``support_summary``: every
    method hands its details through here, so it is the one place that can
    say of each what its supports added (:func:`support_summary`).
    """
    summary = support_summary(sup)
    if summary is not None:
        details = dict(details or {})
        details["support_summary"] = summary
    if sup is None or not getattr(sup, "failure", ""):
        return details if details is not None else {}
    out = dict(details or {})
    out["support_failure"] = sup.failure
    return out


def support_summary(sup: "SupportTerms") -> Optional[dict]:
    """What the supports added to this surface, for whoever reads the result
    (v0.1.624, spec 012, RF-10); None without one.

    ``active``, ``passive`` and ``couple`` are the terms of the circular
    moment sums as the methods add them (the first two over R, see
    ``SupportTerms.moment_active``; the couple whole), ``passive_t`` the
    tangential force of the passive supports by slice, and ``forces`` the
    magnitude of each support's force. The passive ones' force is the one
    the soil can call on, before it is divided by the factor of safety.
    ``moment_summary`` reads it; nothing is computed here.
    """
    if sup is None or not getattr(sup, "present", False):
        return None
    forces = tuple(getattr(sup, "forces", ()) or ())
    n_active = sum(1 for _f, active in forces if active)
    return {"active": sup.moment_active, "passive": sup.moment_passive,
            "couple": sup.couple, "n_active": n_active,
            "n_passive": len(forces) - n_active,
            "passive_t": tuple((i, t) for i, t in enumerate(sup.t_passive)
                               if t),
            "forces": forces}


def support_vertical_load(sup: "SupportTerms", i: int, base_angle: float,
                          slide_sign: float, fos: float) -> float:
    """Downward load the support puts on slice ``i`` [kN/m of slope].

    v0.1.137 — the quantity Bishop has to add to the slice's weight before
    dividing by ``m_α``, and the reason it exists is that ``m_α`` is not a
    normalisation one may put a term outside of: it is what solving the
    slice's VERTICAL equilibrium for N leaves behind (Bishop 1955). Any
    external force on that slice goes through the same equation, so its
    frictional share arrives divided by ``m_α`` like everything else.

    The reference's own documentation says the support force is applied at
    the point where it cuts the surface, to the base of a single slice, and
    that it "is simply a line load" — and a line load is exactly what enters
    a slice's vertical equilibrium. Its two published equations,

        Active   F = (resisting + T_N·tanφ') / (driving − T_S)
        Passive  F = (resisting + T_N·tanφ' + T_S) / driving

    are written in the words *resisting force* and *driving force*: they are
    GLOBAL, and they do not say where ``m_α`` goes. Reading them as a term
    bolted on outside it — which is what OGR did from v0.1.64 to v0.1.136 —
    charges the base ``T_N·tanφ'`` where the equilibrium yields
    ``T_N·cosα·tanφ'/m_α``. The two agree only as α → 0, which is the
    "second-order for the usual near-horizontal bases" that ``bishop.py``
    carried as a comment for seventy-two versions; between 37° and 81° the
    ratio ``cosα/m_α`` falls to 0.51 and then to 0.36.

    ``Ordinary/Fellenius does NOT use this``: it resolves forces
    PERPENDICULAR to the base instead of vertically, so ``N = W·cosα + T_N``
    is exact there and the term belongs added raw. That is not a special
    case granted to it — it is why, on the published Bishop circles of the
    tiered geosynthetic walls, Fellenius already landed within 1.4 % while
    Bishop sat 35 % high.

    The two Janbu DO use it, since v0.1.142, together with a ``sec α`` on
    the driving side: their balance is ``Σ S·sec α = Σ W·tan α``, so they
    need both, and the pair reproduces the load-equals-support identity
    exactly. Until v0.1.210 this paragraph still said they did not and
    called it an open defect; what settled it was the closed-form Coulomb
    wedge on a plane, not the six published Clouterre planes the pair loses
    (see the note at the term in ``janbu.py`` and
    ``tests/test_janbu_wedge_v1142.py``).

    The split is the one every complete-equilibrium method already applies
    (see :func:`ogr_slip2d.interslice.prepare_rows`): the NORMAL part is a
    Cartesian load and enters whole, the TANGENTIAL part is a resistance on
    the base and is mobilised at ``t_active + t_passive/F``.

    Positive presses the slice DOWN onto its base, which is the sign
    ``w_total`` carries.
    """
    if not sup.present:
        return 0.0
    down = sup.n_press[i] * math.cos(base_angle)
    t = sup.t_active[i]
    if sup.t_passive[i]:
        t += sup.t_passive[i] / fos
    if t:
        down -= slide_sign * math.sin(base_angle) * t
    return down


def support_force_on_slice(sup: "SupportTerms", i: int, base_angle: float,
                           slide_sign: float, fos: float
                           ) -> tuple[float, float]:
    """The force the reinforcement puts on slice ``i``, as every method
    applies it: ``(f_x, f_y)`` in kN/m, +x right and +y up (v0.1.221, D212).

    Its NORMAL part whole, as the Cartesian load ``(nf_h, nf_v)``, and its
    TANGENTIAL part mobilised at ``t_active + t_passive/F``, along the base in
    the sense that resists sliding, ``slide_sign*(cos a, sin a)``. That is the
    split of v0.1.115, and the same vector for every family: Bishop and Janbu
    put its vertical component in the slice's vertical equilibrium
    (``-f_y`` IS :func:`support_vertical_load`, bit for bit), Spencer, GLE and
    the prescribed-inclination family take the normal part as a load and the
    tangential part as a resistance mobilised the same way (``t_mob`` of
    ``interslice.solve_branch``, the ``k0`` of ``modified_swedish``).

    ``fos`` is the factor the method mobilised a PASSIVE support at: the one
    its own iteration used, which each method passes. The interslice march of
    the interpretation reads the published list (``details["support_force"]``)
    so its slice equilibrium carries the force the solver's did.
    """
    if not sup.present:
        return 0.0, 0.0
    t = sup.t_active[i]
    if sup.t_passive[i]:
        t += sup.t_passive[i] / fos
    f_x, f_y = sup.nf_h[i], sup.nf_v[i]
    if t:
        f_x += slide_sign * t * math.cos(base_angle)
        f_y += slide_sign * t * math.sin(base_angle)
    return f_x, f_y


def support_forces(sup: "SupportTerms", slices, slide_sign: float,
                   fos: float):
    """:func:`support_force_on_slice` for every slice, as the list the
    methods publish in ``details["support_force"]`` (v0.1.221, D212); None
    without a support, so a surface without one publishes what it did."""
    if sup is None or not getattr(sup, "present", False):
        return None
    s_list = slices.slices if hasattr(slices, "slices") else slices
    return [list(support_force_on_slice(sup, i, s.base_angle, slide_sign,
                                        fos))
            for i, s in enumerate(s_list)]


def support_moments(sup: "SupportTerms", slices):
    """Per slice, the moment of that force about the MIDPOINT OF THE BASE,
    anticlockwise, kN*m/m (v0.1.221, D212); None without a support.

    The tangential part acts along the chord at the crossing, and the base
    midpoint lies on that chord, so its moment is zero. What is left is the
    normal part at its application point, ``(x_app - x_c)*nf_v -
    (y_app - y_c)*nf_h``; the couple the normal parts leave about that mean
    point when two or more supports cross the slice (``normal_couple``, D150);
    and the couple of a support whose resultant acts away from its crossing
    (``slice_couple``, v0.1.122). It is what the line of thrust of
    ``postprocess._march`` adds to the slice's own moment balance.
    """
    if sup is None or not getattr(sup, "present", False):
        return None
    s_list = slices.slices if hasattr(slices, "slices") else slices
    out = []
    for i, s in enumerate(s_list):
        x_c = 0.5 * (s.base_x_left + s.base_x_right)
        y_c = 0.5 * (s.base_y_left + s.base_y_right)
        m = ((sup.x_app[i] - x_c) * sup.nf_v[i]
             - (sup.y_app[i] - y_c) * sup.nf_h[i])
        if sup.normal_couple:
            m += sup.normal_couple[i]
        if sup.slice_couple:
            m += sup.slice_couple[i]
        out.append(m)
    return out


def support_normal_load(sup: "SupportTerms"):
    """Per slice, in slice order, the load the support adds to ``w_total``
    in the stress estimate of the complete-equilibrium methods and of the
    prescribed-inclination family; ``None`` without a support.

    v0.1.210 (D172). It is ``-nf_v``, the vertical component of the support's
    NORMAL part only, and it is what ``interslice.prepare_rows``
    (``w_eff -= sup.nf_v[i]``) and ``modified_swedish`` (``w_total - v_sup``)
    subtract: the same number, so the checks can linearise the envelope where
    those solvers did. Their TANGENTIAL part is a resistance on the base, not
    a load (the split of v0.1.115), so it is not here -- which is why this is
    NOT :func:`support_vertical_load`, whose Bishop/Janbu load carries the
    vertical component of the tangential part as well. The two differ on any
    inclined support, and a check that took either for both would be wrong
    for one family.
    """
    if sup is None or not getattr(sup, "present", False):
        return None
    return [-v for v in sup.nf_v]


@dataclass
class SupportEffect:
    """Per-slice support contribution.

    Attributes:
        slice_index: index of the slice whose base contains the
            intersection
        intersection_x, intersection_y: scene coordinates of the hit
        force_magnitude: kN/m of slope width (already accounts for
            out-of-plane spacing)
        force_angle_rad: orientation from positive horizontal axis.
            Positive = up-and-to-the-right.
        force_h: horizontal component F·cos(angle)  (kN/m)
        force_v: vertical component F·sin(angle)    (kN/m)
        is_active: True for Active (Method A) support, False for Passive
        support_id: id of the SupportInstance for traceability
        application_x, application_y: where the resultant ACTS. Equal to
            the intersection for every support type but a retaining wall
            asked to act at the centroid of its pressure diagram
            (v0.1.122). Translating a force does not change the force, so
            the two points differ by a pure COUPLE and nothing else --
            which is exactly how it enters the solvers.
        tangent_h, tangent_v: the part of the force directed along the
            slip surface, +x and +y (v0.1.214, D151): the axial force of a
            ``TANGENT_TO_SLIP`` support, before any shear vector is added;
            zero for every other orientation. On a circle it is one more
            base shear and takes the shear's arm; see
            :func:`resolve_support_terms`.
    """
    slice_index: int
    intersection_x: float
    intersection_y: float
    force_magnitude: float
    force_angle_rad: float
    force_h: float
    force_v: float
    is_active: bool
    support_id: str
    application_x: float = float("nan")
    application_y: float = float("nan")
    tangent_h: float = 0.0
    tangent_v: float = 0.0
    #: v0.1.584 (D500) -- the force was given to the slice under the head
    #: (``FORCE_AT_HEAD_APPLIED``); ``slice_index`` is that slice.
    at_head: bool = False

    def __post_init__(self) -> None:
        if self.application_x != self.application_x:      # NaN
            self.application_x = self.intersection_x
        if self.application_y != self.application_y:
            self.application_y = self.intersection_y

    def couple(self) -> float:
        """Moment of moving the resultant from the cut to where it acts.

        A pure couple: ``(P2 - P1) x F`` does not depend on the axis it is
        taken about, which is why one scalar per analysis is enough and no
        method has to be told where the wall is.
        """
        return ((self.application_x - self.intersection_x) * self.force_v
                - (self.application_y - self.intersection_y) * self.force_h)


def _slip_polyline(surface, slices) -> list[tuple[float, float]]:
    """Build a polyline (list of (x, y)) representing the slip-surface
    base, ordered by x. Works for both circular and non-circular
    surfaces.
    """
    if not slices:
        return []
    pts: list[tuple[float, float]] = []
    s_list = slices.slices if hasattr(slices, "slices") else slices
    if not s_list:
        return []
    # First slice's left
    pts.append((s_list[0].base_x_left, s_list[0].base_y_left))
    for s in s_list:
        pts.append((s.base_x_right, s.base_y_right))
    return pts


def _chord_slope(s) -> float:
    """The slope ``dy/dx`` of one slice base: its chord.

    The base of a slice IS its chord in every force balance the methods
    write (since v0.1.100), so this is the direction a support "along the
    slip surface" is given there. On a circle the moment of that part is
    taken with the arc's arm instead; see ``TANGENT_AS_BASE_SHEAR``.
    """
    dx = s.base_x_right - s.base_x_left
    if abs(dx) < 1e-12:
        return 0.0
    return (s.base_y_right - s.base_y_left) / dx


#: v0.1.580 (D547) -- a support that crosses the slip surface EXACTLY on a
#: boundary between two slices (a vertex of a non-circular surface, or a
#: boundary the slicer put where the surface crosses a contact) is a point
#: two bases share, and the method of slices still needs ONE slice to carry
#: it: a support force is a line load applied at the crossing, to the base
#: of a single slice (the reference's help, "Overview of support
#: implementation", says so in those words). It goes to
#: the slice whose column holds the bar on the sliding mass's side of the
#: crossing: the bar delivers its force to the mass through the length of it
#: that lies inside the mass, and that length ends in that column. A bar
#: whose end on the mass's side lies to the LEFT of the crossing loads the
#: slice on the left, one to the right the slice on the right.
#:
#: Why this and not the reference's choice: the reference has no rule here,
#: its round-off decides. On bank 030 (a geosynthetic, head on the left,
#: crossing a circle where a contact put a boundary; its vertex at
#: y = 4.99999999999999) it loads the slice on the LEFT, and OGR reproduces
#: its 1.65875 to 4e-5; on bank 111 (a helical anchor, head on the left,
#: crossing a non-circular surface at its vertex (11, 7.5), exact) it loads
#: the slice on the RIGHT and reports 2.74601, which OGR reproduces with
#: that slice (2.7443). The two are the same configuration. With the slice
#: on the right, 111 leaves a base normal of N = -193 kN on a slice 0.1 m
#: wide (Bishop simplified carries no inter-slice force to share the 69.8 kN
#: vertical part), and the methods stop agreeing with each other: Bishop
#: 2.744, Spencer 2.036, GLE 2.029, corrected Janbu 3.335, Corps #1 1.601.
#: With the slice on the left they agree within 4 %: Bishop 1.651, Spencer
#: 1.701, GLE 1.702, Lowe-Karafiath 1.719, Corps #1 1.719. A force that the
#: complete-equilibrium methods barely notice should not double Bishop's
#: factor, and the rule that keeps them together is the physical one.
#: Until v0.1.579 the lookup took the first slice of a closed interval, the
#: left one, which is what this rule gives on both cases of the bank; it
#: differs only for a bar whose mass end lies to the right of a crossing on
#: a boundary. A module switch, read at call time, for the A/B.
SUPPORT_TIE_TO_MASS_SIDE = True

#: v0.1.584 (D500) -- «force at the head» of an end-anchored support
#: (``SupportInstance.force_at_head``, OGR-Core 0.2.32; only the types that
#: declare ``SupportType.FORCE_AT_HEAD`` take it). The free length of a
#: pretensioned anchor passes no force to the soil; its plate does, at the
#: head. So the slice that receives the force is the one under the head
#: (chosen by ``head.x``), and not the one the slip surface crosses the bar
#: in: its base normal is the one the force presses. The force itself -- its
#: magnitude, its direction, read at the crossing as before, and its line of
#: action, through the crossing -- does not change, so neither does its
#: moment about a centre. It is the convention of the other reference's
#: verification manual (no. 3, VM03: the anchor's normal part on the base of
#: slice 9, under the head; 1.534 by hand). With it, the bar holds no
#: interslice boundary between the crossing and the head: the force enters
#: the mass at the head, and the soil carries it from there
#: (``_held_boundaries``). A module switch, so a test can demand that the
#: option moves the number (rule 7).
FORCE_AT_HEAD_APPLIED = True


def _slice_index_at_x(s_list, x: float,
                      mass_end_x: Optional[float] = None) -> Optional[int]:
    """Index of the slice whose base contains ``x``, or None.

    The tolerance on both outer ends is the 1e-9 the lookups have used since
    v0.1.214 (D151). A crossing on an interior boundary -- within 1e-9 of
    the model's width of it -- belongs to the slice on the side of
    ``mass_end_x``, the end of the bar on the sliding mass's side, when
    ``SUPPORT_TIE_TO_MASS_SIDE`` (v0.1.580, D547); to the slice on the left
    when that end is not known or lies at the crossing's own x.
    """
    n = len(s_list)
    for i, s in enumerate(s_list):
        if s.base_x_left - 1e-9 <= x <= s.base_x_right + 1e-9:
            if (SUPPORT_TIE_TO_MASS_SIDE and mass_end_x is not None
                    and i + 1 < n):
                width = max(s_list[-1].base_x_right - s_list[0].base_x_left,
                            1.0)
                tol = 1e-9 * width
                if (abs(x - s.base_x_right) <= tol
                        and mass_end_x > x + tol):
                    return i + 1
            return i
    return None


def _mass_end_x(support, ix: float, iy: float, slope: float) -> Optional[float]:
    """The x of the end of ``support`` on the sliding mass's side of the
    slip surface at the crossing ``(ix, iy)``, read with ``slope`` (see
    :func:`_side_of_slip`); None if neither end, or both, is on that side."""
    ends = [e for e in (getattr(support, "head", None),
                        getattr(support, "tail", None)) if e is not None]
    on_mass = [e for e in ends if _side_of_slip(e.x, e.y, ix, iy, slope) > 0]
    return on_mass[0].x if len(on_mass) == 1 else None


def _slip_tangent_at_x(slices, x: float) -> Optional[float]:
    """Return the slope (dy/dx) of the slip surface at x: the chord of the
    slice whose base contains x. None if x is outside the surface range.

    v0.1.214 (D151) -- with the same 1e-9 on the left as on the right, the
    tolerance ``compute_support_effects`` finds the crossed slice with:
    without it a crossing on the left edge of the first slice found a slice
    and no slope, and the ``or 0.0`` at the old call site turned that into a
    horizontal surface in silence. That call site now reads the slope of
    the slice it found (:func:`_chord_slope`); this one serves
    ``reversed_support_notes``.
    """
    s_list = slices.slices if hasattr(slices, "slices") else slices
    # v0.1.580 (D547) -- on a boundary, the slice on its left, as before:
    # the slope only says which side of the surface a bar's end is on, and
    # either chord says it for a bar that crosses the surface.
    i = _slice_index_at_x(s_list, x)
    return None if i is None else _chord_slope(s_list[i])


def _side_of_slip(px: float, py: float,
                  ix: float, iy: float, slope: float) -> float:
    """Signed distance-like measure of (px, py) from the slip surface.

    Positive ABOVE the surface — the side the sliding mass is on — and
    negative below it, in the stable ground. Measured locally, at the
    crossing point ``(ix, iy)`` and with the surface's own slope there,
    rather than by comparing y against the surface's elevation at ``px``:
    the anchored end of a bolt routinely sits at an x the slip surface
    never reaches (the tieback of verification problem 59 ends at
    x = 36.3 on a surface that stops at x = 12.6), and an elevation
    comparison has nothing to say about such a point.

    Not scaled by ``1 / hypot(1, slope)``, so it is proportional to but
    not equal to the perpendicular distance. Only the SIGN is read.
    """
    return (py - iy) - slope * (px - ix)


def reversed_support_notes(project, result) -> list[str]:
    """Warn when a reinforcement is drawn head-first into the stable ground.

    ``head`` is the end at the slope FACE and ``tail`` the anchored one.
    Nothing enforced that convention, and three separate things read it:
    ``GroutedTieback.capacity_modes`` and ``SoilNail.capacity_modes``
    measure the stripping length ``L_i`` from the head and the pullout
    length ``L_o`` from the tail, and since v0.1.112
    ``_support_force_angle`` points the force head → tail under
    ``parallel_to_support`` and ``bisector``. *Add Support* is first
    click, second click, so drawing a bolt the other way round reverses
    all three AT ONCE — which is why the error does not announce itself
    as a wrong-looking number.

    Measured on verification problem 59 with OGR 0.1.137, on the circle
    its figure 59.2 publishes: swapping the two ends of the one tieback
    takes Bishop from 0.756987 to 0.407783 and Spencer from 0.764945 to
    0.495522. The direction of that move is NOT the point and this note
    does not predict it — a bolt read as anchoring into the stable ground
    when it really anchors inside the mass reports the HIGHER number,
    which is the unsafe half and the one nobody questions.

    Asked per SURFACE and not per model (v0.1.138), because the stable
    side is a property of the surface being analysed: the same bolt can
    be the right way round for one circle and the wrong way round for
    another. Asked on the surface the run REPORTS, like
    :func:`~ogr_slip2d.analysis_runner.daylight_tangent_note`, and not
    inside the search, where it would be recomputed for thousands of
    trial surfaces to say the same sentence.

    Reporting only: nothing in the analysis changes either way. This is
    deliberately NOT a rejection — the geometry is legal, and a bolt
    anchored inside the sliding mass is a real, if bad, design.

    FOUR abstentions, each because the note would have nothing to name:

      * a support that never crosses the surface (it contributes no force
        at all — a different defect, and not this one);
      * a support that crosses it more than once, which is the one that
        was learned the expensive way. Two crossings put BOTH ends
        outside the sliding mass: the bolt is a chord through the mass,
        not an anchor reaching past it, and there is no head/tail
        asymmetry left to read. Verification problem 85 is exactly that
        — a horizontal tieback at y = 20 against a shallow critical
        surface that dips to y = 19.92, crossing at x = 41.1 and 44.0 —
        and reading it off the FIRST crossing alone called a correctly
        drawn bolt reversed. The premise "one crossing, one end on each
        side" was the whole rule, and it was not being checked;
      * a crossing outside the sliced range, where the surface has no
        local slope;
      * an end lying ON the surface within tolerance, so it has no side.

    With the single crossing established, the local tangent settles the
    question exactly: the segment from the crossing to either end is
    straight, so it cannot re-cross that tangent, and the two ends are on
    opposite sides of the surface by construction. Without that guard the
    same arithmetic extrapolates one tangent past a second crossing and
    answers confidently about a side it never looked at.

    The check runs for every support type, including the ones whose
    result provably does not move — a pile measured from the top with
    ``tangent_to_slip`` reads neither ``L`` nor the axis sense. The
    convention is documented for all of them, the model is drawn wrong
    either way, and the orientation is a setting the user can change
    afterwards. The sentence therefore states the geometric fact and
    promises no effect.
    """
    supports = list(getattr(project, "supports", None) or [])
    if not supports:
        return []
    surface = getattr(result, "surface", None)
    slices = getattr(result, "slices", None)
    if surface is None or not slices:
        return []
    slip_xy = _slip_polyline(surface, slices)
    if len(slip_xy) < 2:
        return []

    # v0.1.557 (D480) -- a sheet whose sense the sliding decides cannot be
    # drawn the wrong way round: it has no head to reverse.
    from ogr_core.support import support_type_pairs
    headless = {id(sup) for sup, st in support_type_pairs(project)
                if sense_from_sliding(st)}
    notes: list[str] = []
    for support in supports:
        if id(support) in headless:
            continue
        hits = support.intersections_with_polyline(slip_xy)
        if len(hits) != 1:
            continue      # never crosses, or crosses in and out again
        ix, iy, _d = hits[0]
        slope = _slip_tangent_at_x(slices, ix)
        if slope is None:
            continue
        length = support.length()
        if length <= 0.0:
            continue      # a support with no extent has no two ends
        # Relative to the support's own length, by the project's rule that
        # a geometric tolerance has to read the same in millimetres and in
        # metres. It only has to separate "on the surface" from "on a
        # side": the measured margins on problem 59 are +15.8 and -58.2 on
        # a 37.6-long bolt, so the value is nowhere near deciding anything.
        # v0.1.254 (D97) -- the constant is shared with ``is_level``; the
        # question is not (a side of the slip surface, not an elevation).
        from ogr_core.support import LEVEL_TOL
        tol = LEVEL_TOL * length
        head_side = _side_of_slip(support.head.x, support.head.y,
                                  ix, iy, slope)
        tail_side = _side_of_slip(support.tail.x, support.tail.y,
                                  ix, iy, slope)
        if not (head_side < -tol and tail_side > tol):
            continue
        # v0.1.436 (D415) -- with its id kept: the window names an unnamed
        # support by its set, and the English is the same text
        from ogr_core.messages import joined_name
        name = joined_name(getattr(support, "name", "")
                           or getattr(support, "type_id", ""),
                           getattr(support, "id", None))
        # A support whose type is not in the registry keeps ``None`` here,
        # and naming the orientation is the one part of the sentence that
        # can be missing without costing the reader anything.
        orientation = getattr(support.orientation, "value",
                              support.orientation)
        ends = dict(name=name, hx=support.head.x, hy=support.head.y,
                    tx=support.tail.x, ty=support.tail.y)
        notes.append(
            _mnote(MN.SUPPORT_REVERSED, orientation=orientation, **ends)
            if orientation else _mnote(MN.SUPPORT_REVERSED_ANY, **ends))
    return notes


def _resisting_tangent_angle(
    slip_tangent: float, is_left_to_right_failure: bool,
) -> float:
    """Angle of the slip-surface tangent, in the sense that RESISTS.

    The slip tangent has slope ``slip_tangent``; of its two directions the
    resisting one is the one pointing against the movement. If sliding is
    right to left the resisting tangent points right, which is
    ``atan(slip_tangent)``; the other way round it is that plus pi.

    v0.1.124 -- lifted out of :func:`_support_force_angle` because the
    shear capacity needs the same reference direction to decide which of
    the two perpendiculars to the support opposes the slide. A rule
    written in two places goes stale in one of them.
    """
    if is_left_to_right_failure:
        return math.atan(slip_tangent) + math.pi
    return math.atan(slip_tangent)


def _resisting_perpendicular(
    axis_angle: float, tangent_angle: float,
) -> float:
    """Perpendicular to a support axis, on the side that resists sliding.

    Two perpendiculars exist; the shear a reinforcement mobilises acts
    AGAINST the movement, so take the one whose projection on the
    resisting tangent is positive. Before v0.1.112 the caller returned
    ``axis_angle + pi/2`` unconditionally -- right only for a pile drawn
    head-at-top, and silently pushing the mass downhill for one drawn the
    other way round.
    """
    perp = axis_angle + math.pi / 2
    if math.cos(perp - tangent_angle) < 0.0:
        perp -= math.pi
    return perp


#: v0.1.557 (D480) -- a geosynthetic with no anchored end pulls the sliding
#: mass towards the stable ground whichever of its two ends was drawn first.
#: Its capacity is already blind to the order: with ``anchorage == "none"`` the
#: sheet can pull out of either side, and ``Geosynthetic.force_at`` takes the
#: smaller of the bond in front of the slip surface and behind it, so swapping
#: head and tail swaps the two and keeps the minimum. What the order DID decide
#: was the sense of ``parallel_to_support`` (and so of ``bisector``), head to
#: tail, which for a sheet with no plate and no anchor names nothing physical.
#: On bank problem 030 (a terrace with one geosynthetic, the reference's two
#: circles) the sheet drawn tail first LOWERED the factor below the
#: unreinforced slope: circle B, R 5.24, 0.8782 against 1.2689 without it and
#: 1.6587 drawn the other way (reference 1.65875); circle A, R 5.74, 1.0487 /
#: 1.3704 / 1.6917. For such a sheet the sense is the one whose projection on
#: the resisting tangent of the slip surface is positive: the sliding sense
#: picks it, as it picks the perpendicular of a pile. Bolts, nails, tiebacks
#: and anchored sheets keep head to tail, where the plate and the anchor give
#: the order a meaning (``reversed_support_notes``). A module switch, read at
#: call time, for the A/B.
GEOSYNTHETIC_SENSE_FROM_SLIDING = True


def sense_from_sliding(stype) -> bool:
    """Whether the axial sense of a support of type ``stype`` is decided by
    the sliding direction rather than by its head and tail: a geosynthetic
    with no anchored end (v0.1.557, D480; see
    ``GEOSYNTHETIC_SENSE_FROM_SLIDING``)."""
    return (GEOSYNTHETIC_SENSE_FROM_SLIDING
            and getattr(stype, "TYPE_ID", None) == "geosynthetic"
            and getattr(stype, "anchorage", None) == "none")


def _support_force_angle(
    support: "SupportInstance",
    slip_tangent: float,
    is_left_to_right_failure: bool = True,
    stype=None,
) -> float:
    """Compute the angle at which the support force is applied.

    Returns angle in radians from positive x.

    Two of the five orientations are decided by the SLIDING SENSE and
    three by GEOMETRY, and mixing the two up is what made v0.1.97 hand a
    tensioned bolt a force pointing downhill:

      * ``tangent_to_slip`` and ``horizontal`` are resisting directions
        by construction, so they must consult
        ``is_left_to_right_failure``;
      * ``parallel_to_support`` is the bolt's own axis, HEAD → TAIL. It
        is not oriented to resist anything: a bolt whose anchor sits
        downhill of the slip surface really does push the mass, and the
        angle is an output the user is meant to check.
      * ``perpendicular_to_pile`` is an axis-derived direction with a
        free sign, and there the sliding sense picks WHICH of the two
        perpendiculars — a pile mobilises its shear against the movement.

    ``head`` is the end at the slope FACE and ``tail`` the anchored end.
    That is not a free choice made here: ``SoilNail.force_at`` and
    ``GroutedTieback.force_at`` already measure the stripping length
    ``L_i`` from the head and the pullout length ``L_o`` from the tail,
    so the plate is at the head. A bolt in tension pulls the sliding
    mass TOWARDS its anchor, which is ``axis_angle`` — head → tail. Until
    v0.1.112 this returned ``axis_angle + pi``, anchor → face, i.e. the
    sliding direction, and reinforcement LOWERED the factor of safety
    with ``parallel_to_support`` and with ``bisector`` (the factory
    default of ``SoilNail``). See ``tests/test_support_orientation_v1112.py``.
    """
    from ogr_core.support import ForceOrientation

    o = support.orientation
    axis_angle = support.axis_angle_rad()  # head (face) → tail (anchor)
    tangent_angle = _resisting_tangent_angle(
        slip_tangent, is_left_to_right_failure)
    # v0.1.557 (D480) -- a sheet with no anchored end has no head: its axis
    # points the way that resists. See ``GEOSYNTHETIC_SENSE_FROM_SLIDING``.
    if (stype is not None and sense_from_sliding(stype)
            and math.cos(axis_angle - tangent_angle) < 0.0):
        axis_angle += math.pi

    if o == ForceOrientation.TANGENT_TO_SLIP:
        return tangent_angle
    if o == ForceOrientation.PARALLEL_TO_SUPPORT:
        return axis_angle
    if o == ForceOrientation.BISECTOR:
        # Bisector of tangent and parallel-to-support
        a1 = tangent_angle
        a2 = axis_angle
        # Wrap to nearest equivalent angles
        while a2 - a1 > math.pi:
            a2 -= 2 * math.pi
        while a1 - a2 > math.pi:
            a2 += 2 * math.pi
        return 0.5 * (a1 + a2)
    if o == ForceOrientation.HORIZONTAL:
        return math.pi if is_left_to_right_failure else 0.0
    if o == ForceOrientation.PERPENDICULAR_TO_PILE:
        return _resisting_perpendicular(axis_angle, tangent_angle)
    if o == ForceOrientation.USER_DEFINED:
        return math.radians(support.user_angle_deg)
    return axis_angle


class _BondProfiles(dict):
    """The profiles, and WHY the missing ones are missing.

    v0.1.163, defect D95. A ``dict`` subclass rather than a second
    attribute on the project because the cache is dropped in three places
    (``project.py`` 171, 504 and 517) and a second attribute would be a
    fourth thing to remember to drop: one object cannot let a failure
    outlive the profiles it belongs to.

    Both registers are per-INSTANCE and never class attributes, which
    would be module state shared between analyses -- the leak rule 5
    exists for. Defined at MODULE level because the grid search pickles
    the project to its worker processes and pickle resolves a class by
    qualified name.
    """

    __slots__ = ("failed", "refused")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        #: ``support.id`` -> the exception CLASS NAME. A bug in the type:
        #: the support keeps whatever ``force_at`` makes of ``bond=None``.
        self.failed = {}
        #: ``support.id`` -> the ``reason`` TEXT of a
        #: ``SupportEvaluationError``. The text and not the instance, and
        #: not as hygiene: measured, that exception is neither
        #: deep-copiable nor pickleable -- ``__init__`` takes two
        #: arguments while ``args`` keeps one, so the reconstruction
        #: raises ``TypeError: __init__() missing 1 required positional
        #: argument: 'reason'`` -- and this cache reaches ``deepcopy`` in
        #: the probabilistic engine and ``pickle`` in the parallel search.
        self.refused = {}


def _bond_profiles(project: "Project") -> dict:
    """Interface shear strength along every support, keyed by support id.

    v0.1.116 — the two stress-dependent pullout laws need σ'_n sampled
    along the reinforcement, and that profile depends ONLY on the project:
    the layers above, the water, the external loads. Not on the trial
    surface. So it is built once per analysis rather than once per
    surface, which is the difference between a few milliseconds and a few
    minutes — 50 column weights per support, times fifteen sheets, times
    the thousands of surfaces a grid search evaluates, times nine methods.

    The cache is trusted inside a ``regions_frozen()`` block and rebuilt
    outside one. That is the same contract the regions cache runs on, and
    it is what makes a stale profile impossible: an analysis cannot modify
    the project it is analysing (design coefficients are applied to a
    COPY, which is a different Project with its own caches), and the entry
    to the freeze clears whatever was there. Outside a freeze the only
    caller is a canvas tooltip, with a handful of supports. That contract
    is also what makes the two failure registers of :class:`_BondProfiles`
    safe: they are dropped with the profiles they explain, never after.
    v0.1.385 (D380) -- it held for the project itself and not for its
    copies: a copy that inherits the freeze trusts a slot it did not fill.
    A detached copy now starts unfrozen, and a drawdown level copy, which
    changes the water, starts with an empty slot; and the diagnostics of a
    read (``settings_warnings``) do fill the slot outside any analysis.

    v0.1.163, defect D95 -- what could not be built is RECORDED rather
    than passed over. The entry is simply absent from the mapping either
    way, so every reader still gets ``None`` from ``.get()`` and no number
    moves; what changes is that the one reader who has to diagnose the
    support can now tell "there is no profile because this type needs
    none" from "there is no profile because building it raised".
    """
    cached = getattr(project, "_support_bond_cache", None)
    if cached is not None and getattr(project, "_regions_freeze_depth", 0):
        return cached

    from ogr_core.support import build_bond_profile, support_type_pairs

    profiles = _BondProfiles()
    # v0.1.149 — resolved by IDENTITY, in the one place that does it
    # (``resolve_support_type``). This was a ``{TYPE_ID: type}``
    # dictionary, which kept the last set of each class and lost the
    # rest: the second soil nail of a project silently sampled its bond
    # with the first one's parameters (defect D66).
    for support, stype in support_type_pairs(project):
        if not getattr(stype, "NEEDS_BOND_PROFILE", False):
            continue
        try:
            profiles[support.id] = build_bond_profile(project, support, stype)
        except SupportEvaluationError as exc:
            # v0.1.163, defect D95, and the ORDER is the fix -- this is a
            # ``RuntimeError``, so a wide clause placed first swallows it
            # exactly as the single ``except Exception`` here did until
            # this version. ``docs/plugins.md`` names "a profile that will
            # not build" among the reasons to raise it, and measured on
            # the tree of 0.1.162 a type that did precisely that got the
            # same answer as one with a ``TypeError`` in it: caught here,
            # priced off a zero-stress envelope, and then reported as a
            # support that "develops no capacity". The written contract
            # described the one answer that could not happen.
            profiles.refused[support.id] = exc.reason
        except Exception as exc:  # noqa: BLE001
            # A bug in the type rather than a model that cannot be priced,
            # so the support is kept and gets whatever ``force_at`` makes
            # of ``bond=None``. What this comment used to call
            # conservative -- "never MORE reinforcement than the stress
            # state would give" -- was true of two of the four types that
            # ask for a profile and false of the other two: neither
            # ``PileMicropile`` in Ito-Matsui mode nor ``HelicalAnchor``
            # has a zero-stress envelope to fall back on, because their
            # strength comes from the ground rather than from a parameter
            # of their own, and both answer exactly 0.0. Measured on the
            # Cai and Ugai fixture: Bishop 1.5068 -> 1.1446, which is BIT
            # FOR BIT the slope with the pile deleted. "Conservative" was
            # not the word for it, and neither was silence.
            profiles.failed[support.id] = type(exc).__name__
    project._support_bond_cache = profiles
    return profiles


#: Why a placed support put NO force on the surface being priced. They
#: travel in the caller's ``reasons`` list, the way ``slice_surface``
#: reports its own decisions: a counter kept on the module would survive
#: between analyses, which is the leak rule 5 exists for.
#:
#: Every one of them is a legitimate calculation decision, and none is
#: legitimate as SILENCE. A reinforcement left out lowers no number and
#: raises none: the factor of safety is the one for the model WITHOUT
#: it, which is conservative, plausible, and looks exactly like a correct
#: answer. That is defect D62, and it is why these exist.

#: The support never reaches the surface. The common case, and one of the
#: two seen most in practice: a bolt too short to cross the critical
#: circle.
SUPPORT_NO_CROSSING = "no_crossing"

#: It crosses, but the crossing falls in no slice, so there is no local
#: base to attach the force to. NO surface the slicer builds reaches
#: this: ``_slip_polyline`` is drawn from the same slice list that is
#: then searched, and the slicer refuses any interval of non-positive
#: width, so the slices are contiguous and monotonic in x and every point
#: of that polyline lies inside one of them. The guard is kept because it
#: is real and costs nothing; its test builds a deliberately holed slice
#: list rather than pretending a model can produce one.
SUPPORT_NO_SLICE = "no_slice"

#: Its type measures its pressure diagram from the CREST, and both ends
#: sit at the same elevation, so there is no crest to measure from.
#: Refusing beats guessing — the number would otherwise depend on which
#: end was clicked first — but refusing in SILENCE is this defect, and
#: the comment on that guard already promised the analysis would report
#: it.
SUPPORT_NO_CREST = "no_crest"

#: It crosses, and develops no capacity there: neither axial nor shear.
#: Worded as "develops no capacity where it crosses" and never as "its
#: type has zero capacity", because those are different facts about
#: different causes and only the first is a property of the MODEL.
#: Until v0.1.163 a bond profile that failed to build landed here too --
#: exactly the confusion this wording was guarding against, which wording
#: alone could not prevent. It now has the two constants below, and this
#: one means again what it says (defect D95).
SUPPORT_NO_CAPACITY = "no_capacity"

#: Its class is not in the registry, so ``resolve_support_type`` returned
#: None and ``support_type_pairs`` dropped it before the loop ever saw
#: it. Not a calculation decision at all: a file naming a support type
#: this build does not have, read as though it were fine. Until v0.1.149
#: this was a ``continue`` inside the loop like the four above; D66 moved
#: where it happens, not whether it is silent.
SUPPORT_UNKNOWN_TYPE = "unknown_type"

#: Its head and tail coincide, so there is no segment to cross anything
#: (``rules.support_has_no_length``). v0.1.313, defect D313: no door places
#: one any more, but a file or a script still can, and it was reported as
#: ``SUPPORT_NO_CROSSING`` -- true, and the wrong thing to fix. Broken
#: input, like the type above, and decided only where the support has
#: already missed the surface, so the hot path pays nothing for it.
SUPPORT_NO_LENGTH = "no_length"

#: Pricing it raised :class:`~ogr_core.support.SupportEvaluationError`, so
#: this ONE support is left out and the others still count. v0.1.161,
#: defect D94: until then an exception anywhere in here was answered by
#: ``resolve_support_terms`` with "this model carries no reinforcement",
#: which dropped ALL of them at once and said nothing. The asymmetry that
#: made it visible is in this very loop -- ``shear_at`` had its own guard
#: and ``force_at`` had none, so the same plugin failing in the axial
#: capacity cost fifteen sheets and failing in the shear cost one vector.
SUPPORT_NOT_PRICEABLE = "not_priceable"

#: Its ``shear_at`` raised something that is NOT a
#: :class:`~ogr_core.support.SupportEvaluationError` -- a bug in the plugin,
#: not a model that cannot be priced. v0.1.162, defect D98, and one of the
#: two that describe a support which DOES contribute: it keeps its axial
#: capacity and loses its shear, so it has no business in the count of the
#: ones that put no force on the surface. Hence a list, a sentence and a
#: paragraph of its own rather than an entry in
#: ``method_note_messages.UNCONTRIBUTING``, which would have said the
#: opposite of what happened. The exception class name is appended after a colon, because
#: "the shear was not counted" and "the shear was not counted BECAUSE
#: ``TypeError``" are not the same help to whoever has to fix the plugin.
SUPPORT_SHEAR_FAILED = "shear_failed"

#: Building its bond profile raised, and what its type makes of no profile
#: is exactly nothing: ``PileMicropile`` in Ito-Matsui mode and
#: ``HelicalAnchor`` have no zero-stress envelope to fall back on. v0.1.163,
#: defect D95. It really does put no force on the surface, so unlike the
#: two above it belongs in that count -- but under its OWN reason, because
#: "develops no capacity where it crosses" is a fact about the model and
#: this is a fact about the type, and the two ask for different remedies.
#: The exception class name rides after the colon, as in D98; the reader
#: files it under the bare key and pastes the name onto that fragment.
SUPPORT_BOND_PROFILE_NO_FORCE = "bond_profile_no_force"

#: The same failure on a type that DOES have an envelope at zero effective
#: stress -- ``GroutedTiebackFriction`` and ``Geosynthetic``. The support
#: stays in the equilibrium, priced at less than the model carries, which
#: makes it the second of the two reasons that describe a support which
#: contributes: same shape as D98, and the same treatment.
SUPPORT_BOND_PROFILE_FAILED = "bond_profile_failed"


def compute_support_effects(
    project: "Project",
    surface: "SurfaceProtocol",
    slices,
    *,
    reasons: Optional[list] = None,
    failures: Optional[list] = None,
) -> list[SupportEffect]:
    """Compute the list of per-slice support effects on a slip surface.

    Returns an empty list if the project has no supports or none of
    them intersect the slip surface.

    v0.1.155 - when a list is passed as ``reasons``, it collects
    ``(support id, reason)`` for every PLACED support that ends up
    contributing nothing, each one of the ``SUPPORT_*`` constants above.

    Keyword-only, and None by default, because this function runs once
    per trial surface for every method: on the hot path the whole cost is
    one ``is not None`` per support that was being abandoned anyway, and
    nothing at all for a support that contributes.
    ``uncontributing_support_notes`` is the single caller that passes a
    list, once, on the surface the run reports.

    v0.1.162, defect D98 - that last sentence needs two exceptions.
    ``SUPPORT_SHEAR_FAILED`` travels on this same channel describing a
    support that DOES contribute, one that kept its axial capacity and
    lost its shear vector to a plugin bug; ``SUPPORT_BOND_PROFILE_FAILED``
    (v0.1.163, defect D95) describes one priced off its zero-stress
    envelope because its profile would not build. Both are written as the
    constant plus ``":" + the exception class name`` rather than a bare
    constant, so the note can say which bug. The hot path still pays
    nothing for either: the branches that append them do not exist for a
    ``shear_at`` that answers or a profile that builds. The single reader
    knows to take these two out before counting - a support priced at less
    than its declared capacity is not one that "puts no force on the
    surface", and filing it as one would say the opposite of what happened.

    Its sibling ``SUPPORT_BOND_PROFILE_NO_FORCE`` is the other half of
    D95 and goes the other way: there the profile failed on a type with no
    envelope at all, so the support genuinely put nothing on the surface
    and is counted with the six - just not as ``SUPPORT_NO_CAPACITY``,
    which says the model develops no capacity there rather than that the
    program could not work out how much.

    Collecting HERE rather than re-deriving the same decisions inside the
    note is the point: the rule that decides and the rule that counts
    must be the same code, or one of them goes stale - the lesson written
    at the top of ``support_notes.py``.

    v0.1.161 - ``failures`` is the second collector, and it is passed by
    ``resolve_support_terms`` on EVERY reinforced surface rather than once
    per run: a support that cannot be priced has to reach the result, not
    just the note. It collects ``(support id, reason)`` for the sixth
    reason only, the one that is not a calculation decision. Two channels
    because they answer to two readers - ``reasons`` counts what the
    analysis decided, ``failures`` carries what it could not read - and
    merging them would make the hot path pay for the wordy one.

    Two silences this cannot see, documented so the note does not claim
    otherwise: a project with no supports at all, and a slip polyline
    with fewer than two points. Both return before the loop, and both are
    conditions the caller can test for itself.
    """
    from ogr_core.support import crest_reading, support_type_pairs

    supports = getattr(project, "supports", []) or []
    if not supports:
        return []

    # Failure direction: from settings. v0.1.231 (D227) -- read as it is:
    # an ``except`` here turned any setting it could not read into
    # right-to-left without a word, which flips the sense of a tangent,
    # horizontal or perpendicular support force. The enum has no third
    # value, so a failure to read it is a broken project, and says so.
    from ogr_core.project.units import FailureDirection
    is_l2r = (project.settings.units.failure_direction
              == FailureDirection.LEFT_TO_RIGHT)

    slip_xy = _slip_polyline(surface, slices)
    if len(slip_xy) < 2:
        return []
    bond_profiles = _bond_profiles(project)
    # v0.1.163, defect D95 -- why a missing profile is missing, so that a
    # support depending on one is not diagnosed as a support the model
    # gives no capacity to. Read with ``getattr`` and not as attributes:
    # ``test_support_pullout_v1116.py`` fixes by contract that anything may
    # be written on that cache attribute, a plain ``dict`` included.
    bond_failed = getattr(bond_profiles, "failed", None)
    bond_refused = getattr(bond_profiles, "refused", None)
    s_list = slices.slices if hasattr(slices, "slices") else slices
    effects: list[SupportEffect] = []
    # v0.1.149 — the type arrives WITH the instance, resolved by identity
    # (``resolve_support_type``). The second ``{TYPE_ID: type}``
    # dictionary of this module lived here, and that there were two was
    # part of the defect: fixing one would have left the other lying,
    # and the one that decides the number is not always the same one.
    pairs = support_type_pairs(project)
    if reasons is not None and len(pairs) != len(supports):
        # ``support_type_pairs`` leaves out a placement whose class the
        # registry does not have, so it never reaches the loop below.
        # Counted here because this is the only place holding both lists.
        # The ``reasons is not None`` test comes first so the hot path
        # short-circuits before the length compare.
        seen = {id(sup) for sup, _st in pairs}
        for sup in supports:
            if id(sup) not in seen:
                reasons.append(
                    (getattr(sup, "id", ""), SUPPORT_UNKNOWN_TYPE))
    for support, stype in pairs:
        # v0.1.161 -- defect D94. Wrapped so a support that cannot be
        # priced is dropped ALONE and the others still count. Until this
        # version there was no handler here at all and the one in
        # ``resolve_support_terms`` caught everything, so a single bolt
        # raising cost the whole reinforcement: on verification problem
        # 91 that is fifteen sheets for one, and a factor of safety
        # identical to the bare slope's with nothing to say so.
        #
        # The shape is the one ``shear_at`` below has had since
        # v0.1.124 -- a plugin must not kill a run -- except that this
        # one catches ONLY ``SupportEvaluationError`` and records the
        # reason. What ``shear_at`` still swallows whole is P-D98, and
        # it is not touched here.
        try:
            hit = support.intersection_with_polyline(slip_xy)
            if hit is None:
                if reasons is not None:
                    reasons.append((support.id, (
                        SUPPORT_NO_LENGTH if support_has_no_length(
                            project, support.head, support.tail)
                        else SUPPORT_NO_CROSSING)))
                continue
            ix, iy, d_from_head = hit
            # Find which slice this intersection falls into
            # v0.1.580 (D547) -- on a boundary between two slices, the one
            # whose column holds the bar on the mass's side: see
            # ``SUPPORT_TIE_TO_MASS_SIDE``. The side is read with the mean
            # of the two chords, the surface's slope being undefined there.
            slice_idx = _slice_index_at_x(s_list, ix)
            if (slice_idx is not None and slice_idx + 1 < len(s_list)
                    and SUPPORT_TIE_TO_MASS_SIDE):
                slope = 0.5 * (_chord_slope(s_list[slice_idx])
                               + _chord_slope(s_list[slice_idx + 1]))
                slice_idx = _slice_index_at_x(
                    s_list, ix, _mass_end_x(support, ix, iy, slope))
            if slice_idx is None:
                if reasons is not None:
                    reasons.append((support.id, SUPPORT_NO_SLICE))
                continue

            if bond_refused and support.id in bond_refused:
                # v0.1.163, defect D95 -- the type asked, in the documented
                # way, not to be priced, and until this version that ask
                # was answered by pricing it anyway off an envelope it may
                # not even have. Raised HERE and not at the top of the
                # ``try``, so a support this surface does not even cross is
                # still reported as one that does not cross it: in a grid
                # most surfaces miss most bolts, and answering every one of
                # them "could not be priced" would stamp ``support_failure``
                # on nearly every surface of the run and bury the D62 note.
                # A NEW instance and not the one that was caught, because
                # re-raising one object accumulates a traceback across the
                # thousands of surfaces a search evaluates -- and because
                # that exception cannot be copied (see ``_BondProfiles``).
                raise SupportEvaluationError(support.id,
                                             bond_refused[support.id])

            L_total = support.length()

            # v0.1.122 -- some profiles are defined from the CREST of the
            # support, not from its head. ``force_at`` never sees the instance,
            # so it cannot tell which end is higher; a wall drawn bottom-to-top
            # would silently invert its pressure diagram and return a
            # plausible, wrong number. Deciding it here, by geometry, is
            # the only place the question can be answered at all.
            #
            # v0.1.254 (D97) -- asked of ``crest_reading``, the one rule the
            # interface asks too. Level is decided to a tolerance relative to
            # the support's length, not by ``tail.y == head.y``, which a
            # support 1e-15 off level skipped; and when the tail is the
            # crest the profile is read from the tail as well
            # (``BondProfile.flipped``), not only the distance -- a pile
            # drawn bottom to top integrated from its tip.
            reading = crest_reading(support, stype,
                                    bond_profiles.get(support.id))
            if reading is None:
                # No crest to measure from. Refusing beats guessing: the
                # analysis reports it instead of publishing a number that
                # depends on the drawing order.
                # v0.1.155 - and since D62 it really is reported. This
                # comment promised it for two versions while the guard
                # returned in silence.
                if reasons is not None:
                    reasons.append((support.id, SUPPORT_NO_CREST))
                continue
            d_along = reading.along(d_from_head, L_total)
            crest, other = reading.crest, reading.other

            F = stype.force_at(d_along, L_total, reading.bond)

            # v0.1.124 -- the SHEAR capacity, at last connected to something.
            # Until this version ``shear_at`` and ``SUPPORTS_SHEAR`` were
            # declared by three types, editable, serialised and read by NOBODY
            # outside ``ogr_core/support/support.py``: a configurable control
            # that could not move the number, which is the defect rule 7
            # exists for. The reference says what it does, in words: "the
            # vector perpendicular to the bolt direction, and opposite to the
            # direction of failure, is added to the overall bolt capacity
            # vector [...] the support force at the base of the slice is no
            # longer parallel to the support but angled in a direction
            # opposite to the slip direction". So it is a SECOND vector, not a
            # bigger axial one, and the two are summed here.
            V = 0.0
            if getattr(stype, "SUPPORTS_SHEAR", False):
                try:
                    V = max(0.0, float(stype.shear_at(d_along, L_total)))
                except SupportEvaluationError:
                    # v0.1.162, defect D98 -- up to the per-support handler
                    # below, which is where a support that cannot be priced
                    # is answered. This guard sat INSIDE that ``try`` and
                    # caught it first, so ``docs/plugins.md`` promised that
                    # "force_at AND shear_at answer with a number or raise
                    # SupportEvaluationError [...] that exception is the ONLY
                    # one the engine catches" while for shear it was quietly
                    # discarded: a plugin honouring the written contract to
                    # the letter got the one answer the contract rules out.
                    raise
                except Exception as exc:  # noqa: BLE001
                    # A plugin must not kill a run -- and since D98 it does
                    # not do it in silence either. The support KEEPS its
                    # axial capacity and loses only this vector, so this is
                    # not one of the six reasons a support puts no force on
                    # the surface: it gets its own list and its own sentence
                    # in ``uncontributing_support_notes``. Recording it is
                    # free -- we are inside the handler already -- and the
                    # hot path pays nothing, because this branch does not
                    # exist for a ``shear_at`` that answers.
                    if reasons is not None:
                        reasons.append(
                            (support.id,
                             SUPPORT_SHEAR_FAILED + ":" + type(exc).__name__))
                    V = 0.0
            # A support with no axial capacity left but some shear still acts.
            # Before v0.1.124 the guard was ``F <= 0`` alone, which was right
            # only because the shear reached nothing.
            #
            # v0.1.163, defect D95 -- and WHY it develops none matters. A
            # profile that would not build lands in both branches below
            # depending on the type, and neither of them is
            # ``SUPPORT_NO_CAPACITY``: that one says the model gives this
            # support nothing here, and these say the program could not
            # work out how much. Different facts, different remedies.
            broke = bond_failed.get(support.id) if bond_failed else None
            if F <= 0 and V <= 0:
                if reasons is not None:
                    why = (SUPPORT_BOND_PROFILE_NO_FORCE + ":" + broke
                           if broke else SUPPORT_NO_CAPACITY)
                    reasons.append((support.id, why))
                continue
            if broke and reasons is not None:
                # It DID contribute, off its zero-stress envelope, with
                # less reinforcement than the model carries: the shape of
                # D98 rather than of the six reasons above, and treated
                # the same way -- off the count, sentence of its own.
                reasons.append(
                    (support.id, SUPPORT_BOND_PROFILE_FAILED + ":" + broke))

            # Force orientation angle. v0.1.214 (D151) -- the slope of the
            # slice just found, not a second search that could miss it.
            slip_slope = _chord_slope(s_list[slice_idx])
            ang = _support_force_angle(support, slip_slope, is_l2r, stype)
            Fh = F * math.cos(ang)
            Fv = F * math.sin(ang)
            # v0.1.214 (D151) -- the part directed along the slip surface,
            # kept apart before a shear vector joins it: on a circle it is
            # a base shear (see ``TANGENT_AS_BASE_SHEAR``).
            from ogr_core.support import ForceOrientation
            if support.orientation == ForceOrientation.TANGENT_TO_SLIP:
                t_h, t_v = Fh, Fv
            else:
                t_h = t_v = 0.0
            if V > 0.0:
                perp = _resisting_perpendicular(
                    support.axis_angle_rad(),
                    _resisting_tangent_angle(slip_slope, is_l2r))
                Fh += V * math.cos(perp)
                Fv += V * math.sin(perp)
                # The RESULTANT replaces the axial force from here on, which is
                # what makes the split into T_S and T_N, the Active/Passive
                # flag and the nine methods work unchanged. With ``V = 0`` the
                # arithmetic below is untouched, bit for bit, and that is what
                # protects every model validated before this version.
                F = math.hypot(Fh, Fv)
                ang = math.atan2(Fv, Fh)

            from ogr_core.support import ForceApplication
            is_active = (support.force_application == ForceApplication.ACTIVE)

            # v0.1.584 (D500) -- the slice under the head receives the
            # force, with everything else as read at the crossing; see
            # ``FORCE_AT_HEAD_APPLIED``. A head over no slice of this mass
            # keeps the crossing's.
            at_head = False
            if (FORCE_AT_HEAD_APPLIED
                    and getattr(support, "force_at_head", False) is True
                    and getattr(stype, "FORCE_AT_HEAD", False)):
                head_idx = _slice_index_at_x(s_list, support.head.x)
                if head_idx is not None:
                    slice_idx, at_head = head_idx, True

            # v0.1.122 -- where the resultant acts. Every type but a retaining
            # wall asked for the centroid acts at the cut, and then the two
            # points coincide and the couple below is exactly zero.
            ax, ay = ix, iy
            if (getattr(stype, "force_location", "intersection") == "centroid"
                    and hasattr(stype, "resultant_arm") and L_total > 0.0):
                # v0.1.123 -- the profile goes in too. A wall knows its own
                # diagram in closed form, but an Ito-Matsui pile does not: its
                # diagram IS the sampled profile, so the centroid cannot be
                # computed without it.
                arm = stype.resultant_arm(d_along, L_total, reading.bond)
                ux = (other.x - crest.x) / L_total
                uy = (other.y - crest.y) / L_total
                ax, ay = crest.x + arm * ux, crest.y + arm * uy

            effects.append(SupportEffect(
                slice_index=slice_idx,
                intersection_x=ix,
                intersection_y=iy,
                force_magnitude=F,
                force_angle_rad=ang,
                force_h=Fh,
                force_v=Fv,
                is_active=is_active,
                support_id=support.id,
                application_x=ax,
                application_y=ay,
                tangent_h=t_h,
                tangent_v=t_v,
                at_head=at_head,
            ))
        except SupportEvaluationError as exc:
            # The sixth reason, and the only one that is not a
            # legitimate calculation decision: the other five say what
            # the model IS, this one says the model could not be read.
            if reasons is not None:
                reasons.append((support.id, SUPPORT_NOT_PRICEABLE))
            if failures is not None:
                failures.append((support.id, exc.reason))
            continue

    return effects


def uncontributing_support_notes(project, result) -> list[str]:
    """Say how many placed supports put no force on the reported surface.

    Defect D62. A reinforcement that contributes nothing lowers no number
    and raises none: what comes out is the factor of safety of the model
    WITHOUT it, which is conservative, plausible, and indistinguishable
    from a correct answer. The user drew the support, sees it on the
    canvas, and until this version nothing said the analysis had left it
    out. Five ways in, all of them silent, and the whole point of this
    function is that they stop being silent. (Five when this was written:
    D94, D98 and D95 each found another, and the count in this sentence is
    left as it stood so that the history of it reads straight.)

    Asked per SURFACE and not per model, for the reason
    :func:`reversed_support_notes` gives: which supports contribute is a
    property of the surface being priced, so the same bolt can count for
    one circle and not for another. Asked on the surface the run REPORTS
    and not inside the search, where it would recompute the same sentence
    for thousands of trial surfaces.

    ONE aggregated line, and the aggregation IS the threshold the defect
    asked for. Deliberately no "only warn above X %" gate: measured over
    the eight geosynthetic walls of the verification bank, the count of
    silent supports per method-model runs 0, 1, 7, 8 and 13 out of 15, so
    a fraction gate would hide "none of the 15 contributed" behind "most
    walls look like this", which is the silence this exists to break.
    A per-support line would be the wall of warnings; a single line is
    the same shape as every other note in ``warnings``.

    Reporting only: nothing in the analysis changes either way, and no
    number moves.

    v0.1.162, defect D98 - it can return more than one line now, and the
    ones after the first are about the opposite case: a support that DID
    contribute, with less than it declares, because its ``shear_at`` raised
    or (v0.1.163, defect D95) because its bond profile would not build.
    That fact has no place in the count above - "3 of the 4 supports placed
    put no force" must not include a support that put force - so those are
    taken off the list before anything is counted and get sentences of
    their own.

    They go AFTER on purpose. The first line is the consequential one: it
    ends in "this factor of safety is the one for the slope with no
    reinforcement at all", and a reader who stops after one line has to
    have read that.

    One silence remains, and it is deliberate: if the result carries a
    ``support_failure`` from D94 this returns above without ever asking,
    so a lost shear vector, or a support priced off an envelope, is not
    mentioned on a surface whose reinforcement could not be priced at all.
    The larger fact is already being reported and it subsumes these. The
    price is real and was weighed: a model mixing a refused profile with a
    failed one reports only the first. Lifting it would mean evaluating
    the surface a second time here, which is exactly what D94 removed.
    """
    supports = list(getattr(project, "supports", None) or [])
    if not supports:
        return []
    surface = getattr(result, "surface", None)
    slices = getattr(result, "slices", None)
    if surface is None or not slices:
        return []

    total = len(supports)

    # v0.1.161 - the sentence comes from the RESULT and not from a second
    # evaluation (defect D94). Until this version the only way to learn
    # that the supports had been lost was to run the whole computation
    # again here, inside a ``try`` of its own, which made it a note that
    # only the critical surface of a search could ever get: a surface
    # evaluated by hand, by the CLI or by the verification bank went
    # through none of this and came back mute. Now the solver writes the
    # reason on the result it returns and this reads it.
    said = ((getattr(result, "details", None) or {}).get("support_failure")
            or "")
    if said:
        return [_mnote(MN.SUPPORT_UNPRICED, said=as_nested(said))]

    reasons: list = []
    try:
        compute_support_effects(project, surface, slices, reasons=reasons)
    except SupportEvaluationError as exc:
        # Only reachable where the failure happens OUTSIDE the per-support
        # loop and the caller handed a result that carries no ``details``
        # - a hand-built one, or one from a method that predates the key.
        # Narrowed from ``except Exception`` with the handler it mirrors:
        # a note must not kill a run, but it must not hide a TypeError
        # either, and the solve that produced this result already walked
        # the same code without raising.
        return [_mnote(MN.SUPPORT_NONE_REACHED, total=total,
                       error=str(exc))]

    # v0.1.162, defect D98 -- the two reasons that describe a support which
    # CONTRIBUTES come OFF the list before anything is counted. A support
    # whose ``shear_at`` raised, or whose bond profile would not build on a
    # type that has an envelope without one (v0.1.163, defect D95), is in
    # the equilibrium with part of its capacity, so counting it among the
    # ones that put no force would publish a sentence that is simply false;
    # and letting either through untouched would be worse than that,
    # because the tail of this function reads ``silent`` against ``total``.
    partial: dict = {}
    fell_back: dict = {}
    no_profile: dict = {}
    kept: list = []
    for sid, why in reasons:
        if why.startswith(SUPPORT_SHEAR_FAILED + ":"):
            exc_name = why.split(":", 1)[1]
            partial[exc_name] = partial.get(exc_name, 0) + 1
        elif why.startswith(SUPPORT_BOND_PROFILE_FAILED + ":"):
            # v0.1.163, defect D95 -- same treatment as the reason above
            # and for the same reason: it contributed.
            exc_name = why.split(":", 1)[1]
            fell_back[exc_name] = fell_back.get(exc_name, 0) + 1
        elif why.startswith(SUPPORT_BOND_PROFILE_NO_FORCE + ":"):
            # And its sibling goes the other way: back on the list, under
            # the BARE key so the table can find it, because this support
            # really did put no force and belongs in that count. Only the
            # exception name travels apart, to be pasted onto its own
            # fragment below -- the table formats one ``%d`` and no more.
            exc_name = why.split(":", 1)[1]
            no_profile[exc_name] = no_profile.get(exc_name, 0) + 1
            kept.append((sid, SUPPORT_BOND_PROFILE_NO_FORCE))
        else:
            kept.append((sid, why))
    reasons = kept

    extra: list = []
    if partial:
        n = sum(partial.values())
        extra.append(_mnote(MN.SUPPORT_SHEAR_FAILED, n=n,
                            errors=", ".join(sorted(partial))))
    if fell_back:
        # AFTER the D98 sentence, deliberately: that one has been the first
        # line of ``extra`` since v0.1.162 and a test reads it there.
        n = sum(fell_back.values())
        extra.append(_mnote(MN.SUPPORT_BOND_FAILED, n=n,
                            errors=", ".join(sorted(fell_back))))

    if not reasons:
        # Not ``return []``: the tail below would otherwise reach
        # "0 of the 1 supports placed put no force", which is the one
        # thing that did not happen.
        return extra

    counts: dict = {}
    for _sid, why in reasons:
        counts[why] = counts.get(why, 0) + 1
    silent = sum(counts.values())

    # v0.1.163 -- a loop rather than the comprehension it replaces, because
    # one of the seven fragments carries the exception class after it and
    # the table has nowhere to put it (defect D95).
    # v0.1.348 (D335) -- each fragment is a code of its own, nested in the
    # sentence that lists them; the one with the exception has its own
    # code with that name, because a suffix glued in English translates
    # into nothing.
    raised = ", ".join(sorted(no_profile))

    def _code(prefix, reason):
        if reason == SUPPORT_BOND_PROFILE_NO_FORCE and raised:
            return prefix + reason + MN.RAISED, {"errors": raised}
        return prefix + reason, {}

    parts = []
    for key, _one, _many, _bare in MN.UNCONTRIBUTING:
        n = counts.get(key)
        if not n:
            continue
        code, more = _code(MN.PART, key)
        parts.append(MN.nested_method_note(code, n=n, **more))

    if silent >= total:
        if total == 1:
            key = [k for k, _o, _m, _b in MN.UNCONTRIBUTING
                   if counts.get(k)][0]
            code, more = _code(MN.BARE, key)
            return [_mnote(MN.SUPPORT_ONLY_ONE_SILENT,
                           bare=MN.nested_method_note(code, **more))] + extra
        return [_mnote(MN.SUPPORT_NONE_FORCED, total=total,
                       parts=parts)] + extra
    return [_mnote(MN.SUPPORT_SOME_SILENT, silent=silent, total=total,
                   parts=parts)] + extra
