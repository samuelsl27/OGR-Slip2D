# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.600 (D510, with ogr-core 0.2.34) -- undoing one step does not break the
undo of the steps before it.

Undoing a dialog's or an agent's step used to swap every boundary for a copy;
the step «Add Material Boundary» before it no longer found its own, left the
stack, was said as «Undone» and the boundary stayed. The core tests its
commands; these protect what this program does with them:

* in the window, a boundary, a setting and Undo twice give back the model;
* the same after an agent's script that fails;
* a step that did not find what it had to take away is not said as undone, by
  the window or to the agent.
"""
from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

_WINDOW: list = []


@contextmanager
def _language(code):
    from ogr_gui.i18n import current_language, set_language
    before = current_language()
    set_language(code)
    try:
        yield
    finally:
        set_language(before)


def _window():
    if not _WINDOW:
        from ogr_gui.main_window import MainWindow
        QApplication.instance() or QApplication([])
        w = MainWindow()
        w.project.is_dirty = False
        w.act_load_demo()
        w.project.is_dirty = False
        _WINDOW.append(w)
    return _WINDOW[0]


def _add():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.project.commands import AddBoundaryCommand
    return AddBoundaryCommand(Boundary(
        polyline=Polyline([Vertex(0, 5), Vertex(50, 5)], closed=False),
        btype=BoundaryType.MATERIAL))


def _state(project):
    return json.dumps(project.to_dict(), sort_keys=True, default=str)


class TestTheWindow:

    def test_a_boundary_a_setting_and_two_undos(self):
        w = _window()
        w.command_stack.clear()
        before, objects = _state(w.project), list(w.project.boundaries)
        w.command_stack.do(w.project, _add())
        after_one = _state(w.project)

        def setting():
            w.project.settings.methods.num_slices += 1
        w._model_step("Change settings", setting)
        after_two = _state(w.project)
        assert after_two != after_one
        w.act_undo()
        assert _state(w.project) == after_one
        w.act_undo()
        assert _state(w.project) == before
        assert all(a is b for a, b in zip(w.project.boundaries, objects))
        w.act_redo()
        w.act_redo()
        assert _state(w.project) == after_two
        w.act_undo()
        w.act_undo()
        assert _state(w.project) == before
        w.project.is_dirty = False

    def test_a_step_that_found_nothing_is_not_said_as_undone(self):
        w = _window()
        w.command_stack.clear()
        cmd = _add()
        w.command_stack.do(w.project, cmd)
        w.project.remove_boundary(cmd.boundary)     # with no step of its own
        with _language("es"):
            w.act_undo()
            said = w.ogr_status.currentMessage()
        assert "Deshecho" not in said, said
        assert said.endswith("lo que había que quitar no estaba en el "
                             "modelo."), said
        # and one that did is
        w.command_stack.do(w.project, _add())
        with _language("es"):
            w.act_undo()
            assert w.ogr_status.currentMessage().startswith("Deshecho: ")
        w.command_stack.clear()
        w.project.is_dirty = False


class TestTheAgent:

    def _model(self):
        from ogr_api import Workspace, call
        ws = Workspace()
        pid = call(ws, "project_new", name="Undo")["project_id"]
        call(ws, "model_define", project_id=pid, spec={
            "external": [[0, 0], [50, 0], [50, 10], [0, 10]],
            "materials": [{"name": "Soil", "unit_weight": 20.0, "strength": {
                "model": "mohr_coulomb",
                "params": {"cohesion": 3.0, "friction_angle": 20.0}},
                "at": [5, 5]}]})
        return ws, pid, ws.get(pid)

    def test_a_script_that_fails_between_them(self):
        from ogr_api import call
        ws, pid, handle = self._model()
        before = _state(handle.project)
        handle.stack.do(handle.project, _add())
        failed = False
        try:
            out = call(ws, "python_exec", project_id=pid,
                       code="project.boundaries[0].points")
            failed = bool(out.get("rolled_back"))
        except Exception:  # noqa: BLE001 -- how it says so is not the point
            failed = True
        assert failed
        out = call(ws, "project_history", project_id=pid, action="undo")
        assert len(out["done"]) == 1 and "not_found" not in out
        assert _state(handle.project) == before

    def test_the_agent_is_told_what_was_not_found(self):
        from ogr_api import call
        ws, pid, handle = self._model()
        cmd = _add()
        handle.stack.do(handle.project, cmd)
        handle.project.remove_boundary(cmd.boundary)
        out = call(ws, "project_history", project_id=pid, action="undo")
        assert out["not_found"] == out["done"] and len(out["done"]) == 1
