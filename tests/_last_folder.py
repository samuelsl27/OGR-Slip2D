# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The folder last used, put back after a test that answers a file dialog.

Since v0.1.655 (spec 014, P4) a window keeps it in the saved preferences, so
a file picked in one test would be where the dialogs of the next one start:
the leak check names it (rule 5). A test that picks a file, or opens a
project from outside, does it inside ``last_folder_kept()``.
"""
from __future__ import annotations

import contextlib


@contextlib.contextmanager
def last_folder_kept():
    from ogr_gui.user_prefs import PREFERENCES
    from ogr_ui.file_folders import LAST_FOLDER_KEY
    was = PREFERENCES.settings().value(LAST_FOLDER_KEY)
    try:
        yield
    finally:
        settings = PREFERENCES.settings()
        if was is None:
            settings.remove(LAST_FOLDER_KEY)
        else:
            settings.setValue(LAST_FOLDER_KEY, was)
        settings.sync()
