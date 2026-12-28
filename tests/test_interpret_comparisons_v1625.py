# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Comparing and exporting from Interpret (spec 012, RF-7 to RF-9 and RF-11).

INVARIANT.

* Every number a chart or an export shows is the one the run has for that
  method or that surface, and a method without one says so.
* What cannot be drawn is disabled, with the reason.
* Each choice of the export changes the rows or the columns of the text.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

_METHODS = ("bishop_simplified", "spencer")
_RESULTS: dict = {}


class _Interpret:
    def __init__(self, methods=_METHODS, lang="en"):
        self.methods, self.lang = methods, lang

    def __enter__(self):
        from ogr_core.project.demo import build_demo_project
        from ogr_gui.i18n import current_language, set_language
        from ogr_gui.interpret_window import InterpretWindow
        from ogr_slip2d.analysis_runner import run_analysis
        QApplication.instance() or QApplication([])
        self.was = current_language()
        set_language(self.lang)
        p = build_demo_project()
        p.settings.search.grid_nx = p.settings.search.grid_ny = 3
        p.settings.search.radius_increment = 3
        if not _RESULTS:
            _RESULTS.update(run_analysis(p, list(_METHODS)).results)
        self.window = InterpretWindow(
            p, {mid: _RESULTS.get(mid) for mid in self.methods})
        return self.window

    def __exit__(self, *exc):
        from ogr_gui.i18n import set_language
        self.window.close()
        self.window.deleteLater()
        QApplication.processEvents()
        set_language(self.was)
        return False


def _axes(dlg):
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    return dlg.findChildren(FigureCanvasQTAgg)[0].figure.axes[0]


def _entries(menubar):
    out = {}
    for act in menubar.actions():
        for sub in act.menu().actions():
            out[sub.text()] = act.text()
    return out


class TestAgainstLambda:
    def test_the_mark_is_the_answer_of_the_critical_surface(self):
        with _Interpret() as w:
            assert _entries(w.menuBar())["Factor against Lambda..."] == "Query"
            w._show_method("spencer")
            assert w._act_lambda.isEnabled()
            lines = _axes(w._lambda_chart()).get_lines()
            crit = w.search_result.critical
            mark = lines[-1]
            assert list(mark.get_xdata()) == [crit.details["lambda"]]
            assert abs(mark.get_ydata()[0] - crit.fos) < 1e-6
            assert [ln.get_label() for ln in lines[:2]] == [
                "Moment equilibrium", "Force equilibrium"]

    def test_a_method_without_lambda_has_it_disabled_and_says_so(self):
        with _Interpret() as w:
            w._show_method("bishop_simplified")
            assert not w._act_lambda.isEnabled()
            assert "Spencer" in w._act_lambda.statusTip()

    def test_a_model_edited_since_gets_no_curve(self):
        with _Interpret() as w:
            w._show_method("spencer")
            w.project.materials[0].unit_weight += 1.0
            w.refresh_stale()
            assert w._lambda_chart() is None
            assert w.statusBar().currentMessage()


class TestByMethod:
    def test_a_dot_for_each_method_at_its_own_factor(self):
        with _Interpret() as w:
            assert _entries(w.menuBar())["Factor by Method..."] == "Data"
            ax = _axes(w._chart_by_method())
            assert list(ax.get_lines()[0].get_xdata()) == [
                _RESULTS[m].critical.fos for m in _METHODS]
            from ogr_gui.labels import method_name
            assert [t.get_text() for t in ax.get_yticklabels()] == [
                method_name(m) for m in _METHODS]

    def test_a_method_without_a_surface_keeps_its_line_and_says_so(self):
        with _Interpret(("bishop_simplified", "spencer", "janbu_simplified")
                        ) as w:
            w.results_by_method["janbu_simplified"] = None
            ax = _axes(w._chart_by_method())
            assert len(ax.get_lines()[0].get_xdata()) == 2
            assert len(ax.get_yticklabels()) == 3
            assert "no valid surface" in [t.get_text() for t in ax.texts]

    def test_one_method_has_nothing_to_compare(self):
        with _Interpret(("spencer",)) as w:
            assert not w._act_by_method.isEnabled()
            assert "Only one method" in w._act_by_method.statusTip()

    def test_the_method_selector_has_each_factor(self):
        """RF-11, which was there: checked, not built."""
        from PySide6.QtWidgets import QComboBox
        with _Interpret() as w:
            texts = [c.itemText(i) for c in w.findChildren(QComboBox)
                     for i in range(c.count())]
            for m in _METHODS:
                value = "%.3f" % _RESULTS[m].critical.fos
                assert any(value in t for t in texts), (value, texts)


