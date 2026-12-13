# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.535 (D254) — a λ search that does not close is re-solved once with its
two branches converged a hundred times tighter than the outer tolerance.

THE DEFECT. Spencer and GLE look for the λ where the force and the moment
factors agree, ``|g| = |F_f - F_m| < tolerance``, and ``GLESystem`` stopped
each branch at ``|F_new - F_old| < tolerance`` — the same number. A
fixed-point iteration contracting at a rate r stops up to ``tol*r/(1 - r)``
from its root (Isaacson and Keller 1966, section 3.1), so near r = 1 the
branch values carry an error wider than the band the outer search is aiming
at, and which side of it they land on depends on where each branch started.
On the four-vertex candidate of Sarma problem 3 of the verification bank
(tolerance 0.005) F_m jumps from 1.839938 to 1.799984 across two adjacent
doubles of λ 0.507382 while both, converged to 1e-9, are 1.80294: g is
discontinuous at the inner tolerance only, the secant halves the bracket to
1.4e-15 without crossing a root, and Spencer answered ``lambda_not_closed``
on the very surface that is Bishop's critical in that Block Search.

THE INVARIANTS, NONE OF THEM A SNAPSHOT.

* the identity of D146: at the λ the retry returns, the two branches
  converged to 1e-10 — far below anything the engine uses — agree to better
  than the outer tolerance. A retry that "closed" on branch noise would fail
  this, and it is checked on three witnesses: the Sarma candidate with the
  engine as shipped, and the D146 and D153 circles of problem 059 with the
  D145 acceptance off, which is how those files make the exit happen;
* rule 7: with ``LAMBDA_UNCLOSED_REFINE`` off the ``lambda_not_closed`` of
  0.1.534 comes back, and a retry that does not close changes nothing at all
  (same factor, reason, message and iteration count);
* nothing that closes at the first attempt is touched: GLE closes the same
  candidate on its own, and it is identical with the switch on and off;
* the factor is put back: the method object ends every call at one.

WHAT THE BANK SAID (0.1.534, every Spencer and GLE evaluation of the
searches of 182 and 141 models, the census of the bank root
``_tools/censo_lambda_d143_d254.py``): 2730 and 1480 surfaces fail to close,
none of them a critical; at 0.01 the retry closes 652 and 87 by the
bracketed exit (6 and 1 more only by the reserve exit, refused), and the one
minimum that moves is the Sarma 3 Block Search under Spencer, 2.224 -> 1.591.

