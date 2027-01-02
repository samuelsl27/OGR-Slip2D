# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.654 (spec 014) -- the pieces of the interface are ``ogr_ui``'s, and
there is one of each.

Invariants protected:

* **One copy.** A piece taken from ``ogr_ui`` has no twin in ``ogr_gui``.
  Two copies are how this began: a defect mended on one side stayed on the
  other, and a theme or a language set on one would not reach the other. The
  modules that still are on both sides are listed by name, and the list only
  gets shorter.
* **One direction.** Only ``ogr_gui`` imports ``ogr_ui``: the engine, the
  operations and the two terminals work with no interface.
* **One language.** ``ogr_gui.i18n`` hands out the functions of
  ``ogr_ui.i18n``, and its Spanish changes of ``ogr_ui``'s only the texts
  this file lists.
* **The style of the suite is put on at start**, not by the window.
* **The notices** that travel with the installers say what came with it.
"""
from __future__ import annotations

import ast
import importlib.metadata
import subprocess
import sys
from pathlib import Path

import ogr_ui
import ogr_ui.i18n
from PySide6.QtWidgets import QApplication, QTextBrowser

import ogr_gui.i18n

_ROOT = Path(__file__).resolve().parent.parent
_GUI = _ROOT / "ogr_gui"
_UI = Path(ogr_ui.__file__).resolve().parent

#: Same path on both sides because both have one of their own, for good.
_BOTH = {
    "__init__.py", "canvas/__init__.py", "dialogs/__init__.py",
    "resources/__init__.py", "widgets/__init__.py",
    "i18n/__init__.py",                # the Spanish of this program
    "dialogs/preferences_dialog.py",   # asks the author and the company too
    "user_prefs.py",                   # names the program; who signs
}
#: Still to adopt (spec 014, steps 4 and 5). Take out, never add.
_PENDING = {
    # step 4
    "contours.py", "dialogs/contour_options_dialog.py",
    # step 5
    "widgets/legend.py", "xy_chart.py",
}


def _modules(folder: Path) -> set:
    found = {p.relative_to(folder).as_posix() for p in folder.rglob("*.py")}
    assert len(found) > 30, (folder, len(found))
    return found


def _imported(path: Path) -> set:
    out = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            out.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level:
            out.add((node.module or "").split(".")[0])
    return out


class TestOneCopy:
    def test_only_the_listed_modules_are_on_both_sides(self):
        assert _modules(_GUI) & _modules(_UI) == _BOTH | _PENDING

    def test_the_pieces_taken_are_gone_from_here(self):
        """The ones a program could still find under their old name."""
        for name in ("themes/__init__.py", "resources/icons.py",
                     "button_floor.py", "wheel_guard.py", "gc_guard.py",
                     "qt_catalog.py", "background.py", "dialog_size.py",
                     "disabled_reasons.py", "file_folders.py",
                     "dialogs/progress_dialog.py", "canvas/snap_engine.py",
                     "dialogs/snap_dialog.py", "widgets/number_box.py",
                     "widgets/status_bar.py"):
            assert (_UI / name).is_file(), name
            assert not (_GUI / name).exists(), name

    def test_the_window_uses_them(self):
        from ogr_gui import interpret_window, main_window
        from ogr_ui.resources import icon
        from ogr_ui.themes import apply_theme, theme_color
        assert main_window.icon is icon
        assert main_window.apply_theme is apply_theme
        assert interpret_window.theme_color is theme_color


class TestOneDirection:
    def test_only_the_interface_imports_it(self):
        users = {p.relative_to(_ROOT).parts[0]
                 for pkg in ("ogr_slip2d", "ogr_api", "ogr_cli", "ogr_mcp",
                             "ogr_gui")
                 for p in (_ROOT / pkg).rglob("*.py")
                 if "ogr_ui" in _imported(p)}
        assert users == {"ogr_gui"}, users

    def test_the_rest_loads_without_it(self):
        """What a census of the source cannot see: an import at one remove."""
        code = ("import sys, ogr_slip2d.analysis_runner, ogr_api, ogr_cli, "
                "ogr_mcp\n"
                "print([m for m in sys.modules "
                "if m.split('.')[0] in ('ogr_ui', 'ogr_gui')])")
        done = subprocess.run([sys.executable, "-c", code], cwd=_ROOT,
                              capture_output=True, text=True, timeout=120)
        assert done.returncode == 0, done.stderr
        assert done.stdout.strip() == "[]", done.stdout


class TestOneLanguage:
    def test_the_functions_are_the_same_objects(self):
        for name in ("tr", "set_language", "current_language",
                     "available_languages", "on_language_changed",
                     "add_translations", "_DICTS", "_LISTENERS"):
            assert getattr(ogr_gui.i18n, name) is getattr(ogr_ui.i18n, name)

    def test_there_is_no_copy_of_the_active_language(self):
        """It would keep the language of the moment it was imported."""
        assert not hasattr(ogr_gui.i18n, "_LANG")

    def test_either_side_changes_both(self):
        before = ogr_ui.i18n.current_language()
        try:
            ogr_gui.i18n.set_language("es")
            assert ogr_ui.i18n.tr("Cancel") == "Cancelar"
            ogr_ui.i18n.set_language("en")
            assert ogr_gui.i18n.tr("Cancel") == "Cancel"
        finally:
            ogr_ui.i18n.set_language(before)

    def test_what_this_program_says_otherwise(self):
        """Six, each a decision of the owner's (spec 014, P3)."""
        assert len(ogr_gui.i18n.OVERRIDDEN) == 6
        starts = sorted(k[:44] for k in ogr_gui.i18n.OVERRIDDEN)
        assert starts == [
            "The Anisotropic Strength Function of materia",
            "The Snowden Modified Anisotropic Linear mate",
            "{name!r} lost its anisotropic surface, which",
            "{name!r} used a water surface of the other p",
            "{name!r}: {who} linked a material this model",
            "{name!r}: {who} now takes the strength of {h",
        ]
        package = ogr_ui.i18n.package_translations("es")
        for key in ogr_gui.i18n.OVERRIDDEN:
            assert package[key] != ogr_gui.i18n.OWN_ES[key]
            assert ogr_ui.i18n._DICTS["es"][key] == ogr_gui.i18n.OWN_ES[key]

    def test_no_text_is_kept_twice_in_the_same_words(self):
        package = ogr_ui.i18n.package_translations("es")
        assert len(package) > 300
        twice = [k for k, v in ogr_gui.i18n.OWN_ES.items()
                 if package.get(k) == v]
        assert twice == []


