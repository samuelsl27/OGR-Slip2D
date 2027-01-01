# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The contour modes of the results of a search (v0.1.649, D572).

INVARIANT (rule 7). With the factor of safety, the Ky or the Newmark
displacement on screen, every contour mode that can be chosen gives a drawing
of its own, and the ones that cannot say why:

* *Filled* and *Smooth gradient* paint the map of the slip centres, and differ;
* *Off* paints none of it: no cell, whatever the palette;
* *Lines*, *Filled (with lines)* and *Supplemental Contours* are disabled: a
  centre is one cell of one colour and has no iso-lines. With a field of the
  groundwater they are offered, and each one draws.

Until this version *Lines* and *Filled (with lines)* drew what *Filled* does,
and *Off* painted the centres in fixed bands, those of the main window, under
a legend with another scale.

The owner's choice (2026-12-31) was to take them away rather than to
interpolate between the centres, which would invent factors where no surface
was analysed.
"""
from __future__ import annotations

import contextlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ogr_gui.contours import ContourMode  # noqa: E402

RUNS = ("fos", "ky", "newmark")
WITH_LINES = (ContourMode.LINES, ContourMode.FILLED_LINES)


@contextlib.contextmanager
def _seismic(mode):
    """Interpret on a small run that reports ``mode``, with English on."""
    from ogr_gui.i18n import current_language, set_language
    from ogr_gui.interpret_window import InterpretWindow
    from test_interpret_seismic_centres_v1500 import _run
    QApplication.instance() or QApplication([])
    was = current_language()
    set_language("en")
    p, run = _run(mode)
    w = InterpretWindow(p, run.results, None)
    w.resize(1200, 760)
    w.show()
    QApplication.processEvents()
    w.canvas.zoom_all()
    w._draw_contours()
    try:
        yield w
    finally:
        w.close()
        w.deleteLater()
        QApplication.processEvents()
        set_language(was)


def _offered(dialog) -> dict:
    """``{mode: (enabled, tool tip)}`` of the dialog's list."""
    cb = dialog.cbo_mode
    return {cb.itemData(i): (cb.model().item(i).isEnabled(),
                             cb.itemData(i, Qt.ToolTipRole))
            for i in range(cb.count())}


class TestTheResultsOfASearch:
    def test_each_mode_offered_has_its_own_drawing(self):
        from test_interpret_water_contours_v1626 import (_accept, _cells,
                                                         _image)
        for run in RUNS:
            with _seismic(run) as w:
                images = {}
                for mode in (ContourMode.FILLED, ContourMode.SMOOTH,
                             ContourMode.OFF):
                    _accept(w._contour_options, mode=mode)
                    images[mode] = _image(w)
                    assert bool(_cells(w)) == (mode != ContourMode.OFF), run
                a, b, c = images.values()
                assert a != b and b != c and a != c, run

    def test_off_has_no_colour_left_to_change(self):
        from test_interpret_water_contours_v1626 import _accept, _cells
        with _seismic("fos") as w:
            _accept(w._contour_options, mode=ContourMode.OFF)
            _accept(w._contour_options, mode=ContourMode.OFF,
                    palette="Viridis", reverse=True)
            assert not _cells(w)
            # and back
            _accept(w._contour_options, mode=ContourMode.FILLED)
            assert _cells(w)

    def test_the_modes_with_lines_say_why_they_are_not_offered(self):
        from ogr_gui.dialogs.contour_options_dialog import (
            ContourOptionsDialog)
        from ogr_gui.disabled_reasons import no_iso_lines_reason
        for run in RUNS:
            with _seismic(run) as w:
                why = no_iso_lines_reason()
                d = ContourOptionsDialog(w.contours, ["fos"], [], w,
                                         quantity=run)
                try:
                    for mode, (on, tip) in _offered(d).items():
                        assert (on, tip) == (
                            (False, why) if mode in WITH_LINES
                            else (True, None)), (run, mode)
                finally:
                    d.deleteLater()
                act = w._act_supp_contours
                assert (act.isEnabled(), act.isChecked(),
                        act.statusTip()) == (False, False, why), run

    def test_a_scale_that_came_with_lines_opens_filled(self):
        from ogr_gui.contours import ContourSettings
        from ogr_gui.dialogs.contour_options_dialog import (
            ContourOptionsDialog)
        QApplication.instance() or QApplication([])
        d = ContourOptionsDialog(ContourSettings(mode=ContourMode.LINES))
        try:
            assert d.cbo_mode.currentData() == ContourMode.FILLED
        finally:
            d.deleteLater()


class TestAFieldOfTheGroundwater:
    def test_the_five_modes_are_offered_and_follow_the_field(self):
        from ogr_gui.dialogs.contour_options_dialog import (
            ContourOptionsDialog)
        from test_interpret_water_contours_v1626 import _window
        with _window() as w:
            d = ContourOptionsDialog(w.contours, ["fos", "total_head"], [], w)
            try:
                field = d.cbo_field
                field.setCurrentIndex(field.findData("total_head"))
                assert set(_offered(d).values()) == {(True, None)}
                d.cbo_mode.setCurrentIndex(
                    d.cbo_mode.findData(ContourMode.LINES))
                field.setCurrentIndex(field.findData("fos"))
                assert d.cbo_mode.currentData() == ContourMode.FILLED
                assert not _offered(d)[ContourMode.LINES][0]
            finally:
                d.deleteLater()

    def test_the_menu_entry_is_the_mode_of_the_dialog(self):
        from test_interpret_water_contours_v1626 import _accept, _window
        with _window() as w:
            act = w._act_supp_contours
            _accept(w._contour_options, "total_head")
            assert act.isEnabled() and not act.isChecked()
            assert act.statusTip() == ""
            _accept(w._contour_options, mode=ContourMode.FILLED_LINES)
            assert act.isChecked()
            # ticking it itself does not put the mode back
            assert w.contours.mode == ContourMode.FILLED_LINES
            _accept(w._contour_options, mode=ContourMode.LINES)
            assert not act.isChecked()
            assert w.contours.mode == ContourMode.LINES
            _accept(w._contour_options, mode=ContourMode.FILLED_LINES)
            _accept(w._contour_options, "fos")
            assert not act.isEnabled() and not act.isChecked()
            assert w.contours.mode == ContourMode.FILLED
