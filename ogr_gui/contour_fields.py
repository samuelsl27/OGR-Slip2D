# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What Interpret can contour, and the scale each one starts from.

The contours themselves -- the palettes, the settings, the dialog -- are
``ogr_ui``'s since v0.1.657 (spec 014): ``ogr_ui.contours`` and
``ogr_ui.dialogs.contour_options_dialog``. This module is what this program
tells them, and the fields read from its results:

* the results of the search, whose colours are on the slip centres: the
  factor of safety or, on a seismic run, the Ky or the Newmark displacement,
  which are drawn in its place and on a scale of their own;
* the groundwater fields over the finite-element mesh;
* the user's, an expression of those.

It was ``contours.py``, with the palettes and the settings in it.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math

from ogr_ui.contours import (
    DEFAULT_PALETTE,
    FIELD_PALETTE,
    ContourField,
    ContourMode,
    ContourSettings,
    RangePreset,
)

#: The key of the field on the slip centres, whatever the run reports
RESULTS = "fos"
#: The key of the field of *Groundwater > Define User Data*, an expression of
#: the other three (v0.1.650, D573).
USER_FIELD = "user"

SCALAR_FIELDS = {
    RESULTS: "Factor of safety",
    "pore_pressure": "Pore pressure",
    "total_head": "Total head",
    "pressure_head": "Pressure head",
}

#: Why the contour modes with lines are not offered with the factor of
#: safety, or the Ky or the displacement of a seismic run: in the contour
#: options and in *Supplemental Contours* (v0.1.649, D572). English: whoever
#: shows it passes it through ``tr()``, as with the ones below.
NO_ISO_LINES = (
    "The slip centres are painted one cell each, in one colour, so "
    "there are no iso-lines to draw between them. They are for the "
    "groundwater fields: choose one in Contour Options.")

_NOT_A_FACTOR = (
    "0 to 6 is the range of a factor of safety, and this run "
    "reports a critical seismic coefficient or a Newmark "
    "displacement. Restore Defaults gives the scale of what it "
    "reports.")


def has_iso_lines(field: str) -> bool:
    """Whether ``field`` varies between its points, so that a line of equal
    value can be drawn: a groundwater field over the mesh, and not the map of
    the slip centres, whose cells are one value each (v0.1.649, D572)."""
    return field != RESULTS


# ======================================================================
# The scale each field starts from
# ======================================================================
def start_of_results(caption: str = "fos") -> ContourSettings:
    """The starting scale of the results, by what the run reports (v0.1.500,
    D438).

    The factor of safety has the measured legend: a FIXED 0-6 range in 24
    bands. Fixed is the point -- auto-ranging a factor puts one deep-seated
    surface at 31 in the top of the scale and squashes everything a reader
    cares about, 0.8 to 1.5, into the first band.

    A critical seismic coefficient (``"ky"``) or a Newmark displacement
    (``"newmark"``) has an automatic range in eight bands of
    ``FIELD_PALETTE``, DARK at the critical end: the lowest Ky, and the
    largest displacement (``reverse``). The fixed 0-6 bands of a factor put
    every Ky of a slope, 0.1 to 0.4, in the first one. The same choice as the
    report's figure (D423; both Viridis since v0.1.506)."""
    if caption == "ky":
        return ContourSettings(field=RESULTS, palette=FIELD_PALETTE,
                               intervals=8, auto_range=True, decimals=4)
    if caption == "newmark":
        return ContourSettings(field=RESULTS, palette=FIELD_PALETTE,
                               intervals=8, auto_range=True, decimals=3,
                               reverse=True)
    return ContourSettings(field=RESULTS, palette=DEFAULT_PALETTE, vmin=0.0,
                           vmax=6.0, intervals=24, decimals=3)


def start_of(field: str) -> ContourSettings:
    """The starting scale of ``field``: the factor's for the results, and for
    a field over the mesh an automatic range, because a total head in metres
    does not live in 0-6 and no fixed range would suit two models."""
    return (start_of_results() if field == RESULTS
            else ContourSettings.automatic(field))


def fit_percentile(field: str, caption: str = "fos") -> float:
    """The share of the values the automatic maximum covers (v0.1.502): the
    whole range for a Newmark displacement, whose critical end is its TOP and
    would be cut by the 0.98 that keeps a deep-seated factor from squashing
    the scale; 0.98 otherwise. One rule for the window's drawing and the
    contour options, which proposed 17.86 cm for a drawing up to 31.08 (the
    demo slope with c = 12 kPa and a 0.3 g sinusoid, 0.1.501)."""
    return 1.0 if field == RESULTS and caption == "newmark" else 0.98


# ======================================================================
# The contour options
# ======================================================================
def options_dialog(settings: ContourSettings, fields=(RESULTS,), values=None,
                   parent=None, *, quantity: str = "fos",
                   expression: str = ""):
    """The Contour Options of ``ogr_ui``, with what this program draws.

    ``fields`` are the keys it offers; ``values``, those of the field of
    ``settings``, for the fits; ``quantity``, what the run reports
    (:func:`start_of_results`); ``expression``, the user's field."""
    from ogr_ui.dialogs.contour_options_dialog import ContourOptionsDialog

    def described(key: str) -> ContourField:
        return ContourField(
            key, expression if key == USER_FIELD else SCALAR_FIELDS[key],
            start=(start_of_results(quantity) if key == RESULTS
                   else start_of(key)),
            fit_percentile=fit_percentile(key, quantity),
            modes_not_drawn=None if has_iso_lines(key) else {
                ContourMode.LINES: NO_ISO_LINES,
                ContourMode.FILLED_LINES: NO_ISO_LINES})
    dialog = ContourOptionsDialog(
        settings, [described(key) for key in fields], values,
        # v0.1.82 -- the published default of a factor of safety and the
        # range every comparison against the reference has to be read in
        [RangePreset(
            "0 to 6", 0.0, 6.0, 24,
            "Restore the default factor-of-safety range: 0 to 6 in 24 "
            "intervals of 0.25.",
            not_for=({RESULTS: _NOT_A_FACTOR}
                     if quantity in ("ky", "newmark") else None))],
        parent)
    # A label is translated, and what the user typed is not a text of the
    # program: it is shown as it is, though it were a key of the dictionary
    row = dialog.cbo_field.findData(USER_FIELD)
    if row >= 0:
        dialog.cbo_field.setItemText(row, expression)
    return dialog


