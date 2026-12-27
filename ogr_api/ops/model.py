# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Geometry, materials, and which material fills which region.

Every operation here is one undo step and all-or-nothing
(``Workspace.mutate``). Every rule the interface enforces is enforced here
by ASKING ``ogr_core.project.rules`` — one water table, one tension crack,
one drawdown line and only with rapid drawdown on, a Block Search object
only with the Block Search — never by re-deciding it.

Two conventions a caller has to know, both the program's own and both
repeated in the answers where they bite:

* a region nobody assigned takes the FIRST material of the list (the
  reference's convention, ``Project.resolve_regions``), so deleting or
  reordering materials can silently change regions;
* a water table or piezometric line does nothing until a material points
  at it, and pointing at it also sets that material's pore-pressure model
  (``rules.assign_water_surface``).

Materials and boundaries can be named by id or by name, because a
language model remembers names far better than ids.

Author: Samuel Sáez López
"""
from __future__ import annotations

import dataclasses
from typing import Any, Optional

from ogr_core.geometry.cleanup import closing_tolerance, drop_closing_vertex

from ..coerce import coerce_enum, coerce_value, point, points, type_hints
from ..errors import Conflict, InvalidArgument, NotFound, unknown
from . import operation
from .project import boundary_info, material_info, regions_info

#: Minimum vertices per boundary type.
_MIN_VERTICES = {"EXTERNAL": 3, "BLOCK_SEARCH_OBJECT": 1}
#: Boundary types a caller may ask to be closed. A closed MATERIAL
#: boundary is a lens: since v0.1.197 it is a hole of the region around it.
_CLOSABLE = ("EXTERNAL", "MATERIAL", "BLOCK_SEARCH_OBJECT")

#: Material fields this layer edits as plain values. ``hydraulic`` has its
#: own operation (``hydraulic_set``, v0.1.200), ``drawdown_envelope`` its
#: own handling below; ``id`` and ``strength`` too.
_MATERIAL_FIELDS = ("name", "unit_weight", "sat_unit_weight",
                    "use_sat_unit_weight", "pore_pressure", "ru",
                    "constant_u", "water_surface_id", "color", "hatch",
                    "phi_b", "air_entry_value", "hu", "auto_hu",
                    "undrained_behaviour", "b_bar", "weight_creates_excess",
                    "use_grid", "anisotropic_surface_id")
_MATERIAL_ELSEWHERE = {"hydraulic": "hydraulic_set"}


# ----------------------------------------------------------------------
# Lookups
# ----------------------------------------------------------------------
def find_material(project, ref):
    """A material by id, or by name (case-insensitive)."""
    if ref is None:
        raise InvalidArgument("A material id or name is required.")
    for m in project.materials:
        if m.id == ref:
            return m
    key = str(ref).strip().lower()
    for m in project.materials:
        if m.name.strip().lower() == key:
            return m
    raise unknown("material", ref, [m.name for m in project.materials]
                  + [m.id for m in project.materials])


def find_boundary(project, ref):
    for b in project.boundaries:
        if b.id == ref:
            return b
    key = str(ref).strip().lower()
    named = [b for b in project.boundaries if (b.name or "").lower() == key]
    if len(named) == 1:
        return named[0]
    raise unknown("boundary", ref,
                  [f"{b.id} ({b.btype.name.lower()})"
                   for b in project.boundaries])


def boundary_type(raw):
    from ogr_core.geometry import BoundaryType

    aliases = {"piezometric_line": "PIEZOMETRIC", "piezo": "PIEZOMETRIC",
               "block": "BLOCK_SEARCH_OBJECT",
               "block_search": "BLOCK_SEARCH_OBJECT",
               "drawdown_line": "DRAWDOWN"}
    if isinstance(raw, str) and raw.strip().lower() in aliases:
        raw = aliases[raw.strip().lower()]
    return coerce_enum(raw, BoundaryType, "type")


# ----------------------------------------------------------------------
# Boundaries
# ----------------------------------------------------------------------
def _make_boundary(btype, pts, *, name=None, closed=None,
                   material_id=None):
    from ogr_core.geometry import Boundary, Polyline, Vertex

    from ..self_contact import contact_of, contact_text

    need = _MIN_VERTICES.get(btype.name, 2)
    verts = points(pts, "points", minimum=need)
    if btype.name == "EXTERNAL":
        closed = True
    elif closed is None:
        closed = False
    elif closed and btype.name not in _CLOSABLE:
        raise InvalidArgument(
            f"A {btype.display_name} is an open polyline; only the External "
            f"boundary, a material boundary (a lens) and a Block Search "
            f"window are closed.")
    if btype.name == "MATERIAL" and not closed and len(verts) >= 3 and \
            verts[0] == verts[-1]:
        # An OPEN line that returns to its start is not a lens: the region
        # builder extends its two ends as a cut and makes a spurious region
        # (measured in v0.1.196: 25 m² in a corner of the demo slope).
        raise Conflict(
            "This open material boundary returns to its first point. A lens "
            "is a CLOSED material boundary.",
            hint="Pass closed=true, with each point once.")
    poly = Polyline(vertices=[Vertex(x, y) for x, y in verts],
                    closed=bool(closed))
    if closed and btype.name != "BLOCK_SEARCH_OBJECT":
        # v0.1.197 — a closed polyline never stores its closing vertex, and
        # a lens is a region (v0.1.197: regions have holes), so it needs
        # three distinct points like the External.
        drop_closing_vertex(poly)
        # ``drop_closing_vertex`` never goes below three vertices, so a
        # ring [a, b, a] keeps its copy: two distinct points, no area.
        # v0.1.622 (D526) -- the two halves of a ring that crosses itself can
        # cancel out: that one is told what it does, below
        crossed = contact_of(poly)
        crossed = crossed is not None and crossed.kind == "crosses"
        if len(poly.vertices) < 3 or (
                not crossed and abs(poly.signed_area())
                <= closing_tolerance(poly) ** 2):
            raise InvalidArgument(
                f"A closed {btype.display_name} needs at least three "
                f"distinct points enclosing an area.")
        poly.ensure_ccw()
    # v0.1.622 (D526) -- crossing, touching or folding back on itself, of any
    # number of vertices, and where (OGR Core 0.2.36)
    contact = contact_of(poly)
    if contact is not None:
        raise InvalidArgument(
            contact_text(contact, f"The {btype.display_name}"),
            hint="Check the order of the points, and that none is repeated "
                 "or on a segment that is not its own.")
    return Boundary(polyline=poly, btype=btype, name=name or "",
                    material_id=material_id)


def _block_object_spec(raw, btype):
    """A Block Search object's spec from its dict, or None (v0.1.232, D109).

    ``{"kind": "window" | "line" | "point" | "polyline", "left_point": ...,
    "right_point": ..., "group_id": n}``, the two points only for a
    polyline and each one of ``any``, ``segment`` or ``end_point``. A bare
    kind string is accepted too. None leaves the kind to be inferred from
    the vertices, which is what an object saved before v0.1.232 gets.

    v0.1.233 (D99) — ``group_id``, a non-negative integer, is the object's
    Group ID for Multiple Groups (``search.block_multiple_groups``); 0 when
    omitted. It is stored whether or not the box is on, and read only when
    it is, as the reference does.
    """
    from ogr_core.geometry import (BlockObjectKind, BlockObjectSpec,
                                   PolylinePointMode)

    if raw is None:
        return None
    if btype.name != "BLOCK_SEARCH_OBJECT":
        raise InvalidArgument(
            f"block_object is only read for a Block Search object, not a "
            f"{btype.display_name}.")
    if isinstance(raw, str):
        raw = {"kind": raw}
    if not isinstance(raw, dict) or "kind" not in raw:
        raise InvalidArgument(
            "block_object is {'kind': 'window' | 'line' | 'point' | "
            "'polyline'} and, for a polyline, 'left_point' and "
            "'right_point' ('any', 'segment' or 'end_point').")
    extra = sorted(set(raw) - {"kind", "left_point", "right_point",
                               "group_id"})
    if extra:
        raise InvalidArgument(f"block_object: unknown key(s) {extra}.")
    kind = coerce_enum(raw["kind"], BlockObjectKind, "block_object.kind")
    if kind is not BlockObjectKind.POLYLINE and (
            "left_point" in raw or "right_point" in raw):
        raise InvalidArgument(
            "left_point and right_point are only read for a Block Search "
            "Polyline: the other objects give one vertex each.")
    group = raw.get("group_id", 0)
    if (isinstance(group, bool) or not isinstance(group, int)
            or group < 0):
        raise InvalidArgument(
            f"block_object.group_id must be a non-negative integer, not "
            f"{group!r}.")
    return BlockObjectSpec(
        kind=kind,
        left_point=coerce_enum(raw.get("left_point", "any"),
                               PolylinePointMode, "block_object.left_point"),
        right_point=coerce_enum(raw.get("right_point", "any"),
                                PolylinePointMode,
                                "block_object.right_point"),
        group_id=group)


def _check_block_object(b) -> None:
    """Refuse a Block Search object its geometry cannot be (D109)."""
    from ogr_core.project.rules import block_object_refusal

    if b.btype.name != "BLOCK_SEARCH_OBJECT":
        return
    why = block_object_refusal(b)
    if why is not None:
        raise InvalidArgument(why.message)


def _check_allowed(project, btype, *, replacing=None) -> None:
    from ogr_core.project.rules import boundary_refusal

    refusal = boundary_refusal(project, btype)
    if refusal is None:
        return
    if refusal.code == "single_instance" and replacing is not None:
        return
    raise Conflict(refusal.message)


def _monotonic_note(b) -> Optional[str]:
    xs = [v.x for v in b.polyline.vertices]
    if len(xs) >= 2 and not (all(a < c for a, c in zip(xs, xs[1:]))
                             or all(a > c for a, c in zip(xs, xs[1:]))):
        return (f"The {b.btype.display_name} doubles back in x; a water "
                f"surface is read as a function of x.")
    return None


def _assign_water(project, surface, assign_to) -> list[str]:
    """Point materials at a water surface; returns their names."""
    from ogr_core.project.rules import assign_water_surface

    if assign_to is None:
        return []
    if assign_to == "all":
        mats = list(project.materials)
    elif isinstance(assign_to, (list, tuple)):
        mats = [find_material(project, r) for r in assign_to]
    else:
        mats = [find_material(project, assign_to)]
    assign_water_surface(project, surface.id, [m.id for m in mats])
    return [m.name for m in mats]


@operation("boundary_add", toolset="model", mutates=True)
def boundary_add(ws, type: str, points: list,
                 project_id: Optional[str] = None,
                 name: Optional[str] = None, closed: Optional[bool] = None,
                 material: Optional[str] = None,
                 assign_to: Any = None, replace: bool = False,
                 block_object: Any = None) -> dict:
    """Add a boundary (external, material, water_table, piezometric, ...)."""
    btype = boundary_type(type)
    WATER = ("WATER_TABLE", "PIEZOMETRIC")
    spec = _block_object_spec(block_object, btype)

    def edit(project):
        existing = None
        if btype.name == "EXTERNAL":
            existing = project.external_boundary()
            if existing is not None and not replace:
                raise Conflict(
                    "The model already has an External boundary.",
                    hint="Pass replace=true to replace it, or edit it with "
                         "boundary_edit.")
        _check_allowed(project, btype,
                       replacing=existing if replace else None)
        mat_id = None
        if btype.name == "WEAK_LAYER":
            if material is None:
                raise InvalidArgument(
                    "A weak layer needs the material it is made of.",
                    hint="Pass material='<name or id>'.")
            mat_id = find_material(project, material).id
        elif material is not None:
            raise InvalidArgument(
                f"material is only read for a weak layer, not a "
                f"{btype.display_name}.")
        b = _make_boundary(btype, points, name=name, closed=closed,
                           material_id=mat_id)
        b.block_object = spec
        _check_block_object(b)
        if existing is not None:
            b.id = existing.id
            idx = project.boundaries.index(existing)
            project.boundaries[idx] = b
            project._notify("boundary_modified")
        else:
            project.add_boundary(b)
        notes = []
        assigned = []
        if btype.name in WATER:
            assigned = _assign_water(project, b, assign_to)
            note = _monotonic_note(b)
            if note:
                notes.append(note)
            from ogr_core.hydraulic.water_surfaces import (
                materials_using_surface)
            if not assigned and not materials_using_surface(project, b):
                notes.append(
                    f"This {btype.display_name} is assigned to no material "
                    f"and produces no pore pressure until one points at "
                    f"it (assign_to, or material_set water_surface_id).")
        elif assign_to is not None:
            raise InvalidArgument(
                "assign_to is only read for a water table or a "
                "piezometric line.")
        return {"boundary": boundary_info(b, with_vertices=True),
                "replaced": existing is not None,
                "assigned_to": assigned,
                "regions": len(project.resolve_regions()),
                "notes": notes}

    # v0.1.414 (D349) — the name the window gives the same step
    from ogr_core.project.commands import add_boundary_step_name
    return ws.mutate(project_id, add_boundary_step_name(btype), edit)


_EDIT_OPS = ("set_vertices", "translate", "move_vertex", "insert_vertex",
             "delete_vertex", "rename", "change_type", "delete", "copy",
             "scale", "rotate", "simplify", "block_object")


@operation("boundary_edit", toolset="model", mutates=True)
def boundary_edit(ws, boundary: str, op: str,
                  project_id: Optional[str] = None,
                  points: Optional[list] = None, dx: float = 0.0,
                  dy: float = 0.0, index: Optional[int] = None,
                  point_xy: Optional[list] = None,
                  name: Optional[str] = None,
                  new_type: Optional[str] = None,
                  sx: Optional[float] = None, sy: Optional[float] = None,
                  angle: Optional[float] = None,
                  pivot: Any = None,
                  tolerance: Optional[float] = None,
                  block_object: Any = None) -> dict:
    """Edit or delete a boundary: set_vertices, translate, move/insert/
    delete_vertex, rename, change_type, delete, copy, scale, rotate,
    simplify, block_object (the kind of a Block Search object; None goes
    back to the kind its vertices imply)."""
    from ogr_core.geometry import Vertex

    if op not in _EDIT_OPS:
        raise unknown("boundary_edit op", op, _EDIT_OPS)

    def _pivot(b):
        if pivot is None or pivot == "centroid":
            vs = b.polyline.vertices
            return Vertex(sum(v.x for v in vs) / len(vs),
                          sum(v.y for v in vs) / len(vs))
        return Vertex(*point(pivot, "pivot"))

    def edit(project):
        b = find_boundary(project, boundary)
        idx = project.boundaries.index(b)
        notes = []
        relink_to = None
        if op == "copy":
            from ogr_core.geometry.transforms import copy_boundary
            _check_allowed(project, b.btype)
            # v0.1.456 (D425) -- the core's copy, which the window asks too:
            # a new Boundary.id and a new Polyline.id
            new = copy_boundary(b, coerce_value(dx, float, "dx"),
                                coerce_value(dy, float, "dy"))
            project.add_boundary(new)
            return {"boundary": boundary_info(new, with_vertices=True),
                    "regions": len(project.resolve_regions()),
                    "notes": notes}
        if op == "delete":
            # v0.1.249 (D231b) — not a surface a joint reads.
            from ogr_core.project.rules import surface_in_use_refusal
            why = surface_in_use_refusal(project, b.id)
            if why is not None:
                raise Conflict(why.message,
                               hint="Point those joints at another surface "
                                    "or define them by angle first.")
            # v0.1.507 (D443) -- the core's rule, which the window asks too
            # (OGR Core 0.2.14); until now this door cleared the links by
            # hand, and the window not at all. Before the boundary goes: a
            # material that reads it by the fallback is found through it.
            from ogr_core.project.rules import unlink_on_removal

            from ..link_notes import link_change_notes
            notes.extend(link_change_notes(unlink_on_removal(project, b.id)))
            project.boundaries.pop(idx)
            project._notify("boundary_removed")
            return {"deleted": b.id, "notes": notes,
                    "regions": len(project.resolve_regions())}

        new = dataclasses.replace(
            b, polyline=dataclasses.replace(
                b.polyline, vertices=list(b.polyline.vertices)))
        verts = new.polyline.vertices
        if op == "set_vertices":
            if points is None:
                raise InvalidArgument("set_vertices needs points.")
            fresh = _make_boundary(b.btype, points,
                                   closed=b.polyline.closed
                                   if b.btype.name != "EXTERNAL" else None,
                                   material_id=b.material_id)
            new.polyline = dataclasses.replace(
                fresh.polyline, id=b.polyline.id)
        elif op == "translate":
            ddx = coerce_value(dx, float, "dx")
            ddy = coerce_value(dy, float, "dy")
            new.polyline.vertices = [Vertex(v.x + ddx, v.y + ddy)
                                     for v in verts]
        elif op in ("move_vertex", "insert_vertex", "delete_vertex"):
            i = coerce_value(index, int, "index")
            limit = len(verts) + (1 if op == "insert_vertex" else 0)
            if not 0 <= i < limit:
                raise InvalidArgument(
                    f"index {i} is outside 0..{limit - 1}.")
            if op == "delete_vertex":
                need = 3 if b.polyline.closed else \
                    _MIN_VERTICES.get(b.btype.name, 2)
                if len(verts) - 1 < need:
                    raise Conflict(f"A {b.btype.display_name} needs at "
                                   f"least {need} vertices.")
                verts.pop(i)
            else:
                x, y = point(point_xy, "point_xy")
                if op == "move_vertex":
                    verts[i] = Vertex(x, y)
                else:
                    verts.insert(i, Vertex(x, y))
            if b.btype.name == "EXTERNAL":
                new.polyline.ensure_ccw()
        elif op == "rename":
            if name is None:
                raise InvalidArgument("rename needs name.")
            new.name = str(name)
        elif op == "scale":
            from ogr_core.geometry.transforms import scale
            if sx is None:
                raise InvalidArgument("scale needs sx (and sy, default sx).")
            fx = coerce_value(sx, float, "sx")
            fy = coerce_value(sy, float, "sy") if sy is not None else fx
            if fx <= 0 or fy <= 0:
                raise InvalidArgument("scale factors must be positive.")
            new = scale(b, _pivot(b), fx, fy)
        elif op == "rotate":
            from ogr_core.geometry.transforms import rotate
            if angle is None:
                raise InvalidArgument("rotate needs angle (degrees, "
                                      "counter-clockwise).")
            new = rotate(b, _pivot(b), coerce_value(angle, float, "angle"))
        elif op == "simplify":
            from ogr_core.geometry.cleanup import simplify_boundary
            if tolerance is None:
                raise InvalidArgument("simplify needs tolerance (m).")
            try:
                new = simplify_boundary(
                    b, coerce_value(tolerance, float, "tolerance"))
            except ValueError as exc:
                raise InvalidArgument(str(exc)) from None
            notes.append(f"{len(b.polyline.vertices)} -> "
                         f"{len(new.polyline.vertices)} vertices.")
        elif op == "change_type":
            from ogr_core.geometry.transforms import convert_boundary
            from ogr_core.project.rules import conversion_refusal
            target = boundary_type(new_type)
            # v0.1.455 (D410) -- the rule the window asks too, with the same
            # sentences, instead of taking the boundary out of the model to
            # ask it
            why = conversion_refusal(project, b, target)
            if why is not None:
                from ..self_contact import refusal_text
                raise Conflict(refusal_text(why))
            new = convert_boundary(b, target)
            # v0.1.507 (D443) -- the links of the materials follow or are
            # cleared by the core's rule, applied below once every check of
            # the edit has passed (the step is atomic all the same)
            relink_to = target
        elif op == "block_object":
            new.block_object = (_block_object_spec(block_object, b.btype)
                                if block_object is not None else None)
            if b.btype.name != "BLOCK_SEARCH_OBJECT":
                raise InvalidArgument(
                    f"block_object is only read for a Block Search object, "
                    f"not a {b.btype.display_name}.")
        # v0.1.232 (D109) — whatever the edit, a Block Search object has to
        # stay one its geometry can be: moving a vertex of a Polyline so it
        # doubles back is refused here, with the reason, not at compute.
        _check_block_object(new)
        # v0.1.508 (D444) -- the core's rule of the geometry (OGR Core
        # 0.2.14, ``rules.SELF_INTERSECTING``, the sentence this door wrote
        # by hand), which the window's Convert Tool to Boundary asks too
        # v0.1.622 (D526) -- and where, unless the boundary was like that
        # already: a file can bring one, and its edits are how it is mended
        from ..self_contact import (contact_of, contact_text, edit_refusal,
                                    refusal_text)
        why = edit_refusal(b, new)
        if why is not None:
            raise InvalidArgument(refusal_text(why))
        contact = contact_of(new.polyline)
        if contact is not None:
            notes.append(contact_text(contact,
                                      f"The {new.btype.display_name}"))
        # A vertex moved onto the first one of a closed ring is the closing
        # vertex again (v0.1.197: never stored).
        drop_closing_vertex(new.polyline)
        if relink_to is not None:
            from ogr_core.project.rules import relink_on_conversion

            from ..link_notes import link_change_notes
            notes.extend(link_change_notes(
                relink_on_conversion(project, b, relink_to), relink_to))
        project.boundaries[idx] = new
        project._notify("boundary_modified")
        return {"boundary": boundary_info(new, with_vertices=True),
                "regions": len(project.resolve_regions()), "notes": notes}

    # v0.1.434 (D412) -- the name with its code: the same English, and the
    # window says it in the reader's language
    from ogr_core.project.step_names import EDIT_BOUNDARY, step_name
    return ws.mutate(project_id, step_name(EDIT_BOUNDARY, op=op), edit)


# ----------------------------------------------------------------------
# Materials
# ----------------------------------------------------------------------
def _drawdown_envelope(raw):
    """A rapid-drawdown strength envelope from {'kind': 'r', 'c_r',
    'phi_r_deg'} or {'kind': 'kc1', 'd', 'psi_deg'}; None clears it.
    v0.1.200 (spec 008, F3a)."""
    from ogr_core.materials.drawdown_envelopes import (Kc1Envelope,
                                                       REnvelope)

    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise InvalidArgument("drawdown_envelope is {'kind': 'r', 'c_r', "
                              "'phi_r_deg'}, {'kind': 'kc1', 'd', "
                              "'psi_deg'} or null.")
    kind = raw.get("kind")
    keys = {"r": ("c_r", "phi_r_deg"), "kc1": ("d", "psi_deg")}
    if kind not in keys:
        raise unknown("drawdown_envelope kind", kind, list(keys))
    extra = [k for k in raw if k not in ("kind",) + keys[kind]]
    if extra:
        raise InvalidArgument(f"A {kind} envelope reads {keys[kind]}, not "
                              f"{extra}.")
    c_name, a_name = keys[kind]
    c = coerce_value(raw.get(c_name, 0.0), float, c_name)
    a = coerce_value(raw.get(a_name, 0.0), float, a_name)
    if c < 0 or not 0 <= a < 90:
        raise InvalidArgument(f"{c_name} cannot be negative and {a_name} "
                              f"must be in [0, 90) degrees.")
    return (REnvelope(c_r=c, phi_r_deg=a) if kind == "r"
            else Kc1Envelope(d=c, psi_deg=a))


def _envelope_notes(project, m) -> list[str]:
    """Rule 7: say when the envelope just set is read by nothing."""
    from ogr_slip2d.rapid_drawdown import MULTISTAGE_METHODS

    if m.drawdown_envelope is None:
        return []
    gw = project.settings.groundwater
    if (gw.rapid_drawdown and gw.rapid_drawdown_method in MULTISTAGE_METHODS
            and m.undrained_behaviour):
        return []
    return [f"The drawdown envelope is read only by the multi-stage rapid "
            f"drawdown methods ({', '.join(MULTISTAGE_METHODS)}) for a "
            f"material with undrained_behaviour; {m.name} is not analysed "
            f"that way now."]


def _apply_material_fields(project, m, fields: dict, *, creating: bool
                           ) -> list[str]:
    """Write validated ``fields`` onto material ``m``; returns notes."""
    from ogr_core.geometry import BoundaryType
    from ogr_core.project.rules import water_surface_model

    hints = type_hints(type(m))
    notes = []
    for key, raw in fields.items():
        if key in _MATERIAL_ELSEWHERE:
            raise InvalidArgument(
                f"{key} is edited by {_MATERIAL_ELSEWHERE[key]}.",
                hint=f"Call {_MATERIAL_ELSEWHERE[key]}(material=...).")
        if key == "drawdown_envelope":
            m.drawdown_envelope = _drawdown_envelope(raw)
            continue
        if key not in _MATERIAL_FIELDS:
            from ..errors import did_you_mean
            hint = did_you_mean(key, _MATERIAL_FIELDS)
            raise InvalidArgument(
                f"{key!r} is not a material property.",
                hint=(hint + " " if hint else "")
                + f"Properties: {', '.join(_MATERIAL_FIELDS)}.")
        value = coerce_value(raw, hints[key], key)
        if key == "name" and not str(value).strip():
            raise InvalidArgument("name cannot be empty.")
        setattr(m, key, value)

    # A water surface only means something to the two surface models, and
    # pointing at one picks the model (the interface's rule, moved).
    pp = m.pore_pressure.value
    if "water_surface_id" in fields and m.water_surface_id:
        surf = next((b for b in project.boundaries
                     if b.id == m.water_surface_id), None)
        if surf is None or surf.btype not in (BoundaryType.WATER_TABLE,
                                              BoundaryType.PIEZOMETRIC):
            raise InvalidArgument(
                f"water_surface_id {m.water_surface_id!r} is not a water "
                f"table or piezometric line of this model.")
        model = water_surface_model(project, m.water_surface_id)
        if "pore_pressure" in fields and m.pore_pressure != model:
            raise Conflict(
                f"pore_pressure {pp!r} contradicts the water surface, which "
                f"is a {surf.btype.display_name} ({model.value!r}).",
                hint="Leave pore_pressure out; it follows the surface.")
        m.pore_pressure = model
    elif ("water_surface_id" in fields and not m.water_surface_id
          and "pore_pressure" not in fields
          and m.pore_pressure.value in ("water_table", "piezometric")):
        # Clearing the surface clears the model it set — the same thing
        # unticking a material in the Assign dialog does.
        from ogr_core.materials import PorePressureType
        m.pore_pressure = PorePressureType.NONE
    elif m.pore_pressure.value in ("water_table", "piezometric") and \
            not m.water_surface_id:
        notes.append(f"{m.name!r} uses {m.pore_pressure.value!r} pore "
                     f"pressure but points at no water surface, so u = 0.")
    pp = m.pore_pressure.value
    if m.water_surface_id and m.pore_pressure.value not in (
            "water_table", "piezometric"):
        raise Conflict(
            f"water_surface_id is only read with pore_pressure "
            f"'water_table' or 'piezometric' (it is {pp!r}).")
    if "ru" in fields and pp != "ru":
        raise Conflict("ru is only read with pore_pressure='ru'.")
    if "constant_u" in fields and pp != "constant":
        raise Conflict("constant_u is only read with "
                       "pore_pressure='constant'.")
    if "sat_unit_weight" in fields and not m.use_sat_unit_weight:
        notes.append("sat_unit_weight is only used below the water surface "
                     "when use_sat_unit_weight is true, which it is not.")
    if "b_bar" in fields and not m.undrained_behaviour:
        notes.append("b_bar only applies with undrained_behaviour=true.")
    if "drawdown_envelope" in fields:
        notes += _envelope_notes(project, m)
    if m.anisotropic_surface_id and not any(
            b.id == m.anisotropic_surface_id
            and b.btype == BoundaryType.ANISOTROPIC_SURFACE
            for b in project.boundaries):
        raise InvalidArgument("anisotropic_surface_id is not an "
                              "anisotropic surface of this model.")
    # v0.1.225 (D218) — the dialog's rule, moved: only the models that read
    # a surface may link one; anything else would be a setting that decides
    # nothing (and Generalized Anisotropic reads absolute inclinations).
    from ogr_core.project.rules import (SURFACE_READING_MODEL_IDS,
                                        reads_anisotropic_surface)
    if m.anisotropic_surface_id and "anisotropic_surface_id" in fields \
            and not reads_anisotropic_surface(m.strength):
        raise Conflict(
            f"anisotropic_surface_id is read only by "
            f"{sorted(SURFACE_READING_MODEL_IDS)}; this material uses "
            f"{getattr(m.strength, 'MODEL_ID', '?')!r}.",
            hint="Leave anisotropic_surface_id out (or null).")
    return notes


def _link_rules_by_name(project, strength):
    """A strength spec whose Generalized Anisotropic rules may name the
    material they take by ``material`` (name or id), rewritten with the
    ``material_id`` and a snapshot of that material's strength (v0.1.228,
    D218b). v0.1.248 (D231a): the ``base`` and the ``joints`` of "Angle or
    Surface" too. Anything else is returned as it is."""
    if not isinstance(strength, dict) or (
            strength.get("model") or strength.get("model_id")
    ) != "generalized_anisotropic":
        return strength

    def link(entry, who):
        if not (isinstance(entry, dict) and "material" in entry):
            return entry
        ref = entry["material"]
        src = next((m for m in project.materials
                    if m.id == ref or (isinstance(ref, str) and
                                       m.name.strip().lower()
                                       == ref.strip().lower())), None)
        if src is None:
            raise InvalidArgument(
                f"{who} links {ref!r}, which is not a material of this "
                f"model.",
                hint="Create the linked material first (in model_define, "
                     "earlier in the materials list).")
        entry = {k: v for k, v in entry.items() if k != "material"}
        entry["material_id"] = src.id
        entry["model"] = src.strength.to_dict()
        return entry

    out = dict(strength)
    if isinstance(strength.get("rules"), list):
        out["rules"] = [link(r, f"Rule {i}")
                        for i, r in enumerate(strength["rules"], start=1)]
    if isinstance(strength.get("base"), dict):
        out["base"] = link(strength["base"], "The base")
    if isinstance(strength.get("joints"), list):
        out["joints"] = [link(j, f"Joint {i}")
                         for i, j in enumerate(strength["joints"], start=1)]
    return out


