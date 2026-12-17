# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.578 (D552) — the lift of ``slicer._base_material`` can rescue a base under
the floor of the model, and no analysis lets one reach it.

``_base_material`` asks first ``_LIFT_IN_GRID`` cells above the base (1e-4 of
the diagonal since v0.1.574, D549). A base a little BELOW the floor finds the
soil overhead, and ``slice_surface`` on its own accepts the surface; D48 and
D64 ask the opposite. The owner's decision (2026-12-17) is to leave the rule
and write why it does not matter: every way a surface reaches the slicer from
an analysis is fenced first by the containment rule of the -103, far finer
than the lift (``polyline_leaves_soil`` at 1e-9 of the model's span,
``leaves_soil_region`` at 1e-6 of the circle's). Measured on the verification
bank (its ``censo_d552``): none of 872 critical, optimised and published
surfaces of 250 models has a base rescued from under the External Boundary.

What these tests fix, on a 100 m model and on a 10 km one (the verdict must
not depend on the units, D549):

* the lift does rescue, called on its own: half a lift under the floor,
  ``_base_material`` answers soil and ``slice_surface`` accepts the surface
  (so that the tests below are not vacuous);
* a polyline half a lift under the floor is refused by
  ``GridSearch.evaluate_surface`` and a circle half a lift under it by
  ``GridSearch.evaluate_circle``, before slicing;
* the controls: the polyline ON the floor and a circle half a lift ABOVE it
  reach the slicer and are sliced. Not that they give a factor: on flat
  ground a symmetric mass has no driving moment, and that is not what is
  asked here.

Cost: a few evaluations of a rectangle with 40 slices. Under 1 s.
"""
from __future__ import annotations


_SIZES = (100.0, 10000.0)


def _model(size):
    """A rectangle 3*size wide and size high, ground at its top."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project

    w, h = 3.0 * size, size
    ext = Polyline(vertices=[Vertex(0, 0), Vertex(w, 0), Vertex(w, h),
                             Vertex(0, h)], closed=True)
    ext.ensure_ccw()
    p = Project("d552")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="soil", unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=50.0,
                                                 friction_angle=25.0))]
    return p


def _lift(p):
    from ogr_slip2d.slicer import _LIFT_IN_GRID, _model_grid_tol
    return _LIFT_IN_GRID * _model_grid_tol(p)


def _polyline(p, size, depth):
    """Daylights on the ground and runs flat at ``depth`` from the floor
    (negative: under it)."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.surface import SlipSurface
    h = size
    a, b = 0.6 * size, 2.4 * size
    return SlipSurface(polyline=Polyline(vertices=[
        Vertex(a, h), Vertex(a + 0.1 * size, depth),
        Vertex(b - 0.1 * size, depth), Vertex(b, h)], closed=False))


def _circle(size, depth):
    """Centre (1.5 size, 0.6 size); its lowest point at ``depth`` from the
    floor. It meets the ground twice and stays clear of the sides."""
    from ogr_slip2d.surface import SlipCircle
    cy = 0.6 * size
    return SlipCircle(centre_x=1.5 * size, centre_y=cy, radius=cy - depth)


def _search(p):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.search import GridSearch
    return GridSearch(method=build_method(p, "bishop_simplified", 40),
                      num_slices=40, min_area=0.0)


def _sliced(r) -> bool:
    """The evaluation reached the slicer: a result with its slices."""
    sl = getattr(r, "slices", None) if r is not None else None
    return bool(sl is not None and getattr(sl, "slices", None))


class TestTheLiftRescuesOnItsOwn:

    def test_base_material_finds_soil_half_a_lift_under_the_floor(self):
        from ogr_slip2d.slicer import _base_material, _model_grid_tol
        for size in _SIZES:
            p = _model(size)
            m = _base_material(p, 1.5 * size, -0.5 * _lift(p),
                               _model_grid_tol(p))
            assert m is not None and m.name == "soil", size

    def test_slice_surface_accepts_the_polyline(self):
        from ogr_slip2d.slicer import slice_surface
        for size in _SIZES:
            p = _model(size)
            assert slice_surface(p, _polyline(p, size, -0.5 * _lift(p)),
                                 num_slices=40, reasons=[]) is not None, size


class TestNoAnalysisLetsItReachTheSlicer:

    def test_a_polyline_half_a_lift_under_the_floor_is_refused(self):
        for size in _SIZES:
            p = _model(size)
            assert _search(p).evaluate_surface(
                p, _polyline(p, size, -0.5 * _lift(p))) is None, size

    def test_a_circle_half_a_lift_under_the_floor_is_refused(self):
        for size in _SIZES:
            p = _model(size)
            assert _search(p).evaluate_circle(
                p, _circle(size, -0.5 * _lift(p))) is None, size

    def test_the_polyline_on_the_floor_is_sliced(self):
        for size in _SIZES:
            p = _model(size)
            r = _search(p).evaluate_surface(p, _polyline(p, size, 0.0))
            assert _sliced(r), size

    def test_a_circle_half_a_lift_above_the_floor_is_sliced(self):
        for size in _SIZES:
            p = _model(size)
            r = _search(p).evaluate_circle(p, _circle(size, 0.5 * _lift(p)))
            assert _sliced(r), size
