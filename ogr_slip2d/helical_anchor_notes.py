# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What a helical anchor cannot say for itself, said once per analysis.

Three of the reference's own design recommendations are quantitative, and
a model that breaks one produces a number that is arithmetically right and
physically doubtful. The analysis says so rather than adjusting anything:
this project fixes geometry in the model, never inside a calculation.

Same shape and same reasoning as ``ito_matsui_notes`` (v0.1.123): asked
once per analysis, because nothing here can change while a search runs.

v0.1.629 (spec 013, RF-6) -- and a fourth, about the formula and not the
geometry: a set whose plates bear on the whole vertical stress. It is what
every file saved before OGR Core 0.2.38 means, it is kept as it was, and
against the uplift tests in sand whose friction angle is known the plates add
up to 2.9 and 1.9 times what was measured (Tsuha and Aoki 2010; Mitsch and
Clemence 1985, in Perko 2009). Said once per property set, which is where it
is changed, and not once per anchor.

Author: Samuel Sáez López
"""
from __future__ import annotations

from . import note_messages as N
from .note_messages import note as _note

# v0.1.436 (D415) -- a support named with its id kept
from .support_notes import _set, _support, supports_by_type

#: The spacing-to-diameter band the reference recommends. Outside it the
#: three failure types stop describing what they were derived for: too
#: close and the plates cannot mobilise separate bearing bulbs, too far and
#: no cylinder forms between them.
SPACING_RATIO_MIN = 5.0
SPACING_RATIO_MAX = 12.0


def helical_anchor_notes(project, method_ids=()) -> list[str]:
    """Model-level warnings for every helical anchor in the project."""
    from ogr_core.support.helical_anchor import (PLATE_BEARING_OVERBURDEN,
                                                 effective_spacing)

    notes: list[str] = []
    declared = {id(st) for st in getattr(project, "support_types", None) or ()}
    undeclared_said = False
    # v0.1.149 — one pass per resolved SET: two helical-anchor sets of
    # different geometry get their own notes, where before the second
    # was invisible here.
    for stype, sups in supports_by_type(project):
        if getattr(stype, "TYPE_ID", "") != "helical_anchor":
            continue
        diameter = float(getattr(stype, "average_helix_diameter", 0.0))
        width = float(getattr(stype, "shaft_width", 0.0))
        spacing = float(getattr(stype, "helix_spacing", 0.0))
        n = int(getattr(stype, "number_of_helices", 1))

        # v0.1.629 (spec 013, RF-6). An anchor whose class has no set in the
        # project resolves to an object of its own, one per anchor
        # (``SupportType.undeclared``): they are one set to the user.
        if (getattr(stype, "plate_bearing", "") == PLATE_BEARING_OVERBURDEN
                and (id(stype) in declared or not undeclared_said)):
            undeclared_said = undeclared_said or id(stype) not in declared
            notes.append(_note(N.HELICAL_WHOLE_OVERBURDEN,
                               name=_set(stype)))

        # A shaft as wide as the helix leaves no plate. Not a
        # recommendation but an error: every bearing term is then zero and
        # the anchor carries nothing in pullout, which reads as a support
        # that does nothing rather than as a model to correct.
        if width >= diameter > 0.0:
            for sup in sups:
                notes.append(_note(N.HELICAL_NO_PLATE,
                                   name=_support(sup)))
            continue

        if diameter > 0.0 and n >= 2:
            for sup in sups:
                length = sup.length()
                used = effective_spacing(n, spacing, length)
                if used <= 0.0:
                    continue
                # The re-spacing the reference documents for input that
                # does not fit. Silent adjustment is how a model comes to
                # mean something the user never typed.
                if abs(used - spacing) > 1e-9:
                    notes.append(_note(
                        N.HELICAL_RESPACED, n=n,
                        name=_support(sup),
                        spacing=spacing, used=used))
                ratio = used / diameter
                if not (SPACING_RATIO_MIN <= ratio <= SPACING_RATIO_MAX):
                    notes.append(_note(
                        N.HELICAL_SPACING_RATIO,
                        name=_support(sup), ratio=ratio))
    return notes