def _check_links(project, m):
    """v0.1.228 (D218b) — ``rules.generalized_links_refusal``; v0.1.249
    (D231b) — and ``rules.generalized_surfaces_refusal``."""
    from ogr_core.project.rules import (generalized_links_refusal,
                                        generalized_surfaces_refusal)
    why = generalized_links_refusal(m, list(project.materials) + (
        [] if m in project.materials else [m]))
    if why is None:
        why = generalized_surfaces_refusal(m, project)
    if why is not None:
        raise InvalidArgument(why.message)


def _parent_water_notes(m) -> list:
    """Rule 7 (v0.1.247, D230): ``use_parent_water`` false on a Generalized
    Anisotropic material none of whose ranges links a material changes
    nothing, since a range with its own model has no water of its own. Said
    rather than refused: the dialog greys the switch out for the same
    reason, and linking a range later makes it count."""
    st = getattr(m, "strength", None)
    if getattr(st, "use_parent_water", True) is not False:
        return []
    # v0.1.248 (D231a) -- "Angle or Surface" always takes the parent's water.
    if getattr(st, "angle_or_surface", False):
        return [f"{m.name!r}: use_parent_water=false changes nothing with the "
                f"Angle or Surface input, which always takes this material's "
                f"water."]
    if any(isinstance(r, dict) and r.get("material_id")
           for r in getattr(st, "rules", None) or []):
        return []
    return [f"{m.name!r}: use_parent_water=false changes nothing while no "
            f"range links a material; every base keeps this material's "
            f"water."]


