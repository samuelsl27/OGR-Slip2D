# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""Self-test of an installed or frozen OGR Slip2D (v0.1.549, spec 011 RF-9).

    ogr-slip2d --self-test REPORT.json      (or: python -m ogr_gui --self-test ...)

Without a screen, it checks what a frozen executable can lose on the way,
and the one thing it must never lose, the number:

* ``acads``: ACADS problem 1(a), Giam & Donald (1989), searched with the
  grid of the problem statement and Bishop's simplified method. The mean of
  the 33 programs that solved it is FoS = 0.991; the check asks 1 %. The
  grid is large enough to open the process pool, so a frozen executable
  that cannot start its workers fails here, not in the user's first run;
* ``icons``: every file of the program icon (v0.1.547) and the theme icons
  the toolbar draws from its icon font;
* ``libraries``: each library the program writes or draws with does its
  smallest job (a PNG, a PDF, a DXF, an HDF5 file, an SVG) in memory, because a
  freeze drops data files and plugins without a word at import time;
* ``window``: Qt's Spanish catalogue loads, the program's own Spanish
  answers, and the main window opens and closes without its agent bridge.

It writes a JSON report and returns 0 when every check passes, 1 when one
fails. The settings go to a temporary folder (``OGR_SETTINGS_DIR``), so the
user's are not touched. Same arrangement as OGR Data's (its spec 043).
"""
from __future__ import annotations

import json
import os
import platform
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Callable

#: ACADS 1(a): the mean of the 33 programs (Giam & Donald 1989), and the
#: tolerance the self-test asks of it.
ACADS_MEAN = 0.991
ACADS_TOL = 0.01


def acads_1a_project():
    """ACADS problem 1(a), from the text of the statement: base at 20,
    crest at 35, face from (30, 25) to (50, 35); gamma 20 kN/m3, c 3 kPa,
    phi 19.6 deg (the model of ``tests/test_acads_validation_v178.py``)."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project

    ext = Polyline(vertices=[
        Vertex(20, 20), Vertex(70, 20), Vertex(70, 35),
        Vertex(50, 35), Vertex(30, 25), Vertex(20, 25),
    ], closed=True)
    ext.ensure_ccw()
    p = Project("ACADS 1(a)")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(
        name="Soil", unit_weight=20.0,
        strength=MohrCoulomb(cohesion=3.0, friction_angle=19.6))]
    return p


def _check_acads() -> str:
    from ogr_slip2d import BishopSimplified
    from ogr_slip2d.search import GridSearch

    # the grid of the statement: 20 x 20 intervals, 11 radii per centre
    result = GridSearch(
        method=BishopSimplified(), grid_x=(22.8, 43.7), grid_y=(42.3, 62.6),
        grid_nx=21, grid_ny=21, radius_increment=11, min_radius=3.0,
        num_slices=25, min_area=0.5).run(acads_1a_project())
    fos = result.critical.fos
    err = abs(fos - ACADS_MEAN) / ACADS_MEAN
    if err > ACADS_TOL:
        raise AssertionError(
            f"Bishop FoS = {fos:.4f}, {err * 100:.2f} % from the published "
            f"mean {ACADS_MEAN} (allowed {ACADS_TOL * 100:.0f} %)")
    return f"Bishop FoS = {fos:.4f} ({err * 100:.2f} % from {ACADS_MEAN})"


def _check_icons() -> str:
    from .resources.app_icon import ICO_FILE, SIZES, SVG_FILE, app_icon, icon_file

    files = [icon_file(s) for s in SIZES] + [ICO_FILE, SVG_FILE]
    missing = [str(f) for f in files if not Path(f).is_file()]
    if missing:
        raise AssertionError("missing: " + ", ".join(missing))
    if app_icon().isNull():
        raise AssertionError("the program icon does not load")
    # the toolbar draws from qtawesome's icon fonts, data files of their
    # own. Asked of qtawesome itself: ``resources.icons.icon`` falls back
    # to an empty icon on purpose, which would hide a lost font here
    import qtawesome as qta
    if qta.icon("fa6s.folder-open").isNull():
        raise AssertionError("the toolbar's icon font does not load")
    return f"{len(files)} files and the toolbar's icon font"


