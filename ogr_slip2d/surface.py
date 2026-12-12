# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Slip-surface geometry.

A slip surface is the potential failure path whose Factor of Safety
we evaluate. OGR Slip2D supports two geometric families:

    - :class:`SlipCircle`  — arc defined by centre + radius
    - :class:`SlipSurface` — arbitrary polyline (non-circular)

Both produce the same public API (``intersect_with_ground``,
``base_y_at``, ``base_angle_at``) so the slicer can treat them uniformly.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional, Protocol
from uuid import uuid4

from ogr_core.geometry import Polyline, Vertex, envelope_y_at
# v0.1.343 (D337) -- the circle is the core's: the project stores the
# user's circles and rebuilds them on load. Re-exported here.
from ogr_core.geometry.slip_circle import (  # noqa: F401
    SlipCircle,
    ground_y_at,
)
# v0.1.427 (D357) -- and the hand-drawn polyline, likewise the core's.
from ogr_core.geometry.user_polyline import UserPolylineSurface  # noqa: F401


# ----------------------------------------------------------------------
def leaves_soil_region(circle: "SlipCircle", external_vertices: list,
                       x_l: float, x_r: float) -> bool:
    """True when the arc between ``x_l`` and ``x_r`` leaves the soil.

    The reference states the rule plainly under *Grid Search*: "if a
    circular surface extends past the lower limits of the External
    Boundary, the surface is discarded, and is not analyzed", and its
    report counts those surfaces under error code −103 — "two surface /
    slope intersections, but one or more surface / nonslope external
    polygon intersections lie between them. This usually occurs when the
    slip surface extends past the bottom of the soil region."

    ``x_l`` and ``x_r`` are consecutive GROUND crossings, so by
    construction the arc meets no ground between them. Any further
    intersection of the *lower* arc with the external polygon strictly
    inside the chord is therefore an intersection with a non-ground part
    of the boundary — the floor or a side — and the mass it would enclose
    is not made of soil.

    Only the lower arc is tested: the upper arc is not the slip surface.
    Disabled by the caller when Composite Surfaces is on, which is exactly
    what that option means — the surface then follows the boundary instead
    of being rejected by it.

    v0.1.445 (D420) — OGR's census counts it under −103 as well
    (``interpretation.ERROR_LEAVES_EXTERNAL``), and the search says it of a
    circle all of whose masses this rule drops; until then it was dropped
    without a word.
    """
    from ogr_core.geometry.ground import upper_y_at

    n = len(external_vertices)
    if n < 3 or x_r - x_l < 1e-9:
        return False
    # Relative to the chord: the same model in millimetres and in metres
    # must reject and accept the same surfaces.
    span = x_r - x_l
    tol = 1e-6 * max(span, circle.radius)

    for i in range(n):
        p1 = external_vertices[i]
        p2 = external_vertices[(i + 1) % n]
        dx = p2.x - p1.x
        dy = p2.y - p1.y
        a = dx * dx + dy * dy
        if a < 1e-14:
            continue
        b = 2 * ((p1.x - circle.centre_x) * dx + (p1.y - circle.centre_y) * dy)
        c = ((p1.x - circle.centre_x) ** 2
             + (p1.y - circle.centre_y) ** 2
             - circle.radius ** 2)
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        # v0.1.550 (D479) -- a DOUBLE root is the arc touching this edge, not
        # crossing it: the arc stays on the soil side and the mass contains
        # nothing outside the model. ``sq / sqrt(a)`` is the length of the
        # chord the circle cuts on the edge's line, so a chord no longer
        # than ``tol`` is a tangency (a dip of chord^2 / 8R below the edge,
        # 7e-11 ft on the published circle of bank problem 77, whose lowest
        # point is exactly the floor y = 127). Until now the coincident root
        # was read as an exit through the floor and the circle was refused
        # as -103 -- or accepted -- depending on the rounding of ``disc``, so
        # the same circle answered or not according to how the boundary was
        # drawn.
        if sq / math.sqrt(a) <= tol:
            continue
        for t in ((-b - sq) / (2 * a), (-b + sq) / (2 * a)):
            if not (-1e-9 <= t <= 1 + 1e-9):
                continue
            x = p1.x + t * dx
            if x <= x_l + tol or x >= x_r - tol:
                continue
            y = p1.y + t * dy
            arc_y = circle.base_y_at(x)
            if arc_y is None or abs(y - arc_y) > tol:
                continue          # meets the UPPER arc, not the surface
            gy = upper_y_at(external_vertices, x)
            if gy is not None and abs(gy - y) <= tol:
                continue          # a ground crossing after all
            return True
    return False


# ----------------------------------------------------------------------
class SurfaceProtocol(Protocol):
    """Minimum interface every slip geometry must satisfy."""

    def base_y_at(self, x: float) -> Optional[float]: ...
    def base_angle_at(self, x: float) -> float: ...
    def x_range(self) -> tuple[float, float]: ...
    def to_dict(self) -> dict: ...

    # v0.1.111 — the two questions the slicer used to answer for itself with
    # ``isinstance`` and a peek at ``.polyline``. A surface knows where it
    # bends and how deep it goes; the slicer does not, and a third geometry
    # made that gap a defect rather than a wart (see ``CompositeSurface``).
    def kinks(self, x_l: Optional[float] = None,
              x_r: Optional[float] = None) -> list[float]: ...
    def y_span(self, x_l: float,
               x_r: float) -> Optional[tuple[float, float]]: ...


