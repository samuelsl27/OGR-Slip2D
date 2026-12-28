# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Slicer — divides the potential failure mass into vertical slices.

This is the geometric bridge between the slip surface and the LEM
solver. Each slice carries all the scalars the solver needs:

    - geometry:    x_centre, width, base_length, base_angle α
    - physics:     weight W, pore pressure u, base cohesion/φ
    - loads:       surface distributed pressure q, line loads, seismic

v0.1.63 — the weight of a slice is obtained by integrating its VERTICAL
COLUMN: the column is cut at every material boundary and at the water
table, and each band contributes ``γ_band · Δh · dx``. Until then the
whole slice was classified by its base midpoint and given a single γ over
its full height, so a slice spanning two layers weighed as if it were made
entirely of the material under its base, and one straddling the water
table got either γ or γsat for all of it.

The slice BOUNDARIES are still a uniform division of the failure width;
splitting them at the layer crossings is a separate change.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field, replace
from typing import Iterator, Optional, Sequence

from ogr_core.geometry import (
    Boundary, BoundaryType, Polyline, Vertex, distance_to_profile,
    envelope_y_at, ground_surface,
)
from ogr_core.geometry.anisotropic_surface import (anisotropy_angle_at,
                                                   bedding_angle_on_vertical,
                                                   surface_angles_at)
from ogr_core.hydraulic.excess_pore_pressure import (
    excess_at,
    is_enabled as excess_is_enabled,
)
from ogr_core.hydraulic.ponded_water import ponded_depth_at, ponded_water_level_at
from ogr_core.hydraulic.pore_pressure import pore_pressure_at, _interp_y_on_polyline
from ogr_core.hydraulic.water_surfaces import (
    water_surface_defined_at,
    water_table_y_at,
)
from ogr_core.materials import Material
from ogr_core.project import Project

from .ponded_top import segment_ponded_water, water_lines
from .surface import (CompositeSurface, SlipCircle, SlipSurface,
                      SurfaceProtocol, WeakLayerSurface)

# v0.1.344 (D337) -- the soil column and the pressure of the loads are the
# core's, word for word: the effective stress along a support and the excess
# pore pressure read the same decomposition, and imported the slicer for it.
# The switch SIGNED_SURFACE_PRESSURE lives only in ``ogr_core.loads.
# overburden`` now: set it there.
from ogr_core.loads.overburden import (  # noqa: F401
    _column_weight,
    _line_load_components,
    _material_key,
    _polyline_crossings_at_x,
    _summed,
    _surface_pressure_at,
    _surface_pressures_at,
    edge_of,
    edge_share,
)
# v0.1.459 (D427) -- the module itself too, to read its switch
# ``LOAD_SHARE_AT_EDGES`` at call time: a name imported here would be a copy
# that setting the switch could not reach (rule 7).
import ogr_core.loads.overburden as _overburden


@dataclass
class Slice:
    """One vertical slice of the failure mass."""

    index: int
    x_centre: float
    width: float
    # Base (on the slip surface)
    base_x_left: float
    base_x_right: float
    base_y_left: float
    base_y_right: float
    base_angle: float      # α, rad. Positive = rises to the right.
    base_length: float
    # Top (ground surface)
    top_y_left: float
    top_y_right: float
    # v0.1.96 — MEAN ground elevation over the slice, integrated exactly.
    # It differs from ``top_y_mid`` only when a profile VERTEX falls inside
    # the slice, and there the chord between the two corners cuts the corner
    # off. ``height`` reads this one so that the weight, the height and the
    # reported area all describe the same column: with a single material,
    # ``weight == gamma * height * width`` has to stay exactly true, and it
    # is a test. None falls back to the chord midpoint.
    top_y_mean: Optional[float] = None
    # v0.1.100 — moment arm of a VERTICAL load applied on this slice, about
    # the surface's moment axis, divided by R. The moment methods write the
    # driving term as ``Σ W·sin α``, which is that arm only while α is the
    # tangent AT the slice's own abscissa; since the base became the chord
    # (see ``slice_surface``) it no longer is, and on a circle the arm is
    # simply ``(x_centre − x_c)/R``, exactly.
    #
    # Getting this back exactly is not cosmetic. On an already-submerged
    # slope the added water weight and the added hydrostatic thrust must
    # cancel term for term, and the cancellation telescopes only when the
    # weight's arm is the true one: with ``sin α`` of the chord it held to
    # 2.4e-4 at 50 slices instead of to 1e-15, and two separate tests exist
    # in this project precisely to catch that.
    #
    # ``sin(base_angle)`` for anything that is not a circle, which is what
    # those methods used before and still their only arm there.
    weight_arm_ratio: float = 0.0
    # Derived scalars
    weight: float = 0.0          # kN/m (per unit out-of-plane width)
    # v0.1.219 (D206) -- the part of ``weight`` that is SOIL, set before the
    # vertical component of the distributed and line loads is added to it.
    # The seismic coefficients act on this and not on the loads
    # (``external_forces.seismic_vertical_load``). Part of ``weight``, never
    # added to it. None -- a slice built by hand -- means all soil, as every
    # slice was before v0.1.219.
    soil_weight: Optional[float] = None
    pore_pressure: float = 0.0   # kPa (at the midpoint of the base)
    # v0.1.28 — extra cohesion from matric suction beyond the air entry
    # value (extended Mohr-Coulomb). Zero unless the material declares a
    # non-zero phi_b AND the pore pressure is negative.
    suction_cohesion: float = 0.0
    raw_pore_pressure: float = 0.0   # u before the unsaturated policy
    # v0.1.624 (spec 012, RF-1) -- the part of ``pore_pressure`` that the
    # undrained loading made (kPa), or None where the model has none. Kept
    # for the slice data; no method reads it.
    excess_pore_pressure: Optional[float] = None
    surface_pressure: float = 0.0  # kPa (distributed load on the top)
    # v0.1.61 — external water forces on the slice, kept OUTSIDE ``weight``
    # on purpose. Water has no shear strength, so the pseudo-static seismic
    # coefficients must not act on it; folding this into ``weight`` (as the
    # distributed-load surcharge is folded) would make kh and kv multiply
    # the water too. (Since v0.1.219 the surcharge does not take them either:
    # the soil part of ``weight`` is kept in ``soil_weight``, D206.)
    #   water_weight         vertical resultant, downward positive [kN/m]
    #   water_force_h        horizontal resultant, +x positive     [kN/m]
    #   water_force_h_moment Σ F_h · y about y = 0                 [kN]
    # The moment is stored about a FIXED reference rather than as an
    # application height because several water forces with OPPOSITE signs
    # can act on the same slice (ponded water pushing into the slope, water
    # in a tension crack pushing out of it), and a force-weighted mean
    # height is undefined in that case. About any centre y_c the moment is
    # ``y_c · water_force_h − water_force_h_moment``.
    water_weight: float = 0.0
    water_force_h: float = 0.0
    water_force_h_moment: float = 0.0
    # v0.1.217 (D199) -- the part of ``water_force_h`` that is the ponded
    # water's pressure on the slice TOP, kept apart because the tension
    # crack's water and the horizontal component of line and distributed
    # loads share the same accumulator. Only the Ordinary Method reads it,
    # to take the pond's horizontal thrust out of its base normal (see
    # ``methods.ordinary.POND_THRUST_OUT_OF_NORMAL``). Included in
    # ``water_force_h``, never added to it.
    pond_force_h: float = 0.0
    # v0.1.564 (D537) -- the part of ``water_force_h`` that is the water in
    # a tension crack pushing on the wall of this slice (only the wall
    # slice has one), kept apart for the same reason: the Ordinary Method
    # keeps a force on a SIDE of its slice out of the base normal (see
    # ``methods.ordinary.CRACK_THRUST_OUT_OF_NORMAL``). Included in
    # ``water_force_h``, never added to it.
    crack_force_h: float = 0.0
    # v0.1.242 (D226a) -- the permanent-action factor this slice's SOIL
    # weight was multiplied by (``design_actions.apply_action_factors``):
    # γG where its base drives the sliding, γG,fav where it resists, γG
    # everywhere under the single source assumption; 1.0 without a design
    # standard. Already in ``weight`` and ``soil_weight``, never applied
    # again.
    weight_factor: float = 1.0
    # v0.1.243 (D226b) -- what each load put on this slice, as
    # ``(load_id, action, f_v, f_h, y)``: the downward force it added to
    # ``weight`` and the horizontal force (+x) it added to the external
    # channel at elevation ``y``. Kept so the design standard can factor a
    # load as a whole (``design_actions``); every force is already in
    # ``weight`` or ``water_force_h``, never applied again from here.
    load_parts: list = field(default_factory=list)
    material: Optional[Material] = None
    # v0.1.120 — geometry that only the SLICER can measure, kept here so
    # that every LEM method reads it through the one place that builds a
    # SliceContext. Both are None when nothing in the project asks for
    # them; a strength model that needs one must fall back rather than
    # invent a depth from the other.
    #
    #   layer_top_y     top of the material band the BASE sits in. Not the
    #                   ground surface: under an embankment on three
    #                   stacked clays each slice sees the top of its own.
    #   slope_distance  true distance from the base centre to the nearest
    #                   point of the ground profile. Under a slope face
    #                   that is the perpendicular, not the vertical drop.
    layer_top_y: Optional[float] = None
    slope_distance: Optional[float] = None
    # v0.1.126 — LOCAL bedding orientation at this base [deg from
    # horizontal], or None when the material names no anisotropic
    # surface. None and 0.0 are different answers and stay different:
    # 0.0 is a horizontal bedding, None is nobody having said.
    bedding_angle_deg: Optional[float] = None
    # v0.1.121 — the id of the weak-layer boundary this base runs along, or
    # None. It is what makes the substitution auditable: the strength of a
    # slice on a joint comes from the joint's material and not from the
    # region its midpoint falls in, and without this the two are
    # indistinguishable in the output.
    weak_layer_id: Optional[str] = None
    # v0.1.247 (D230) -- the material whose WATER parameters this base read,
    # when it is not ``material``: the material a Generalized Anisotropic
    # range links, with the parent's «water parameters» switch off
    # (``water_material``). None means ``material``, as it was for every
    # slice before. Read through ``water_material_of``.
    water_material: Optional[Material] = None
    # v0.1.249 (D231b) -- ``{surface id: orientation}`` of the anisotropic
    # surfaces the joints of a Generalized Anisotropic "Angle or Surface"
    # material read at this base, or None when the material has none.
    surface_angles: Optional[dict] = None

    # ------------------------------------------------------------------
    @property
    def base_y_mid(self) -> float:
        return 0.5 * (self.base_y_left + self.base_y_right)

    @property
    def top_y_mid(self) -> float:
        return 0.5 * (self.top_y_left + self.top_y_right)

    @property
    def height(self) -> float:
        top = self.top_y_mid if self.top_y_mean is None else self.top_y_mean
        return top - self.base_y_mid

    @property
    def base_normal_force(self) -> float:
        """Simple static normal on the base (ignoring interslice forces)."""
        return self.weight * math.cos(self.base_angle)

    def water_moment_about(self, y_c: float) -> float:
        """Moment of the horizontal water forces about elevation ``y_c``.

        Positive when the force tends to rotate the mass about a centre at
        that elevation in the +x sense.
        """
        return y_c * self.water_force_h - self.water_force_h_moment

    def add_water_force(self, f_h: float, y: float, f_v: float = 0.0) -> None:
        """Accumulate an external water force applied at elevation ``y``."""
        self.water_force_h += f_h
        self.water_force_h_moment += f_h * y
        self.water_weight += f_v

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "x_centre": self.x_centre,
            "width": self.width,
            "base_x_left": self.base_x_left,
            "base_x_right": self.base_x_right,
            "base_y_left": self.base_y_left,
            "base_y_right": self.base_y_right,
            "base_angle_deg": math.degrees(self.base_angle),
            "base_length": self.base_length,
            "top_y_mean": self.top_y_mean,
            "height": self.height,
            "weight": self.weight,
            "weight_factor": self.weight_factor,
            "pore_pressure": self.pore_pressure,
            "suction_cohesion": self.suction_cohesion,
            "raw_pore_pressure": self.raw_pore_pressure,
            "excess_pore_pressure": self.excess_pore_pressure,
            "surface_pressure": self.surface_pressure,
            "water_weight": self.water_weight,
            "water_force_h": self.water_force_h,
            "material_id": self.material.id if self.material else None,
            "weak_layer_id": self.weak_layer_id,
            "water_material_id": (self.water_material.id
                                  if self.water_material else None),
        }


# ----------------------------------------------------------------------
@dataclass
class Slices:
    """Ordered collection of slices belonging to one slip surface."""

    slices: list[Slice] = field(default_factory=list)
    # v0.1.7 — hydrostatic force from water in the Tension Crack zone,
    # ½·γw·h_w², a magnitude in kN/m. v0.1.460 (D428): this comment said
    # it was applied on "the uppermost slice" and computed "when the slip
    # surface intersects a Tension Crack boundary"; since v0.1.109 it is
    # computed only for a crack wall the truncation actually left
    # (``tension_crack_wall``) and only with water in it, and applied, as a
    # horizontal force pushing out of the slope, on the slice whose face
    # that wall is (``_apply_tension_crack``).
    tension_crack_force: float = 0.0   # kN/m, horizontal
    # v0.1.460 (D428) -- the ELEVATION (m) of the line of action of that
    # thrust, ``crack_bottom_y + h_w / 3``: the centroid of the triangular
    # pressure diagram of the water in the crack (Terzaghi 1943), and the
    # same ``y`` that ``_apply_tension_crack`` hands to ``add_water_force``.
    # This comment said "vertical distance from the crack base to the
    # centroid of the water column", wrong twice: it is an elevation, not
    # a distance from the crack base, and the centroid of the column is at
    # h/2, not h/3. No method reads the field: the methods that take
    # moments read the moment ``add_water_force`` leaves on the wall slice,
    # and the force-equilibrium ones only its force. Without water it stays
    # 0.0, an elevation like any other, harmless because the thrust is 0.
    tension_crack_arm: float = 0.0
    # v0.1.224 (D223) -- the wall a tension crack left at the crest end of
    # this mass, ``(x, y_bottom, y_top)`` from the crack boundary up to the
    # ground, wet or dry; None without one. The failure surface of a
    # cracked mass reaches the ground at ``y_top``, which is where
    # Corps of Engineers #1 draws its line from
    # (``methods.modified_swedish.CHORD_TO_CRACK_TOP``).
    tension_crack_wall: Optional[tuple] = None
    #: v0.1.464 (D357) -- not a field: what ``slice_store`` keeps of a
    #: container besides its slices; None here, Sarma's ``Wedges`` answer
    #: their own fields.
    wedge_fields = None
    # v0.1.242 (D226a) -- the sense of sliding (+1 or -1) the slice weights
    # were factored by, read off the unfactored slices; None when no
    # permanent-action factor was applied.
    design_sense: Optional[float] = None
    # v0.1.243 (D226b) -- ``{load_id: (action, drives, factor, name)}``: how
    # each load on this surface was classed and factored by the design
    # standard; None when no load was.
    load_factors: Optional[dict] = None

    def __len__(self) -> int:
        return len(self.slices)

    def __iter__(self) -> Iterator[Slice]:
        return iter(self.slices)

    def __getitem__(self, i: int) -> Slice:
        return self.slices[i]

    def total_weight(self) -> float:
        return sum(s.weight for s in self.slices)

    def to_list(self) -> list[dict]:
        return [s.to_dict() for s in self.slices]


# ----------------------------------------------------------------------
def _point_in_polygon(x: float, y: float, polygon: Polyline) -> bool:
    """Ray-casting point-in-polygon test. Polygon must be closed."""
    verts = polygon.vertices
    n = len(verts)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = verts[i].x, verts[i].y
        xj, yj = verts[j].x, verts[j].y
        if ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-20) + xi
        ):
            inside = not inside
        j = i
    return inside


def _ground_surface_from_external(external: Boundary) -> Polyline:
    """Upper envelope (ground surface) of the external boundary.

    v0.1.84 — delegates to :func:`ogr_core.geometry.ground_surface`, which
    walks the polygon EDGES. This function used to bucket the boundary
    VERTICES by x and keep the highest y of each bucket, which silently
    published any bottom-edge vertex whose x no top vertex shared as if it
    were ground. On the Ej_2 reference model the vertex ``(0, 0)`` on the
    bottom edge turned the flat terrain at y = 30 into a 30 m ravine, and
    the critical circle came out at FoS = 0.79 against a reference of
    1.156 — daylighting on the floor of the model instead of on the slope.
    """
    return ground_surface(external)


#: v0.1.545 (D469) -- the ponded water on a slice whose top holds a vertex
#: of the ground (a step, a corner) is integrated along that ground, stretch
#: by stretch, and not read off the chord of the top. The chord of such a
#: top passes below the ground on one side, and the slice read water over
#: it that stands over nothing: on the block of D469 (a step from 10 to 20,
#: the water at 5 in front and 17 behind, no free water anywhere), 196.2
#: kN/m and 10.15 of water weight with 97 slices, 0 with 30; Spencer +12.7 %
#: and Janbu simplified +16.4 %, unsafe. On the published circle of bank
#: problem 059 its slice 28 holds the corner (−10, 0) where the water table
#: lies on the ground, and carried 0.888 lbf/ft and 5.70 of water that is
#: not there. A slice with no vertex of the ground inside its top is loaded
#: as before, bit for bit. A module switch, read at call time, for the A/B.
PONDED_WATER_ON_REAL_GROUND = True


def _apply_ponded_water(project: Project, s: "Slice", ground_pts=None,
                        ground_xs=None, tol: float = 0.0) -> None:
    """Apply the ponded-water load to one slice, in place.

    v0.1.545 (D469) -- ``ground_pts`` are the vertices of the ground as
    (x, y), left to right, and ``ground_xs`` their abscissas; with them, and
    ``PONDED_WATER_ON_REAL_GROUND``, a slice whose top holds one of them
    farther than ``tol`` from its sides takes its water from
    :func:`_ponded_water_on_ground`. Without them, or with no such vertex,
    the chord, as below.

    Still water resting on the ground exerts a pressure NORMAL to the
    ground surface of magnitude ``p = γ_w · d``, with ``d`` the depth below
    the free water surface (hydrostatics). For a slice of width ``dx``
    whose top has slope ``m = dy/dx``, the top face is ``dl = dx·√(1+m²)``
    long and its inward unit normal is ``(m, −1)/√(1+m²)``, so the
    resultant is

        F = p · dl · (m, −1)/√(1+m²) = γ_w · d · dx · (m, −1)

    i.e. a downward component ``γ_w · d · dx`` — exactly the weight of the
    water column standing on the slice — and a horizontal component
    ``γ_w · d · dx · m``. The "weight of the water on the slope" and the
    "horizontal hydrostatic force on the slope" are therefore the two
    components of ONE normal pressure, not two separate actions. Summing
    the horizontal components over the whole submerged face recovers the
    classical ½·γ_w·h² thrust on its vertical projection.

    The resultant is applied at the midpoint of the slice top, which shares
    its x with the slice centre; the vertical component therefore has the
    same moment arm as the slice weight.
    """
    if PONDED_WATER_ON_REAL_GROUND and ground_xs:
        lo = bisect_right(ground_xs, s.base_x_left + tol)
        hi = bisect_left(ground_xs, s.base_x_right - tol)
        if lo < hi:
            _ponded_water_on_ground(project, s, ground_pts[lo:hi], tol)
            return
    top = s.top_y_mid
    depth = ponded_depth_at(project, s.x_centre, top)
    if depth <= 0.0:
        return
    gamma_w = project.settings.groundwater.pore_fluid_unit_weight
    dx = s.width
    if dx <= 0.0:
        return
    slope = (s.top_y_right - s.top_y_left) / dx
    column = gamma_w * depth * dx        # kN/m, the water column weight
    s.add_water_force(f_h=column * slope, y=top, f_v=column)
    # v0.1.217 (D199) -- and remembered as the pond's, see ``pond_force_h``.
    s.pond_force_h += column * slope


