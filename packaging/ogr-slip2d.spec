# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
# PyInstaller spec of OGR Slip2D (spec 011). Run it through packaging/build.py,
# which sets OGR_SLIP2D_ICON and checks the result. One folder (onedir): Qt and
# PySide6 stay as separate, replaceable shared libraries (LGPL-3). Calqued on
# OGR Data's (its spec 043).
# -*- mode: python -*-

import importlib.util
import os
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location("ogr_slip2d_build", Path(SPECPATH) / "build.py")
ogr_build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ogr_build)

ROOT = ogr_build.ROOT
NAME = ogr_build.exe_name()
ICON = os.environ.get("OGR_SLIP2D_ICON") or None
VERSION = ogr_build.version()

# Never imported by the window: the MCP server and the command line are
# installed with pip (spec 011, out of scope), and the rest are libraries
# some hooks drag in.
EXCLUDES = ["tkinter", "mcp", "ogr_mcp", "ogr_cli", "pytest", "IPython", "PyQt5", "PyQt6", "PySide2",
            "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
            "PySide6.QtQuick", "PySide6.QtQml", "PySide6.Qt3DCore", "PySide6.QtMultimedia",
            "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtGraphs"]

a = Analysis(
    [str(Path(SPECPATH) / "launcher.py")],
    pathex=[str(ROOT)],
    datas=[(str(path), folder) for path, folder in ogr_build.package_data_files()],
    # imported by name at run time, never by a static import the analysis sees
    hiddenimports=["ogr_gui.selftest", "ogr_api.jobs.worker"],
    excludes=EXCLUDES,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=NAME, console=False, icon=ICON,
          upx=False, debug=False, strip=False)
coll = COLLECT(exe, a.binaries, a.datas, name=NAME, upx=False, strip=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{ogr_build.APP_NAME}.app",
        icon=ICON,
        bundle_identifier=ogr_build.BUNDLE_ID,
        version=VERSION,
        info_plist={
            "CFBundleShortVersionString": VERSION,
            "LSMinimumSystemVersion": ogr_build.MACOS_MINIMUM,
            "NSHighResolutionCapable": True,
            "NSHumanReadableCopyright": "© 2026 Samuel Sáez López — AGPL-3.0-or-later",
            # spec 011 RF-8: .ogr opens with the program, with its icon
            "CFBundleDocumentTypes": [{
                "CFBundleTypeName": "OGR Slip2D project",
                "CFBundleTypeRole": "Editor",
                "LSHandlerRank": "Owner",
                "CFBundleTypeIconFile": "ogr-slip2d.icns",
                "LSItemContentTypes": [ogr_build.UTI],
            }],
            "UTExportedTypeDeclarations": [{
                "UTTypeIdentifier": ogr_build.UTI,
                "UTTypeDescription": "OGR Slip2D project",
                "UTTypeConformsTo": ["public.json", "public.data"],
                "UTTypeIconFile": "ogr-slip2d.icns",
                "UTTypeTagSpecification": {"public.filename-extension": ["ogr"]},
            }],
        },
    )
