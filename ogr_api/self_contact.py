# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""A boundary that crosses, touches or folds back on itself, said in words
(v0.1.622, D526).

The rule is the core's (``ogr_core.geometry.cleanup.self_contact`` and
``ogr_core.project.rules.polyline_refusal``, OGR Core 0.2.36), and so is the
owner's decision of 2026-12-25 on it: such a boundary is refused when it
enters the model, and a file that already has one opens and says so. This is
the ONE place that says where it happens, for the window and for the agent.
No Qt: the window hands its ``tr`` and its label of a boundary.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Callable, Optional

CROSSES_AT = "{0} crosses itself at ({1:.3f}, {2:.3f})."
TOUCHES_AT = ("{0} touches itself or folds back on itself at "
              "({1:.3f}, {2:.3f}).")
#: After the core's own sentence, which says what and not where.
AT = "It is at ({0:.3f}, {1:.3f})."
NO_REGIONS = ("With it the model has no regions, so no surface can be "
              "analysed.")


@lru_cache(maxsize=256)
def _contact(points: tuple, closed: bool):
    from ogr_core.geometry import Polyline, Vertex
    from ogr_core.geometry.cleanup import self_contact
    return self_contact(Polyline(vertices=[Vertex(x, y) for x, y in points],
                                 closed=closed))


def contact_of(polyline):
    """``self_contact`` of ``polyline``, remembered by its vertices.

    The window asks it of every boundary after each edit, and the cost grows
    with the square of the vertices (8 s for the 5000 of a dense drawing):
    only the boundary that changed is worked out again."""
    return _contact(tuple((v.x, v.y) for v in polyline.vertices),
                    bool(polyline.closed))


def contact_text(contact, label: str,
                 translate: Optional[Callable[[str], str]] = None) -> str:
    """What the boundary named ``label`` does to itself, and where."""
    from ogr_core.geometry.cleanup import CROSSES
    t = translate or (lambda s: s)
    return t(CROSSES_AT if contact.kind == CROSSES else TOUCHES_AT).format(
        label, *contact.point)


def refusal_text(refusal,
                 translate: Optional[Callable[[str], str]] = None) -> str:
    """The core's sentence of a ``self_intersecting`` refusal, and where."""
    t = translate or (lambda s: s)
    said = t(refusal.message)
    if refusal.point is None:
        return said
    return said + " " + t(AT).format(*refusal.point)


def edit_refusal(before, after):
    """Why an edit that turns the boundary ``before`` into ``after`` cannot
    be done, or None: the core's rule, asked only when ``before`` was clean.

    A file can bring a boundary that already meets itself, perhaps in two
    places. Its edits are how it is put right, one vertex at a time, and
    moving it does not make the edit the one to blame."""
    from ogr_core.project.rules import polyline_refusal
    why = polyline_refusal(after.btype, after.polyline)
    if why is None or why.code != "self_intersecting":
        return None
    if contact_of(before.polyline) is not None:
        return None
    return why


def contact_notes(project,
                  translate: Optional[Callable[[str], str]] = None,
                  label: Optional[Callable] = None) -> list:
    """One sentence per boundary of ``project`` that meets itself. An
    External that leaves the model without regions is said to."""
    t = translate or (lambda s: s)
    out = []
    for b in project.boundaries:
        contact = contact_of(b.polyline)
        if contact is None:
            continue
        name = (label(b) if label is not None
                else f"Boundary {b.id} ({b.btype.name.lower()})")
        said = contact_text(contact, name, translate)
        if b.btype.name == "EXTERNAL" and not project.resolve_regions():
            said += " " + t(NO_REGIONS)
        out.append(said)
    return out
