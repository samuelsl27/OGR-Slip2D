# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The water level symbol of the drawings, ▽ (spec 012, RF-5).

INVARIANT.

* One click in either window leaves ONE symbol whose tip is the clicked
  point: an annotation of the shared layer, undone and saved with it.
* The canvas and the PNG draw the core's own shape
  (``water_level_strokes``), upright, its tip on the point, and the same
  size at every zoom; its text, when it has one, is beside it.
* A label placed "above_right" is to the right of the triangle and wholly
  over the point, so the water line does not strike it through (D530). The
  core asks for that place from 0.2.39 on; the tests ask for it themselves,
  and hold with the core before it too.
* It is a drawing. The model has no water because of it, no result is of an
  earlier model, and it cannot be converted to a boundary.
* An agent places it with one point and may give it a text.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pytest  # noqa: E402

from ogr_core.annotations import Annotation, AnnotationKind  # noqa: E402
from ogr_core.annotations import drawing as d  # noqa: E402

KIND = AnnotationKind.WATER_LEVEL
NAME = "Water Level Symbol"


def _symbol(at=(12.0, 20.0), text=""):
    return Annotation(kind=KIND, points=[at], text=text)


def _corners() -> list:
    return [p for pts, _closed in d.water_level_strokes() for p in pts]


class TestTheTool:
    def test_one_click_in_either_window(self):
        import json

        from ogr_core.project import Project
        from ogr_gui.canvas.tool_mode import ToolMode
        from test_interpret_annotations_v1624 import (_click, _entry,
                                                      _surfaces, _Windows)
        with _Windows() as t:
            p, i = t.project, t.interpret
            t.main.canvas.snap_enabled = False
            boundaries, surfaces = len(p.boundaries), _surfaces(i.canvas)
            for w in (i, t.main):
                n = len(p.annotations)
                _entry(w, "Tools", "Draw", NAME).trigger()
                assert w.canvas.tool_mode == ToolMode.DRAW_ANN_WATER_LEVEL
                want = w.canvas.mapToScene(300, 200)
                _click(w.canvas, (300, 200))
                assert len(p.annotations) == n + 1, w
                ann = list(p.annotations)[-1]
                assert ann.kind == KIND and len(ann.points) == 1
                assert abs(ann.points[0][0] - want.x()) < 1e-9
                assert abs(ann.points[0][1] - want.y()) < 1e-9
            # a drawing, not water: nothing of the model moved
            assert len(p.boundaries) == boundaries
            assert i.results_are_current()
            assert _surfaces(i.canvas) == surfaces
            assert not ann.convertible
            back = Project.from_dict(json.loads(json.dumps(p.to_dict())))
            assert [a.kind for a in back.annotations][-2:] == [KIND, KIND]
            t.main._actions["undo"].trigger()
            assert len(p.annotations) == n


class TestTheCanvas:
    def _items(self, annotation):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from ogr_gui.canvas.annotation_items import annotation_items
        return annotation_items(annotation)

    def test_the_cores_shape_upright_with_its_tip_on_the_point(self):
        from PySide6.QtWidgets import QGraphicsItem
        (item,) = self._items(_symbol())
        assert (item.pos().x(), item.pos().y()) == (12.0, 20.0)
        # the size of the screen at any zoom
        assert item.flags() & QGraphicsItem.ItemIgnoresTransformations
        # an item that ignores the view has its y DOWN: the core's runs up
        box = item.path().boundingRect()
        xs, ys = zip(*_corners())
        for got, want in ((box.left(), min(xs)), (box.right(), max(xs)),
                          (box.top(), -max(ys)), (box.bottom(), -min(ys))):
            assert abs(got - want) < 1e-9, (box, want)
        # the triangle stands over its tip, and the strokes are under it
        assert box.top() < 0 < box.bottom() < -box.top()

    def test_its_text_beside_it(self):
        from PySide6.QtWidgets import QGraphicsSimpleTextItem
        items = self._items(_symbol(text="N.F."))
        texts = [i for i in items if isinstance(i, QGraphicsSimpleTextItem)]
        assert [i.text() for i in texts] == ["N.F."] and len(items) == 2
        mark = next(i for i in items if i not in texts)
        left = texts[0].transform().dx()
        assert left > max(x for x, y in _corners() if y <= 0), left
        assert mark.pos() == texts[0].pos()

    def test_a_label_above_right_clears_the_triangle_and_the_line(self):
        self._items(_symbol())                      # the QApplication
        from PySide6.QtWidgets import QGraphicsItem
        from ogr_gui.canvas.annotation_items import _label
        (item,) = _label(d.Label("N.F. 18,00", (12.0, 20.0), "above_right"),
                         _symbol(), False)
        assert (item.pos().x(), item.pos().y()) == (12.0, 20.0)
        assert item.flags() & QGraphicsItem.ItemIgnoresTransformations
        box = item.transform().mapRect(item.boundingRect())
        assert box.left() > max(x for x, _y in _corners()), box
        # the screen's y runs down: over the point is below zero
        assert box.bottom() < 0.0, box


