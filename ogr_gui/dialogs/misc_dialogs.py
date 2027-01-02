# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The About dialog.

The About dialog reads the software identity from a central config so
that renaming or re-branding the product is a one-file change, as
requested in the spec.

Author: Samuel Sáez López
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QTextBrowser,
    QVBoxLayout,
)

from ogr_gui.i18n import tr

SOFTWARE_NAME = "OGR Slip2D"
SUITE_NAME = "OpenGeoRock Suite (OGR)"
# v0.1.59 — the version is read from the SOURCE TREE first and from the
# installed metadata only as a fallback.
#
# The order matters. An editable install freezes its metadata at install
# time, so a developer who bumps pyproject.toml and forgets to reinstall
# would see the OLD number in the About dialog — which is exactly the
# place someone checks which build they are running. Reading the tree
# first means the answer always matches the code being edited; for a
# proper wheel there is no adjacent pyproject.toml and the metadata takes
# over.
import re as _re
from pathlib import Path as _Path

VERSION = "unknown"
try:
    _toml = (_Path(__file__).resolve().parents[2]
             / "pyproject.toml").read_text(encoding="utf-8")
    VERSION = _re.search(r'version\s*=\s*"([^"]+)"', _toml).group(1)
except Exception:  # noqa: BLE001
    try:
        from importlib.metadata import version as _pkg_version
        VERSION = _pkg_version("ogr-slip2d")
    except Exception:  # noqa: BLE001
        VERSION = "unknown"
BUILD_DATE = "2026-08"
# v0.1.473 (spec 010) -- the core is OGR-Core's since this version, with its
# own series (the one pyproject.toml pins): a report that quotes the
# program's version alone does not say which core computed it.
try:
    from ogr_core import __version__ as CORE_VERSION
except Exception:  # noqa: BLE001
    CORE_VERSION = "unknown"
# v0.1.654 (spec 014) -- and so are the pieces of the interface, OGR-GUI's
try:
    from ogr_ui import __version__ as UI_VERSION
except Exception:  # noqa: BLE001
    UI_VERSION = "unknown"
COPYRIGHT = "© 2026 Samuel Sáez López"
AUTHOR = "Samuel Sáez López"
WEBSITE = "https://opengeorock.org"
LICENSE = "AGPL-3.0-or-later"


# ----------------------------------------------------------------------
class AboutDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("About OGR Slip2D"))
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)

        title = QLabel(f"<h2>{SOFTWARE_NAME}</h2>")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel(f"<i>{SUITE_NAME}</i>")
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)

        info = QTextBrowser()
        info.setOpenExternalLinks(True)
        info.setHtml(
            tr("\n            <table>\n            <tr><td><b>Version:</b></td><td>{0}</td></tr>\n            <tr><td><b>Core:</b></td><td>ogr-core {9}</td></tr>\n            <tr><td><b>Interface:</b></td><td>ogr-gui {10}</td></tr>\n            <tr><td><b>Build:</b></td><td>{1}</td></tr>\n            <tr><td><b>License:</b></td><td>{2}</td></tr>\n            <tr><td><b>Developer:</b></td><td>{3}</td></tr>\n            <tr><td><b>Website:</b></td><td><a href='{4}'>{5}</a></td></tr>\n            </table>\n            <hr>\n            <p><b>{6}</b> is an open-source 2D slope-stability\n            analysis tool based on the Limit Equilibrium Method (LEM).\n            It is part of the <b>{7}</b>, a modular family of\n            geotechnical analysis programs developed as part of a PhD\n            research project.</p>\n            <p>{8}, released under the <b>GNU Affero General\n            Public License v3.0 or later</b>.</p>\n            <p>You may use this software freely, including for commercial\n            engineering work. If you modify it and let others use your\n            version remotely over a network, you must offer them its\n            source. There is no warranty of any kind: results must be\n            checked against independent calculations before being relied\n            on.</p>\n            ").format(VERSION, BUILD_DATE, LICENSE, AUTHOR, WEBSITE, WEBSITE, SOFTWARE_NAME, SUITE_NAME, COPYRIGHT, CORE_VERSION, UI_VERSION)
        )
        layout.addWidget(info)

        btn = QDialogButtonBox(QDialogButtonBox.Close)
        btn.rejected.connect(self.reject)
        btn.accepted.connect(self.accept)
        layout.addWidget(btn)
