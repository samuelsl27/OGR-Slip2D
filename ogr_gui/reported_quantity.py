# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
What to CALL the headline number of a run.

v0.1.165 (D96) — six places print the critical number of a run, and each
one used to decide its own caption. They disagreed: the status bar said
``Critical FoS`` translated, the results dock said the same words in English
three pixels below it, and two read-outs in Interpret said ``FoS`` while the
summary dock of that same window said ``Critical seismic coefficient``. A
design standard adds a fourth thing the number can be called, and captions
decided in six places is how they came to disagree in the first place. One
decision, one place.

The caption is asked of the RESULT and of the run's factor report, never of
``project.settings``. That is the v0.1.127 rule kept intact: a widget that
reads the settings can disagree with the results it is showing, which is how
a stale panel reports a number the analysis never produced. The settings can
change after a run; what the run did cannot.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

from .i18n import tr


def reported_quantity(result, factor_report=None):
    """``("fos" | "ky" | "newmark", label)`` for one search result.

    ``kind`` names the QUANTITY, ``label`` names it for the user, and the
    two are deliberately not the same thing. An over-design factor is
    ``critical.fos`` computed on factored inputs: same units, same
    formatting, same field — so its ``kind`` stays ``"fos"`` and only the
    caption changes. Callers that branch on ``kind`` to decide how to
    FORMAT the number therefore need no change, and cannot silently start
    printing a Ky where a factor belongs.

    Precedence: the caption follows the value that is printed. With
    "Compute Ky" on, the number shown is a seismic coefficient, and a
    seismic coefficient does not become an over-design factor because
    partial factors were applied to the soil — so the seismic caption
    wins. The command line resolved this the other way round until
    v0.1.430 (``if seismic_objective and not factored``), which printed a
    Ky value, and later a Newmark displacement, under an "Over-design
    factor" heading; reported in v0.1.165 as a defect of the command line
    and not copied here, it asks ``ogr_slip2d.reported`` since (D405).

    v0.1.194 (spec 008) — WHICH caption is decided by
    ``ogr_slip2d.reported.reported_caption``, which the operations layer
    an agent drives asks too; only the translated words stay here.
    """
    from ogr_slip2d.reported import KY, NEWMARK, OVERDESIGN, reported_caption

    caption = reported_caption(result, factor_report)
    if caption == NEWMARK:
        return "newmark", tr("Newmark displacement")
    if caption == KY:
        return "ky", tr("Critical seismic coefficient")
    # With a design standard active the partial factors are applied to the
    # INPUTS, so what comes out is not a factor of safety: it is an
    # over-design factor, and it must exceed 1. Saying "FoS" over it is the
    # window contradicting the analysis it just ran.
    if caption == OVERDESIGN:
        return "fos", tr("Over-design factor")
    return "fos", tr("Factor of safety")


def column_caption(result, factor_report=None) -> str:
    """The short heading of a column of per-surface values (v0.1.369,
    D345): "FoS", "ODF" with a design standard, "Ky" on a search for the
    critical seismic coefficient (and on a Newmark one, whose surfaces each
    have a Ky and only the critical one a displacement).

    The same decider as :func:`reported_quantity`, and the column prints
    what it names (:func:`column_value`): the *Surfaces* tables said "FoS"
    over an over-design factor, and on a Ky run over the factors of surfaces
    ordered by their Ky."""
    from ogr_slip2d.reported import KY, NEWMARK, OVERDESIGN, reported_caption

    caption = reported_caption(result, factor_report)
    if caption in (KY, NEWMARK):
        return tr("Ky")
    if caption == OVERDESIGN:
        return tr("ODF")
    return tr("FoS")


def column_value(result, item, factor_report=None) -> str:
    """The value of ``item`` in the column :func:`column_caption` heads:
    its Ky on a seismic search, its ``fos`` (a factor of safety or an
    over-design factor) otherwise (v0.1.369, D345)."""
    from ogr_slip2d.reported import KY, NEWMARK, reported_caption

    if reported_caption(result, factor_report) in (KY, NEWMARK):
        ky = (getattr(item, "details", None) or {}).get("ky")
        return "" if ky is None else "%.4f" % ky
    return "%.4f" % item.fos