def _new_material(project, name, strength, fields):
    from ogr_core.materials import Material

    from ..catalog import strength_from_spec

    if not isinstance(name, str) or not name.strip():
        raise InvalidArgument("A new material needs a name.")
    if strength is None:
        raise InvalidArgument(
            "A new material needs a strength model.",
            hint="e.g. strength={'model': 'mohr_coulomb', 'params': "
                 "{'cohesion': 10, 'friction_angle': 30}}; see "
                 "catalog('strength_models').")
    if any(m.name.strip().lower() == name.strip().lower()
           for m in project.materials):
        raise Conflict(f"A material named {name!r} exists.",
                       hint=f"Pass material={name!r} to update it.")
    if len(project.materials) >= project.settings.max_materials:
        raise Conflict(f"The model already has the maximum of "
                       f"{project.settings.max_materials} materials.")
    m = Material(name=name.strip(), strength=strength_from_spec(
        _link_rules_by_name(project, strength), name.strip()))
    # v0.1.299 (D297) — a colour no material of the model uses yet; a
    # ``color`` in ``fields`` still wins below
    from ogr_core.materials.palette import next_material_color
    m.color = next_material_color(x.color for x in project.materials)
    _check_links(project, m)
    notes = _apply_material_fields(project, m, fields, creating=True)
    notes += _parent_water_notes(m)
    project.add_material(m)
    return m, notes