def _ponded_water_on_ground(project: Project, s: "Slice", inner,
                            tol: float) -> None:
    """The ponded water on a slice whose top holds the ground vertices
    ``inner`` (v0.1.545, D469): the same normal pressure ``γw·d`` as
    :func:`_apply_ponded_water`, but integrated along the real ground from
    the slice's left side to its right one, stretch by stretch, by the
    integration Sarma's wedges use (``ogr_slip2d.ponded_top``; Duncan,
    Wright and Brandon 2014, §3.4.4–3.4.5). Each stretch adds its own
    horizontal component at the elevation of its own centroid of pressure.

    A VERTICAL stretch (a face of the ground) adds nothing here, on purpose:
    the water against a face is ``INTERIOR_FACE_PONDED_WATER``'s (D468),
    which cuts the slices at a face with water in front of it and puts the
    closed-form thrust on the slice of its high side. So a face inside a
    slice has no water in front of it, or that switch is off; either way
    this function does not stand in for it.

    The vertical component keeps acting at the slice centre, as with the
    chord: a slice has no arm of its own for ``water_weight``. Over a top
    that bends the centroid of the water column moves off the centre; that
    is a second-order approximation, declared and not corrected.
    """
    xl, xr = s.base_x_left, s.base_x_right
    path = [(xl, s.top_y_left)] + list(inner) + [(xr, s.top_y_right)]
    lines, xs = water_lines(project)
    if not lines and all(ponded_water_level_at(project, x) is None
                         for x in (xl, s.x_centre, xr)):
        return          # no water to stand on this top: no work to do
    gamma_w = project.settings.groundwater.pore_fluid_unit_weight
    for p, q in zip(path[:-1], path[1:]):
        if abs(q[0] - p[0]) <= tol:
            continue                      # a face: D468's (see above)
        act = segment_ponded_water(project, p, q, gamma_w, lines, xs)
        if act is None:
            continue
        f_h, f_v, y_c = act
        s.add_water_force(f_h=f_h, y=y_c, f_v=f_v)
        s.pond_force_h += f_h


def _anisotropic_surfaces(project: Project) -> dict:
    """``{material id: polyline}`` for the materials that name one.

    v0.1.231 (D228) -- the body moved, bit for bit, to
    ``ogr_core.geometry.anisotropic_surface.material_surfaces``, so that
    the supports read the surfaces the slice bases read.
    """
    from ogr_core.geometry.anisotropic_surface import material_surfaces
    return material_surfaces(project)


#: Why :func:`slice_surface` refused a surface, when the reason is that its
#: base left the soil. It travels in the caller's ``reasons`` list because
#: the function already returns None for several unrelated causes — more
#: cuts than slices, a degenerate width, a failed tension-crack truncation
#: — and the search writes a note blaming the SLICE COUNT for all of them.
#: A surface that walked out of the model told to use more slices would be
#: an aviso pointing at the wrong culprit, which is worse than none.
REFUSED_OUTSIDE_MODEL = "outside_model"

#: v0.1.298 (D298) — refused because a slice base fell in a region whose
#: material no longer exists (a file saved before D287 can carry one). The
#: soil is there, but nobody knows what it is; it used to be counted as
#: ``REFUSED_OUTSIDE_MODEL`` and the note sent the user to check the
#: External Boundary.
REFUSED_ORPHAN_MATERIAL = "orphan_material"

#: Not a refusal: a slice whose base sat ON the edge of the model and was
#: resolved as being inside it. It travels in the same ``reasons`` list
#: because the caller has to be able to say so — a tolerance that decides
#: for the user in silence is the same fault ``_material_at`` was fixed for
#: in v0.1.143, one level up.
TOUCHED_MODEL_EDGE = "base_on_model_edge"

#: v0.1.258 (D244) — why a POLYLINE was refused at one of its two ends: its
#: first or last vertex is BELOW the ground at its own x, by more than the
#: slicer's tolerance. The end slice would then have a vertical outer face,
#: from that vertex up to the ground, that carries neither strength nor
#: thrust — a tension crack nobody drew — and the factor came out lower
#: with no word (the critical of verification problem 15 sunk 5 m and 1 m:
#: Janbu 0.4294 to 0.3929). The reference calls such a surface −101,
#: «Only one (or none) slip surface / slope intersections»: an end inside
#: the soil leaves the surface one crossing with the slope.
REFUSED_END_BELOW_GROUND = "end_below_ground"

#: v0.1.258 (D244) — and the end ABOVE the ground, which was already
#: refused (v0.1.100) but with no reason, so the search counted it among
#: the surfaces "that could not be sliced" and told the user to use more
#: slices: the wrong remedy.
REFUSED_END_ABOVE_GROUND = "end_above_ground"

#: v0.1.259 (D256) — and a base that rises above the ground BETWEEN the
#: two ends: a slice corner inside the surface, not one of its ends, above
#: the ground by more than ``ABOVE_GROUND_REL``. Part of the mass would be
#: in the air there, so the surface is refused, as it always was; what was
#: missing is the reason. Without it the search counted the surface among
#: those "that could not be sliced" and its note asked for more slices,
#: which cannot put a base back under the ground. Measured on verification
#: problem 109 before its joints were corrected (D243): 4000 of the 5088
#: surfaces its Block Search formed were refused here, every one on the
#: exposed bench of a joint that the model's rounding left 3.5e-5 to
#: 1.07e-3 m above the ground, and none of 40 of them could be sliced with
#: 500 slices.
REFUSED_BASE_ABOVE_GROUND = "base_above_ground"

#: v0.1.259 (D256) — how far above the ground a slice-base corner may sit
#: before the surface is refused, as a fraction of the surface's horizontal
#: extent. Named, unchanged: it was the inline ``1e-6 * (x_r - x_l)`` of
#: v0.1.100 (root-finding round-off, "a few 1e-6" by the v0.1.18 note), and
#: the API puts a polyline's ends on the ground with the same figure, so
#: that the two doors cannot disagree about what "on the ground" means.
ABOVE_GROUND_REL = 1e-6

#: v0.1.258 (D244) — a polyline's two ends must be ON the ground. Off, a
#: buried end is sliced as before (and the Auto Refine non-circular keeps
#: the arc's height at its ends, below). A module switch so the bank can
#: attribute what the rule moves.
END_ON_GROUND = True

#: v0.1.258 (D244) — how far below the ground an end may sit before the
#: polyline is refused, as a fraction of the surface's horizontal extent.
#: Looser than the 1e-6 that judges a base ABOVE the ground, and the census
#: of the verification bank is why (owner's decision of 2026-10-04): the
#: archived polylines carry four decimals, which leaves their ends up to
#: 2e-6 of the width under a sloping ground (verification problem 15:
#: 6.7e-5 m on 41 m), while the real burials it found go from 3.3e-3 of the
#: width (0.05 m, a derived surface of problem 25) to 0.13 (0.99 m, the
#: Block Search of problem 109 before v0.1.257). An end buried by 1e-4 of
#: the width leaves an unresisted face of that height, a ten-thousandth of
#: the mass it bounds.
END_BELOW_GROUND_REL = 1e-4


def _end_is_a_crack(surface, x: float, tol: float) -> bool:
    """True if a tension crack of ``surface`` stands at its end ``x``.

    Such an end is below the ground ON PURPOSE: the modelled crack and the
    reverse-curvature crack both end the surface at the crack line, and
    both are recorded in ``tension_cracks`` (the Auto Refine non-circular
    copies the circle's onto its polyline).
    """
    for crack in getattr(surface, "tension_cracks", None) or ():
        try:
            if abs(float(crack[0]) - x) <= tol:
                return True
        except (TypeError, ValueError, IndexError):
            continue
    wall = getattr(surface, "tension_crack_wall", None)
    if wall:
        try:
            return abs(float(wall[0]) - x) <= tol
        except (TypeError, ValueError, IndexError):
            return False
    return False


def _end_on_crack_line(project, x: float, y: float, tol: float) -> bool:
    """True if ``(x, y)`` lies on the model's Tension Crack line.

    v0.1.258 (D244). The crack is deduced from the MODEL (the rule of D90),
    not only from what the surface carries: a polyline rebuilt from an
    archive has no ``tension_cracks``, and one archived with four decimals
    arrives a rounding width off the line, outside the fine tolerance with
    which D189 gives back its wall (that loss of the thrust is D192). Its
    end is still the crack's, below the ground on purpose. Measured on the
    archived critical of verification problem 39 (clay): its crest end is
    4.4e-5 under the crack line and 2.06 m under the ground.
    """
    tc = tension_crack_boundary(project)
    if tc is None or len(tc.polyline.vertices) < 2:
        return False
    yc = envelope_y_at(tc.polyline, x)
    return yc is not None and abs(y - yc) <= tol


def _ground_low_at(ground, x: float) -> Optional[float]:
    """The LOWER of the ground's heights at ``x``: at a vertical step the
    profile has two, and a point anywhere on the face is on the ground."""
    heights = [h for h in (envelope_y_at(ground, x),
                           envelope_y_at(ground, x, side=-1),
                           envelope_y_at(ground, x, side=1))
               if h is not None]
    return min(heights) if heights else None


#: v0.1.462 (D447) -- the material a slice base takes where it RUNS ALONG a
#: contact between two materials (its two ends and its middle on one
#: material boundary, :func:`_runs_along_contact`):
#:
#: * ``"weaker"``: the one with the lower shear strength at the base's static
#:   Fellenius effective stress, each with its own water
#:   (:func:`_weaker_on_contact`);
#: * ``"above"``: the one above, D48r's lift alone, as every version before
#:   v0.1.462 did.
#:
#: Why the weaker: the three published cases of the verification bank whose
#: surface runs on a contact ask for it, and no one-sided rule meets them
#: all. Duncan, Wright and Brandon (2014, §7.7.6, Fig. 7.29: James Bay)
#: give the flat run on the till the lacustrine clay above; the spoil heap
#: on a sheared floor of Coulthard (1979) and Hoek (1987) needs the floor
#: below (1.199 with Bishop against the published 1.198, 3.768 with the
#: spoil above); a spoil heap on rock of the same manual needs the spoil
#: above. Measured on the whole bank (230 models, 812 surfaces; D447): only
#: the eight published surfaces of that spoil heap move.
#:
#: A module switch so the bank can attribute what the rule moves, read at
#: call time; ``slice_surface(base_on_contact=...)`` overrides it per call,
#: which rapid drawdown does (see there).
BASE_ON_CONTACT = "weaker"
BASE_ON_CONTACT_RULES = ("weaker", "above")

#: v0.1.462 (D447) -- how far below a base the material on the other side of
#: a contact is read, in units of ``_model_grid_tol`` (1e-6 of the model's
#: diagonal): 1e-4 of the diagonal, relative so that a model drawn in
#: millimetres and one drawn in metres decide alike (the review measured an
#: absolute 0.01 changing the material of a base 8 mm off a contact in a
#: 1/50 copy and not in the original). It has to be deeper than the
#: detection, one grid cell (:func:`_runs_along_contact`), or a base on the
#: contact within the model's resolution would not see the other side; and
#: a layer thinner than it is not seen, the one under it is.
_BELOW_IN_GRID = 100.0

#: v0.1.574 (D549) -- how far above a base its material is asked first (the
#: lift of D48r, below), in the same units and of the same size as the probe
#: below: 1e-4 of the model's diagonal. It was an absolute 0.01 from v0.1.59,
#: so a model and its copy in other units read different materials: problem
#: 68 of the bank, whose bases 2 and 3 pass up to 1.36 cm under a contact of
#: a 35 m model, read the soil below in feet (0.01 ft does not reach the
#: contact) and the one above in metres, and Bishop on the same surface gave
#: 1.065 and 1.048 (-1.6 %).
#:
#: Why this size and not the model's resolution (one cell, the band in which
#: a base RUNS along a contact): measured on the whole bank (D549, 250
#: models, 872 surfaces, ``_auditoria/P11c/censo_d549``), 100 cells moves
#: only the two surfaces of problem 68, and 1 or 10 cells also move the
#: block search of the spoil heap on rock (+25 to +65 %) and the deep
#: surface of the undrained slope tangent to its firm stratum (+16 %). Both
#: are surfaces placed ON a contact by a person or by the search, a few
#: millimetres under it in a model of 100 to 300 m: within 1e-4 of the
#: diagonal a base is still taken as on the contact's upper side, as a
#: drawing is, and the probe below sees the other side at the same distance.
_LIFT_IN_GRID = 100.0


def _lift_and_below(project: Project, xc: float, base_y_mid: float,
                    below_by: float, lift: float):
    """(the material at the lift, the material ``below_by`` under the base),
    in ONE lookup of the regions: ``materials_at`` validates the regions'
    cache once for both points (v0.1.63), and asking twice through
    ``_material_at`` made slicing a layered model 10 to 29 % slower
    (measured on problems 3, 15 and 24 of the bank, v0.1.462). The same
    answers, through the same ``_material_in``."""
    above, below = project.materials_at(
        [(xc, base_y_mid + lift), (xc, base_y_mid - below_by)])
    return above, below