def fos_label(factor_report=None) -> str:
    """The caption for a widget that always prints ``critical.fos``.

    Separate from :func:`reported_quantity` on purpose, and the reason is
    worth stating because merging them looks like an obvious simplification
    and would be a defect. The status bar and the results dock print
    ``critical.fos`` and nothing else — including on a Ky run, where
    ``.fos`` is a real and correctly labelled factor of safety, just not
    the quantity the search minimised. Interpret writes it beside the Ky
    as ``FS(0)`` (``ODF(0)`` under a design standard since v0.1.430) when
    the project applies no horizontal coefficient, and as ``FS(kh = 0.1)``
    when it applies one (v0.1.452, D409): the factor is the one at the kh it
    was computed at, the result's own (``ogr_slip2d.reported.factor_kh``).
    Handing those two widgets the seismic caption would put "Critical
    seismic coefficient" over a factor of safety: the exact fault this
    module exists to prevent, with the sign reversed.

    So the seismic question is asked only where the VALUE also changes, and
    here the only question is which of the two things a ``.fos`` can be.
    """
    if bool(getattr(factor_report, "applied", False)):
        return tr("Over-design factor")
    return tr("Critical FoS")


def other_methods_line(results, shown, factor_report=None) -> str:
    """The methods of a run that have a critical surface when the one on
    screen has none, each with its number, or "" (v0.1.607, D508).

    ``results`` is the run's ``{method: SearchResult}`` and ``shown`` the
    result on screen. The window shows the FIRST method; with the slope of
    a run where only Sarma's method solved, it said «no valid failure
    surface found», which was true of Bishop's and read as true of the run.
    The number is ``critical.fos``, so it takes :func:`fos_label`'s caption,
    like the two widgets that print this line."""
    if getattr(shown, "critical", None):
        return ""
    from .labels import method_name
    found = [(mid, r.critical) for mid, r in (results or {}).items()
             if r is not None and r is not shown and r.critical]
    if not found:
        return ""
    return tr("With a result ({0}): {1}; open Interpret.").format(
        fos_label(factor_report),
        ", ".join("%s %.3f" % (method_name(mid), c.fos) for mid, c in found))


def sample_label(factor_report=None) -> str:
    """The caption of the values a STATISTICAL run collects.

    v0.1.236 (D93) — every sample is a ``result.fos`` computed on the
    prepared copy of the sampled model (under a critical-coefficient mode
    the evaluator chooses the mass by Ky, but the value kept is still the
    factor of safety, v0.1.235), so the only question is the one
    :func:`fos_label` asks: whether a design standard factored the inputs.
    "Factor of safety" otherwise, and not "Critical FoS": a histogram of the
    samples is not one critical value. Asked of the statistics run's own
    report, never of the settings, for the reason the module docstring
    gives.
    """
    if bool(getattr(factor_report, "applied", False)):
        return tr("Over-design factor")
    return tr("Factor of safety")


def statistics_factor_lines(factor_report=None) -> list:
    """What a design standard did to a statistical run, as note lines.

    v0.1.236 (D93) — the statistical counterpart of the line Compute puts
    first since v0.1.165 (D96). Its own sentence, because what it qualifies
    is not one reported value but every sample, and so the probability of
    failure and the reliability index computed from them. The report's own
    notes follow as the deterministic path carries them: with their codes
    since v0.1.353 (D335), which the notes panel says in the reader's
    language. Empty without a standard, so the notes of a run without one
    are exactly what they were.
    """
    if not bool(getattr(factor_report, "applied", False)):
        return []
    from .core_messages import note_text
    lines = [tr("Design standard applied to every sample: %s — the "
                "statistics describe the over-design factor, not the factor "
                "of safety.") % note_text(factor_report.summary())]
    lines += [n if isinstance(n, str) else str(n)
              for n in (getattr(factor_report, "notes", None) or [])]
    return lines


def centre_value(project, search_result, r, caption=None):
    """The number a picture of the run paints for surface ``r``
    (v0.1.500, D438): its Ky on a Ky run, its Newmark displacement in the
    project's small length (``displacement_in_units``, the unit Interpret
    prints the headline in) on a Newmark run, and its factor otherwise.
    None when the surface has no such number.

    ``caption``, the run's (``reported_caption``), when the caller has it:
    asking it reads ``critical``, which walks every surface of the run, so it
    is asked once per picture and not once per surface (the trap of D423)."""
    from ogr_slip2d.interpretation import reported_value
    from ogr_slip2d.reported import NEWMARK, displacement_in_units

    value = reported_value(search_result, r, caption)
    if value is not None and caption == NEWMARK:
        return displacement_in_units(project, value)[0]
    return value


def centre_scale_title(project, caption) -> str:
    """The title of the colour scale of a seismic run's picture
    (v0.1.500, D438): «Critical seismic coefficient», or «Newmark
    displacement» with its unit. Empty for a run of factors, whose title
    the caller already has (the factor, or the over-design factor)."""
    from ogr_slip2d.reported import KY, NEWMARK, displacement_in_units

    if caption == KY:
        return tr("Critical seismic coefficient")
    if caption == NEWMARK:
        unit = displacement_in_units(project, 0.0)[1]
        return "%s [%s]" % (tr("Newmark displacement"), unit)
    return ""