def _check_libraries() -> str:
    import io

    done = []
    # a bare Figure draws with Agg whatever the backend: choosing one with
    # matplotlib.use() would change it for the rest of the process
    from matplotlib.figure import Figure
    fig = Figure(figsize=(1, 1))
    fig.add_subplot().plot([0, 1], [0, 1])
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    done.append("matplotlib")

    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 72, "OGR Slip2D")
    c.save()
    done.append("reportlab")

    import ezdxf
    doc = ezdxf.new()
    doc.modelspace().add_line((0, 0), (1, 1))
    doc.write(io.StringIO())
    done.append("ezdxf")

    import h5py
    import numpy as np
    with h5py.File(io.BytesIO(), "w") as f:
        f["x"] = np.arange(3.0)
    done.append("h5py")

    # v0.1.638 (D562) -- Copy Image and Export Image write SVG with it
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QPainter
    from PySide6.QtSvg import QSvgGenerator
    data = QBuffer()
    data.open(QIODevice.OpenModeFlag.WriteOnly)
    svg = QSvgGenerator()
    svg.setOutputDevice(data)
    painter = QPainter(svg)
    painter.drawLine(0, 0, 10, 10)
    painter.end()
    if b"<svg" not in bytes(data.data()):
        raise AssertionError("QtSvg writes no SVG")
    done.append("QtSvg")

    from shapely.geometry import Polygon
    if abs(Polygon([(0, 0), (1, 0), (1, 1)]).area - 0.5) > 1e-12:
        raise AssertionError("shapely gives a wrong area")
    done.append("shapely")
    return ", ".join(done)


def _check_window() -> str:
    from PySide6.QtCore import QLibraryInfo, QTranslator
    from PySide6.QtWidgets import QApplication

    from .i18n import current_language, set_language, tr

    folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if not QTranslator().load("qtbase_es", folder):
        raise AssertionError(f"Qt's Spanish catalogue qtbase_es is not in {folder}")
    before = current_language()
    try:
        set_language("es")
        if tr("Open Project...") == "Open Project...":
            raise AssertionError("the program's Spanish texts are missing")
    finally:
        set_language(before)

    from .__main__ import start_window
    window = start_window(agent_bridge=False)
    try:
        QApplication.processEvents()
        title = window.windowTitle()
    finally:
        window.close()
        window.deleteLater()
        QApplication.processEvents()
    return title


CHECKS: tuple[tuple[str, Callable[[], str]], ...] = (
    ("acads", _check_acads), ("icons", _check_icons),
    ("libraries", _check_libraries), ("window", _check_window),
)


def run_self_test(report_path, isolate_settings: bool = True) -> int:
    """Run every check, write the JSON report to ``report_path`` and
    return 0 (all pass) or 1."""
    from PySide6.QtWidgets import QApplication

    from . import __version__

    if isolate_settings:
        os.environ["OGR_SETTINGS_DIR"] = tempfile.mkdtemp(
            prefix="ogr-slip2d-self-test-")
    _app = QApplication.instance() or QApplication([sys.argv[0]])  # noqa: F841
    checks = []
    for name, check in CHECKS:
        try:
            checks.append({"name": name, "ok": True, "detail": check()})
        except Exception as exc:  # noqa: BLE001 - one failed check must not hide the others
            # the last line of the traceback is the exception and its text
            text = traceback.format_exc()
            checks.append({"name": name, "ok": False,
                           "detail": text.strip().splitlines()[-1],
                           "traceback": text})
    report = {
        "ok": all(c["ok"] for c in checks),
        "version": __version__,
        "frozen": bool(getattr(sys, "frozen", False)),
        "executable": sys.executable,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "checks": checks,
    }
    Path(report_path).write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0 if report["ok"] else 1


def self_test_main(report_path: str) -> int:
    """Entry point of ``--self-test``: no screen, isolated settings, one
    line on stdout when there is one."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    code = run_self_test(report_path)
    if sys.stdout is not None:  # a windowed executable has no console
        print(f"OGR Slip2D self-test: {'passed' if code == 0 else 'FAILED'} "
              f"({report_path})")
    return code
