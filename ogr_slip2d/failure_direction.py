# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The failure direction, and the one place that says what it means.

**Convention** — ``RIGHT_TO_LEFT`` means the sliding mass moves towards
**decreasing x**: the crest is on the right, the toe on the left. It is
the default, and it is the convention the rest of the engine was already
written against:

* :mod:`ogr_slip2d.support_integration` gives a horizontal support force
  an angle of ``0`` (pointing +x) for a right-to-left failure, because a
  support RESISTS the movement;
* a tension crack forms at the crest, so a right-to-left failure is
  truncated at the **right-hand** end — but see
  :func:`crest_end_is_on_the_right`: since v0.1.109 that end is read off
  the surface's own geometry, and the declaration is only the tiebreak.

**What this setting does NOT do.** It does not orient the calculation.
Every method derives the sense of sliding from the geometry of each
individual surface (``slide_sign``, from the sign of ``Σ W·sin α``), and
that derivation is both more robust and per-surface, which a single
project-wide switch cannot be. Path Search likewise finds the toe as the
lower end of the slope face rather than from this setting — the reference
is explicit that its surfaces always start at the toe *regardless of the
failure direction*.

**And what it does since v0.1.582 (D555): it discards a surface that
slides AGAINST it.** The orientation of each surface is still its own; but
a surface whose own sense of sliding -- the sign of its driving moment or
force, ``slide_sign`` -- is opposite to the declared one is invalid, the
reference's error -107 ("the total driving moment or driving force is
negative in the declared direction", which its help says happens when the
failure direction is wrongly specified, or under large loads against the
expected direction). Except in a model whose declaration contradicts its
own ground (:func:`declared_contradicts_ground`): there the run already
says so in a note, and discarding would leave a one-faced slope with no
surface at all. See ``AGAINST_DIRECTION_INVALID``.

What is left, and what this module exists for, is the handful of places
where the geometry is genuinely **ambiguous** and something has to break
the tie. Those places are few on purpose: a setting wired into a decision
the geometry already answers correctly would be a setting that makes
results worse.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations


def is_left_to_right(project) -> bool:
    """True if the mass is declared to slide towards increasing x.

    Defensive by design: a project built in a test without full settings
    falls back to the default (right to left), the same fallback
    ``support_integration`` has used since v0.1.64.
    """
    try:
        from ogr_core.project.units import FailureDirection
        fd = project.settings.units.failure_direction
        return fd == FailureDirection.LEFT_TO_RIGHT
    except Exception:  # noqa: BLE001
        return False


def crest_is_on_the_right(project) -> bool:
    """True if the up-slope (crest) side lies at greater x.

    The crest is behind the sliding mass, so it is on the side the mass
    moves AWAY from: a right-to-left failure has its crest on the right.
    """
    return not is_left_to_right(project)


def crest_end_is_on_the_right(project, ground, x_left: float,
                              x_right: float) -> bool:
    """Which END of one slip surface is its up-slope (crest) end.

    **Geometry decides**: the crest of a surface is the end where the
    GROUND is higher. The declared failure direction only breaks a tie,
    which is the role this module reserves for it.

    Why not the declaration alone, as :func:`crest_is_on_the_right` gives
    it. Three reasons, and the third is the one that changed:

    * the reference's own help says a failure direction does not affect
      modelling options, and states the tension-crack rule in terms of
      "the crest of a slip surface", which is a property of the surface,
      not of the project;
    * :meth:`ogr_slip2d.surface.SlipCircle.apply_reverse_curvature` has
      tested both ends on geometry since v0.1.82, for the same reason:
      whichever end daylights above the centre is the one that reverses;
    * until v0.1.108 this choice only picked which slice received the
      water thrust in a tension crack — worth a percent. It now picks
      which HALF OF THE ARC survives truncation, worth twenty, and always
      on the unsafe side when wrong. D03d found nineteen benchmark models
      whose declared direction contradicted their own terrain.

    A genuine tie (two ends at the same ground elevation, e.g. a
    symmetric trench) falls back to the declaration.
    """
    from .surface import ground_y_at

    y_l = ground_y_at(ground, x_left)
    y_r = ground_y_at(ground, x_right)
    if y_l is None or y_r is None:
        return crest_is_on_the_right(project)
    # Relative to the surface's own horizontal extent, so the same slope
    # answers the same question in millimetres and in metres.
    tol = 1e-9 * max(abs(x_right - x_left), 1.0)
    if abs(y_r - y_l) <= tol:
        return crest_is_on_the_right(project)
    return y_r > y_l


