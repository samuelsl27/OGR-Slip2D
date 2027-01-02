# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.289 (D290) — the application preferences that outlive a session: the
language, the theme and, since v0.1.655, the folder last used.

Until this version *Preferences* changed the language for the session and
said «Restart the application to fully apply translations»; nothing stored
the choice, so the restart came back in English and the advice was false.
The menus, the toolbar and the status bar are built once, with ``tr()``, so
the language has to be set BEFORE the window is built: ``ogr_gui.__main__``
asks this module first thing (the owner's decision: save and restart, no
live retranslation).

Where it is kept: ``QSettings("OpenGeoRock Suite", "OGR Slip2D")`` — the
user's registry on Windows, a local file elsewhere; nothing leaves the
machine. If ``OGR_SETTINGS_DIR`` is set, an INI file in that folder instead:
the test runner points it at an empty folder of its own, so no test ever
reads or writes the user's preferences (rule 5).

A stored value this version does not know (a language or a theme that no
longer exists) is ignored, not trusted.

v0.1.623 (D529) — and the author and the company of the projects the user
starts, empty until somebody writes them here. Every new project was born
with the name of the program's author, and printed it. They are given to a
project the WINDOW creates, once: an opened one keeps its own, and the API
and the command line, which are nobody's desk, do not read them.

v0.1.655 (spec 014, step 2) — where they are kept and the two choices above
are ``ogr_ui.user_prefs.Preferences``'s; the signature is this program's. The
folder is written by ``ogr_ui.file_folders``, which the two windows attach
these preferences to.

Author: Samuel Sáez López
"""
from __future__ import annotations

from ogr_ui.user_prefs import Preferences

#: The preferences of this program: the language, the theme, the folder last
#: used, and below who signs its projects.
PREFERENCES = Preferences("OGR Slip2D", "ogr-slip2d")


def _text(key: str) -> str:
    value = PREFERENCES.settings().value(key)
    return value.strip() if isinstance(value, str) else ""


def saved_author() -> str:
    """Who signs the projects started here, or nothing."""
    return _text("new_project/author")


def saved_company() -> str:
    return _text("new_project/company")


def save_signature(author: str, company: str) -> None:
    """An empty one is taken away, not kept as an empty text."""
    s = PREFERENCES.settings()
    for key, text in (("new_project/author", author.strip()),
                      ("new_project/company", company.strip())):
        if text:
            s.setValue(key, text)
        elif s.contains(key):
            s.remove(key)
    s.sync()


def sign_new_project(project) -> None:
    """Give a project just created the author and the company saved; one
    that is not saved leaves the project's as it was born."""
    summary = project.settings.summary
    summary.author = saved_author() or summary.author
    summary.company = saved_company() or summary.company
