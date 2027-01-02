# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Contour engine — Interpret phase I2.

Turns a scalar field into colours: the palettes, the value-to-colour
mapping and the discretisation into levels. Deliberately **free of Qt**,
returning plain ``#rrggbb`` strings, so the mapping can be tested — and
reused for reports or exports — without a display.

Design points:

* **Banded by default, not smooth.** Engineering contour plots read as
  discrete intervals because that is how a reader extracts a number from
  a colour. A continuous gradient looks prettier and is harder to use, so
  ``FILLED`` snaps each value to the centre of its band and a separate
  ``SMOOTH`` mode is offered for those who want the gradient.
* **The range is separate from the palette.** Clamping outside values to
  the end colours (rather than leaving them uncoloured) means a user who
  narrows the range to inspect a detail still sees the whole model.
* **Auto-ranging ignores outliers.** A single surface with a factor of
  safety of 40 would otherwise squash every meaningful value into one
  band, so the automatic range uses a percentile.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum


class ContourMode(Enum):
    """How the scalar field is drawn."""

    OFF = "off"
    LINES = "lines"                  # iso-lines only
    FILLED = "filled"                # banded fill
    FILLED_LINES = "filled_lines"    # banded fill with iso-lines
    SMOOTH = "smooth"                # continuous gradient


# Palettes as ordered colour stops. The first two mirror the convention
# used by geotechnical software (red = unsafe), the rest are offered
# because a report may need a colour-blind-safe or greyscale figure.
PALETTES: dict[str, tuple[str, ...]] = {
    # v0.1.82 — the reference program's default factor-of-safety legend,
    # sampled pixel by pixel from a screenshot of the Ej_1 run supplied
    # with the benchmark (`referencias/Ejemplos/Ej_1/`, Interpret view).
    # These are MEASURED values, not a formula guessed from the look of
    # it: 24 bands over a fixed 0–6 range, i.e. one band per 0.25, with
    # the last band carrying everything at or above 6 ("6.000+").
    #
    # They happen to trace an HSV hue ramp from 0° (red) to 230° in 10°
    # steps, with the final band snapped to a pure 240° blue — but the
    # ramp is a description of the measurement, not its source, so the
    # measurement is what is written down.
    "Rainbow (24 bands)": (
        "#ff0000", "#ff2a00", "#ff5500", "#ff7f00", "#ffaa00", "#ffd400",
        "#feff00", "#d4ff00", "#a9ff00", "#7fff00", "#55ff00", "#2aff00",
        "#00ff00", "#00ff2a", "#00ff54", "#00ff7f", "#00ffa9", "#00ffd4",
        "#00ffff", "#00d4ff", "#00a9ff", "#007fff", "#0054ff", "#0000ff",
    ),
    "Stability": ("#dc1e1e", "#f06428", "#f5a03c", "#f5d750",
                  "#c8dc64", "#8cc864", "#64a064", "#6e6e78"),
    "Hot to cold": ("#b2182b", "#ef8a62", "#fddbc7", "#f7f7f7",
                    "#d1e5f0", "#67a9cf", "#2166ac"),
    "Viridis": ("#440154", "#414487", "#2a788e", "#22a884",
                "#7ad151", "#fde725"),
    "Blue to red": ("#2166ac", "#67a9cf", "#d1e5f0", "#fddbc7",
                    "#ef8a62", "#b2182b"),
    "Greyscale": ("#1a1a1a", "#4d4d4d", "#808080", "#b3b3b3",
                  "#e6e6e6"),
    # Colour-blind safe (Okabe-Ito derived), for figures that must remain
    # readable in print and to readers with colour vision deficiency.
    "Accessible": ("#332288", "#117733", "#44AA99", "#88CCEE",
                   "#DDCC77", "#CC6677", "#882255"),
}

DEFAULT_PALETTE = "Rainbow (24 bands)"

#: v0.1.506 -- the starting palette of every field that is not the factor of
#: safety: the hydraulic fields, and the Ky and the Newmark displacement of a
#: seismic run (OGR FEM2D's proposal D5, the owner's decision of 2026-11-28).
#: Its lightness (CIELAB L*) grows with the value, so the order of the values
#: reads in a grey copy and to a reader who does not tell red from green; a
#: divergent ramp such as «Hot to cold», light in the middle, only says
#: something when the middle is a value with a meaning, and a head, a
#: pressure, a Ky or a displacement have none. The factor keeps its measured
#: legend (``DEFAULT_PALETTE``), the identity the interface guide keeps.
FIELD_PALETTE = "Viridis"

# Palettes whose stops ARE the bands, one colour each, rather than a
# continuous ramp to be sampled. When the interval count matches the stop
# count the colour is taken straight from the list, which is the only way
# to reproduce a reference legend exactly: sampling a 24-stop ramp at band
# centres lands halfway between every pair of measured colours.
DISCRETE_PALETTES = frozenset({"Rainbow (24 bands)"})


