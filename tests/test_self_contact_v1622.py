# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
D526 (v0.1.622) — a boundary that crosses, touches or folds back on itself.

The invariant
-------------
The core has one rule (``polyline_refusal``, OGR Core 0.2.36) and the owner
decided what it does (2026-12-25): such a boundary does not enter the model,
and a file that already has one opens and says so. So

* EVERY door that adds or edits a boundary refuses it, says WHERE and leaves
  the model and the undo history as they were. The agent asked for a clean
  crossing alone; the window's drawing and its vertex tools asked nothing, not
  even that;
* a saved boundary like that can be mended one vertex at a time: an edit is
  refused only when the boundary was clean before it;
* a contact drawn back to its first vertex is a lens, stored closed. It was
  open, and split the soil around it: the areas are worked by hand.

Cost: one MainWindow, one DXF and region builds of a few polygons.
"""
from __future__ import annotations

import os
import tempfile
from contextlib import contextmanager
from copy import deepcopy

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_W: list = []

#: An External per way of meeting itself, with what it does and where.
_BAD = {
    "crossing": ([(0, 0), (10, 10), (10, 0), (0, 10)], "crosses", (5, 5)),
    # the ground of the ficha, 25 m wide and taken for 40
    "fold": ([(0, 0), (40, 0), (25, 0), (15, 10), (0, 10)],
             "touches", (40, 0)),
    "lobes": ([(0, 0), (5, 5), (10, 0), (10, 10), (5, 5), (0, 10)],
              "touches", (5, 5)),
    "vertex on a side": ([(0, 0), (10, 0), (10, 10), (5, 0), (0, 10)],
                         "touches", (5, 0)),
}
_SAYS = {"crosses": "crosses itself at (%.3f, %.3f).",
         "touches": "touches itself or folds back on itself at "
                    "(%.3f, %.3f)."}
_SQUARE = [(0, 0), (50, 0), (50, 20), (0, 20)]


def _boundary(pts, kind="EXTERNAL", closed=True):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    return Boundary(btype=BoundaryType[kind], polyline=Polyline(
        vertices=[Vertex(*p) for p in pts], closed=closed))


def _project(*boundaries):
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    p = Project("D526")
    p.materials = [Material(name="Soil", unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=5.0,
                                                 friction_angle=30.0))]
    for b in boundaries:
        p.add_boundary(b)
    return p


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


@contextmanager
def _workspace(project=None):
    from ogr_api import Workspace, call
    ws = Workspace()
    try:
        pid = (ws.add(project).id if project is not None
               else call(ws, "project_new")["project_id"])
        yield lambda name, /, **kw: call(ws, name, project_id=pid, **kw)
    finally:
        ws.shutdown()


def _refused(run, name, /, **kw):
    from ogr_api.errors import OgrApiError
    try:
        run(name, **kw)
    except OgrApiError as exc:
        return str(exc)
    raise AssertionError(f"{name} was not refused")


def _message(w):
    return w.statusBar().currentMessage()


def _draw(w, mode, pts):
    from ogr_gui.canvas.tool_mode import ToolMode
    w.canvas.set_tool_mode(ToolMode[mode])
    w.canvas._draw_points = [tuple(float(c) for c in p) for p in pts]
    w.canvas._finish_drawing()


def _stop_drawing(w):
    from ogr_gui.canvas.tool_mode import ToolMode
    w.canvas._cancel_drawing()
    w.canvas.set_tool_mode(ToolMode.SELECT)


def _areas(p):
    return sorted(round(r.area, 3) for r in p.resolve_regions())


class TestTheWindowDrawing:

    def test_each_is_refused_with_its_point_and_the_drawing_stays(self):
        for name, (pts, kind, at) in _BAD.items():
            w = _window(_project())
            _draw(w, "DRAW_EXTERNAL", pts)
            try:
                assert w.project.boundaries == [], name
                assert not w.command_stack.can_undo, name
                msg = _message(w)
                assert msg.startswith("External Boundary " + _SAYS[kind]
                                      % at), (name, msg)
                assert "Undo last vertex" in msg, msg
                assert len(w.canvas._draw_points) == len(pts), name
            finally:
                _stop_drawing(w)

    def test_taking_back_the_vertex_lets_it_in(self):
        w = _window(_project())
        _draw(w, "DRAW_EXTERNAL", [(0, 0), (10, 0), (10, 10), (0, 10),
                                   (5, 0)])
        assert w.project.boundaries == []
        w.canvas._undo_last_point()
        w.canvas._finish_drawing()
        assert _areas(w.project) == [100.0]

    def test_an_open_line_of_three_vertices(self):
        w = _window(_project())
        _draw(w, "DRAW_WATER_TABLE", [(0, 5), (20, 5), (10, 5)])
        try:
            assert w.project.boundaries == []
            assert "(20.000, 5.000)" in _message(w), _message(w)
        finally:
            _stop_drawing(w)

    def test_in_spanish(self):
        with _language("es"):
            w = _window(_project())
            _draw(w, "DRAW_EXTERNAL", _BAD["fold"][0])
            try:
                assert _message(w).startswith(
                    "Contorno exterior: la línea se toca o vuelve sobre sí "
                    "misma en (40.000, 0.000)."), _message(w)
            finally:
                _stop_drawing(w)

    def test_what_is_valid_still_enters(self):
        """A vertex 1 mm from a side, and a double click."""
        for pts in ([(0, 0), (10, 0), (10, 10), (5, 0.001), (0, 10)],
                    [(0, 0), (10, 0), (10, 0), (10, 10), (0, 10)]):
            w = _window(_project())
            _draw(w, "DRAW_EXTERNAL", pts)
            assert len(w.project.boundaries) == 1, _message(w)


class TestALensDrawnInTheWindow:

    _LENS = [(10, 5), (20, 2), (30, 5), (20, 8)]       # 20 x 6 / 2 = 60 m2

    def test_back_to_its_first_vertex_it_is_closed(self):
        w = _window(_project(_boundary(_SQUARE)))
        _draw(w, "DRAW_MATERIAL", self._LENS + self._LENS[:1])
        lens = w.project.boundaries[-1]
        assert lens.polyline.closed and len(lens.polyline.vertices) == 4
        # 1000 - 60 around it, in ONE region
        assert _areas(w.project) == [60.0, 940.0]

    def test_a_contact_that_does_not_return_stays_open(self):
        w = _window(_project(_boundary(_SQUARE)))
        _draw(w, "DRAW_MATERIAL", [(0, 5), (25, 6), (50, 5)])
        assert not w.project.boundaries[-1].polyline.closed

    def test_there_and_back_is_no_lens(self):
        w = _window(_project(_boundary(_SQUARE)))
        _draw(w, "DRAW_MATERIAL", [(10, 5), (30, 5), (10, 5)])
        try:
            assert len(w.project.boundaries) == 1
        finally:
            _stop_drawing(w)


#: An L: moving, adding or taking away one vertex makes it meet itself.
_ELL = [(0, 0), (20, 0), (20, 10), (10, 10), (10, 20), (0, 20)]


class TestTheWindowEdits:

    def _unchanged(self, w, before, *said):
        assert w.project.boundaries[0].to_dict() == before.to_dict()
        assert not w.command_stack.can_undo
        # and the canvas shows it, not the draft of the drag
        from ogr_gui.canvas.graphics_items import BoundaryItem
        shown = [i.boundary for i in w.canvas.scene().items()
                 if isinstance(i, BoundaryItem)]
        assert [b.to_dict() for b in shown] == [before.to_dict()]
        msg = _message(w)
        assert msg.endswith("The boundary was not changed."), msg
        for s in said:
            assert s in msg, msg

    def _drag(self, w, vi, x, y):
        before = deepcopy(w.project.boundaries[0])
        w._on_vertex_moved(0, vi, x, y)
        w._on_vertex_drag_finished(0, deepcopy(before))
        return before

    def test_a_vertex_dragged_onto_another(self):
        w = _window(_project(_boundary(_ELL)))
        before = self._drag(w, 3, 0.0, 0.0)
        self._unchanged(w, before, "touch itself or fold back on itself.",
                        "(0.000, 0.000)")

    def test_a_vertex_dragged_across_a_side(self):
        w = _window(_project(_boundary(_ELL)))
        before = self._drag(w, 3, 5.0, -5.0)
        self._unchanged(w, before, "cross itself. It is at (")

    def test_a_vertex_dragged_where_it_fits(self):
        w = _window(_project(_boundary(_ELL)))
        self._drag(w, 3, 12.0, 12.0)
        assert w.command_stack.can_undo
        assert w.project.boundaries[0].polyline.vertices[3].x == 12.0

    def test_a_vertex_inserted(self):
        w = _window(_project(_boundary(_ELL)))
        before = deepcopy(w.project.boundaries[0])
        w._on_vertex_inserted(0, 0, 10.0, 10.0)
        self._unchanged(w, before, "(10.000, 10.000)")

    def test_a_vertex_deleted(self):
        """Without (10, -5) the base goes straight from (0, 0) to (20, 0),
        above the tip of the notch at (10, -2)."""
        ring = [(0, 0), (10, -5), (20, 0), (20, 10), (10, -2), (0, 10)]
        w = _window(_project(_boundary(ring)))
        before = deepcopy(w.project.boundaries[0])
        w._on_vertex_deleted(0, 1)
        self._unchanged(w, before, "cross itself.")

    def test_the_coordinates_dialog_says_it_and_keeps_the_table(self):
        from ogr_gui.dialogs import EditCoordinatesDialog
        w = _window(_project(_boundary(_ELL)))
        dlg = EditCoordinatesDialog(w.project.boundaries[0], w)
        try:
            assert dlg.lbl_refused.isHidden()
            dlg.table.item(3, 0).setText("0")
            dlg.table.item(3, 1).setText("0")
            dlg._accept()
            assert dlg.result_boundary() is None
            assert not dlg.lbl_refused.isHidden()
            assert "(0.000, 0.000)" in dlg.lbl_refused.text()
            dlg.table.item(3, 0).setText("12")
            dlg.table.item(3, 1).setText("12")
            dlg._accept()
            assert dlg.result_boundary().polyline.vertices[3].x == 12.0
        finally:
            dlg.deleteLater()

    def test_an_offset_that_crosses_itself(self):
        """A slot 2 m wide closes when the ground grows 1.5 m."""
        from ogr_gui import main_window as mw

        class _Offset:
            def __init__(self, *_a):
                pass

            def exec(self):
                return True

            def distance(self):
                return 1.5
        slot = [(0, 0), (20, 0), (20, 10), (11, 10), (11, 4), (9, 4),
                (9, 10), (0, 10)]
        w = _window(_project(_boundary(slot)))
        before = deepcopy(w.project.boundaries[0])
        kept = mw.ExpandShrinkDialog
        mw.ExpandShrinkDialog = _Offset
        try:
            w._expand_shrink_numeric(0)
        finally:
            mw.ExpandShrinkDialog = kept
        self._unchanged(w, before, "The result ")


class TestABoundaryThatIsAlreadyLikeThat:

    #: Two folds along the base and the top.
    _TWO = [(0, 0), (40, 0), (25, 0), (25, 10), (40, 10), (0, 10)]

    def _saved(self, tmp, pts):
        path = os.path.join(tmp, "old.ogr")
        _project(_boundary(pts)).save(path)
        return path

    def test_the_window_opens_it_and_says_so_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = _window(_project())
            w._open_path(self._saved(tmp, _BAD["fold"][0]))
            assert len(w.project.boundaries) == 1
            msg = _message(w)
            assert "External Boundary " + _SAYS["touches"] % (40, 0) in msg
            assert "no regions" not in msg, msg
            w.statusBar().clearMessage()
            assert not w._say_welded_contacts(), _message(w)

    def test_one_that_leaves_no_regions_says_that_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._saved(tmp, _BAD["lobes"][0])
            with _language("es"):
                w = _window(_project())
                w._open_path(path)
                msg = _message(w)
        assert w.project.resolve_regions() == []
        assert msg.startswith("Contorno exterior: la línea se toca o vuelve "
                              "sobre sí misma en (5.000, 5.000). Con él, el "
                              "modelo no tiene regiones"), msg

    def test_the_agent_opens_it_and_is_told(self):
        from ogr_api import Workspace, call
        ws = Workspace()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                out = call(ws, "project_open",
                           path=self._saved(tmp, _BAD["lobes"][0]))
            finally:
                ws.shutdown()
        notes = out["summary"]["status"]["model_notes"]
        said = [n for n in notes if _SAYS["touches"] % (5, 5) in n]
        assert len(said) == 1 and "no regions" in said[0], notes

    def test_it_is_mended_one_vertex_at_a_time(self):
        w = _window(_project(_boundary(self._TWO)))
        w._on_vertex_deleted(0, 1)                      # (40, 0)
        assert w.command_stack.can_undo, _message(w)
        assert len(w._self_contact_notes()) == 1
        w._on_vertex_deleted(0, 3)                      # (40, 10)
        assert w._self_contact_notes() == []
        assert _areas(w.project) == [250.0]

    def test_by_the_agent_too_which_is_told_what_is_left(self):
        with _workspace(_project(_boundary(self._TWO))) as run:
            bid = run("project_summary")["boundaries"][0]["id"]
            out = run("boundary_edit", boundary=bid, op="delete_vertex",
                      index=1)
            assert any("touches itself" in n for n in out["notes"]), out
            out = run("boundary_edit", boundary=bid, op="delete_vertex",
                      index=3)
            assert out["notes"] == [], out


class TestTheAgentsDoors:

    def test_model_define_and_boundary_add(self):
        for name, (pts, kind, at) in _BAD.items():
            want = _SAYS[kind] % at
            with _workspace() as run:
                said = _refused(run, "model_define",
                                spec={"external": [list(p) for p in pts]})
                assert want in said, (name, said)
                said = _refused(run, "boundary_add", type="external",
                                points=[list(p) for p in pts])
                assert want in said, (name, said)
                assert run("project_summary")["boundaries"] == []

    def test_boundary_edit(self):
        with _workspace(_project(_boundary(_ELL))) as run:
            bid = run("project_summary")["boundaries"][0]["id"]
            said = _refused(run, "boundary_edit", boundary=bid,
                            op="move_vertex", index=3, point_xy=[0, 0])
            assert "fold back on itself. It is at (0.000, 0.000)." in said

    def test_external_reshape(self):
        """An excavation whose lowest vertex is on the base."""
        with _workspace(_project(_boundary(_SQUARE))) as run:
            said = _refused(run, "external_reshape",
                            points_xy=[[10, 20], [25, 0], [40, 20]])
            assert "The result " + _SAYS["touches"] % (25, 0) in said, said

    def test_geometry_cleanup_gives_the_point(self):
        with _workspace(_project(_boundary(_BAD["fold"][0]))) as run:
            row = run("geometry_cleanup")["boundaries"][0]
        assert (row["self_contact"], row["self_contact_at"]) == (
            "touches", [40, 0]), row


class TestTheOtherWaysIn:

    def test_a_drawing_is_imported_and_said(self):
        """By both doors: a DXF is put right here, like its loose ends."""
        import ezdxf
        from ogr_api import Workspace, call
        from ogr_core.dxf.importer import ImportOptions, preview
        from ogr_core.dxf.reader import DxfEntityKind
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "d526.dxf")
            doc = ezdxf.new()
            doc.modelspace().add_lwpolyline(
                _BAD["fold"][0], close=True, dxfattribs={"layer": "EXTERNAL"})
            doc.saveas(path)
            ws = Workspace()
            try:
                pid = call(ws, "project_new")["project_id"]
                out = call(ws, "dxf_import", project_id=pid, path=path,
                           layer_kinds={"EXTERNAL": "external"})
            finally:
                ws.shutdown()
            opts = ImportOptions(
                layer_kinds={"EXTERNAL": DxfEntityKind.EXTERNAL})
            pv = preview(path, opts)
            w = _window(_project())
            assert w._apply_dxf_import(pv, opts)
        assert any(_SAYS["touches"] % (40, 0) in n
                   for n in out["notes"]), out["notes"]
        assert _SAYS["touches"] % (40, 0) in _message(w), _message(w)

    def test_geometry_cleanup_of_the_window(self):
        from ogr_core.geometry.cleanup import inspect_boundaries
        from ogr_gui.main_window import MainWindow
        for key, lang, want in (
                ("fold", "en", "TOUCHES OR FOLDS BACK ON ITSELF at "
                               "(40.000, 0.000)"),
                ("crossing", "es", "SE AUTOINTERSECA en (5.000, 5.000)")):
            bs = [_boundary(_BAD[key][0])]
            with _language(lang):
                lines = MainWindow._geometry_cleanup_lines(
                    inspect_boundaries(bs), bs)
            assert any(want in line for line in lines), lines

    def test_an_annotation_converted(self):
        from ogr_core.annotations import Annotation, AnnotationKind
        from ogr_core.geometry import BoundaryType
        p = _project(_boundary(_SQUARE))
        a = p.annotations.add(Annotation(
            kind=AnnotationKind.POLYLINE, points=[(0, 5), (30, 5), (20, 5)]))
        w = _window(p)
        assert not w._convert_annotation(a, BoundaryType.PIEZOMETRIC, "x")
        assert "It is at (30.000, 5.000)." in _message(w), _message(w)
