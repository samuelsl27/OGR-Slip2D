# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.629 (spec 013) — the bearing of a helical anchor's plates: which of the
two formulas a model computes with, and that nobody changes it behind the
user's back.

OGR Core 0.2.38 gave ``HelicalAnchor`` the choice ``plate_bearing``: capped at
the weight of two helix diameters of soil (Perko 2009, eq. 4.18), which is
what a new anchor has, or the whole vertical stress, which is what there was.
The formula itself is tested there, against hand calculations and two groups
of uplift tests. What is this program's, and is tested here:

* **a file saved before the choice keeps its number and its text.** The
  anchor below is the one of the published verification problem 111, written
  out as the program saved it, without the key. It opens as the whole
  vertical stress, its plates are worth the published 91.7987 kN, the force at
  the published point is the published 73.5309 kN/m, and it is saved as it
  was;
* **the choice moves the number** (rule 7): on that same model the capped
  plate is worth 35.9424 kN and the force is 71.8849 kN/m, both by hand (spec
  013), and the factor of safety goes down in every method that takes
  supports;
* **duplicating, importing and editing keep the formula** the anchor had, in
  the dialog and through the agent's operations, with either of the two;
* **a value nobody knows is not one of the two**: the analysis leaves the
  support out and says why, and the dialog shows it and keeps it;
* **the note** about a set without the cap is said once per property set, not
  per anchor, and not at all when every set has it.

Cost: under a second in all but the bank's case, which opens the bank's own
file and is skipped where the bank is not there (the CI).
"""
from __future__ import annotations

import json
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from _sarma_registry import accepts_supports  # noqa: E402

CAPPED = "critical_depth"
WHOLE = "overburden"
NOTE = "model.helical_whole_overburden"

# Published in the reference's verification problem 111 (its hand calculation
# and Table 111.1).
PUB_PLATE = 91.7987        # kN, one plate with the whole vertical stress
PUB_APPLIED = 73.5309      # kN/m of slope, at 3.5 m from the head
# The same two with the cap, by hand (spec 013, «Criterios de aceptación»):
#   A = pi/4 (0.2^2 - 0.1^2) = 0.023562 m2, N_q = 33.2961, N_c = 46.1236,
#   N'_q = 79.2543, 2 D gamma = 2 * 0.2 * 20 = 8 kPa (< sigma'_v = 90 kPa)
#   q = min(90 * 33.2961, 8 * 78.2543) = 626.03 kPa
#   Q = A (1.3 * 15 * 46.1236 + 626.03) = 35.9424 kN
#   F = 2 plates beyond the cut * 35.9424 = 71.8849 kN/m, which is now less
#       than the shallow failure's 73.5309
HAND_PLATE = 35.9424
HAND_APPLIED = 71.8849

#: The anchor of problem 111 as this program saved it until 0.1.628.
OLD_ANCHOR = {
    "type_id": "helical_anchor",
    "tensile_capacity": 85.0,
    "head_assembly_capacity": 80.0,
    "shear_capacity": 0.0,
    "out_of_plane_spacing": 1.0,
    "shaft_type": "round",
    "shaft_width": 0.1,
    "number_of_helices": 3,
    "average_helix_diameter": 0.2,
    "helix_spacing": 1.0,
    "id": "7650283d-2b9a-41ea-a3c4-e8048aec84d8",
}

EXTERNAL = [(0.0, 0.0), (15.0, 0.0), (15.0, 12.0),
            (7.5, 12.0), (7.5, 5.0), (0.0, 5.0)]
SURFACE = [(7.5, 5.0), (11.0, 7.5), (12.5, 12.0)]

_KEPT: list = []


# ----------------------------------------------------------------------
def _project(types=(), refs=("",)):
    """The slope of figure 111.1 with ``types`` as its property sets, and one
    anchor per entry of ``refs`` (the id of its set, "" for none)."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, PorePressureType
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.project.units import FailureDirection
    from ogr_core.support import (ForceApplication, ForceOrientation,
                                  SupportInstance)

    p = Project("spec 013")
    ext = Polyline(vertices=[Vertex(x, y) for x, y in EXTERNAL], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(
        name="Soil", unit_weight=20.0, sat_unit_weight=20.0,
        strength=MohrCoulomb(cohesion=15.0, friction_angle=35.0),
        pore_pressure=PorePressureType.NONE)]
    p.settings.units.failure_direction = FailureDirection.RIGHT_TO_LEFT
    p.settings.methods.num_slices = 50
    p.support_types = list(types)
    for ref in refs:
        p.supports.append(SupportInstance(
            type_id="helical_anchor", type_ref=ref or None,
            head=Vertex(7.5, 7.5), tail=Vertex(12.5, 7.5),
            orientation=ForceOrientation.TANGENT_TO_SLIP,
            force_application=ForceApplication.ACTIVE))
    return p