class TestExportRawData:
    def _dialog(self, w):
        """The dialog as the entry opens it, without its modal loop."""
        kept = []
        real, QDialog.exec = QDialog.exec, lambda dlg: kept.append(dlg)
        try:
            w._export_raw_data()
        finally:
            QDialog.exec = real
        return kept[0]

    def _rows(self, dlg):
        return [ln.split("\t") for ln in dlg.text().split("\n")[1:]]

    def test_all_minimum_per_centre_and_visible(self):
        from ogr_slip2d.interpretation import raw_data_rows
        with _Interpret() as w:
            dlg = self._dialog(w)
            everything = self._rows(dlg)
            assert everything == raw_data_rows(w.search_result)

            dlg.cbo_which.setCurrentIndex(dlg.cbo_which.findData("per_centre"))
            least = self._rows(dlg)
            centres = {}
            for r in everything:
                if float(r[5]) > 0:
                    key = (r[0], r[1])
                    centres[key] = min(float(r[5]), centres.get(key, 1e9))
            assert {(r[0], r[1]): float(r[5]) for r in least} == centres
            assert len(least) == len(centres) < len(everything)

            dlg.cbo_which.setCurrentIndex(dlg.cbo_which.findData("visible"))
            assert len(self._rows(dlg)) == w.canvas.last_surface_count == 1
            crit = w.search_result.critical
            assert float(self._rows(dlg)[0][5]) == round(crit.fos, 6) \
                or abs(float(self._rows(dlg)[0][5]) - crit.fos) < 1e-3

    def test_visible_follows_the_view(self):
        with _Interpret() as w:
            seen = {}
            for mode in ("global_min", "minimum", "all"):
                w._set_surface_mode(mode)
                seen[mode] = len(w._raw_data_rows("visible"))
                assert seen[mode] == w.canvas.last_surface_count
            assert seen["global_min"] < seen["minimum"] < seen["all"]

    def test_a_column_left_out_is_out_of_the_heading_and_the_rows(self):
        with _Interpret() as w:
            dlg = self._dialog(w)
            dlg.checks["centre_y"].setChecked(False)
            lines = dlg.text(",").split("\n")
            assert "centre_y" not in lines[0].split(",")
            whole = w._raw_data_rows()
            assert lines[1].split(",") == [
                c for k, c in enumerate(whole[0]) if k != 1]
            for box in dlg.checks.values():
                box.setChecked(False)
            assert not dlg.btn_copy.isEnabled()
            assert not dlg.btn_save.isEnabled()

    def test_what_is_copied_is_what_was_chosen(self):
        with _Interpret(lang="es") as w:
            dlg = self._dialog(w)
            dlg.cbo_which.setCurrentIndex(dlg.cbo_which.findData("visible"))
            # the clipboard is the machine's: another run writes on it
            class _Board:
                text = None

                def setText(self, text):       # noqa: N802
                    _Board.text = text
            real, QApplication.clipboard = (QApplication.clipboard,
                                            staticmethod(lambda: _Board()))
            try:
                w._copy_raw_data(dlg)
            finally:
                QApplication.clipboard = real
            assert _Board.text == dlg.text()
            assert len(_Board.text.split("\n")) == 2

    def test_the_file_has_the_separator_of_its_kind(self):
        import tempfile
        import ogr_gui.interpret_window as I
        with _Interpret() as w, tempfile.TemporaryDirectory() as d:
            real = I.get_save_file_name
            try:
                for name, sep in (("a.csv", ","), ("a.txt", "\t")):
                    dlg = self._dialog(w)
                    path = str(Path(d) / name)
                    I.get_save_file_name = lambda *a, **k: (path, "")
                    w._save_raw_data(dlg)
                    assert Path(path).read_text(
                        encoding="utf-8") == dlg.text(sep) + "\n"
            finally:
                I.get_save_file_name = real
