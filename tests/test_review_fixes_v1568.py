# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.568: three defects an independent review of 0.1.556-0.1.566 found, each
one a number that depended on something it must not depend on.

The invariants
--------------
1. **A sheet with no anchored end holds the same faces whichever end was
   drawn first.** D480 (0.1.557) made the force of a geosynthetic with
   ``anchorage == "none"`` independent of its drawing order; the faces D492
   (0.1.559) adds its force back on, for Spencer's and GLE's thrust test,
   were still taken between the crossing and its ``head``. Drawn from the
   back, the head lay in the stable ground and no face was held.
2. **The Tensile Stress Check reads the normal the method used.** Bishop
   and both Janbu publish no solved normal, so the check rebuilds it from
   the slice's vertical equilibrium; on a slice the method solved with zero
   strength (D536, ``details["tension_zero_strength"]``) it rebuilt it with
   the full strength, and judged a normal the method never had.
3. **The excess pore pressure of a slice is the same number in every
   process.** The slicer's ``_excess_over_top`` (the core's ``excess_at``
   since v0.1.634, OGR-Core 0.2.39) summed over a set of load ids, in the
   order of their hashes, which Python seeds per process: measured with
   nine loads ending inside one slice, seeds 0 and 1 gave
   -0x1.645be4cd326adp+2 and -0x1.645be4cd326afp+2. A pool worker and the
   serial run could disagree in the last bit.

The references (rule 1)
-----------------------
Identities, all three: the held faces of a sheet and of its mirror drawing
(and the Spencer factor and admissibility on them) are equal; the check's
effective stress on every slice of Bishop's and both Janbu's results equals
the published ``base_normal_force / l - u`` (the one number D196 made them,
0.1.216); the excess sum is equal, bit for bit, under two hash seeds and in
this process.

Cost: two child processes for the hash seeds (about 2 s), the rest well
under a second.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


# ----------------------------------------------------------------------
# 1. the sheet with no anchored end

def _sheet_model(reversed_sheet):
    from ogr_core.geometry import Vertex
    from ogr_core.support import (ForceApplication, ForceOrientation,
                                  Geosynthetic, SupportInstance)
    from test_support_held_faces_v1559 import _model
    p = _model(supported=False)
    st = Geosynthetic(tensile_capacity=4000.0, strip_coverage=100.0,
                      connection_strength=0.0, anchorage="none",
                      adhesion=200.0, friction_angle_interface=25.0)
    head, tail = (0.0, 12.0), (35.7392555726955, 2.42369533120673)
    if reversed_sheet:
        head, tail = tail, head
    p.support_types = [st]
    p.supports = [SupportInstance(
        type_id="geosynthetic", type_ref=st.id, head=Vertex(*head),
        tail=Vertex(*tail), force_application=ForceApplication.ACTIVE,
        orientation=ForceOrientation.PARALLEL_TO_SUPPORT)]
    return p


class TestTheSheetHoldsTheSameFaces:

    def test_the_held_faces_do_not_depend_on_the_drawing(self):
        from ogr_slip2d.support_integration import resolve_support_terms
        from test_support_held_faces_v1559 import _right_mass
        _p, cand, sl = _right_mass()
        a = resolve_support_terms(_sheet_model(False), cand, sl, 1.0)
        b = resolve_support_terms(_sheet_model(True), cand, sl, 1.0)
        assert a.held_boundaries, "the premise: the sheet holds some faces"
        assert [k for k, _ in a.held_boundaries] == [
            k for k, _ in b.held_boundaries]
        # the force itself is D480's, equal to rounding: the crossing is
        # computed from the other end
        for (_, ha), (_, hb) in zip(a.held_boundaries, b.held_boundaries):
            assert abs(ha - hb) <= 1e-12 * abs(ha)

    def test_nor_does_spencer(self):
        from ogr_slip2d.methods import method_registry
        from ogr_slip2d.search import GridSearch
        from test_support_held_faces_v1559 import _circle
        out = []
        for rev in (False, True):
            g = GridSearch(method=method_registry()["spencer"](),
                           num_slices=30, min_area=0.0)
            r = g.evaluate_circle(_sheet_model(rev), _circle())
            out.append((r.fos, r.admissible,
                        r.slices.slices[0].base_x_left))
        # Equal to rounding, as the held faces above (1e-12): the crossing is
        # computed from the other end. Compared with ``fos.hex()`` until
        # v0.1.570, which held on Windows and failed in the Linux CI (Python
        # 3.11-3.13) on the last bit of the factor.
        assert abs(out[0][0] - out[1][0]) <= 1e-12 * abs(out[0][0])
        assert out[0][1:] == out[1][1:]

    def test_a_bolt_drawn_backwards_still_holds_nothing(self):
        # The rule did not leak to supports that do have a head.
        from ogr_slip2d.support_integration import resolve_support_terms
        from test_support_held_faces_v1559 import _model, _right_mass
        _p, cand, sl = _right_mass()
        assert resolve_support_terms(_model(reversed_bolt=True), cand, sl,
                                     1.0).held_boundaries == ()


