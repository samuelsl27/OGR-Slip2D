# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The surfaces whose slices the PDF report prints besides each method's
global minimum (v0.1.635, D533): the ones the user drew and the ones chosen
by hand.

The report printed the slice table of the critical surface of each method
and of no other, so the slices of a surface the user drew -- a published
circle typed in to check it slice by slice -- could be read in no document.
The core prints the tables it is given (``generate_report(surfaces=...)``,
ogr-core 0.2.39) under a caption it does not know how to write: what a
surface is called and which number it is reported by are said here, once,
for the window and for the ``report_generate`` operation.

Author: Samuel Sáez López
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


def user_surfaces(results) -> list:
    """``[(method id, evaluation)]``: the surfaces the user drew, as each
    method analysed them, without the critical one of its method: the report
    prints the slices of that one already."""
    out = []
    for mid, sr in (results or {}).items():
        mine = getattr(sr, "user_evaluations", None) or []
        critical = getattr(sr, "critical", None) if mine else None
        out += [(mid, ev) for ev in mine if ev is not critical]
    return out


def ranked_surfaces(results, ranks) -> list:
    """``[(method id, evaluation)]``: the surfaces of each method at those
    places of its order (``SearchResult.top_n``, 1 being the first), without
    its critical one. A place a method has no surface for gives nothing."""
    ranks = list(ranks or ())
    out = []
    for mid, sr in (results or {}).items():
        ordered = sr.top_n(max(ranks)) if ranks else []
        critical = getattr(sr, "critical", None) if ordered else None
        out += [(mid, ordered[k - 1]) for k in ranks
                if k <= len(ordered) and ordered[k - 1] is not critical]
    return out


def has(results, evaluation) -> bool:
    """Whether ``evaluation`` is one of the surfaces of ``results``. Asked of
    the surface and not of the run that held it: Optimize Surfaces publishes
    a new result with the same evaluations and one more."""
    from ogr_slip2d.search import all_evaluations_of

    return any(ev is evaluation for sr in (results or {}).values()
               for ev in all_evaluations_of(sr))


def without_slices(project, results) -> list:
    """``[(method id, how many)]`` of the surfaces the user drew that a
    method could not divide into slices: they left no evaluation, so they
    have no table, and the notes of the run say why. Only of results that
    are of ``project`` as it is."""
    drawn = sum(len(getattr(project, name, None) or ())
                for name in ("user_surfaces", "user_polylines"))
    out = []
    for mid, sr in (results or {}).items():
        n = drawn - len(getattr(sr, "user_evaluations", None) or ())
        if n > 0:
            out.append((mid, n))
    return out


@dataclass(frozen=True)
class SurfaceName:
    """What the report calls a surface: its method, whose it is when the
    user drew it, where it is, the number the run reports it by and, when a
    check rejected it, that it is not admissible.

    Taken from the run while there is one (:func:`name_surface`) and written
    when it is printed (:meth:`text`): the surface kept from Interpret can
    outlive its run, and the language can change meanwhile."""

    method: str
    by_user: bool
    #: ``("circle", x, y, r)``, ``("ends", x0, y0, x1, y1)`` or ``()``
    place: tuple
    #: "weak_layer" or "composite" when the base leaves that circle or that
    #: line to follow one, "" otherwise
    cut: str
    #: ``(quantity, value, unit)``, or None without a valid result
    number: Optional[tuple]
    admissible: bool

    def text(self, translate=None, method_name=None, *,
             earlier: bool = False) -> str:
        """The caption. ``translate`` and ``method_name`` as
        ``generate_report`` takes them: without them, English. ``earlier``:
        the surface is not of the results the report prints."""
        from ogr_core.report.report_generator import _method_name

        T = translate or (lambda text: text)
        parts = [T("Method: {0}").format(
            (method_name or _method_name)(self.method))]
        if self.by_user:
            parts.append(T("Defined by the user"))
        if self.place:
            kind, *at = self.place
            where = (T("centre ({0:.3f}, {1:.3f}) m, radius {2:.3f} m")
                     if kind == "circle" else
                     T("from ({0:.3f}, {1:.3f}) to ({2:.3f}, {3:.3f}) m")
                     ).format(*at)
            # somebody who checks it by hand without them gets another number
            if self.cut == "weak_layer":
                where += ", " + T("following a weak layer")
            elif self.cut == "composite":
                where += ", " + T("cut by the bottom of the model")
            parts.append(where)
        if self.number is None:
            parts.append(T("without a valid result"))
        else:
            quantity, value, unit = self.number
            shown = "—" if value is None else (
                "%.3f %s" % (value, unit) if unit else "%.4f" % value)
            parts.append("%s = %s" % (T(quantity), shown))
            if not self.admissible:
                parts.append(T("inadmissible"))
        if earlier:
            parts.append(T("of an earlier computation"))
        return " — ".join(parts)


def _number(project, search_result, evaluation, factor_report) -> tuple:
    """The number the run reports a surface by, under its name, as the
    headings of the report write it for a critical surface: its factor (an
    over-design one with a design standard), its Ky on a Ky run, and on a
    Newmark run its displacement, or its Ky when it has none."""
    from ogr_slip2d.interpretation import reported_value
    from ogr_slip2d.reported import (KY, NEWMARK, OVERDESIGN,
                                     displacement_in_units, reported_caption)

    caption = reported_caption(search_result, factor_report)
    value = reported_value(search_result, evaluation, caption)
    if caption == NEWMARK:
        if value is not None:
            return ("Newmark displacement",
                    *displacement_in_units(project, value))
        caption = KY
        value = reported_value(search_result, evaluation, KY)
    return ("Ky" if caption == KY else
            "ODF" if caption == OVERDESIGN else "FS", value, "")


def name_surface(project, search_result, evaluation, *, method: str,
                 factor_report=None) -> SurfaceName:
    """The :class:`SurfaceName` of an evaluation of ``search_result``."""
    from ogr_slip2d.interpretation import slip_circle, surface_path
    from ogr_slip2d.search import is_user_surface_of

    sd = evaluation.surface.to_dict()
    circle, path = slip_circle(sd), surface_path(evaluation)
    place, kind = (), sd.get("type")
    if circle is not None:
        place = ("circle", *circle)
    elif len(path) >= 2:
        place = ("ends", *path[0][:2], *path[-1][:2])
    return SurfaceName(
        method=method, by_user=is_user_surface_of(search_result, evaluation),
        place=place, cut=kind if kind in ("weak_layer", "composite") else "",
        number=(_number(project, search_result, evaluation, factor_report)
                if evaluation.is_valid else None),
        admissible=bool(getattr(evaluation, "admissible", True)))


def captioned(project, results, surfaces, *, factor_report=None,
              translate=None, method_name=None) -> list:
    """``[(caption, evaluation)]`` of ``[(method id, evaluation)]``, each
    surface once, as ``generate_report`` takes them."""
    out, seen = [], set()
    for mid, ev in surfaces:
        if id(ev) in seen:
            continue
        seen.add(id(ev))
        name = name_surface(project, results[mid], ev, method=mid,
                            factor_report=factor_report)
        out.append((name.text(translate, method_name), ev))
    return out