# ----------------------------------------------------------------------
@dataclass
class SlipSurface:
    """Arbitrary (non-circular) slip surface.

    Represented as a polyline sorted by ascending x. The solver assumes
    the surface is single-valued in y(x) — a reasonable restriction for
    real slope-failure geometries.
    """

    polyline: Polyline
    id: str = field(default_factory=lambda: str(uuid4()))
    # v0.1.109 — see :class:`SlipCircle`. Error code −119 of the
    # reference exists precisely because a non-circular surface meets a
    # tension crack the same way a circular one does.
    tension_cracks: list = field(default_factory=list)
    tension_crack_wall: Optional[tuple] = None
    # v0.1.233 (D99) — the Group ID of the Block Search group that generated
    # this surface, when the search ran with Multiple Groups; None otherwise
    # (every other search, and a Block Search without groups). It only says
    # where the surface came from: no calculation reads it.
    block_group: Optional[int] = None
    # v0.1.465 (D357) -- Sarma's data per vertex, by the vertex's exact
    # coordinates: ``{(x, y): θ°}`` and ``{(x, y): (c, φ°)}``, or None
    # (:func:`attach_vertex_data`). FIELDS, and not attributes hung on the
    # object, so every door that rebuilds a surface carries them: the copy
    # of a weak layer's cases (``dataclasses.replace``), the seed of the
    # statistics (``to_dict``/``from_dict``) and Optimize's walk (its
    # ``_make``). Hung as attributes they were lost in all three, and F
    # moved 1.08827 -> 1.13722 without a word (the review of v0.1.465).
    vertex_angles: Optional[dict] = None
    vertex_strength: Optional[dict] = None

    def __post_init__(self) -> None:
        # Enforce left-to-right ordering
        self.polyline.vertices.sort(key=lambda v: v.x)

    def base_y_at(self, x: float) -> Optional[float]:
        verts = self.polyline.vertices
        if not verts or x < verts[0].x or x > verts[-1].x:
            return None
        for p1, p2 in zip(verts[:-1], verts[1:]):
            if p1.x <= x <= p2.x:
                if abs(p2.x - p1.x) < 1e-12:
                    return (p1.y + p2.y) / 2.0
                t = (x - p1.x) / (p2.x - p1.x)
                return p1.y + t * (p2.y - p1.y)
        return None

    def base_angle_at(self, x: float) -> float:
        verts = self.polyline.vertices
        for p1, p2 in zip(verts[:-1], verts[1:]):
            if p1.x <= x <= p2.x:
                if abs(p2.x - p1.x) < 1e-12:
                    return math.pi / 2
                return math.atan((p2.y - p1.y) / (p2.x - p1.x))
        return 0.0

    def x_range(self) -> tuple[float, float]:
        verts = self.polyline.vertices
        return (verts[0].x, verts[-1].x) if verts else (0.0, 0.0)

    # ------------------------------------------------------------------
    def kinks(self, x_l: Optional[float] = None,
              x_r: Optional[float] = None) -> list[float]:
        """Its own vertices, strictly inside the span.

        Every one is a mandatory slice cut: a slice base belongs to one
        segment of the surface or to another, never to a blend, and a slice
        straddling a vertex gets a base angle that is neither of the two
        real ones. What that cost is recorded in ``_slice_boundaries``: a
        0.14 m near-vertical step invisible inside a 1.26 m slice, and
        Block Search returning 0.821 on a slope whose circular minimum is
        1.124.

        The 1e-9 margin is ABSOLUTE, which the project's own rule says it
        should not be. It is kept exactly as it was because this method was
        extracted from the slicer, not rewritten: changing the margin here
        changes which surfaces are cut and therefore every non-circular
        number in the suite.
        """
        lo = -math.inf if x_l is None else x_l + 1e-9
        hi = math.inf if x_r is None else x_r - 1e-9
        return [v.x for v in self.polyline.vertices if lo < v.x < hi]

    def y_span(self, x_l: float,
               x_r: float) -> Optional[tuple[float, float]]:
        """Exact ``(y_min, y_max)`` over ``[x_l, x_r]``.

        A polyline is not convex, so its interior vertices can sit outside
        the envelope of the two ends and all of them have to be looked at.
        """
        ys = [self.base_y_at(x_l), self.base_y_at(x_r)]
        ys = [y for y in ys if y is not None]
        if not ys:
            return None
        lo, hi = min(ys), max(ys)
        for v in self.polyline.vertices:
            if x_l <= v.x <= x_r:
                lo = min(lo, v.y)
                hi = max(hi, v.y)
        return lo, hi

    def to_dict(self) -> dict:
        """Serialised form, without ``tension_crack_wall`` on purpose.

        v0.1.240 (D90). The wall is not data but a consequence: the face of
        the mass at its crest, from the crack line up to the ground, where
        the water in the crack pushes. Stored, it would be redundant while
        the model is unchanged — a polyline rebuilt from this dictionary
        ends on the crack line and the slicer gives it the same wall again
        (``slicer.CRACK_WALL_ON_LINE``; measured on the phi = 0 slope of
        ``test_tension_crack_truncation_v1109``, the same factor to the last
        digit) — and false once the crack or the ground is edited, which
        is the case the slicer now refuses to trust an old wall in
        (``slicer._wall_is_the_models``). ``tension_cracks`` is only what
        is drawn.
        """
        return {
            "type": "polyline",
            "id": self.id,
            "polyline": self.polyline.to_dict(),
            # v0.1.109 — the vertical wall a tension crack leaves. The
            # polyline itself is already truncated, so without this the
            # drawing would stop in mid-air.
            "tension_cracks": [list(t) for t in self.tension_cracks],
            # v0.1.465 (D357) -- only when there are any, so the dictionary
            # of a surface without them does not move
            **({"vertex_angles": [[x, y, a] for (x, y), a in
                                  sorted(self.vertex_angles.items())]}
               if self.vertex_angles else {}),
            **({"vertex_strength": [[x, y, c, p] for (x, y), (c, p) in
                                    sorted(self.vertex_strength.items())]}
               if self.vertex_strength else {}),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SlipSurface":
        s = cls(polyline=Polyline.from_dict(data["polyline"]))
        if "id" in data:
            s.id = data["id"]
        s.tension_cracks = [tuple(t) for t in data.get("tension_cracks", [])]
        angles = {(float(x), float(y)): float(a)
                  for x, y, a in data.get("vertex_angles") or ()}
        strength = {(float(x), float(y)): (float(c), float(p))
                    for x, y, c, p in data.get("vertex_strength") or ()}
        s.vertex_angles = angles or None
        s.vertex_strength = strength or None
        return s


# ----------------------------------------------------------------------
@dataclass
class CompositeSurface:
    """A circular arc clipped to the FLOOR of the model.

    Composite Surfaces, in the words of the reference program's own help: a
    circular surface that "extends past the lower limits of the External
    Boundary" is not discarded but made to "conform to the shape of the
    External Boundary, between the two circle intersection points along the
    lower edge". Which is to say the surface is, at every abscissa, the
    higher of the arc and the floor::

        base_y(x) = max(arc(x), floor(x))

    Written as a maximum rather than as "arc, then floor, then arc" on
    purpose: that phrasing needs the arc to dip below exactly once, and a
    shaped bedrock horizon — which is the whole reason the option exists —
    can be crossed any number of times. The maximum reduces to the
    documented three-piece surface when there is one dip, generalises with
    no special cases, and states the mechanics directly: the floor
    constrains the surface from BELOW and nowhere else, so where the arc
    comes back up into the soil the arc is the surface again.

    NOT a subclass of :class:`SlipCircle`, and that is the design decision
    of the whole class. The four moment methods dispatch on
    ``isinstance(surface, SlipCircle)`` to the classical circular formula,
    which divides the radius out of every term because every base normal
    points at the centre. On the linear stretches it does not: the normal
    is offset from the centre and has a moment of its own — the ``Σ N·f``
    term of Fredlund and Krahn (1977), which is exactly the term their
    general formulation carries so that composite surfaces can be solved at
    all. A composite therefore takes the general moment balance of
    :mod:`ogr_slip2d.moment_balance`, about the centre of its own circle;
    :func:`moment_axis` is what hands it that centre.

    Measured on the composite surface of verification problem 22 — Fredlund
    and Krahn (1977), a 1 ft weak layer along the floor of the model and a
    published circle that dips 5 ft below it — 40 slices, dry case, against
    what that manual publishes::

        moment axis            Ordinary  Bishop   Spencer   GLE
        polyline auto-axis      -0.31 %  -1.84 %  +0.13 %  +0.13 %
        centre of the circle    +0.23 %  +0.08 %  +0.10 %  +0.11 %

    ``bedrock`` is the LOWER envelope of the external boundary
    (:func:`ogr_core.geometry.bedrock_surface`), never a material boundary:
    the option is defined against the External Boundary alone, and a
    bedrock horizon is modelled by shaping its lower edge.
    """

    circle: SlipCircle
    bedrock: Polyline
    x_left: Optional[float] = None
    x_right: Optional[float] = None
    id: str = field(default_factory=lambda: str(uuid4()))
    # Both inherited from the circle the composite was built from: the
    # reverse-curvature crack and the user's Tension Crack wall are decided
    # before the clipping and are not changed by it.
    tension_cracks: list = field(default_factory=list)
    tension_crack_wall: Optional[tuple] = None

    # ------------------------------------------------------------------
    # The circle's own geometry, readable straight off the composite. It is
    # what the reported centre and radius of the surface are, and what the
    # moment axis is; the arc itself is always evaluated THROUGH ``circle``
    # so that the one-ulp handling of ``_lower_arc_disc`` (v0.1.100) stays
    # in a single place.
    @property
    def centre_x(self) -> float:
        return self.circle.centre_x

    @property
    def centre_y(self) -> float:
        return self.circle.centre_y

    @property
    def radius(self) -> float:
        return self.circle.radius

    # ------------------------------------------------------------------
    def _tol(self) -> float:
        """Elevation tolerance, RELATIVE to the circle it was built from."""
        return 1e-12 * max(self.radius, 1e-300)

    def _bedrock_y_at(self, x: float) -> Optional[float]:
        # The FLOOR of the model, so a vertical step there is worth its
        # bottom end and not its top.
        return ground_y_at(self.bedrock, x, upper=False)

    def follows_bedrock_at(self, x: float) -> bool:
        """True where the FLOOR is the slip surface and not the arc."""
        arc = self.circle.base_y_at(x)
        floor = self._bedrock_y_at(x)
        if floor is None:
            return False
        if arc is None:
            return True
        return floor > arc + self._tol()

    # ------------------------------------------------------------------
    def base_y_at(self, x: float) -> Optional[float]:
        """``max(arc, floor)`` — see the class docstring."""
        arc = self.circle.base_y_at(x)
        floor = self._bedrock_y_at(x)
        if arc is None:
            return floor
        if floor is None:
            return arc
        return floor if floor > arc else arc

    def base_angle_at(self, x: float) -> float:
        """Inclination of whichever branch is the surface at ``x`` [rad].

        The arc wins ties, and that matters at one place worth naming: the
        two endpoints are GROUND crossings, so the arc is the surface
        there, and ``daylight_tangent_note`` reads the angle there to
        decide whether the surface leaves the ground too steeply for a
        fixed slice count to resolve.
        """
        if not self.follows_bedrock_at(x):
            return self.circle.base_angle_at(x)
        verts = self.bedrock.vertices
        for p1, p2 in zip(verts[:-1], verts[1:]):
            if p1.x <= x <= p2.x and abs(p2.x - p1.x) > 1e-12:
                return math.atan((p2.y - p1.y) / (p2.x - p1.x))
        return 0.0

    def x_range(self) -> tuple[float, float]:
        if self.x_left is not None and self.x_right is not None:
            return (self.x_left, self.x_right)
        return self.circle.x_range()

    # ------------------------------------------------------------------
    def _transitions(self) -> list[float]:
        """Abscissae where the arc meets the floor, i.e. where it changes.

        Solved segment by segment against the circle rather than sampled: a
        transition is a MANDATORY slice cut, and a cut found by sampling
        moves when the sampling does.
        """
        out: list[float] = []
        verts = self.bedrock.vertices
        cx, cy, r = self.centre_x, self.centre_y, self.radius
        tol = 1e-9 * max(r, 1e-300)
        for p1, p2 in zip(verts[:-1], verts[1:]):
            dx, dy = p2.x - p1.x, p2.y - p1.y
            a = dx * dx + dy * dy
            if a < 1e-14 or abs(dx) < 1e-12:
                continue          # a vertical step is not a crossing
            b = 2 * ((p1.x - cx) * dx + (p1.y - cy) * dy)
            c = (p1.x - cx) ** 2 + (p1.y - cy) ** 2 - r * r
            disc = b * b - 4 * a * c
            if disc < 0.0:
                continue
            sq = math.sqrt(disc)
            for t in ((-b - sq) / (2 * a), (-b + sq) / (2 * a)):
                if not (-1e-9 <= t <= 1 + 1e-9):
                    continue
                x = p1.x + t * dx
                y = p1.y + t * dy
                arc_y = self.circle.base_y_at(x)
                # The UPPER arc can cut the floor too, and it is not the
                # slip surface: only the lower one is.
                if arc_y is None or abs(y - arc_y) > tol:
                    continue
                out.append(x)
        return out

    def _bedrock_bends(self) -> list[float]:
        """Abscissae where the FLOOR itself changes slope.

        Not every vertex of ``bedrock`` is one. The envelope is emitted at
        every breakpoint of the boundary, so a flat floor under a slope with
        three kinks arrives as four collinear vertices; on problem 22 that
        is a vertex at x = 140 in the middle of a straight stretch at
        y = 15. Passing it on as a mandatory cut would spend a slice on a
        bend that does not exist — and the slicer's budget is finite, which
        is exactly the failure this class is careful about.

        The test is the cross product of the two adjacent segments,
        RELATIVE to their lengths, so it reads the same in millimetres and
        in metres.
        """
        verts = self.bedrock.vertices
        out: list[float] = []
        for a, b, c in zip(verts[:-2], verts[1:-1], verts[2:]):
            ux, uy = b.x - a.x, b.y - a.y
            vx, vy = c.x - b.x, c.y - b.y
            scale = math.hypot(ux, uy) * math.hypot(vx, vy)
            if scale > 0.0 and abs(ux * vy - uy * vx) > 1e-9 * scale:
                out.append(b.x)
        return out

    def kinks(self, x_l: Optional[float] = None,
              x_r: Optional[float] = None) -> list[float]:
        """Abscissae where this surface changes slope, strictly inside.

        Two kinds, and both are mandatory slice cuts: the arc-to-floor
        transitions, and the floor's own bends in the stretches where the
        floor IS the surface. A floor bend under a stretch the arc wins is
        not a kink of the surface and must not spend a slice.

        On the composite of verification problem 22 this returns exactly
        two abscissae, which is why the surface can be described at all
        without running into the slicer's "more mandatory cuts than slices"
        refusal — the trap a hand-built polyline of the same surface falls
        into as soon as the arc is described finely.
        """
        lo, hi = self.x_range() if x_l is None or x_r is None else (x_l, x_r)
        if lo is None or hi is None or hi <= lo:
            return []
        tol = 1e-9 * (hi - lo)
        marks = [x for x in self._transitions() if lo + tol < x < hi - tol]
        marks += [x for x in self._bedrock_bends()
                  if lo + tol < x < hi - tol and self.follows_bedrock_at(x)]
        marks.sort()
        out: list[float] = []
        for x in marks:
            if not out or x - out[-1] > tol:
                out.append(x)
        return out

    def clips_the_arc(self) -> bool:
        """True when this composite differs from the circle it came from.

        The sign of ``floor - arc`` is CONSTANT between two consecutive
        breakpoints: over such an interval the floor is one straight
        segment and the arc one smooth piece, and every place the two swap
        is by definition a transition, which is a breakpoint. Sampling one
        midpoint per interval therefore decides the whole interval, and the
        question is answered exactly with a handful of evaluations.

        Not derived from :meth:`kinks` being non-empty, which is the
        tempting shortcut: a transition falling exactly ON an endpoint is
        not an interior cut and would not appear there, and the arc would
        then be handed back unclipped — the very defect this class exists
        to fix, surviving in the corner where the ground meets the floor.
        """
        x_l, x_r = self.x_range()
        if x_l is None or x_r is None or x_r <= x_l:
            return False
        marks = sorted({x_l, x_r, *self.kinks(x_l, x_r)})
        return any(self.follows_bedrock_at(0.5 * (a + b))
                   for a, b in zip(marks[:-1], marks[1:]))

    def y_span(self, x_l: float, x_r: float) -> Optional[tuple[float, float]]:
        """Exact ``(y_min, y_max)`` of the surface over ``[x_l, x_r]``.

        Exact and not sampled, and this is the one that bites. Between two
        consecutive breakpoints the surface is either a straight floor
        segment — extremes at its ends — or a piece of arc, whose only
        interior extreme is the bottom of the circle. Evaluating the ends,
        the kinks and that bottom therefore covers every case.

        The slicer uses this span to throw away material boundaries that
        cannot cut the surface. Answer it the way a plain arc would and
        problem 22 reports (20, 60) for a surface that runs along y = 15:
        the weak layer at y = 16 falls outside, is culled by bounding box,
        and stops being a mandatory cut — silently, which is the worst way
        to lose a layer.
        """
        xs = [x_l, x_r] + self.kinks(x_l, x_r)
        if x_l <= self.centre_x <= x_r and not self.follows_bedrock_at(
                self.centre_x):
            xs.append(self.centre_x)
        ys = [y for y in (self.base_y_at(x) for x in xs) if y is not None]
        if not ys:
            return None
        return min(ys), max(ys)

    # ------------------------------------------------------------------
    def drawing_vertices(self, samples: int = 60) -> list[tuple[float, float]]:
        """The surface as a polyline, for drawing and for export.

        The kinks are included exactly; the arc stretches between them are
        sampled. This is a PICTURE of the surface, never the surface the
        slicer works on — that one keeps its arc exact.
        """
        x_l, x_r = self.x_range()
        if x_l is None or x_r is None or x_r <= x_l:
            return []
        xs = [x_l + (x_r - x_l) * i / samples for i in range(samples + 1)]
        xs += self.kinks(x_l, x_r)
        xs.sort()
        out: list[tuple[float, float]] = []
        for x in xs:
            y = self.base_y_at(x)
            if y is None:
                continue
            if out and x - out[-1][0] <= 1e-12 * (x_r - x_l):
                continue
            out.append((x, y))
        return out

    def to_dict(self) -> dict:
        """Serialised form.

        Carries the circle it came from AND the polyline it became. The
        circle, because that is what a composite is reported by — it has a
        centre and a radius and is picked off the slip-centre grid by them
        — and because it is enough to rebuild the surface: re-clipping the
        same circle against the same model gives the same composite, which
        is what the probabilistic sampler relies on. The polyline, because
        a drawing of the arc alone would be a picture of a surface that was
        never analysed.

        v0.1.240 (D90) — and no ``tension_crack_wall``, for the reason
        :meth:`SlipSurface.to_dict` gives: a wall is derived from the
        surface, the crack and the ground of the model it is sliced on.
        """
        return {
            "type": "composite",
            "id": self.id,
            "centre_x": self.centre_x,
            "centre_y": self.centre_y,
            "radius": self.radius,
            "x_left": self.x_left,
            "x_right": self.x_right,
            "vertices": [list(p) for p in self.drawing_vertices()],
            "tension_cracks": [list(t) for t in self.tension_cracks],
        }


# ----------------------------------------------------------------------
@dataclass(frozen=True)
class WeakLayerBand:
    """One weak layer, as the slip surface sees it.

    A band is a polyline plus the identifier of the material whose strength
    the surface mobilises where it runs along it. It carries no thickness:
    a joint between two gabion courses, a geomembrane interface or a bedding
    plane are all modelled as a line, which is the whole point — a thin band
    of material HAS thickness, and a surface can cut it diagonally instead
    of following it.
    """

    polyline: Polyline
    material_id: Optional[str] = None
    boundary_id: str = ""

    def x_range(self) -> tuple[float, float]:
        vs = self.polyline.vertices
        if not vs:
            return (0.0, 0.0)
        xs = [v.x for v in vs]
        return (min(xs), max(xs))

    def y_at(self, x: float) -> Optional[float]:
        """HIGHEST elevation of the band at ``x``, or None outside it.

        Highest, and not the first branch found, because a band enters the
        surface through a maximum (see :class:`WeakLayerSurface`): where a
        band doubles back or steps vertically, the branch that can capture
        the surface is its upper one. A band that never doubles back — every
        real joint — has one value there and the choice does not arise.
        """
        vs = self.polyline.vertices
        best: Optional[float] = None
        for p1, p2 in zip(vs[:-1], vs[1:]):
            lo_x, hi_x = (p1.x, p2.x) if p1.x <= p2.x else (p2.x, p1.x)
            if x < lo_x or x > hi_x:
                continue
            if abs(p2.x - p1.x) < 1e-12:
                y = max(p1.y, p2.y)
            else:
                t = min(1.0, max(0.0, (x - p1.x) / (p2.x - p1.x)))
                y = p1.y + t * (p2.y - p1.y)
            if best is None or y > best:
                best = y
        return best

    def angle_at(self, x: float) -> Optional[float]:
        """Inclination of the segment that provides :meth:`y_at`, in rad."""
        vs = self.polyline.vertices
        best_y: Optional[float] = None
        best_a: Optional[float] = None
        for p1, p2 in zip(vs[:-1], vs[1:]):
            lo_x, hi_x = (p1.x, p2.x) if p1.x <= p2.x else (p2.x, p1.x)
            if x < lo_x or x > hi_x:
                continue
            if abs(p2.x - p1.x) < 1e-12:
                y, a = max(p1.y, p2.y), math.pi / 2
            else:
                t = min(1.0, max(0.0, (x - p1.x) / (p2.x - p1.x)))
                y = p1.y + t * (p2.y - p1.y)
                a = math.atan((p2.y - p1.y) / (p2.x - p1.x))
            if best_y is None or y > best_y:
                best_y, best_a = y, a
        return best_a

    def segments(self) -> list:
        vs = self.polyline.vertices
        return list(zip(vs[:-1], vs[1:]))

    def bends(self) -> list[float]:
        """Abscissae where the band itself changes slope.

        Not every vertex is one: a boundary drawn with a redundant point in
        the middle of a straight run would otherwise spend a mandatory slice
        cut on a bend that does not exist. Same relative cross-product test
        as :meth:`CompositeSurface._bedrock_bends`, and for the same reason.
        """
        vs = self.polyline.vertices
        out: list[float] = []
        for a, b, c in zip(vs[:-2], vs[1:-1], vs[2:]):
            ux, uy = b.x - a.x, b.y - a.y
            vx, vy = c.x - b.x, c.y - b.y
            scale = math.hypot(ux, uy) * math.hypot(vx, vy)
            if scale > 0.0 and abs(ux * vy - uy * vx) > 1e-9 * scale:
                out.append(b.x)
        return out


def _surface_pieces(surface) -> tuple[Optional["SlipCircle"], list]:
    """The circular piece and the straight pieces of a resolved surface.

    Returned as a pair so that intersecting anything with a slip surface is
    written once instead of once per surface class. A circle contributes its
    arc and no segments; a polyline the reverse; a composite BOTH, which is
    exactly why the two come back together rather than being dispatched on.
    """
    if isinstance(surface, SlipCircle):
        return surface, []
    if isinstance(surface, CompositeSurface):
        vs = surface.bedrock.vertices
        return surface.circle, list(zip(vs[:-1], vs[1:]))
    poly = getattr(surface, "polyline", None)
    if poly is not None:
        vs = poly.vertices
        return None, list(zip(vs[:-1], vs[1:]))
    return None, []


def _segment_crossings(p1, p2, q1, q2) -> list[float]:
    """Abscissae where segment p1-p2 meets segment q1-q2, ends included.

    Parallel segments return nothing on purpose: a stretch where the two run
    along each other is not a place where one overtakes the other, and
    reporting every point of it as a crossing would flood the slicer with
    mandatory cuts.
    """
    rx, ry = p2.x - p1.x, p2.y - p1.y
    sx, sy = q2.x - q1.x, q2.y - q1.y
    den = rx * sy - ry * sx
    if abs(den) < 1e-14:
        return []
    t = ((q1.x - p1.x) * sy - (q1.y - p1.y) * sx) / den
    u = ((q1.x - p1.x) * ry - (q1.y - p1.y) * rx) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return [p1.x + t * rx]
    return []


def _circle_segment_crossings(circle: "SlipCircle", p1, p2) -> list[float]:
    """Abscissae where the LOWER arc of ``circle`` meets segment p1-p2."""
    dx, dy = p2.x - p1.x, p2.y - p1.y
    a = dx * dx + dy * dy
    if a < 1e-14 or abs(dx) < 1e-12:
        return []                 # a vertical step is not a crossing
    cx, cy, r = circle.centre_x, circle.centre_y, circle.radius
    b = 2 * ((p1.x - cx) * dx + (p1.y - cy) * dy)
    c = (p1.x - cx) ** 2 + (p1.y - cy) ** 2 - r * r
    disc = b * b - 4 * a * c
    if disc < 0.0:
        return []
    sq = math.sqrt(disc)
    tol = 1e-9 * max(r, 1e-300)
    out: list[float] = []
    for t in ((-b - sq) / (2 * a), (-b + sq) / (2 * a)):
        if not (-1e-9 <= t <= 1 + 1e-9):
            continue
        x = p1.x + t * dx
        y = p1.y + t * dy
        arc_y = circle.base_y_at(x)
        # The UPPER arc can cut the same line, and it is not the surface.
        if arc_y is None or abs(y - arc_y) > tol:
            continue
        out.append(x)
    return out


@dataclass
class WeakLayerSurface:
    """A resolved slip surface clipped to one or more weak layers.

    The rule, in one line::

        base_y(x) = max( base(x), highest active weak layer at x )

    the same shape as :class:`CompositeSurface`, and it states the same
    mechanics: a weak layer constrains the surface from BELOW and nowhere
    else. It is the reference interface's own description read literally — a
    surface "continues down into the soil, and if it hits a weak layer it
    will traverse along the weak layer until either it hits the ground
    surface, it finds the original slip surface intersection on its way back
    to the ground surface, or it subducts another weak layer with higher
    elevation". Each of those three exits is a place where the maximum swaps
    branch: to the ground at the ends, back to the base where the two cross
    again, and to the other joint where that one is higher.

    Written as a maximum rather than as "descend, follow, ascend" for the
    reason the composite gives: that phrasing needs the base to dip below
    exactly once, and a stepped wall with four joints can be crossed any
    number of times. The maximum reduces to the documented three-piece
    surface when there is one dip and generalises with no special cases.

    NOT a subclass of :class:`SlipCircle`, deliberately, and for the same
    reason :class:`CompositeSurface` is not: on the stretches where a joint
    is the surface the base normal no longer points at the centre, so the
    classical circular moment formula does not hold and the general balance
    of Fredlund and Krahn (1977) is the one that applies.

    ``bands`` is the set of layers ACTIVE for this evaluation, which is not
    necessarily every layer in the model: under *automatic case generation*
    the same base surface is clipped once per subset and the worst answer is
    the one that counts. See :mod:`ogr_slip2d.weak_layers`.
    """

    base: object
    bands: tuple = ()
    x_left: Optional[float] = None
    x_right: Optional[float] = None
    id: str = field(default_factory=lambda: str(uuid4()))
    # Inherited from the surface this was clipped from: REVERSE CURVATURE is
    # decided BEFORE any weak layer is considered — it belongs to the circle
    # that generated the mass, where its arc turns back towards the centre
    # — and clipping does not revisit it.
    #
    # v0.1.253 (D253) — the USER'S TENSION CRACK is not inherited: it is
    # decided on THIS surface, where it meets the crack boundary. Until this
    # version the base's wall was inherited too and the slicer accepted it as
    # already decided, so a surface running along a joint ABOVE the crack
    # line kept the wall of the bare mass: shear strength counted inside a
    # zone the crack says has none ("once the soil is cracked, all strength
    # on the plane of the crack is lost", Duncan, Wright and Brandon 2014,
    # p. 15; "shear resistance along tension cracks should be ignored",
    # USACE EM 1110-2-1902, p. 1-4), and a wall standing below the surface's
    # own end. A circle is truncated by the search before any joint is
    # considered, so every surface clipped from it carried the circle's wall:
    # on the planar joint of ``test_weak_layer_v1121`` with a dry crack,
    # 1.5861 against the 1.5570 of the block on the joint (Hoek and Bray
    # 1981), +1.87 % on the unsafe side. The reference's own definitions read
    # the same way: its crack forms where the failure surface meets the crack
    # boundary, and its weak layer clips the failure surface. A surface
    # clipped onto a joint never runs below its base, so its own crossing
    # lies inside the extent it inherits, and the slicer finds it there. (The
    # order of evaluation was a second defect: see
    # ``weak_layers._own_copy``.)
    tension_cracks: list = field(default_factory=list)
    tension_crack_wall: Optional[tuple] = None

    def __post_init__(self) -> None:
        if self.x_left is None or self.x_right is None:
            bl = getattr(self.base, "x_left", None)
            br = getattr(self.base, "x_right", None)
            if bl is None or br is None:
                bl, br = self.base.x_range()
            if self.x_left is None:
                self.x_left = bl
            if self.x_right is None:
                self.x_right = br
        if not self.tension_cracks:
            inherited = list(getattr(self.base, "tension_cracks", ()) or ())
            # The base's tension-crack wall is drawn in ``tension_cracks``
            # as well (``slicer.apply_tension_crack_truncation``); it is the
            # one entry that is not inherited (D253, above).
            wall = getattr(self.base, "tension_crack_wall", None)
            if wall is not None:
                inherited = [c for c in inherited
                             if tuple(c) != tuple(wall)]
            self.tension_cracks = inherited

    # ------------------------------------------------------------------
    @property
    def circle(self):
        """The circle this was ultimately clipped from, or None."""
        return _surface_pieces(self.base)[0]

    def x_range(self) -> tuple[float, float]:
        if self.x_left is not None and self.x_right is not None:
            return (self.x_left, self.x_right)
        return self.base.x_range()

    def _tol(self) -> float:
        """Elevation tolerance, RELATIVE to the span of the surface."""
        x_l, x_r = self.x_range()
        return 1e-12 * max(abs(x_r - x_l), 1e-300)

    # ------------------------------------------------------------------
    def band_at(self, x: float):
        """The weak layer that IS the surface at ``x``, or None.

        None where the base wins, ties included: a joint that merely touches
        the surface without lifting it changes nothing, and a surface must
        not acquire a joint's strength by grazing it.
        """
        base_y = self.base.base_y_at(x)
        best_y: Optional[float] = None
        best = None
        for band in self.bands:
            y = band.y_at(x)
            if y is None:
                continue
            if best_y is None or y > best_y:
                best_y, best = y, band
        if best_y is None:
            return None
        if base_y is not None and best_y <= base_y + self._tol():
            return None
        return best

    def base_y_at(self, x: float) -> Optional[float]:
        base_y = self.base.base_y_at(x)
        best_y: Optional[float] = None
        for band in self.bands:
            y = band.y_at(x)
            if y is not None and (best_y is None or y > best_y):
                best_y = y
        if best_y is None:
            return base_y
        if base_y is None:
            return best_y
        return best_y if best_y > base_y else base_y

    def base_angle_at(self, x: float) -> float:
        band = self.band_at(x)
        if band is None:
            return self.base.base_angle_at(x)
        a = band.angle_at(x)
        return 0.0 if a is None else a

    # ------------------------------------------------------------------
    def _transitions(self) -> list[float]:
        """Abscissae where the winning branch changes.

        Three kinds, and all three are SOLVED rather than sampled, because
        each one is a mandatory slice cut and a cut found by sampling moves
        when the sampling does:

        * base against band — the surface meeting a joint and leaving it;
        * band against band — one joint subducting another;
        * the ENDS of a band, where the joint simply stops existing and the
          surface drops back to the base. That drop is vertical, which is
          the reason ``max_base_angle_deg`` exists.
        """
        circle, segments = _surface_pieces(self.base)
        out: list[float] = []
        for band in self.bands:
            bx0, bx1 = band.x_range()
            out.append(bx0)
            out.append(bx1)
            for q1, q2 in band.segments():
                if circle is not None:
                    out.extend(_circle_segment_crossings(circle, q1, q2))
                for p1, p2 in segments:
                    out.extend(_segment_crossings(p1, p2, q1, q2))
        for i, band in enumerate(self.bands):
            for other in self.bands[i + 1:]:
                for p1, p2 in band.segments():
                    for q1, q2 in other.segments():
                        out.extend(_segment_crossings(p1, p2, q1, q2))
        return out

    def _breakpoints(self, x_l: float, x_r: float) -> list[float]:
        """``[x_l, x_r]`` plus every interior change, sorted and merged."""
        tol = 1e-9 * max(abs(x_r - x_l), 1e-300)
        marks = [x for x in self._transitions() if x_l + tol < x < x_r - tol]
        marks += [x for x in self.base.kinks(x_l, x_r)
                  if x_l + tol < x < x_r - tol]
        for band in self.bands:
            marks += [x for x in band.bends() if x_l + tol < x < x_r - tol]
        marks.sort()
        out = [x_l]
        for x in marks:
            if x - out[-1] > tol:
                out.append(x)
        if x_r - out[-1] > tol:
            out.append(x_r)
        else:
            out[-1] = x_r
        return out

    def _intervals(self, x_l: float, x_r: float) -> list:
        """``(a, b, winner)`` over ``[x_l, x_r]``, one entry per breakpoint gap.

        The winner is read at the MIDPOINT of each gap, which decides the
        whole gap: between two consecutive breakpoints no branch overtakes
        another — that is what makes a breakpoint a breakpoint — so one
        evaluation answers for the interval exactly, without sampling it.
        """
        out: list = []
        marks = self._breakpoints(x_l, x_r)
        for a, b in zip(marks[:-1], marks[1:]):
            out.append((a, b, self.band_at(0.5 * (a + b))))
        return out

    def spans(self) -> list:
        """The stretches where a weak layer IS the surface.

        ``(x0, x1, band)`` per stretch, ascending in x, with consecutive gaps
        won by the same joint merged into one. This is what the slicer reads
        to give those slices the joint's strength, and what makes the ends of
        each stretch mandatory slice cuts so that no slice base is half on the
        joint and half off it.
        """
        x_l, x_r = self.x_range()
        if x_l is None or x_r is None or x_r <= x_l:
            return []
        out: list = []
        for a, b, band in self._intervals(x_l, x_r):
            if band is None:
                continue
            if out and out[-1][2] is band and out[-1][1] == a:
                out[-1] = (out[-1][0], b, band)
            else:
                out.append((a, b, band))
        return out

    def clips_the_base(self) -> bool:
        """True when this surface differs from the one it was clipped from.

        Decided on interval midpoints and not on ``kinks()`` being non-empty,
        for the reason :meth:`CompositeSurface.clips_the_arc` records: a
        transition landing exactly ON an endpoint is not an interior cut and
        would not appear there — and the surface would be handed back
        unclipped, which is the very defect this class exists to prevent,
        surviving in the corner where the joint meets the ground.
        """
        return bool(self.spans())

    # ------------------------------------------------------------------
    def kinks(self, x_l: Optional[float] = None,
              x_r: Optional[float] = None) -> list[float]:
        """Abscissae where this surface changes slope, strictly inside.

        The transitions between branches, plus the base's own kinks in the
        stretches the base wins, plus each joint's own bends in the
        stretches that joint wins. A bend under a stretch it does not win is
        not a kink of this surface and must not spend a slice: the slicer's
        budget is finite and it refuses a surface carrying more mandatory
        cuts than slices.
        """
        lo, hi = self.x_range() if x_l is None or x_r is None else (x_l, x_r)
        if lo is None or hi is None or hi <= lo:
            return []
        tol = 1e-9 * (hi - lo)
        intervals = self._intervals(lo, hi)
        base_kinks = set(self.base.kinks(lo, hi))
        out: list[float] = []
        for (a0, b0, w0), (a1, b1, w1) in zip(intervals[:-1], intervals[1:]):
            x = b0
            if not (lo + tol < x < hi - tol):
                continue
            if w0 is not w1:
                # The surface swaps branch here: base to joint, joint to
                # base, or one joint subducting another. Always a kink.
                out.append(x)
            elif w0 is None:
                # Both sides on the base: only the base's own kinks count.
                if any(abs(x - k) <= tol for k in base_kinks):
                    out.append(x)
            else:
                # Both sides on the SAME joint: only that joint's own bends.
                if any(abs(x - k) <= tol for k in w0.bends()):
                    out.append(x)
        # A candidate that turned out to change nothing is NOT a kink, and
        # spending a mandatory slice cut on it is not merely wasteful: the
        # slicer refuses a surface carrying more cuts than slices, so a joint
        # whose ends happen to lie over a stretch the base wins could make a
        # perfectly ordinary surface unanalysable. Measured before this
        # filter existed: a joint clipping one polyline reported four cuts
        # where two are real, and the factor of safety moved 1.6e-6 against
        # the same path built by hand — small, and entirely spurious.
        out.sort()
        merged: list[float] = []
        for x in out:
            if not merged or x - merged[-1] > tol:
                merged.append(x)
        return merged

    def y_span(self, x_l: float,
               x_r: float) -> Optional[tuple[float, float]]:
        """Exact ``(y_min, y_max)`` over ``[x_l, x_r]``.

        Interval by interval, because on each one a single branch wins: a
        joint is linear there so its extremes are its ends, and the base is
        asked for its own span over that sub-interval. Sampling instead
        would make the Minimum Elevation filter depend on the sample count,
        which is the class of defect v0.1.100 was spent on.
        """
        lo: Optional[float] = None
        hi: Optional[float] = None

        def _take(*vals):
            nonlocal lo, hi
            for v in vals:
                if v is None:
                    continue
                lo = v if lo is None else min(lo, v)
                hi = v if hi is None else max(hi, v)

        if x_r > x_l:
            for a, b, band in self._intervals(x_l, x_r):
                if band is None:
                    span = self.base.y_span(a, b)
                    if span is not None:
                        _take(span[0], span[1])
                    else:
                        _take(self.base.base_y_at(a), self.base.base_y_at(b))
                else:
                    _take(band.y_at(a), band.y_at(b))
                    for x in band.bends():
                        if a < x < b:
                            _take(band.y_at(x))
        # The ends belong to the surface whichever branch wins there.
        _take(self.base_y_at(x_l), self.base_y_at(x_r))
        if lo is None or hi is None:
            return None
        return lo, hi

    def drawing_vertices(self, samples: int = 60) -> list:
        """Points for drawing, breakpoints included so no corner is rounded."""
        x_l, x_r = self.x_range()
        if x_l is None or x_r is None or x_r <= x_l:
            return []
        marks = self._breakpoints(x_l, x_r)
        xs = set(marks)
        for a, b in zip(marks[:-1], marks[1:]):
            if self.band_at(0.5 * (a + b)) is None:
                n = max(2, int(samples * (b - a) / (x_r - x_l)))
                xs.update(a + (b - a) * k / n for k in range(1, n))
        out = []
        for x in sorted(xs):
            y = self.base_y_at(x)
            if y is not None:
                out.append((x, y))
        return out

    def to_dict(self) -> dict:
        return {
            "type": "weak_layer",
            "id": self.id,
            "base": self.base.to_dict(),
            "x_left": self.x_left,
            "x_right": self.x_right,
            "weak_layers": [
                {"x0": a, "x1": b, "material_id": band.material_id,
                 "boundary_id": band.boundary_id}
                for a, b, band in self.spans()
            ],
            "vertices": [list(p) for p in self.drawing_vertices()],
            "tension_cracks": [list(t) for t in self.tension_cracks],
        }


# ----------------------------------------------------------------------
def compose_with_bedrock(circle: SlipCircle, external):
    """Clip ``circle`` to the floor of the model, if it dips below it.

    Returns the circle UNCHANGED when its arc stays inside the soil, and
    that is not an optimisation: it is what keeps every model without
    escaping surfaces answering exactly as it did before the option
    existed. A composite is built only where the alternative — with the
    option off — is for the surface to be discarded outright, which is the
    trade the reference documents and its dialog illustrates.

    ``circle`` must already carry its endpoints. The caller resolves them,
    together with reverse curvature and the user's tension crack, before
    the clipping, so that the surface which gets clipped is the surface
    that gets analysed.
    """
    from ogr_core.geometry import bedrock_surface

    if circle.x_left is None or circle.x_right is None:
        return circle
    bedrock = bedrock_surface(external)
    if len(bedrock.vertices) < 2:
        return circle

    composite = CompositeSurface(
        circle=circle, bedrock=bedrock,
        x_left=circle.x_left, x_right=circle.x_right,
        tension_cracks=list(circle.tension_cracks or []),
        tension_crack_wall=getattr(circle, "tension_crack_wall", None),
    )
    if not composite.clips_the_arc():
        return circle
    return composite


# ----------------------------------------------------------------------
# ----------------------------------------------------------------------
def polyline_leaves_soil(points, external_vertices: list) -> bool:
    """True when a POLYLINE surface dips below the External Boundary.

    v0.1.126. The rule is the reference's, stated under *Grid Search*: "if
    a surface extends past the lower limits of the External Boundary, the
    surface is discarded, and is not analyzed", reported under its error
    code -103. :func:`leaves_soil_region` has enforced it for CIRCLES
    since v0.1.84 — and only for circles. A polyline never passed through
    it, because ``evaluate_surface`` hands one straight to the slicer.

    **What that cost.** Every surface an optimisation produces is a
    polyline, and the walk moves vertices towards a lower factor of
    safety, which is precisely the direction in which the outside of the
    model lies. Measured on verification problem 103, whose base is at
    y = 0: the optimised critical surface reached **y = -4.83**, was
    judged valid and admissible, and returned 1.0902 where the same
    surface clipped back to y >= 0 returns 1.2676. Sixteen per cent, on
    the unsafe side.

    And it is worse than analysing an empty region, because of what fills
    it: outside every material region ``Project.material_at`` answers
    None, and the slicer's fallback is the FIRST material of the project.
    On that model that is the embankment at cu = 60 kPa — the WEAKEST of
    the two — so the optimiser was not merely allowed to leave the model,
    it was rewarded for it. Anomaly D48; it is also the size and the sign
    of the long-standing anomaly of verification problem 41, where a Path
    Search reported a minimum below every published reference.

    The test is done at the surface's own vertices AND at every abscissa
    where the boundary's lower envelope has one of its own. Vertices
    alone would miss a straight segment passing under a base that steps
    up between them, which is exactly the shape a benched excavation
    has.
    """
    from ogr_core.geometry.ground import lower_y_at

    pts = [(float(p.x), float(p.y)) if hasattr(p, "x")
           else (float(p[0]), float(p[1])) for p in points]
    if len(pts) < 2 or not external_vertices:
        return False

    x_lo = min(p[0] for p in pts)
    x_hi = max(p[0] for p in pts)
    span = max(x_hi - x_lo, 1e-12)
    ys = [v.y for v in external_vertices]
    # Relative, never absolute: the same tolerance has to read the same in
    # metres and in feet. A surface grazing the floor of the model is not
    # leaving it.
    tol = 1e-9 * max(span, max(ys) - min(ys), 1e-12)

    def _surface_y(x):
        for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
            lo, hi = (x1, x2) if x1 <= x2 else (x2, x1)
            if lo - tol <= x <= hi + tol:
                if abs(x2 - x1) < 1e-12:
                    return min(y1, y2)
                t = (x - x1) / (x2 - x1)
                return y1 + t * (y2 - y1)
        return None

    abscissae = [p[0] for p in pts]
    abscissae += [v.x for v in external_vertices if x_lo < v.x < x_hi]
    for x in abscissae:
        sy = _surface_y(x)
        if sy is None:
            continue
        floor = lower_y_at(external_vertices, x, tol=tol)
        if floor is not None and sy < floor - tol:
            return True
    return False


# ----------------------------------------------------------------------
def moment_axis(surface, override=None) -> tuple[float, float]:
    """The point about which moment equilibrium is taken.

    A circle has one by definition: its centre. A polyline does not, and a
    moment method needs one anyway — which is why the reference program
    carries an explicit *Add Axis* option, described in its documentation as
    "a single axis point, which will be used for moment equilibrium
    calculations", and calculates one automatically per surface when the user
    has not placed it.

    ``override`` is that user-placed point, and wins for every surface.

    The automatic construction was NOT documented anywhere; it was measured
    from the reference's own output. A non-circular result reports ``xc, yc,
    r`` in its Global Minimum block, and those fields are the axis:

        chord = exit - entry
        axis  = midpoint(chord) + rot90(chord)        rot90: (x, y) -> (-y, x)

    Checked against the two reference surfaces (v0.1.92):

        Ej_1  built (82.5, 72.5)   reported (82.500000825, 72.500000825)
        Ej_2  built (2.5, 105.0)   reported (2.50000105, 105.00000105)

    to 1.2e-6 and 1.5e-6. The residual is the SAME shift in x and y in both
    cases, about 6.3e-9 of the model diagonal — noise from its own geometry
    code, not a different construction.

    The ``r`` it reports alongside is the MEAN distance from the axis to the
    surface vertices, which is a display value: it is not the distance to the
    endpoints (48.09 against the reported 47.21 in Ej_1), so it is not the
    radius of any circle through them.

    v0.1.126 — **the inference from a printed field to the axis in use is
    now checked, and it holds.** It was worth checking: a triple printed to
    be SHOWN need not be the one the engine computes with, and the ``r``
    beside it certainly is not. Both alternatives were run against the
    seven-method table that the reference publishes for these two
    hand-drawn surfaces (``tests/test_noncircular_validation_v192.py``),
    with the axis forced onto the printed point and with the centre of the
    circle that best fits the vertices:

                            published   printed axis   best-fit centre
        Ej_1 Ordinary        0.897423     0.89742        0.89407  (-0.37 %)
        Ej_1 Bishop          0.922931     0.92308        0.91866  (-0.46 %)
        Ej_2 Ordinary        1.36921      1.36921        1.38200  (+0.93 %)
        Ej_2 Bishop          1.42443      1.42318        1.46904  (+3.13 %)

    Ordinary reproduces the published value to SIX FIGURES on both
    surfaces with the printed axis, and it is the method with no
    inter-slice forces to hide behind. That is not a coincidence: the
    printed pair is the axis, and this construction is right.

    **What that costs, measured and left standing.** A moment-only method
    on a surface with no centre of rotation depends on where moments are
    taken, and this axis is not the centre of anything. The consequence is
    that a polyline INSCRIBED IN AN ARC does not reproduce the arc, even
    refined to the point of being it. On the deep critical circle of
    verification problem 103 (centre 125.400, 56.700, R 56.40, 200
    slices)::

                    Ordinary   Bishop   Spencer
        arc          1.3043    1.3043   1.3043
        24 chords    1.2470    1.2490   1.3051
        192 chords   1.2427    1.2500   1.3032

    Ordinary settles at -4.7 % and Bishop at -4.2 % and neither improves
    between 48 and 192 chords: that is the axis, not discretisation, and
    forcing the axis onto the true centre returns all three to 1.3043
    exactly. Spencer is unaffected because it satisfies force AND moment
    equilibrium, so its answer cannot depend on the point at all.

    So the -4.7 % is a property of the convention rather than a defect to
    fix here, and the number is worth carrying: it bounds what a
    moment-only factor of safety means on a non-circular surface, and it
    is the size of the anomaly recorded for verification problem 41, where
    a Path Search reported a minimum below every published reference.
    Anomaly D47; ``tests/test_moment_axis_v1126.py`` keeps both halves
    measured.

    v0.1.111 — a COMPOSITE surface is answered before the override is even
    read, and for the same reason a circle is: it has a real centre of
    rotation, the one its arc was drawn about, and a constructed axis would
    be a worse answer than the true one. It is not a preference. Measured on
    the composite of verification problem 22, 40 slices, dry: with the
    constructed axis Bishop comes out at -1.84 % of the published value and
    with the circle's own centre at +0.08 %. That measurement is the same
    finding as D47, two versions early and on one surface type.
    """
    if isinstance(surface, WeakLayerSurface):
        # v0.1.121 — a clipped surface keeps the axis rule of the surface it
        # was clipped from. Delegating instead of deciding again is the
        # point: a circle clipped by a joint still turns about its own
        # centre, and a polyline clipped by one still has no centre to turn
        # about. Clipping never moves the two ends — they are ground
        # crossings, and a joint lives below ground — so the constructed
        # axis of a clipped polyline is the same point as before.
        return moment_axis(surface.base, override)
    if isinstance(surface, CompositeSurface):
        return surface.centre_x, surface.centre_y
    if override is not None:
        return float(override[0]), float(override[1])
    if isinstance(surface, SlipCircle):
        return surface.centre_x, surface.centre_y
    verts = list(getattr(getattr(surface, "polyline", None), "vertices", ()))
    if len(verts) < 2:
        return 0.0, 0.0
    x0, y0 = verts[0].x, verts[0].y
    x1, y1 = verts[-1].x, verts[-1].y
    dx, dy = x1 - x0, y1 - y0
    return 0.5 * (x0 + x1) - dy, 0.5 * (y0 + y1) + dx


# ----------------------------------------------------------------------
def lowest_elevation(surface) -> Optional[float]:
    """The lowest y the surface actually reaches, or None if unanswerable.

    "Actually reaches" is the whole point: it is the minimum over the part
    of the surface that is analysed, not over the geometry it was built
    from. On a circle those are different things, and confusing them is
    easy — :meth:`SlipCircle.x_range` answers with the extent of the WHOLE
    circle, ``xc ± R``, while the surface runs only between ``x_left`` and
    ``x_right``, endpoints that a reverse-curvature tension crack may
    already have moved.

    Exact geometry rather than a minimum sampled over the slices, and that
    is deliberate: a sampled minimum would make the Minimum Elevation
    filter depend on the number of slices, which is the class of defect
    v0.1.100 and D05 were spent on. On a 46 m radius sliced 50 ways the
    sampling error is only ~4 mm, but a filter whose answer moves when the
    slicing changes has no defensible value at all.

    Used by the Minimum Elevation surface filter, whose rule is that a
    surface dipping below the user's elevation is discarded, not trimmed.

    v0.1.111 — a COMPOSITE has to be asked, not derived: the bottom of its
    circle is exactly the point the clipping removed, so answering with
    ``centre_y - radius`` would filter it on an elevation it never reaches.
    On problem 22 that is 10.0 against the 15.0 the surface actually runs
    along, and Minimum Elevation would discard the very surface the option
    exists to build.
    """
    if isinstance(surface, (CompositeSurface, WeakLayerSurface)):
        # v0.1.121 — and a weak-layer surface for the same reason as a
        # composite: the deepest point of the circle it came from is exactly
        # the part the joint removed, so answering from the circle would
        # filter it on an elevation it never reaches.
        x_l, x_r = surface.x_range()
        span = surface.y_span(x_l, x_r)
        return span[0] if span else None
    if isinstance(surface, SlipCircle):
        x_l, x_r = surface.x_left, surface.x_right
        if x_l is None or x_r is None:
            x_l, x_r = surface.x_range()
        if x_l > x_r:
            x_l, x_r = x_r, x_l
        # The arc's own lowest point is the bottom of the circle, and it
        # belongs to the surface only when the centre's abscissa is inside
        # the span; otherwise the arc is monotone and an endpoint wins.
        if x_l <= surface.centre_x <= x_r:
            return surface.centre_y - surface.radius
        ends = [surface.base_y_at(x_l), surface.base_y_at(x_r)]
        ends = [y for y in ends if y is not None]
        return min(ends) if ends else None

    verts = list(getattr(getattr(surface, "polyline", None), "vertices", ()))
    if verts:
        return min(v.y for v in verts)
    return None


# ======================================================================
# v0.1.427 (D357) -- the polyline the user draws by hand, as the engine
# evaluates it.

def slip_surface_of(user: "UserPolylineSurface",
                    refused: list = None) -> "SlipSurface":
    """A FRESH engine surface through the points of a hand-drawn polyline.

    Fresh on every call because the engine writes on the surface it is
    handed (the tension-crack truncation moves its last vertex), and the
    user's stored surface must come out of an analysis as it went in -- the
    rule the circles have kept since v0.1.131.

    Built from what ``checked_points`` returns, never from the stored points
    themselves: ``SlipSurface`` sorts its vertices by x, so a stored polyline
    that steps back in x would otherwise become ANOTHER surface without a
    word. Raises ``NotASurface`` (a ValueError) for a stored polyline that is
    not a surface (a hand-edited file, a script).

    ``refused``, a list, receives a ``NotASurface`` for each per-vertex datum
    of Sarma's method the rule refuses (``split_vertex_data``): the surface
    is built with the others, and the caller says them. One bad row of a
    hand-edited file used to cost the polyline for every method, with the
    note of a surface that does not advance in x (the review of v0.1.465).
    """
    from ogr_core.geometry.user_polyline import (checked_points,
                                                 split_vertex_data)
    pts = checked_points(user.points)
    surface = SlipSurface(polyline=Polyline(
        vertices=[Vertex(x, y) for x, y in pts], closed=False))
    # v0.1.465 (D357) -- Sarma's data per vertex, by the one rule, on the
    # surface by coordinates, where the method reads them
    # (``SarmaNonVertical.wedges_for``). They survive the copies of the
    # surface and the crack's truncation, which keeps interior vertices.
    good, bad = split_vertex_data(pts, getattr(user, "vertex_data", None))
    if refused is not None:
        refused.extend(bad)
    attach_vertex_data(surface, good)
    return surface


def attach_vertex_data(surface, data: dict) -> None:
    """Hang Sarma's per-vertex data (``{(x, y): {"angle", "c", "phi"}}``,
    from ``checked_vertex_data``) on an engine surface as the two mappings
    ``SarmaNonVertical.wedges_for`` reads, ``vertex_angles`` and
    ``vertex_strength`` (v0.1.465, D357), fields of ``SlipSurface``.
    Nothing is set without data, so a surface without any is the one it
    always was."""
    angles = {k: v["angle"] for k, v in (data or {}).items()
              if v.get("angle") is not None}
    strengths = {k: (v["c"], v["phi"]) for k, v in (data or {}).items()
                 if v.get("c") is not None}
    if angles:
        surface.vertex_angles = angles
    if strengths:
        surface.vertex_strength = strengths


#: An end this close to the External Boundary, as a fraction of the
#: surface's width, is ON it: what is left is the round-off of whoever
#: computed it. v0.1.259; moved here from ``ogr_api.ops.analysis`` in
#: v0.1.427 with :func:`snap_polyline_ends`.
ON_RING_REL = 1e-9


@dataclass(frozen=True)
class EndMove:
    """One end of a polyline moved onto the External Boundary."""

    #: 0 for the first vertex, -1 for the last.
    index: int
    old: tuple
    new: tuple
    distance: float
    #: Moved farther than the slicer's own tolerance
    #: (``slicer.ABOVE_GROUND_REL`` of the width): worth telling the user.
    #: A move below it is round-off and is made without a word.
    worth_saying: bool


def snap_polyline_ends(project, surface) -> list:
    """Put a polyline's two ends on the External Boundary, in place, and
    return what moved, as :class:`EndMove`.

    v0.1.258 (D244). The reference moves an end of a slip surface entered
    by hand that is off the External Boundary to the point of the boundary
    nearest to it. An end already on it, to round-off (``ON_RING_REL`` of
    the surface's width), is left exactly as given, so a surface already on
    the ground is evaluated bit for bit as before.

    v0.1.259 -- every end that is not on the boundary is put on it, where
    the slicer cannot refuse it: the slicer judges the VERTICAL offset
    against 1e-6 of the surface's width, and on a steep face the vertical is
    many times the perpendicular (about 7 on the 82 degree gabion face of
    verification problem 109), so an end could pass a perpendicular test
    and be refused by the slicer.

    v0.1.427 (D357) -- moved here, word for word, from the operations
    layer (``ogr_api.ops.analysis._snap_polyline_ends``), because a rule
    only one door applies is how two doors give two answers: the user's
    stored polylines are now analysed by the run as well, and the run
    cannot import the API. Each door says the move in its own words.

    Raises ValueError when the move would make x stop increasing: that
    would be another surface, so it is refused rather than performed.
    """
    import math as _m

    pl = getattr(surface, "polyline", None)
    ext = project.external_boundary()
    if pl is None or ext is None or len(pl.vertices) < 2:
        return []
    ring = list(ext.polyline.vertices)
    ring = ring + ring[:1]
    from .slicer import ABOVE_GROUND_REL
    width = abs(pl.vertices[-1].x - pl.vertices[0].x)
    on_ring = ON_RING_REL * width
    worth_saying = ABOVE_GROUND_REL * width

    def nearest(x, y):
        best = None
        for a, b in zip(ring[:-1], ring[1:]):
            dx, dy = b.x - a.x, b.y - a.y
            span = dx * dx + dy * dy
            t = 0.0 if span <= 0.0 else max(0.0, min(1.0, (
                (x - a.x) * dx + (y - a.y) * dy) / span))
            px, py = a.x + t * dx, a.y + t * dy
            d = _m.hypot(x - px, y - py)
            if best is None or d < best[0]:
                best = (d, px, py)
        return best

    moves = []
    verts = pl.vertices
    for k in (0, len(verts) - 1):
        v = verts[k]
        d, px, py = nearest(v.x, v.y)
        if d <= on_ring:
            continue
        verts[k] = Vertex(px, py)
        moves.append(EndMove(index=0 if k == 0 else -1, old=(v.x, v.y),
                             new=(px, py), distance=d,
                             worth_saying=d > worth_saying))
    xs = [v.x for v in verts]
    if any(b <= a for a, b in zip(xs, xs[1:])):
        raise ValueError(
            "Moving the ends of the polyline onto the External Boundary "
            "would make x stop increasing; give ends on the ground surface.")
    return moves