def _anchor(mode=None, **kw):
    """The published anchor; ``mode`` None is a script that says nothing."""
    from ogr_core.support import HelicalAnchor
    args = {k: v for k, v in OLD_ANCHOR.items() if k not in ("type_id", "id")}
    if mode is not None:
        args["plate_bearing"] = mode
    args.update(kw)
    return HelicalAnchor(**args)


def _reopened(project=None, anchor=None):
    """``project`` saved and opened again. With ``anchor``, the file's only
    property set is that dictionary, whoever wrote it."""
    from ogr_core.project import Project
    with tempfile.TemporaryDirectory(prefix="ogr_013_") as tmp:
        path = Path(tmp) / "model.ogr"
        (project or _project([_anchor(WHOLE)])).save(path)
        if anchor is not None:
            data = json.loads(path.read_text(encoding="utf-8"))
            data["support_types"] = [anchor]
            path.write_text(json.dumps(data), encoding="utf-8")
        return Project.load(path)


def _old_project():
    return _reopened(anchor=dict(OLD_ANCHOR))


def _surface():
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.surface import SlipSurface
    return SlipSurface(polyline=Polyline(
        vertices=[Vertex(x, y) for x, y in SURFACE]))


def _result(project, method_id="bishop_simplified"):
    from ogr_slip2d.methods.base import method_registry
    from ogr_slip2d.slicer import slice_surface
    surface = _surface()
    slices = slice_surface(project, surface, num_slices=50)
    return method_registry()[method_id]().compute_fos(project, surface, slices)


def _applied(project):
    """The force of the anchor where the published surface cuts it."""
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.support_integration import compute_support_effects
    surface = _surface()
    slices = slice_surface(project, surface, num_slices=50)
    effects = compute_support_effects(project, surface, slices)
    assert len(effects) == 1
    return effects[0].force_magnitude


def _plates(project):
    from ogr_core.support import build_bond_profile, resolve_support_type
    sup = project.supports[0]
    bond = build_bond_profile(project, sup, resolve_support_type(project, sup))
    return [q for _d, q in bond.stations]


def _method_ids():
    from ogr_slip2d.methods.base import method_registry
    return sorted(mid for mid, cls in method_registry().items()
                  if accepts_supports(cls))


def _notes(project):
    from ogr_slip2d.analysis_runner import settings_warnings
    return [n for n in settings_warnings(project, ["bishop_simplified"])
            if getattr(n, "code", "") == NOTE]


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@contextmanager
def _language(code):
    from ogr_gui.i18n import current_language, set_language
    before = current_language()
    set_language(code)
    try:
        yield
    finally:
        set_language(before)


def _dialog(project):
    from ogr_gui.dialogs.define_support_dialog import DefineSupportDialog
    _app()
    d = DefineSupportDialog(project)
    _KEPT.append(d)
    return d


@contextmanager
def _agent(project):
    """A workspace holding ``project``, through a file of its own folder."""
    from ogr_api import Workspace, call
    ws = Workspace()
    try:
        with tempfile.TemporaryDirectory(prefix="ogr_013_") as tmp:
            path = Path(tmp) / "model.ogr"
            project.save(path)
            pid = call(ws, "project_open", path=str(path))["project_id"]
        yield ws, pid, (lambda name, **kw: call(ws, name, project_id=pid,
                                                **kw))
    finally:
        ws.shutdown()


