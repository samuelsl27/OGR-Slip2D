# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Groundwater > Define User Data is one more field (v0.1.650, D573).

INVARIANT. The expression of the user is drawn as the three fields of the
groundwater are, and its values are in the units those are shown in:

* identity: ``H`` is the total head, pixel by pixel; ``P - u/gamma_w`` is
  zero, in one colour and not its round-off in eight;
* what is kept is the expression: another groundwater run gives other values,
  and another expression another drawing, with the same scale too;
* the range of the contour options is the legend's, in any system of units;
* where it has no value it says at which node, and draws nothing new;
* it is of the window: the project does not carry it.

Until this version the values were computed and stored, and nothing read
them: 92 on the demo, and not one pixel moved.
"""
from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_interpret_water_contours_v1626 import (  # noqa: E402
    _accept, _bands, _case, _cells, _image, _seepage, _window)


@contextlib.contextmanager
def _typing(w):
    """``type_(text)`` opens the entry and accepts ``text``; it returns what
    the box asked, and ``said`` collects the messages of ``_info``."""
    from PySide6.QtWidgets import QInputDialog
    was, said = QInputDialog.getText, []
    w._info = said.append

    def type_(text, ok=True):
        asked = {}

        def get(_parent, title, label, *_a, **k):
            asked.update(title=title, label=label, text=k.get("text"))
            return text, ok
        QInputDialog.getText = staticmethod(get)
        w._act_gw_user_data.trigger()
        return asked
    try:
        yield type_, said
    finally:
        QInputDialog.getText = was
        del w._info


def _colours(w) -> set:
    return {b.brush().color().name() for b in _bands(w)}


class TestItIsDrawn:
    def test_h_is_the_total_head_pixel_by_pixel(self):
        with _window() as w, _typing(w) as (type_, said):
            factor = _image(w)
            _accept(w._contour_options, "total_head")
            head = _image(w)
            _accept(w._contour_options, "fos")
            assert _image(w) == factor != head
            type_("H")
            assert w.contours.field == "user" and not said
            assert _image(w) == head
            assert not _cells(w)

    def test_zero_is_one_colour(self):
        from ogr_gui.contours import user_field
        with _window() as w, _typing(w) as (type_, said):
            units = w.project.settings.groundwater
            gamma = getattr(units, "pore_fluid_unit_weight", 9.81)
            water = w.project.seepage_result
            type_("u - %r*P" % gamma)
            assert set(w.current_field_values()) == {0.0}
            # written the other way round it is zero with round-off
            assert len({p - u / gamma for u, p in zip(
                water.pore_pressure, water.pressure_head)}) > 2
            type_("P - u/%r" % gamma)
            assert set(w.current_field_values()) == {0.0}
            assert len(_colours(w)) == 1 and not said
            # and a small field is not noise, nor is one of two values
            for text, colours in (("u*1e-12", 6), ("H > 15", 2)):
                type_(text)
                assert len(_colours(w)) >= colours, text
            values = user_field(w.project, "u*1e-12")[1]
            assert max(values) - min(values) > 1e-11

    def test_every_option_moves_it(self):
        from ogr_gui.contours import ContourMode
        with _window() as w, _typing(w) as (type_, _said):
            type_("P - 2")
            for change in (dict(mode=ContourMode.LINES), dict(intervals=4),
                           dict(mode=ContourMode.FILLED, reverse=True)):
                before = _image(w)
                _accept(w._contour_options, **change)
                assert _image(w) != before, change


class TestTheExpressionIsWhatIsKept:
    def test_another_expression_on_the_same_scale(self):
        with _window() as w, _typing(w) as (type_, _said):
            drawn = []
            for text in ("H", "P"):
                type_(text)
                _accept(w._contour_options, auto_range=False, vmin=0.0,
                        vmax=20.0, decimals=2)
                drawn.append((_image(w), w.contours.to_dict()))
            assert drawn[0][1] == drawn[1][1]
            assert drawn[0][0] != drawn[1][0]

    def test_another_run_of_the_groundwater(self):
        with _window() as w, _typing(w) as (type_, _said):
            p = w.project
            type_("H")
            top = w.contours.vmax
            p.seepage_result = _seepage(p, 15.0)
            w.canvas.refresh_scene()
            assert w.contours.field == "user"
            assert w.current_field_values() == list(
                p.seepage_result.total_head)
            assert w.contours.vmax < top - 1.0 and _bands(w)
            p.seepage_result = None
            w.canvas.refresh_scene()
            w._refresh_canvas_with_highlights()
            assert w.contours.field == "fos" and _cells(w)
            w._gate_groundwater()
            act = w._act_gw_user_data
            assert not act.isEnabled() and act.statusTip() == \
                "Requires a computed groundwater analysis."

    def test_it_is_offered_while_the_window_lives(self):
        with _window() as w, _typing(w) as (type_, _said):
            assert type_("H - 25")["text"] == ""
            seen = _accept(w._contour_options, "fos")
            assert seen["fields"][-1] == "user" == seen["start"]
            assert w.contours.field == "fos"
            _accept(w._contour_options, "user")
            assert w.current_field_values() == [
                h - 25 for h in w.project.seepage_result.total_head]
            # asked again, it starts from what was typed; cancelled, it stays
            assert type_("P", ok=False)["text"] == "H - 25"
            assert w._user_expression == "H - 25"
            assert "H - 25" in w.report_caption()
            assert w.legend._title.replace("\u200b", "") == "H - 25"
            assert "H - 25" not in json.dumps(w.project.to_dict())
        with _window() as w:        # another window has none
            seen = _accept(w._contour_options)
            assert "user" not in seen["fields"]


class TestTheUnits:
    def test_the_options_and_the_legend_in_feet_and_psf(self):
        from ogr_core.units.quantities import Quantity
        from ogr_gui.dialogs.contour_options_dialog import (
            ContourOptionsDialog)
        p, _res = _case()
        units = p.settings.units
        was = units.system_id
        units.system_id = "imperial_psf"
        try:
            with _window() as w, _typing(w) as (type_, _said):
                asked = type_("H - 25")["label"]
                assert "total head (ft)" in asked, asked
                assert "pore pressure (psf)" in asked, asked
                feet = units.get_system().to_user(
                    min(p.seepage_result.total_head), Quantity.LENGTH)
                assert abs(w.contours.vmin - (feet - 25)) < 1e-9
                assert w.legend._vmin == w.contours.vmin
                d = ContourOptionsDialog(
                    w.contours, ["user"], w.current_field_values(), w,
                    names={"user": "H - 25"})
                try:
                    assert d.cbo_field.currentText() == "H - 25"
                    assert abs(d.sp_min.value() - w.legend._vmin) < 1e-4
                    assert abs(d.sp_max.value() - w.legend._vmax) < 1e-4
                finally:
                    d.deleteLater()
        finally:
            units.system_id = was

    def test_the_legend_of_a_small_field_has_figures(self):
        with _window() as w, _typing(w) as (type_, _said):
            type_("P/1000")
            c = w.contours
            labels = [c.band_label(i) for i in range(c.intervals + 1)]
            assert len(set(labels)) == len(labels), labels


class TestWhereItHasNoValue:
    def test_it_says_so_and_nothing_changes(self):
        from ogr_gui.i18n import set_language
        with _window() as w, _typing(w) as (type_, said):
            type_("H")
            before = _image(w)
            head = w.project.seepage_result.total_head
            k = len(head) // 2
            node = "node %d (" % min(
                i for i, h in enumerate(head) if h == head[k])
            for text, words in (
                    ("H -", ()), ("Q + 1", ("Q",)), ("max(H, P)", ("max",)),
                    ("1/(H - %r)" % head[k], (node,)),
                    ("H*1e400", ("no finite value", "node 0 (")),
                    ("(-1.0)**0.5*H", ("node 0 (",))):
                type_(text)
                assert len(said) == 1, text
                message = said.pop()
                assert message.startswith(
                    "The expression could not be evaluated: "), message
                assert all(x in message for x in words), message
                assert w._user_expression == "H"
                assert _image(w) == before, text
            set_language("es")          # the window fixture puts it back
            type_("H*1e400")
            assert "no tiene un valor finito, en el nodo 0 (" in said.pop()
