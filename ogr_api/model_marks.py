# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What a search is told and what stands on the slope: focus objects, slope
limits, the user's slip surfaces, the grid of centres, the points of a
pressure grid and ponded water. Where each is, once, for the canvas and for
the picture of an agent.

v0.1.641 (D565). The canvas drew them and ``render.render_png`` did not: an
agent that had just narrowed a search saw the same picture as before. Copying
the canvas's rules would have let the two say different things, so the canvas
asks here too. No Qt, and no drawing library until :func:`draw_marks`.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from typing import Callable, Optional

#: The colour of each kind, the same on the canvas and on the picture. Focus
#: objects are apart from the purple of the user's surfaces, the green of the
#: slope limits, the red of the critical surface and the blue of the water.
FOCUS_COLOUR = "#c2185b"
FOCUS_DISABLED = "#8a8a8a"
USER_SURFACE_COLOUR = "#7b2cbf"
LIMIT_COLOUR = "#1e8c3c"
LIMIT_FILL = "#3cbe5a"
GRID_COLOUR = "#5050c8"
PRESSURE_COLOUR = "#0a72d4"
POND_COLOUR = "#3c82dc"


def _finite(*values) -> bool:
    try:
        return all(math.isfinite(float(v)) for v in values)
    except (TypeError, ValueError):
        return False


# ----------------------------------------------------------------------
# Where they are
# ----------------------------------------------------------------------
def drawable_focus(project) -> list:
    """The focus objects with something to draw: one the engine does not
    read (``valid``), or with a coordinate that is not a finite number, has
    nothing."""
    out = []
    for focus in getattr(project, "focus_objects", None) or ():
        try:
            if focus.valid and all(
                    len(pt) == 2 and _finite(*pt, focus.tolerance)
                    for pt in focus.points):
                out.append(focus)
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
    return out


def focus_strokes(focus) -> tuple:
    """``(outline, zone)`` of a focus object, lists of ``(points, closed)``:
    what ``FocusObject.accepts_circle`` measures. The zone is the band of a
    tangent's tolerance; a point has neither, only the circle of its own."""
    pts = [(float(x), float(y)) for x, y in focus.points]
    kind = focus.kind.value
    if kind == "point":
        return [], []
    if kind == "window":
        return [(pts, True)], []
    (ax, ay), (bx, by) = pts[0], pts[1]
    length = math.hypot(bx - ax, by - ay)
    zone = []
    if kind == "tangent" and length > 0.0:
        k = focus.tolerance / length
        ox, oy = -(by - ay) * k, (bx - ax) * k
        zone = [([(ax + s * ox, ay + s * oy), (bx + s * ox, by + s * oy)],
                 False) for s in (1.0, -1.0)]
    return [([(ax, ay), (bx, by)], False)], zone


def slope_limit_points(project) -> list:
    """The point of the ground at each EXPLICIT slope limit. The automatic
    ones sit at the ends of the profile, where a mark would suggest a
    restriction the model has not made; a second window (D50) adds two."""
    s = project.settings.search
    if s.slope_limit_left is None or s.slope_limit_right is None:
        return []
    xs = [s.slope_limit_left, s.slope_limit_right]
    if s.slope_limit_left_2 is not None and s.slope_limit_right_2 is not None:
        xs += [s.slope_limit_left_2, s.slope_limit_right_2]
    external = project.external_boundary()
    if external is None:
        return []
    from ogr_core.geometry.ground import ground_surface
    try:
        top = list(ground_surface(external).vertices)
    except Exception:  # noqa: BLE001 - a boundary half drawn has no ground
        return []
    out = []
    for x in xs:
        y = _y_at(top, x)
        if y is not None:
            out.append((x, y))
    return out


def _y_at(top, x: float) -> Optional[float]:
    """Elevation of the ground profile at ``x``, or None if off it."""
    if len(top) < 2 or x < top[0].x or x > top[-1].x:
        return None
    for a, b in zip(top, top[1:]):
        if a.x <= x <= b.x:
            if abs(b.x - a.x) < 1e-12:
                return max(a.y, b.y)
            t = (x - a.x) / (b.x - a.x)
            return a.y + t * (b.y - a.y)
    return None


def drawable_polylines(project) -> list:
    """The user's polylines with something to draw. One that is not a
    surface (a hand-edited file) is, so that the user sees what the run
    refuses; one with fewer than two points, or a coordinate that is not a
    finite number, is not."""
    out = []
    for up in getattr(project, "user_polylines", None) or ():
        try:
            if len(up.points) >= 2 and all(_finite(pt[0], pt[1])
                                           for pt in up.points):
                out.append(up)
        except (TypeError, IndexError):
            continue
    return out