def _hex_to_rgb(value: str):
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _rgb_to_hex(rgb) -> str:
    r, g, b = (max(0, min(255, int(round(c)))) for c in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def sample_palette(name: str, t: float) -> str:
    """Colour at position ``t`` in [0, 1] of a palette, interpolated."""
    stops = PALETTES.get(name) or PALETTES[DEFAULT_PALETTE]
    if len(stops) == 1:
        return stops[0]
    t = 0.0 if not math.isfinite(t) else min(max(t, 0.0), 1.0)
    pos = t * (len(stops) - 1)
    i = min(int(pos), len(stops) - 2)
    f = pos - i
    a, b = _hex_to_rgb(stops[i]), _hex_to_rgb(stops[i + 1])
    return _rgb_to_hex(tuple(a[k] + f * (b[k] - a[k]) for k in range(3)))


# ======================================================================
@dataclass
class ContourSettings:
    """Everything the contour dialog collects."""

    mode: ContourMode = ContourMode.FILLED
    palette: str = DEFAULT_PALETTE
    vmin: float = 0.0
    vmax: float = 6.0
    intervals: int = 24
    reverse: bool = False
    auto_range: bool = False
    field: str = "fos"           # which scalar is being contoured
    # Number formatting, shared with the legend
    decimals: int = 3
    scientific: bool = False
    opacity: float = 1.0

    # ------------------------------------------------------------------
    @property
    def span(self) -> float:
        return max(self.vmax - self.vmin, 1e-12)

    def normalised(self, value: float) -> float:
        """Value mapped to [0, 1], clamped.

        Clamping (rather than returning None outside the range) means a
        user who narrows the range to study a detail still sees the whole
        model, drawn in the end colours.
        """
        if not math.isfinite(value):
            return 0.0
        t = (value - self.vmin) / self.span
        t = min(max(t, 0.0), 1.0)
        return 1.0 - t if self.reverse else t

    def level_index(self, value: float) -> int:
        """Which band a value falls in, 0 .. intervals-1."""
        n = max(1, self.intervals)
        idx = int(self.normalised(value) * n)
        return min(max(idx, 0), n - 1)

    def colour_for(self, value: float) -> str:
        """Colour of a value, honouring the mode.

        ``FILLED`` snaps to the centre of the band so the plot reads as
        discrete intervals, which is how an engineer takes a number off a
        colour scale. ``SMOOTH`` interpolates continuously.
        """
        if self.mode == ContourMode.SMOOTH:
            return sample_palette(self.palette, self.normalised(value))
        n = max(1, self.intervals)
        stops = PALETTES.get(self.palette)
        if (self.palette in DISCRETE_PALETTES and stops
                and len(stops) == n):
            # One measured colour per band: index it, do not interpolate.
            return stops[self.level_index(value)]
        centre = (self.level_index(value) + 0.5) / n
        return sample_palette(self.palette, centre)

    # ------------------------------------------------------------------
    def band_label(self, i: int) -> str:
        """Label of band ``i``: its lower bound, or ``"6.000+"`` for the
        last one.

        The mapping saturates (``normalised`` clamps), so everything above
        ``vmax`` shares the top band's colour. Labelling that band with a
        plain number would claim a precision the plot does not have; the
        reference writes it with a trailing ``+`` and so do we.
        """
        n = max(1, self.intervals)
        v = self.vmin + self.span * min(i, n) / n
        text = self.format_value(v)
        return f"{text}+" if i >= n else text

    def levels(self) -> list:
        """Boundary values of the bands, ``intervals + 1`` of them."""
        n = max(1, self.intervals)
        return [self.vmin + self.span * i / n for i in range(n + 1)]

    def band_colours(self) -> list:
        """One colour per band, for drawing the legend."""
        n = max(1, self.intervals)
        return [self.colour_for(self.vmin + self.span * (i + 0.5) / n)
                for i in range(n)]

    def format_value(self, v: float) -> str:
        if self.scientific:
            return f"{v:.{self.decimals}e}"
        return f"{v:.{self.decimals}f}"

    # ------------------------------------------------------------------
    def fit_to(self, values, percentile: float = 0.98) -> None:
        """Set the range from data, ignoring extreme outliers.

        A single surface with a factor of safety of 40 would otherwise
        squash every meaningful value into one band, so the upper bound
        comes from a percentile rather than the maximum. The minimum is
        taken as-is: the low end is exactly what matters in stability.
        """
        vals = sorted(v for v in values if math.isfinite(v))
        if not vals:
            return
        lo = vals[0]
        k = min(len(vals) - 1, int(round(percentile * (len(vals) - 1))))
        hi = vals[k]
        # v0.1.626 (D570) -- water at rest has one total head, and a solver
        # gives it with round-off: scaled to that, the noise would fill the
        # palette
        if hi - lo <= 1e-9 * max(abs(lo), abs(hi)):
            hi = lo + max(abs(lo) * 0.1, 1.0)
        self.vmin, self.vmax = float(lo), float(hi)

    def to_dict(self) -> dict:
        return {"mode": self.mode.value, "palette": self.palette,
                "vmin": self.vmin, "vmax": self.vmax,
                "intervals": self.intervals, "reverse": self.reverse,
                "auto_range": self.auto_range, "field": self.field,
                "decimals": self.decimals, "scientific": self.scientific,
                "opacity": self.opacity}

    # ------------------------------------------------------------------
    @classmethod
    def for_field(cls, field: str) -> "ContourSettings":
        """Sensible starting point for a given scalar.

        The factor of safety gets the reference program's default legend:
        a FIXED 0–6 range in 24 bands. Fixed is the point — auto-ranging a
        factor of safety puts one deep-seated surface at 31 in the top of
        the scale and squashes everything a reader cares about, 0.8 to
        1.5, into the first band. The hydraulic fields keep the automatic
        range, because a total head in metres does not live in 0–6 and no
        fixed range would suit two models.
        """
        if field == "fos":
            return cls(field="fos")          # the dataclass defaults
        return cls(field=field, palette=FIELD_PALETTE, intervals=8,
                   auto_range=True, decimals=2)

    @staticmethod
    def fit_percentile_for(caption: str) -> float:
        """The share of the values the automatic maximum covers, by what
        the run reports (v0.1.502): the whole range for a Newmark
        displacement, whose critical end is its TOP and would be cut by the
        0.98 that keeps a deep-seated factor from squashing the scale; 0.98
        otherwise. One rule for the window's drawing and its Contour
        Options dialog, which proposed 17.86 cm for a drawing up to 31.08
        (the demo slope with c = 12 kPa and a 0.3 g sinusoid, 0.1.501)."""
        return 1.0 if caption == "newmark" else 0.98

    @classmethod
    def for_reported(cls, caption: str) -> "ContourSettings":
        """The starting scale of the factor field of a run, by what the run
        reports (v0.1.500, D438): the factor's fixed legend
        (:meth:`for_field`), or, for a critical seismic coefficient
        (``"ky"``) or a Newmark displacement (``"newmark"``), an automatic
        range in eight bands of ``FIELD_PALETTE``, DARK at the critical end:
        the lowest Ky, and the largest displacement (``reverse``). The fixed
        0-6 bands of a factor put every Ky of a slope, 0.1 to 0.4, in the
        first one. The same choice as the report's figure (D423: the
        reversed colour map of a displacement; v0.1.506, both Viridis, where
        until then both were red to blue with red at the critical end)."""
        if caption == "ky":
            return cls(field="fos", palette=FIELD_PALETTE, intervals=8,
                       auto_range=True, decimals=4)
        if caption == "newmark":
            return cls(field="fos", palette=FIELD_PALETTE, intervals=8,
                       auto_range=True, decimals=3, reverse=True)
        return cls.for_field("fos")

    @classmethod
    def from_dict(cls, d: dict) -> "ContourSettings":
        return cls(
            mode=ContourMode(d.get("mode", "filled")),
            palette=str(d.get("palette", DEFAULT_PALETTE)),
            vmin=float(d.get("vmin", 0.0)),
            vmax=float(d.get("vmax", 6.0)),
            intervals=int(d.get("intervals", 24)),
            reverse=bool(d.get("reverse", False)),
            auto_range=bool(d.get("auto_range", False)),
            field=str(d.get("field", "fos")),
            decimals=int(d.get("decimals", 3)),
            scientific=bool(d.get("scientific", False)),
            opacity=float(d.get("opacity", 1.0)),
        )


# ======================================================================
# Scalar fields available for contouring
# ======================================================================
SCALAR_FIELDS = {
    "fos": "Factor of safety",
    "pore_pressure": "Pore pressure",
    "total_head": "Total head",
    "pressure_head": "Pressure head",
}


def has_iso_lines(field: str) -> bool:
    """Whether ``field`` varies between its points, so that a line of equal
    value can be drawn: a groundwater field over the mesh, and not the map of
    the slip centres, whose cells are one value each (v0.1.649, D572)."""
    return field != "fos"


def no_iso_lines_reason() -> str:
    """Why the contour modes with lines are not offered with the factor of
    safety, or the Ky or the displacement of a seismic run: in the contour
    options and in *Supplemental Contours* (v0.1.649, D572)."""
    from ogr_gui.i18n import tr
    return tr("The slip centres are painted one cell each, in one colour, so "
              "there are no iso-lines to draw between them. They are for the "
              "groundwater fields: choose one in Contour Options.")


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
#: The key of the field of *Groundwater > Define User Data*, an expression of
#: the other three (v0.1.650, D573).
USER_FIELD = "user"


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
    # ``ContourSettings.fit_to`` takes for the same.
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