class TestThePicture:
    def test_the_cores_shape_in_pixels_of_the_figure(self):
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure

        from ogr_api.render_annotations import draw_annotations
        from ogr_core.project import Project
        p = Project()
        p.annotations.add(_symbol(text="N.F."))
        for dpi in (96, 192):
            fig = Figure(figsize=(6, 4), dpi=dpi)
            FigureCanvasAgg(fig)
            ax = fig.add_subplot(111)
            ax.set_xlim(0, 50)
            ax.set_ylim(0, 30)
            patch, text = draw_annotations(ax, p)
            assert text.get_text() == "N.F."
            tip = ax.transData.transform((12.0, 20.0))
            box = patch.get_transform().transform_path(
                patch.get_path()).get_extents()
            xs, ys = zip(*_corners())
            k = dpi / 96.0
            for got, want in ((box.x0, tip[0] + k * min(xs)),
                              (box.x1, tip[0] + k * max(xs)),
                              (box.y0, tip[1] + k * min(ys)),
                              (box.y1, tip[1] + k * max(ys))):
                assert abs(got - want) < 1e-6, (dpi, got, want)
            # an outline: a filled one would hide the line it stands on
            assert patch.get_facecolor()[3] == 0.0

    def test_a_label_above_right_clears_the_triangle_and_the_line(self):
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure

        from ogr_api.render_annotations import _label
        for dpi in (96, 192):
            fig = Figure(figsize=(6, 4), dpi=dpi)
            renderer = FigureCanvasAgg(fig).get_renderer()
            ax = fig.add_subplot(111)
            ax.set_xlim(0, 50)
            ax.set_ylim(0, 30)
            (text,) = _label(ax, d.Label("N.F. 18,00", (12.0, 20.0),
                                         "above_right"), _symbol(), 1.0)
            tip = ax.transData.transform((12.0, 20.0))
            box = text.get_window_extent(renderer)
            k = dpi / 96.0
            assert box.x0 > tip[0] + k * max(x for x, _y in _corners()), box
            assert box.y0 > tip[1], (dpi, box, tip)


class TestTheAgent:
    def test_one_point_and_a_text(self):
        from ogr_api import Workspace, call
        from ogr_api.errors import OgrApiError
        ws = Workspace()
        try:
            pid = call(ws, "project_new", name="Level")["project_id"]
            a = call(ws, "annotation_set", project_id=pid,
                     kind="water_level", points_xy=[[12, 20]],
                     text="N.F.")["annotation"]
            assert a["kind"] == "water_level" and a["text"] == "N.F."
            a = call(ws, "annotation_set", project_id=pid,
                     annotation=a["id"], text="HW")["annotation"]
            assert a["text"] == "HW"
            with pytest.raises(OgrApiError):
                call(ws, "annotation_to_boundary", project_id=pid,
                     annotation=a["id"], type="water_table")
        finally:
            ws.shutdown()
