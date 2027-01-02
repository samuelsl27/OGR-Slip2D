# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
A view of Interpret in the PDF report (spec 012, RF-6).

INVARIANT.

* What *Add to Report* keeps is the figure as it is drawn then, in the area
  chosen, with the legend when it stands over the view; it reaches the PDF
  whole, in a section of its own, with the caption the reader sees last.
* The caption says whose numbers they are: the method, its critical result
  and the field drawn; and that the model has changed, when it has.
* A view of an earlier computation is offered unticked, and says so: its
  numbers are not the report's.
* The views are of the model open in the main window: they go with it, they
  are not saved in it, and another model does not take them.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402


def _windows(lang="en"):
    from test_interpret_annotations_v1624 import _Windows
    return _Windows(lang)


def _add(i, **options) -> str:
    """The button of the preview, pressed; what the preview says."""
    i._print_preview()
    d = i._print_dialog
    if "area" in options:
        d.cbo_area.setCurrentIndex(d.cbo_area.findData(options["area"]))
    if "figure" in options:
        d.txt_figure.setText(options["figure"])
    d.btn_report.click()
    said = d.lbl_added.text()
    d.refresh()
    QApplication.processEvents()
    assert d.lbl_added.text() == said and d.lbl_added.isVisibleTo(d)
    return said


def _image(view) -> QImage:
    return QImage.fromData(view.png)


def _report(main, answer=None):
    """*Generate Report* with its dialog answered by ``answer(dialog)``:
    what the core was asked to print, and the PDF's text."""
    import shutil
    import tempfile

    import ogr_core.report as R
    import ogr_ui.file_folders as ff
    import ogr_gui.main_window as mw
    from ogr_gui.dialogs.report_dialog import ReportDialog
    from _last_folder import last_folder_kept
    from test_report_figures_v1339 import _pdf_text
    tmp, asked = Path(tempfile.mkdtemp(prefix="ogr_rf6_")), []

    def run(dlg):
        dlg.chk_figures.setChecked(False)
        if answer is not None:
            answer(dlg)
        dlg.accept()
        return int(QDialog.DialogCode.Accepted)

    class _Files:
        @staticmethod
        def getSaveFileName(*_a, **_k):
            return str(tmp / "r.pdf"), ""

    class _Box:
        @staticmethod
        def information(*_a, **_k):
            pass

        @staticmethod
        def critical(*a, **_k):
            raise AssertionError(a[2])

        warning = critical
    real = R.generate_report

    def spy(*a, **k):
        asked.append(k.get("extra_figures"))
        return real(*a, **k)
    saved = ReportDialog.exec, ff.QFileDialog, mw.QMessageBox
    ReportDialog.exec, ff.QFileDialog, mw.QMessageBox = run, _Files, _Box
    R.generate_report = spy
    try:
        with last_folder_kept():
            main.act_generate_report()
        return asked[-1], _pdf_text(tmp / "r.pdf")
    finally:
        ReportDialog.exec, ff.QFileDialog, mw.QMessageBox = saved
        R.generate_report = real
        shutil.rmtree(tmp, ignore_errors=True)


class TestFromTheViewToTheReport:
    def test_the_views_kept_are_printed_with_their_captions(self):
        with _windows() as t:
            i, main = t.interpret, t.main
            assert "Added to the report" in _add(i, figure="7")
            _add(i, figure="", area="view")
            first, second = main.report_views
            assert first.caption.startswith("Figure 7. Bishop")
            assert i.critical_label_text() in first.caption

            def answer(dlg):
                assert [x.checkState() for x in dlg._items()] == \
                    [Qt.Checked] * 2
                assert dlg.lst_views.isVisibleTo(dlg)
                dlg.lst_views.item(1).setText("The toe, R&D <1>")
            extra, text = _report(main, answer)
            assert extra == [(first.caption, first.png),
                             ("The toe, R&D <1>", second.png)]
            assert "Interpretation Views" in text
            assert "Figure 7. Bishop" in text and "The toe, R&D <1>" in text
            # unticked, it is kept and not printed; removed, it is gone
            extra, text = _report(
                main, lambda d: [x.setCheckState(Qt.Unchecked)
                                 for x in d._items()])
            assert not extra and "Interpretation Views" not in text
            assert main.report_views == [first, second]

            def remove(dlg):
                assert not dlg.btn_remove.isEnabled()
                dlg.lst_views.item(0).setSelected(True)
                assert dlg.btn_remove.isEnabled()
                dlg.btn_remove.click()
            extra, _text = _report(main, remove)
            assert [c for c, _png in extra] == ["The toe, R&D <1>"]
            assert main.report_views == [second]

    def test_cancelling_changes_nothing(self):
        from ogr_gui.dialogs.report_dialog import ReportDialog
        with _windows() as t:
            _add(t.interpret)
            view = t.main.report_views[0]
            was = view.caption
            d = ReportDialog(t.project, t.main.last_search_results, t.main,
                             views=t.main.report_views)
            d.lst_views.item(0).setText("other")
            d.reject()
            assert view.caption == was
            d.deleteLater()

    def test_in_spanish(self):
        with _windows("es") as t:
            assert _add(t.interpret, figure="3").startswith("Añadida")
            _extra, text = _report(t.main)
            assert "Vistas de la interpretación" in text
            assert "Figura 3. " in text