# ======================================================================
# The fields the results have
# ======================================================================
def available_fields(project, search_result=None) -> list:
    """Which scalar fields the current results can actually contour.

    Offering a field with no data behind it is worse than not offering
    it, so the list is built from what exists: factors of safety come
    from the search, the hydraulic fields from a seepage result.

    The factor is offered when the SEARCH left a population (v0.1.443,
    D401, reported and left as it was): with a search that left none it is
    not, though the run may have a critical surface the user drew.
    """
    out = []
    if search_result is not None and getattr(
            search_result, "evaluations", None):
        out.append("fos")
    # v0.1.626 (D570) -- and the mesh it was solved on: without it there is
    # nothing to draw the field over
    out.extend(f for f in ("pore_pressure", "total_head", "pressure_head")
               if nodal_field(project, f) is not None)
    return out


def nodal_field(project, field: str):
    """``(mesh, values)`` of a groundwater field, one value per node in the
    units of the project, or None when it cannot be drawn (v0.1.626, D570)."""
    mesh = getattr(project, "fem_mesh", None)
    values = getattr(getattr(project, "seepage_result", None), field, None)
    if mesh is None or not values or len(values) != len(mesh.nodes) \
            or not all(math.isfinite(v) for v in values):
        return None
    convert, _unit = field_unit(project, field)
    return mesh, [convert(v) for v in values]


def field_unit(project, field: str):
    """``(convert, unit)`` of a groundwater field in the project's units: a
    pressure, or a head, which is a length."""
    from ogr_core.units.quantities import Quantity
    quantity = (Quantity.PRESSURE if field == "pore_pressure"
                else Quantity.LENGTH)
    units = getattr(getattr(project, "settings", None), "units", None)
    try:
        system = units.get_system()
        return ((lambda v: system.to_user(v, quantity)),
                system.label_for(quantity))
    except (AttributeError, ValueError, KeyError):
        return ((lambda v: v),
                "kPa" if quantity is Quantity.PRESSURE else "m")


# ======================================================================
# The user's own field
# ======================================================================
class UserFieldError(ValueError):
    """An expression with no finite value at a node. ``node`` is its number,
    the one of *Export All Nodal Values*, or None when the expression itself
    is wrong. What Python said, if it was an error, is its
    ``__cause__``."""

    def __init__(self, node=None):
        super().__init__(node)
        self.node = node


def user_field(project, expression: str):
    """``(mesh, values)`` of ``expression`` over the groundwater fields of
    the project, or None without them (v0.1.650, D573).

    ``H``, ``P`` and ``u`` are the total head, the pressure head and the pore
    pressure of each node, in the units of the project, which are the ones of
    the legends of those fields. ``UserFieldError`` where it has no value.

    The expression is evaluated by Python, and is what the user has just
    typed in this session. Taking the built-ins away only keeps their names
    out of it: it does NOT make ``eval`` safe for a text of somebody else. So
    it must never be read from a project file while this is the evaluator.
    """
    fields = [nodal_field(project, f)
              for f in ("total_head", "pressure_head", "pore_pressure")]
    if None in fields:
        return None
    mesh = fields[0][0]
    points = list(zip(*(values for _mesh, values in fields)))
    try:
        code = compile(expression.strip(), "<user data>", "eval")
    except Exception as exc:  # noqa: BLE001 -- whatever was typed
        raise UserFieldError() from exc

    def at(H, P, u) -> float:
        return float(eval(code, {"__builtins__": {}},
                          {"H": H, "P": P, "u": u}))

    values = []
    for i, point in enumerate(points):
        try:
            values.append(at(*point))
        except Exception as exc:  # noqa: BLE001
            # a wrong name is wrong at every node: it is not of the first
            node = None if isinstance(exc, NameError) else i
            raise UserFieldError(node) from exc
        if not math.isfinite(values[-1]):
            raise UserFieldError(i)

    # A difference that is zero (P - u/9.81) comes out as round-off, and a
    # scale fitted to it would paint the noise in every colour. What is noise
    # depends on the terms and not on their difference, so it is measured:
    # what the value moves when each field moves by the 1e-9 that
    # ``ogr_ui.contours.ContourSettings.fit_to`` takes for the same.
    moved = []
    for point, value in zip(points, values):
        try:
            moved.append(sum(
                abs(at(*(v * (1 + 1e-9) if k == j else v
                         for k, v in enumerate(point))) - value)
                for j in range(3)))
        except Exception:  # noqa: BLE001 -- on the edge of where it exists
            continue
    noise = sorted(moved)[len(moved) // 2] if moved else 0.0
    if max(values) - min(values) <= noise:
        level = sorted(values)[len(values) // 2]
        values = [level if abs(level) > noise else 0.0] * len(values)
    return mesh, values