@operation("material_set", toolset="model", mutates=True)
def material_set(ws, project_id: Optional[str] = None,
                 material: Optional[str] = None,
                 name: Optional[str] = None,
                 strength: Optional[dict] = None,
                 properties: Optional[dict] = None) -> dict:
    """Create a material (name + strength) or update one (material=...)."""
    from ..catalog import strength_from_spec

    fields = dict(properties or {})

    def edit(project):
        if material is None:
            m, notes = _new_material(project, name, strength, fields)
            created = True
        else:
            m = find_material(project, material)
            created = False
            if name is not None:
                if any(o is not m and o.name.strip().lower()
                       == name.strip().lower() for o in project.materials):
                    raise Conflict(f"Another material is named {name!r}.")
                fields["name"] = name
            cleared = []
            if strength is not None:
                # v0.1.421 (D363) -- the name it will have, for a refusal
                m.strength = strength_from_spec(
                    _link_rules_by_name(project, strength),
                    fields.get("name", m.name))
                _check_links(project, m)
                # v0.1.225 (D218) — what the dialog does when a material
                # leaves a model that reads a surface: the link goes, since
                # nothing would read it.
                from ogr_core.project.rules import reads_anisotropic_surface
                if (m.anisotropic_surface_id
                        and "anisotropic_surface_id" not in fields
                        and not reads_anisotropic_surface(m.strength)):
                    m.anisotropic_surface_id = None
                    cleared.append(
                        "anisotropic_surface_id was cleared: the new "
                        "strength model does not read an anisotropic "
                        "surface.")
            notes = _apply_material_fields(project, m, fields,
                                           creating=False) + cleared
            if strength is not None:
                notes += _parent_water_notes(m)
            project._notify("material_modified")
        # v0.1.228 (D218b) — the snapshots of the ranges that link a
        # material follow it, for display; the analysis resolves them anyway.
        from ogr_core.project import resolve_generalized_links
        resolve_generalized_links(project.materials)
        return {"material": material_info(m), "created": created,
                "notes": notes}

    return ws.mutate(project_id, "Set material", edit)


