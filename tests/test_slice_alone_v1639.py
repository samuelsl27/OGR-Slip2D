# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.639 (D563) — Hide Geometry leaves the slice and its slip surface.

WHAT INVARIANT THIS PROTECTS.

Hide Geometry turned eleven Display Options off. What had no option, or one
nobody read, stayed in the «clean capture»: loads, slope limits, focus
objects, the user's surfaces, annotations, the water layers, the map of
centres.

1. **By what STAYS and not by what goes:** a model with one of everything,
   hidden, leaves the slice with its forces and ONE slip surface. A new kind
   of drawing is hidden without being added to any list, here or there.
2. **The surface is the slice's:** it changes with the slice of the panel.
3. **All of it comes back,** and the options are the user's: one turned off
   before, or changed meanwhile, is as they left it.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_interpret_comparisons_v1625 import _Interpret  # noqa: E402


def _one_of_everything(p) -> None:
    from ogr_core.annotations import Annotation, AnnotationKind
    from ogr_core.fem.generator import generate_mesh_for_project
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.geometry.focus import FocusKind, FocusObject
    from ogr_core.hydraulic.water_pressure_grid import WaterPressureGrid
    from ogr_core.loads import DistributedLoad, LineLoad
    from ogr_core.support import SupportInstance, UserDefined
    from ogr_slip2d.surface import SlipCircle
    from ogr_core.geometry.user_polyline import UserPolylineSurface

    def line(btype, *points):
        p.add_boundary(Boundary(polyline=Polyline(
            vertices=[Vertex(*xy) for xy in points]), btype=btype))
    line(BoundaryType.PIEZOMETRIC, (0, 5), (50, 5))
    line(BoundaryType.DRAWDOWN, (0, 4), (50, 4))
    line(BoundaryType.TENSION_CRACK, (0, 23), (24, 23))
    line(BoundaryType.WEAK_LAYER, (0, 3), (50, 3))
    p.fem_mesh = generate_mesh_for_project(p, target_elements=60)
    p.water_pressure_grid = WaterPressureGrid(points=[(10.0, 10.0, 5.0)])
    p.distributed_loads.append(DistributedLoad(
        start=Vertex(5, 25), end=Vertex(15, 25), magnitude_1=20.0))
    p.line_loads.append(LineLoad(point=Vertex(20, 25), magnitude=30.0))
    p.support_types = [UserDefined()]
    p.supports.append(SupportInstance(
        type_id="user_defined", head=Vertex(30, 20), tail=Vertex(18, 18)))
    p.user_surfaces = [SlipCircle(centre_x=36.0, centre_y=34.0, radius=20.0)]
    p.user_polylines = [UserPolylineSurface.from_points(
        [(20, 25), (28, 14), (38, 15)])]
    p.focus_objects = [FocusObject(kind=FocusKind.LINE,
                                   points=[(20.0, 10.0), (40.0, 10.0)])]
    p.settings.search.slope_limit_left = 10.0
    p.settings.search.slope_limit_right = 45.0
    p.annotations.add(Annotation(kind=AnnotationKind.TEXT,
                                 points=[(5.0, 2.0)], text="here"))