Why the model is written out: ``tests/`` cannot reach the bank. The compact
form below reproduces the bank's ``modelo.ogr`` on the candidate bit for bit
(1.5912881296705221 with the retry, 1.8321345272720286 without), measured
before any assertion was written. Every case solves one or two surfaces of
30 or 50 slices; the identity solves the branches once more at one λ.
"""
from __future__ import annotations

import contextlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_lambda_closure_v1180 import (  # noqa: E402
    CIRCULO, N_DOVELAS, TOL_FICHA, _pair_off, _slope, _wall_inside_a_slice,
)
from test_lambda_floor_v1184 import CIRCULO_GLE  # noqa: E402

#: The four vertices of the Sarma 3 candidate the ficha names, as the Block
#: Search of the bank generates them.
CANDIDATE = [(46.888715005996836, 335.45640792554207),
             (50.47310031550519, 331.8720226160337),
             (107.56008617912839, 342.00318294354304),
             (160.69371904823683, 395.1368158126515)]

#: The tolerance the bank model declares, and the one the defect lives at.
TOL_SARMA = 0.005

#: Spencer's ``lambda_not_closed`` on the candidate with 0.1.534, as the
#: bank's census and the ficha quote it. Compared to 1e-9 and not with ``==``:
#: the last bits of a double move with the platform (v0.1.205).
F_NOT_CLOSED_0534 = 1.8321345272720286

#: Branches converged to this, for the identity. Far below every tolerance
#: the engine is ever run at, and not a tolerance anything is accepted at.
TIGHT = 1e-10

_CACHE: dict = {}


def _no_tension_floor(test):
    """v0.1.562 (D536) -- this file pins how the branch solver of Spencer and GLE
    (``interslice.solve_branch``) behaves on fixtures chosen for a
    pathology of the iteration: runaway thrusts, stalls, cycles, unclosed
    lambdas, on anchored planes and wedges whose bases go deep into tension
    in the passes before a solution. The floor of a base strength that would
    be negative (``methods.base.ZERO_STRENGTH_IN_TENSION``) changes those
    passes and, with them, which pathology each fixture shows; it does not
    change what the machinery under test is for. So the machinery is held to
    its fixtures without the floor, as it was written."""
    import functools

    @functools.wraps(test)
    def run(*args, **kwargs):
        from ogr_slip2d.methods import base
        saved = base.ZERO_STRENGTH_IN_TENSION
        base.ZERO_STRENGTH_IN_TENSION = False
        try:
            return test(*args, **kwargs)
        finally:
            base.ZERO_STRENGTH_IN_TENSION = saved
    return run


def _sarma3():
    """Sarma problem 3 of the bank, compact: four Mohr-Coulomb materials, the
    water table on the spoil/rock contact, 30 slices, tolerance 0.005."""
    from ogr_core.project import Project

    ext = [(-14.294, 206.834), (220.0, 228.0), (220.0, 308.0),
           (220.0, 348.0), (220.001, 353.544), (219.935, 402.131),
           (201.0, 416.0), (167.5, 390.0), (141.0, 410.0), (40.0, 330.0),
           (-25.33, 325.258), (-21.771, 285.877)]

    def bnd(kind, pts, closed=False):
        return {"name": kind, "type": kind,
                "polyline": {"closed": closed,
                             "vertices": [list(q) for q in pts]}}

    def mat(mid, name, c, phi, gamma):
        return {"id": mid, "name": name, "unit_weight": gamma,
                "pore_pressure": "water_table",
                "strength": {"model_id": "mohr_coulomb",
                             "params": {"cohesion": c,
                                        "friction_angle": phi}}}

    return Project.from_dict({
        "format_version": 5, "name": "Sarma 3",
        "settings": {
            "methods": {"enabled_methods": ["spencer",
                                            "gle_morgenstern_price"],
                        "num_slices": 30, "tolerance": TOL_SARMA,
                        "max_iterations": 50,
                        "interslice_function": "half_sine"},
            "advanced": {"min_lambda": -0.1, "max_lambda": 6.0,
                         "initial_fos": 1.0}},
        "boundaries": [
            bnd("EXTERNAL", ext, True),
            bnd("MATERIAL", [(-21.771, 285.877), (220.0, 308.0)]),
            bnd("MATERIAL", [(40.0, 330.0), (107.5, 342.0), (220.0, 348.0)]),
            bnd("MATERIAL", [(107.5, 342.0), (220.001, 353.544)]),
            bnd("WATER_TABLE", [(-25.33, 325.258), (40.0, 330.0),
                                (107.5, 342.0), (220.0, 348.0)])],
        "materials": [mat("basal", "Tight Basal Rock", 500.0, 45.0, 24.0),
                      mat("fr", "FR GCM Rock", 450.0, 42.0, 24.0),
                      mat("2s", "Spoil Cat.2S", 15.0, 23.0, 20.0),
                      mat("2u", "Spoil Cat.2U", 30.0, 28.0, 18.0)],
        "region_assignments": [
            {"x": 100.0, "y": 257.0, "material_id": "basal"},
            {"x": 97.7, "y": 316.6, "material_id": "fr"},
            {"x": 150.2, "y": 345.0, "material_id": "2s"},
            {"x": 100.0, "y": 350.0, "material_id": "2u"},
            {"x": 190.0, "y": 390.0, "material_id": "2u"}],
    })


@contextlib.contextmanager
def _switch(on=True, factor=None):
    """The retry on or off, and optionally its factor, restored by hand: the
    runner has no ``monkeypatch`` and does not run ``teardown_method``."""
    import ogr_slip2d.interslice as interslice

    keep_on = interslice.LAMBDA_UNCLOSED_REFINE
    keep_f = interslice.UNCLOSED_REFINE_FACTOR
    interslice.LAMBDA_UNCLOSED_REFINE = on
    if factor is not None:
        interslice.UNCLOSED_REFINE_FACTOR = factor
    try:
        yield
    finally:
        interslice.LAMBDA_UNCLOSED_REFINE = keep_on
        interslice.UNCLOSED_REFINE_FACTOR = keep_f


def _cls(method_id):
    from ogr_slip2d.methods.gle import GLEMorgensternPrice
    from ogr_slip2d.methods.spencer import Spencer

    return Spencer if method_id == "spencer" else GLEMorgensternPrice


def _sarma_run(method_id="spencer"):
    """``(project, evaluator, surface)`` on the candidate."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.analysis_runner import build_evaluator
    from ogr_slip2d.surface import SlipSurface

    if ("sarma", method_id) not in _CACHE:
        p = _sarma3()
        ev = build_evaluator(p, method_id, num_slices=30)
        surf = SlipSurface(polyline=Polyline(
            vertices=[Vertex(x, y) for x, y in CANDIDATE], closed=False))
        _CACHE[("sarma", method_id)] = (p, ev, surf)
    return _CACHE[("sarma", method_id)]


