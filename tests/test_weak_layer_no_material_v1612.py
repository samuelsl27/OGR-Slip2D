# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D516 (v0.1.612) — the Assign Material dialog accepted with «(none)» does not
say that a material was assigned.

The invariant
-------------
The dialog opens on «(none)» after a weak layer is drawn, and accepting it as
it was said «Weak layer material assigned.» while the layer had none: the one
outcome the prompt exists to avoid. What is protected:

* the status bar says what happened, in both languages: assigned, left with
  no material (and what that means for a weak layer), or taken away;
* an answer that changes nothing is not an undo step;
* both doors behave the same: the prompt after drawing and the tool that
  assigns by clicking, which had the same defect.

Cost: one MainWindow, no analysis.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_W: list = []


def _window():
    """A block with one material, a weak layer and a contact, both bare."""
    from PySide6.QtWidgets import QApplication
    from ogr_core.geometry import (Boundary, BoundaryType as BT, Polyline,
                                   Vertex)
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_gui.main_window import MainWindow

    def add(btype, pts, closed=False):
        b = Boundary(btype=btype, polyline=Polyline(
            vertices=[Vertex(*v) for v in pts], closed=closed))
        p.add_boundary(b)
        return b

    p = Project("D516")
    add(BT.EXTERNAL, [(0, 0), (50, 0), (50, 20), (0, 20)], closed=True)
    weak = add(BT.WEAK_LAYER, [(0, 8), (50, 8)])
    contact = add(BT.MATERIAL, [(0, 14), (50, 14)])
    p.materials = [Material(name="Clay", unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=5.0,
                                                 friction_angle=20.0))]
    if not _W:
        QApplication.instance() or QApplication([])
        _W.append(MainWindow())
    w = _W[0]
    w._attach_project(p)
    w.command_stack.clear()
    w.statusBar().clearMessage()
    return w, weak, contact


@contextmanager
def _answers(material_id, language="en"):
    """The dialog accepted with ``material_id`` chosen, never shown. The
    default is asked of the real dialog, not assumed."""
    import ogr_gui.main_window as mw
    from ogr_gui.i18n import current_language, set_language
    real, before = mw.AssignMaterialDialog, current_language()

    class _Accepted(real):
        def exec(self):
            if material_id != "as it opens":
                self.cbo.setCurrentIndex(self.cbo.findData(material_id))
            return 1

    mw.AssignMaterialDialog = _Accepted
    set_language(language)
    try:
        yield
    finally:
        set_language(before)
        mw.AssignMaterialDialog = real


def _doors(w, boundary):
    """The two ways to the dialog, for a boundary of the model."""
    index = next(i for i, b in enumerate(w.project.boundaries)
                 if b.id == boundary.id)

    def drawn():
        w.PROMPT_ASSIGN_ON_DRAW = True
        try:
            w._maybe_prompt_weak_layer_material(boundary)
        finally:
            w.PROMPT_ASSIGN_ON_DRAW = False
    return {"drawn": drawn, "clicked": lambda: w._do_assign_material(index)}


class TestAWeakLayer:

    def test_accepted_as_it_opens_it_says_it_has_none(self):
        for door in ("drawn", "clicked"):
            w, weak, _c = _window()
            with _answers("as it opens"):
                _doors(w, weak)[door]()
            said = w.statusBar().currentMessage()
            assert "no material" in said and "strength" in said, (door, said)
            assert weak.material_id is None
            assert not w.command_stack.can_undo, door

    def test_in_spanish(self):
        w, weak, _c = _window()
        with _answers(None, "es"):
            _doors(w, weak)["drawn"]()
        said = w.statusBar().currentMessage()
        assert "no tiene material" in said and "asignado" not in said, said

    def test_with_a_material_it_says_assigned_and_is_one_step(self):
        for door in ("drawn", "clicked"):
            w, weak, _c = _window()
            clay = w.project.materials[0].id
            with _answers(clay):
                _doors(w, weak)[door]()
            assert w.statusBar().currentMessage() == \
                "Weak layer material assigned.", door
            assert weak.material_id == clay
            w.act_undo()
            assert w.project.boundaries[1].material_id is None

    def test_taking_it_away_is_a_step_and_is_said(self):
        w, weak, _c = _window()
        weak.material_id = clay = w.project.materials[0].id
        with _answers(None):
            _doors(w, weak)["clicked"]()
        assert "no material" in w.statusBar().currentMessage()
        assert w.project.boundaries[1].material_id is None
        w.act_undo()
        assert w.project.boundaries[1].material_id == clay


class TestAMaterialBoundary:

    def test_the_three_answers(self):
        w, _weak, contact = _window()
        clay = w.project.materials[0].id
        click = _doors(w, contact)["clicked"]
        for answer, said in ((None, "The boundary has no material."),
                             (clay, "Material assigned."),
                             (None, "Material removed from the boundary.")):
            with _answers(answer):
                click()
            assert w.statusBar().currentMessage() == said
            assert w.project.boundaries[2].material_id == answer