# ======================================================================
class TestAFileSavedBeforeTheChoice:

    def test_it_computes_the_published_numbers(self):
        p = _old_project()
        assert p.support_types[0].plate_bearing == WHOLE
        for q in _plates(p):
            assert abs(q - PUB_PLATE) < 2e-3, q
        assert abs(_applied(p) - PUB_APPLIED) < 1e-3

    def test_its_factor_is_the_one_of_the_whole_stress_in_every_method(self):
        """Bit for bit, and not the new default's."""
        old, said = _old_project(), _project([_anchor(WHOLE)])
        silent = _project([_anchor()])
        for mid in _method_ids():
            got = _result(old, mid).fos
            assert got == _result(said, mid).fos, mid
            assert got != _result(silent, mid).fos, mid

    def test_it_is_saved_as_it_was(self):
        """The same keys, in the same order, with the same values: a version
        older than the choice opens it still."""
        p = _reopened(_old_project())
        again = p.to_dict()["support_types"]
        assert json.dumps(again) == json.dumps([OLD_ANCHOR])

    def test_an_anchor_placed_with_no_set_at_all(self):
        """Not reachable from the dialog, but a file can hold it: it had the
        defaults of the class and keeps the bearing they had."""
        from ogr_core.support import resolve_support_type
        p = _reopened(_project([]))
        st = resolve_support_type(p, p.supports[0])
        assert st.plate_bearing == WHOLE
        assert p.to_dict()["support_types"] == []

    #: Problem 111 of manual 02, next to the repository
    #: (``<OGR_Suite>/Slip2D/referencias``) and found by its numbers.
    BANK = next(iter(sorted(
        (Path(__file__).resolve().parents[2] / "referencias" / "Ejemplos")
        .glob("*/02_*/02_*_Problema111/modelo.ogr"))), Path("no-bank-here"))

    def test_the_bank_keeps_its_factor(self):
        """Problem 111 of the bank, its own file. The factors are the ones in
        its ``resultados.json`` (0.1.566), which 0.1.626 still gives: a guard
        that this version did not move them, not a validation -- the manual's
        2.746 is not reproduced, and the bank says so."""
        if not self.BANK.exists():
            import pytest
            pytest.skip("the verification bank is not on this machine")
        from ogr_core.project import Project
        p = Project.load(self.BANK)
        text = json.loads(self.BANK.read_text(encoding="utf-8"))
        assert "plate_bearing" not in text["support_types"][0]
        assert p.to_dict()["support_types"] == text["support_types"]
        for mid, fos in (("bishop_simplified", 1.6528216258945667),
                         ("spencer", 1.7000162722458811),
                         ("janbu_simplified", 1.7541536567828628)):
            assert abs(_result(p, mid).fos - fos) < 1e-9, mid


# ======================================================================
class TestTheChoiceMovesTheNumber:
    """Rule 7, on the published model and against the hand calculation."""

    def test_the_plate_and_the_force(self):
        p = _project([_anchor(CAPPED)])
        for q in _plates(p):
            assert abs(q - HAND_PLATE) < 1e-3, q
        assert abs(_applied(p) - HAND_APPLIED) < 1e-3

    def test_the_factor_goes_down_in_every_method(self):
        capped, whole = _project([_anchor(CAPPED)]), _project([_anchor(WHOLE)])
        for mid in _method_ids():
            assert _result(capped, mid).fos < _result(whole, mid).fos, mid

    def test_a_new_anchor_is_capped(self):
        """RF-3: a script, the dialog and the agent."""
        assert _anchor().plate_bearing == CAPPED
        d = _dialog(_project([], refs=()))
        d.cbo_type.setCurrentIndex(d.cbo_type.findData("helical_anchor"))
        assert d.param_panel.get_values()["plate_bearing"] == CAPPED
        d.accept()
        assert d.project.support_types[0].plate_bearing == CAPPED
        with _agent(_project([], refs=())) as (_ws, _pid, do):
            made = do("support_type_set", type_class="helical_anchor")
            assert made["support_type"]["params"]["plate_bearing"] == CAPPED

    def test_saved_and_opened_it_is_still_capped(self):
        p = _project([_anchor(CAPPED)])
        back = _reopened(p)
        assert back.to_dict()["support_types"][0]["plate_bearing"] == CAPPED
        assert back.support_types[0].plate_bearing == CAPPED
        assert _result(back).fos == _result(p).fos


