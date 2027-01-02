# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.655 (spec 014, step 2) -- what this program tells the pieces of
``ogr_ui`` that compute in the background and ask for a file.

Invariants protected:

* **The folder last used outlives the session** (the owner's decision, P4):
  a window of the next session starts its file dialogs there; if it is gone,
  in the folder of the project, and without one in Documents.
* **Every file dialog of the program starts there**, also the ones a dialog
  opens. Three asked Qt directly and opened in the folder the program was
  started from: the permeability curve, the accelerogram and the grid of
  water pressures.
* **A Cancel reaches the calculation between counted steps**, and the bar
  says when the critical surface is being optimised. ``ogr_ui`` does not know
  the core: the window hands it the checkpoints, the phase and its text.
"""
from __future__ import annotations

import ast
import contextlib
import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication, QFileDialog

from ogr_ui import background
from ogr_ui.file_folders import LAST_FOLDER_KEY, start_folder

from ogr_gui.user_prefs import PREFERENCES

_GUI = Path(__file__).resolve().parent.parent / "ogr_gui"


def _same(a, b) -> bool:
    return os.path.normcase(os.path.abspath(a)) == \
        os.path.normcase(os.path.abspath(b))


@contextlib.contextmanager
def _settings():
    """The preferences in an empty folder of this test."""
    before = os.environ.get("OGR_SETTINGS_DIR")
    with tempfile.TemporaryDirectory() as folder:
        os.environ["OGR_SETTINGS_DIR"] = folder
        try:
            yield
        finally:
            if before is None:
                os.environ.pop("OGR_SETTINGS_DIR", None)
            else:
                os.environ["OGR_SETTINGS_DIR"] = before


@contextlib.contextmanager
def _window():
    from ogr_gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    try:
        yield w
    finally:
        w.project.is_dirty = False
        w.close()
        w.deleteLater()


@contextlib.contextmanager
def _asked(answer=""):
    """The folders the dialogs to open a file start in; each is answered
    with ``answer`` ('' is Cancel)."""
    folders = []
    raw = QFileDialog.__dict__["getOpenFileName"]

    def ask(_parent, _title, folder, _filters, *_a, **_k):
        folders.append(folder)
        return answer, ""
    QFileDialog.getOpenFileName = staticmethod(ask)
    try:
        yield folders
    finally:
        QFileDialog.getOpenFileName = raw


class TestTheFolderOutlivesTheSession:

    def test_the_next_session_starts_there(self):
        with _settings(), tempfile.TemporaryDirectory() as tmp:
            used = Path(tmp) / "Planos ñ"
            used.mkdir()
            with _window() as w, _asked(str(used / "gone.dxf")) as first:
                # the dialog of Import DXF, answered: no such drawing, and
                # the folder is kept all the same
                from ogr_ui.file_folders import get_open_file_name
                get_open_file_name(w, "t", "*")
            docs = QStandardPaths.writableLocation(
                QStandardPaths.DocumentsLocation)
            assert first == [docs], (first, docs)
            with _window() as w, _asked() as later:
                w.act_import_dxf()
                assert len(later) == 1 and _same(later[0], used), later
                # the folder of a saved project goes first
                own = Path(tmp) / "obra"
                own.mkdir()
                w.project.file_path = own / "talud.ogr"
                w.act_import_dxf()
                assert _same(later[1], own), later
                # the folder is gone: the project's, and then Documents
                used.rmdir()
                w.act_import_dxf()
                assert _same(later[2], own), later
                w.project.file_path = None
                w.act_import_dxf()
                assert later[3] == docs, later

    def test_a_project_opened_from_outside_counts(self):
        """A double click picks no file in a dialog."""
        from ogr_core.project.demo import build_demo_project
        with _settings(), tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "talud.ogr"
            build_demo_project().save(path)
            with _window() as w:
                assert w.open_from_command_line(path)
                assert not w.open_from_command_line(
                    Path(tmp) / "otra" / "no.ogr")
            assert _same(PREFERENCES.settings().value(LAST_FOLDER_KEY), tmp)

    def test_interpret_shares_it(self):
        from ogr_gui.interpret_window import InterpretWindow
        with _settings(), tempfile.TemporaryDirectory() as tmp:
            s = PREFERENCES.settings()
            s.setValue(LAST_FOLDER_KEY, tmp)
            s.sync()
            with _window() as w:
                i = InterpretWindow(w.project, {}, w)
                try:
                    assert _same(start_folder(i), tmp)
                finally:
                    i.close()
                    i.deleteLater()


class TestEveryFileDialogStartsThere:

    def test_the_three_a_dialog_opens(self):
        from ogr_core.hydraulic import WaterPressureGrid  # noqa: F401
        from ogr_gui.dialogs.hydraulic_properties_dialog import (
            HydraulicPropertiesDialog)
        from ogr_gui.dialogs.seismic_records_dialog import (
            SeismicRecordsDialog)
        from ogr_gui.dialogs.water_pressure_grid_dialog import (
            WaterPressureGridDialog)
        with _settings(), tempfile.TemporaryDirectory() as tmp, \
                _window() as w:
            w.act_load_demo()
            w._last_folder = tmp
            for cls, ask in ((HydraulicPropertiesDialog, "_import_curve"),
                             (SeismicRecordsDialog, "_import"),
                             (WaterPressureGridDialog, "_import_csv")):
                d = cls(w.project, w)
                try:
                    with _asked() as folders:
                        getattr(d, ask)()
                finally:
                    d.deleteLater()
                assert len(folders) == 1 and _same(folders[0], tmp), \
                    (cls.__name__, folders)

    def test_none_asks_qt_directly(self):
        seen, direct = 0, []
        for path in sorted(_GUI.rglob("*.py")):
            for node in ast.walk(ast.parse(
                    path.read_text(encoding="utf-8"))):
                if not isinstance(node, ast.Call):
                    continue
                name = ast.unparse(node.func)
                seen += name in ("get_open_file_name", "get_save_file_name")
                if name.startswith("QFileDialog"):
                    direct.append((path.name, node.lineno))
        assert seen >= 16, seen
        assert not direct, direct


class TestWhereTheCalculationsReportFrom:

    def test_the_window_hands_over_the_core(self):
        from ogr_core import progress
        background.reset_progress()
        with _window():
            assert background._SOURCE["watching"] is progress.watching
            assert background._SOURCE["phase"] is progress.phase
            assert set(background._SOURCE["phase_texts"]) == \
                {progress.OPTIMIZE}

    def test_its_text_has_spanish(self):
        from ogr_gui.i18n import OWN_ES
        from ogr_gui.main_window import install_progress
        install_progress()
        for text in background._SOURCE["phase_texts"].values():
            assert OWN_ES.get(text, text) != text, text
