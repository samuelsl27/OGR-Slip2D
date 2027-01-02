# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
D528 (spec 012, RF-10) -- the data tips of Interpret.

INVARIANT. View > Data Tips and the DATA TIPS word are one setting, and it
moves what the pointer shows (rule 7: they wrote two attributes nothing read):

* Maximum and Minimum each give their own text over a material, a support and
  the label of the critical surface; None shows no tip of any kind;
* one mode at a time, and the menu and the word never disagree;
* the moments the tip prints divide to the factor it prints beside them;
* the modeller window's canvas still lets its items speak with tips off.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import QEvent, QPointF  # noqa: E402
from PySide6.QtGui import QHelpEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolTip  # noqa: E402

_STATE: dict = {}


def _run():
    """One searched slope with an active support, shared by the file."""
    if not _STATE:
        from ogr_core.support import ForceApplication
        from ogr_slip2d import BishopSimplified
        from ogr_slip2d.search import GridSearch
        from test_moment_summary_v1624 import _project
        p = _project(application=ForceApplication.ACTIVE)
        _STATE["project"] = p
        _STATE["result"] = GridSearch(
            method=BishopSimplified(), grid_x=(30, 42), grid_y=(20, 32),
            grid_nx=2, grid_ny=2, radius_increment=5, min_radius=5,
            num_slices=20, min_area=0.5).run(p)
    return _STATE["project"], _STATE["result"]


class _Window:
    def __enter__(self):
        from ogr_gui.i18n import current_language, set_language
        from ogr_gui.interpret_window import InterpretWindow
        QApplication.instance() or QApplication([])
        self._lang = current_language()
        set_language("en")
        p, r = _run()
        self.w = InterpretWindow(p, {"bishop_simplified": r}, None)
        self.w.resize(1200, 800)
        self.w.show()
        QApplication.processEvents()
        self.w.canvas.zoom_all()
        return self.w

    def __exit__(self, *_exc):
        from ogr_gui.i18n import set_language
        set_language(self._lang)
        QToolTip.hideText()
        self.w.close()
        self.w.deleteLater()
        QApplication.processEvents()


def _tip(w, x, y):
    """What the canvas decides to show with the pointer at (x, y)."""
    w._on_tip_hover(x, y)
    return w.canvas._data_tip_for(w.canvas.mapFromScene(QPointF(x, y)))


def _label(w):
    found = [i for i in w.canvas.scene().items()
             if getattr(i, "_is_critical_label", False)]
    assert len(found) == 1, found
    return found[0]


def _label_point(w):
    box = _label(w)
    pt = box.deviceTransform(w.canvas.viewportTransform()).map(
        box.rect().center())
    at = w.canvas.mapToScene(pt.toPoint())
    return at.x(), at.y()


def _modes():
    from ogr_ui.data_tip_mode import DataTipMode as M
    return M.MAXIMUM, M.MINIMUM, M.NONE


class TestEachModeGivesItsText:
    #: a point of the soil far from the mass, and one on the bolt's head
    SOIL = (5.0, -5.0)
    BOLT = (52.0, 8.0)

    def test_material_and_support(self):
        full, least, none = _modes()
        with _Window() as w:
            for point, name, only_full in (
                    (self.SOIL, "S", "friction angle"),
                    (self.BOLT, "User-defined", "application")):
                w._data_tip_actions[full].trigger()
                long = _tip(w, *point)
                w._data_tip_actions[least].trigger()
                short = _tip(w, *point)
                w._data_tip_actions[none].trigger()
                assert only_full in long.lower(), long
                assert short and "\n" not in short, short
                assert short in long, (short, long)
                assert name.lower()[:4] in short.lower(), short
                assert _tip(w, *point) == ""

    def test_the_label_of_the_critical_surface(self):
        full, least, none = _modes()
        with _Window() as w:
            at = _label_point(w)
            w._data_tip_actions[full].trigger()
            text = _tip(w, *at)
            crit = w.search_result.critical

            def number(caption):
                return float(re.search(
                    r"^%s: (-?[\d.]+)" % caption, text, re.M).group(1))
            assert abs(number("Factor of safety") - crit.fos) < 1e-4
            ratio = number("Resisting moment") / number("Driving moment")
            assert abs(ratio - crit.fos) < 0.01 * crit.fos, text
            assert number("Average height") > 0.0
            assert "Grid Search" in text, text
            w._data_tip_actions[least].trigger()
            short = _tip(w, *at)
            assert short == "\n".join(text.split("\n")[:3]), short
            assert "Radius" in short
            w._data_tip_actions[none].trigger()
            assert _tip(w, *at) == ""

    def test_the_support_on_the_surface(self):
        """The forces are those of the surface: with one bolt the largest is
        the total, and it is the capacity given per metre of slope."""
        from ogr_gui.data_tips import surface_tip
        from ogr_slip2d.search import SearchResult
        from test_moment_summary_v1624 import CAPACITY, _circle, _solve
        p, _r = _run()
        res = _solve("bishop_simplified", p, _circle())
        text = surface_tip(SearchResult(method_id=res.method_id), res,
                           project=p)
        for caption in ("Largest single support force",
                        "Total support force"):
            assert f"{caption}: {CAPACITY:.2f} kN/m" in text, text
        assert re.search(r"^Active support moment: -", text, re.M), text

    def test_a_method_without_moments_says_so(self):
        from dataclasses import replace
        from ogr_gui.data_tips import surface_tip
        _p, r = _run()
        other = replace(r.critical, method_id="janbu_simplified")
        text = surface_tip(r, other)
        assert "not applicable (this method solves no moment" in text, text
        assert "Driving moment:" not in text


