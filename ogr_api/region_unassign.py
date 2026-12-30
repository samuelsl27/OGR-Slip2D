# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""Take the material off ONE region (v0.1.632).

A region has no material written on it: the model keeps the clicks that
painted, each with the outline of the region it fell in, and
``Project.resolve_regions`` works the materials out. So erasing the clicks
inside a region is not enough once the model was divided after painting:

* a click also feeds the regions cut out of the one it painted, and erasing
  it would take the material off those neighbours too;
* a region may have its material from a click that is inside a neighbour, and
  then there is nothing inside it to erase.

The rule here is only the outcome: the region is left with no material of its
own, and every other region resolves to what it did. What a click feeds is
never worked out here, it is asked of the core after each change. No Qt.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

#: What :func:`unassign_region_at` answers.
OUTSIDE = "outside"     # (x, y) is in no region: nothing changed
NOTHING = "nothing"     # the region had no material of its own: the same
REMOVED = "removed"

_FIRST = "first-of-the-list"


def unassign_region_at(project, x: float, y: float) -> str:
    """Leave the region at (x, y) without an assigned material, so that it
    takes the first of the list, and every other region as it was."""
    regions = project.resolve_regions()
    target = next((i for i, r in enumerate(regions) if r.contains(x, y)),
                  None)
    if target is None:
        return OUTSIDE
    before = _own_materials(project)
    if before[target] is None:
        return NOTHING

    region = regions[target]
    project.region_assignments = [
        a for a in project.region_assignments
        if not region.contains(a["x"], a["y"])]

    # Still fed by a click outside it: that click takes the outline of the
    # region it is in today, which is not this one. A click that is in no
    # region any more only fed others: it goes.
    for a in _by_overlap(project.region_assignments, region):
        if _own_materials(project)[target] is None:
            break
        if not project.assign_material_at(a["x"], a["y"], a["material_id"]):
            project.region_assignments = [
                other for other in project.region_assignments
                if other is not a]

    # Whoever lost its material on the way gets a click of its own.
    for i, now in enumerate(_own_materials(project)):
        if i != target and now != before[i]:
            px, py = regions[i].inside_point or regions[i].centroid()
            project.assign_material_at(px, py, before[i])

    project.is_dirty = True
    project._notify("assignments_changed")
    return REMOVED


def _own_materials(project) -> list:
    """The id of the material each region was given, None for the ones that
    take the first of the list.

    ``resolve_regions`` hands those the id of the first, the same as a region
    painted with it. So it is asked of a shallow copy with something else at
    the head of the list: whoever answers that has nothing of its own."""
    probe = copy.copy(project)
    probe.materials = [SimpleNamespace(id=_FIRST), *project.materials]
    probe.invalidate_regions_cache()
    return [None if r.material_id == _FIRST else r.material_id
            for r in probe.resolve_regions()]


def _by_overlap(assignments, region) -> list:
    """The assignments whose outline covers part of ``region``, the most
    first: the order in which the core lets them feed it."""
    from shapely.geometry import Polygon

    def ring(polyline):
        return [(v.x, v.y) for v in polyline.vertices]

    shape = Polygon(ring(region.polygon), [ring(h) for h in region.holes])
    found = []
    for a in assignments:
        outline = a.get("footprint")
        if not outline or len(outline) < 3:
            continue
        # buffer(0): an outline kept from an old file may touch itself
        area = Polygon(outline).buffer(0).intersection(shape).area
        if area > 0.0:
            found.append((area, a))
    return [a for _area, a in sorted(found, key=lambda t: -t[0])]
