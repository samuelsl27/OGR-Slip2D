# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.641 (D565) -- the picture of an agent draws what narrows the search and
what stands on the slope.

The canvas drew the focus objects, the explicit slope limits, the user's
surfaces, the grid of centres, the pressure points and the ponded water;
``model_render`` drew none of them, so an agent that had just narrowed a
search saw the same picture as before.

The invariants:

* **each kind changes the picture where it is, and nowhere else**: the
  pixels of its colour appear in a box around its coordinates, and a box
  away from it stays pixel for pixel;
* **the framing is the model's**: a circle of 5000 m leaves the axes alone,
  and ``partly_outside`` says that it does not fit;
* a model with none of it gives the PNG it gave, and **so does the report**,
  whose figures are of a result;
* what the engine does not read, or has no finite coordinates, is not drawn
  and does not fail;
* the window and the picture ask one module where each thing is.
"""
from __future__ import annotations

import io
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

ROOT = Path(__file__).resolve().parents[1]


def _demo(add=None):
    from ogr_core.project.demo import build_demo_project
    p = build_demo_project()
    if add is not None:
        add(p)
    return p


def _focus(kind, points, **kw):
    from ogr_slip2d.focus import FocusKind, FocusObject
    return lambda p: p.focus_objects.append(
        FocusObject(kind=FocusKind(kind), points=points, **kw))


def _limits(p):
    p.settings.search.slope_limit_left = 10.0
    p.settings.search.slope_limit_right = 40.0


def _grid(p):
    s = p.settings.search
    s.grid_x_min, s.grid_x_max = 20.0, 30.0
    s.grid_y_min, s.grid_y_max = 26.0, 40.0
    s.grid_nx, s.grid_ny = 4, 3


def _polyline(p):
    from ogr_slip2d.surface import UserPolylineSurface
    p.user_polylines.append(UserPolylineSurface.from_points(
        [(20.0, 25.0), (30.0, 12.0), (40.0, 15.0)]))


def _circle(p, r=14.0):
    from ogr_slip2d.surface import SlipCircle
    p.user_surfaces.append(SlipCircle(centre_x=30.0, centre_y=26.0, radius=r))


def _pressures(p):
    from ogr_core.hydraulic import WaterPressureGrid
    p.water_pressure_grid = WaterPressureGrid(
        points=[(10.0, 5.0, 40.0), (12.0, 5.0, 41.0), (11.0, 7.0, 25.0)])


def _pond(p):
    from ogr_core.geometry import BoundaryType, Vertex
    for b in p.boundaries:
        if b.btype == BoundaryType.WATER_TABLE:
            b.polyline.vertices[:] = [Vertex(0, 18), Vertex(50, 18)]


def _picture(project, **options):
    """(RGB pixels, the axes, what was marked): the axes' transform turns a
    coordinate of the model into a pixel."""
    import matplotlib.figure as mf
    from matplotlib.image import imread
    from ogr_api.render import render_model
    kept, real = [], mf.Figure.savefig

    def savefig(fig, *a, **k):
        kept.append(fig)
        return real(fig, *a, **k)

    mf.Figure.savefig = savefig
    try:
        png, marked = render_model(project, **options)
    finally:
        mf.Figure.savefig = real
    pixels = (imread(io.BytesIO(png))[:, :, :3] * 255).round().astype(int)
    return pixels, kept[0].axes[0], marked


def _around(pixels, ax, x, y, half=9):
    u, v = ax.transData.transform((x, y))
    row, col = int(round(pixels.shape[0] - v)), int(round(u))
    return pixels[max(0, row - half):row + half + 1,
                  max(0, col - half):col + half + 1]


#: kind: (what adds it, where it shows, a point far from all of it)
_KINDS = {
    "focus point": (_focus("point", [(25.0, 12.0)], tolerance=2.0),
                    (25.0, 12.0), (5.0, 3.0), "focus_objects"),
    "focus line": (_focus("line", [(20.0, 5.0), (20.0, 15.0)]),
                   (20.0, 10.0), (45.0, 3.0), "focus_objects"),
    "focus window": (_focus("window", [(20.0, 5.0), (30.0, 5.0),
                                       (30.0, 12.0), (20.0, 12.0)]),
                     (30.0, 5.0), (5.0, 15.0), "focus_objects"),
    "focus tangent": (_focus("tangent", [(20.0, 5.0), (40.0, 5.0)],
                             tolerance=2.0),
                      (30.0, 7.0), (5.0, 15.0), "focus_objects"),
    "slope limits": (_limits, (40.0, 15.3), (25.0, 3.0), "slope_limits"),
    "search grid": (_grid, (25.0, 26.0), (5.0, 3.0), "search_grid_centres"),
    "user polyline": (_polyline, (30.0, 12.0), (5.0, 3.0), "user_surfaces"),
    "user circle": (_circle, (30.0, 12.0), (5.0, 3.0), "user_surfaces"),
    "pressure points": (_pressures, (10.0, 5.0), (40.0, 3.0),
                        "pressure_points"),
}


class TestEachKindIsWhereItIs:
    def test_it_changes_its_place_and_not_another(self):
        before, ax0, said = _picture(_demo(), search_marks=True)
        assert said == {"drawn": {}, "partly_outside": []}
        for name, (add, here, far, kind) in _KINDS.items():
            after, ax, said = _picture(_demo(add), search_marks=True)
            assert list(said["drawn"]) == [kind], name
            assert (ax.get_xlim(), ax.get_ylim()) == (
                ax0.get_xlim(), ax0.get_ylim()), name
            assert (_around(before, ax, *here)
                    != _around(after, ax, *here)).any(), name
            assert (_around(before, ax, *far)
                    == _around(after, ax, *far)).all(), name

    def test_the_pond_is_where_the_water_is_over_the_ground(self):
        """Water at y = 18: over the toe (y = 15) from x = 32.1, and under
        the crest (y = 25)."""
        project = _demo(_pond)
        before, ax, _ = _picture(project)
        after, _ax, said = _picture(project, search_marks=True)
        assert said["drawn"] == {"ponded_water": 1}
        assert (_around(before, ax, 42.0, 16.5)
                != _around(after, ax, 42.0, 16.5)).all(axis=2).any()
        assert (_around(before, ax, 15.0, 16.5)
                == _around(after, ax, 15.0, 16.5)).all()

    def test_a_disabled_focus_is_grey(self):
        from matplotlib.colors import to_rgb
        from ogr_api import model_marks
        where = (20.0, 10.0)
        for enabled, colour in ((True, model_marks.FOCUS_COLOUR),
                                (False, model_marks.FOCUS_DISABLED)):
            add = _focus("line", [(20.0, 5.0), (20.0, 15.0)],
                         enabled=enabled)
            pixels, ax, _ = _picture(_demo(add), search_marks=True)
            rgb = np.array([round(255 * c) for c in to_rgb(colour)])
            box = _around(pixels, ax, *where, half=20)
            assert (np.abs(box - rgb).max(axis=2) <= 6).any(), enabled


class TestTheFramingIsTheModels:
    def test_a_huge_circle_leaves_the_axes_alone_and_is_said_to_be_cut(self):
        _p, bare, _ = _picture(_demo(), search_marks=True)
        _p, ax, said = _picture(_demo(lambda p: _circle(p, 5000.0)),
                                search_marks=True)
        assert (ax.get_xlim(), ax.get_ylim()) == (bare.get_xlim(),
                                                  bare.get_ylim())
        assert said == {"drawn": {"user_surfaces": 1},
                        "partly_outside": ["user_surfaces"]}

    def test_a_grid_above_the_slope_is_said_to_be_cut(self):
        said = _picture(_demo(_grid), search_marks=True)[2]
        assert said == {"drawn": {"search_grid_centres": 20},
                        "partly_outside": ["search_grid_centres"]}

    def test_what_fits_is_not(self):
        said = _picture(_demo(_polyline), search_marks=True)[2]
        assert said["partly_outside"] == []


class TestWhatDoesNotChange:
    def test_a_model_with_none_of_it_gives_the_same_png(self):
        from ogr_api.render import render_model, render_png
        p = _demo()
        assert render_model(p, search_marks=True)[0] == render_png(p)

    def test_the_automatic_grid_is_not_drawn(self):
        """It is not in the model: nobody narrowed anything."""
        from ogr_api.model_marks import defined_grid
        assert defined_grid(_demo()) is None

    def test_the_figures_of_the_report_have_none(self):
        """The same bytes with and without all of it."""
        from ogr_api.render import render_png

        def everything(p):
            for add, _here, _far, _kind in _KINDS.values():
                add(p)
        assert render_png(_demo(everything)) == render_png(_demo())
        source = (ROOT / "ogr_api" / "report_figures.py").read_text(
            encoding="utf-8")
        assert "search_marks" not in source


class TestWhatIsNotReadIsNotDrawn:
    def test_nothing_finite_is_nothing_drawn(self):
        nan = math.nan

        def broken(p):
            for add in (_focus("point", [(nan, 3.0)]),
                        _focus("line", [(1.0, 2.0)]),
                        _focus("window", [(1.0, 1.0), (math.inf, 2.0),
                                          (3.0, 3.0)])):
                add(p)
            _circle(p, nan)
            _pressures(p)
            p.water_pressure_grid.points[:] = [(1.0, 1.0, nan)]
            _grid(p)
            p.settings.search.grid_y_max = None
        assert _picture(_demo(broken), search_marks=True)[2] == {
            "drawn": {}, "partly_outside": []}

    def test_a_hidden_water_table_makes_no_pond(self):
        from ogr_core.geometry import BoundaryType

        def hidden(p):
            _pond(p)
            for b in p.boundaries:
                if b.btype == BoundaryType.WATER_TABLE:
                    b.visible = False
        assert _picture(_demo(hidden), search_marks=True)[2]["drawn"] == {}

    def test_a_project_without_a_boundary(self):
        from ogr_core.project.project import Project
        p = Project("empty")
        _limits(p)
        assert _picture(p, search_marks=True)[2]["drawn"] == {}


class TestTheOperation:
    def test_it_asks_for_them_and_says_which(self):
        from ogr_api.ops.project import project_new
        from ogr_api.ops.view import model_render
        from ogr_api.workspace import Workspace
        ws = Workspace()
        project_new(ws, name="x", template="demo")
        bare = model_render(ws)
        assert (bare["drawn"], bare["partly_outside"]) == ({}, [])
        project = ws.get(None).project
        _limits(project)
        _grid(project)
        out = model_render(ws)
        assert out["drawn"] == {"search_grid_centres": 20, "slope_limits": 2}
        assert out["partly_outside"] == ["search_grid_centres"]
        assert out["png"] != bare["png"]


class TestOnePlaceSaysWhereTheyAre:
    def test_the_canvas_draws_the_same_centres_and_limits(self):
        from PySide6.QtWidgets import (QApplication, QGraphicsLineItem,
                                       QGraphicsPolygonItem, QGraphicsScene)
        from ogr_api import model_marks
        from ogr_gui.canvas.canvas_view import CanvasView
        QApplication.instance() or QApplication([])
        view = CanvasView()
        view.project = project = _demo(lambda p: (_limits(p), _grid(p)))

        scene = QGraphicsScene()
        view._draw_slip_search_grid(scene)
        level = [i.line() for i in scene.items()
                 if isinstance(i, QGraphicsLineItem)
                 and i.line().dy() == 0.0]
        s = project.settings.search
        assert sorted((round((l.x1() + l.x2()) / 2, 9), round(l.y1(), 9))
                      for l in level) == sorted(
            (round(x, 9), round(y, 9)) for x, y in model_marks.grid_centres(
                *model_marks.defined_grid(project), s.grid_nx, s.grid_ny))

        scene = QGraphicsScene()
        view._draw_slope_limits(scene)
        apex = sorted((i.polygon()[2].x(), i.polygon()[2].y())
                      for i in scene.items()
                      if isinstance(i, QGraphicsPolygonItem))
        # the ground of the demo at x = 10 and x = 40, by its vertices
        assert apex == model_marks.slope_limit_points(project) == [
            (10.0, 25.0), (40.0, 15.0)]

    def test_the_module_has_no_qt(self):
        source = (ROOT / "ogr_api" / "model_marks.py").read_text(
            encoding="utf-8")
        assert "PySide6" not in source and "ogr_gui" not in source