@operation("material_delete", toolset="model", mutates=True)
def material_delete(ws, material: str, project_id: Optional[str] = None,
                    reassign_to: Optional[str] = None,
                    force: bool = False) -> dict:
    """Delete a material; refuses while regions or layers use it."""
    def edit(project):
        m = find_material(project, material)
        target = find_material(project, reassign_to) \
            if reassign_to is not None else None
        if target is m:
            raise InvalidArgument("reassign_to is the material being "
                                  "deleted.")
        # v0.1.286 (D287) — the uses are the rule's, so that the window's
        # materials dialog refuses what this refuses. A Generalized
        # Anisotropic range that links it is a use too (D218b), and the
        # base and the joints of "Angle or Surface" (D231a).
        from ogr_core.project.rules import material_users
        refs_assign, refs_layers, refs_links = material_users(project, m.id)
        is_default = project.materials and project.materials[0] is m
        if (refs_assign or refs_layers or refs_links) and target is None \
                and not force:
            raise Conflict(
                f"{m.name!r} is used by {len(refs_assign)} region "
                f"assignment(s), {len(refs_layers)} weak layer(s) and "
                f"{len(refs_links)} Generalized Anisotropic range(s).",
                hint="Pass reassign_to='<material>' to move them, or "
                     "force=true to drop them (a range keeps the strength "
                     "it had, unlinked).")
        if refs_links and target is not None and hasattr(
                target.strength, "children_items"):
            raise Conflict(
                f"{target.name!r} is a Generalized Anisotropic material; a "
                f"range cannot link it.")
        # New rule dicts rather than edits in place: a copy made through
        # ``to_dict`` (the analysis copy, an imported material) shares them.
        for g in {id(g): g for g, _r in refs_links}.values():
            new_children = {}
            for key, rule in g.strength.children_items():
                if isinstance(rule, dict) and rule.get("material_id") == m.id:
                    rule = dict(rule)
                    if target is not None:
                        rule["material_id"] = target.id
                    else:
                        rule.pop("material_id", None)
                    new_children[key] = rule
            g.strength = g.strength.with_children(new_children)
        for a in refs_assign:
            if target is not None:
                a["material_id"] = target.id
        if target is None:
            project.region_assignments = [
                a for a in project.region_assignments
                if a.get("material_id") != m.id]
        for b in refs_layers:
            b.material_id = target.id if target is not None else None
        project.materials = [x for x in project.materials if x is not m]
        if refs_links:
            from ogr_core.project import resolve_generalized_links
            resolve_generalized_links(project.materials)
        project._notify("material_removed")
        notes = []
        if is_default and project.materials:
            notes.append(
                f"{m.name!r} was the FIRST material, which every unassigned "
                f"region takes; they now take "
                f"{project.materials[0].name!r}.")
        return {"deleted": m.name, "reassigned_to":
                target.name if target else None,
                "notes": notes, "regions": regions_info(project)}

    return ws.mutate(project_id, "Delete material", edit)


