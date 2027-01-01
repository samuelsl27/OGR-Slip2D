# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.644 (D578) — over the dark paper, the strokes of a result are seen.

WHAT INVARIANT THIS PROTECTS.

The queried surface, its radii and its label were black, and the arrows of a
slice dark, whatever the theme: 1.1:1 to 2.8:1 over what they had under them.

1. **3:1 for a stroke and 4.5:1 for a text** (WCAG 2.1, criteria 1.4.11 and
   1.4.3), each against what is UNDER it, read from the image with and
   without the stroke. The queried surface with a light and with a dark
   material: no one colour passes over both. An arrow keeps the colour that
   names its force, and that colour is told from its edge.
2. **Paper is paper:** in the light theme what is ink has the colour of
   always, with no edge, and Export Image gives the same pixels from either
   theme.
3. **Changing the theme with the window open** leaves what opening it in
   that theme draws.
4. v0.1.646, the owner's decisions: **the arrows have their edge in both
   themes,** where the base shear lies on the critical surface, as red as it
   is; and **the external boundary with its default colour is ink,** while
   the colour a user chose is drawn as chosen.
"""
from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

import numpy as np  # noqa: E402
from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import (QApplication, QGraphicsLineItem,  # noqa: E402
                               QGraphicsPathItem, QGraphicsSimpleTextItem)

_RUN: dict = {}


def _results():
    """The demo slope and its Spencer result: Spencer has E and X too."""
    if not _RUN:
        from ogr_core.project.demo import build_demo_project
        from ogr_slip2d.analysis_runner import run_analysis
        p = build_demo_project()
        s = p.settings.search
        s.grid_nx = s.grid_ny = 4
        s.radius_increment = 4
        p.settings.advanced.parallel_search = False
        _RUN["p"] = p
        _RUN["r"] = run_analysis(p, ["spencer"],
                                 allow_unconfigured=True).results
    return _RUN["p"], _RUN["r"]


@contextlib.contextmanager
def _theme(name):
    from PySide6.QtGui import QPalette
    from ogr_gui.resources import icons
    from ogr_gui.themes import apply_theme
    app = QApplication.instance() or QApplication([])
    # the sheet itself: an application no theme has touched has none, and
    # ``apply_theme("light")`` would leave it with one
    sheet, palette = app.styleSheet(), QPalette(app.palette())
    apply_theme(app, name)
    try:
        yield app
    finally:
        app.setStyleSheet(sheet)
        app.setPalette(palette)
        icons.reset_cache()


@contextlib.contextmanager
def _interpret(material=None):
    """Interpret with a slice marked and a Query that is neither critical
    nor selected: those two have a colour of their own."""
    from ogr_gui.interpret_window import InterpretWindow
    p, results = _results()
    colours = [m.color for m in p.materials]
    for m in p.materials:
        m.color = material or m.color
    w = InterpretWindow(p, results, None)
    try:
        w.resize(1366, 728)
        w.show()
        QApplication.processEvents()
        crit = w.search_result.critical
        rest = sorted((r for r in w.search_result.evaluations
                       if r.converged and r is not crit),
                      key=lambda r: r.fos)
        w._commit_query(rest[len(rest) // 2])
        w._selected_result = w._selected_surface_id = None
        w._refresh_canvas_with_highlights()
        w._show_slice(crit.slices[len(crit.slices) // 2], crit)
        yield w
    finally:
        for m, colour in zip(p.materials, colours):
            m.color = colour
        w.close()
        w.deleteLater()


def _array(image) -> np.ndarray:
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    data = np.frombuffer(image.constBits(), dtype=np.uint8)
    return data.reshape(image.height(), image.width(), 4)[:, :, 2::-1].copy()


def _view(w) -> np.ndarray:
    QApplication.processEvents()
    return _array(w.canvas.viewport().grab().toImage())


def _luminance(rgb) -> np.ndarray:
    v = np.asarray(rgb, dtype=float) / 255.0
    v = np.where(v <= 0.03928, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    return v @ np.array([0.2126, 0.7152, 0.0722])


def _ratio(a, b) -> np.ndarray:
    """Contrast ratio of two colours (WCAG 2)."""
    la, lb = _luminance(a), _luminance(b)
    return (np.maximum(la, lb) + 0.05) / (np.minimum(la, lb) + 0.05)


def _least(w, items, points) -> float:
    """The least contrast of ``items`` with what they cover, over model
    ``points`` of theirs: at each, the best of the stroke and its edge."""
    drawn = _view(w)
    for i in items:
        i.setVisible(False)
    under = _view(w)
    for i in items:
        i.setVisible(True)
    out = []
    for x, y in points:
        q = w.canvas.mapFromScene(QPointF(x, y))
        if not (4 <= q.x() < drawn.shape[1] - 4
                and 4 <= q.y() < drawn.shape[0] - 4):
            continue
        near = np.s_[q.y() - 3:q.y() + 4, q.x() - 3:q.x() + 4]
        out.append(_ratio(drawn[near], under[near]).max())
    assert out, "none of its points is in the view"
    return min(out)


def _marked(w) -> list:
    return [i for i in w.canvas.scene().items()
            if getattr(i, "_is_slice_highlight", False)]


def _shafts(w) -> dict:
    """Of each colour of force, its longest stroke."""
    out: dict = {}
    for i in _marked(w):
        if isinstance(i, QGraphicsLineItem):
            name = i.pen().color().name()
            if name not in out or i.line().length() > out[name].line().length():
                out[name] = i
    return out


def _white_beside(w, line) -> list:
    """Of each side of a shaft, the share of its length with white by it.

    Along the shaft and not at a point: the edge shows 1.5 px, so whether one
    pixel falls whole inside it depends on where the shaft lies among the
    pixels, that is, on the size the fonts of each system leave the canvas.
    Counting white pixels at two points passed here and failed on Linux. 180
    is what still reads 3:1 against the red of the shaft; without the edge
    the share is 0 on both sides."""
    seen, to_view = _view(w), w.canvas.viewportTransform()
    a, b = to_view.map(line.p1()), to_view.map(line.p2())
    along = np.array([b.x() - a.x(), b.y() - a.y()])
    across = np.array([-along[1], along[0]]) / np.hypot(*along)
    spots = np.array([a.x(), a.y()]) + np.linspace(0.3, 0.7, 41)[:, None] * along
    out = []
    for side in (1.0, -1.0):
        white = np.zeros(len(spots), dtype=bool)
        for r in np.arange(1.0, 3.01, 0.25):
            x, y = np.floor(spots + side * r * across).astype(int).T
            white |= seen[y, x].min(axis=1) > 180
        out.append(float(white.mean()))
    return out


def _black(w) -> list:
    """The paths of the Query: its surface and its two radii."""
    from ogr_gui.canvas.graphics_items import SlipRadiiItem, SlipSurfaceItem
    crit = w.search_result.critical.surface.to_dict()["id"]
    query = w._queries()[0].surface.to_dict()["id"]
    assert query != crit
    return [i for i in w.canvas.scene().items()
            if isinstance(i, (SlipSurfaceItem, SlipRadiiItem))
            and i.surface_dict.get("id") == query]


def _label(w):
    return next(i for i in w.canvas.scene().items()
                if getattr(i, "_is_query_label", False))


class TestSeenOverTheDarkPaper:

    def test_the_five_forces_of_a_slice(self):
        from PySide6.QtGui import QColor
        with _theme("dark"):
            for material in (None, "#3a2a1a"):
                with _interpret(material) as w:
                    s, _res = w.slice_dock.current()
                    w.canvas.zoom_to_point(
                        s.x_centre, 0.5 * (s.base_y_left + s.top_y_left), 2.0)
                    strokes = [i for i in _marked(w) if isinstance(
                        i, (QGraphicsLineItem, QGraphicsPathItem))]
                    edge, = [i for i in strokes
                             if isinstance(i, QGraphicsPathItem)]
                    white = edge.pen().color().getRgb()[:3]
                    shafts = _shafts(w)
                    assert len(shafts) == 5, sorted(shafts)
                    for name, shaft in shafts.items():
                        line = shaft.line()
                        got = _least(w, strokes, [
                            (line.pointAt(t).x(), line.pointAt(t).y())
                            for t in (0.3, 0.45, 0.6)])
                        assert got >= 3.0, (material, name, got)
                        own = _ratio(QColor(name).getRgb()[:3], white)
                        assert own >= 3.0, (name, own)

    def test_the_queried_surface_and_its_radii(self):
        with _theme("dark"):
            for material in ("#f5e6c8", "#3a2a1a"):
                with _interpret(material) as w:
                    w.canvas.zoom_all()
                    w.canvas.zoom_by(0.45)
                    items = _black(w)
                    assert len(items) == 2
                    for item in items:
                        path = item.path()
                        at = [path.pointAtPercent(t / 20)
                              for t in range(1, 20)]
                        got = _least(w, [item], [(p.x(), p.y()) for p in at])
                        assert got >= 3.0, (material, type(item), got)

    def test_the_labels(self):
        """On the paper and on the brightest and darkest colours of the
        scale: the letters against their edge, and one of the two against
        what is under them."""
        from PySide6.QtGui import QColor, QPainter
        from ogr_gui.canvas.inks import EdgedText
        with _theme("dark"):
            for colour, own in (("#101010", False), ("#c0392b", True)):
                item = EdgedText("1.234", colour, own)
                ink, edge = item.brush().color(), item._edge
                assert _ratio(ink.getRgb()[:3], edge.getRgb()[:3]) >= 4.5
                for under in ("#1f1f1f", "#fde725", "#21918c", "#440154"):
                    image = QImage(80, 30, QImage.Format.Format_RGB32)
                    image.fill(QColor(under))
                    painter = QPainter(image)
                    painter.translate(10, 5)
                    item.paint(painter, None)
                    painter.end()
                    seen = _ratio(_array(image).reshape(-1, 3),
                                  QColor(under).getRgb()[:3])
                    assert seen.max() >= 3.0, (colour, under, seen.max())
            with _interpret() as w:
                assert isinstance(_label(w), EdgedText)
                assert _label(w).brush().color().name() == "#e0e0e0"


class TestPaperIsPaper:

    def _colours(self, w) -> tuple:
        return ([i.pen().color().name() for i in _black(w)],
                [i._edge for i in _black(w)],
                _label(w).brush().color().name(), _label(w)._edge,
                [i.isVisible() for i in _marked(w)
                 if isinstance(i, QGraphicsPathItem)])

    def test_the_light_theme_has_its_inks_and_no_edge(self):
        with _theme("light"), _interpret() as w:
            assert self._colours(w) == (["#000000"] * 2, [None] * 2,
                                        "#101010", None, [True])
            # a text with nothing added is painted by Qt itself
            plain = QGraphicsSimpleTextItem(_label(w).text())
            plain.setFont(_label(w).font())
            assert plain.boundingRect() == _label(w).boundingRect()

    def test_the_figure_is_the_same_from_either_theme(self):
        from ogr_gui.canvas.figure import figure_image
        figures = []
        for name in ("light", "dark"):
            with _theme(name), _interpret() as w:
                # not the letter of the water table: the font it falls back
                # to without a screen depends on the sheet of the theme
                w.canvas.display_options.show_water_table = False
                w._refresh_canvas_with_highlights()
                w.canvas.refresh_scene()
                before = _view(w)
                figures.append(_array(figure_image(w.canvas, 900)))
                # and the screen is left as it was
                assert np.array_equal(before, _view(w)), name
        assert np.array_equal(*figures)


class TestTheArrowsOverWhitePaper:

    def test_each_force_is_told_from_its_edge(self):
        """And the edge from what the arrows lie on: the base shear is over
        the critical surface, and both are red."""
        from PySide6.QtGui import QColor
        with _theme("light"), _interpret() as w:
            s, _res = w.slice_dock.current()
            w.canvas.zoom_to_point(
                s.x_centre, 0.5 * (s.base_y_left + s.top_y_left), 2.0)
            shafts = _shafts(w)
            line = shafts["#c0392b"].line()
            QApplication.processEvents()
            # white on the two sides of the shaft, not the red of the surface
            sides = _white_beside(w, line)
            assert min(sides) >= 0.1, sides
            for name in shafts:
                assert _ratio(QColor(name).getRgb()[:3],
                              (255, 255, 255)) >= 3.0, name


class TestTheExternalBoundary:

    def _outline(self, w):
        from ogr_core.geometry import BoundaryType
        return next(i for i in w.canvas._boundary_items
                    if i.boundary.btype == BoundaryType.EXTERNAL)

    def test_its_default_colour_is_ink_and_a_chosen_one_is_not(self):
        with _theme("light"), _interpret() as w:
            assert self._outline(w).pen().color().name() == "#2c2c2c"
            with _theme("dark"):
                w.retheme()
                assert self._outline(w).pen().color().name() == "#e0e0e0"
                with w.canvas.on_paper():
                    assert self._outline(w).pen().color().name() == "#2c2c2c"
                w.canvas.display_options.color_external = "#aa3300"
                w.canvas.refresh_scene()
                assert self._outline(w).pen().color().name() == "#aa3300"
                with w.canvas.on_paper():
                    assert self._outline(w).pen().color().name() == "#aa3300"

    def test_it_is_seen_over_the_dark_paper(self):
        with _theme("dark"), _interpret() as w:
            w.canvas.zoom_all()
            item = self._outline(w)
            # its two ends of the ground, away from the vertices
            got = _least(w, [item], [(5.0, 25.0), (45.0, 15.0)])
            assert got >= 3.0, got


class TestTheThemeChangesWithTheWindowOpen:

    def test_it_is_as_opened_in_that_theme(self):
        """By the strokes and not by the pixels: the sheet of a theme lays
        the docks out again, and that moves the view."""
        def dress(w):
            return ([(i.pen().color().name(),
                      i._edge is not None and i._edge.isVisible())
                     for i in _black(w)],
                    _label(w).brush().color().name(),
                    _label(w)._edge is not None,
                    [i.isVisible() for i in _marked(w)
                     if isinstance(i, QGraphicsPathItem)])
        opened = {}
        for name in ("light", "dark"):
            with _theme(name), _interpret() as w:
                opened[name] = dress(w)
        assert opened["light"] != opened["dark"]
        for first, then in (("light", "dark"), ("dark", "light")):
            with _theme(first), _interpret() as w:
                with _theme(then):
                    w.retheme()
                    assert dress(w) == opened[then], then
