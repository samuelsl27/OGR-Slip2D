# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.657 (spec 014, step 4) -- the contours are ``ogr_ui``'s, and this program
tells them its fields.

The dialog, the palettes and the settings came back from ``ogr_ui`` with more
than they left with: intervals given by their size, and a table of the user's
own colours. Invariants protected:

* **The new options move the drawing** (rule 7): on the map of the slip
  centres and on a field of the water, and the legend with it.
* **Two windows, one number.** With the intervals given by their size, their
  number is a result: *Legend Options* shows it and does not offer to change
  it, because what was written there was worked out again and lost.
* **What the user typed is not translated.** The label of a field goes
  through ``tr()``; the expression of *Define User Data* must not, though it
  were a key of the dictionary.
* **Nothing in English in Spanish**: the names, the help and the reasons this
  program hands over, which no ``tr("...")`` of its source wraps.
* **A number nobody touched is not rounded**: accepting the dialog without a
  change leaves the range to the last bit (it kept four decimals).
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

import ogr_ui.i18n  # noqa: E402
from ogr_gui import contour_fields  # noqa: E402
from ogr_ui.contours import (  # noqa: E402
    CUSTOM_PALETTE, TABLE_BANDS, TABLE_INTERPOLATED)
from test_interpret_water_contours_v1626 import (  # noqa: E402
    _accept, _bands, _cells, _image, _window)

BY_SIZE = dict(interval_size=0.5, vmin=0.9, vmax=3.0, auto_range=False)
TABLE = dict(palette=CUSTOM_PALETTE, table_mode=TABLE_BANDS,
             table_colours=("#102030", "#a0b0c0", "#ffee00"))


def _colours(items) -> set:
    return {i.brush().color().name() for i in items}


class TestTheNewOptionsMoveTheDrawing:
    def test_on_the_map_of_the_centres(self):
        with _window() as w:
            for change in (BY_SIZE, TABLE,
                           dict(TABLE, table_mode=TABLE_INTERPOLATED)):
                before, legend = _image(w), w.legend.grab().toImage()
                _accept(w._contour_options, **change)
                assert _image(w) != before, change
                assert w.legend.grab().toImage() != legend, change
                assert _cells(w)

    def test_bands_of_a_size_are_all_of_that_size(self):
        """0.9 to 3.0 by 0.5 is five bands, and the scale ends at 3.4."""
        with _window() as w:
            _accept(w._contour_options, **BY_SIZE)
            s = w.contours
            assert s.intervals == 5 and abs(s.vmax - 3.4) < 1e-12
            assert w.legend.value_range() == (s.vmin, s.vmax)

    def test_on_a_field_of_the_water(self):
        with _window() as w:
            _accept(w._contour_options, "total_head")
            span = w.contours.span
            _accept(w._contour_options, interval_size=span / 3.5)
            assert w.contours.intervals == 4
            few = len(_bands(w))
            assert few <= 6
            _accept(w._contour_options, **TABLE)
            assert _colours(_bands(w)) == set(TABLE["table_colours"])

    def test_as_many_bands_as_it_gives_are_drawn(self):
        """A size too small is taken up to 256 bands, and not further."""
        with _window() as w:
            _accept(w._contour_options, "total_head")
            _accept(w._contour_options, interval_size=1e-7)
            assert w.contours.intervals <= 256
            assert len(_bands(w)) > 100


class TestTheLegendOptions:
    def _dialog(self, w):
        from ogr_gui.dialogs.legend_options_dialog import LegendOptionsDialog
        return LegendOptionsDialog(w.contours, "panel", False)

    def test_by_size_the_number_is_shown_and_not_offered(self):
        with _window() as w:
            _accept(w._contour_options, **dict(BY_SIZE, interval_size=0.03))
            n = w.contours.intervals
            assert n == 70                  # more than the box of 40
            d = self._dialog(w)
            try:
                assert d.sp_intervals.value() == n
                assert not d.sp_intervals.isEnabled()
                assert "size" in d.sp_intervals.toolTip()
                assert "intervals" not in d.numbers()
            finally:
                d.deleteLater()

    def test_by_number_it_is_what_it_was(self):
        with _window() as w:
            d = self._dialog(w)
            try:
                assert d.sp_intervals.isEnabled()
                d.sp_intervals.setValue(7)
                assert d.numbers()["intervals"] == 7
            finally:
                d.deleteLater()


class TestTheLegend:
    def test_it_says_what_it_is_before_it_has_a_scale(self):
        """v0.1.658: the shared legend has no title of its own, and a search
        that left no valid surface never configures it."""
        from ogr_gui.i18n import current_language, set_language
        from ogr_gui.interpret_window import InterpretWindow
        from test_interpret_water_contours_v1626 import _case
        QApplication.instance() or QApplication([])
        was = current_language()
        p, res = _case()
        nothing = {}
        for mid, r in res.items():
            nothing[mid] = copy.copy(r)
            nothing[mid].evaluations = []
        set_language("en")
        w = InterpretWindow(p, nothing, None)
        try:
            assert w.current_field_values() == []
            assert w.legend._title == "Factor of safety"
        finally:
            w.close()
            w.deleteLater()
            set_language(was)


class TestWhatThisProgramTellsIt:
    def test_what_the_user_typed_is_not_translated(self):
        QApplication.instance() or QApplication([])
        was = ogr_ui.i18n.current_language()
        es = ogr_ui.i18n._DICTS["es"]
        assert "H - P" not in es
        es["H - P"] = "traducido"
        try:
            ogr_ui.i18n.set_language("es")
            d = contour_fields.options_dialog(
                contour_fields.start_of("user"), ["fos", "user"],
                expression="H - P")
            shown = [d.cbo_field.itemText(i) for i in range(2)]
            d.deleteLater()
        finally:
            del es["H - P"]
            ogr_ui.i18n.set_language(was)
        assert shown == ["Factor de seguridad", "H - P"]

    def test_every_text_has_its_spanish(self):
        QApplication.instance() or QApplication([])
        es = ogr_ui.i18n._DICTS["es"]
        d = contour_fields.options_dialog(
            contour_fields.start_of_results("ky"),
            list(contour_fields.SCALAR_FIELDS), quantity="ky")
        texts = set()
        for field in d._fields.values():
            texts |= {field.label, *field.modes_not_drawn.values()}
        for preset in d._presets:
            texts |= {preset.label, preset.tooltip, *preset.not_for.values()}
        d.deleteLater()
        assert len(texts) == 8, texts       # four names, and 0 to 6 with its
        assert [t for t in texts if not es.get(t)] == []    # help and reasons

    def test_0_to_6_follows_the_field(self):
        """On a Ky run it is not the range of what the centres show."""
        QApplication.instance() or QApplication([])
        d = contour_fields.options_dialog(
            contour_fields.start_of_results("ky"), ["fos", "total_head"],
            quantity="ky")
        try:
            button, = d.preset_buttons
            assert not button.isEnabled()
            d.cbo_field.setCurrentIndex(1)
            assert button.isEnabled()
            d.cbo_field.setCurrentIndex(0)
            assert not button.isEnabled()
        finally:
            d.deleteLater()

    def test_a_range_nobody_touched_comes_back_whole(self):
        with _window() as w:
            w.contours.vmin, w.contours.vmax = 1.0 / 3.0, 2.0 / 3.0
            _accept(w._contour_options)
            assert (w.contours.vmin, w.contours.vmax) == (1.0 / 3.0, 2.0 / 3.0)