@operation("material_assign", toolset="model", mutates=True)
def material_assign(ws, material: str, x: float, y: float,
                    project_id: Optional[str] = None) -> dict:
    """Paint a material onto the region containing (x, y)."""
    px = coerce_value(x, float, "x")
    py = coerce_value(y, float, "y")

    def edit(project):
        m = find_material(project, material)
        if not project.assign_material_at(px, py, m.id):
            regions = regions_info(project)
            raise InvalidArgument(
                f"({px}, {py}) is not inside any region of the model.",
                hint="A point in each region: " + "; ".join(
                    f"#{r['index']} {r['inside_point']} ({r['material']})"
                    for r in regions) if regions else
                "The model has no regions yet: add an External boundary.")
        return {"material": m.name, "regions": regions_info(project)}

    return ws.mutate(project_id, "Assign material", edit)


# ----------------------------------------------------------------------
# The whole model in one call
# ----------------------------------------------------------------------
_SPEC_KEYS = ("name", "replace", "external", "material_boundaries",
              "materials", "water_table", "piezometric_lines",
              "tension_crack", "settings")


def _water_spec(raw, where):
    if isinstance(raw, dict):
        if "points" not in raw:
            raise InvalidArgument(f"{where} needs 'points'.")
        return raw["points"], raw.get("materials", "all")
    return raw, "all"