def model_crest_is_on_the_right(project) -> bool:
    """Which end of the MODEL's ground is the crest: the higher one.

    v0.1.256 (D237) — the side a Block Search projection may dip on
    depends on it (``ogr_core.project.rules.block_angle_limits``). It is
    :func:`crest_end_is_on_the_right` across the whole ground profile, so
    geometry decides and the declaration only breaks a tie. Not the
    steepest face of :func:`slope_face`: that rule skips vertical segments,
    and on a vertical face — the very case the reference draws for the
    265° limit — it would fall back to a flat one.
    """
    from ogr_core.geometry import ground_surface

    external = project.external_boundary()
    if external is None:
        return crest_is_on_the_right(project)
    ground = ground_surface(external)
    verts = list(ground.vertices)
    if len(verts) < 2:
        return crest_is_on_the_right(project)
    return crest_end_is_on_the_right(project, ground, verts[0].x,
                                     verts[-1].x)


#: v0.1.576 (D548) -- with Slope Limits declared, the face is also one whose
#: TOE (its lower end) lies within the span of the windows. The searches that
#: read the face start at its toe, and the reference starts them within the
#: window nearest the toe of the slope (help, Path Search: one set halved, or
#: of two sets the one closest to the toe), so a face whose toe is outside
#: every window is not the slope being searched. On bank problem 042 (a dam,
#: windows 99.7-143.2 on the crest and 204.3-265 at the right toe) the left
#: face overlapped the span by its top 10 m and, steeper (0.49 against 0.40),
#: was taken: the paths started on the crest window as if it were the toe's,
#: steered back to the crest, and the search stayed at 2.1485 against the
#: reference's 1.877. Measured on the whole bank (``d548_censo_cara``): the
#: face moves on three models, all Path Searches with two windows. Off, for
#: the A/B: the v0.1.575 face.
FACE_TOE_IN_LIMITS = True


def steepest_face_index(top, project, limits=None) -> int:
    """Index of the segment of ``top`` that is the slope face.

    ``top`` is a ground profile sorted by x, as ``ground_surface`` builds
    it, and the face is its steepest segment. Vertical segments are
    skipped: they have no slope to compare, and the profile of a vertical
    cut steps rather than climbing.

    **The tie is what this function is for.** Two segments of IDENTICAL
    inclination — a symmetric embankment, a dyke with two benches at the
    same batter — cannot be separated by comparing steepness, and a
    strict ``>`` hands the decision to iteration order, which is always
    left to right. That is the one part of locating the face where the
    geometry really is ambiguous, and where the declared failure
    direction is the missing information rather than a second opinion on
    something already answered: the mass exits at the toe, so the face to
    take is the one whose toe lies on the side the mass is declared to
    move towards. Everything downstream still derives the toe as the
    lower end of the chosen face, because the reference is explicit that
    Path Search starts at the toe regardless of the direction.

    Two kinds of geometry the setting must NOT be able to touch, and both
    are guarded here rather than at the call sites:

    * a face that is genuinely the steepest — the near-tie band is
      relative, ``1e-6``, so an ordinary single-face slope answers the
      same whatever the direction is set to;
    * flat ground — with ``steepest`` at zero every segment falls inside
      that band, and a horizontal segment is not a face for the direction
      to choose between. Twenty-three benchmark models are shaped like
      that: a vertical wall whose upper envelope is entirely horizontal.

    v0.1.73 wired this into Path Search alone. v0.1.136 (defect D34) made
    it the shared rule: the three other sites that locate the face
    — ``slope_frame``, Block Search and Simulated Annealing — were still
    deciding it by iteration order, so on ambiguous geometry the setting
    did nothing, which is rule 7.
    """
    slopes = []
    for i in range(len(top) - 1):
        dx = top[i + 1].x - top[i].x
        dy = top[i + 1].y - top[i].y
        if abs(dx) < 1e-9:
            continue
        slopes.append((i, abs(dy / dx)))
    # v0.1.554 (D491) -- with Slope Limits declared, the face is a segment of
    # the ground being SEARCHED: one that overlaps the span of the windows by
    # a positive length. The ground profile can carry the sides of the model
    # as ground: on bank problem 105 they drift 0.1 m over 354 m, so they are
    # not vertical, and they are the steepest segments of the profile
    # (89.98 deg). The face was the left side, every frame built on it was
    # 0.25 m wide, and the particle swarm found nothing. The reference's
    # limits (0.09995 to 699.625, the two corners of the crest) leave both
    # sides out. With no segment overlapping, the whole profile as before.
    if limits:
        lo = min(a for a, _ in limits)
        hi = max(b for _, b in limits)
        tol = 1e-9 * max(top[-1].x - top[0].x, 1e-12)
        inside = [(i, s) for i, s in slopes
                  if min(top[i + 1].x, hi) - max(top[i].x, lo) > tol]
        if inside:
            slopes = inside
        # v0.1.576 (D548) -- and its toe within that span (see
        # ``FACE_TOE_IN_LIMITS``). With none, the faces above, as before.
        if FACE_TOE_IN_LIMITS:
            band = 1e-6 * max(top[-1].x - top[0].x, 1e-12)
            toe_in = [(i, s) for i, s in slopes
                      if lo - band <= (top[i].x if top[i].y <= top[i + 1].y
                                       else top[i + 1].x) <= hi + band]
            if toe_in:
                slopes = toe_in
    if not slopes:
        return 0
    steepest = max(s for _, s in slopes)
    # No face at all: keep the first non-vertical segment, which is what
    # the strict comparison returned and what the callers have always got.
    if steepest <= 0.0:
        return slopes[0][0]
    tied = [i for i, s in slopes if s >= steepest * (1.0 - 1e-6)]
    if len(tied) == 1:
        return tied[0]

    def _toe_x(i: int) -> float:
        a, b = top[i], top[i + 1]
        return a.x if a.y <= b.y else b.x

    return (min(tied, key=_toe_x) if crest_is_on_the_right(project)
            else max(tied, key=_toe_x))


