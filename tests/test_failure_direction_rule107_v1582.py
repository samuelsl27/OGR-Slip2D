# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.582 -- a surface that slides against the declared Failure Direction is
invalid, the reference's error -107 (defect D555).

THE RULE (decided by the owner on the bank's measurement; the reference's
code is defined as "the total driving moment or driving force is negative in
the declared direction"). Each method's own ``slide_sign`` -- the sign of
its driving moment or force -- is compared with the declaration, in the
search's single door (``GridSearch._analyse``), so that every search,
Optimize Surfaces and the sampler see it. A surface against it keeps its
factor on the result, invalid, with its sentence and its reason, and the
raw-data export writes -107 for it. The exception: a model whose declaration
contradicts its own ground (the run's failure-direction note), where the
rule would leave a one-faced slope with nothing.

THE FIXTURES. A symmetric embankment, 10 m high with 1:1 faces, so that a
circle on the left face and its mirror on the right face are the same
surface reflected: the same factor, and opposite senses of sliding. And a
one-faced slope, crest on the left, declared the wrong way.

The values the cases check are identities of the geometry (mirror images
give the same factor; the sense is the face's), not captured numbers: the
rule only decides WHICH of two equal answers counts.

Rule 7: with the switch off, both faces count again; and on the
embankment, the declaration moves which face the critical surface is on.
"""
from __future__ import annotations

METHODS = ("bishop_simplified", "spencer", "ordinary_fellenius",
           "janbu_corrected", "corps_engineers_1")


def _embankment(left_to_right: bool):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.project.units import FailureDirection
    ext = Polyline(vertices=[
        Vertex(0, -10.0), Vertex(60, -10.0), Vertex(60, 0), Vertex(40, 0),
        Vertex(30, 10), Vertex(20, 0), Vertex(0, 0),
    ], closed=True)
    ext.ensure_ccw()
    p = Project("rule-107")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="S", unit_weight=19,
                            strength=MohrCoulomb(cohesion=8.0,
                                                 friction_angle=28.0))]
    p.settings.units.failure_direction = (
        FailureDirection.LEFT_TO_RIGHT if left_to_right
        else FailureDirection.RIGHT_TO_LEFT)
    return p


def _one_face(left_to_right: bool):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.project.units import FailureDirection
    ext = Polyline(vertices=[
        Vertex(0, -10.0), Vertex(50, -10.0), Vertex(50, 0), Vertex(30, 0),
        Vertex(20, 10), Vertex(0, 10),
    ], closed=True)
    ext.ensure_ccw()
    p = Project("rule-107-one-face")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="S", unit_weight=19,
                            strength=MohrCoulomb(cohesion=8.0,
                                                 friction_angle=28.0))]
    p.settings.units.failure_direction = (
        FailureDirection.LEFT_TO_RIGHT if left_to_right
        else FailureDirection.RIGHT_TO_LEFT)
    return p


#: A circle through the left face of the embankment (the mass slides to the
#: LEFT, towards -x) and its mirror through the right face.
MID = 30.0
LEFT_FACE = (24.0, 17.0, 13.0)
RIGHT_FACE = (2 * MID - 24.0, 17.0, 13.0)


def _evaluate(p, circle, method="bishop_simplified"):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    met = build_method(p, method, 30)
    gs = GridSearch(method=met, num_slices=30, min_area=0.0)
    return gs.evaluate_circle(p, SlipCircle(centre_x=circle[0],
                                            centre_y=circle[1],
                                            radius=circle[2]))


class _Switch:
    """``failure_direction.AGAINST_DIRECTION_INVALID`` set and PUT BACK."""

    def __init__(self, on: bool):
        self.on = on

    def __enter__(self):
        from ogr_slip2d import failure_direction as fd
        self.old = fd.AGAINST_DIRECTION_INVALID
        fd.AGAINST_DIRECTION_INVALID = self.on
        return self

    def __exit__(self, *exc):
        from ogr_slip2d import failure_direction as fd
        fd.AGAINST_DIRECTION_INVALID = self.old
        return False


class TestTheFixture:

    def test_mirror_circles_give_the_same_factor_and_opposite_senses(self):
        with _Switch(False):
            p = _embankment(True)
            a = _evaluate(p, LEFT_FACE)
            b = _evaluate(p, RIGHT_FACE)
        assert a.is_valid and b.is_valid
        assert abs(a.fos - b.fos) < 1e-6 * a.fos, (a.fos, b.fos)
        assert a.details["slide_sign"] == -b.details["slide_sign"]


class TestTheRule:

    def test_the_face_against_the_declaration_is_invalid(self):
        from ogr_slip2d.interpretation import error_code
        from ogr_slip2d.methods.base import REASON_AGAINST_FAILURE_DIRECTION
        p = _embankment(True)               # declared left to right
        for mid in METHODS:
            against = _evaluate(p, LEFT_FACE, mid)    # slides to the left
            along = _evaluate(p, RIGHT_FACE, mid)
            assert along.is_valid, (mid, along.error_message)
            assert not against.is_valid, mid
            assert against.reason == REASON_AGAINST_FAILURE_DIRECTION, mid
            assert error_code(against) == -107, mid
            # The factor stays on the result, beside the reason.
            assert against.fos is not None and against.fos > 0, mid

    def test_the_other_declaration_keeps_the_other_face(self):
        p = _embankment(False)              # declared right to left
        assert _evaluate(p, LEFT_FACE).is_valid
        assert not _evaluate(p, RIGHT_FACE).is_valid

    def test_a_declaration_against_the_ground_discards_nothing(self):
        """The one-faced slope has its crest on the left: its masses slide to
        the right. Declared right to left, the declaration contradicts the
        ground, the run's note says so, and the rule stands aside."""
        from ogr_slip2d.analysis_runner import _failure_direction_note
        from ogr_slip2d.failure_direction import declared_contradicts_ground
        circle = (24.0, 20.0, 14.0)
        right = _one_face(True)
        wrong = _one_face(False)
        assert not declared_contradicts_ground(right)
        assert declared_contradicts_ground(wrong)
        assert _failure_direction_note(wrong)
        a = _evaluate(right, circle)
        b = _evaluate(wrong, circle)
        assert a.is_valid and b.is_valid, (a.error_message, b.error_message)
        assert a.fos == b.fos


class TestTheSwitchMovesTheNumber:

    def test_switched_off_both_faces_count(self):
        p = _embankment(True)
        with _Switch(False):
            assert _evaluate(p, LEFT_FACE).is_valid
            assert _evaluate(p, RIGHT_FACE).is_valid

    def test_the_declaration_decides_the_face_of_the_critical_surface(self):
        """A grid over both faces: the critical circle lies on the declared
        face, and the switch off lets the other one compete again."""
        from ogr_slip2d.analysis_runner import build_method
        from ogr_slip2d.search import GridSearch
        from ogr_slip2d.surface import SlipCircle

        def critical_side(p):
            met = build_method(p, "bishop_simplified", 30)
            gs = GridSearch(method=met, num_slices=30, min_area=0.0)
            best = None
            for cx in (22.0, 24.0, 26.0, 2 * MID - 22.0, 2 * MID - 24.0,
                       2 * MID - 26.0):
                for r in (12.0, 13.0, 14.0):
                    res = gs.evaluate_circle(p, SlipCircle(
                        centre_x=cx, centre_y=17.0, radius=r))
                    if res is not None and res.is_valid and (
                            best is None or res.fos < best[0]):
                        best = (res.fos, cx)
            return "left" if best[1] < MID else "right"

        assert critical_side(_embankment(True)) == "right"
        assert critical_side(_embankment(False)) == "left"
