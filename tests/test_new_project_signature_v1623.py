# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Who signs a new project (v0.1.623, D529).

INVARIANT. The author and the company of a project are the ones ITS user
wrote: those saved in Preferences for the projects started in the window, or
the project's own. An opened project keeps what its file says, and the API
does not read a desk's preferences. The preferences are empty until somebody
writes them.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from ogr_gui import user_prefs  # noqa: E402


def _fresh():
    from test_language_saved_v1289 import _Fresh
    return _Fresh()


def _window():
    from ogr_gui.main_window import MainWindow
    return MainWindow()


def _signature(project) -> tuple:
    s = project.settings.summary
    return s.author, s.company


def _done(w):
    w.project.is_dirty = False
    w.close()
    w.deleteLater()


class TestTheStore:
    def test_empty_until_written_and_trimmed(self):
        with _fresh():
            assert (user_prefs.saved_author(),
                    user_prefs.saved_company()) == ("", "")
            user_prefs.save_signature("  Ana, M.  ", "Obra & Hijos")
            assert user_prefs.saved_author() == "Ana, M."
            assert user_prefs.saved_company() == "Obra & Hijos"
            user_prefs.save_signature("", "")
            assert user_prefs.saved_author() == ""


class TestTheWindow:
    def test_the_projects_it_starts_carry_it_and_need_no_saving(self):
        with _fresh():
            user_prefs.save_signature("Ana", "Obra")
            w = _window()
            try:
                assert _signature(w.project) == ("Ana", "Obra")
                assert not w.project.is_dirty
                user_prefs.save_signature("Eva", "")
                w.act_new()
                assert w.project.settings.summary.author == "Eva"
                assert not w.project.is_dirty
            finally:
                _done(w)

    def test_an_opened_one_keeps_its_own(self):
        from ogr_core.project import Project
        with _fresh():
            user_prefs.save_signature("Ana", "Obra")
            theirs = Project("Theirs")
            theirs.settings.summary.author = "Luis"
            theirs.settings.summary.company = ""
            path = Path(tempfile.mkdtemp(prefix="ogr_test_d529_")) / "t.ogr"
            theirs.save(path)
            w = _window()
            try:
                w._attach_project(Project.load(path))
                assert _signature(w.project) == ("Luis", "")
            finally:
                _done(w)

    def test_without_preference_it_is_as_the_core_makes_it(self):
        from ogr_core.project import Project
        with _fresh():
            w = _window()
            try:
                assert _signature(w.project) == _signature(Project("x"))
            finally:
                _done(w)


class TestTheApi:
    def test_does_not_read_them(self):
        from ogr_core.project import Project
        from ogr_api.ops.project import project_new
        from ogr_api.workspace import Workspace
        with _fresh():
            user_prefs.save_signature("Ana", "Obra")
            ws = Workspace()
            project_new(ws, name="x")
            project = ws.get(None).project
            assert _signature(project) == _signature(Project("x"))


class TestTheDialog:
    def test_shows_what_is_saved_and_saves_what_is_written(self):
        from ogr_gui.dialogs import PreferencesDialog
        with _fresh():
            d = PreferencesDialog()
            assert (d.ed_author.text(), d.ed_company.text()) == ("", "")
            d.ed_author.setText("Ana")
            d.ed_company.setText("Obra")
            d._accept()
            again = PreferencesDialog()
            assert again.ed_author.text() == "Ana"
            again.ed_author.setText("Nobody")
            again.reject()
            assert user_prefs.saved_author() == "Ana"
            assert user_prefs.saved_company() == "Obra"
            for x in (d, again):
                x.deleteLater()