class TestThePreferencesSavedBefore:
    def test_their_values_still_mean_something(self):
        """A file of v0.1.653 says "es" and "dark"."""
        from ogr_ui.themes import THEMES
        assert set(ogr_ui.i18n.available_languages()) == {"en", "es"}
        assert set(THEMES) == {"light", "dark"}


class TestTheStyleOfTheSuite:
    def test_the_program_puts_it_on_before_the_window(self):
        main = next(n for n in ast.parse(
            (_GUI / "__main__.py").read_text(encoding="utf-8")).body
            if isinstance(n, ast.FunctionDef) and n.name == "main")
        calls = {n.func.id: n.lineno for n in ast.walk(main)
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        assert calls["QApplication"] < calls["install_style"] \
            < calls["start_window"], calls

    def test_nothing_else_of_the_program_does(self):
        users = [p.name for p in _GUI.rglob("*.py")
                 if "install_style" in p.read_text(encoding="utf-8")]
        assert users == ["__main__.py"]

    def test_on_and_off(self):
        from ogr_ui.themes import suite_style
        app = QApplication.instance() or QApplication([])
        assert not suite_style.installed(app)
        try:
            suite_style.install_style(app)
            assert suite_style.installed(app)
        finally:
            suite_style.remove_style(app)
        assert not suite_style.installed(app)


class TestWhatItSays:
    def test_about_gives_the_version_of_the_pieces(self):
        from ogr_gui.dialogs.misc_dialogs import AboutDialog
        QApplication.instance() or QApplication([])
        before = ogr_gui.i18n.current_language()
        try:
            for language, label in (("en", "Interface:"), ("es", "Interfaz:")):
                ogr_gui.i18n.set_language(language)
                dlg = AboutDialog(None)
                text = " ".join(b.toPlainText()
                                for b in dlg.findChildren(QTextBrowser))
                dlg.deleteLater()
                assert label in text, text
                assert f"ogr-gui {ogr_ui.__version__}" in text, text
        finally:
            ogr_gui.i18n.set_language(before)

    def test_the_notices_name_it_and_the_tables_it_brings(self):
        """The licences of the five colour tables ask for their text in a
        binary distribution: the notices carry the file whole, as the
        pinned version has it."""
        notices = (_ROOT / "packaging" / "THIRD-PARTY-NOTICES.md").read_text(
            encoding="utf-8")
        assert "https://github.com/samuelsl27/OGR-GUI" in notices
        for palette in ("Turbo", "Magma", "Plasma", "Cividis", "Batlow"):
            assert palette in notices, palette
        name = "LICENSE-PALETTES.txt"
        found = [f for f in importlib.metadata.files("ogr-gui") or ()
                 if f.name == name]
        assert len(found) == 1, found
        text = found[0].locate().read_text(encoding="utf-8")
        assert len(text) > 10_000
        assert text.strip() in notices

    def test_the_notices_attribute_the_icons(self):
        """Font Awesome's icons are CC BY 4.0, which asks for it; the OFL is
        of the fonts."""
        notices = (_ROOT / "packaging" / "THIRD-PARTY-NOTICES.md").read_text(
            encoding="utf-8")
        line = next(x for x in notices.splitlines()
                    if x.startswith("| Font Awesome Free 5 and 6"))
        assert "CC BY 4.0" in line and "Fonticons" in line
