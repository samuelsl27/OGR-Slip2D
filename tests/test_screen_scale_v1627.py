# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.627 (D531) — Define Materials on a screen at 125 %, and Interpret on
two screens of different scale, without changing the scale of the system.

Two findings of the interface tests were only ever seen on such screens,
and their tests ran on the offscreen platform's own one, 800 × 800 at
100 %:

* D352 (0.1.371): on 1920 × 1080 at 125 % the points table of Define
  Materials was one row tall and cut its first heading;
* D363 (0.1.421): with two screens, at 100 % and 125 %, and the main window
  on the second, Interpret opened on the first with its title bar out of it.

Checking them by hand asked for the scale of Windows to be changed, or for
two screens, so they were left undone in the tests of December 2026. Qt
fixes the scale when the application is created, so each case runs in a
process of its own, on the screens of a ``configfile`` of the offscreen
platform: a logical DPI of 120 over a base of 96 IS a scale of 125 %, read
by Qt the way it reads the one of a real screen. ``QT_SCALE_FACTOR`` is not
used: it multiplies the scale of the system instead of replacing it.

What these tests protect:

* the premise: the screens are at 1.0 and 1.25, and 1920 × 1080 at 125 % is
  1536 × 864 for Qt, the screen of the finding;
* D352: the four kinds of table show three rows and whole headings, at the
  size the dialog opens at and at its minimum (``_define_materials``, the
  measure of ``test_points_table_v1371``), and choosing a model does not
  make the window grow;
* D363: Interpret opens on the screen of the main window, whole, whichever
  of the two it is, and cuts no title or heading maximised there; and an
  Interpret taken from the screen at 100 % to the one at 125 % takes that
  scale and cuts nothing either.

The file takes about 10 s, more than a file should: two processes, each with
its own Qt and one with a main window and a small run. The scale is what is
tested and a process has only one, so there is no cheaper layer; the two run
at the same time and every case reads what they left.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_TESTS = Path(__file__).resolve().parent

