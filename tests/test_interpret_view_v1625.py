# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Where the legend of Interpret stands, and View > Reset View (spec 012, RF-12
and RF-13).

INVARIANT.

* The legend is ONE widget: in its panel, or over the corner asked for,
  whatever size the view takes, on the screen and on the printed sheet. In a
  corner the mouse still reaches the drawing, and its background is the only
  thing that covers it.
* What Legend Options says of the numbers is said by the drawing too, stays
  after a method switch, and does not turn bands into a gradient.
* Reset View undoes EVERY view option, checked by changing them all, and
  leaves the user's work: queries, factor labels, the model.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QAction  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402
from test_interpret_comparisons_v1625 import _Interpret, _entries  # noqa: E402


class _Shown(_Interpret):
    def __enter__(self):
        w = super().__enter__()
        w.resize(1200, 800)
        w.show()
        QApplication.processEvents()
        w.canvas.zoom_all()
        return w


def _options(w, accept=True, **values):
    """Legend Options, filled and accepted without its modal loop."""
    def fill(dlg):
        for name, value in values.items():
            box = getattr(dlg, name)
            if name == "cbo_place":
                box.setCurrentIndex(box.findData(value))
            elif name.startswith("sp_"):
                box.setValue(value)
            else:
                box.setChecked(value)
        return QDialog.Accepted if accept else QDialog.Rejected
    real, QDialog.exec = QDialog.exec, fill
    try:
        w._legend_options()
    finally:
        QDialog.exec = real
    QApplication.processEvents()


def _corner_of(w):
    """By its middle, the quarter of the view the legend is in."""
    room, at = w.canvas.viewport().geometry(), w.legend.geometry()
    assert room.contains(at), (room, at)
    return "%s_%s" % (
        "top" if at.center().y() < room.center().y() else "bottom",
        "left" if at.center().x() < room.center().x() else "right")