class _Full(_Interpret):
    """Interpret on a model with one of everything, a slice in the panel."""

    def __enter__(self):
        from ogr_core.annotations import Annotation, AnnotationKind
        w = super().__enter__()
        _one_of_everything(w.project)
        w.canvas.overlay_annotations = [Annotation(
            kind=AnnotationKind.POLYLINE, points=[(0, 9), (50, 9)])]
        w._toggle_slices(True)
        w._thrust_visible = True
        w.canvas.refresh_scene()
        crit = w.search_result.critical
        w._show_slice(crit.slices[len(crit.slices) // 2], crit)
        w._refresh_canvas_with_highlights()
        return w


def _kinds(w) -> Counter:
    return Counter(type(i).__name__ for i in w.canvas.scene().items())


def _surfaces(w) -> list:
    from ogr_gui.canvas.graphics_items import SlipSurfaceItem
    return [i for i in w.canvas.scene().items()
            if isinstance(i, SlipSurfaceItem)]


def _others(w) -> list:
    """What is neither a slip surface nor the slice with its forces."""
    drawn = _surfaces(w)
    return [type(i).__name__ for i in w.canvas.scene().items()
            if i not in drawn and not getattr(i, "_is_slice_highlight", False)]


def _of(item) -> str:
    return item.surface_dict["id"]


class TestWhatStays:

    def test_the_slice_its_forces_and_one_surface(self):
        with _Full() as w:
            full = _kinds(w)
            assert len(_others(w)) > 40 and len(full) > 10, full
            w._set_geometry_hidden(True)
            assert _others(w) == []
            (surface,) = _surfaces(w)
            crit = w.search_result.critical
            assert _of(surface) == crit.surface.to_dict()["id"]
            marks = [i for i in w.canvas.scene().items()
                     if getattr(i, "_is_slice_highlight", False)]
            assert len(marks) > 1       # the slice, and its forces
            w._set_geometry_hidden(False)
            assert _kinds(w) == full

    def test_neither_the_grid_nor_the_ruler(self):
        with _Full() as w:
            painted = []
            for name in ("_draw_grid", "_draw_ruler"):
                setattr(w.canvas, name,
                        lambda *a, name=name: painted.append(name))
            w._set_geometry_hidden(True)
            w.canvas.grab()
            assert painted == [] and not w.canvas.ruler_shown
            w._set_geometry_hidden(False)
            w.canvas.grab()
            assert set(painted) == {"_draw_grid", "_draw_ruler"}

    def test_nothing_drawn_meanwhile_comes_into_it(self):
        """What the menus draw over the result, chosen while it is hidden."""
        with _Full() as w:
            w._set_geometry_hidden(True)
            w._surface_mode = "all"
            w._show_minima = True
            w._refresh_canvas_with_highlights()
            w._toggle_slices(False)
            w._toggle_slices(True)
            w._toggle_thrust_line(True)
            w._refresh_overlays()
            w._on_canvas_hover(25.0, 35.0)
            w.canvas.redraw_annotations()
            with w.canvas.on_paper():
                assert _others(w) == []
            assert _others(w) == [] and len(_surfaces(w)) == 1
            w._set_geometry_hidden(False)
            assert any(getattr(i, "_is_slice_line", False)
                       for i in w.canvas.scene().items())


class TestItIsTheSurfaceOfTheSlice:

    def test_it_changes_with_the_slice_of_the_panel(self):
        with _Full() as w:
            w._set_geometry_hidden(True)
            crit = w.search_result.critical
            other = next(r for r in w.search_result.valid()
                         if r is not crit and r.slices)
            w._show_slice(other.slices[0], other)
            assert [_of(i) for i in _surfaces(w)] == [
                other.surface.to_dict()["id"]]
            assert _others(w) == []

    def test_without_a_slice_it_is_the_one_the_queries_act_on(self):
        with _Interpret() as w:
            w._set_geometry_hidden(True)
            assert [_of(i) for i in _surfaces(w)] == [
                w._query_target().surface.to_dict()["id"]]
            w._show_method("spencer")       # which empties the panel
            assert len(_surfaces(w)) == 1 and _others(w) == []

    def test_a_surface_without_a_factor(self):
        """One of Surfaces With Error Code has slices and no factor."""
        import copy
        with _Interpret() as w:
            res = copy.copy(w.search_result.critical)
            res.fos = None
            w._set_geometry_hidden(True)
            w._show_slice(res.slices[0], res)
            assert len(_surfaces(w)) == 1


class TestTheOptionsAreTheUsers:

    def test_one_turned_off_before_and_one_meanwhile(self):
        with _Full() as w:
            w.canvas.display_options.show_weak_layer = False
            w.canvas.refresh_scene()
            w._refresh_canvas_with_highlights()
            before, options = _kinds(w), dict(vars(w.canvas.display_options))
            w._set_geometry_hidden(True)
            assert vars(w.canvas.display_options) == options
            w._set_geometry_hidden(False)
            assert _kinds(w) == before
            assert vars(w.canvas.display_options) == options
            # until 0.1.638 the options saved were put back over this
            w._set_geometry_hidden(True)
            w.canvas.set_grid_visible(False)
            w._set_geometry_hidden(False)
            assert not w.canvas.display_options.show_grid

    def test_the_loads_follow_their_option(self):
        with _Full() as w:
            def loads():
                return sum(n for k, n in _kinds(w).items() if "Load" in k)
            assert loads() == 2
            w.canvas.display_options.show_loads = False
            w.canvas.refresh_scene()
            assert loads() == 0