# ----------------------------------------------------------------------
# 2. the Tensile Stress Check on a base with zero strength

class TestTheCheckReadsTheMethodsNormal:

    def test_bishop_and_janbu(self):
        from ogr_slip2d import checks
        from test_tension_zero_strength_v1561 import _run
        for mid in ("bishop_simplified", "janbu_simplified",
                    "janbu_corrected"):
            r = _run(mid)
            floored = r.details.get("tension_zero_strength")
            assert floored, (mid, "the premise: some bases are floored")
            sl = r.slices.slices
            assert checks._solved_normals(r, len(sl)) is None, mid
            published = [n / s.base_length - s.pore_pressure
                         for n, s in zip(r.base_normal_force, sl)]
            got = checks.base_effective_stresses(r)
            for i, (a, b) in enumerate(zip(got, published)):
                assert abs(a - b) <= 1e-9 * max(1.0, abs(b)), (mid, i, a, b)

    def test_malformed_details_say_nothing(self):
        from types import SimpleNamespace
        from ogr_slip2d.checks import _floored_slices
        for raw in (None, "1,2", 3, [True, 2.0, 1]):
            got = _floored_slices(SimpleNamespace(
                details={"tension_zero_strength": raw}))
            assert got == (frozenset({1}) if isinstance(raw, list)
                           else frozenset()), raw


# ----------------------------------------------------------------------
# 3. the excess pore pressure under a load edge

_CHILD = r"""
import sys
sys.path.insert(0, {tests!r})
from test_review_fixes_v1568 import _excess
print(_excess().hex())
"""


def _excess_project(only=None):
    from ogr_core.geometry import Vertex
    from ogr_core.loads import (DistributedLoad, LoadDistribution,
                                LoadOrientation)
    from ogr_core.project import Project
    p = Project("excess")
    for k in range(9):
        if only is not None and k != only:
            continue
        a = 10.0 + 0.37 * k
        ld = DistributedLoad(
            start=Vertex(a, 0.0), end=Vertex(a + 3.1 + 0.11 * k, 0.0),
            magnitude_1=3.3 + 1.7 * k, magnitude_2=11.1 / (k + 1),
            distribution=LoadDistribution.TRAPEZOIDAL,
            orientation=LoadOrientation.VERTICAL)
        ld.creates_excess_pore_pressure = True
        ld.id = "load-%d" % k            # fixed: only the hash seed varies
        p.add_distributed_load(ld)
    return p


def _material():
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    m = Material(name="m", unit_weight=20.0,
                 strength=MohrCoulomb(cohesion=5.0, friction_angle=25.0))
    m.b_bar = 1.0
    return m


def _excess(only=None):
    from ogr_core.hydraulic.excess_pore_pressure import excess_at
    p, m = _excess_project(only), _material()
    p.settings.groundwater.excess_pore_pressure = True
    m.undrained_behaviour = True
    return excess_at(p, m, 12.0, -1.0, 0.0, slice_width=4.0,
                     interval=(10.0, 14.0))


class TestTheExcessIsTheSameEverywhere:

    def test_under_two_hash_seeds(self):
        tests = str(Path(__file__).parent)
        code = _CHILD.format(tests=tests)
        out = []
        for seed in ("0", "1"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            r = subprocess.run([sys.executable, "-c", code], env=env,
                               capture_output=True, text=True, timeout=120)
            assert r.returncode == 0, r.stderr
            out.append(r.stdout.strip())
        assert out[0] == out[1] == _excess().hex(), out