def _sarma(method_id="spencer", on=True, factor=None):
    p, ev, surf = _sarma_run(method_id)
    with _switch(on, factor), p.regions_frozen():
        return ev.evaluate_surface(p, surf)


def _witness(method_id):
    """A D146 / D153 witness of problem 059 with the D145 acceptance off
    (that is how those files make the exit happen) and the retry ON."""
    from ogr_slip2d.analysis_runner import build_search
    from ogr_slip2d.surface import SlipCircle

    circle = CIRCULO if method_id == "spencer" else CIRCULO_GLE
    with _pair_off():
        # ``_pair_off`` turns the retry off since 0.1.535, so that the files
        # it serves keep their exit; here the retry is the point.
        # v0.1.546 (D474) -- on the slicing of the witness, see
        # ``test_lambda_closure_v1180._wall_inside_a_slice``
        with _switch(True), _wall_inside_a_slice():
            p = _slope(TOL_FICHA, N_DOVELAS)
            return build_search(p, method_id).evaluate_surface(
                p, SlipCircle(*circle))


def _branches_at(method_id, lam, tolerance, run):
    """``(F_f, F_m)`` at ``lam`` with both branches converged to ``TIGHT``.

    The grid is cut to the one λ and the inner tolerance factor set so the
    branches converge to ``TIGHT``; a spy on ``_inner_solve`` reads the pair
    the engine itself solves there. What the search does after that one
    sample (no bracket, the reserve exit) is irrelevant and not read. A
    factor other than one also keeps the retry out of this solve.
    """
    cls = _cls(method_id)
    calls: list = []
    orig_inner, orig_grid = cls._inner_solve, cls.lambda_grid

    def spy(self, slices, lam_, system, _o=orig_inner):
        ff, fm = _o(self, slices, lam_, system)
        calls.append((lam_, ff, fm))
        return ff, fm

    cls._inner_solve = spy
    cls.lambda_grid = lambda self: [lam]
    cls._inner_tolerance_factor = TIGHT / tolerance
    try:
        run()
    finally:
        cls._inner_solve = orig_inner
        cls.lambda_grid = orig_grid
        del cls._inner_tolerance_factor     # back to the base-class default
    hits = [(ff, fm) for x, ff, fm in calls if x == lam]
    assert hits, "the spy never saw the engine solve λ = %r" % lam
    return hits[0]


# ======================================================================
class TestTheCandidateCloses:
    """The Sarma 3 candidate of the ficha, with the engine as shipped."""

    @_no_tension_floor
    def test_spencer_closes_it(self):
        r = _sarma("spencer")
        assert r.converged and r.is_valid, (
            "Spencer still answers %r on the candidate" % r.reason)
        assert r.reason == ""
        tol = r.details.get("lambda_refined_tolerance")
        assert tol is not None and abs(tol - TOL_SARMA * 0.01) < 1e-15, (
            "the retry should say the tolerance its branches ran at: %r"
            % (tol,))
        # What the failed first attempt spent, kept apart from the retry's
        # own count: the 56 iterations the ficha quotes.
        off = _sarma("spencer", on=False)
        assert r.details.get("lambda_first_attempt_iterations") == \
            off.iterations

    @_no_tension_floor
    def test_the_root_is_a_root(self):
        """The identity of D146, at branches 1e-10 tight."""
        r = _sarma("spencer")
        lam = r.details["lambda"]
        p, ev, surf = _sarma_run("spencer")

        def run():
            with p.regions_frozen():
                ev.evaluate_surface(p, surf)

        ff, fm = _branches_at("spencer", lam, TOL_SARMA, run)
        assert abs(ff - fm) < TOL_SARMA, (
            "at λ = %.9f the branches converged to 1e-10 are %.6f and %.6f: "
            "the retry closed on branch noise, not on a root" % (lam, ff, fm))
        # And the factor it published is that root's, within the band the
        # outer tolerance allows.
        assert abs(r.fos - 0.5 * (ff + fm)) < TOL_SARMA

    @_no_tension_floor
    def test_off_it_is_the_exit_of_0_1_534(self):
        """Rule 7."""
        r = _sarma("spencer", on=False)
        assert not r.converged and r.reason == "lambda_not_closed"
        assert abs(r.fos - F_NOT_CLOSED_0534) < 1e-9, r.fos
        assert "lambda_refined_tolerance" not in r.details

    @_no_tension_floor
    def test_a_retry_that_does_not_close_changes_nothing(self):
        """Factor 1: the retry re-solves the same search and fails the same
        way, and what comes back is the first answer, untouched."""
        off = _sarma("spencer", on=False)
        same = _sarma("spencer", on=True, factor=1.0)
        assert not same.converged and same.reason == off.reason
        assert same.fos == off.fos and same.iterations == off.iterations
        assert same.error_message == off.error_message
        assert "lambda_refined_tolerance" not in same.details

    @_no_tension_floor
    def test_a_spy_on_the_class_does_not_break_it(self):
        """The first version read ``Spencer.compute_fos.__wrapped__`` at call
        time and raised AttributeError under the bank's A/B spies, which
        wrap that class attribute with a plain function."""
        cls = _cls("spencer")
        orig = cls.compute_fos
        seen = []

        def spy(self, project, surface, slices, _o=orig):
            seen.append(1)
            return _o(self, project, surface, slices)

        cls.compute_fos = spy
        try:
            r = _sarma("spencer")
        finally:
            cls.compute_fos = orig
        assert seen, "the spy never ran, so this case measures nothing"
        assert r.converged and r.details.get("lambda_refined_tolerance")

    @_no_tension_floor
    def test_the_factor_is_put_back(self):
        from ogr_slip2d.methods.base import LEMMethod

        p, ev, surf = _sarma_run("spencer")
        r = _sarma("spencer")
        assert r.details.get("lambda_refined_tolerance") is not None, (
            "the retry did not run, so this case measures nothing")
        assert LEMMethod._inner_tolerance_factor == 1.0
        assert "_inner_tolerance_factor" not in vars(_cls("spencer"))
        assert isinstance(ev.method, LEMMethod)
        assert "_inner_tolerance_factor" not in vars(ev.method), (
            "the retry left its factor on the method object")