def _point_to_segment(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0.0 else max(0.0, min(1.0, ((px - ax) * dx
                                               + (py - ay) * dy) / L2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _runs_along_contact(project: Project, xl: float, yl: float, xr: float,
                        yr: float, tol: float) -> bool:
    """v0.1.462 (D447) -- does the base from (xl, yl) to (xr, yr) RUN ALONG a
    material boundary: its two ends and its middle within ``tol`` (the
    model's own resolution) of one MATERIAL boundary? A base that only
    passes near a contact, as the bottom of a circle tangent to it does, is
    cut in one material and keeps it (the review of v0.1.462 found two such
    bases of problem 28 reading the layer below, 0 to 14 mm off it).

    The middle decides a base that spans a dip of the contact (ends on it,
    middle off). The ends add nothing under this slicer, which cuts a base
    wherever the surface meets a contact (a crossing, a touch, and both
    ends of a run along it: measured, v0.1.462), so no base has its middle
    on a contact and an end off it. They stay because the definition
    should not lean on that cutting, which a wedge constructor may be asked
    not to do."""
    xm, ym = 0.5 * (xl + xr), 0.5 * (yl + yr)
    for b in project.boundaries:
        if b.btype != BoundaryType.MATERIAL:
            continue
        v = b.polyline.vertices
        segs = list(zip(v, v[1:]))
        if b.polyline.closed and len(v) > 2:
            segs.append((v[-1], v[0]))
        if all(min(_point_to_segment(px, py, a.x, a.y, c.x, c.y)
                   for a, c in segs) <= tol
               for px, py in ((xl, yl), (xm, ym), (xr, yr))):
            return True
    return False


def _base_material(project: Project, xc: float, base_y_mid: float,
                   grid_tol: float,
                   reasons: Optional[list] = None,
                   contact: Optional[list] = None) -> Optional[Material]:
    """The material the base of a slice cuts, or None if there is no soil.

    Three questions, asked in order, and each answers something the one
    before it cannot:

    1. **``base_y_mid + lift``** — the lift (``_LIFT_IN_GRID`` grid cells,
       1e-4 of the model's diagonal; an absolute 0.01 from v0.1.59 to
       v0.1.573, D549). It moves the query off the base and into the
       sliding mass so that a base running along a material contact takes
       the material ABOVE it rather than landing on a region edge, where
       point-in-polygon is ambiguous.
    2. **``base_y_mid``** — v0.1.143, D48r. The lift OVERSHOOTS wherever
       the base runs within the lift of the ground, which is the end slices of
       every surface that enters or exits near the tangent, and then asks
       about a point in the air. Measured on the first four problems of the
       verification bank: 11 972 such queries, and on problem 3 alone 301
       of them were answered with the wrong material. Asking again AT the
       base is exact, and the lift keeps priority, so nothing that already
       worked changed.
    3. **``base_y_mid - grid_tol``** — v0.1.151, D64, and the one this
       docstring exists for. Where the base sits ON the edge of the model
       both queries above answer None, and the reason is not that the base
       left the soil: it is that the regions being asked are snap-rounded
       (see ``_model_grid_tol``), so within a grid cell of a corner the
       polygon has already moved away from the point.

    **DOWN, and only down.** That is what keeps this from reopening D48:
    a base below the floor of the model is still below the floor when
    probed further down, so no escaping surface can be rescued at any
    tolerance — verified at a hundred times this one, and on a model whose
    diagonal made this probe deeper than the absolute 0.01 lift of then.

    The honest caveat, because it is a departure from what (1) exists to
    enforce: where the edge it touches is a material contact, this answers
    with the layer BELOW rather than above. It is accepted because a base
    that reaches question 3 sits inside one snap cell of the model's own
    geometry, so the slice it rescues is narrower than the resolution of
    the regions it is asking about and weighs, measurably, zero. Said here
    rather than left to be rediscovered.

    v0.1.462 (D447) -- ``contact``, a list, receives the material just below
    the base (``_BELOW_IN_GRID`` grid cells), when the lift answered and
    that is soil and another material: the base MAY run along their contact,
    which the caller then checks (:func:`_runs_along_contact`) before
    deciding by ``BASE_ON_CONTACT``. What this function returns does not
    change, and without ``contact`` (the ``"above"`` rule) or with a model
    of one material nothing more is asked than before v0.1.462.

    v0.1.578 (D552) -- **the lift can rescue a base under the floor, and no
    analysis lets one reach it.** Called on its own, (1) answers soil for a
    base up to ``_LIFT_IN_GRID`` cells BELOW the floor of the model, since
    the soil is overhead, and ``slice_surface`` accepts such a surface. D48
    and D64 ask the opposite. It is left so, as the owner's decision,
    because every way a surface reaches the slicer from an analysis is
    fenced first by the containment rule of the -103, which is far finer
    than the lift: ``polyline_leaves_soil`` at 1e-9 of the model's span
    (``GridSearch.evaluate_surface``, the non-circular searches and the
    optimiser) and ``leaves_soil_region`` at 1e-6 of the circle's span
    (``_candidate_surfaces``), against a lift of 1e-4 of the diagonal.
    Measured on the verification bank (its D552, ``censo_d552``): of 872
    critical, optimised and published surfaces of 250 models, none has a
    base the lift rescues from under the External Boundary, and a circle or
    a polyline half a lift under the floor is refused before slicing. A
    caller that slices by hand gets the lift as it is.
    """
    lift = _LIFT_IN_GRID * grid_tol
    if contact is not None and len(project.materials) > 1:
        mat, below = _lift_and_below(project, xc, base_y_mid,
                                     _BELOW_IN_GRID * grid_tol, lift)
        # Identity is enough: ``materials_at`` answers with the objects of
        # ``project.materials`` (``material_by_id``).
        if mat is not None and below is not None and below is not mat:
            contact.append(below)
    else:
        mat = _material_at(project, Vertex(xc, base_y_mid + lift))
    if mat is None:
        mat = _material_at(project, Vertex(xc, base_y_mid))
    if mat is None:
        mat = _material_at(project, Vertex(xc, base_y_mid - grid_tol))
        if mat is not None and reasons is not None:
            reasons.append(TOUCHED_MODEL_EDGE)
    return mat


def _model_grid_tol(project: Project) -> float:
    """The length below which this model's own geometry is not resolved.

    A hundred times the grid ``_build_regions_shapely`` snap-rounds the
    planar subdivision onto before polygonising — ``diag * 1e-8``, see
    ``ogr_core.geometry.regions`` — so it is relative to the model, never
    absolute, and it is derived rather than chosen.

    v0.1.151, defect D64. The two comparisons that use it were absolute and
    disagreed with the geometry they were judging. Measured on the model of
    USACE (2003) example F-5 (diag 535.24, grid 5.35e-06): the corner the
    user drew at (0, 100) is stored at (0, 99.99999733577782) in BOTH
    regions that meet there — half a grid cell away, which is what
    snap-rounding does. A point closer to a region edge than that is not
    being tested against the polygon anyone drew.

    Two decades of margin over that grid, and the measurement matches the
    prediction with nothing fitted: at a tenth of a cell the surface stays
    refused, at one cell it is resolved, and at one and a hundred cells the
    factor agrees to six figures.

    ``bounding_box`` is cached, and inside ``regions_frozen()`` — where
    every analysis runs — it is returned without revalidating its
    signature, so this is one attribute read per surface, not per slice.
    """
    x0, y0, x1, y1 = project.bounding_box()
    return 1e-6 * math.hypot(x1 - x0, y1 - y0)


def _material_at(project: Project, point: Vertex) -> Optional[Material]:
    """The material occupying ``point``, or None where there is no soil.

    v0.1.6: uses :meth:`Project.material_at`, which resolves regions from
    the planar subdivision of ``External ∪ MaterialBoundaries`` and
    applies the user's click history (last winning assignment).

    v0.1.143 — **None is an answer, and it used to be overwritten.** Until
    this version a point outside every region came back as the FIRST
    material of the project, silently. Two different questions were being
    given the same answer:

    * *"what fills this point inside the model that no region covers?"* —
      which :meth:`Project._material_in` already answers with the first
      material, deliberately, and which stays exactly as it was; and
    * *"what fills this point outside the model?"* — where the honest
      answer is that there is no soil there at all.

    Conflating them is the second half of anomaly D48. Its first half was
    fixed in v0.1.126 with a geometric guard, after an optimised surface
    walked to y = -4.83 under a model floored at y = 0 and was rewarded
    for it: outside the regions it was handed the project's first material,
    which on that model was the WEAKEST of the two, so the walk returned
    1.0902 where the same surface clipped back inside returns 1.2676 —
    sixteen per cent, on the unsafe side.

    The rule this follows is the one :func:`~ogr_core.hydraulic.
    water_surfaces.water_surface_defined_at` established in v0.1.96 for
    the same shape of defect: a default that cannot be told apart from a
    measurement is invented data, so the caller has to be able to see the
    difference and decide. Here the caller is the slicer, and what it
    decides is to refuse the surface whole.
    """
    return project.material_at(point.x, point.y)


# ----------------------------------------------------------------------
def _weak_layer_at(spans, x: float):
    """``(material, boundary_id)`` of the weak layer covering ``x``, or None.

    ``spans`` comes from :meth:`~ogr_slip2d.surface.WeakLayerSurface.spans`
    and is already sorted and non-overlapping, so a linear scan over a handful
    of stretches is the whole cost. The test is closed at both ends because
    the ends of every stretch are MANDATORY slice cuts: what falls on one is a
    slice boundary, never a slice centre, so the ambiguity cannot decide
    anything.
    """
    for a, b, mat, bid in spans:
        if a <= x <= b:
            return mat, bid
    return None


def _surface_crossings(
    surface: SurfaceProtocol,
    polyline: Polyline,
    x_l: float,
    x_r: float,
) -> list[float]:
    """Abscissas where the slip surface crosses ``polyline``.

    Both the slip surface and a boundary segment are single-valued in x,
    so the crossing is a sign change of ``g(x) = base_y(x) − line_y(x)``.
    Each boundary SEGMENT is scanned in a few sub-intervals rather than
    the whole range in many: a circular arc can cut one straight segment
    twice, and the sub-intervals separate the two roots, but a boundary
    has few segments so the total number of evaluations stays small.

    Sampling the whole range densely would have been simpler and much
    more expensive — this runs for every trial surface of a search.

    v0.1.111 — a surface that RUNS ALONG a boundary is not crossing it, and
    the two look identical to a sign test because both give ``g = 0``. The
    distinction is whether the zero is isolated: a crossing touches the
    line at a point, a coincident stretch gives zeros at consecutive
    samples. Composite Surfaces makes this reachable in an ordinary model —
    the slip surface then follows the floor of the External Boundary
    exactly, and a material boundary drawn along that same floor is what the
    reference tutorial for the option produces before asking the user to
    delete it. Without the distinction one such stretch emits about eight
    spurious cuts per segment, and the surface is refused whole for having
    more mandatory cuts than slices, saying nothing about why.
    """
    pts = polyline.vertices
    if len(pts) < 2:
        return []
    out: list[float] = []
    sub = 8  # sub-intervals per boundary segment

    def g(x: float, p1, p2) -> Optional[float]:
        by = surface.base_y_at(x)
        if by is None:
            return None
        t = (x - p1.x) / (p2.x - p1.x)
        return by - (p1.y + t * (p2.y - p1.y))

    for p1, p2 in zip(pts[:-1], pts[1:]):
        if abs(p2.x - p1.x) < 1e-12:
            continue  # vertical segment: no single-valued crossing
        lo = max(x_l, min(p1.x, p2.x))
        hi = min(x_r, max(p1.x, p2.x))
        if hi - lo <= 0.0:
            continue
        step = (hi - lo) / sub
        vals = [(lo + step * k, g(lo + step * k, p1, p2))
                for k in range(sub + 1)]
        for k in range(1, len(vals)):
            (xa, ga), (xb, gb) = vals[k - 1], vals[k]
            if ga is None or gb is None:
                continue
            if ga * gb < 0.0:
                a, b = xa, xb
                for _ in range(50):
                    m = 0.5 * (a + b)
                    gm = g(m, p1, p2)
                    if gm is None:
                        break
                    if ga * gm <= 0.0:
                        b = m
                    else:
                        a, ga = m, gm
                out.append(0.5 * (a + b))
        for k, (x, gx) in enumerate(vals):
            if gx != 0.0:
                continue
            neighbours = [vals[j][1] for j in (k - 1, k + 1)
                          if 0 <= j < len(vals)]
            if any(v == 0.0 for v in neighbours):
                continue          # a coincident stretch, not a crossing
            out.append(x)
    return out


def _slice_boundaries(
    project: Project,
    surface: SurfaceProtocol,
    x_l: float,
    x_r: float,
    num_slices: int,
) -> Optional[list[float]]:
    """Abscissas delimiting the slices, cuts at layer crossings included.

    v0.1.66 — until now this was a uniform division of the failure width
    and nothing else, so a slice could straddle a material boundary and
    have to pick ONE material for its base. Where the slip surface enters
    a different layer is a mandatory cut: the base of a slice belongs to
    one material or to another, never to a blend.

    The requested ``num_slices`` is shared among the resulting segments in
    proportion to their width, with at least one slice each. Returns None
    if there are more mandatory cuts than slices to spend on them, which
    is a real modelling error and not something to paper over: the answer
    is to ask for more slices.

    v0.1.578 (D545) -- with one exception: a crossing of the WATER TABLE
    that is not a vertical stretch of it yields. If the mandatory cuts do
    not fit in ``num_slices`` and they would without those crossings, the
    surface is sliced without them (see ``WATER_TABLE_CUTS_YIELD``).
    """
    width = x_r - x_l
    if width <= 0.0:
        return None

    # v0.1.151 — derived here rather than passed in, because this function
    # already has the project and a caller that has to be told a tolerance
    # is a caller that can be given the wrong one. See ``_model_grid_tol``.
    grid_tol = _model_grid_tol(project)

    # The y-range the slip surface spans. Used to throw away whole
    # boundaries before scanning them: a layer that runs well below the
    # failure mass cannot cut it, and checking that costs two comparisons
    # instead of eight evaluations per segment. Without it, this search ran
    # in full for every trial surface of a grid search and cost 20 %.
    #
    # v0.1.111 — ASKED OF THE SURFACE instead of worked out here. It used to
    # be an ``isinstance`` plus a peek at ``.polyline``, which is a rule
    # about two geometries written where a third could not be seen: a
    # composite surface has no ``.polyline``, so it would have answered with
    # the envelope of its two ENDS alone. On problem 22 that is (20, 60) for
    # a surface running along y = 15, and the weak layer at y = 16 — the
    # layer the whole problem is about — would have been culled by bounding
    # box and stopped being a mandatory cut, without a word.
    span = surface.y_span(x_l, x_r)
    if span is None:
        return None
    s_lo, s_hi = span

    # v0.1.89 — the slip surface's OWN kinks are mandatory cuts too, and
    # for the same reason as the layer crossings below: a slice base
    # belongs to one segment of the surface or to another, never to a
    # blend. A slice straddling a kink gets a base angle that is neither of
    # the two real ones.
    #
    # What that cost, found when nine test models stopped being degenerate
    # and non-circular searches could finally dive: Block Search returned
    # FoS 0.821 on a stable slope whose circular minimum is 1.124, on a
    # surface containing a NEARLY VERTICAL STEP 0.14 m wide — while the
    # slices were 1.26 m wide. The step fell inside a single slice, so no
    # slice base was steep, so the m-alpha check saw nothing to reject:
    # min m_alpha was 0.50 against a limit of 0.2. The geometry was not
    # wrong, it was invisible.
    #
    # Circles have no kinks, so this stays inert for every circular search
    # — the validated Ej_1 and Ej_2 benchmarks cannot move.
    cuts: set = set(surface.kinks(x_l, x_r))
    cuts.update(_crossing_cuts(
        project, surface, x_l, x_r, (s_lo, s_hi),
        (BoundaryType.MATERIAL,), grid_tol))
    # v0.1.578 (D545) -- the water table apart, so that its crossings can
    # yield below (``WATER_TABLE_CUTS_YIELD``); a vertical stretch of it
    # stays mandatory (D541). Same values as the single call this was, so a
    # surface whose cuts fit is sliced bit for bit as before.
    wt_cuts = _crossing_cuts(project, surface, x_l, x_r, (s_lo, s_hi),
                             (BoundaryType.WATER_TABLE,), grid_tol)
    wt_vertical = set(_crossing_cuts(
        project, surface, x_l, x_r, (s_lo, s_hi),
        (BoundaryType.WATER_TABLE,), grid_tol, verticals_only=True))
    soft_cuts = set(wt_cuts) - wt_vertical - cuts
    cuts.update(wt_cuts)
    # v0.1.519 (D468) -- and a vertical face of the ground with free water in
    # front of it, inside the mass: on a cut, the face is the side of the
    # slice on its high side and nobody's top; inside a slice it was read as
    # part of a straight top, and the water against it came out of the chord
    # (196.2 for 240.3 kN/m with 97 slices, 0 with 30). Only the WET faces,
    # so that a model without one is sliced as before, bit for bit.
    #
    # v0.1.546 (D474) -- and a DRY vertical face too (``DRY_FACE_CUTS``): the
    # complement of the wet ones, so that each switch keeps its own faces.
    if INTERIOR_FACE_PONDED_WATER or DRY_FACE_CUTS:
        _ground = _ground_surface_from_external(project.external_boundary())
        for face in _ground_faces(_ground, x_l, x_r, grid_tol):
            if (INTERIOR_FACE_PONDED_WATER if _face_is_wet(project, face,
                                                            grid_tol)
                    else DRY_FACE_CUTS):
                cuts.add(face[0])

    if not cuts:
        # v0.1.458 (D407) -- the last boundary IS x_r, as in the branch with
        # cuts below (since v0.1.66). In floating point ``x_l + step * n`` is
        # not ``x_r``, and a hair past it the slicer read the wrong thing:
        #
        # * a polyline's ``base_y_at`` answers None past its last vertex. The
        #   plane (2, 2)-(30, 10) overshoots 30 by 3.6e-15 with 25, 41, 43, 50
        #   and 51 slices, and was refused whole without a reason, the
        #   default 25 included;
        # * a circle leaving through a vertical face at x_r, the ground lower
        #   in front (a cut toe failing left to right): read one-sided past
        #   x_r, the envelope is the bench in front, not the crest of the
        #   face, and the last corner's base was clamped down to it (the
        #   ``ends_are_ground_crossings`` clamp below). The factor moved by
        #   several percent, upwards: 4.7 % between such a model and its
        #   mirror image, whose face is at x_l, which is always exact;
        # * elsewhere a circle's arc answers a hair past x_r (at its vertical
        #   tangent ``SlipCircle._ARC_EPS`` clamps the extreme), and its
        #   factor moved in the last bits: 14 of 201 on a slope, the worst by
        #   2.2e-15, and up to 3.4e-8 where it leaves at that tangent, where
        #   an ulp of x is worth sqrt(2·R·ulp) of base elevation (bank
        #   problem 078, case 3b).
        #
        # No critical surface of the 23 cases of the compute benchmark moved.
        step = width / num_slices
        bounds = [x_l + step * i for i in range(num_slices)]
        bounds.append(x_r)
        return bounds

    segments = _merged_segments(cuts, x_l, x_r)
    if len(segments) > num_slices:
        if not (WATER_TABLE_CUTS_YIELD and soft_cuts):
            return None
        segments = _merged_segments(cuts - soft_cuts, x_l, x_r)
        if len(segments) > num_slices:
            return None
    if not SHARE_OUT_TIES:
        return _share_out(segments, num_slices, x_l, x_r)

    # v0.1.556 (D497) -- what a tie in the apportionment is broken by: the
    # height of the mass over the middle of each tied segment, ground minus
    # slip surface. Read only when there IS a tie, so it costs nothing on the
    # surfaces that have none. See ``SHARE_OUT_TIES``.
    ground = []

    def _mass_height(seg) -> float:
        if not ground:
            ground.append(_ground_surface_from_external(
                project.external_boundary()))
        xm = 0.5 * (seg[0] + seg[1])
        top = envelope_y_at(ground[0], xm)
        base = surface.base_y_at(xm)
        if top is None or base is None:
            return 0.0
        return top - base

    return _share_out(segments, num_slices, x_l, x_r, tie_key=_mass_height)


def _crossing_cuts(project: Project, surface: SurfaceProtocol, x_l: float,
                   x_r: float, span, btypes, grid_tol: float,
                   verticals_only: bool = False) -> list:
    """The abscissas where the surface crosses a boundary of one of
    ``btypes``, strictly inside ``(x_l, x_r)`` by more than ``grid_tol``;
    ``span`` is the surface's ``y_span`` over it. With ``verticals_only``
    (v0.1.578, D545), only the crossings of vertical stretches (D541).

    v0.1.463 -- out of :func:`_slice_boundaries`, unchanged, so that
    Sarma's wedges (``ogr_slip2d.sarma.wedges``) cut at the material
    contacts by the rule the slices cut by.
    """
    s_lo, s_hi = span
    out = []
    for b in project.boundaries:
        if b.btype not in btypes:
            continue
        bx0, by0, bx1, by1 = b.bounding_box()
        if bx1 < x_l or bx0 > x_r or by1 < s_lo or by0 > s_hi:
            continue
        for x in (() if verticals_only
                  else _surface_crossings(surface, b.polyline, x_l, x_r)):
            # Ignore a crossing that merely grazes an end: it would make a
            # sliver slice without separating anything.
            #
            # v0.1.151 — RELATIVE, and to the model rather than to this
            # surface, because what makes such a slice meaningless is that
            # the regions its base would be looked up in are not resolved
            # that finely (see ``_model_grid_tol``). The absolute ``1e-9``
            # this replaces was not a graze in metres: on the model of
            # USACE (2003) example F-5 a circle daylighting on the vertex
            # where the Material Boundary starts crosses the ground and
            # the contact 3.6e-06 apart — 1.1e-08 of the failure width, and
            # a thousand times too far to be forgiven by 1e-9. The slice it
            # made was 3.6e-06 wide, its base landed in the gap the
            # region builder's snapping leaves at that corner, and the
            # whole surface was refused for having no soil under it.
            # Defect D64; the merge tolerance eleven lines below has been
            # relative, and said so, since v0.1.66.
            if x_l + grid_tol < x < x_r - grid_tol:
                out.append(x)
        if VERTICAL_CONTACT_CUTS:
            out.extend(_vertical_contact_crossings(
                surface, b.polyline, x_l, x_r, grid_tol))
    return out


#: v0.1.572 (D541) -- a VERTICAL stretch of a material boundary or of the
#: water table that the slip surface crosses is a mandatory cut, like any
#: other crossing. ``_surface_crossings`` finds a crossing as a sign change
#: of ``base_y(x) - line_y(x)`` and skips a vertical segment, which has no
#: ``line_y(x)``; until 0.1.571 a surface through a vertical contact was
#: therefore not cut there, and a slice straddling it took ONE material for
#: its whole base. Measured on the verification bank, over the reference's
#: own critical surfaces: the reference puts a slice boundary on every such
#: crossing (41 of 41), and on problem 35-2, where the circle crosses the
#: vertical face of a sand filter chimney (c = 0) between two clay fills,
#: Bishop / Spencer / Lowe-Karafiath went from +0.46 / +0.66 / +0.73 % to
#: -0.02 / +0.08 / -0.02 %. Kept apart from ``_surface_crossings``, which a
#: tension crack also reads, so the crack keeps its own rule. A module
#: switch, read at call time, for the A/B.
VERTICAL_CONTACT_CUTS = True


#: v0.1.578 (D545) -- a crossing of the water table (not a vertical stretch
#: of it, which stays mandatory with D541) is a cut the slicer drops when the
#: mandatory cuts do not fit in the number of slices, instead of refusing the
#: surface. Measured on the verification bank, over the reference's own
#: critical surfaces: it puts a slice boundary on 39 of 95 crossings of the
#: water table and on 535 of 541 of a material boundary, and it always uses
#: exactly the slices asked for; the crossing is not, for it, a mandatory
#: cut. Problem 96 (12 slices, eleven vertical contacts, rapid drawdown) was
#: refused at the drawn-down level, where that level adds two crossings, and
#: gets a factor now (Bishop 1.3846 against the reference's 1.4434; the rest
#: is D544's). Only surfaces refused until this version change. A module
#: switch, read at call time, for the A/B.
WATER_TABLE_CUTS_YIELD = True


def _vertical_contact_crossings(surface, polyline, x_l: float, x_r: float,
                                grid_tol: float) -> list:
    """The abscissas of the vertical segments of ``polyline`` that the slip
    surface crosses strictly inside ``(x_l, x_r)``: the base at that x lies
    strictly between the segment's two ends, by more than ``grid_tol``
    (touching an end separates nothing, as for a graze in
    :func:`_crossing_cuts`)."""
    out = []
    pts = polyline.vertices
    for p1, p2 in zip(pts[:-1], pts[1:]):
        if abs(p2.x - p1.x) >= 1e-12:
            continue
        x = p1.x
        if not (x_l + grid_tol < x < x_r - grid_tol):
            continue
        by = surface.base_y_at(x)
        if by is None:
            continue
        if min(p1.y, p2.y) + grid_tol < by < max(p1.y, p2.y) - grid_tol:
            out.append(x)
    return out


def _merged_segments(cuts, x_l: float, x_r: float) -> list:
    """``[(a, b)]``: ``[x_l, x_r]`` split at ``cuts`` (not empty).

    v0.1.463 -- out of :func:`_slice_boundaries`, unchanged, for Sarma's
    wedges.
    """
    marks = sorted(cuts)
    # Merge cuts closer together than a thousandth of the failure width:
    # two layers pinching out at nearly the same point are one cut, and
    # the tolerance is RELATIVE so it behaves the same in mm and in m.
    tol = 1e-3 * (x_r - x_l)
    merged = [marks[0]]
    for x in marks[1:]:
        if x - merged[-1] > tol:
            merged.append(x)
    return list(zip([x_l] + merged, merged + [x_r]))


#: v0.1.556 (D497) -- two remainders of the slice apportionment closer than
#: this, in slices, are a tie, and a tie is broken by the geometry rather than
#: by the last bits of the arithmetic. Two segments with the same width by
#: construction are common: a circle meets two horizontal lines (a level
#: ground and a level contact, or two level contacts) at points symmetric
#: about its centre, so the two end segments between them have the same width
#: whatever the circle. On the critical circle of bank problem 023, (17.8333;
#: 8.0667) R 8.0483 with 25 slices, both end segments are 1.1027 wide and the
#: spare slice went to whichever remainder rounding made larger: to the right
#: at x = 17.833333333333332 alone, to the left at that x plus 4e-15 and at
#: every x within 1e-3 of it. The factor of the one x was 1.243467 (Ordinary)
#: against 1.291115 all around it, and the grid search published it as the
#: minimum. A tie is broken by the height of the mass over the middle of each
#: segment (``_slice_boundaries``): the slice goes where there is more soil to
#: resolve, a property of the problem and not of the order the segments are
#: listed in. 200 slices put that circle at 1.2678, between
#: the two 25-slice values; neither of them is the wrong one, the jump between
#: them was. A module switch, read at call time, for the A/B.
SHARE_OUT_TIES = True

#: How close two remainders have to be to tie, in slices (see
#: ``SHARE_OUT_TIES``). Rounding noise is about 1e-14 of a slice; a real
#: difference below 1e-9 of a slice is worth less than the bits it rests on.
SHARE_OUT_TIE = 1e-9


def _apportion_pick(score, segments, tie_key=None, second=None) -> int:
    """The index with the largest ``score``, ties within ``SHARE_OUT_TIE``
    broken by the larger ``second`` (exact integers), then by the larger
    ``tie_key(segment)`` (to a relative 1e-9), then by the first index
    (v0.1.556, D497)."""
    best = max(score)
    cands = [k for k, s in enumerate(score) if s >= best - SHARE_OUT_TIE]
    if second is not None and len(cands) > 1:
        top = max(second[k] for k in cands)
        cands = [k for k in cands if second[k] == top]
    if tie_key is None or len(cands) == 1:
        return cands[0]
    keys = {k: tie_key(segments[k]) for k in cands}
    top = max(keys.values())
    tol = 1e-9 * max(abs(v) for v in keys.values())
    return next(k for k in cands if keys[k] >= top - tol)


def _share_out(segments, num_slices: int, x_l: float, x_r: float,
               tie_key=None) -> list:
    """The cuts from ``x_l`` to ``x_r`` that spend exactly ``num_slices``
    on ``segments``, at least one each; the caller has checked there are
    no more segments than slices.

    v0.1.463 -- out of :func:`_slice_boundaries`, unchanged, for Sarma's
    wedges.

    v0.1.556 (D497) -- ``tie_key(segment)`` breaks a tie between remainders
    that are equal to within ``SHARE_OUT_TIE``: the larger value takes the
    slice. Without it, or between equal keys, the first segment does, as the
    ``max`` below always did when the remainders were exactly equal.
    """
    width = x_r - x_l
    # Largest-remainder apportionment, so the slice count is exactly the
    # one asked for and the widths stay as even as the cuts allow.
    raw = [num_slices * (b - a) / width for a, b in segments]
    counts = [max(1, int(r)) for r in raw]
    if not SHARE_OUT_TIES:
        while sum(counts) > num_slices:
            i = max(range(len(counts)),
                    key=lambda k: (counts[k] - raw[k], counts[k]))
            if counts[i] <= 1:
                break
            counts[i] -= 1
        while sum(counts) < num_slices:
            i = max(range(len(counts)), key=lambda k: raw[k] - counts[k])
            counts[i] += 1
    else:
        while sum(counts) > num_slices:
            i = _apportion_pick(
                [counts[k] - raw[k] for k in range(len(counts))],
                segments, tie_key, second=counts)
            if counts[i] <= 1:
                break
            counts[i] -= 1
        while sum(counts) < num_slices:
            i = _apportion_pick(
                [raw[k] - counts[k] for k in range(len(counts))],
                segments, tie_key)
            counts[i] += 1

    bounds = [x_l]
    for (a, b), n in zip(segments, counts):
        step = (b - a) / n
        bounds.extend(a + step * k for k in range(1, n + 1))
    bounds[-1] = x_r
    return bounds


def _given_cuts(cuts, x_l: float, x_r: float, tol: float) -> list:
    """``cuts`` as the boundaries of :func:`slice_surface` (v0.1.463, D357),
    with its two ends set to the surface's own, ``x_l`` and ``x_r``, so a
    column reads the surface at the abscissas every other slicing does."""
    out = [float(x) for x in cuts]
    if (len(out) < 2 or abs(out[0] - x_l) > tol or abs(out[-1] - x_r) > tol
            or any(b <= a for a, b in zip(out[:-1], out[1:]))):
        raise ValueError("cuts must increase from x_l = %r to x_r = %r, "
                         "not %r" % (x_l, x_r, out))
    out[0], out[-1] = x_l, x_r
    return out


def _mean_polyline_y(polyline: Polyline, x_l: float, x_r: float) -> Optional[float]:
    """Mean elevation of a piecewise-linear profile over ``[x_l, x_r]``.

    v0.1.96 — the reason this is not ``½(y(x_l) + y(x_r))``: a profile
    VERTEX falling inside the interval is a kink, and the chord between the
    two ends cuts the corner. On the Ej_2 reference model the crest vertex
    at x = 40 lands inside slice 23, whose weight came out 137.192 against
    the reference's 138.072 — every other slice of the 25 agreeing to 1e-5.

    The integral is exact rather than sampled: the profile is linear
    between breakpoints, so splitting at every breakpoint inside the
    interval and summing trapezia leaves no error at all.

    v0.1.114 — the two ends of each sub-interval are read off the SEGMENT
    that spans it rather than by interpolating the profile at an abscissa.
    The profile is an envelope now, and an envelope steps at a vertical
    face: asking for "y at x" exactly on the step is ambiguous — the bench
    at the foot of a wall and the crest above it share that abscissa — while
    "y at the two ends of this segment" never is. Integrating a step
    function this way is exact, which is what the docstring above promises.

    Returns None when the profile does not span the interval.
    """
    if x_r <= x_l:
        return None
    xs = {x_l, x_r}
    for v in polyline.vertices:
        if x_l < v.x < x_r:
            xs.add(v.x)
    marks = sorted(xs)
    area = 0.0
    for a, b in zip(marks[:-1], marks[1:]):
        pair = _segment_y_pair(polyline, a, b)
        if pair is None:
            return None
        area += 0.5 * (pair[0] + pair[1]) * (b - a)
    return area / (x_r - x_l)


def _segment_y_pair(polyline: Polyline, a: float, b: float):
    """``(y(a), y(b))`` on the profile segment that spans ``[a, b]``.

    ``a`` and ``b`` are consecutive marks, so exactly one non-degenerate
    segment covers the interval; the vertical segments an envelope uses for
    its jumps span no interval and are skipped. Returns None when nothing
    covers it, which is how :func:`_mean_polyline_y` reports a profile that
    falls short of the slice.
    """
    if b <= a:
        return None
    for p1, p2 in zip(polyline.vertices[:-1], polyline.vertices[1:]):
        lo, hi = (p1.x, p2.x) if p1.x <= p2.x else (p2.x, p1.x)
        if hi - lo < 1e-12 or a < lo - 1e-12 or b > hi + 1e-12:
            continue
        t = (p2.y - p1.y) / (p2.x - p1.x)
        return (p1.y + (a - p1.x) * t, p1.y + (b - p1.x) * t)
    return None


def line_loads_on(project: Project, x_left: float, x_right: float):
    """Line loads whose point of application falls in
    ``[x_left − 1e-12, x_right − 1e-12)``: the rule of v0.1.75 to v0.1.458,
    which :func:`_line_load_shares` asks with
    ``overburden.LOAD_SHARE_AT_EDGES`` off.

    v0.1.75 — until this version the limit-equilibrium engine contained
    **no reference at all** to line loads. They could be drawn, saved,
    exported to DXF and factored by a design standard, and the analysis
    never read them: a line load of 5000 kN/m moved the factor of safety
    by exactly zero, on the unsafe side, because the user believes the
    slope has been loaded.

    v0.1.459 (D427) — this docstring said the last slice closed its right
    edge "so a load at the very end of the surface is not silently
    dropped". It never did: every slice asked the same half-open interval,
    so a load on x_r was on no slice, and the band of 1e-12, absolute and
    shifted left, counted a load 5e-13 outside x_l and lost one 5e-13 inside
    x_r. :func:`_line_load_shares` holds the rule now.
    """
    out = []
    loads = getattr(project, "line_loads", None) or []
    for load in loads:
        x = load.point.x
        if x_left - 1e-12 <= x < x_right - 1e-12:
            out.append(load)
    return out


def _line_load_shares(project: Project, x_left: float, x_right: float,
                      y_left: float, y_right: float, *, first: bool,
                      last: bool, tol: float, top_left: float = math.inf,
                      top_right: float = math.inf) -> list:
    """``[(load, share)]`` for each line load the slice ``[x_left, x_right]``
    carries, with the part of it the slice carries (v0.1.459, D427).

    The share is :func:`ogr_core.loads.overburden.edge_share`'s: all of a
    load strictly inside; half on an interior cut; on an end of the mass
    (the left edge of the ``first`` slice, the right edge of the ``last``),
    all of it if it is between the base (``y_left``, ``y_right``) and the
    top there (``top_left``, ``top_right``, the ground on the slice's own
    side) and none otherwise. The force of the load on the slice and the
    excess pore pressure it creates there are both scaled by it, so the two
    readers agree and the load counts once.

    With ``overburden.LOAD_SHARE_AT_EDGES`` off, the loads of
    :func:`line_loads_on`, each whole: the v0.1.458 behaviour.
    """
    if not _overburden.LOAD_SHARE_AT_EDGES:
        return [(load, 1.0) for load in line_loads_on(project, x_left, x_right)]
    out = []
    for load in getattr(project, "line_loads", None) or []:
        share = edge_share(load.point.x, load.point.y, x_left, x_right,
                           y_left, y_right, first=first, last=last, tol=tol,
                           top_left=top_left, top_right=top_right)
        if share:
            out.append((load, share))
    return out


#: A load segment narrower than this in x has no horizontal extent to
#: spread a pressure over, and is treated as a line load of the integrated
#: magnitude — see :func:`distributed_loads_on`. Relative to the model, not
#: absolute: the same tolerance must not mean different things in metres
#: and in millimetres.
_VERTICAL_SEGMENT_FRACTION = 1e-9


def _is_vertical_segment(load, span: float) -> bool:
    """Whether a load segment is vertical, to within the model size."""
    return abs(load.end.x - load.start.x) <= _VERTICAL_SEGMENT_FRACTION * span


def _action_of(load) -> str:
    """The value of a load's ``LoadAction``; variable when it has none (a
    load built before v0.1.243, or by hand)."""
    return getattr(getattr(load, "action", None), "value", "variable")


#: v0.1.244 (D226c) — the pore pressures that READ the weight follow the
#: factored one: Ru (u = ru·σv) and the excess pore pressure of B-bar
#: loading (Δσv from the bands that load and from the loads that create
#: excess), at each slice base (``design_actions.apply_action_factors``
#: asks :func:`_base_pore_pressure` again with the factors) and on the
#: inter-slice faces where the prescribed-inclination methods integrate
#: the water (``external_forces.interslice_water_thrust``).
#:
#: Until v0.1.243 both were computed from the UNFACTORED weight while the
#: weight itself was factored, so a design standard made a slope look safer
#: than its characteristic model: on the c′ = 0, φ′ = 40° slope of
#: ``test_tension_crack_truncation_v1109`` with EN 1997-1 DA1-C1, where
#: homogeneity asks Γ = F, Γ/F was 1.085–1.094 with Ru = 0.25 and
#: 1.233–1.291 with a B-bar of 0.5, over the nine methods. The reference
#: uses one weight per slice for every term, the pore pressure included.
#: Off, the v0.1.243 behaviour. No model of the verification bank has a
#: design standard enabled.
DESIGN_PORE_PRESSURE_FOLLOWS_WEIGHT = True


#: v0.1.242 (D226a) — the design standard's permanent-action factor (γG,
#: γG,fav) multiplies the soil weight of each slice.
#:
#: Until v0.1.241 ``factor_permanent`` was read and never applied: with the
#: preset DA1-C1 the reference's Eurocode 7 tutorial gave its characteristic
#: 1.36 where it publishes an over-design factor of 1.207. The factors travel
#: on the analysis copy (``Project.action_factors``) and are applied by
#: ``design_actions.apply_action_factors`` at the end of
#: :func:`slice_surface`. Off, the v0.1.241 behaviour. No model of the
#: verification bank has a design standard enabled.
DESIGN_WEIGHT_FACTORS = True


#: v0.1.247 (D230) — a Generalized Anisotropic material whose «water
#: parameters of the parent» switch is OFF gives each slice base the water of
#: the material its range links (:func:`water_material`).
#:
#: Until v0.1.246 the water was always the parent's, the material of the
#: region. The reference's option of that name ("use the parent
#: parameters") covers the water surface, Hu, the pressure grid, B-bar and
#: the unsaturated strength, and is on by default in its recent files; it
#: stays on by default here (the owner's decision), so no file moves. Off,
#: the v0.1.246 behaviour. No model of the verification bank has a
#: Generalized Anisotropic material.
GA_CHILD_WATER = True


#: v0.1.570 (D488) -- the bedding of an Anisotropic Linear or Snowden
#: material with an anisotropic surface is the orientation of the segment of
#: that surface straight above or below the base midpoint (OGR-Core 0.2.28,
#: ``bedding_angle_on_vertical``; outside the surface's horizontal reach, its
#: closest point). Until v0.1.569 it was the segment CLOSEST to the midpoint,
#: a rule the core called deliberate and the reference refutes: on problem
#: 105 of its verification manual, over the reference's own critical
#: surface, the closest point leaves Bishop, Janbu and GLE at +1.40, +1.63 and
#: +0.76 % (MMO) and the vertical at +0.00, +0.02 and +0.07 %. The supports
#: read the same rule (``bedding_angle_at``, in the core). The joints of a
#: Generalized Anisotropic material keep the closest point, which is what the
#: reference's help gives for them. A module switch for the A/B (rule 7).
BEDDING_ON_VERTICAL = True


def _bedding_angle(polyline, x: float, y: float):
    """The bedding angle at ``(x, y)`` of an anisotropic surface, by the
    rule of ``BEDDING_ON_VERTICAL``."""
    if BEDDING_ON_VERTICAL:
        return bedding_angle_on_vertical(polyline, x, y)
    return anisotropy_angle_at(polyline, x, y)


def _linked_child(project, material, alpha: float):
    """The material the Generalized Anisotropic range holding a base at
    ``alpha`` (radians) links, or None (v0.1.247, D230).

    None also when the material is not Generalized Anisotropic, when the
    range links nothing, or when the link does not resolve to a material of
    ``project`` that can be one (itself, another Generalized Anisotropic one
    or a dangling id): the analysis refuses those
    (``rules.generalized_links_refusal``), and the parent stands for them
    until it does.
    """
    from ogr_core.materials.builtin_models import (
        GeneralizedAnisotropic, IncompleteGeneralizedAnisotropic)
    strength = getattr(material, "strength", None)
    if not isinstance(strength, GeneralizedAnisotropic):
        return None
    try:
        link = strength.linked_material_id(math.degrees(alpha))
    except IncompleteGeneralizedAnisotropic:
        # No rule holds this base, or the rules are malformed. The STRENGTH
        # raises at this same base (the model never answers in place of a
        # rule it lacks, D218), so the surface is refused there and whose
        # water is read here decides nothing: the parent stands for it.
        return None
    if not link:
        return None
    for m in getattr(project, "materials", ()):
        if m.id == link:
            if m is material or isinstance(
                    getattr(m, "strength", None), GeneralizedAnisotropic):
                return None
            return m
    return None


def water_material(project, material, alpha: float):
    """The material whose WATER parameters a base of ``material`` at
    ``alpha`` (radians) reads: its own, or, for a Generalized Anisotropic
    material with its «water parameters of the parent» switch off, the
    material its range links (v0.1.247, D230; see ``GA_CHILD_WATER``).

    The water surface, Hu, Ru, the grid, the B-bar of loading and the
    unsaturated strength are all read from it; the weight, never: the
    column is weighed region by region, and the reference weighs a
    Generalized Anisotropic slice with the parent's unit weight. Ru
    multiplies that column, so a child's Ru multiplies the parent's weight.
    """
    if not GA_CHILD_WATER:
        return material
    strength = getattr(material, "strength", None)
    if getattr(strength, "use_parent_water", True):
        return material
    child = _linked_child(project, material, alpha)
    return child if child is not None else material


def water_material_of(slice_):
    """The material whose water parameters ``slice_``'s base read when it
    was cut (v0.1.247, D230): what anything that asks its pore pressure
    again has to ask with."""
    return getattr(slice_, "water_material", None) or slice_.material


def _face_between(load, y_lo: float, y_hi: float):
    """``(total, y_c)`` of the part of a vertical-segment load between the
    elevations ``y_lo`` and ``y_hi``: the integral of its pressure over that
    part and the elevation of its centroid, or None when no part of it is
    there (v0.1.459, D427).

    ``pressure_at`` is a linear ramp along the segment, p(t) = p1 +
    (p2 − p1)·t, so the clipped part is a trapezium too and both numbers are
    exact: total = ½·(pa + pb)·L′ and the centroid at (pa + 2·pb)/(3·(pa +
    pb)) of the way from its ``ta`` end, the formula of the whole face below.
    The segment may be drawn either way up.
    """
    y1, y2 = load.start.y, load.end.y
    if y2 == y1:
        return None
    t_lo = (y_lo - y1) / (y2 - y1)
    t_hi = (y_hi - y1) / (y2 - y1)
    ta = max(0.0, min(t_lo, t_hi))
    tb = min(1.0, max(t_lo, t_hi))
    if tb <= ta:
        return None
    L = abs(y2 - y1) * (tb - ta)
    pa, pb = load.pressure_at(ta), load.pressure_at(tb)
    total = 0.5 * (pa + pb) * L
    if not total:
        return None
    denom = pa + pb
    t_c = ta + (tb - ta) * (((pa + 2.0 * pb) / (3.0 * denom)) if denom else 0.5)
    return total, y1 + (y2 - y1) * t_c


#: v0.1.565 (D538) -- the vertical pressure of the distributed loads enters a
#: slice integrated over its top, by stretches between the ends of the loads,
#: and not as the pressure at the slice's mid-abscissa times its width. A
#: load that ends inside a slice was all or nothing: whole if the midpoint
#: fell under it, absent if not. On the reference's Spencer surface of bank
#: problem 9 the surcharge from (23, 27.75) to (43, 27.75) covers 0.78 m of
#: the first slice (42.22 to 43.92) and none of it reached the slice, 15.7
#: kN/m of 20 kPa; the reference's results file loads it (N = 137.6 against
#: OGR's 106.5 on that base). Sarma's wedges have integrated by stretches
#: since v0.1.463 (``sarma.wedges``), and the horizontal half of these same
#: loads is integrated over the overlap (``distributed_loads_on``); the
#: vertical half of the vertical slices was the one reader left on the
#: midpoint. A module switch, so an A/B can rebuild the old weights and a
#: test can demand that they move (rule 7).
LOAD_BY_STRETCHES = True


def surface_load_on(project: Project, x_left: float, x_right: float) -> list:
    """``(load, f_v)`` for each distributed load on the top
    ``[x_left, x_right]``: the vertical force, kN/m, downward positive,
    integrated over the stretches between the ends of the loads
    (``LOAD_BY_STRETCHES``). Each load is linear along its length, so the
    pressure at the midpoint of a stretch (the core's rule,
    :func:`ogr_core.loads.overburden._surface_pressures_at`) times its
    width is exact. In the order of ``project.distributed_loads``, one
    entry per load that acts, as that function gives them."""
    if not x_right > x_left:
        return []
    cuts = {x_left, x_right}
    for load in getattr(project, "distributed_loads", None) or []:
        for x in (load.start.x, load.end.x):
            if x_left < x < x_right:
                cuts.add(x)
    cuts = sorted(cuts)
    forces: dict = {}
    order: list = []
    for c0, c1 in zip(cuts[:-1], cuts[1:]):
        for load, p in _surface_pressures_at(project, 0.5 * (c0 + c1)):
            if load.id not in forces:
                forces[load.id] = [load, 0.0]
                order.append(load.id)
            forces[load.id][1] += p * (c1 - c0)
    return [tuple(forces[k]) for k in order]


def distributed_loads_on(project: Project, x_left: float, x_right: float,
                         span: float, *, edges=None):
    """Distributed-load forces on the slice ``[x_left, x_right]``.

    Yields ``(f_h, f_v_extra, y, load)``: the HORIZONTAL force in kN/m signed
    in +x, an EXTRA downward force for the vertical-segment case only, the
    elevation the horizontal force acts at, and (v0.1.243, D226b) the load
    it comes from.

    v0.1.122 — until this version the horizontal component of a distributed
    load was **discarded entirely**. :func:`_surface_pressure_at` kept
    ``abs(p·dy)`` and nothing else, so a load declared ``HORIZONTAL`` moved
    the factor of safety by exactly zero: a configurable orientation that
    could not change the result. It also meant a pressure on a vertical
    face — a wall back, a cut face — did nothing at all, and that is the
    shape of the published verification this feature was written for.

    Two cases, and the second is the one that could not be expressed at all:

    * **A segment with horizontal extent.** The force on the part of the
      segment inside this slice is ``p·dx`` in the load's own direction,
      the same convention :func:`_surface_pressure_at` uses for the
      vertical half. The vertical half is NOT repeated here — the slicer
      has already put it in the slice weight — so only the horizontal one
      comes back, at the elevation of the loaded boundary.

    * **A vertical segment.** There is no horizontal extent to spread a
      pressure over, so the pressure is taken per unit length of the
      segment, integrated over the whole of it, and applied at the
      CENTROID of the resulting diagram to the slice that contains its
      abscissa. That is a line load of the integrated magnitude, which is
      what a pressure on a face of zero width is. Here the vertical part
      does come back, because ``_surface_pressure_at`` could not see it.

    Until v0.1.458 a vertical face went to a slice by the half-open interval
    of :func:`line_loads_on`, ``[x_left − 1e-12, x_right − 1e-12)``, meant to
    count a face on a boundary once; it lost a face at x_r, though, and put
    one on an interior cut on the slice to its right, and that is still what
    it does with ``overburden.LOAD_SHARE_AT_EDGES`` off or without ``edges``.

    v0.1.459 (D427) — with ``edges`` (``(y_left, y_right, first, last, tol,
    top_left, top_right)``: the slice's base at its two edges, whether it is
    the first and the last, the tolerance, and the ground on the slice's
    own side at its two edges), a vertical face goes by the rule of a line
    load (:func:`ogr_core.loads.overburden.edge_share`): half on an interior
    cut, all of it inside a slice and on an end of the mass. With one
    difference, because a face has height: on an end, only the part of it
    on the mass acts, between the base and the top there
    (:func:`_face_between`), at the centroid of that part. A circle leaving
    through a vertical face at (12, 3) is pushed by the 5 m of the face
    above its exit, not by the 2 m below it, which hold up the ground in
    front; a mass starting at the foot of the face carries none of it.
    """
    share_at_edges = edges is not None and _overburden.LOAD_SHARE_AT_EDGES
    out = []
    for load in getattr(project, "distributed_loads", None) or []:
        dxu, dyu = load.direction_vector()
        x1, x2 = load.start.x, load.end.x
        if _is_vertical_segment(load, span) and share_at_edges:
            x = 0.5 * (x1 + x2)
            y_left, y_right, first, last, tol, top_left, top_right = edges
            # The rule of a line load (``edge_share``), asked without an
            # elevation: its part. Its elevation is the clipping below, on
            # an end of the mass (``edge_of``).
            share = edge_share(x, None, x_left, x_right, y_left, y_right,
                               first=first, last=last, tol=tol)
            if not share:
                continue
            where = edge_of(x, x_left, x_right, tol)
            if where == "left" and first:
                y_lo, y_hi = y_left, top_left
            elif where == "right" and last:
                y_lo, y_hi = y_right, top_right
            else:
                y_lo = y_hi = None
            # Clipped only past the mass by more than the tolerance, the
            # rule of a point load: a face whose foot is the exit point
            # (a plane through the toe) keeps every bit it had.
            if y_lo is not None and (
                    min(load.start.y, load.end.y) < y_lo - tol
                    or max(load.start.y, load.end.y) > y_hi + tol):
                part = _face_between(load, y_lo, y_hi)
                if part is None:
                    continue
                total, y_c = part
                out.append((share * total * dxu, -share * total * dyu, y_c,
                            load))
                continue
            # The whole face: the formula below, unchanged, so a face that
            # nothing clips gives the bits it gave, times its share.
            y1, y2 = load.start.y, load.end.y
            L = abs(y2 - y1)
            if L <= 0.0:
                continue
            p1, p2 = load.pressure_at(0.0), load.pressure_at(1.0)
            total = 0.5 * (p1 + p2) * L
            if not total:
                continue
            denom = p1 + p2
            t_c = ((p1 + 2.0 * p2) / (3.0 * denom)) if denom else 0.5
            y_c = y1 + (y2 - y1) * t_c
            out.append((share * total * dxu, -share * total * dyu, y_c,
                        load))
            continue
        if _is_vertical_segment(load, span):
            x = 0.5 * (x1 + x2)
            if not (x_left - 1e-12 <= x < x_right - 1e-12):
                continue
            y1, y2 = load.start.y, load.end.y
            L = abs(y2 - y1)
            if L <= 0.0:
                continue
            # ∫p ds and its first moment, exact for the linear ramp
            # ``pressure_at`` describes: p(t) = p1 + (p2 − p1)·t.
            p1, p2 = load.pressure_at(0.0), load.pressure_at(1.0)
            total = 0.5 * (p1 + p2) * L
            if not total:
                continue
            # Centroid of a trapezium along the segment, measured from the
            # start end. Reduces to L/2 for a uniform load and to 2L/3 for
            # a triangle growing towards the far end, as it must.
            denom = p1 + p2
            t_c = ((p1 + 2.0 * p2) / (3.0 * denom)) if denom else 0.5
            y_c = y1 + (y2 - y1) * t_c
            out.append((total * dxu, -total * dyu, y_c, load))
            continue

        lo, hi = min(x1, x2), max(x1, x2)
        a, b = max(lo, x_left), min(hi, x_right)
        if b <= a:
            continue
        if not dxu:
            continue
        xm = 0.5 * (a + b)
        t = max(0.0, min(1.0, (xm - x1) / (x2 - x1)))
        p = load.pressure_at(t)
        if not p:
            continue
        y = load.start.y + (load.end.y - load.start.y) * t
        out.append((p * dxu * (b - a), 0.0, y, load))
    return out


# ----------------------------------------------------------------------
def _base_pore_pressure(project: Project, mat, xc: float, base_y_mid: float,
                        top_y_mid: float, dx: float, u_cutoff,
                        weight_factor: float = 1.0,
                        load_factors: Optional[dict] = None,
                        weight_material=None, line_shares=None):
    """``(u, u_raw, c_suction)`` at the midpoint of a slice base.

    The groundwater method's pore pressure, the unsaturated policy and the
    excess pore pressure of undrained loading, in that order. v0.1.244
    (D226c) — out of :func:`slice_surface` unchanged, so a design standard
    can ask it again once a slice's soil and its loads have their factors:
    ``weight_factor`` reaches what reads the weight of the soil (Ru's
    overburden, the B-bar bands that load) and ``load_factors``
    (``{load_id: factor}``) each load that creates excess. With the
    defaults it is the block it was, bit for bit.

    v0.1.247 (D230) — ``mat`` is the material whose WATER the base reads
    (:func:`water_material`), and ``weight_material`` the one whose unit
    weight Ru's overburden is computed with when that is another (None:
    ``mat``).

    v0.1.459 (D427) — ``line_shares`` (``[(load, share)]``, from
    :func:`_line_load_shares`) are the line loads this slice carries and the
    part of each: the excess pore pressure they create here is the one
    their force puts on the slice. None, the abscissa test of v0.1.458.
    """
    u = pore_pressure_at(
        project,
        Vertex(xc, base_y_mid),
        mat,
        ground_surface_y=top_y_mid,
        weight_factor=weight_factor,
        weight_material=weight_material,
    )
    # v0.1.28 — unsaturated policy (extended Mohr-Coulomb). Only a
    # seepage analysis can return u < 0; everything else already
    # clamps at zero, so this is a no-op for those methods.
    u_raw = u
    u, c_suction = apply_unsaturated_policy(u, mat, u_cutoff)

    # v0.1.75 — excess pore pressure from undrained loading, added to
    # the INITIAL pore pressure the groundwater method just produced,
    # which is the order Skempton's formulation and the reference
    # both state. After the unsaturated policy on purpose: the excess
    # is a positive addition and cannot turn into suction cohesion,
    # and running the policy on the sum would let a loaded slice
    # silently lose the suction term it had earned.
    if excess_is_enabled(project):
        du = excess_at(project, mat, xc, base_y_mid, top_y_mid,
                       slice_width=dx, weight_factor=weight_factor,
                       load_factors=load_factors, line_shares=line_shares)
        # v0.1.565 (D538) -- and the distributed loads' part of it read over
        # the slice's top, as its weight now is (``surface_load_on``).
        if LOAD_BY_STRETCHES:
            du += _excess_over_top(project, mat, xc, dx, load_factors)
        if du:
            u += du
    return u, u_raw, c_suction


def recorded_excess(project: Project, mat, u: float, u_raw: float,
                    u_cutoff) -> Optional[float]:
    """The excess pore pressure inside the ``u`` that
    :func:`_base_pore_pressure` gave for ``mat``, or None in a model with no
    undrained loading (v0.1.624): what is left once the unsaturated policy,
    applied to the pressure before it, is taken away."""
    if not excess_is_enabled(project):
        return None
    return u - apply_unsaturated_policy(u_raw, mat, u_cutoff)[0]


def _excess_over_top(project: Project, mat, xc: float, dx: float,
                     load_factors: Optional[dict]) -> float:
    """What the excess pore pressure of the distributed loads changes when
    their vertical pressure is read as the mean over the slice's top
    instead of at its mid-abscissa (v0.1.565, D538): ``B * (q_mean -
    q_mid)`` over the loads that create excess, each with its design
    factor.

    The core's :func:`ogr_core.hydraulic.excess_pore_pressure.excess_at`
    reads a distributed load at the point it is asked, and a line load as
    its force over the slice's width. The slice's weight carries since this
    version the mean of the distributed loads over its top, and Skempton's
    Delta u = B * Delta sigma_v (1954) has to read the Delta sigma_v the
    column carries: with B = 1 an undrained load leaves sigma'_v where it
    was, on the slice a load edge crosses too. Zero, exactly, on a slice
    with no end of a load strictly inside it, where the mean and the
    midpoint agree."""
    b_bar = float(getattr(mat, "b_bar", 0.0) or 0.0) if mat is not None else 0.0
    if b_bar <= 0.0 or dx <= 0.0:
        return 0.0
    x_left, x_right = xc - 0.5 * dx, xc + 0.5 * dx
    loads = [ld for ld in getattr(project, "distributed_loads", None) or []
             if getattr(ld, "creates_excess_pore_pressure", False)]
    if not any(x_left < x < x_right for ld in loads
               for x in (ld.start.x, ld.end.x)):
        return 0.0
    ids = {ld.id for ld in loads}
    mean = {ld.id: f / dx for ld, f in surface_load_on(project, x_left, x_right)
            if ld.id in ids}
    mid = {ld.id: q for ld, q in _surface_pressures_at(project, xc)
           if ld.id in ids}
    total = 0.0
    # v0.1.568 -- summed in the project's order of its loads. Iterating the
    # set of ids took the order of their hashes, which for strings changes
    # from process to process: a pool worker and the serial run could add
    # the same terms in a different order and differ in the last bit.
    for lid in dict.fromkeys(ld.id for ld in loads):
        dq = mean.get(lid, 0.0) - mid.get(lid, 0.0)
        if load_factors:
            dq *= load_factors.get(lid, 1.0)
        total += dq
    return b_bar * total


def _contact_strength(s: Slice, mat: Material) -> float:
    """The shear strength ``mat`` offers the base of ``s`` at the base's
    static Fellenius effective stress, max(0, W cos α − u·l)/l with W the
    slice's whole vertical load (soil, loads and ponded water, no seismic
    coefficient), read through ``local_c_phi`` with the slice's own context:
    τ = c + σ′·tan φ (the estimate the moment and force methods start from;
    Fellenius 1936). The same σ′ for every method, so the material a base
    gets does not depend on who analyses it."""
    from ogr_core.materials.strength_model import local_c_phi
    length = max(s.base_length, 1e-9)
    sigma = max(0.0, (s.weight + s.water_weight) * math.cos(s.base_angle)
                - s.pore_pressure * s.base_length) / length
    c, tan_phi = local_c_phi(s, mat, sigma)
    return c + sigma * tan_phi


def _weaker_on_contact(project: Project, sl: Slice, lower: Material,
                       top_y_mid: float, u_cutoff, line_shares,
                       aniso_by_material, joints_by_material
                       ) -> Optional[Slice]:
    """v0.1.462 (D447) -- the slice whose base runs along the contact
    between ``sl.material`` (above) and ``lower``, with the WEAKER of the
    two (``BASE_ON_CONTACT``).

    The candidate below is the same slice read with ``lower``: its water
    (``water_material``, the pore pressure, the unsaturated policy and the
    excess of the loads, through ``_base_pore_pressure``), its bedding and
    joint orientations, and the top of its layer, which is the contact the
    base runs on. Weight and loads do not depend on the base material and
    are the same. The weaker is the one with the lower
    :func:`_contact_strength`; a tie keeps the one above, as before.

    None when the water surface of the lower material does not reach the
    base: the surface is refused, as it is (v0.1.96) when the water of the
    base's own material does not reach it. Keeping the one above would be a
    default that cannot be told from a measurement (owner's decision,
    2026-11-16)."""
    xc, alpha = sl.x_centre, sl.base_angle
    base_y_mid = sl.base_y_mid
    wmat = water_material(project, lower, alpha)
    if not water_surface_defined_at(project, wmat, xc):
        return None
    u, u_raw, c_suction = _base_pore_pressure(
        project, wmat, xc, base_y_mid, top_y_mid, sl.width, u_cutoff,
        weight_material=lower if wmat is not lower else None,
        line_shares=line_shares)
    bedding = None
    if aniso_by_material:
        pl = aniso_by_material.get(getattr(lower, "id", None))
        if pl is not None:
            bedding = _bedding_angle(pl, xc, base_y_mid)
    angles = (surface_angles_at(joints_by_material.get(
        getattr(lower, "id", None), {}), xc, base_y_mid)
        if joints_by_material else None)
    below = replace(sl, material=lower, pore_pressure=u,
                    raw_pore_pressure=u_raw, suction_cohesion=c_suction,
                    excess_pore_pressure=recorded_excess(
                        project, wmat, u, u_raw, u_cutoff),
                    bedding_angle_deg=bedding, surface_angles=angles,
                    layer_top_y=base_y_mid,
                    water_material=wmat if wmat is not lower else None)
    if _contact_strength(below, lower) < _contact_strength(sl, sl.material):
        return below
    return sl


def reads_the_weight(project: Project, material) -> bool:
    """Whether the pore pressure of ``material`` reads the weight of the
    soil or the loads above it: Ru, or the excess of B-bar loading (v0.1.244,
    D226c)."""
    from ogr_core.materials import PorePressureType
    if material is None:
        return False
    ppt = getattr(material, "pore_pressure", None)
    if ppt == PorePressureType.RU_COEFFICIENT:
        return True
    return (excess_is_enabled(project)
            and float(getattr(material, "b_bar", 0.0) or 0.0) > 0.0)


def negative_pore_pressure_cutoff(project) -> Optional[float]:
    """The project's cap on matric suction, or None when there is none.

    Defensive on purpose: a project built in a test without full settings
    gets the documented default, which is no cap at all.
    """
    try:
        v = project.settings.groundwater.negative_pore_pressure_cutoff
    except AttributeError:
        return None
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return abs(v) if math.isfinite(v) else None


def apply_unsaturated_policy(u: float, material,
                             cutoff: Optional[float] = None
                             ) -> tuple[float, float]:
    """Apply the extended Mohr-Coulomb treatment of matric suction.

    A seepage analysis returns NEGATIVE pore pressures above the water
    table (matric suction). Feeding them straight into the effective
    stress would credit the full saturated friction angle to the suction
    all the way up, which overestimates strength. The reference instead
    uses the extended Mohr-Coulomb envelope of Fredlund et al. (1978),
    controlled by two per-material parameters:

        phi_b            unsaturated shear strength angle
        air_entry_value  suction below which the soil is still
                         effectively saturated

    giving a BILINEAR envelope:

        u >= 0                  ->  u unchanged, no extra cohesion
        0 < suction <= AEV      ->  u unchanged (saturated phi' governs)
        suction > AEV           ->  u capped at -AEV, and the excess
                                    suction contributes an extra
                                    cohesion (suction - AEV)*tan(phi_b)

    With the defaults phi_b = 0 and AEV = 0 (the reference defaults) any
    negative pore pressure is clamped to zero and contributes nothing:
    exactly the conservative "truncate u at 0" behaviour, obtained as a
    special case rather than as a separate switch.

    ``cutoff`` is the project's **negative pore pressure cutoff**: the
    largest suction allowed to reach the strength calculation, applied
    BEFORE the envelope because what it bounds is the pressure, not the
    cohesion derived from it. ``None`` means no limit, which is the
    reference default and what this function did until v0.1.125 — and
    also the reason it exists: with no limit, a slope that has drained
    for a long time develops suction all the way to the crest, and
    ``(suction - AEV)*tan(phi_b)`` then hands it a cohesion that no
    laboratory ever measured.

    Returns ``(u_effective, extra_cohesion)``.
    """
    if u >= 0.0 or material is None:
        return u, 0.0
    if cutoff is not None:
        # The reference states it takes the negative of the absolute
        # value, so the sign the user typed cannot change the meaning.
        u = max(u, -abs(float(cutoff)))
    suction = -u
    aev = max(getattr(material, "air_entry_value", 0.0) or 0.0, 0.0)
    if suction <= aev:
        # Still effectively saturated: the real negative u is kept and
        # the saturated friction angle credits the suction.
        return u, 0.0
    phi_b = getattr(material, "phi_b", 0.0) or 0.0
    extra_c = (suction - aev) * math.tan(math.radians(phi_b))
    return -aev, max(0.0, extra_c)


def _reverse_curvature_mode(project: Project) -> str:
    """Which treatment the project asks for on reverse-curvature circles.

    Defensive on purpose: a project built in a test without full settings
    gets the documented default, which is to create the tension crack.
    """
    try:
        on = project.settings.search.create_tension_crack_reverse_curvature
    except AttributeError:
        return "tension_crack"
    return "tension_crack" if on else "discard"


def tension_crack_boundary(project: Project):
    """The project's Tension Crack boundary, or None.

    Only one can exist by construction (the interface disables *Add
    Tension Crack* once there is one), but the engine has never enforced
    it, so the first is taken and the rest ignored — the same rule the
    code has followed since v0.1.7.
    """
    for b in project.boundaries:
        if b.btype == BoundaryType.TENSION_CRACK:
            return b
    return None


#: v0.1.208 (D189) — a crest ON the crack line keeps its wall.
#:
#: A surface the crack has truncated ends exactly on the crack line, and the
#: wall the truncation left travels on the object as ``tension_crack_wall``.
#: Two paths hand that same mass back WITHOUT the object: a named mass —
#: ``x_left``/``x_right`` set by the caller, which is how a mass other than
#: the critical one is asked about — and a polyline rebuilt from its
#: dictionary, since ``to_dict`` does not carry the wall. Their crest sits
#: ON the line, which the rule below reads as "not inside the zone" — the
#: reading that keeps a second pass from cutting again — so the mass kept
#: its geometry and lost its water thrust. Measured on the phi = 0 slope of
#: ``test_tension_crack_truncation_v1109.py`` with the crack filled: 0.99782
#: with the wall, 1.07140 without it, on the same slices; on ACADS 1(b)
#: 1.59563 against 1.67246; on a rebuilt polyline 0.97496 against 1.05350.
#:
#: The wall belongs to the MASS, not to how the mass was handed over. A crest
#: within the model's geometric tolerance of the crack line
#: (:func:`_model_grid_tol`, 1e-6 of the model diagonal, the length below
#: which this model's geometry is not resolved) is the end of a mass the
#: crack truncated, and gets the wall at the crest — from the crack line up
#: to the ground — without being cut again. Further below the line than that
#: it is a different mass and still gets nothing: the discontinuity of the
#: crack model stays, but at the scale of the model and not at zero. A wall
#: no taller than that tolerance is not a wall, and none is recorded.
#:
#: Read at call time by :func:`apply_tension_crack_truncation`. Off, a crest
#: on the line gets no wall, as in v0.1.207.
CRACK_WALL_ON_LINE = True


def _wall_is_the_models(project: Project, tc, ground: Polyline,
                        wall) -> bool:
    """Whether ``wall`` is the wall the CURRENT model puts at its abscissa.

    v0.1.240 (D90). A tension-crack wall is a derived quantity: it is the
    vertical face of the mass at the crest, from the crack line up to the
    ground, and the water in the crack pushes on it with Terzaghi's
    ½·γw·h² (Duncan, Wright and Brandon 2014, *Soil Strength and Slope
    Stability*, 2nd ed., §14.3.2). Both ends depend on the model as it is
    NOW — the crack boundary and the ground — and not on the model the
    surface was first sliced against. That is also why the wall is not
    serialised with the surface: stored, it would be redundant while the
    model is unchanged (the round trip already deduces it again, see
    :data:`CRACK_WALL_ON_LINE`) and false once it changes.

    Its base has to be on the crack line and its top on the ground at its
    abscissa, both to the model's geometric tolerance
    (:func:`_model_grid_tol`): on an unchanged model the same arithmetic
    gives the same numbers, so a wall left by this very model always
    passes.
    """
    x, y_bottom, y_top = wall
    y_crack = _interp_y_on_polyline(tc.polyline, x)
    y_ground = envelope_y_at(ground, x)
    if y_crack is None or y_ground is None:
        return False
    eps = _model_grid_tol(project)
    return abs(y_bottom - y_crack) <= eps and abs(y_top - y_ground) <= eps


def apply_tension_crack_truncation(
    project: Project,
    surface: SurfaceProtocol,
    ground: Polyline,
    x_left: float,
    x_right: float,
):
    """Truncate ``surface`` where it meets the Tension Crack boundary.

    Returns ``(x_l, x_r)`` for the surface as it must be analysed, or
    ``None`` to DISCARD it. The wall it leaves is recorded on the surface
    as ``tension_crack_wall`` and appended to ``tension_cracks`` so the
    canvas draws it.

    What a tension crack does
    -------------------------
    A tension crack terminates the slip surface: the soil above the crack
    cannot carry tension, so no shear resistance may be counted along it.
    Where the surface reaches the crack boundary the failure mass is
    closed by a VERTICAL wall running up to the ground surface, and the
    soil between that wall and the arc keeps every bit of its weight —
    it is driving weight with no base of its own. This is the treatment
    described by Duncan & Wright (2005), *Soil Strength and Slope
    Stability*, chapter 14, and the one the classical formulations assume
    when they shorten the arc and leave the wedge in the weight.

    Three rules, and each has a source
    ----------------------------------
    * **Only the crest end is truncated.** The crack forms at the head of
      the slide, where the interslice forces go into tension; the toe is
      in compression. Soil in the crack zone at the TOE end therefore
      keeps its strength. (Measured: on ACADS 1(b) five of twenty-five
      slices have their base inside the crack zone on the toe side, and
      the published factor is only reproduced with them resisting.)
    * **The crest must be inside the crack zone** to be cut — which is
      also what makes this idempotent, since after truncation the crest
      sits ON the crack line rather than above it. On the line it is not
      cut again; since v0.1.208 it only gets back the wall it had.
    * **The first crossing from the crest wins** when the surface enters
      and leaves the zone more than once.

    A surface whose crest is inside the zone and which never reaches the
    crack boundary lies ENTIRELY inside a region that cannot resist. It
    is discarded rather than answered: a factor of safety computed on it
    would be arithmetic about a mechanism that has no shear surface. The
    reference reports the same case as its own error code.

    v0.1.208 (D189) — a crest that arrives ON the crack line, within the
    model's geometric tolerance, is the end of a mass the crack already
    truncated. It is not cut again, but its wall is recorded at the crest,
    so the water in the crack pushes on it exactly as it pushes on the mass
    the truncation produced (Duncan & Wright 2005, ch. 14; the thrust is
    Terzaghi's ½γw·h², see :func:`_apply_tension_crack`). See
    :data:`CRACK_WALL_ON_LINE`.
    """
    from .failure_direction import crest_end_is_on_the_right

    def _remember(wall) -> None:
        """Record the wall, defensively.

        ``SurfaceProtocol`` is a protocol, not a base class, so a caller
        may hand in something of its own that has no such field — the
        same reason ``_reverse_curvature_mode`` is written defensively.
        Nothing downstream needs the wall except the water thrust, and a
        surface that cannot carry one cannot be pushed on either.
        """
        try:
            surface.tension_crack_wall = wall
        except AttributeError:  # pragma: no cover - foreign surface type
            pass

    tc = tension_crack_boundary(project)
    if tc is None or len(tc.polyline.vertices) < 2:
        # Cleared, not merely skipped: the same surface object may have
        # been analysed against a project that HAD a crack, and a wall
        # left behind would push on a mass that has none.
        _remember(None)
        return (x_left, x_right)

    crest_right = crest_end_is_on_the_right(project, ground, x_left, x_right)
    x_crest = x_right if crest_right else x_left

    # Already truncated at this very end — the search resolves its own
    # chords and cuts them before the slicer ever sees them, and a caller
    # may hand the same surface back for a second pass. Re-entering must
    # neither cut again nor forget the wall it cut last time.
    #
    # v0.1.240 (D90) — but only a wall that is still THIS model's. The wall
    # is derived — the crack line and the ground at the crest of the mass —
    # and until this version a wall the object carried was trusted on its
    # abscissa alone, so a surface sliced against one model and handed back
    # after the crack or the ground was edited kept the old wall and the
    # old thrust. Measured on the phi = 0 slope of
    # ``test_tension_crack_truncation_v1109`` with the crack filled: the
    # crack lowered from 34 to 32, the dragged wall gave 0.975074 against
    # 0.963586 for the same polyline evaluated anew (+1.19 %); the upper
    # flat raised from 40 to 41, 0.903066 against 0.881964 (+2.39 %); both
    # on the unsafe side, through the public ``slice_surface``. A wall that
    # is no longer the model's is forgotten, also from the drawing, and the
    # rule below decides as for any surface. On an unchanged model it is
    # kept, as before, to the last bit.
    prev = getattr(surface, "tension_crack_wall", None)
    if prev is not None and abs(prev[0] - x_crest) <= 1e-9 * max(
            x_right - x_left, 1.0):
        if _wall_is_the_models(project, tc, ground, prev):
            return (x_left, x_right)
    if prev is not None:
        try:
            surface.tension_cracks.remove(tuple(prev))
        except (AttributeError, ValueError):   # not drawn, or no channel
            pass
    _remember(None)

    # Is the crest of the SURFACE inside the crack zone? The zone is the
    # region above the crack boundary; outside the boundary's own x range
    # there is no zone at all, and ``_interp_y_on_polyline`` says so by
    # returning None.
    y_crack_at_crest = _interp_y_on_polyline(tc.polyline, x_crest)
    if y_crack_at_crest is None:
        return (x_left, x_right)
    y_surface_at_crest = surface.base_y_at(x_crest)
    if y_surface_at_crest is None:
        return (x_left, x_right)
    # Tolerance relative to the surface's own extent, which is the length
    # scale this question has — so the same slope answers it the same way
    # in millimetres and in metres. A crest sitting ON the line is NOT
    # inside the zone, and that is what stops a second pass from
    # truncating an already-truncated surface.
    tol = 1e-9 * max(x_right - x_left, 1.0)
    if y_surface_at_crest <= y_crack_at_crest + tol:
        # Not inside the zone — but ON the line is the end of a mass the
        # crack truncated, and that mass has a wall (CRACK_WALL_ON_LINE).
        # A crest further below the line than the model resolves is another
        # mass and keeps nothing.
        if CRACK_WALL_ON_LINE:
            eps = _model_grid_tol(project)
            y_top = envelope_y_at(ground, x_crest)
            if (y_surface_at_crest >= y_crack_at_crest - eps
                    and y_top is not None
                    and y_top - y_crack_at_crest > eps):
                wall = (x_crest, y_crack_at_crest, y_top)
                _remember(wall)
                # A polyline rebuilt from its dictionary brings the drawn
                # wall back in ``tension_cracks`` without the object, so
                # the same tuple may already be there.
                try:
                    if wall not in surface.tension_cracks:
                        surface.tension_cracks.append(wall)
                except (AttributeError, TypeError):  # no drawing channel
                    pass
        return (x_left, x_right)

    crossings = _surface_crossings(surface, tc.polyline, x_left, x_right)
    if not crossings:
        # Entirely within the tension crack zone.
        return None
    x_wall = max(crossings) if crest_right else min(crossings)
    if abs(x_wall - (x_left if crest_right else x_right)) < 1e-9 * max(
            x_right - x_left, 1.0):
        # Truncating would leave no mass at all.
        return None

    y_bottom = _interp_y_on_polyline(tc.polyline, x_wall)
    y_top = envelope_y_at(ground, x_wall)
    if y_bottom is None or y_top is None or y_top <= y_bottom:
        return (x_left, x_right)

    wall = (x_wall, y_bottom, y_top)
    _remember(wall)
    try:
        surface.tension_cracks.append(wall)
    except AttributeError:      # a surface type without the channel
        pass

    if crest_right:
        return (x_left, x_wall)
    return (x_wall, x_right)


def _truncate_polyline_surface(surface, x_l: float, x_r: float) -> None:
    """Cut a non-circular slip surface down to ``[x_l, x_r]``, in place.

    The vertices outside the range go, and the exact cut point is added
    so the polyline still ends where the tension crack does — dropping
    the vertices alone would leave the end at the last SURVIVING vertex,
    short of the crack by up to one segment.
    """
    verts = surface.polyline.vertices
    y_l = surface.base_y_at(x_l)
    y_r = surface.base_y_at(x_r)
    if y_l is None or y_r is None:
        return
    kept = [v for v in verts if x_l < v.x < x_r]
    surface.polyline.vertices = (
        [Vertex(x_l, y_l)] + kept + [Vertex(x_r, y_r)])


def slice_surface(
    project: Project,
    surface: SurfaceProtocol,
    num_slices: int = 50,
    *,
    reasons: Optional[list] = None,
    base_on_contact: Optional[str] = None,
    cuts: Optional[Sequence[float]] = None,
) -> Optional[Slices]:
    """Build the list of slices for a given slip surface.

    v0.1.462 (D447) -- ``base_on_contact`` overrides ``BASE_ON_CONTACT`` for
    this call (one of ``BASE_ON_CONTACT_RULES``); None reads the switch.

    v0.1.463 (D357) -- ``cuts``, the abscissas of the slice boundaries
    from the left end of the resolved surface to its right end, replaces
    the slicer's own (``num_slices`` is then not read) and lifts the
    minimum of three slices: Sarma's wedges ask for one vertical column
    standing on the base of each wedge, and a mass of two wedges has two.
    Its ends must be the surface's, to the model's tolerance, and it must
    increase; a call that breaks that is a ValueError. None, the slicer's
    cuts, bit for bit.

    Returns None if the surface does not intersect the ground twice, the
    failure mass is degenerate, or — since v0.1.109 — the surface lies
    entirely inside a Tension Crack zone and so has no shear plane to
    write an equilibrium on.

    v0.1.143 — and if a slice base falls outside the soil, where there is
    no material to give it strength. ``reasons``, when a list is passed,
    collects why: it is the only way for a caller to tell that refusal
    apart from the others above, which it has to do because they call for
    opposite remedies. No module-level state is used for this on purpose —
    a counter surviving between analyses is the leak rule 5 exists for.

    v0.1.151 — ``reasons`` now carries what the slicer had to DECIDE, and
    a refusal is only one kind of that. ``TOUCHED_MODEL_EDGE`` is reported
    on a surface that is returned, not refused: a slice base sat on the
    edge of the model and a tolerance ruled it inside. Callers test for
    the reason they care about — ``REFUSED_OUTSIDE_MODEL`` is still the
    only one that means the surface is gone — so a second string is inert
    for anything that does not look for it.

    The surface is resolved onto the mass that is actually analysed
    before slicing: ground crossings, reverse curvature, and the user's
    tension crack. It is left carrying that resolution, because a drawing
    of the untruncated surface next to the number of the truncated one
    would be a picture of a different problem.
    """
    external = project.external_boundary()
    if external is None:
        return None

    # For circles, compute ground intersections if not cached.
    #
    # v0.1.111 — and for COMPOSITE surfaces, which are resolved the same
    # way: their endpoints are ground crossings of the arc they were built
    # from, the search hands them over already resolved, and a tension
    # crack truncates them by moving an abscissa exactly as it does on a
    # circle. What they must NOT take is the polyline branch below, which
    # would try to cut a ``.polyline`` they do not have.
    # v0.1.121 — a WEAK-LAYER surface joins the two that arrive already
    # resolved. Its endpoints come from the surface it was clipped from,
    # and the tension crack that may have moved them ran BEFORE the
    # clipping: what it must not take is the polyline branch below, which
    # would try to cut a .polyline it does not have.
    if isinstance(surface, (SlipCircle, CompositeSurface, WeakLayerSurface)):
        ground = _ground_surface_from_external(external)
        if surface.x_left is None or surface.x_right is None:
            if surface.intersect_with_ground(ground) is None:
                return None
            # v0.1.82 — reverse curvature. Until now
            # ``create_tension_crack_reverse_curvature`` was stored in the
            # project, edited in the dialog and read by nobody, so a circle
            # whose entry point sits above its own centre was sliced from
            # the true ground crossing while its base was drawn on the
            # LOWER arc, metres below the ground. On the reference model
            # 522 of 4851 grid circles (16 %) were affected, and one of
            # them came out 31 % high. Applied only on a fresh
            # intersection so a cached (x_left, x_right) is never
            # re-cracked.
            if not surface.apply_reverse_curvature(
                    ground, mode=_reverse_curvature_mode(project)):
                return None
        # v0.1.109 — the user's Tension Crack boundary. UNLIKE reverse
        # curvature this runs whether or not the endpoints were cached,
        # because a cached pair is not evidence that anything truncated
        # it: a search hands over chords it resolved itself, and so does
        # any caller that picked a mass by hand. Applying it only on a
        # fresh resolution left verification problem 27 untruncated while
        # problem 2 worked, which is the least useful kind of bug.
        # ``apply_tension_crack_truncation`` recognises its own work, so a
        # second pass over an already-cut surface changes nothing.
        _lim = apply_tension_crack_truncation(
            project, surface, ground, surface.x_left, surface.x_right)
        if _lim is None:
            return None
        surface.x_left, surface.x_right = _lim
        x_l, x_r = surface.x_left, surface.x_right
    else:
        ground = _ground_surface_from_external(external)
        x_l, x_r = surface.x_range()
        if x_l is None or x_r is None or x_r - x_l < 1e-6:
            return None
        # A polyline carries no cached endpoints, so the truncation is
        # applied to the polyline ITSELF. That keeps ``x_range`` the one
        # source of truth, makes a second pass a no-op, and — the reason
        # it is done here rather than locally — leaves the drawn surface
        # and the computed number describing the same mass.
        _lim = apply_tension_crack_truncation(
            project, surface, ground, x_l, x_r)
        if _lim is None:
            return None
        if _lim != (x_l, x_r):
            _truncate_polyline_surface(surface, *_lim)
        x_l, x_r = surface.x_range()

    if x_l is None or x_r is None or x_r - x_l < 1e-6:
        return None

    grid_tol = _model_grid_tol(project)
    # v0.1.462 (D447) -- the rule for a base that runs along a contact.
    contact_rule = (BASE_ON_CONTACT if base_on_contact is None
                    else base_on_contact)
    if contact_rule not in BASE_ON_CONTACT_RULES:
        raise ValueError("base_on_contact must be one of %s, not %r"
                         % (BASE_ON_CONTACT_RULES, contact_rule))
    bounds = (_slice_boundaries(project, surface, x_l, x_r, num_slices)
              if cuts is None else _given_cuts(cuts, x_l, x_r, grid_tol))
    if bounds is None:
        # More mandatory cuts than slices to spend: the reference reports
        # this as an error and asks for more slices, and so do we, rather
        # than silently dropping layer crossings.
        return None
    # A mean slice narrower than a ten-thousandth of the model is a
    # numerical hazard, not a finer answer. Relative to the failure width,
    # so the check reads the same whatever the units of the model.
    if (x_r - x_l) / max(len(bounds) - 1, 1) < 1e-4 * (x_r - x_l):
        return None

    result = Slices()

    # v0.1.125 — the project's negative pore pressure cutoff, read ONCE
    # for the same reason as the line below: it cannot change while a
    # surface is being sliced, and a per-slice lookup would ask the same
    # question a thousand times per surface.
    _u_cutoff = negative_pore_pressure_cutoff(project)

    # v0.1.120 — asked ONCE, of the project, not once per slice: whether
    # any material's strength model reads the distance to the slope face.
    wants_slope_distance = any(
        getattr(getattr(m, "strength", None), "NEEDS_SLOPE_DISTANCE", False)
        for m in project.materials)

    # v0.1.126 — the anisotropic surfaces the materials of THIS project
    # point at, resolved once. Not once per slice: the lookup walks the
    # boundary list, and the mapping cannot change while a surface is
    # being sliced. Empty for every model that has none, which is all of
    # them until somebody draws one, so the cost is one ``any()``.
    aniso_by_material = _anisotropic_surfaces(project)
    # v0.1.249 (D231b) -- and the surfaces of the joints of "Angle or
    # Surface" materials, once per call; empty without any.
    from ogr_core.geometry.anisotropic_surface import joint_surfaces
    joints_by_material = joint_surfaces(project)

    # v0.1.121 — the stretches where a weak layer IS the surface, resolved to
    # materials once instead of once per slice. Empty for every surface that
    # no joint clips, which is every surface of every model without weak
    # layers: the loop below then pays one truth test per slice.
    #
    # A stretch whose layer has no material assigned is dropped rather than
    # given a null one. The layer still shapes the surface — that is geometry,
    # and the user drew it — but a base with no material would take the
    # fallback material of the project without a word, and a joint silently
    # made of the surrounding soil is worse than one that was never there.
    # ``weak_layer_model_warnings`` says so once, at the start of the run.
    weak_spans: tuple = ()
    if isinstance(surface, WeakLayerSurface):
        weak_spans = tuple(
            (a, b, project.material_by_id(band.material_id), band.boundary_id)
            for a, b, band in surface.spans()
            if band.material_id
            and project.material_by_id(band.material_id) is not None
        )

    # v0.1.100 — THE SLICER BUILDS ONE SLICE PER INTERVAL, OR NONE AT ALL.
    #
    # Every branch below that used to ``continue`` now abandons the surface.
    # Skipping one interval does not produce a coarser answer, it produces an
    # answer for a DIFFERENT, shorter surface, and says nothing about it —
    # which is anomaly A23-1: on the reference circle of verification problem
    # 23 the last slice was dropped for a one-ulp geometric round-off and
    # Bishop came out at 0.897 against a published 1.192, with the deficit
    # shrinking only as 1/sqrt(n) so that refining looked like convergence.
    # The precedent is right above: ``_slice_boundaries`` returning None
    # already discards the surface rather than swallow a layer crossing.
    #
    # The last boundary is the last index of ``bounds``, needed below to tell
    # the two chord ENDS from the interior cuts.
    last_i = len(bounds) - 2

    # v0.1.459 (D427) -- the tolerance a load on the edge of a slice is
    # judged with (``edge_share``): the model's own, but never over a quarter
    # of the narrowest slice, so the bands of a slice's two edges never
    # overlap and a load counts once even on slices narrower than the
    # model's resolution (a 4 m wedge in 500 slices of a 20 km model carried
    # a load twice). On any ordinary slicing it is ``grid_tol``, bit for bit.
    share_tol = min(grid_tol, 0.25 * min(b - a for a, b in
                                         zip(bounds[:-1], bounds[1:])))

    # Overshoot tolerance, RELATIVE to the failure width, replacing an
    # absolute 1e-4 that meant something different in millimetres and in
    # metres. Sized to the same order that absolute value had on the models
    # it was chosen for, because what it forgives is unchanged: root-finding
    # round-off, "a few 1e-6" by the v0.1.18 note.
    tol = ABOVE_GROUND_REL * (x_r - x_l)

    # Whether the two extreme boundaries can be clamped without asking. On a
    # CIRCLE they can: ``candidate_chords`` returns crossings of the arc with
    # the ground, so the base is the ground there by construction and any
    # difference is the root-finder's own error — which a vertical tangent
    # multiplies by dy/dx, 1600 on the problem-23 circle, so no tolerance on
    # y survives it. A polyline's endpoints are just its first and last
    # vertices and carry no such guarantee, so they stay judged.
    ends_are_ground_crossings = isinstance(
        surface, (SlipCircle, CompositeSurface))
    # v0.1.258 (D244) — whose ends the below-ground rule may not judge: a
    # circle's and a composite's, and those of a weak-layer surface on a
    # circular or composite base, which keeps the ends of the mass it
    # clipped. They are ground crossings, and the root-finder's error at a
    # steep end is no burial. Kept apart from the flag above on purpose:
    # that one also decides the clamp of an end ABOVE the ground, which this
    # version does not change.
    _base = getattr(surface, "base", None)
    ends_on_crossings = ends_are_ground_crossings or isinstance(
        _base, (SlipCircle, CompositeSurface))
    # v0.1.545 (D469) -- the ground's vertices, once per surface, for the
    # ponded water of a slice whose top holds one (``_apply_ponded_water``):
    # a bisection per slice finds them.
    _ground_pts = [(v.x, v.y) for v in ground.vertices]
    _ground_xs = [x for x, _y in _ground_pts]

    for i, (xl, xr) in enumerate(zip(bounds[:-1], bounds[1:])):
        dx = xr - xl
        if dx <= 0.0:
            return None
        xc = 0.5 * (xl + xr)

        y_base_l = surface.base_y_at(xl)
        y_base_r = surface.base_y_at(xr)
        if y_base_l is None or y_base_r is None:
            # v0.1.458 (D407) -- a guard. Every boundary lies in [x_l, x_r]
            # since the last one is x_r, so this takes a surface that does not
            # answer at its own ends: a circle carrying an ``x_left`` or
            # ``x_right`` off its arc, which only a script or a hand-edited
            # file gives it (``to_dict`` and ``from_dict`` keep the ends
            # exact). A census of 122 357 slicings in the 64 test files of
            # slicing, searches and surfaces found none (the same probe on
            # v0.1.457 caught the 25-slice plane), so, by the owner's
            # decision, it has no reason of its own.
            return None

        # v0.1.114 — one-sided, and it has to be. A slice corner landing
        # exactly on a step of the envelope — the foot of a wall, where the
        # bench in front and the crest behind share an abscissa — must take
        # the branch this slice's own body sits on: the right-hand branch at
        # its left corner and the left-hand branch at its right one. Asking
        # for "the ground at that x" answers with the crest for both, and
        # the slice in front of the wall then reports 20 ft of soil that is
        # not above it. ``side=0`` is the fallback at the two ends of the
        # profile, where one of the branches does not exist.
        y_top_l = envelope_y_at(ground, xl, side=1)
        if y_top_l is None:
            y_top_l = envelope_y_at(ground, xl)
        y_top_r = envelope_y_at(ground, xr, side=-1)
        if y_top_r is None:
            y_top_r = envelope_y_at(ground, xr)
        if y_top_l is None or y_top_r is None:
            return None

        # v0.1.18 — at the slip-surface endpoints the circular arc can
        # sit a few 1e-6 ABOVE the ground purely from root-finding
        # round-off. Clamp the base to the ground there instead of
        # dropping the slice; dropping it lost the first/last slice and
        # produced 24 slices where the reference builds 25, biasing the FoS by
        # ~1%.
        #
        # v0.1.100 — on a circle the two ENDS are not a tolerance question
        # at all; see ``ends_are_ground_crossings`` above. Everything else
        # is judged, against a tolerance relative to the model.
        if y_base_l > y_top_l:
            if ((i == 0 and ends_are_ground_crossings)
                    or y_base_l - y_top_l <= tol):
                y_base_l = y_top_l
            else:
                if reasons is not None:
                    if i == 0:
                        if END_ON_GROUND:
                            reasons.append(REFUSED_END_ABOVE_GROUND)
                    else:
                        # v0.1.259 (D256) — an interior corner.
                        reasons.append(REFUSED_BASE_ABOVE_GROUND)
                return None
        if y_base_r > y_top_r:
            if ((i == last_i and ends_are_ground_crossings)
                    or y_base_r - y_top_r <= tol):
                y_base_r = y_top_r
            else:
                if reasons is not None:
                    if i == last_i:
                        if END_ON_GROUND:
                            reasons.append(REFUSED_END_ABOVE_GROUND)
                    else:
                        # v0.1.259 (D256) — an interior corner.
                        reasons.append(REFUSED_BASE_ABOVE_GROUND)
                return None
        # v0.1.258 (D244) — and BELOW it. Only at the two ends of a
        # polyline, which nothing else places on the ground (a circle's are
        # crossings by construction), and never at an end a tension crack
        # truncated, which is below the ground on purpose. Within its
        # tolerance (``END_BELOW_GROUND_REL``) nothing is touched, so a
        # polyline whose ends are on the ground is sliced bit for bit as
        # before.
        if END_ON_GROUND and not ends_on_crossings:
            ends = []
            if i == 0:
                ends.append((xl, y_base_l))
            if i == last_i:
                ends.append((xr, y_base_r))
            for x_end, y_end in ends:
                low = _ground_low_at(ground, x_end)
                below_tol = END_BELOW_GROUND_REL * (x_r - x_l)
                if (low is not None and low - y_end > below_tol
                        and not _end_is_a_crack(surface, x_end, tol)
                        and not _end_on_crack_line(project, x_end, y_end,
                                                   below_tol)):
                    if reasons is not None:
                        reasons.append(REFUSED_END_BELOW_GROUND)
                    return None

        # v0.1.100 — THE BASE OF A SLICE IS THE CHORD between its two
        # endpoints, not the tangent at its midpoint.
        #
        # Both the derivation of Bishop (1955) and those of the other eight
        # methods treat a slice base as a STRAIGHT segment, and write its
        # horizontal projection as ``b = l·cos α``. Taking α from the
        # tangent at the midpoint and then l from ``b/cos α`` satisfies that
        # identity too, but it measures the arc with a secant of the
        # midpoint slope, and where the arc turns quickly inside one slice
        # that secant is far too short: at a vertical tangent it converges
        # to 1/sqrt(2) of the true arc, however fine the slicing.
        #
        # Measured against a CLOSED FORM — a homogeneous phi = 0 slope,
        # where moment equilibrium gives F = c·L_arc·R/M exactly — on a
        # circle whose exit is tangent:
        #
        #     n      midpoint tangent      chord
        #     30        -2.63 %           +1.41 %
        #     120       -1.90 %           +0.20 %
        #     3840      -0.37 %            +0.00 %   (O(1/sqrt(n)) vs O(1/n))
        #
        # And on the two published circles of verification problem 23, with
        # the slice counts of the problem itself:
        #
        #     Bishop   (published 1.192)   30 slices   1.19204   +0.00 %
        #     Ordinary (published 1.370)   30 slices   1.36835   -0.12 %
        #
        # against -4.34 % and -0.75 % with the midpoint tangent. Away from a
        # vertical tangent the two agree to a few 1e-4: on the validated
        # benchmarks the change is -0.014 % (Ej_1 Bishop), -0.018 % (Ej_1
        # Janbu), -0.015 % (Ej_1 Spencer) and -0.043 % (Ej_2 Bishop).
        #
        # It also makes the circular and non-circular paths describe the same
        # base: ``_general_moment_fos`` has taken the chord since v0.1.92.
        dy = y_base_r - y_base_l
        alpha = math.atan2(dy, dx)
        base_len = math.hypot(dx, dy)

        # See ``Slice.weight_arm_ratio``: the chord's own angle is no longer
        # the tangent at ``xc``, so the moment arm is taken from the geometry
        # instead of from the angle.
        #
        # v0.1.111 — asked for a CENTRE rather than for a class. The arm of
        # a vertical force about a point depends only on its abscissa, so
        # ``(xc - centre_x)/R`` is the true normalised arm on every surface
        # that has a centre — including a composite, whose straight
        # stretches are no exception. Answering ``sin(alpha)`` there would
        # write a number into the slice that is not the arm of anything.
        _centre_x = getattr(surface, "centre_x", None)
        _radius = getattr(surface, "radius", 0.0) or 0.0
        if _centre_x is not None and _radius > 0.0:
            arm_ratio = (xc - _centre_x) / _radius
        else:
            arm_ratio = math.sin(alpha)

        # Material at the base midpoint. This one stays a single query:
        # the base is where the shear strength and the pore pressure are
        # evaluated, and both belong to the material the base cuts.
        base_y_mid = 0.5 * (y_base_l + y_base_r)
        top_y_mid = 0.5 * (y_top_l + y_top_r)
        # Three queries, in order, and the reason each of them exists is
        # in ``_base_material``. The last one may report
        # ``TOUCHED_MODEL_EDGE`` into ``reasons`` — which is NOT a refusal,
        # and the caller has to tell the two apart.
        # v0.1.462 (D447) -- and the material just below, if the base may
        # run along a contact; decided once the slice exists (see below).
        _contact: Optional[list] = [] if contact_rule == "weaker" else None
        mat = _base_material(project, xc, base_y_mid, grid_tol, reasons,
                             contact=_contact)

        # v0.1.143 — no soil at the base is a REFUSAL, not a default.
        #
        # The reference discards such a surface and reports it under error
        # code -103, "the slip surface extends past the bottom of the soil
        # region"; the same judgement is already made for a water surface
        # that does not reach this abscissa, eighty lines below, and for
        # the same reason. A partial mass is not a free body, so the
        # surface goes whole rather than the slice.
        #
        # This is deliberately placed BEFORE ``_column_weight``: a slice
        # with no soil at its base must never get as far as being weighed.
        #
        # v0.1.445 (D420) — OGR's own −103 is counted earlier, by the
        # search, of the circles it drops before slicing
        # (``SearchResult.leaves_external``); a refusal here is a piece that
        # reached the slicer past those guards, and keeps its own note
        # (``search.outside_model``). On the reference's two worked examples
        # it never fires, and the census then matches the published −103.
        if mat is None:
            if reasons is not None:
                # v0.1.298 (D298) — a region whose material was deleted is
                # not "outside the model": say which it is. Asked only on
                # a refusal, so it costs nothing on a sound model.
                from ogr_core.project.rules import in_orphan_region
                reasons.append(
                    REFUSED_ORPHAN_MATERIAL
                    if in_orphan_region(project, xc, base_y_mid)
                    else REFUSED_OUTSIDE_MODEL)
            return None

        # v0.1.121 — where the base runs ALONG a weak layer, the strength is
        # the joint's and not the region's. Only the material is swapped, and
        # deliberately not the weight: a joint has no thickness, so there is
        # nothing of it to weigh, and ``_column_weight`` below keeps
        # integrating the column band by band out of the regions the model
        # really has.
        #
        # The pore pressure follows the joint's material too, because
        # ``pore_pressure_at`` is asked with it. That is a decision and not an
        # oversight: a weak layer is declared as a material, with its own
        # water surface and its own Ru, so a joint drained differently from
        # the soil around it is expressible. With the same water surface on
        # both — every model of the verification bank — it changes nothing.
        weak_layer_id = None
        if weak_spans:
            hit = _weak_layer_at(weak_spans, xc)
            if hit is not None:
                mat, weak_layer_id = hit

        # v0.1.96 — the TOP used for the weight is the mean ground
        # elevation over the slice, not the midpoint of the chord joining
        # its two corners. They differ only where a profile vertex falls
        # INSIDE a slice, and there the chord cuts the corner off. See
        # ``_mean_polyline_y``. ``top_y_mid`` itself is left alone: it is
        # the geometric midpoint the rest of the slice reports.
        top_y_w = _mean_polyline_y(ground, xl, xr)
        if top_y_w is None:
            top_y_w = top_y_mid

        # v0.1.63 — the weight comes from integrating the column, so a
        # slice spanning several layers, or straddling the water table,
        # is weighed band by band instead of being classified whole by
        # its base midpoint.
        weight, layer_top_y = _column_weight(
            project, xc, base_y_mid, top_y_w, dx)

        # v0.1.120 — the true distance to the slope is the one measurement
        # here that nothing else needs, and it costs a pass over the whole
        # ground profile. Asked for only when a material's strength model
        # declares it reads it, so a search that does not use it pays
        # nothing at all.
        slope_distance = (
            distance_to_profile(ground, xc, base_y_mid)
            if wants_slope_distance else None)

        # v0.1.126 — the bedding orientation where THIS base sits.
        # v0.1.570 (D488) -- read on the segment of the anisotropic surface
        # straight above or below the base midpoint, not at its closest
        # point; see ``BEDDING_ON_VERTICAL``. The joints of a Generalized
        # Anisotropic material, just below, keep the closest point.
        bedding_angle_deg = None
        if aniso_by_material:
            pl = aniso_by_material.get(getattr(mat, "id", None))
            if pl is not None:
                bedding_angle_deg = _bedding_angle(pl, xc, base_y_mid)
        # v0.1.249 (D231b) -- the orientation of each joint surface at this
        # base, by the same rule.
        surface_angles = (surface_angles_at(
            joints_by_material.get(getattr(mat, "id", None), {}), xc,
            base_y_mid) if joints_by_material else None)

        # v0.1.96 — a water surface that does not reach this abscissa is
        # a REFUSAL, not zero pore pressure. ``pore_pressure_at`` cannot
        # tell the caller which of the two it is returning, so the question
        # is asked separately; the reference discards the whole slip
        # surface in this case and writes an error rather than reporting a
        # dry slope, which is the unsafe side to be wrong on.
        #
        # v0.1.247 (D230) -- asked of the material whose water this base
        # reads, which a Generalized Anisotropic material may hand to the
        # material its range links (``water_material``).
        wmat = water_material(project, mat, alpha)
        if not water_surface_defined_at(project, wmat, xc):
            return None

        # v0.1.459 (D427) -- the line loads this slice carries, each with the
        # part of it the slice carries (``_line_load_shares``): asked once,
        # for the force below and for the excess pore pressure they create
        # here, so the two readers cannot disagree.
        _lines = _line_load_shares(project, xl, xr, y_base_l, y_base_r,
                                   first=i == 0, last=i == last_i,
                                   tol=share_tol, top_left=y_top_l,
                                   top_right=y_top_r)

        # Pore pressure at the midpoint of the base (v0.1.244, D226c: in a
        # function of its own, which a design standard asks again).
        u, u_raw, c_suction = _base_pore_pressure(
            project, wmat, xc, base_y_mid, top_y_mid, dx, _u_cutoff,
            weight_material=mat if wmat is not mat else None,
            line_shares=(_lines if _overburden.LOAD_SHARE_AT_EDGES
                         else None))

        # v0.1.219 (D206) -- the soil alone, before any load joins it: what
        # the seismic coefficients act on. Kept exactly, not rebuilt later as
        # ``weight - loads``, which is not bit for bit the soil weight.
        soil_weight = weight

        if LOAD_BY_STRETCHES:
            # v0.1.565 (D538) -- integrated over the slice's top, see
            # ``surface_load_on``.
            _q_forces = surface_load_on(project, xl, xr)
            q_force = _summed(_q_forces)
            q = q_force / dx if dx > 0.0 else 0.0
            weight += q_force
            _load_parts = [(_load.id, _action_of(_load), _f, 0.0, 0.0)
                           for _load, _f in _q_forces if _f]
        else:
            _q_parts = _surface_pressures_at(project, xc)
            q = _summed(_q_parts)
            weight += q * dx  # add the distributed-load surcharge
            # v0.1.243 (D226b) -- and what each load put there, by itself.
            _load_parts = [(_load.id, _action_of(_load), _p * dx, 0.0, 0.0)
                           for _load, _p in _q_parts if _p]

        # v0.1.75 — line loads. The vertical component joins ``weight``,
        # which is exactly how the distributed surcharge above is
        # treated, so the two kinds of load are consistent with each
        # other: a line load of P kN/m and a distributed load whose
        # integral is P produce the same slice weight. The horizontal
        # component needs a moment arm and goes through the external
        # force channel below, once the slice exists.
        #
        # v0.1.459 (D427) -- each scaled by the part of it this slice carries
        # (``_lines``, above): half on an interior cut, so the two
        # neighbours add up to the load, and all of it on an end. A share
        # of 1 multiplies by 1.0, so a load strictly inside a slice keeps
        # every bit it had.
        _line_forces = [tuple(_c * _share for _c in
                              _line_load_components(_load, project))
                        for _load, _share in _lines]
        for (_load, _share), (_fv, _fh) in zip(_lines, _line_forces):
            weight += _fv
            _load_parts.append((_load.id, _action_of(_load), _fv, _fh,
                                _load.point.y))

        # v0.1.122 — the horizontal half of the distributed loads, which
        # until this version was thrown away. Only the VERTICAL-segment case
        # brings a vertical part back with it: for every other segment the
        # weight above already carries it, through ``_surface_pressure_at``.
        #
        # v0.1.459 (D427) -- with this slice's edges, for a vertical face on
        # one of them (``distributed_loads_on``).
        _dist = distributed_loads_on(
            project, xl, xr, x_r - x_l,
            edges=(y_base_l, y_base_r, i == 0, i == last_i, share_tol,
                   y_top_l, y_top_r))
        for _fh, _fv, _y, _load in _dist:
            weight += _fv
            _load_parts.append((_load.id, _action_of(_load), _fv, _fh, _y))

        sl = Slice(
            index=i,
            x_centre=xc,
            width=dx,
            base_x_left=xl,
            base_x_right=xr,
            base_y_left=y_base_l,
            base_y_right=y_base_r,
            base_angle=alpha,
            base_length=base_len,
            weight_arm_ratio=arm_ratio,
            top_y_left=y_top_l,
            top_y_right=y_top_r,
            top_y_mean=top_y_w,
            weight=weight,
            soil_weight=soil_weight,
            pore_pressure=u,
            raw_pore_pressure=u_raw,
            suction_cohesion=c_suction,
            excess_pore_pressure=recorded_excess(project, wmat, u, u_raw,
                                                 _u_cutoff),
            surface_pressure=q,
            material=mat,
            layer_top_y=layer_top_y,
            slope_distance=slope_distance,
            bedding_angle_deg=bedding_angle_deg,
            surface_angles=surface_angles,
            weak_layer_id=weak_layer_id,
            load_parts=_load_parts,
            water_material=wmat if wmat is not mat else None,
        )
        # v0.1.61 — free-standing water resting on this slice. Applied
        # after the slice exists because it needs the finished top
        # geometry, and kept out of ``weight`` so the seismic
        # coefficients cannot reach it.
        _apply_ponded_water(project, sl, _ground_pts, _ground_xs, grid_tol)
        # v0.1.75 — the horizontal component of any line load on this
        # slice, applied at the elevation of its point of application.
        # It shares the accumulator the water forces use because what
        # that channel models is "a horizontal force at a height", which
        # is precisely what this is; the accumulator stores the moment
        # about a fixed reference, so forces of opposite sign on the same
        # slice add up correctly.
        for (_load, _share), (_fv, _fh) in zip(_lines, _line_forces):
            if _fh:
                sl.add_water_force(f_h=_fh, y=_load.point.y)
        # v0.1.122 — and the same for the distributed loads, through the
        # same accumulator and for the same reason: what it models is a
        # horizontal force at a height.
        for _fh, _fv, _y, _load in _dist:
            if _fh:
                sl.add_water_force(f_h=_fh, y=_y)
        # v0.1.462 (D447) -- a base that runs along a contact takes the
        # weaker of the two materials (``BASE_ON_CONTACT``), compared once
        # the slice and its loads exist, because the comparison reads its
        # effective stress. A weak layer has already replaced the material
        # and wins.
        if (_contact and weak_layer_id is None
                and _runs_along_contact(project, xl, y_base_l, xr, y_base_r,
                                        grid_tol)):
            sl = _weaker_on_contact(
                project, sl, _contact[0], top_y_mid, _u_cutoff,
                _lines if _overburden.LOAD_SHARE_AT_EDGES else None,
                aniso_by_material, joints_by_material)
            if sl is None:
                return None
        result.slices.append(sl)

    # v0.1.463 (D357) -- given cuts make the columns of Sarma's wedges, and
    # a mass of two wedges has two.
    if len(result) < (1 if cuts is not None else 3):
        return None

    # v0.1.242 (D226a) — the design standard's permanent-action factor on the
    # soil weight of each slice, decided by the dip of its base. Here, once
    # every slice exists (the sense of sliding is a property of the whole
    # mass) and before the water in the crack, which is not factored. See
    # :data:`DESIGN_WEIGHT_FACTORS`.
    if DESIGN_WEIGHT_FACTORS:
        from .design_actions import apply_action_factors
        apply_action_factors(project, result)

    # v0.1.7 — Tension Crack hydrostatic force, on the wall the
    # truncation actually left.
    #
    # v0.1.109 — this used to be guarded by ``not ...is_dry()``, which
    # made a DRY crack do nothing at all: no thrust (right, there is no
    # water) and no truncation (wrong — truncating is the other half of
    # the model, and the half that works without water). The truncation
    # now happens up in ``slice_surface``, for every crack; what is left
    # here is only the water.
    #
    # And it is keyed on ``tension_crack_wall`` rather than on "is there
    # a crack boundary somewhere under this mass". The old question let a
    # surface that never reaches the crack receive the full-depth thrust:
    # on ACADS 1(b) a 1.58 m circle beside the crest, weighing 50 kN, was
    # handed 73.5 kN — more than its own weight — and the search dutifully
    # found that as its minimum.
    wall = getattr(surface, "tension_crack_wall", None)
    # v0.1.224 (D223) -- and the wall itself travels with the slices, dry
    # or wet, so a method that needs where the mass meets the ground at
    # its cracked end does not have to guess it from the end slice.
    result.tension_crack_wall = wall
    # v0.1.515 (D450) -- the ponded water against a vertical face of the
    # ground that bounds the mass at one of its ends (see
    # ``END_FACE_PONDED_WATER``). Not on a cracked end: the crack's own
    # water is the thrust there.
    if END_FACE_PONDED_WATER:
        _apply_end_face_water(project, result, ground, wall, grid_tol)
    # v0.1.519 (D468) -- and on the faces inside the mass
    if INTERIOR_FACE_PONDED_WATER:
        _apply_interior_face_water(project, result, ground, grid_tol)
    if wall is not None and not project.tension_crack_properties.is_dry():
        result = _apply_tension_crack(project, result, wall)

    return result


#: v0.1.515 (D450) -- the ponded water standing against a VERTICAL face of
#: the ground that bounds the mass at one of its ends pushes that end slice
#: (and Sarma's end wedge) into the mass. The water on the ground is applied
#: on the slice tops (:func:`_apply_ponded_water`), and a face with any width
#: is the top of some slice; a face of zero width is the top of none, so a
#: surface leaving through a cliff below the water lost the thrust on the
#: wet part of the cliff between its exit and the water. Measured on the
#: step of the ficha (a cliff from 10 to 20, the water at 17, the exit at
#: 14): 0 where ½·γw·3² = 44.1 kN/m belongs, on both paths. A module switch,
#: read at call time, so the bank can attribute what it moves.
END_FACE_PONDED_WATER = True


def _ground_face_at(ground: Polyline, x: float, tol: float):
    """``(foot, top)`` of the vertical face of ``ground`` at ``x``, or None.

    The ground envelope draws a vertical face as consecutive vertices with
    the same abscissa (to ``tol``); several in a row are one face.
    """
    foot = top = None
    verts = ground.vertices
    for a, b in zip(verts[:-1], verts[1:]):
        if (abs(a.x - x) <= tol and abs(b.x - x) <= tol
                and abs(a.y - b.y) > tol):
            lo, hi = min(a.y, b.y), max(a.y, b.y)
            foot = lo if foot is None else min(foot, lo)
            top = hi if top is None else max(top, hi)
    return None if foot is None else (foot, top)


def end_face_water(project: Project, ground: Polyline, x: float,
                   y_base: float, y_top: float, tol: float,
                   outside: float):
    """``(F, y_c)``: the ponded water's thrust on the end face of a mass at
    ``x``, from its base ``y_base`` to its top ``y_top``, or None.
    ``outside`` is the side of the face away from the mass: −1 for the left
    end of a mass, +1 for the right one.

    Only a face of the GROUND carries it: the end of the mass is then a
    vertical face of the model, and the free water in front of it stands
    against it from the foot of the face up to the water surface. The wet
    part on the mass runs from ``max(y_base, foot)`` to
    ``min(level, y_top, top)``, and the hydrostatic pressure
    ``p = γw·(level − y)`` integrates over it to

        F = ½·γw·[(level − y_lo)² − (level − y_hi)²]

    applied at the centroid of the trapezoidal diagram; with the water
    below the crest of the face, ½·γw·h² at h/3 above the wet base. The
    resultant of the hydrostatic pressure on a plane face (the expression
    ``_apply_tension_crack`` uses for a crack: Terzaghi 1943). External water
    pressures are part of the total stress on the boundary of the mass and
    have to be included for its equilibrium (Duncan, Wright & Brandon 2014,
    §3.4.4-3.4.5, pp. 28-29); with every one of them, total weights and
    boundary water give the factor of the buoyant weights (their §14.6,
    p. 245).

    An end that is not on a vertical face of the ground (a buried end, with
    ``END_ON_GROUND`` off) gets nothing: there is no free water in front of
    it.

    v0.1.517 -- the level is the one IN FRONT of the face, read a tolerance
    outside it, over ground of the model. Read at the face's own abscissa, a
    water table drawn only over the soil, from the face inwards (a
    phreatic surface that seeps out of the cliff), put a pond in front of a
    face that has none: measured, 44.145 kN/m on the block of D450 with the
    water table from (50, 17), where the ground in front is dry.
    """
    if y_top - y_base <= tol:
        return None
    face = _ground_face_at(ground, x, tol)
    if face is None:
        return None
    x_out = x + outside * tol
    xs = [v.x for v in ground.vertices]
    if not min(xs) <= x_out <= max(xs):
        return None
    level = ponded_water_level_at(project, x_out)
    if level is None:
        return None
    foot, top = face
    y_lo = max(y_base, foot)
    y_hi = min(level, y_top, top)
    if y_hi - y_lo <= tol:
        return None
    gamma_w = project.settings.groundwater.pore_fluid_unit_weight
    d_lo, d_hi = level - y_lo, level - y_hi
    force = 0.5 * gamma_w * (d_lo * d_lo - d_hi * d_hi)
    # ∫ γw·(level − y)·y dy over [y_lo, y_hi], the moment about y = 0
    moment = gamma_w * (0.5 * level * (y_hi * y_hi - y_lo * y_lo)
                        - (y_hi ** 3 - y_lo ** 3) / 3.0)
    return force, moment / force


#: v0.1.519 (D468) -- the ponded water against a vertical face of the ground
#: INSIDE the mass (a mass that runs under a cliff and leaves above it). The
#: face is the side of the column on its HIGH side (the owner's decision of
#: 2026-11-28): the column on the low side has its top at the foot of the
#: face, and a thrust put on it, whole or half, would act above its own top,
#: in the air. Measured on the block of D468 with the closed-form thrust on a
#: cut: Spencer 2.61580 on the high side, 2.65413 on the low one, 2.63486
#: half and half, 2.16582 without it (the methods that sum the whole mass do
#: not tell them apart). The face is also a mandatory cut
#: (``_slice_boundaries``). A module switch, read at call time, for the A/B.
INTERIOR_FACE_PONDED_WATER = True


#: v0.1.546 (D474) -- a DRY vertical face of the ground inside the mass is a
#: mandatory slice boundary too, as the wet ones of D468 are (the owner's
#: decision of 2026-12-05). Duncan, Wright and Brandon (2014, §14.5.2 and
#: Fig. 14.18) place slice boundaries "wherever there is a break in the slope
#: profile", and the two ends of a vertical face are two breaks at one
#: abscissa.
#:
#: Left inside a slice, the face was read off the chord of that slice's top:
#: on a slope with a dry 3 m step at x = 26 the top of the slice holding it
#: read 79.38 deg (circle (28; 16) R 13, 37 slices) and 72.18 deg ((34; 22)
#: R 19, 25 slices) where no stretch of the ground is steeper than 31.0 deg,
#: and Corps #2 with the average of the slopes went from 2.310 to 4.796 on
#: the first and lost the second to the ceiling of its F grid. Everything
#: that reads the top chord reads it there: the ground inclination of the
#: prescribed-inclination methods, the ground elevation of Ru and of the
#: excess pore pressure, the seismic arm. On a cut, the face is the side of
#: the slice on its high side, and no top reads it.
#:
#: A dry face carries no thrust: the water against the faces stays
#: ``INTERIOR_FACE_PONDED_WATER``'s, on the wet ones only. A model without a
#: vertical face inside the mass is sliced as before, bit for bit. A module
#: switch, read at call time, for the A/B.
DRY_FACE_CUTS = True


def _ground_faces(ground: Polyline, x_l: float, x_r: float,
                  tol: float) -> list:
    """``(x, foot, top, low_side)`` of each vertical face of ``ground``
    strictly inside ``(x_l, x_r)``, wet or dry; ``low_side`` is −1 when the
    ground is lower to the left of the face, +1 to the right. Consecutive
    vertical segments are one face (v0.1.546, D474: the loop of
    ``_wet_faces`` without its water).

    The ground envelope runs left to right, so a face's two ends say its
    sides: the elevation the run arrives at is the ground on its left, the
    one it leaves at the ground on its right.
    """
    verts = ground.vertices
    out = []
    i, n = 0, len(verts)
    while i < n - 1:
        j = i
        while (j < n - 1 and abs(verts[j + 1].x - verts[i].x) <= tol):
            j += 1
        if j > i and abs(verts[j].y - verts[i].y) > tol:
            x = verts[i].x
            if x_l + tol < x < x_r - tol:
                left, right = verts[i].y, verts[j].y
                low_side = -1.0 if left < right else 1.0
                out.append((x, min(left, right), max(left, right), low_side))
            i = j
        else:
            i += 1
    return out


def _face_is_wet(project: Project, face, tol: float) -> bool:
    """Whether ``face`` (one of :func:`_ground_faces`) has free water in
    FRONT of it, above its foot, read a tolerance into its low side, as
    ``end_face_water`` reads it."""
    x, foot, _top, low_side = face
    level = ponded_water_level_at(project, x + low_side * tol)
    return level is not None and level > foot + tol


def _wet_faces(project: Project, ground: Polyline, x_l: float, x_r: float,
               tol: float) -> list:
    """``(x, foot, top, low_side)`` of each vertical face of ``ground``
    strictly inside ``(x_l, x_r)`` with free water in FRONT of it, above its
    foot (:func:`_ground_faces` and :func:`_face_is_wet`).

    In front only, on purpose. Read on either side, the water table of bank
    problem 059, which rises from the foot of its wall at (0, 0) and stands
    0.00046 m above that foot a tolerance behind it, made the wall a wet
    face and put a thrust on it. A water surface above the foot only BEHIND
    a face was read off the chord of the top of the slice holding it until
    0.1.544 (D469); since 0.1.545 the water on such a top is integrated
    along the real ground (``_ponded_water_on_ground``), which has none
    there, and since 0.1.546 (D474) such a face is a cut anyway, as a dry
    one (``DRY_FACE_CUTS``).
    """
    return [f for f in _ground_faces(ground, x_l, x_r, tol)
            if _face_is_wet(project, f, tol)]


def _apply_interior_face_water(project: Project, slices: Slices, ground,
                               tol: float) -> None:
    """The ponded water on the vertical faces of the ground inside the mass,
    in place (``INTERIOR_FACE_PONDED_WATER``): the closed form of
    ``end_face_water`` on the wet part of each face, whole on the slice of
    its HIGH side, pushing from the water into it; through
    ``add_water_force`` and ``pond_force_h``, as the end faces.

    Only a face on a slice boundary: the slicer cuts there. A face inside a
    slice (Sarma's own columns, whose cuts are given and whose water is the
    wedges') is left to the top of that slice, as before; since 0.1.545
    (D469) that top is integrated along the ground and its vertical stretch
    adds nothing (``_ponded_water_on_ground``).
    """
    if not slices.slices:
        return
    s_list = slices.slices
    for x, _foot, _top, low_side in _wet_faces(
            project, ground, s_list[0].base_x_left, s_list[-1].base_x_right,
            tol):
        if low_side < 0:      # the high side is to the right
            s = next((t for t in s_list if abs(t.base_x_left - x) <= tol),
                     None)
            if s is None:
                continue
            y_base, y_top = s.base_y_left, s.top_y_left
        else:
            s = next((t for t in s_list if abs(t.base_x_right - x) <= tol),
                     None)
            if s is None:
                continue
            y_base, y_top = s.base_y_right, s.top_y_right
        thrust = end_face_water(project, ground, x, y_base, y_top, tol,
                                low_side)
        if thrust is None:
            continue
        force, y_c = thrust
        push = -low_side
        s.add_water_force(f_h=push * force, y=y_c)
        s.pond_force_h += push * force


def _apply_end_face_water(project: Project, slices: Slices, ground,
                          wall, tol: float) -> None:
    """The ponded water on the end faces of the mass, on the two end
    slices, in place (``END_FACE_PONDED_WATER``): +x on the left end, −x on
    the right one, into the mass. Through ``add_water_force``, which keeps
    its moment, and in ``pond_force_h``: it is the pond's horizontal
    pressure, which the Ordinary Method keeps out of its base normal like
    the pond's on the tops (D199), so that a submerged mass keeps the
    factor of its buoyant weights.

    An end that is the wall of a tension crack is left alone: the crack's
    water (``_apply_tension_crack``) is the thrust there, and adding the
    pond's too would count the water twice.
    """
    if not slices.slices:
        return
    first, last = slices.slices[0], slices.slices[-1]
    for s, x, y_base, y_top, push in (
            (first, first.base_x_left, first.base_y_left, first.top_y_left,
             1.0),
            (last, last.base_x_right, last.base_y_right, last.top_y_right,
             -1.0)):
        if wall is not None and abs(wall[0] - x) <= tol:
            continue
        thrust = end_face_water(project, ground, x, y_base, y_top, tol,
                                -push)
        if thrust is None:
            continue
        force, y_c = thrust
        s.add_water_force(f_h=push * force, y=y_c)
        s.pond_force_h += push * force


def _apply_tension_crack(project: Project, slices: Slices, wall):
    """Apply the water thrust on a tension crack wall to ``slices``, in place.

    ``wall`` is ``(x, y_bottom, y_top)``: the vertical face the truncation
    left, from the crack boundary up to the ground surface. The thrust is
    the integral of the hydrostatic pressure over the WET part of it,

        F = ½ γ_w h_w²        acting horizontally,

    with its line of action at the centroid of the triangular pressure
    distribution, h_w/3 above the water's own base. Terzaghi (1943),
    *Theoretical Soil Mechanics*; the same expression Duncan & Wright
    (2005), chapter 14, use for a water-filled crack.

    v0.1.109 — the geometry now comes from the wall instead of from the
    centre of whichever slice happened to fall inside the crack's x
    range. Two consequences, and both were defects:

    * ``h_w`` is measured on the crack the surface actually reaches. It
      used to be the crack's full depth whatever the surface did, so
      three different circles on ACADS 1(b) — the Bishop critical one,
      the Janbu one, and a 1.58 m circle that never touches the crack
      base — all received exactly −73.46 kN;
    * a surface with no wall receives nothing, instead of a thrust on a
      crack it never opened.
    """
    if not slices.slices:
        return slices

    x, crack_bottom_y, crack_top_y = wall
    if crack_top_y <= crack_bottom_y:
        return slices

    # Resolve the water level inside the crack (the seven modes of
    # ``TensionCrackProperties``: dry, filled, percent, below elevation,
    # to depth, water table, piezometric line).
    wt = next(
        (b for b in project.boundaries
         if b.btype == BoundaryType.WATER_TABLE),
        None,
    )
    piezos = {
        b.id: b for b in project.boundaries
        if b.btype == BoundaryType.PIEZOMETRIC
    }
    water_y = project.tension_crack_properties.water_level_at(
        x=x,
        crack_top_y=crack_top_y,
        crack_bottom_y=crack_bottom_y,
        water_table=wt,
        piezos=piezos,
    )
    h_w = max(0.0, water_y - crack_bottom_y)
    if h_w <= 0:
        return slices

    gamma_w = project.settings.groundwater.pore_fluid_unit_weight
    F = 0.5 * gamma_w * h_w * h_w
    arm = crack_bottom_y + h_w / 3.0

    slices.tension_crack_force = F
    slices.tension_crack_arm = arm

    # v0.1.61 — until now the force stopped here: it was computed, stored,
    # and read by nobody, so water in a tension crack had NO effect on the
    # factor of safety, which came out too high — on the unsafe side. Push
    # it through the same per-slice channel as the ponded water so every
    # LEM method sees it.
    #
    # Direction: the water fills the crack behind the sliding mass and
    # pushes the mass away from the intact ground, i.e. from the crack
    # towards the rest of the mass. Deriving the sense from the geometry
    # avoids assuming which way the slope faces.
    #
    # v0.1.109 — the wall IS one end of the mass now, so the slice that
    # carries the thrust is simply the outermost one on that side. No
    # search for it, and no way to land on the wrong one.
    xs = [s.x_centre for s in slices.slices]
    mass_centre = 0.5 * (min(xs) + max(xs))
    if mass_centre > x:
        wall_slice = slices.slices[0]
        push_sign = 1.0
    else:
        wall_slice = slices.slices[-1]
        push_sign = -1.0
    wall_slice.add_water_force(f_h=push_sign * F, y=arm)
    # v0.1.564 (D537) -- and remembered as the crack's, see
    # ``Slice.crack_force_h``.
    wall_slice.crack_force_h += push_sign * F
    return slices
