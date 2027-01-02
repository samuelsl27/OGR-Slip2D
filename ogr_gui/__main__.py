# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Entry point for the graphical application.

Run as:

    ogr-slip2d
    # or
    python -m ogr_gui
    python -m ogr_gui --no-agent-bridge     # without the agent bridge
    ogr-slip2d talud.ogr                    # open a project (v0.1.549)
    ogr-slip2d --self-test REPORT.json      # check an installed copy

v0.1.207 — the agent bridge (Tools > Agent bridge (MCP)) starts with the
window, by the owner's decision: whatever an AI client asks, if the program
is open the work is done there, where it is seen. It listens on 127.0.0.1
only, with a token, as it does when turned on by hand.

Author: Samuel Sáez López
"""
from __future__ import annotations

import sys

# v0.1.262 (D247) — nothing from Qt or the window at import time. A Grid
# Search started from *Compute* now splits across processes, and on Windows
# every child starts by re-importing the parent's main module: run as
# ``python -m ogr_gui``, that is this file, and its PySide6 and window
# imports cost each child 1.4 s before it did any work. They are imported
# where they are used.


def start_window(agent_bridge: bool = True):
    """The main window, shown, with its agent bridge on unless asked not
    to. Separate from :func:`main` so that it can be tested without
    entering the event loop; the tests that build a ``MainWindow`` directly
    get no bridge, which is what keeps them off the user's discovery
    folder."""
    from .main_window import MainWindow
    win = MainWindow()
    win.show()
    if agent_bridge:
        win._actions["agent_bridge"].setChecked(True)
        win._toggle_agent_bridge(True)
    return win


# v0.1.329 (D327) — the catalogue lives in ogr_ui/qt_catalog.py, where the
# window switches it when the language is saved; the name stays here.
from ogr_ui.qt_catalog import install_qt_translator, switch_qt_translator  # noqa: E402,F401


def apply_saved_preferences(app):
    """The language and the theme of the last session (v0.1.289, D290).

    BEFORE the window is built: its menus, toolbar and status bar take
    their texts from ``tr()`` once, so a language set afterwards would not
    reach them. With nothing saved, English and the light theme, as
    always. Tests that build a ``MainWindow`` directly never come here.
    Returns the Qt translator installed for the language (D302), or None."""
    from .i18n import set_language
    from ogr_ui.themes import apply_theme
    from .user_prefs import PREFERENCES
    lang = PREFERENCES.saved_language()
    translator = None
    if lang:
        set_language(lang)
        # v0.1.329 (D327) — switched, so that a language saved later in
        # this session takes its place instead of piling on it
        translator = switch_qt_translator(app, lang)
    apply_theme(app, PREFERENCES.saved_theme() or "light")
    return translator


USAGE = ("usage: ogr-slip2d [PROJECT.ogr] [--no-agent-bridge] "
         "[--self-test REPORT.json]")

# Qt's own command-line options that take a value (QGuiApplication,
# QApplication): their value is not a project.
_QT_OPTIONS_WITH_VALUE = {
    "platform", "platformpluginpath", "platformtheme", "plugin",
    "qmljsdebugger", "qwindowgeometry", "qwindowicon", "qwindowtitle",
    "style", "stylesheet", "session", "display", "geometry", "title", "name",
}


def project_argument(argv) -> str | None:
    """The project the program was started with: the first argument that
    is not an option (v0.1.549, spec 011 RF-7).

    A double click on a ``.ogr`` runs ``"OGR Slip2D.exe" "<path>"``. Qt's
    options (``-platform offscreen``, ``-style fusion``...) and their
    values are skipped, and so are the program's own."""
    rest = iter(argv[1:])
    for arg in rest:
        if arg.startswith("-"):
            if arg.lstrip("-") in _QT_OPTIONS_WITH_VALUE:
                next(rest, None)
            continue
        return arg
    return None


def install_file_open_filter(app, window):
    """macOS opens a document in a running program with a
    ``QFileOpenEvent`` to the application, not with an argument
    (v0.1.549, spec 011 RF-8): a double click on a ``.ogr`` in the Finder
    is sent there. Elsewhere the event never comes, so the filter is
    harmless. Returns the filter, which the caller keeps alive."""
    from PySide6.QtCore import QEvent, QObject

    class _FileOpenFilter(QObject):
        def eventFilter(self, obj, event):  # noqa: N802 - Qt's name
            if event.type() == QEvent.Type.FileOpen:
                path = event.file()
                if path:
                    window.open_from_command_line(path)
                    return True
            return False

    flt = _FileOpenFilter(app)
    app.installEventFilter(flt)
    return flt


def main(argv=None) -> int:
    import argparse
    import multiprocessing

    # v0.1.262 (D247) — a no-op unless this runs as a frozen executable,
    # where it is what keeps the grid's worker processes from starting a
    # second copy of the program instead of doing their work.
    multiprocessing.freeze_support()
    argv = list(sys.argv if argv is None else argv)
    # v0.1.549 (spec 011 RF-9) -- the check an installer's executable
    # passes before it is published: no window, a JSON report
    if "--self-test" in argv:
        i = argv.index("--self-test")
        if i + 1 >= len(argv) or argv[i + 1].startswith("-"):
            if sys.stderr is not None:  # a windowed executable has none
                print(USAGE, "--self-test needs the path of the JSON report",
                      sep="\n", file=sys.stderr)
            return 2
        from .selftest import self_test_main
        return self_test_main(argv[i + 1])

    from PySide6.QtWidgets import QApplication

    parser = argparse.ArgumentParser(prog="ogr-slip2d", add_help=False)
    parser.add_argument("--no-agent-bridge", action="store_true")
    opts, rest = parser.parse_known_args(argv[1:])
    # v0.1.547 -- the taskbar identity goes before the first window exists:
    # Windows reads it when it makes the button, and without it the button
    # is python.exe's, with Python's icon
    from ogr_ui.themes import install_style

    from .resources.app_icon import app_icon, set_windows_app_id
    set_windows_app_id()
    app = QApplication([argv[0] if argv else "ogr-slip2d", *rest])
    app.setApplicationName("OGR Slip2D")
    app.setOrganizationName("OpenGeoRock Suite")
    # v0.1.549 (spec 011 RF-7) -- on a Linux desktop the window is matched
    # to its menu entry by this name (Wayland's app id), which is how the
    # taskbar shows the program's icon instead of a generic one
    app.setDesktopFileName("org.opengeorock.slip2d")
    # every window and dialog without an icon of its own inherits this one
    app.setWindowIcon(app_icon())
    # v0.1.421 (D363) -- no display name: Qt appends it to every window
    # title, and the main window's already starts with it («OGR Slip2D
    # v… — talud.ogr - OGR Slip2D»); a dialog is named by its own title
    # v0.1.654 (spec 014) -- the style of the suite, once: the arrows of a
    # numeric field and the chosen row of a list, which the Windows 11 style
    # leaves almost without a background. Here and not in the window, as
    # OGR-GUI asks: the tests that build a window keep the platform's style
    install_style(app)
    apply_saved_preferences(app)

    win = start_window(agent_bridge=not opts.no_agent_bridge)
    # v0.1.549 (spec 011 RF-7, RF-8) -- a double click on a .ogr starts the
    # program with its path; opened once the window is on screen, so that
    # a message has a window behind it
    project = project_argument([argv[0] if argv else "", *rest])
    if project is not None:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, lambda: win.open_from_command_line(project))
    _open_filter = install_file_open_filter(app, win)  # noqa: F841
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