class TestTheLegendInACorner:
    def test_each_corner_and_back_to_the_panel(self):
        from ogr_gui.widgets.legend import CORNERS, PANEL
        with _Shown() as w:
            assert w.legend_dock.isVisible() and w.legend.corner() is None
            for corner in CORNERS:
                _options(w, cbo_place=corner)
                assert _corner_of(w) == corner
                assert w.legend.isVisible() and not w.legend_dock.isVisible()
                w.resize(1000, 640)
                QApplication.processEvents()
                assert _corner_of(w) == corner, "after a resize"
                w.resize(1200, 800)
                QApplication.processEvents()
            _options(w, cbo_place=PANEL)
            assert w.legend_dock.isVisible() and w.legend.isVisible()
            assert w.legend_dock.widget() is w.legend
            assert w.legend.corner() is None

    def test_show_legend_governs_it_wherever_it_is(self):
        with _Shown() as w:
            for place in ("panel", "top_right"):
                _options(w, cbo_place=place)
                w._act_legend.setChecked(False)
                assert not w.legend.isVisible()
                assert not w.legend_dock.isVisible()
                w._act_legend.setChecked(True)
                assert w.legend.isVisible()

    def test_the_background_covers_and_the_mouse_goes_through(self):
        with _Shown() as w:
            _options(w, cbo_place="top_right", chk_background=False)
            box = w.legend.geometry()
            at = QRect(box.right() - 4, box.top() + 4, 1, 1)
            bare = w.canvas.grab(at).toImage().pixelColor(0, 0)
            w.canvas.viewport().update()
            paper = w.legend.palette().window().color()
            _options(w, cbo_place="top_right", chk_background=True)
            covered = w.canvas.grab(at).toImage().pixelColor(0, 0)
            assert covered == paper and bare != paper, (bare.name(),
                                                        covered.name())
            assert w.legend.testAttribute(Qt.WA_TransparentForMouseEvents)
            _options(w, cbo_place="panel")
            assert not w.legend.testAttribute(
                Qt.WA_TransparentForMouseEvents)

    def test_the_background_is_only_for_a_corner(self):
        from ogr_gui.contours import ContourSettings
        from ogr_gui.dialogs.legend_options_dialog import LegendOptionsDialog
        QApplication.instance() or QApplication([])
        dlg = LegendOptionsDialog(ContourSettings(), "panel", False)
        assert not dlg.chk_background.isEnabled()
        dlg.cbo_place.setCurrentIndex(dlg.cbo_place.findData("top_left"))
        assert dlg.chk_background.isEnabled()
        dlg.deleteLater()

    def test_the_printed_sheet_has_it_in_the_same_corner(self):
        """Painted on an image as large as the room: the ink is where the
        legend is, and there is none when it stands in its panel."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QImage, QPainter
        from ogr_gui.printing import paint_legend

        class _Printer:
            def resolution(self):
                return 96

        def ink(w):
            image = QImage(900, 700, QImage.Format_RGB32)
            image.fill(Qt.GlobalColor.white)
            p = QPainter(image)
            paint_legend(p, _Printer(), w.legend, QRectF(0, 0, 900, 700))
            p.end()
            xs, ys = [], []
            for y in range(0, 700, 3):
                for x in range(0, 900, 3):
                    if image.pixelColor(x, y) != Qt.GlobalColor.white:
                        xs.append(x)
                        ys.append(y)
            return xs, ys
        with _Shown() as w:
            assert ink(w) == ([], [])
            _options(w, cbo_place="bottom_right", chk_background=True)
            xs, ys = ink(w)
            assert min(xs) > 450 and min(ys) > 350, (min(xs), min(ys))
            _options(w, cbo_place="top_left")
            xs, ys = ink(w)
            assert max(xs) < 450 and max(ys) < 350, (max(xs), max(ys))
            w._act_legend.setChecked(False)
            assert ink(w) == ([], [])


class TestTheNumbersOfTheLegend:
    def test_the_legend_keeps_its_bands_and_the_drawing_follows(self):
        with _Shown() as w:
            assert w.legend._bands
            _options(w, sp_intervals=7, sp_decimals=1)
            assert len(w.legend._bands) == 7 == w.contours.intervals
            # one colour for each band: the drawing has as many
            lo, hi = w.contours.vmin, w.contours.vmax
            assert len({w.contours.colour_for(lo + (hi - lo) * k / 500)
                        for k in range(501)}) == 7
            w._show_method("spencer")
            assert len(w.legend._bands) == 7
            assert w.legend._decimals == 1 == w.contours.decimals

    def test_cancel_changes_nothing(self):
        with _Shown() as w:
            was = w.contours
            _options(w, accept=False, sp_intervals=7, cbo_place="top_left")
            assert w.contours is was and w.legend.corner() is None

    def test_accepting_it_unchanged_does_not_fix_the_scale(self):
        """``_contours_edited`` keeps the user's scale across a method
        switch: placing the legend is not setting a scale."""
        with _Shown() as w:
            _options(w, cbo_place="top_left")
            assert not w._contours_edited


class TestTheGridWord:
    def test_it_says_what_is_drawn_and_a_click_changes_it(self):
        with _Shown() as w:
            for _ in range(2):
                on = w.canvas.display_options.show_grid
                assert w.indicators.state("GRID") is on
                w.indicators.set_state("GRID", not on)
                assert w.canvas.display_options.show_grid is not on


class TestResetView:
    def _state(self, w):
        """Every option of the view, read from what draws."""
        c = w.contours
        return {
            "mode": w._surface_mode, "drawn": w.canvas.last_surface_count,
            "filters": (w._fos_filter, w._error_filter),
            "contours": vars(c).copy(),
            "legend": (w.legend.corner(), w.legend.has_background(),
                       w.legend.isVisible()),
            "options": vars(w.canvas.display_options).copy(),
            "tips": w._data_tips_mode,
            "words": {n: w.indicators.state(n)
                      for n in ("GRID", "DATA TIPS")},
            "values": w._surface_values,
            "rows": set(w.slice_dock._hidden_rows),
            "geometry": w._geometry_hidden,
            "docks": [d.isVisible() for d in (
                w.legend_dock, w.summary_dock, w.results_dock,
                w.slice_dock)],
            "table": w._methods_table_at,
            "scale": round(w.canvas.transform().m11(), 6),
            "checks": {a.text(): a.isChecked() for a in w.findChildren(
                QAction, options=Qt.FindDirectChildrenOnly)
                if a.isCheckable()},
        }

    def test_it_is_in_the_view_menu(self):
        with _Interpret() as w:
            assert _entries(w.menuBar())["Reset View"] == "View"

    def test_after_changing_everything_it_is_as_it_opened(self):
        from ogr_gui.surface_values import SurfaceValues
        from ogr_gui.contours import ContourMode
        from ogr_ui.data_tip_mode import DataTipMode
        with _Shown() as w:
            w._show_method("spencer")
            w._show_slice(w.search_result.critical.slices[0],
                          w.search_result.critical)
            w._reset_view()
            opened = self._state(w)
            w._set_surface_mode("all")
            w._surface_mode_group.actions()[2].setChecked(True)
            w._fos_filter = (None, None, 5)
            w._error_filter = "no surface has this one"
            w.contours.mode = ContourMode.SMOOTH
            w.contours.vmax = 2.0
            w._contours_edited = True
            _options(w, cbo_place="bottom_left", chk_background=True,
                     sp_intervals=5, sp_decimals=2, chk_scientific=True)
            for act, on in w._opening_checks:
                if act.isEnabled():
                    act.setChecked(not on)
            w.indicators.set_state("GRID", not opened["options"]["show_grid"])
            w._set_data_tips_mode(DataTipMode.NONE)
            w._set_surface_values(SurfaceValues())
            w.slice_dock.set_hidden_rows({w.slice_dock.FIELDS[1][0]})
            drawn = w.canvas.last_surface_count
            # v0.1.639 (D563) -- which leaves one surface whatever the mode
            # and the filters, as many as the opening
            w.slice_dock.btn_geometry.setChecked(True)
            for dock in (w.summary_dock, w.results_dock, w.slice_dock):
                dock.hide()
            w.canvas.scale(3.0, 3.0)
            QApplication.processEvents()
            changed = dict(self._state(w), drawn=drawn)
            same = [k for k in opened if opened[k] == changed[k]]
            assert not same, same
            w._reset_view()
            QApplication.processEvents()
            w.canvas.zoom_all()
            after = self._state(w)
            for key in opened:
                assert after[key] == opened[key], (key, opened[key],
                                                   after[key])

    def test_the_users_work_and_the_method_stay(self):
        with _Shown() as w:
            w._show_method("spencer")
            w._add_factor_label()
            w._ensure_a_query()
            queries = list(w._query_points)
            assert queries
            w._reset_view()
            assert w._query_points == queries
            assert len(w._factor_labels) == 1
            assert w.active_algorithm() == "spencer"
            assert not w.project.is_dirty
