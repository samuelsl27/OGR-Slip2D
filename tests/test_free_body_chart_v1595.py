# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""The free body diagram (v0.1.595, D503).

Invariants:

* what is drawn is what the method balanced: the forces on a slice, water,
  earthquake and reinforcement included, sum to zero (a statics identity,
  not a captured number), so their polygon closes;
* every force is seen: its arrow is inside the axes, with its label beside
  it. matplotlib drops an ``annotate`` whose tip is outside the axes and
  keeps the text, so the diagram showed labels and no arrows;
* no label covers another one or leaves the axes, at any window size.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

METHODS = ("bishop_simplified", "spencer", "corps_engineers_2")
#: the ones that resolve the interslice forces
RESOLVE = METHODS[1:]
_CACHE: dict = {}


def _project():
    """A 12 m slope with a pond on its toe, a nail and both components of
    the earthquake: every force the balance of a slice can have."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb, PorePressureType
    from ogr_core.project import Project
    from ogr_core.support import (ForceApplication, ForceOrientation,
                                  SoilNail, SupportInstance)
    p = Project("free body")
    p.add_boundary(Boundary(polyline=Polyline(vertices=[
        Vertex(0, -10), Vertex(60, -10), Vertex(60, 12), Vertex(36, 12),
        Vertex(24, 0), Vertex(0, 0)], closed=True),
        btype=BoundaryType.EXTERNAL))
    soil = Material(name="S", unit_weight=18.0, sat_unit_weight=20.0,
                    strength=MohrCoulomb(cohesion=15.0, friction_angle=28.0),
                    pore_pressure=PorePressureType.WATER_TABLE)
    p.add_material(soil)
    table = Boundary(polyline=Polyline(vertices=[Vertex(0, 4), Vertex(28, 4),
                                                 Vertex(60, 7)]),
                     btype=BoundaryType.WATER_TABLE)
    p.add_boundary(table)
    soil.water_surface_id = table.id
    p.support_types = [SoilNail(tensile_capacity=60.0, plate_capacity=45.0,
                                bond_strength=12.0, out_of_plane_spacing=2.0)]
    p.supports = [SupportInstance(
        type_id="soil_nail", head=Vertex(34.5, 10.5), tail=Vertex(52, 8),
        force_application=ForceApplication.ACTIVE,
        orientation=ForceOrientation.USER_DEFINED,
        user_angle_deg=-15.0)]
    p.seismic.enabled, p.seismic.kh, p.seismic.kv = True, 0.10, 0.05
    return p


def _result(mid):
    if mid not in _CACHE:
        from ogr_slip2d.methods import method_registry
        from ogr_slip2d.slicer import slice_surface
        from ogr_slip2d.surface import SlipCircle
        p = _CACHE.setdefault("project", _project())
        surface = SlipCircle(centre_x=26.0, centre_y=20.0, radius=21.0)
        sl = slice_surface(p, surface, num_slices=25)
        _CACHE[mid] = method_registry()[mid]().compute_fos(p, surface, sl)
        assert _CACHE[mid].fos is not None, _CACHE[mid].error_message
    return _CACHE[mid]


def _state(mid):
    from ogr_slip2d.postprocess import compute_interslice_state
    st = compute_interslice_state(_result(mid))
    assert st.ok
    return st


def _figure(mid, idx, size=(980, 560)):
    """The diagram of a slice as the window makes it, at ``size``."""
    from ogr_gui.free_body_chart import free_body_figure
    from ogr_slip2d.postprocess import slice_forces_drawn
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    r = _result(mid)
    s = list(r.slices)[idx]
    forces = slice_forces_drawn(r, idx, _state(mid))
    fig = free_body_figure(
        [(s.base_x_left, s.base_y_left), (s.base_x_right, s.base_y_right),
         (s.base_x_right, s.top_y_right), (s.base_x_left, s.top_y_left)],
        forces, "Dovela 13: α=17.4°, b=1.01 m, FSD=1.2521",
        "cierre |E_n|/max|E| = 40.1 % — esperable en los métodos que solo "
        "equilibran momentos", "foot")
    FigureCanvasAgg(fig)
    fig.set_size_inches(size[0] / fig.dpi, size[1] / fig.dpi)
    fig._free_body_layout()
    fig.canvas.draw()
    return fig, forces


def _check_drawing(fig, forces):
    """Every arrow inside its axes, with its own label, no two labels of one
    panel over each other, and the headings whole."""
    from ogr_gui.free_body_chart import force_label
    live = [f for f in forces if math.hypot(f.fx, f.fy) > 1e-9]
    renderer = fig.canvas.get_renderer()
    for ax in fig.axes:
        head = ax.title.get_window_extent(renderer)
        assert head.x0 >= 0 and head.x1 <= fig.bbox.width, ax.get_title()
    for ax, shown in zip(fig.axes, (live, [f for f in live if f.balance])):
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        arrows = [t for t in ax.texts if hasattr(t, "arrow_patch")]
        assert len(arrows) == len(shown)
        for a in arrows:
            for x, y in (a.xy, a.get_position() if a.xyann is None
                         else a.xyann):
                assert x0 < x < x1 and y0 < y < y1, (x, y, ax.get_xlim(),
                                                     ax.get_ylim())
        labels = [t for t in ax.texts
                  if not hasattr(t, "arrow_patch") and "=" in t.get_text()]
        assert sorted(t.get_text() for t in labels) \
            == sorted(force_label(f) for f in shown)
        box = ax.get_window_extent(renderer)
        ext = [t.get_window_extent(renderer) for t in labels]
        for i, b in enumerate(ext):
            assert (b.x0 >= box.x0 - 1 and b.x1 <= box.x1 + 1
                    and b.y0 >= box.y0 - 1 and b.y1 <= box.y1 + 1), labels[i]
            for j in range(i):
                o = ext[j]
                assert (b.x0 >= o.x1 - 1 or o.x0 >= b.x1 - 1
                        or b.y0 >= o.y1 - 1 or o.y0 >= b.y1 - 1), (
                    labels[i].get_text(), labels[j].get_text())


# ======================================================================
class TestTheForcesDrawnAreTheBalance:

    def test_the_model_has_every_force(self):
        from ogr_slip2d.postprocess import slice_forces_drawn
        st = _state("spencer")
        names = {f.name for i in range(25)
                 for f in slice_forces_drawn(_result("spencer"), i, st)
                 if math.hypot(f.fx, f.fy) > 1e-6}
        assert names == {"W", "kv·W", "kh·W", "Pw", "Hw", "T", "Z_L", "Z_R",
                         "N", "S", "U"}, names

    def test_every_slice_sums_to_zero(self):
        from ogr_slip2d.postprocess import slice_forces_drawn
        for mid in METHODS:
            r, st = _result(mid), _state(mid)
            for i in range(len(list(r.slices))):
                fs = [f for f in slice_forces_drawn(r, i, st) if f.balance]
                largest = max(math.hypot(f.fx, f.fy) for f in fs)
                gap = math.hypot(sum(f.fx for f in fs), sum(f.fy for f in fs))
                if i == len(list(r.slices)) - 1 and mid in RESOLVE:
                    # v0.1.648 (D569) -- the forces are the method's, and
                    # its free end carries none: what its iteration left
                    # (``st.closure``) opens the last polygon, which says
                    # it. 0.64 kN/m with Spencer here, of a largest E of
                    # 368; the state solved again hid it.
                    assert gap < 0.01 * st.e_max, (mid, i, gap)
                    continue
                assert gap < 1e-9 * largest, (mid, i, gap)

    def test_the_water_on_the_base_pushes_into_the_slice(self):
        """v0.1.598 -- U = u*l along the inward normal of the base, from a
        point of the base; it was drawn out of the soil. On the wedges of
        Sarma's the solver's own U has the same sense."""
        from ogr_slip2d.postprocess import slice_forces_drawn
        r, seen = _result("spencer"), 0
        for i, s in enumerate(r.slices):
            for f in slice_forces_drawn(r, i, _state("spencer")):
                if f.name != "U":
                    continue
                seen += 1
                a = s.base_angle
                u = s.pore_pressure * s.base_length
                assert abs(f.fx + u * math.sin(a)) < 1e-9 * u
                assert abs(f.fy - u * math.cos(a)) < 1e-9 * u and f.fy > 0
                y = s.base_y_left + (f.x - s.base_x_left) * math.tan(a)
                assert abs(f.y - y) < 1e-9
        assert seen > 5

    def test_the_polygon_says_when_it_is_open(self):
        """A force taken out of the balance leaves it open by that force."""
        from ogr_gui.free_body_chart import free_body_figure
        fig, forces = _figure("spencer", 12)
        assert fig.axes[1].get_title() == "Force polygon: closed"
        kh = next(f for f in forces if f.name == "kh·W")
        left = [f for f in forces if f is not kh]
        fig = free_body_figure([(0, 0), (1, 0), (1, 1)], left, "Slice")
        assert fig.axes[1].get_title() == (
            "Force polygon: open by %.3g kN/m" % abs(kh.fx))


class TestEveryForceIsSeen:

    def test_the_slices(self):
        """The first and last ones, slivers whose arrows are many times
        their size, and one in the middle."""
        for mid in METHODS:
            for idx in (0, 3, 12, 20, 24):
                _check_drawing(*_figure(mid, idx))

    def test_another_size_of_the_window(self):
        for size in ((700, 420), (1500, 700), (760, 900)):
            _check_drawing(*_figure("spencer", 12, size))

    def test_a_wedge_of_sarmas(self):
        import test_sarma_interpret_v1467 as S
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from ogr_gui.free_body_chart import free_body_figure
        from ogr_slip2d.postprocess import sarma_wedge_forces
        _p, r = S._sarma(True, 25)
        forces = sarma_wedge_forces(r)
        n = len(r.slices)
        for i in (0, n // 2, n - 1):
            fig = free_body_figure(list(r.slices[i].polygon), forces[i], "W")
            FigureCanvasAgg(fig)
            fig._free_body_layout()
            fig.canvas.draw()
            assert fig.axes[1].get_title() == "Force polygon: closed"
            _check_drawing(fig, forces[i])
