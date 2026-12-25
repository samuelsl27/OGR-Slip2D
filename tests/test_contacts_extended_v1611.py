# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D520 (v0.1.611) — a contact the region builder extends is said.

The invariant
-------------
An end of a material boundary that is inside the model and on no other
boundary is extended in a straight line to the External, so that the contact
cuts. A contact drawn 0.6 m short of another one goes through it and splits
the layer behind, and the program said nothing. The owner's decision: say it,
move no region. OGR Core 0.2.35 finds those ends; here, through this program:

* the premise, with areas worked by hand: the short contact gives four
  regions where the finished one gives three;
* the agent's ``project_validate`` warns, the window's status bar says it
  once, and a new one is said without repeating the one already said;
* *Geometry Cleanup* marks the boundary, which said «no problems», and gives
  where the end is, where it reaches and what it crosses, in both languages;
* the help of the DXF problem does not say that the region will not close.

Cost: region builds of blocks of two contacts and one MainWindow.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_W: list = []

_BLOCK = [(0, 0), (50, 0), (50, 20), (0, 20)]
#: A valley between x = 20 and x = 40, its sides at 45 degrees.
_VALLEY = [(0, 0), (60, 0), (60, 20), (40, 20), (30, 10), (20, 20), (0, 20)]


def _model(external, *contacts):
    """``contacts``: ``(name or None, (x, y), (x, y))`` each."""
    from ogr_core.geometry import Boundary, BoundaryType as BT
    from ogr_core.geometry import Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    p = Project("D520")
    e = Polyline(vertices=[Vertex(*v) for v in external], closed=True)
    e.ensure_ccw()
    p.add_boundary(Boundary(polyline=e, btype=BT.EXTERNAL))
    p.materials = [Material(name="Soil", unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=5.0,
                                                 friction_angle=30.0))]
    for contact in contacts:
        p.add_boundary(_contact(*contact))
    return p


def _contact(name, a, b):
    from ogr_core.geometry import Boundary, BoundaryType as BT
    from ogr_core.geometry import Polyline, Vertex
    kw = {"name": name} if name else {}
    return Boundary(btype=BT.MATERIAL, polyline=Polyline(
        vertices=[Vertex(*a), Vertex(*b)]), **kw)


_WALL = (None, (30, 0), (30, 20))


def _short(x=29.4):
    """«Techo», at y = 8, stops 0.6 m before the vertical contact."""
    return _model(_BLOCK, _WALL, ("Techo", (0, 8), (x, 8)))


def _areas(p):
    from ogr_core.geometry.regions import _ring_centroid
    return sorted(abs(_ring_centroid(r.polygon.vertices)[2])
                  for r in p.resolve_regions())


def _close(got, want):
    return len(got) == len(want) and all(
        abs(g - w) <= 1e-4 * w for g, w in zip(got, want))


def _window(p):
    if not _W:
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from ogr_gui.main_window import MainWindow
        w = MainWindow()
        w.PROMPT_ASSIGN_ON_DRAW = False
        # kept to the end of the process, as every MainWindow of the suite is
        _W.append(w)
    w = _W[0]
    w._attach_project(p)
    w.command_stack.clear()
    w.statusBar().clearMessage()
    w._welds_said = ()
    return w


@contextmanager
def _language(code):
    from ogr_gui.i18n import current_language, set_language
    before = current_language()
    set_language(code)
    try:
        yield
    finally:
        set_language(before)


def _warnings(p):
    from ogr_api import Workspace, call
    ws = Workspace()
    try:
        v = call(ws, "project_validate", project_id=ws.add(p).id)
    finally:
        ws.shutdown()
    return v


def _cleanup(p, language):
    from ogr_core.geometry.cleanup import inspect_boundaries
    from ogr_gui.main_window import MainWindow
    with _language(language):
        return MainWindow._geometry_cleanup_lines(
            inspect_boundaries(p.boundaries), p.boundaries)


class TestThePremise:

    def test_a_short_contact_splits_the_layer_behind(self):
        assert _close(_areas(_short()), [160.0, 240.0, 240.0, 360.0])
        assert _close(_areas(_short(30.0)), [240.0, 360.0, 400.0])