class TestThePicture:
    def test_it_is_what_is_drawn_in_the_area_chosen(self):
        with _windows() as t:
            i, views = t.interpret, t.main.report_views
            _add(i, area="whole")
            _add(i, area="view")
            i.canvas.scale(3.0, 3.0)
            _add(i, area="whole")
            _add(i, area="view")
            whole, view, whole_2, zoomed = map(_image, views)
            assert whole == whole_2         # everything, at any zoom
            assert view != zoomed
            assert {whole.width(), view.width(), zoomed.width()} == {2000}
            shown = i.canvas.viewport().rect()
            assert abs(zoomed.height() / 2000.0
                       - shown.height() / shown.width()) < 1e-3

    def test_the_legend_when_it_stands_over_the_view(self):
        from ogr_gui.printing import view_image
        with _windows() as t:
            i = t.interpret
            panel = view_image(i.canvas, i.legend)
            assert panel == view_image(i.canvas, None)
            i._legend_place = "top_left"
            i._place_legend()
            over = view_image(i.canvas, i.legend)
            assert over != view_image(i.canvas, None)
            # whole, however low the drawing is
            ratio = 300 / 96.0
            assert over.height() >= int(i.legend.height() * ratio)

    def test_nothing_drawn_is_said(self):
        import ogr_gui.printing as P
        with _windows() as t:
            real, P.view_image = P.view_image, lambda *a: None
            try:
                assert "nothing to print" in _add(t.interpret)
            finally:
                P.view_image = real
            assert t.main.report_views == []


class TestWhoseNumbers:
    def test_the_caption_says_a_changed_model(self):
        with _windows() as t:
            i = t.interpret
            assert "earlier version" not in i.report_caption()
            t.project.materials[0].unit_weight += 1.0
            assert not i.results_are_current()
            assert "earlier version of the model" in i.report_caption()

    def test_one_of_an_earlier_computation_starts_unticked(self):
        import copy
        with _windows() as t:
            _add(t.interpret)
            t.main._on_compute_done(
                {k: copy.copy(r)
                 for k, r in t.main.last_search_results.items()})

            def answer(dlg):
                assert dlg.lst_views.item(0).checkState() == Qt.Unchecked
                assert "earlier computation" in dlg.lbl_views.text()
            extra, _text = _report(t.main, answer)
            assert not extra and len(t.main.report_views) == 1

    def test_they_are_of_the_model_open(self):
        import json

        from ogr_core.project import Project
        with _windows() as t:
            _add(t.interpret)
            assert t.main.report_views[0].caption not in json.dumps(
                t.project.to_dict(), ensure_ascii=False)
            t.project.is_dirty = False
            t.main._attach_project(Project("Another"))
            assert t.main.report_views == []
            assert "no longer has this model" in _add(t.interpret)
            assert t.main.report_views == []


class TestTheDialogWithoutViews:
    def test_it_says_how_to_have_one(self):
        from ogr_gui.dialogs.report_dialog import ReportDialog
        with _windows() as t:
            d = ReportDialog(t.project, t.main.last_search_results, t.main)
            assert "Add to Report" in d.lbl_views.text()
            assert not d.lst_views.isVisibleTo(d)
            assert not d.btn_remove.isVisibleTo(d)
            assert d.kept_views() == d.chosen_views() == []
            d.deleteLater()