# ======================================================================
class TestTheFormulaTravelsWithTheAnchor:
    """RF-5: duplicated, imported or edited, an anchor keeps the one it had.
    Each case with both, so that neither is kept by being the default."""

    def test_opening_and_accepting_the_dialog(self):
        """OK adds what the row draws (name, colour, forces) and nothing
        else."""
        for mode in (WHOLE, CAPPED):
            p = _project([_anchor(mode)])
            before = p.support_types[0].to_dict()
            _dialog(p).accept()
            after = p.support_types[0].to_dict()
            assert after.pop("_extras")["_display_name"]
            assert after == before, mode

    def test_editing_another_field_in_the_dialog(self):
        for mode in (WHOLE, CAPPED):
            p = _project([_anchor(mode)])
            d = _dialog(p)
            d.param_panel._editors["tensile_capacity"].setValue(60.0)
            d.accept()
            st = p.support_types[0]
            assert (st.tensile_capacity, st.plate_bearing) == (60.0, mode)

    def test_duplicating_in_the_dialog(self):
        for mode in (WHOLE, CAPPED):
            d = _dialog(_project([_anchor(mode)]))
            d._duplicate_row()
            d.accept()
            assert [t.plate_bearing for t in d.project.support_types] == \
                [mode, mode]

    def test_choosing_it_in_the_dialog(self):
        for mode, other in ((WHOLE, CAPPED), (CAPPED, WHOLE)):
            p = _project([_anchor(mode)])
            d = _dialog(p)
            combo = d.param_panel._editors["plate_bearing"]
            combo.setCurrentIndex(combo.findData(other))
            d.accept()
            assert p.support_types[0].plate_bearing == other

    def test_importing_and_editing_through_the_agent(self):
        from ogr_api import call
        for mode in (WHOLE, CAPPED):
            source = _project([_anchor(mode)])
            with _agent(_project([], refs=())) as (ws, pid, do), \
                    tempfile.TemporaryDirectory(prefix="ogr_013_") as tmp:
                path = Path(tmp) / "source.ogr"
                source.save(path)
                do("properties_import", path=str(path), what="support_types")
                p = ws.get(pid).project
                assert [t.plate_bearing for t in p.support_types] == [mode]
                got = do("support_type_set",
                         support_type=p.support_types[0].id,
                         params={"tensile_capacity": 60.0})
                params = got["support_type"]["params"]
                assert (params["tensile_capacity"],
                        params["plate_bearing"]) == (60.0, mode)
                assert ("plate_bearing" in p.support_types[0].to_dict()) == (
                    mode == CAPPED)
                assert call(ws, "project_history", project_id=pid,
                            action="undo", steps=1)
                assert ws.get(pid).project.support_types[0].plate_bearing \
                    == mode

    def test_the_agent_changes_it_and_undoes_it(self):
        """Undo rebuilds the model from its text, where the whole stress is
        the absence of the key."""
        with _agent(_old_project()) as (ws, pid, do):
            ref = OLD_ANCHOR["id"]
            do("support_type_set", support_type=ref,
               params={"plate_bearing": CAPPED})
            assert ws.get(pid).project.support_types[0].plate_bearing == CAPPED
            do("project_history", action="undo")
            back = ws.get(pid).project.support_types[0]
            assert json.dumps(back.to_dict()) == json.dumps(OLD_ANCHOR)


# ======================================================================
class TestAValueNobodyKnows:
    """RF-7: a file of a later version, or edited by hand."""

    BAD = "from_a_later_version"

    def _model(self):
        return _reopened(anchor=dict(OLD_ANCHOR, plate_bearing=self.BAD))

    def test_the_analysis_leaves_it_out_and_says_why(self):
        from ogr_slip2d.support_integration import uncontributing_support_notes
        p = self._model()
        result = _result(p)
        assert result.fos == _result(_project([], refs=())).fos
        said = " ".join(uncontributing_support_notes(p, result))
        assert "plate_bearing" in said and self.BAD in said, said
        assert not _notes(p)            # it is not «without the cap» either

    def test_the_dialog_shows_it_and_keeps_it(self):
        p = self._model()
        with _language("es"):
            d = _dialog(p)
            combo = d.param_panel._editors["plate_bearing"]
            assert combo.currentData() == self.BAD
            assert self.BAD in combo.currentText()
        d.accept()
        assert p.support_types[0].plate_bearing == self.BAD
        assert p.to_dict()["support_types"][0]["plate_bearing"] == self.BAD

    def test_the_agent_cannot_write_one(self):
        from ogr_api.errors import InvalidArgument
        with _agent(_old_project()) as (_ws, _pid, do):
            try:
                do("support_type_set", support_type=OLD_ANCHOR["id"],
                   params={"plate_bearing": self.BAD})
            except InvalidArgument as exc:
                assert CAPPED in str(exc) and WHOLE in str(exc), exc
            else:
                raise AssertionError("accepted")