class TestOnlyTheBracketedExitCounts:
    """The helper itself, on stubs: a retry that "converges" by the reserve
    exit (``|g|`` under ``FALLBACK_RESIDUAL_LIMIT``, four times 0.005) or
    that overflows hands back the first answer. Found by the adversarial
    review of 0.1.535; the bank never produced either, so they are built."""

    class _Method:
        tolerance = TOL_SARMA
        _inner_tolerance_factor = 1.0

    class _Result:
        def __init__(self, converged, fell_back, iterations=3):
            self.fos, self.converged = 1.5, converged
            self.iterations = iterations
            self.details = {"lambda_search_fell_back": fell_back}

    def _refine(self, raw):
        from ogr_slip2d.interslice import refine_unclosed_lambda

        first = self._Result(False, False, iterations=56)
        with _switch(True):
            return first, refine_unclosed_lambda(
                self._Method(), raw, None, None, None, first)

    @_no_tension_floor
    def test_a_reserve_exit_is_not_a_closure(self):
        first, out = self._refine(lambda *a: self._Result(True, True))
        assert out is first, "a reserve-exit 'convergence' was published"

    @_no_tension_floor
    def test_an_overflow_keeps_the_first_answer(self):
        def raw(*a):
            raise OverflowError("only the tighter branches get here")

        first, out = self._refine(raw)
        assert out is first

    @_no_tension_floor
    def test_a_bracketed_closure_is_published(self):
        """CONTROL for the two above: the stub path does publish."""
        first, out = self._refine(lambda *a: self._Result(True, False))
        assert out is not first and out.converged
        assert out.details["lambda_first_attempt_iterations"] == 56


class TestWhatClosesIsNotTouched:
    """CONTROL. The retry lives on the exit that does not close."""

    @_no_tension_floor
    def test_gle_closes_the_candidate_on_its_own(self):
        on = _sarma("gle_morgenstern_price", on=True)
        off = _sarma("gle_morgenstern_price", on=False)
        assert on.converged and off.converged
        assert on.fos == off.fos
        assert on.details["lambda"] == off.details["lambda"]
        assert on.iterations == off.iterations
        assert "lambda_refined_tolerance" not in on.details


class TestTheWitnessesOfD146AndD153:
    """The circles those files build their exit on close with the retry, and
    on a root: the premature acceptance of D145 undone by tightening, which
    is what the refutation in ``test_lambda_closure_v1180`` predicts."""

    def _check(self, method_id):
        r = _witness(method_id)
        assert r.converged, "%s: the retry did not close its witness (%r)" % (
            method_id, r.reason)
        assert r.details.get("lambda_refined_tolerance") is not None
        lam = r.details["lambda"]

        def run():
            _witness(method_id)

        ff, fm = _branches_at(method_id, lam, TOL_FICHA, run)
        assert abs(ff - fm) < TOL_FICHA, (
            "%s: at λ = %.9f the 1e-10 branches are %.7f and %.7f"
            % (method_id, lam, ff, fm))

    @_no_tension_floor
    def test_spencer_d146(self):
        self._check("spencer")

    @_no_tension_floor
    def test_gle_d153(self):
        self._check("gle_morgenstern_price")