@operation("model_define", toolset="model", mutates=True)
def model_define(ws, spec: dict, project_id: Optional[str] = None) -> dict:
    """Build (or rebuild) a whole model from one declarative spec."""
    from ogr_core.geometry import BoundaryType

    if not isinstance(spec, dict):
        raise InvalidArgument("spec must be an object.")
    stray = [k for k in spec if k not in _SPEC_KEYS]
    if stray:
        from ..errors import did_you_mean
        hint = did_you_mean(stray[0], _SPEC_KEYS)
        raise InvalidArgument(
            f"{stray[0]!r} is not a key of the model spec.",
            hint=(hint + " " if hint else "") + f"Keys: {list(_SPEC_KEYS)}.")
    replace = spec.get("replace", True)

    def edit(project):
        notes = []
        if "name" in spec:
            project.name = str(spec["name"])
        if replace:
            project.boundaries = []
            project.materials = []
            project.region_assignments = []
            project.invalidate_regions_cache()
        if "external" in spec:
            ext = project.external_boundary()
            b = _make_boundary(BoundaryType.EXTERNAL, spec["external"])
            if ext is not None:
                project.boundaries[project.boundaries.index(ext)] = b
            else:
                project.add_boundary(b)
        for i, mb in enumerate(spec.get("material_boundaries", []) or []):
            # A list of points is a layer edge; {"points": [...],
            # "closed": true} is a lens (v0.1.197).
            closed = None
            if isinstance(mb, dict):
                extra = set(mb) - {"points", "closed"}
                if extra or "points" not in mb:
                    raise InvalidArgument(
                        f"material_boundaries[{i}] is a list of points or "
                        f"{{'points': [...], 'closed': true}}.")
                closed = coerce_value(mb.get("closed", False), bool,
                                      f"material_boundaries[{i}].closed")
                mb = mb["points"]
            project.add_boundary(_make_boundary(BoundaryType.MATERIAL, mb,
                                                closed=closed))
        if project.external_boundary() is None:
            raise InvalidArgument("The model needs an 'external' boundary.")
        if not project.resolve_regions():
            raise InvalidArgument(
                "The External boundary encloses no valid region.",
                hint="Give at least three non-collinear points in order.")

        mats = spec.get("materials", []) or []
        if not isinstance(mats, list):
            raise InvalidArgument("materials must be a list.")
        placements = []
        for j, entry in enumerate(mats):
            if not isinstance(entry, dict):
                raise InvalidArgument(f"materials[{j}] must be an object.")
            entry = dict(entry)
            at = entry.pop("at", None)
            nm = entry.pop("name", None)
            st = entry.pop("strength", None)
            m, mnotes = _new_material(project, nm, st, entry)
            notes.extend(mnotes)
            if at is not None:
                pts_at = [at] if (isinstance(at, (list, tuple)) and at
                                  and not isinstance(at[0], (list, tuple,
                                                             dict))) else at
                for k, pt in enumerate(pts_at):
                    placements.append((m, point(pt, f"materials[{j}].at"
                                                    f"[{k}]")))
        for m, (x, y) in placements:
            if not project.assign_material_at(x, y, m.id):
                raise InvalidArgument(
                    f"materials: the point ({x}, {y}) for {m.name!r} is not "
                    f"inside any region.",
                    hint="A point in each region: " + "; ".join(
                        f"{r['inside_point']}" for r in regions_info(project)))

        if "water_table" in spec and spec["water_table"] is not None:
            pts, to = _water_spec(spec["water_table"], "water_table")
            wt = _make_boundary(BoundaryType.WATER_TABLE, pts)
            _check_allowed(project, BoundaryType.WATER_TABLE)
            project.add_boundary(wt)
            _assign_water(project, wt, to)
        for i, raw in enumerate(spec.get("piezometric_lines", []) or []):
            pts, to = _water_spec(raw, f"piezometric_lines[{i}]")
            pl = _make_boundary(BoundaryType.PIEZOMETRIC, pts)
            project.add_boundary(pl)
            _assign_water(project, pl, to)
        if spec.get("tension_crack"):
            _check_allowed(project, BoundaryType.TENSION_CRACK)
            project.add_boundary(_make_boundary(
                BoundaryType.TENSION_CRACK, spec["tension_crack"]))

        if spec.get("settings"):
            from ..settings_schema import apply_changes
            apply_changes(project, spec["settings"])

        regions = regions_info(project)
        placed = {m.id for m, _ in placements}
        for idx, m in enumerate(project.materials):
            if idx > 0 and m.id not in placed:
                notes.append(f"{m.name!r} has no 'at' point and is used by "
                             f"no region.")
        defaulted = [r for r in regions if r["how"] ==
                     "default_first_material"]
        if defaulted and len(project.materials) > 1:
            notes.append(
                f"{len(defaulted)} region(s) were not assigned and take the "
                f"first material, {project.materials[0].name!r}.")
        return {"boundaries": [boundary_info(b, with_vertices=False)
                               for b in project.boundaries],
                "materials": [material_info(m) for m in project.materials],
                "regions": regions, "notes": notes}

    return ws.mutate(project_id, "Define model", edit)