#: v0.1.234 (D241) — whether the slope face is the run of segments
#: COLLINEAR with the steepest one (True) or that one segment alone (False,
#: every version up to 0.1.233). A module switch so the verification bank
#: can rebuild the engine that wrote an older file and attribute a change to
#: this version; the engine itself never turns it off.
FACE_IS_THE_COLLINEAR_RUN = True

#: Two consecutive profile segments are one straight face when the sine of
#: the angle between them is below this. Relative, like the tie band of
#: :func:`steepest_face_index` (1e-6 of the slope): a vertex placed ON the
#: face by a contact that meets it, or one rounded a millimetre off it in a
#: model drawn in metres, does not split the face, while a real change of
#: inclination does.
COLLINEAR_SINE = 1e-6


def _same_line(p, q, r) -> bool:
    """Whether segment p->q continues straight into q->r (same direction)."""
    ux, uy = q.x - p.x, q.y - p.y
    vx, vy = r.x - q.x, r.y - q.y
    lu = (ux * ux + uy * uy) ** 0.5
    lv = (vx * vx + vy * vy) ** 0.5
    if lu <= 0.0 or lv <= 0.0:
        return False
    if ux * vx + uy * vy <= 0.0:
        return False
    return abs(ux * vy - uy * vx) <= COLLINEAR_SINE * lu * lv