_ONE = {"name": "one", "x": 0, "y": 0, "width": 1920, "height": 1080,
        "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1.0}
_TWO = dict(_ONE, name="two", logicalDpi=120)

#: What each process of the two is run on.
_SCREENS = {"materials": [_TWO], "interpret": [_ONE, dict(_TWO, x=1920)]}

_SAID: dict = {}


# ---- what runs in the process of its own ------------------------------
def _screens(app) -> list:
    return [(s.name(), s.devicePixelRatio(), s.geometry().width(),
             s.geometry().height()) for s in app.screens()]


def _materials_case() -> dict:
    import test_points_table_v1371 as points
    app = points._app()
    bad, opened, _bar, _content, sizes = points._define_materials()
    return {"screens": _screens(app), "bad": bad,
            "kinds": [s[0] for s in sizes],
            "grown": [s for s in sizes if (s[1], s[2]) != opened]}


def _interpret_case() -> dict:
    import test_sixth_test_details_v1421 as details
    from ogr_gui.i18n import set_language
    from ogr_gui.main_window import MainWindow
    from ogr_gui.qt_catalog import switch_qt_translator

    app = details._app()
    set_language("es")
    switch_qt_translator(app, "es")

    def settle():
        for _ in range(20):
            app.processEvents()

    def seen(win) -> dict:
        avail = win.screen().availableGeometry()
        return {"screen": win.screen().name(),
                "scale": win.devicePixelRatioF(),
                "inside": avail.contains(win.frameGeometry())}

    out: dict = {"screens": _screens(app)}
    _project, results = details._interpret_run()
    main = MainWindow()
    main.resize(900, 600)
    main.show()
    main.last_search_results = results
    main.last_factor_report = None
    for i, name in enumerate(("one", "two")):
        # asked for each time: a QScreen that a window handed out is
        # invalidated in Python when that window goes
        screen = app.screens()[i]
        main.setScreen(screen)
        main.move(screen.availableGeometry().topLeft())
        settle()
        main.act_interpret()
        win = main.interpret_windows[-1]
        settle()
        case = {"main": main.screen().name(), "opened": seen(win)}
        if name == "one":
            # taken to the other one, as with the mouse
            other = app.screens()[1]
            win.setScreen(other)
            win.move(other.availableGeometry().topLeft())
            settle()
            case["taken"] = seen(win)
        win.showMaximized()
        settle()
        case["maximised"] = seen(win)
        case["cut"] = details._cut(win)
        out[name] = case
        win.close()
    main.project.is_dirty = False
    main.close()
    return out


# ---- the two processes ------------------------------------------------
def _said(case: str) -> dict:
    """What the process of ``case`` measured; both run at once, the first
    time either is asked for."""
    if not _SAID:
        with tempfile.TemporaryDirectory(prefix="ogr_scale_") as tmp:
            running = {}
            for name, screens in _SCREENS.items():
                folder = Path(tmp) / name
                folder.mkdir()
                # by a relative path: Qt splits the platform's arguments at
                # every colon, the one of a Windows drive included
                (folder / "screens.json").write_text(json.dumps(
                    {"synchronousWindowSystemEvents": True,
                     "windowFrameMargins": True, "screens": screens}),
                    encoding="utf-8")
                env = {k: v for k, v in os.environ.items()
                       if not k.startswith(("QT_SCALE", "QT_SCREEN",
                                            "QT_ENABLE_HIGHDPI",
                                            "QT_FONT_DPI"))}
                env.update(QT_QPA_PLATFORM="offscreen:configfile=screens.json",
                           OGR_SETTINGS_DIR=str(folder),
                           PYTHONIOENCODING="utf-8")
                running[name] = subprocess.Popen(
                    [sys.executable, str(Path(__file__).resolve()), name,
                     "said.json"],
                    cwd=folder, env=env, stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE, encoding="utf-8",
                    errors="replace")
            for name, proc in running.items():
                try:
                    _out, err = proc.communicate(timeout=300)
                except subprocess.TimeoutExpired:
                    for p in running.values():
                        p.kill()
                    raise
                path = Path(tmp) / name / "said.json"
                _SAID[name] = (json.loads(path.read_text(encoding="utf-8"))
                               if path.is_file() and proc.returncode == 0
                               else {"error": "exit code %s\n%s" % (
                                   proc.returncode, err[-3000:])})
    said = _SAID[case]
    assert "error" not in said, said["error"]
    return said


class TestDefineMaterialsAt125:

    def test_the_screen_is_the_one_of_the_finding(self):
        assert _said("materials")["screens"] == [["two", 1.25, 1536, 864]]

    def test_three_rows_and_whole_headings_in_the_four_kinds(self):
        said = _said("materials")
        assert sorted(said["kinds"]) == ["cphi", "points", "rows3", "rules"]
        assert not said["bad"], said["bad"]

    def test_the_window_does_not_grow(self):
        assert not _said("materials")["grown"], _said("materials")["grown"]


class TestInterpretOnTwoScreens:

    def test_the_screens_are_of_different_scale(self):
        assert _said("interpret")["screens"] == [["one", 1.0, 1920, 1080],
                                                 ["two", 1.25, 1536, 864]]

    def test_it_opens_whole_on_the_screen_of_the_main_window(self):
        said = _said("interpret")
        for name, scale in (("one", 1.0), ("two", 1.25)):
            assert said[name]["main"] == name, said[name]
            assert said[name]["opened"] == {
                "screen": name, "scale": scale, "inside": True}, said[name]

    def test_taken_to_the_other_screen_it_takes_its_scale(self):
        taken = _said("interpret")["one"]["taken"]
        assert (taken["screen"], taken["scale"]) == ("two", 1.25), taken

    def test_maximised_at_125_it_cuts_nothing(self):
        said = _said("interpret")
        for name in ("one", "two"):       # both end on the second screen
            assert said[name]["maximised"]["screen"] == "two", said[name]
            assert not said[name]["cut"], (name, said[name]["cut"])


if __name__ == "__main__":
    sys.path[:0] = [str(_TESTS), str(_TESTS.parent)]
    _case = {"materials": _materials_case, "interpret": _interpret_case}
    Path(sys.argv[2]).write_text(
        json.dumps(_case[sys.argv[1]](), ensure_ascii=False),
        encoding="utf-8")
