# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
No institution in the program or its installers (the owner's decision,
2026-12-25): the university is only where the author does the doctorate.

About had a row «Institution» and said the suite came from a research
project at the university, and the installers gave «(UPCT)» with the
publisher. The invariants: neither About, in both languages, nor what an
installer shows names it, and the three publishers are the author.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_PACKAGING = Path(__file__).resolve().parent.parent / "packaging"


def _names_it(text: str) -> bool:
    return "UPCT" in text or "Cartagena" in text


class TestNoInstitution:

    def test_about_in_both_languages(self):
        from PySide6.QtWidgets import QApplication, QTextBrowser

        import ogr_core
        from ogr_gui.dialogs import misc_dialogs as md
        from ogr_gui.i18n import current_language, set_language
        QApplication.instance() or QApplication([])
        before = current_language()
        try:
            for lang, row in (("en", "Institution"), ("es", "Institución")):
                set_language(lang)
                dlg = md.AboutDialog(None)
                text = dlg.findChild(QTextBrowser).toPlainText()
                dlg.deleteLater()
                assert not _names_it(text) and row not in text, text
                # every place of the text got its own value
                assert not re.search(r"\{\d+\}", text), text
                for value in (md.VERSION, md.LICENSE, md.AUTHOR, md.WEBSITE,
                              md.SUITE_NAME, md.COPYRIGHT,
                              f"ogr-core {ogr_core.__version__}"):
                    assert value in text, (lang, value)
        finally:
            set_language(before)

    def test_what_the_installers_show(self):
        windows = _PACKAGING / "windows"
        found = [
            re.search(r'^PUBLISHER = "(.*)"$', (_PACKAGING / "build.py")
                      .read_text(encoding="utf-8"), re.M).group(1),
            re.search(r"^AppPublisher=(.*)$", (windows / "ogr-slip2d.iss")
                      .read_text(encoding="utf-8"), re.M).group(1),
            re.search(r'Manufacturer="(.*)"', (windows / "ogr-slip2d.wxs")
                      .read_text(encoding="utf-8")).group(1)]
        assert found == ["Samuel Sáez López"] * 3, found
        for path in (_PACKAGING / "README.txt",
                     _PACKAGING / "macos" / "welcome.html"):
            assert not _names_it(path.read_text(encoding="utf-8")), path