class TestOffIsOff:
    def test_no_tip_reaches_the_screen(self):
        """The regions' own tooltips spoke with the word off."""
        full, _least, none = _modes()
        with _Window() as w:
            x, y = TestEachModeGivesItsText.SOIL

            def shown():
                vp = w.canvas.mapFromScene(QPointF(x, y))
                at = w.canvas.viewport().mapToGlobal(vp)
                QToolTip.showText(at, "nothing came", w.canvas.viewport())
                w._on_tip_hover(x, y)
                w.canvas.viewportEvent(QHelpEvent(QEvent.ToolTip, vp, at))
                return QToolTip.text()
            w._set_data_tips_mode(full)
            assert "friction angle" in shown()
            w._set_data_tips_mode(none)
            assert shown() == "nothing came"

    def test_the_modeller_canvas_is_as_it_was(self):
        from ogr_gui.canvas.canvas_view import CanvasView
        QApplication.instance() or QApplication([])
        canvas = CanvasView(_run()[0])
        assert canvas.tips_off is False
        canvas.deleteLater()


class TestOneSetting:
    def test_one_mode_at_a_time(self):
        with _Window() as w:
            for mode in _modes():
                w._data_tip_actions[mode].trigger()
                ticked = [m for m, a in w._data_tip_actions.items()
                          if a.isChecked()]
                assert ticked == [mode]

    def test_the_word_and_the_menu_agree(self):
        full, least, none = _modes()
        with _Window() as w:
            w._data_tip_actions[least].trigger()
            w.indicators.set_state("DATA TIPS", False)
            assert w._data_tips_mode is none
            assert w._data_tip_actions[none].isChecked()
            w.indicators.set_state("DATA TIPS", True)      # the last one
            assert w._data_tips_mode is least
            assert w._data_tip_actions[least].isChecked()
            w._data_tip_actions[none].trigger()
            assert w.indicators.state("DATA TIPS") is False
            w._data_tip_actions[full].trigger()
            assert w.indicators.state("DATA TIPS") is True


class TestTheLabel:
    def test_it_carries_the_critical_factor(self):
        with _Window() as w:
            text = [c.text() for c in _label(w).childItems()]
            assert text == [f"{w.search_result.critical.fos:.3f}"]

    def test_a_query_on_it_takes_its_place(self):
        with _Window() as w:
            w._commit_query(w.search_result.critical)
            items = w.canvas.scene().items()
            assert not [i for i in items
                        if getattr(i, "_is_critical_label", False)]
            assert len([i for i in items
                        if getattr(i, "_is_query_label", False)]) == 1


class TestSpanish:
    def test_the_whole_tip(self):
        from ogr_gui.data_tips import surface_tip
        from ogr_gui.i18n import current_language, set_language
        from ogr_slip2d import moment_summary as M
        from ogr_gui.i18n import tr
        p, r = _run()
        before = current_language()
        set_language("es")
        try:
            text = surface_tip(r, r.critical, project=p,
                               search_method="grid")
            assert "Momento resistente: " in text, text
            assert "Anchura horizontal: " in text, text
            for word in ("moment:", "Surface", "Area", "support", "height"):
                assert word not in text, text
            for reason in (M.NO_MOMENT_EQUATION, M.NOT_PUBLISHED,
                           M.DOES_NOT_CLOSE):
                assert tr(reason) != reason
        finally:
            set_language(before)
