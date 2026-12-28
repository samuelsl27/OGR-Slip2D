# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Data Tips — phase M1.

Hovering over a material, a support or a load shows its properties. This
was asked for in the opening paragraph of the project brief and had never
been implemented.

Three modes, as the specification describes:

* ``NONE`` — nothing is shown.
* ``MINIMUM`` — the identity only: the name of the material, the type of
  support, the magnitude of a load. Enough to tell two objects apart
  while drawing, without a wall of text following the cursor.
* ``MAXIMUM`` — the full property list.

The text is built here rather than in the canvas so it can be tested
without a display, and so the same wording can be reused for a report or
a tooltip elsewhere. Values carry their **units**, because a cohesion
without kPa is not information.

Author: Samuel Sáez López
"""
from __future__ import annotations
from ogr_gui.i18n import tr
from ogr_gui.labels import (force_application_label, force_orientation_label,
                            load_distribution_label, load_orientation_label,
                            param_label, pore_pressure_label,
                            support_type_label)
from ogr_core.materials.material import PorePressureType

import math
from enum import Enum
from typing import Optional


class DataTipMode(Enum):
    NONE = "none"
    MINIMUM = "min"
    MAXIMUM = "max"


# Unit suffix per parameter name. Anything absent is shown unitless.
_UNITS = {
    "cohesion": "kPa", "friction_angle": "°", "unit_weight": "kN/m³",
    "sat_unit_weight": "kN/m³", "constant_u": "kPa", "phi_b": "°",
    "air_entry_value": "kPa", "sigma_ci": "MPa", "sigma_t": "kPa",
    "undrained_strength": "kPa", "cohesion_top": "kPa",
    "ks": "m/s", "specific_storage": "1/m",
    "anchor_capacity": "kN", "tensile_capacity": "kN",
    "plate_capacity": "kN", "bond_strength": "kN/m",
    "out_of_plane_spacing": "m", "in_plane_spacing": "m",
    "length": "m", "magnitude": "kPa", "magnitude_1": "kPa",
    "magnitude_2": "kPa", "angle_deg": "°",
}


def _fmt(value) -> str:
    if isinstance(value, bool):
        return tr("yes") if value else tr("no")
    if isinstance(value, (int,)) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return "—"
        # Small magnitudes such as permeability need scientific notation
        # to say anything at all; 0.0000010 is not readable.
        if value != 0.0 and abs(value) < 1e-3:
            return f"{value:.3e}"
        return f"{value:.4g}"
    return str(value)


def _line(name: str, value) -> str:
    unit = _UNITS.get(name, "")
    # v0.1.321 (D300) — the key with spaces is the English the tips have
    # always shown; ogr_gui.labels translates it.
    label = param_label(name)
    text = _fmt(value)
    return f"{label}: {text} {unit}".rstrip()


# ======================================================================
def _named(material) -> str:
    return getattr(material, "name", None) or tr("(unnamed material)")


def region_heading(material, number: int) -> str:
    """The head both region tips start with (v0.1.418, D355): «Silty clay
    (region 1)», or the region and that it has no material. The data tip of
    Select said «Silty clay  (region 1)» and the canvas tip of the drawing
    modes «Region / Material: Silty clay / Area», for the same region."""
    if material is None:
        return tr('region {0}\nno material assigned').format(number)
    return f"{_named(material)}  ({tr('region {0}').format(number)})"


def material_tip(material, mode: DataTipMode = DataTipMode.MAXIMUM,
                 region_name: Optional[str] = None) -> str:
    """Properties of a material."""
    if material is None or mode == DataTipMode.NONE:
        return ""
    name = _named(material)
    if mode == DataTipMode.MINIMUM:
        return name
    lines = [name]
    if region_name:
        lines[0] = f"{name}  ({region_name})"
    strength = getattr(material, "strength", None)
    if strength is not None:
        model = getattr(strength, "DISPLAY_NAME", None) or \
            getattr(strength, "MODEL_ID", "")
        if model:
            lines.append(tr('strength: {0}').format(tr(model)))
        for key, value in (getattr(strength, "params", {}) or {}).items():
            lines.append("  " + _line(key, value))
    attrs = ["unit_weight"]
    # v0.1.60 — γsat only appears when the material opts into it; otherwise
    # the tip would show a value the calculation never uses.
    if getattr(material, "use_sat_unit_weight", False):
        attrs.append("sat_unit_weight")
    for attr in attrs:
        v = getattr(material, attr, None)
        if v:
            lines.append(_line(attr, v))
    pp = getattr(material, "pore_pressure", None)
    if pp is not None:
        shown = (pore_pressure_label(pp) if isinstance(pp, PorePressureType)
                 else str(getattr(pp, 'value', pp)))
        lines.append(tr('pore pressure: {0}').format(shown))
    for attr in ("ru", "constant_u", "phi_b", "air_entry_value"):
        v = getattr(material, attr, None)
        if v:
            lines.append(_line(attr, v))
    hyd = getattr(material, "hydraulic", None)
    if hyd is not None:
        lines.append(_line("ks", getattr(hyd, "ks", None)))
    return "\n".join(lines)


def support_tip(support, mode: DataTipMode = DataTipMode.MAXIMUM,
                project=None) -> str:
    """Properties of a support instance.

    v0.1.149 — the type comes from the project's own resolver when a
    project is given. Until this version it was read off
    ``support.support_type``, an attribute no ``SupportInstance`` has,
    so the tip showed the class id and not one parameter. The attribute
    is still honoured for a caller that builds its own object.
    """
    if support is None or mode == DataTipMode.NONE:
        return ""
    stype = getattr(support, "support_type", None)
    if stype is None and project is not None:
        from ogr_core.support import resolve_support_type
        stype = resolve_support_type(project, support)
    if stype is None:
        stype = support
    label = support_type_label(stype) or tr("support")
    if mode == DataTipMode.MINIMUM:
        return str(label)
    lines = [str(label)]
    head = getattr(support, "head", None)
    tail = getattr(support, "tail", None)
    if head is not None and tail is not None:
        lines.append(tr('from ({0:.3f}, {1:.3f}) to ({2:.3f}, {3:.3f})').format(tail.x, tail.y, head.x, head.y))
        lines.append(_line("length", math.dist((tail.x, tail.y),
                                               (head.x, head.y))))
    # v0.1.433 (D411) -- a choice by its label, as Define Support and the
    # Support Properties Table name it: the tip read «modo de rotura: shear»
    # (the owner's decision on the review of 0.1.433)
    from ogr_gui.labels import SUPPORT_CHOICES, support_choice_label
    for key in (getattr(stype, "PARAMETERS", {}) or {}):
        v = getattr(stype, key, None)
        if v is None:
            continue
        if key in SUPPORT_CHOICES:
            lines.append("  %s: %s" % (param_label(key),
                                       support_choice_label(key, v)))
        else:
            lines.append("  " + _line(key, v))
    # v0.1.322 (D300) — the enum's value (``active``) was the text.
    for attr, template, name_of in (
            ("force_application", "application: {0}",
             force_application_label),
            ("force_orientation", "orientation: {0}",
             force_orientation_label)):
        v = getattr(support, attr, None) or getattr(stype, attr, None)
        if v is not None:
            lines.append(tr(template).format(name_of(v)))
    return "\n".join(lines)


def load_tip(load, mode: DataTipMode = DataTipMode.MAXIMUM) -> str:
    """Properties of a distributed or line load."""
    if load is None or mode == DataTipMode.NONE:
        return ""
    # v0.1.321 (D300) — a load is unnamed by default, and the class name
    # (``DistributedLoad``) was what the tip showed.
    # v0.1.436 (D415) — and a load the program named («Dist 20.0 kN/m²»,
    # the magnitude it had when it was created) by its magnitude NOW
    # (``labels.load_label``), which already says it; a line load in kN/m,
    # not kPa: a force per metre of slope, not a pressure.
    from ogr_core.naming import load_has_given_name, load_kind
    from .labels import load_label
    name = load_label(load)
    line = load_kind(load) == "line"
    unit = "kN/m" if line else "kPa"
    mag = getattr(load, "magnitude", None)
    if mag is None:
        mag = getattr(load, "magnitude_1", None)
    if mode == DataTipMode.MINIMUM:
        if mag is None or not load_has_given_name(load):
            return str(name)
        return f"{name}: {_fmt(mag)} {unit}"
    lines = [str(name)]
    for key in ("magnitude", "magnitude_1", "magnitude_2", "angle_deg"):
        v = getattr(load, key, None)
        if v is not None:
            lines.append(_line(key, v) if key == "angle_deg" or not line
                         else f"{param_label(key)}: {_fmt(v)} {unit}")
    v = getattr(load, "orientation", None)
    if v is not None:
        lines.append(tr("orientation: {0}").format(load_orientation_label(v)))
    v = getattr(load, "distribution", None)
    if v is not None:
        lines.append(tr("distribution: {0}").format(
            load_distribution_label(v)))
    start = getattr(load, "start", None)
    end = getattr(load, "end", None)
    point = getattr(load, "point", None)
    if start is not None and end is not None:
        lines.append(tr('from ({0:.3f}, {1:.3f}) to ({2:.3f}, {3:.3f})').format(start.x, start.y, end.x, end.y))
    elif point is not None:
        lines.append(tr('at ({0:.3f}, {1:.3f})').format(point.x, point.y))
    return "\n".join(lines)


def boundary_tip(boundary, mode: DataTipMode = DataTipMode.MAXIMUM) -> str:
    """Identity and size of a boundary."""
    if boundary is None or mode == DataTipMode.NONE:
        return ""
    # v0.1.321 (D300) — the enum name in capitals (``WATER TABLE``) is the
    # English the tip has always shown; tr() gives the Spanish.
    label = tr(getattr(boundary.btype, "name", "boundary").replace("_", " "))
    if mode == DataTipMode.MINIMUM:
        return label
    verts = list(boundary.polyline.vertices)
    length = sum(math.dist((a.x, a.y), (b.x, b.y))
                 for a, b in zip(verts, verts[1:]))
    lines = [label, tr('vertices: {0}').format(len(verts)), _line("length", length)]
    if getattr(boundary.polyline, "closed", False):
        lines.append(tr("closed"))
    return "\n".join(lines)


def surface_tip(search_result, res, mode: DataTipMode = DataTipMode.MAXIMUM,
                project=None, factor_report=None, search_method=None) -> str:
    """What the label of a surface's factor says of it (v0.1.624, D528).

    ``MINIMUM`` is what identifies the surface: the factor and, where it has
    one, its circle. ``MAXIMUM`` adds how it was found, the two moments the
    factor is the ratio of (or why the method has none,
    :mod:`ogr_slip2d.moment_summary`), what its supports put on it and its
    size. ``search_method`` is the search the run made, or None when the
    caller cannot vouch for it.
    """
    if res is None or mode == DataTipMode.NONE:
        return ""
    from ogr_gui.labels import (circle_cells, search_method_label,
                                surface_kind_label)
    from ogr_gui.reported_quantity import (column_caption, column_value,
                                           reported_quantity)
    from ogr_slip2d.interpretation import surface_area, surface_path
    from ogr_slip2d.search import is_user_surface_of

    def row(caption, value, unit=""):
        return f"{caption}: {value} {unit}".rstrip()

    sd = res.surface.to_dict()
    kind, caption = reported_quantity(search_result, factor_report)
    if kind != "fos":
        # each surface of a seismic run has its Ky, not a displacement
        caption = column_caption(search_result, factor_report)
    lines = [row(caption, column_value(search_result, res, factor_report))]
    cx, cy, radius = circle_cells(sd)
    if radius != "—":
        lines.append(row(tr("Centre"), f"({cx}, {cy})", "m"))
        lines.append(row(tr("Radius"), radius, "m"))
    if mode == DataTipMode.MINIMUM:
        return "\n".join(lines)

    how = [surface_kind_label(sd.get("type", "circle"))]
    if is_user_surface_of(search_result, res):
        how.append(tr("defined by the user"))
    elif search_method is not None:
        how.append(search_method_label(search_method))
    if getattr(search_result, "optimized", None) is res:
        how.append(tr("optimised"))
    lines.append(row(tr("Surface"), ", ".join(how)))

    from ogr_slip2d.moment_summary import moment_summary
    m = moment_summary(res, project)
    if m.reason:
        lines.append(row(tr("Resisting and driving moments"),
                         tr("not applicable") + " (" + tr(m.reason) + ")"))
    else:
        lines.append(row(tr("Resisting moment"), _force(m.resisting),
                         "kN·m/m"))
        lines.append(row(tr("Driving moment"), _force(m.driving), "kN·m/m"))
        if m.active_support is not None:
            lines.append(row(tr("Active support moment"),
                             _force(m.active_support), "kN·m/m"))
    summary = (getattr(res, "details", None) or {}).get("support_summary")
    forces = [f[1] for f in (summary or {}).get("forces", ())]
    if forces:
        lines.append(row(tr("Largest single support force"),
                         _force(max(forces)), "kN/m"))
        lines.append(row(tr("Total support force"), _force(sum(forces)),
                         "kN/m"))
    area = surface_area(res)
    if area:
        lines.append(row(tr("Area of the slices"), f"{area:.3f}", "m²"))
        xs = [p[0] for p in surface_path(res)]
        width = max(xs) - min(xs) if xs else 0.0
        if width > 0.0:
            lines.append(row(tr("Horizontal width"), f"{width:.3f}", "m"))
            lines.append(row(tr("Average height"), f"{area / width:.3f}",
                             "m"))
    return "\n".join(lines)


def _force(value) -> str:
    """A force or a moment: two decimals, or its exponent when they would
    say nothing (a moment of 1.85e6 is read by its digits, not by ``%g``)."""
    if value and abs(value) < 0.01:
        return f"{value:.3e}"
    return f"{value:.2f}"


# ======================================================================
def tip_at(project, x: float, y: float,
           mode: DataTipMode = DataTipMode.MAXIMUM,
           radius: float = 1.0) -> str:
    """The data tip for a model position.

    Order of precedence is deliberate: the small, precisely-placed things
    are tested first, because a load arrow sitting on top of a material
    region should describe the arrow — the material is everywhere, the
    arrow is only there.
    """
    if mode == DataTipMode.NONE:
        return ""

    # Loads
    for ld in getattr(project, "line_loads", []):
        pt = getattr(ld, "point", None)
        if pt is not None and math.dist((pt.x, pt.y), (x, y)) <= radius:
            return load_tip(ld, mode)
    for ld in getattr(project, "distributed_loads", []):
        a, b = getattr(ld, "start", None), getattr(ld, "end", None)
        if a is None or b is None:
            continue
        if _near_segment(x, y, a.x, a.y, b.x, b.y) <= radius:
            return load_tip(ld, mode)

    # Supports
    for s in getattr(project, "supports", []):
        h, t = getattr(s, "head", None), getattr(s, "tail", None)
        if h is None or t is None:
            continue
        if _near_segment(x, y, t.x, t.y, h.x, h.y) <= radius:
            return support_tip(s, mode, project=project)

    # Material region under the cursor.
    # v0.1.197 — the RESOLVED regions, the ones the analysis reads: this
    # built its own with ``build_regions``, whose material ids only know
    # closed boundaries, so a region the user had painted was reported as
    # "no material assigned"; and it tested the outer ring only, so a point
    # in a lens named the region around it.
    try:
        resolve = getattr(project, "resolve_regions", None)
        if resolve is not None:
            for i, region in enumerate(resolve()):
                if not _region_contains(region, x, y):
                    continue
                material = _material_of(project, region)
                if material is not None:
                    return material_tip(material, mode,
                                        region_name=tr('region {0}').format(i + 1))
                # A region with no material assigned yet is worth
                # reporting too: "region 2 — no material assigned" tells
                # the user something actionable, whereas silence looks
                # like the tip is broken.
                return (region_heading(None, i + 1)
                        if mode != DataTipMode.MINIMUM
                        else tr('region {0}').format(i + 1))
    except Exception:  # noqa: BLE001
        pass

    # Otherwise, the nearest boundary
    best = None
    for b in getattr(project, "boundaries", []):
        verts = list(b.polyline.vertices)
        for p, q in zip(verts, verts[1:]):
            d = _near_segment(x, y, p.x, p.y, q.x, q.y)
            if d <= radius and (best is None or d < best[0]):
                best = (d, b)
    if best is not None:
        return boundary_tip(best[1], mode)
    return ""


def _near_segment(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 < 1e-30:
        return math.dist((px, py), (ax, ay))
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.dist((px, py), (ax + t * dx, ay + t * dy))


def _region_contains(region, x: float, y: float) -> bool:
    """Point-in-region test, holes included.

    v0.1.197 — ``MaterialRegion.contains`` is the region's own test (outer
    ring, minus its holes); the Shapely/ray-cast code below stays for an
    object that only carries a polygon.
    """
    contains = getattr(region, "contains", None)
    if contains is not None:
        return bool(contains(x, y))
    poly = getattr(region, "polygon", None)
    if poly is None:
        return False
    pts = [(v.x, v.y) for v in poly.vertices]
    if len(pts) < 3:
        return False
    try:
        from shapely.geometry import Point, Polygon
        return Polygon(pts).covers(Point(x, y))
    except Exception:  # noqa: BLE001
        pass
    inside = False
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xint = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xint:
                inside = not inside
    return inside


def _material_of(project, region):
    mat_id = getattr(region, "material_id", None)
    if mat_id is None:
        return None
    for m in getattr(project, "materials", []):
        if m.id == mat_id:
            return m
    return None