def user_circles(project) -> list:
    return [c for c in getattr(project, "user_surfaces", None) or ()
            if _finite(c.centre_x, c.centre_y, c.radius)]


def grid_centres(gx, gy, nx: int, ny: int) -> list:
    """The centres of a grid over ``gx`` × ``gy``. ``nx`` and ``ny`` are
    INTERVALS (v0.1.17), so there is one more centre on each side."""
    nx, ny = max(2, nx), max(2, ny)
    return [(gx[0] + (gx[1] - gx[0]) * i / nx,
             gy[0] + (gy[1] - gy[0]) * j / ny)
            for i in range(nx + 1) for j in range(ny + 1)]


def defined_grid(project) -> Optional[tuple]:
    """``((x_min, x_max), (y_min, y_max))`` of the grid of centres the user
    placed, or None while it is automatic."""
    s = project.settings.search
    bounds = (s.grid_x_min, s.grid_x_max, s.grid_y_min, s.grid_y_max)
    if not _finite(*bounds):
        return None
    return bounds[:2], bounds[2:]


def ponds(project, shown: Callable = lambda b: b.visible) -> list:
    """The bodies of still water on the slope, each a list of ``(x, y of the
    ground, y of the water)``: where a water table or a drawdown line that
    ``shown(boundary)`` accepts is above the ground, and, with a method of
    finite elements, the reservoir its boundary conditions prescribe
    (v0.1.65). A piezometric line makes none."""
    from ogr_core.geometry import envelope_y_at
    from ogr_core.geometry.ground import ground_surface
    from ogr_core.hydraulic.ponded_water import (
        PONDING_BOUNDARY_TYPES,
        _FEA_METHODS,
        _fea_level_at,
        _fea_ponding_polyline,
    )
    from ogr_core.hydraulic.pore_pressure import _interp_y_on_polyline

    external = project.external_boundary()
    if external is None or not external.polyline.vertices:
        return []
    ground = ground_surface(external)
    levels = [(lambda x, wb=wb: _interp_y_on_polyline(wb.polyline, x))
              for wb in project.boundaries
              if wb.btype in PONDING_BOUNDARY_TYPES and shown(wb)]
    if (project.settings.groundwater.method in _FEA_METHODS
            and _fea_ponding_polyline(project)):
        levels.append(lambda x: _fea_level_at(project, x))
    xs = [v.x for v in ground.vertices]
    if not levels or max(xs) <= min(xs):
        return []
    # Sample densely enough that the outline follows both the ground breaks
    # and the water surface.
    x_min, x_max = min(xs), max(xs)
    n = max(60, int((x_max - x_min) / 1.0))
    step = (x_max - x_min) / n
    out = []
    for level_at in levels:
        # Maximal runs where the water is above the ground: each one a pond.
        run: list = []
        for i in range(n + 1):
            x = x_min + step * i
            # v0.1.114 — el perfil escalona en una cara vertical, y ahi
            # interpolar el primer tramo da la rama que toque.
            y_g, y_w = envelope_y_at(ground, x), level_at(x)
            if y_g is not None and y_w is not None and y_w > y_g:
                run.append((x, y_g, y_w))
                continue
            out.append(run)
            run = []
        out.append(run)
    return [run for run in out if len(run) >= 2]


def pond_hatch(run) -> list:
    """The columns of a pond its vertical lines are drawn at."""
    n = max(4, int((run[-1][0] - run[0][0]) / 2.0))
    return [run[min(len(run) - 1, int(k / n * (len(run) - 1)))]
            for k in range(n + 1)]


# ----------------------------------------------------------------------
# On a matplotlib figure
# ----------------------------------------------------------------------
#: Over the model's lines (render_png draws them at 4 to 6) and its loads,
#: under the critical surfaces (8 and 9).
Z_MARKS = 7.5


class Marks:
    """What was drawn: how many of each kind, and where they reach."""

    def __init__(self) -> None:
        self.count: dict = {}
        self._reach: dict = {}

    def add(self, kind: str, xs, ys, n: int = 1) -> None:
        self.count[kind] = self.count.get(kind, 0) + n
        reach = self._reach.setdefault(kind, [math.inf, math.inf,
                                              -math.inf, -math.inf])
        reach[0], reach[1] = min(reach[0], *xs), min(reach[1], *ys)
        reach[2], reach[3] = max(reach[2], *xs), max(reach[3], *ys)

    def cut_by(self, xlim, ylim) -> list:
        """The kinds with a part outside the frame."""
        return [kind for kind, (x0, y0, x1, y1) in self._reach.items()
                if x0 < xlim[0] or x1 > xlim[1]
                or y0 < ylim[0] or y1 > ylim[1]]