class TestTheAgentIsTold:

    def test_project_validate_warns_and_the_model_still_runs(self):
        v = _warnings(_short())
        codes = [c["code"] for c in v["warning_codes"]]
        assert "rule.contacts_extended_crossing" in codes, codes
        said = [t for t in v["warnings"] if t.startswith("An end of 'Techo'")]
        assert len(said) == 1 and "(29.400, 8.000)" in said[0], v["warnings"]
        assert "at (50.000, 8.000), across Material Boundary #1" in said[0]
        assert v["can_run"], v

    def test_a_contact_that_ends_on_the_other_is_not_named(self):
        codes = [c["code"] for c in _warnings(_short(30.0)).get(
            "warning_codes", [])]
        assert not [c for c in codes if "contacts_extended" in c], codes


class TestTheWindowSaysIt:

    def test_once(self):
        w = _window(_short())
        assert w._say_welded_contacts()
        msg = w.statusBar().currentMessage()
        assert msg.startswith("An end of 'Techo' (Material Boundary #2) is "
                              "at (29.400, 8.000)"), msg
        w.statusBar().clearMessage()
        assert not w._say_welded_contacts()
        assert w.statusBar().currentMessage() == ""

    def test_a_new_one_is_said_alone(self):
        w = _window(_short())
        w._say_welded_contacts()
        w.project.add_boundary(_contact("Base", (0, 3), (10, 3)))
        assert w._say_welded_contacts()
        msg = w.statusBar().currentMessage()
        assert "'Base'" in msg and "'Techo'" not in msg, msg

    def test_again_after_the_model_stopped_having_it(self):
        w = _window(_short())
        w._say_welded_contacts()
        short = w.project.boundaries.pop()
        assert not w._say_welded_contacts()
        w.project.boundaries.append(short)
        assert w._say_welded_contacts()

    def test_nothing_for_a_finished_contact(self):
        w = _window(_short(30.0))
        assert not w._say_welded_contacts()
        assert w.statusBar().currentMessage() == ""


class TestGeometryCleanupListsThem:

    def test_one_end_across_another_contact(self):
        lines = _cleanup(_short(), "es")
        assert lines[6:] == [
            "  [2] Contorno de material «Techo»: 2 vértices — un extremo se "
            "prolonga, ver abajo",
            "",
            "Extremos dentro del modelo y sin tocar ningún otro contorno. "
            "Las regiones se forman prolongándolos en línea recta hasta el "
            "contorno exterior:",
            "  [2] de (29.400, 8.000) a (50.000, 8.000), a través de [1]",
        ], lines
        lines = _cleanup(_short(), "en")
        assert lines[-1] == ("  [2] from (29.400, 8.000) to (50.000, 8.000), "
                             "across [1]"), lines

    def test_both_ends_of_the_contact_of_the_ficha(self):
        lines = _cleanup(_model(_BLOCK, (None, (2, 5), (48, 5))), "es")
        assert lines[5].endswith("— los dos extremos se prolongan, ver "
                                 "abajo"), lines
        assert sorted(lines[-2:]) == [
            "  [1] de (2.000, 5.000) a (0.000, 5.000)",
            "  [1] de (48.000, 5.000) a (50.000, 5.000)"], lines

    def test_a_line_that_enters_the_model_again(self):
        """At y = 14 the side of the valley, y = 40 - x, is at x = 26."""
        lines = _cleanup(_model(_VALLEY, (None, (0, 14), (10, 14))), "es")
        assert lines[-1] == ("  [1] de (10.000, 14.000) a (26.000, 14.000), "
                             "y más allá, donde la línea vuelve a entrar en "
                             "el modelo"), lines

    def test_nothing_new_without_one(self):
        lines = _cleanup(_short(30.0), "es")
        assert len(lines) == 7 and lines[-1].endswith("— sin problemas"), \
            lines


class TestTheHelpOfTheDxfProblem:

    def test_it_says_what_the_builder_does(self):
        from ogr_gui.dialogs import dxf_problems_panel as panel
        from ogr_gui.i18n import tr
        found = [v for v in vars(panel).values()
                 if isinstance(v, dict) and isinstance(
                     v.get("dangling_end"), tuple)]
        assert len(found) == 1
        text = found[0]["dangling_end"][1]
        assert "will not close" not in text and "extended" in text, text
        with _language("es"):
            assert "prolongándolo en línea recta" in tr(text)