# ======================================================================
class TestTheNote:
    """RF-6: once per property set placed without the cap."""

    def test_once_per_set_and_never_with_the_cap(self):
        a, b, c = _anchor(WHOLE), _anchor(WHOLE), _anchor(CAPPED)
        a._display_name, b._display_name = "Fila alta", "Fila baja"
        p = _project([a, b, c], refs=(a.id, a.id, b.id, c.id))
        said = _notes(p)
        assert len(said) == 2, said
        assert "'Fila alta'" in said[0] and "'Fila baja'" in said[1], said
        assert not _notes(_project([c], refs=(c.id, c.id)))

    def test_a_set_nobody_placed_says_nothing(self):
        a, c = _anchor(WHOLE), _anchor(CAPPED)
        assert not _notes(_project([a, c], refs=(c.id,)))

    def test_anchors_with_no_set_are_one(self):
        """Each resolves to an object of its own; to the user they are one
        thing that was never defined."""
        assert len(_notes(_project([], refs=("", "", "")))) == 1

    def test_an_analysis_carries_it(self):
        """Through the run the window and the agent make, not only through
        the function that writes it."""
        with _agent(_old_project()) as (_ws, _pid, do):
            out = do("surface_evaluate", methods=["bishop_simplified"],
                     surface={"type": "polyline",
                              "points": [list(v) for v in SURFACE]})
        assert any("whole vertical stress" in w
                   for w in out["warnings"]), out["warnings"]

    def test_in_spanish_it_says_where_to_change_it(self):
        from ogr_gui.core_messages import note_text
        a = _anchor(WHOLE)
        a._display_name = "Type 1"
        p = _project([a], refs=(a.id,))
        with _language("es"):
            said = note_text(_notes(p)[0], project=p)
        assert said.startswith("Las placas del anclaje helicoidal «Tipo 1» se "
                               "calculan con toda la tensión vertical."), said
        assert "Propiedades > Definir soporte" in said, said


# ======================================================================
class TestWhatTheUserReads:

    def test_the_combo_of_the_anchor_tab_in_spanish(self):
        from PySide6.QtWidgets import QLabel, QTabWidget
        with _language("es"):
            d = _dialog(_project([_anchor(CAPPED)]))
            combo = d.param_panel._editors["plate_bearing"]
            assert [(combo.itemText(i), combo.itemData(i))
                    for i in range(combo.count())] == [
                ("Con tope a 2 diámetros", CAPPED),
                ("Con toda la tensión vertical", WHOLE)]
            tabs = d.param_panel.findChild(QTabWidget)
            page = next(tabs.widget(i) for i in range(tabs.count())
                        if tabs.widget(i).isAncestorOf(combo))
            assert tabs.tabText(tabs.indexOf(page)) == "Anclaje", \
                tabs.tabText(tabs.indexOf(page))
            rows = [w.text() for w in page.findChildren(QLabel)]
            assert "Apoyo de las placas:" in rows, rows
            assert combo.isEnabled()
            assert "dos diámetros de suelo" in combo.toolTip()

    def test_the_support_properties_table_and_the_tip(self):
        from ogr_gui.data_tips import support_tip
        from ogr_gui.dialogs.properties_table_dialog import (
            PropertiesTableDialog)
        _app()
        p = _old_project()
        with _language("es"):
            table = PropertiesTableDialog(p, "supports")
            _KEPT.append(table)
            text = table.as_text()
            tip = support_tip(p.supports[0], project=p)
        for said in (text, tip):
            assert "Con toda la tensión vertical" in said, said
            assert WHOLE not in said, said

    def test_the_agents_help_names_the_option_and_its_two_values(self):
        """The catalogue does not describe a support's parameters, so the
        help of ``support_type_set`` is where an agent reads them."""
        from test_mcp_descriptions_v1476 import _have_mcp
        if not _have_mcp():
            return
        import asyncio

        from mcp import Client

        from _leaks import root_logging_kept
        from ogr_api import Workspace
        from ogr_mcp.server import build_server

        async def listed(srv):
            async with Client(srv) as c:
                return (await c.list_tools()).tools

        ws = Workspace()
        try:
            with root_logging_kept():
                srv = build_server(ws, profile="full")
            tools = asyncio.run(listed(srv))
        finally:
            ws.shutdown()
        tool = next(t for t in tools if t.name == "support_type_set")
        said = tool.input_schema["properties"]["params"]["description"]
        for word in ("plate_bearing", CAPPED, WHOLE, "default"):
            assert word in said, (word, said)