def draw_marks(ax, project) -> Marks:
    """Draw all of it on ``ax``. The caller keeps the model's framing: a grid
    of centres stands above the slope, and a circle may be of any size."""
    from matplotlib.patches import Circle, Polygon

    marks = Marks()
    for run in ponds(project):
        xs = [x for x, _g, _w in run]
        ax.add_patch(Polygon(
            [(x, w) for x, _g, w in run]
            + [(x, g) for x, g, _w in reversed(run)], closed=True,
            facecolor=POND_COLOUR, edgecolor="none", alpha=0.25, zorder=3))
        for x, g, w in pond_hatch(run):
            ax.plot([x, x], [g, w], color=POND_COLOUR, lw=0.7, zorder=3)
        marks.add("ponded_water", xs, [g for _x, g, _w in run]
                  + [w for _x, _g, w in run])

    grid = defined_grid(project)
    if grid is not None:
        s = project.settings.search
        centres = grid_centres(*grid, s.grid_nx, s.grid_ny)
        xs, ys = [c[0] for c in centres], [c[1] for c in centres]
        (x0, x1), (y0, y1) = grid
        ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], ls="--", lw=0.8,
                color=GRID_COLOUR, alpha=0.7, zorder=Z_MARKS)
        ax.plot(xs, ys, "+", color=GRID_COLOUR, ms=5, mew=0.7,
                zorder=Z_MARKS)
        marks.add("search_grid_centres", xs, ys, len(centres))

    for x, y in slope_limit_points(project):
        # on the profile, apex down at the limit
        ax.plot([x], [y], marker=[(0, 0), (-1, 2.2), (1, 2.2)], ms=11,
                mfc=LIMIT_FILL, mec=LIMIT_COLOUR, zorder=Z_MARKS, ls="")
        marks.add("slope_limits", [x], [y])

    for up in drawable_polylines(project):
        xs = [float(pt[0]) for pt in up.points]
        ys = [float(pt[1]) for pt in up.points]
        ax.plot(xs, ys, "--", color=USER_SURFACE_COLOUR, lw=1.5,
                zorder=Z_MARKS)
        marks.add("user_surfaces", xs, ys)
    for c in user_circles(project):
        r = abs(c.radius)
        ax.add_patch(Circle((c.centre_x, c.centre_y), r, fill=False, ls="--",
                            ec=USER_SURFACE_COLOUR, lw=1.5, zorder=Z_MARKS))
        ax.plot([c.centre_x], [c.centre_y], "+", color=USER_SURFACE_COLOUR,
                ms=8, zorder=Z_MARKS)
        marks.add("user_surfaces", [c.centre_x - r, c.centre_x + r],
                  [c.centre_y - r, c.centre_y + r])

    for focus in drawable_focus(project):
        colour = FOCUS_COLOUR if focus.enabled else FOCUS_DISABLED
        style = "-" if focus.enabled else "--"
        outline, zone = focus_strokes(focus)
        for strokes, lw, ls in ((outline, 2.0, style), (zone, 1.0, ":")):
            for pts, closed in strokes:
                pts = pts + pts[:1] if closed else pts
                ax.plot([p[0] for p in pts], [p[1] for p in pts], ls=ls,
                        lw=lw, color=colour, zorder=Z_MARKS)
        if focus.kind.value == "point":
            (x, y), r = focus.points[0], abs(focus.tolerance)
            ax.add_patch(Circle((x, y), r, fill=False, ec=colour, lw=2.0,
                                ls=style, zorder=Z_MARKS))
            ax.plot([x], [y], "+", color=colour, ms=10, zorder=Z_MARKS)
            marks.add("focus_objects", [x - r, x + r], [y - r, y + r])
        else:
            marks.add("focus_objects", [p[0] for p in focus.points],
                      [p[1] for p in focus.points])

    wpg = getattr(project, "water_pressure_grid", None)
    points = [p for p in (wpg.points if wpg is not None else ())
              if _finite(*p[:3])]
    if points:
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        ax.plot(xs, ys, "v", color=PRESSURE_COLOUR, ms=5, alpha=0.7,
                zorder=Z_MARKS)
        for x, y, value in points:
            ax.annotate("%g" % value, (x, y), xytext=(4, 3),
                        textcoords="offset points", fontsize=7,
                        color=PRESSURE_COLOUR, zorder=Z_MARKS,
                        annotation_clip=True)
        marks.add("pressure_points", xs, ys, len(points))
    return marks