def slope_face(top, project, limits=None) -> tuple:
    """The slope face as a run of ``top``: ``(lo, hi)``, the indices of its
    two ends, ``lo < hi``.

    v0.1.234, defect D241. :func:`steepest_face_index` answers with ONE
    segment, and a face is not always one segment. Where a material contact
    or a water line meets the face, the ground profile carries a vertex
    there, so a straight face arrives in collinear pieces: on verification
    problem 52 the face (0, 0)-(30, 15) arrived as three, cut at (6, 3) and
    (18, 9) by two contacts. The pieces tie in steepness, the tie-break keeps
    the one whose toe lies on the declared side, and every search that reads
    the face sized its windows on a fifth of the slope. In the Path Search,
    whose turn-up schedule aims at a target set from the face's crest, that
    bent every trial path upward 6 m from the toe: Spencer 2.2515 on a model
    whose manual publishes 1.796, and 1.7901 with the same terrain once the
    face was read whole.

    The terrain is the same with and without such a vertex, so the search
    has to be too. The face is therefore the steepest segment — chosen and
    tie-broken exactly as before — extended over every neighbour that
    continues it in a straight line (:func:`_same_line`). A face that turns,
    however slightly beyond the tolerance, stays one segment; a vertical step
    never joins an inclined face.

    The five readers — Path Search, Block Search without objects, Simulated
    Annealing, and through :func:`ogr_slip2d.search.slope_frame` the Slope
    Search and the Particle Swarm — all take the face from here.

    ``limits`` are the search's Slope Limit windows, ``((lo, hi), ...)`` or
    None. With them the face is chosen among the segments the windows span
    (v0.1.554, D491; see :func:`steepest_face_index`), and all five readers
    pass them, so they still agree on one face.
    """
    i = steepest_face_index(top, project, limits)
    lo, hi = i, i + 1
    if not FACE_IS_THE_COLLINEAR_RUN or len(top) < 3:
        return lo, hi
    while lo > 0 and _same_line(top[lo - 1], top[lo], top[hi]):
        lo -= 1
    while hi < len(top) - 1 and _same_line(top[lo], top[hi], top[hi + 1]):
        hi += 1
    return lo, hi


# ======================================================================
#: v0.1.582 (D555) -- a surface that slides against the declared Failure
#: Direction is invalid, the reference's -107. Until v0.1.581 the
#: declaration only broke ties, so a two-faced slope reported the critical
#: surface of the face the user had not asked about: bank 005 (a dam, the
#: reference's face on the left) gave 1.670 on the right face, -14 % of the
#: reference's 1.94753, and 1.977 (+1.5 %) with the rule; 028 ej5, 1.0419
#: against the published 1.16, and 1.1633 (+0.28 %) with it; 074, symmetric,
#: the same factor on the face of the published surface. In the reference's
#: 289 original models of the bank its critical surface NEVER slides against
#: the declared direction (``_auditoria/P11c/censo_d555.*``). The sense read
#: is the method's own ``slide_sign`` (the sign of its driving moment or
#: force, as the reference's code is defined), not the crest end of the
#: surface. Decided by the owner (2026-12-17 and 2026-12-18), with the
#: exception of :func:`declared_contradicts_ground`. A module switch, read
#: at call time, for the A/B.
AGAINST_DIRECTION_INVALID = True

#: How much the two ends of the ground envelope may differ, relative to the
#: model's relief, before a declaration can contradict them; the value of
#: ``analysis_runner._FAILURE_DIRECTION_REL_TOL``, which measured it (a tie
#: is not a contradiction: a symmetric embankment has no geometric answer).
GROUND_END_REL_TOL = 0.01


def ground_end_elevations(project):
    """``(y_left, y_right, relief)`` of the upper envelope of the External
    Boundary, or None when there is none to read."""
    from ogr_core.geometry import ground_surface

    external = project.external_boundary()
    if external is None:
        return None
    vertices = list(ground_surface(external).vertices)
    if len(vertices) < 2:
        return None
    relief = max(v.y for v in vertices) - min(v.y for v in vertices)
    return vertices[0].y, vertices[-1].y, relief


def declared_contradicts_ground(project) -> bool:
    """True when the declared Failure Direction puts the crest on the end of
    the ground that is clearly LOWER (the run's failure-direction note).
    Compares only the two ends of the ground envelope; a tie within
    ``GROUND_END_REL_TOL`` of the relief is not a contradiction."""
    ends = ground_end_elevations(project)
    if ends is None:
        return False
    y_left, y_right, relief = ends
    if abs(y_left - y_right) <= GROUND_END_REL_TOL * relief:
        return False
    return (y_right > y_left) != crest_is_on_the_right(project)


def slides_against_declared(project, result) -> bool:
    """True when ``result`` slides against the declared Failure Direction:
    its ``slide_sign`` (+1 is a mass moving towards -x) is the opposite of
    the declared sense. False when the result carries no sense."""
    det = getattr(result, "details", None) or {}
    sign = det.get("slide_sign")
    if sign is None or sign == 0:
        return False
    moves_left = float(sign) > 0.0
    return moves_left == is_left_to_right(project)
