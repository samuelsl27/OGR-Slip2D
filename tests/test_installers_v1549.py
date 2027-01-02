# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.549 — spec 011: the installers, and what the program does for them.

The invariants
--------------
The installers themselves are built and installed by ``packaging/build.py``
and ``packaging/check_installers.py`` on each system (RF-16): too slow and
too system-bound for the suite. What the suite holds is the part of the
program they rely on, and the agreement between the files that describe
one installation in several languages (Inno, WiX, freedesktop, a plist):

* a double click on a ``.ogr`` starts the program with its path, and the
  window opens it (RF-9); a path that is gone leaves a new project and says
  so (RF-10); macOS sends the path as an event instead, and it is honoured
  (RF-9);
* ``--self-test`` solves ACADS 1(a) and lands within 1 % of the published
  mean of 33 programs, 0.991 (Giam & Donald 1989; rule 1: the reference is
  external). This is the one slow case here, ~4 s: a grid of the problem's
  own size, which also opens the process pool a frozen program must start;
* the tag check refuses a tag that is not the package's version (RF-2);
* the file type, its program id and the fixed identifiers that let a new
  version replace the old one are the same in every file that names them
  (RF-8, RF-11): a GUID typed twice is a GUID that can drift;
* the macOS package asks for the macOS its libraries need, and the app is
  signed after the last file goes in (2026-12-25: 0.1.549 promised macOS 12
  with a Qt that needs 14.4, and its signature was broken).
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parent.parent
PACKAGING = REPO / "packaging"


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _build():
    spec = importlib.util.spec_from_file_location("ogr_slip2d_build_t", PACKAGING / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _window():
    from ogr_gui.__main__ import start_window
    return start_window(agent_bridge=False)


def _close(win):
    from PySide6.QtWidgets import QApplication
    win.project.is_dirty = False
    win.close()
    win.deleteLater()
    QApplication.processEvents()


# ======================================================================
class TestTheCommandLine:

    def test_the_project_is_the_first_argument_that_is_not_an_option(self):
        from ogr_gui.__main__ import project_argument
        assert project_argument(["ogr-slip2d", "talud.ogr"]) == "talud.ogr"
        assert project_argument(["ogr-slip2d", "--no-agent-bridge", "a b ñ.ogr"]) == "a b ñ.ogr"
        # Qt's options take their value with them
        assert project_argument(["ogr-slip2d", "-platform", "offscreen", "x.ogr"]) == "x.ogr"
        assert project_argument(["ogr-slip2d", "-style", "fusion"]) is None
        assert project_argument(["ogr-slip2d"]) is None

    def test_self_test_without_a_report_path_is_a_usage_error(self):
        from ogr_gui.__main__ import main
        assert main(["ogr-slip2d", "--self-test"]) == 2
        assert main(["ogr-slip2d", "--self-test", "--no-agent-bridge"]) == 2


class TestOpeningAProjectFromOutside:

    def test_a_double_click_opens_the_project(self, tmp_path):
        _app()
        from _last_folder import last_folder_kept

        from ogr_gui.selftest import acads_1a_project
        path = tmp_path / "Proyectos ñ" / "Talud de prueba.ogr"
        path.parent.mkdir()
        acads_1a_project().save(path)
        win = _window()
        try:
            with last_folder_kept():
                assert win.open_from_command_line(str(path)) is True
            assert win.windowTitle().endswith("— Talud de prueba.ogr")
            assert win.project.file_path == path
        finally:
            _close(win)

    def test_a_missing_project_leaves_a_new_one_and_says_so(self, tmp_path):
        _app()
        win = _window()
        try:
            before = win.project
            assert win.open_from_command_line(str(tmp_path / "gone.ogr")) is False
            assert win.project is before
            assert "gone.ogr" in win.statusBar().currentMessage()
        finally:
            _close(win)

    def test_the_message_has_its_spanish(self):
        from ogr_gui.i18n import current_language, set_language, tr
        key = "{0} not found: a new project is open instead."
        before = current_language()
        try:
            set_language("es")
            assert tr(key) != key
        finally:
            set_language(before)

    def test_macos_file_open_event_opens_the_project(self, tmp_path):
        app = _app()
        from PySide6.QtGui import QFileOpenEvent
        from PySide6.QtWidgets import QApplication

        from _last_folder import last_folder_kept

        from ogr_gui.__main__ import install_file_open_filter
        from ogr_gui.selftest import acads_1a_project
        path = tmp_path / "evento.ogr"
        acads_1a_project().save(path)
        win = _window()
        flt = install_file_open_filter(app, win)
        try:
            with last_folder_kept():
                QApplication.sendEvent(app, QFileOpenEvent(str(path)))
            assert win.windowTitle().endswith("— evento.ogr")
        finally:
            app.removeEventFilter(flt)
            flt.deleteLater()
            _close(win)


class TestSelfTest:

    def test_acads_1a_within_one_percent_of_the_published_mean(self, tmp_path):
        _app()
        from ogr_gui.selftest import ACADS_MEAN, ACADS_TOL, run_self_test
        assert (ACADS_MEAN, ACADS_TOL) == (0.991, 0.01)
        report_path = tmp_path / "report.json"
        # the runner already isolates the settings (OGR_SETTINGS_DIR)
        code = run_self_test(report_path, isolate_settings=False)
        report = json.loads(report_path.read_text(encoding="utf-8"))
        assert code == 0, report
        assert report["ok"] and not report["frozen"]
        names = [c["name"] for c in report["checks"]]
        assert names == ["acads", "icons", "libraries", "window"]
        fos = float(re.search(r"FoS = ([0-9.]+)", report["checks"][0]["detail"]).group(1))
        assert abs(fos - 0.991) / 0.991 < 0.01


class TestTheBuild:

    def test_check_tag(self):
        build = _build()
        version = build.version()
        assert build.check_tag(f"v{version}") is None
        assert build.check_tag(version) is not None
        assert build.check_tag("v0.0.1") is not None

    def test_five_installers_and_nothing_portable(self):
        build = _build()
        names = [n for p in ("win32", "darwin", "linux") for n in build.installer_names("0.1.549", p)]
        assert names == [
            "OGR-Slip2D-0.1.549-windows-x64-setup.exe", "OGR-Slip2D-0.1.549-windows-x64.msi",
            "OGR-Slip2D-0.1.549-macos-arm64.pkg",
            "ogr-slip2d_0.1.549_amd64.deb", "ogr-slip2d-0.1.549-1.x86_64.rpm",
        ]
        assert not any(n.endswith((".zip", ".tar.gz", ".dmg", ".AppImage")) for n in names)

    def test_the_frozen_program_carries_every_icon(self):
        from ogr_gui.resources.app_icon import ICO_FILE, SIZES, SVG_FILE, icon_file
        build = _build()
        files = {p for p, _ in build.package_data_files()}
        assert {icon_file(s) for s in SIZES} | {ICO_FILE, SVG_FILE} <= files
        assert (PACKAGING / "macos" / "ogr-slip2d.icns").is_file()
        for size in build.HICOLOR_SIZES:  # the Linux icon theme takes these
            assert icon_file(size).is_file()


def _checker():
    spec = importlib.util.spec_from_file_location("ogr_slip2d_check_t", PACKAGING / "check_installers.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestTheMacOSPackage:

    def test_the_app_is_signed_after_the_last_file_goes_in(self, tmp_path):
        build = _build()
        bundle = tmp_path / "dist" / "OGR Slip2D.app"
        (bundle / "Contents" / "Resources").mkdir(parents=True)
        calls = []

        def run(command, check):
            assert check is True
            resources = Path(command[-1]) / "Contents" / "Resources"
            calls.append((command[:-1], {p.name for p in resources.iterdir()}))

        # the module is this test's own copy: nothing global changes
        build.WORK = tmp_path / "work"
        build._system = lambda platform=None: "darwin"
        build.subprocess = SimpleNamespace(run=run)
        out = build.stage(bundle)

        files = {"LICENSE.txt", "THIRD-PARTY-NOTICES.md", "README.txt", "uninstall.sh"}
        assert calls == [(["codesign", "--force", "--deep", "--sign", "-"], files),
                         (["codesign", "--verify", "--deep", "--strict"], files)]
        assert {p.name for p in (out / bundle.name / "Contents" / "Resources").iterdir()} == files

    def test_one_minimum_macos_everywhere(self):
        build = _build()
        distribution = (PACKAGING / "macos" / "distribution.xml").read_text(encoding="utf-8")
        assert '<os-version min="{minimum}"/>' in distribution
        assert 'replace("{minimum}", MACOS_MINIMUM)' in (PACKAGING / "build.py").read_text(encoding="utf-8")
        spec = (PACKAGING / "ogr-slip2d.spec").read_text(encoding="utf-8")
        assert '"LSMinimumSystemVersion": ogr_build.MACOS_MINIMUM' in spec
        oldest = build.MACOS_MINIMUM
        for name in ("README.md", "README.es.md"):
            assert f"| macOS {oldest}+ (Apple Silicon) |" in (REPO / name).read_text(encoding="utf-8")
        readme = (PACKAGING / "README.txt").read_text(encoding="utf-8")
        assert f"macOS {oldest} or later" in readme and f"macOS {oldest} o posterior" in readme

    def test_the_checker_reads_the_newest_minimum_of_the_libraries(self):
        # the two load commands that carry it, as `otool -l` prints them; "sdk" and other "version" lines do not count
        newest = _checker().newest_minimum
        old = "Load command 8\n      cmd LC_VERSION_MIN_MACOSX\n  cmdsize 16\n  version 10.13\n      sdk 15.5\n"
        new = ("Load command 9\n      cmd LC_BUILD_VERSION\n  cmdsize 32\n platform 1\n    minos 14.0\n"
               "      sdk 26.0\n   ntools 1\n     tool 3\n  version 1115.7.3\n"
               "Load command 10\n      cmd LC_SOURCE_VERSION\n  cmdsize 16\n  version 99.0\n")
        assert newest(old) == "10.13"
        assert newest(old + new) == newest(new + old) == "14.0"
        assert newest("") is None

    def test_the_checker_leaves_out_the_bindings_and_not_qt(self):
        # PySide6 6.12.1's own files declare macOS 26.0 and run on 15; Qt's frameworks are what counts
        binding = _checker().is_qt_binding
        for name in ("PySide6/QtCore.abi3.so", "PySide6/libpyside6.abi3.6.12.dylib",
                     "shiboken6/Shiboken.abi3.so", "shiboken6/libshiboken6.abi3.6.12.dylib"):
            assert binding(f"Contents/Frameworks/{name}")
        for name in ("PySide6/Qt/lib/QtCore.framework/Versions/A/QtCore",
                     "PySide6/Qt/plugins/platforms/libqcocoa.dylib", "numpy/_core/_x.cpython-314-darwin.so"):
            assert not binding(f"Contents/Frameworks/{name}")


class TestOneInstallationDescribedAlike:
    """RF-8, RF-11: the same type, program id and fixed identifiers everywhere."""

    def test_the_ogr_type_on_windows(self):
        iss = (PACKAGING / "windows" / "ogr-slip2d.iss").read_text(encoding="utf-8-sig")
        wxs = (PACKAGING / "windows" / "ogr-slip2d.wxs").read_text(encoding="utf-8")
        assert '#define ProgId "OGRSlip2D.Project"' in iss
        assert r'Subkey: "Software\Classes\.ogr"' in iss
        assert '<ProgId Id="OGRSlip2D.Project"' in wxs and '<Extension Id="ogr">' in wxs
        for text in (iss, wxs):
            assert "ogrdata" not in text and "OGR Data" not in text.replace("OGR Data's", "")
        assert "en.ProjectFileType=OGR Slip2D project" in iss
        assert "es.ProjectFileType=Proyecto de OGR Slip2D" in iss

    def test_the_fixed_identifiers_agree(self):
        build = _build()
        iss = (PACKAGING / "windows" / "ogr-slip2d.iss").read_text(encoding="utf-8-sig")
        check = (PACKAGING / "check_installers.py").read_text(encoding="utf-8")
        inno = re.search(r'#define AppGuid "([0-9A-F-]{36})"', iss).group(1)
        assert f'INNO_GUID = "{{{inno}}}"' in check
        assert re.fullmatch(r"[0-9A-F-]{36}", build.UPGRADE_CODE)
        assert inno != build.UPGRADE_CODE
        # a version's ProductCode is fixed and differs from the next version's
        assert build.product_code("0.1.549") == build.product_code("0.1.549")
        assert build.product_code("0.1.549") != build.product_code("0.1.550")

    def test_the_ogr_type_on_linux(self):
        build = _build()
        desktop = (PACKAGING / "linux" / f"{build.BUNDLE_ID}.desktop").read_text(encoding="utf-8")
        mime = (PACKAGING / "linux" / f"{build.LINUX_NAME}.xml").read_text(encoding="utf-8")
        assert f"MimeType={build.MIME_TYPE};" in desktop
        assert "Exec=ogr-slip2d %f" in desktop and "Icon=ogr-slip2d" in desktop
        assert f'<mime-type type="{build.MIME_TYPE}">' in mime and '<glob pattern="*.ogr"' in mime
        spec = (PACKAGING / "linux" / "ogr-slip2d.spec.in").read_text(encoding="utf-8")
        assert f"/usr/share/applications/{build.BUNDLE_ID}.desktop" in spec
        assert f"/usr/share/mime/packages/{build.LINUX_NAME}.xml" in spec

    def test_the_ogr_type_on_macos(self):
        build = _build()
        spec = (PACKAGING / "ogr-slip2d.spec").read_text(encoding="utf-8")
        assert "ogr_build.UTI" in spec and '"public.filename-extension": ["ogr"]' in spec
        distribution = (PACKAGING / "macos" / "distribution.xml").read_text(encoding="utf-8")
        assert f'<pkg-ref id="{build.BUNDLE_ID}"' in distribution
        uninstall = (PACKAGING / "macos" / "uninstall.sh").read_text(encoding="utf-8")
        assert f"pkgutil --forget {build.BUNDLE_ID}" in uninstall
        assert 'APP="/Applications/OGR Slip2D.app"' in uninstall

    def test_the_desktop_name_is_the_menu_entry(self):
        build = _build()
        main = (REPO / "ogr_gui" / "__main__.py").read_text(encoding="utf-8")
        assert f'app.setDesktopFileName("{build.BUNDLE_ID}")' in main