# ----------------------------------------------------------------------
# The External boundary as a whole, and the geometry's health
# ----------------------------------------------------------------------
@operation("external_reshape", toolset="model", mutates=True)
def external_reshape(ws, project_id: Optional[str] = None,
                     offset: Optional[float] = None,
                     points_xy: Optional[list] = None,
                     keep_removed_as_material: bool = False,
                     snap_tolerance: float = 1e-3) -> dict:
    """Expand or shrink the External boundary: by a parallel offset, or by a
    polyline whose two ends lie on it (fill or excavation)."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_core.geometry.expand_shrink import (ExpandShrinkError,
                                                 apply_expand_shrink,
                                                 apply_external_offset)

    if (offset is None) == (points_xy is None):
        raise InvalidArgument("Give exactly one of offset (m, + expands) "
                              "or points_xy (a polyline from the External "
                              "to the External).")

    def edit(project):
        from ogr_core.geometry.cleanup import model_tolerance
        if project.external_boundary() is None:
            raise Conflict("The model has no External boundary.")
        try:
            if offset is not None:
                d = coerce_value(offset, float, "offset")
                if d == 0:
                    raise InvalidArgument("offset is zero.")
                apply_external_offset(project, d)
                mode = "expand" if d > 0 else "shrink"
                removed = None
            else:
                rel = coerce_value(snap_tolerance, float, "snap_tolerance")
                if not 0 < rel < 0.1:
                    raise InvalidArgument("snap_tolerance is a fraction of "
                                          "the model size, in (0, 0.1).")
                tol = model_tolerance(project.boundaries, rel=rel)
                drawn = Polyline(vertices=[Vertex(x, y) for x, y in
                                           points(points_xy, "points_xy")],
                                 closed=False)
                res = apply_expand_shrink(
                    project, drawn,
                    keep_removed_as_material=coerce_value(
                        keep_removed_as_material, bool,
                        "keep_removed_as_material"),
                    tolerance=tol)
                mode, removed = res.mode, res.removed_arc
        except (ExpandShrinkError, ValueError) as exc:
            raise InvalidArgument(str(exc)) from None
        ext = project.external_boundary()
        from ..self_contact import contact_of, contact_text
        contact = contact_of(ext.polyline)
        if contact is not None:
            raise InvalidArgument(contact_text(contact, "The result"),
                                  hint="Use a smaller offset or another "
                                       "polyline.")
        return {"mode": mode,
                "external": boundary_info(ext, with_vertices=True),
                "kept_as_material": bool(removed is not None
                                         and keep_removed_as_material),
                "regions": regions_info(project)}

    return ws.mutate(project_id, "Reshape External boundary", edit)


@operation("slope_angle_change", toolset="model", mutates=True)
def slope_angle_change(ws, toe: Any, crest: Any,
                       project_id: Optional[str] = None,
                       change_deg: Optional[float] = None,
                       target_deg: Optional[float] = None,
                       mode: str = "horizontal",
                       keep_benches: Optional[bool] = None) -> dict:
    """Change the overall angle of the slope face between two External
    vertices (the toe and the crest); only the face moves."""
    from ogr_core.geometry.slope_angle import MODES, change_slope_angle

    if mode not in MODES:
        raise unknown("mode", mode, MODES)
    kwargs = {"mode": mode}
    for key, val in (("change_deg", change_deg), ("target_deg", target_deg)):
        if val is not None:
            kwargs[key] = coerce_value(val, float, key)
    if keep_benches is not None:
        kwargs["keep_benches"] = coerce_value(keep_benches, bool,
                                              "keep_benches")

    def _ref(v, where):
        if isinstance(v, bool):
            raise InvalidArgument(f"{where} is a vertex index or [x, y].")
        if isinstance(v, int):
            return v
        return tuple(point(v, where))

    toe_ref, crest_ref = _ref(toe, "toe"), _ref(crest, "crest")

    def edit(project):
        try:
            out = change_slope_angle(project, toe_ref, crest_ref, **kwargs)
        except ValueError as exc:
            raise InvalidArgument(str(exc)) from None
        ext = project.external_boundary()
        return {**{k: v for k, v in out.items() if k != "face"},
                "face_vertices": out["face"],
                "external": boundary_info(ext, with_vertices=True),
                "regions": regions_info(project)}

    return ws.mutate(project_id, "Change slope angle", edit)


@operation("geometry_cleanup", toolset="model", mutates=True)
def geometry_cleanup(ws, project_id: Optional[str] = None,
                     apply: bool = False,
                     simplify_tolerance: float = 0.0) -> dict:
    """Report the geometry's problems (duplicates, boundaries that cross,
    touch or fold back on themselves and where, crossings between boundaries, ends of a material boundary extended to
    the external one); with apply=true remove duplicate vertices (and
    simplify if a tolerance is given)."""
    from ogr_core.geometry.cleanup import (cleanup_boundaries,
                                           inspect_boundaries)

    eps = coerce_value(simplify_tolerance, float, "simplify_tolerance")
    if eps < 0:
        raise InvalidArgument("simplify_tolerance cannot be negative.")
    if eps and not apply:
        raise InvalidArgument("simplify_tolerance only acts with "
                              "apply=true.")
    with ws.reading(project_id, "geometry_cleanup") as project:
        report = inspect_boundaries(project.boundaries)
    if not coerce_value(apply, bool, "apply"):
        return {"applied": False, **report}

    def edit(project):
        from ..self_contact import contact_of, contact_text
        clean = [contact_of(b.polyline) is None for b in project.boundaries]
        done = cleanup_boundaries(project.boundaries,
                                  tol=report["tolerance"],
                                  simplify_epsilon=eps)
        for b, was_clean in zip(project.boundaries, clean):
            contact = contact_of(b.polyline)
            if was_clean and contact is not None:
                raise InvalidArgument(
                    "With that simplification, " + contact_text(
                        contact, f"{b.btype.display_name} {b.id}"),
                    hint="Use a smaller simplify_tolerance.")
            need = _MIN_VERTICES.get(b.btype.name,
                                     3 if b.polyline.closed else 2)
            if len(b.polyline.vertices) < need:
                raise InvalidArgument(
                    f"That simplification leaves {b.btype.display_name} "
                    f"{b.id} with {len(b.polyline.vertices)} vertices; use "
                    f"a smaller simplify_tolerance.")
        project._notify("geometry_changed")
        return {"applied": True,
                "duplicates_removed": done["duplicates_removed"],
                "after": inspect_boundaries(project.boundaries)}

    return ws.mutate(project_id, "Geometry cleanup", edit)
