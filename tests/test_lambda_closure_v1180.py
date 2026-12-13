# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""v0.1.180 (D146) — when the λ search fails, it says that λ is what failed.

WHAT INVARIANT THIS PROTECTS. Spencer and GLE find their answer by bracketing
the inter-slice inclination λ where the force and the moment factors of safety
agree, and then refining that bracket with a secant. The refinement has two
early exits — ``|g_hi - g_lo| < 1e-12`` and ``|g_new| < tolerance`` — and when
neither fires it spends the whole of ``max_iterations`` and hands back a
result. Until this version that result carried ``REASON_NOT_CONVERGED`` and
``NOT_CONVERGED_NOTE``, which is the code AND the sentence that Bishop and
Janbu give for their own, unrelated loop: "the factor of safety iteration did
not converge". Two loops that fail for unrelated reasons cannot be told apart
by a caller that groups by reason, and grouping is the entire purpose of those
constants (D56). Worse, ``analysis_runner.lambda_fallback_notes`` was gated
behind ``lambda_search_fell_back``, so the one exit of this search with most
to explain was the only one that narrated nothing at all.

WHAT THE FICHA ASKED FOR, AND WHAT THE MEASUREMENT SAID INSTEAD. D146 reports
that on the published circle of verification problem 059, stripped of its
support and at a tolerance of 5e-5, the moment branch is BISTABLE — two fixed
points 0.9 % apart, 0.557124544 and 0.552329138, alternating between two
adjacent doubles of λ — so that g jumps sign without crossing zero and the
secant burns its 50 iterations. The numbers reproduce exactly. The mechanism
does not survive being measured:

  * at that λ the moment branch has ONE attractor, not two. Started from nine
    values of F between 0.3 and 3.0 it lands on 0.557096 to 0.557239 every
    time, all ``converged=True`` and none rescued. Those nine agree to 2.6e-4
    of each other, which is thirty times closer together than any of them is
    to 0.552329138 — the spread of one fixed point, not the gap between two;
  * over thirteen ADJACENT doubles of λ the engine as shipped returns one
    value of F_m, on pass 27 in all thirteen. With ``BRANCH_PAIR_TIGHTEN``
    and ``BRANCH_PAIR_SETTLE`` off it returns two, and the second is admitted
    on pass ELEVEN. 0.552329138 is not a fixed point at all: it is the
    premature acceptance of D145, an alternating step sequence sneaking under
    a loose tolerance, seen from the outside;
  * and the tie-breaker is the tolerance. With those switches off the failure
    exists at 5e-5 and at NO other tolerance measured — 1e-3, 5e-4, 1e-4,
    1e-5, 1e-6 and 1e-7 all close, and the loose ones close near 0.5523 while
    the tight ones close near 0.5594. A real discontinuity of g does not care
    what tolerance you ask for; a premature acceptance is undone by tightening
    it, and that is what happens.

So D146 is D145 seen from the λ loop, and v0.1.179 closed it without anyone
noticing. What this version fixes is the half that is independent of the
refuted mechanism: the exit itself, which could not say what it was.

HOW THE RULE 7 GATE WAS BUILT, because a test of a defect that cannot see the
defect is the trap this project has now walked into ten times (D101, D103,
D118, D127, D129). This change has no switch of its own and does not need one:
the pre-change tree is reachable from here as "the reason is the shared one",
so every case that claims a difference asserts against the string the engine
used to give. The witness that makes the failing exit happen at all is
``_pair_off()``, the in-process switch D145 already ships, and that is said
out loud rather than hidden — see the last class.

WHICH CASES MEASURE THE CHANGE AND WHICH ARE CONTROL, counted rather than
asserted and NAMED rather than counted, because a file that only gives a tally
will be read as one where every case discriminates. Measured against the tree
of 0.1.179 with only this file added: 6 of the 18 FAIL and 12 PASS.

FOUR fail on a measured difference, which is the real coverage:

* ``test_the_reason_is_not_the_one_bishop_and_janbu_give`` — there the λ
  search answers ``not_converged``, the string of another loop;
* ``test_the_message_names_the_residual_the_width_and_the_iterations`` — there
  the sentence is "The factor of safety iteration did not converge within the
  maximum number of iterations", which does not contain the character λ;
* ``test_the_note_reaches_the_user`` — there the note list comes back empty,
  because the gate asks ``lambda_search_fell_back`` and a bracket WAS found;
* ``test_the_three_keys_are_there_when_it_does_not_close`` — there it names
  the key that is missing.

TWO fail on the ABSENCE of a symbol rather than on a number:
``test_the_reason_is_declared`` (no such constant) and
``test_the_residual_is_none_when_a_root_was_closed`` (KeyError). That is WEAK
discrimination and is labelled rather than counted as strength.

THREE of the twelve that pass are MEANT to, and would be broken if they moved:
``test_the_factor_does_not_move`` and ``test_the_factor_of_the_solved_root_
does_not_move_either`` pin that neither exit's number budged, and the third
described what was NOT done — the early cut of D153.

That tally is measured against 0.1.179 and stays as measured. v0.1.184 DID the
early cut, so the third case was re-anchored and split in two,
``test_the_bracket_floor_no_longer_re_solves_the_same_lambda`` and
``test_the_fichas_thirty_per_cent_was_never_the_floor``, which is why this file
now holds 19 cases and not the 18 the count above walks. The split is what says
the two numbers were never the same one: three calls sat at the floor of the
double and fourteen sit inside the ficha's 1e-12 window, and only the first
three are no-ops anybody can prove.
The three cases of ``TestTheJumpWasAPrematureAcceptance`` pass on both trees
on purpose: they are about whose defect this was — D145's — and not about this
version, so a difference there would mean the refutation had stopped holding.
The rest are the declared CONTROL classes.

THE EXIT IS DORMANT IN THE VERIFICATION BANK, and publishing that zero is the
point rather than an embarrassment. The census ``_tools/cierre_lambda_d146.py``
walked 344 rows over 79 problems — 236 archived critical surfaces and 108
published ones, 18 skipped with their reason — and NOT ONE takes this exit on
the engine as shipped. Not at the tolerance each problem declares, and not at
a forced 1e-8 either, which is ten thousand times tighter than the bank's own.
With the two D145 switches off it takes it once, on the archived Spencer
critical of problem 027, with the bracket collapsed to 8.0e-14 and a residual
of 11.6 times the tolerance. So the reason this version adds cannot move a
published number, and the changelog says so with the denominator in front.

WHY THE FIXTURE IS WRITTEN IN CODE. ``tests/`` cannot reach the verification
bank, and it should not: a test that needs a directory outside the repository
is a test that fails on a clean machine. The slope below is problem 059 —
seven profile vertices, a 24-vertex water table, one cohesionless sand — and
it reproduces the bank DIGIT FOR DIGIT: 0.559260053369 against the bank's own
model on the same circle, with the same 50 slices, the same mass (x from
-40.75818 to 12.60680) and the same Σu·l. That check was run before any of the
assertions below were written.

WHAT THIS FILE DOES NOT CLAIM, said out loud because promising more coverage
than a change delivers is what cost this project two versions in v0.1.82-84:

* no assertion here fixes a factor of safety against a reference value. Every
  numeric claim is an A/B in one process, an identity, a count of iterations,
  or a comparison against a number this same file computes;
* the early cut is NOT implemented in THIS version. A collapsed bracket spent
  the whole of ``max_iterations`` before saying so, and
  ``TestWhatThisDoesNotFix`` pinned that it did, so that the day someone added
  the cut this file would tell them what they changed. That day was v0.1.184
  (D153), and the case below now measures what it moved -- including the fact
  that the "17 calls, 30 %" the ficha published was a 1e-12 window and not the
  floor of the double;
* nothing here says which fixed point is "physical". The question the ficha
  asked has no object: there is one;
* the mass evaluated is the FUSED one that D147 describes, not the 12.58 ft
  arc of figure 59.2. That is the ficha's own configuration, kept on purpose
  so that these numbers can be compared with the ones it published.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import contextlib
import math

# ----------------------------------------------------------------------
# Verification problem 059 — the ficha's own configuration, in code.
# Its support is simply never built: the ficha strips it in memory, and a
# support that is not there cannot be forgotten.
PERFIL = [(-50.0, -30.0), (40.0, -30.0), (40.0, 35.0), (0.0, 20.0),
          (0.0, 0.0), (-10.0, 0.0), (-50.0, -15.0)]
NIVEL = [(-50.0, -15.0), (-10.0, 0.0), (0.0, 0.0), (1.5, 6.2), (3.3, 13.9),
         (5.2, 17.5), (7.1, 19.7), (9.0, 21.2), (10.9, 22.2), (12.8, 23.1),
         (14.7, 23.9), (16.6, 24.6), (18.5, 25.2), (20.4, 25.9), (22.3, 26.6),
         (24.2, 27.3), (26.1, 27.9), (27.9, 28.7), (29.8, 29.4), (31.7, 30.1),
         (33.6, 30.7), (35.5, 31.4), (37.4, 32.1), (40.0, 33.0)]

#: The published circle of figure 59.2, with the radius as published.
CIRCULO = (-30.872, 31.315, 43.975)

#: The tolerance at which the pre-D145 engine fails on this circle, and the
#: one the ficha used. Not a round number and not a choice of this file.
TOL_FICHA = 5e-5

#: The λ the ficha names, as the double the search actually visits.
LAMBDA_SALTO = 0.54247266903303981

#: The two values the ficha calls "two fixed points". The first is the
#: attractor; the second is what the pre-D145 acceptance returned on pass 11.
#:
#: v0.1.545 (D469) -- 0.557124544 and 0.552329138 until 0.1.544, the values
#: the text above quotes. Slice 28 of this circle holds the corner (-10, 0)
#: of the ground, where the water table lies on the ground, and it read
#: 0.888 lbf/ft and 5.70 of ponded water off the chord of its top that stand
#: over nothing. Without it every number here moves by about 1e-4 and no
#: mechanism does, measured as an A/B in one process with
#: ``slicer.PONDED_WATER_ON_REAL_GROUND``: the shipped acceptance admits the
#: attractor on pass 27, with D145 off the premature value comes on pass 11,
#: the solved root closes (λ 0.5508699 -> 0.5508393) and the D145-off exit
#: stays invalid. The owner's decision of 2026-12-05: problem 059 moves.
F_M_ATRACTOR = 0.557074964
F_M_PREMATURO = 0.552273782

#: The slices the bank runs this problem with.
N_DOVELAS = 50

#: How close "did not move" is (v0.1.205). The two factors this file pins
#: were measured on Windows with Python 3.14; on GitHub's Linux with Python
#: 3.12 the same model lands 2e-15 away (0.5592600533686019 for ...025 and
#: 0.5559372612135633 for ...651), which is the last bits of a double moving
#: with the platform's arithmetic, not the engine. What these cases guard is
#: that a change to what an exit SAYS did not move what it is WORTH, and any
#: such move would be many orders above this.
NO_MOVE = 1e-12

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


def _slope(tolerance=TOL_FICHA, n=N_DOVELAS, max_it=None):
    """Problem 059 without its support.

    ``pore_pressure`` is passed as the ENUM and not as the string
    ``"water_table"``, and that is load-bearing rather than tidy:
    :class:`Material` stores whatever it is given without coercing it, so the
    string compares unequal to every member of ``PorePressureType`` and the
    sand comes out DRY with no error of any kind. Measured on this very
    circle: 1.0886090318268722 instead of 0.5592600533686025. The ``.ogr``
    loader coerces (``PorePressureType(data.get(...))``) and the constructor
    does not, which is why a model built in code can silently disagree with
    the same model loaded from disk. Reported in the changelog of this
    version and not fixed here.

    v0.1.192 (D154) — fixed: ``Material`` now converts the string when it is
    written, so both spellings give the wet slope. The enum stays because
    it is the spelling that never depended on that fix;
    ``test_material_enum_coercion_v1192.py`` borrows this very slope to show
    the two agree bit for bit.
    """
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb, PorePressureType
    from ogr_core.project import Project

    p = Project("059")
    ext = Polyline(vertices=[Vertex(x, y) for x, y in PERFIL], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.add_boundary(Boundary(
        polyline=Polyline(vertices=[Vertex(x, y) for x, y in NIVEL]),
        btype=BoundaryType.WATER_TABLE))
    sand = Material(name="Sand", unit_weight=120.0, sat_unit_weight=120.0,
                    strength=MohrCoulomb(cohesion=0.0, friction_angle=30.0),
                    pore_pressure=PorePressureType.WATER_TABLE)
    p.materials = [sand]
    for reg in p.resolve_regions():
        cx, cy = reg.centroid()
        p.assign_material_at(cx, cy, sand.id)
    p.settings.groundwater.pore_fluid_unit_weight = 62.4
    p.settings.methods.num_slices = n
    p.settings.methods.tolerance = tolerance
    # v0.1.184 (D153) -- the budget, left ALONE when nothing asks for it, so
    # that every call written before this parameter existed still builds the
    # same project byte for byte. ``test_lambda_floor_v1184`` needs to vary it
    # because that is where the cut it measures actually bites, and a second
    # copy of this slope would be a second copy of the D154 trap above.
    if max_it is not None:
        p.settings.methods.max_iterations = max_it
    return p


@contextlib.contextmanager
def _wall_inside_a_slice():
    """The slicing every case here was measured on, in this process.

    v0.1.546 (D474) -- since then a dry vertical face of the ground inside
    the mass is a slice boundary (``slicer.DRY_FACE_CUTS``), and the wall of
    this slope (x = 0, from 0 to 20) is one. On that slicing Spencer closes
    λ on this circle even with the acceptance of 0.1.178 put back
    (``_pair_off``): 0.5589158434021988 at 5e-5, valid and converged, for
    the 0.5592039886184872 of the wall inside slice 38. The state D145, D146
    and D153 are about stops happening there, and the cases of this file and
    of ``test_lambda_floor_v1184.py`` would measure nothing. What they guard
    is the λ machinery, and this slicing is their witness, not problem 059
    itself: the owner's decision of 2026-12-05 was to keep the witness and
    not re-anchor a number. The new slicing of 059 is
    ``test_dry_face_slicing_v1546.py``'s and ``d474()``'s. A tree without
    the switch has nothing to turn off. Restored by hand (rule 5)."""
    from ogr_slip2d import slicer
    keep = getattr(slicer, "DRY_FACE_CUTS", None)
    if keep is None:
        yield
        return
    slicer.DRY_FACE_CUTS = False
    try:
        yield
    finally:
        slicer.DRY_FACE_CUTS = keep


def _evaluate(tolerance=TOL_FICHA, method_id="spencer", n=N_DOVELAS,
              max_it=None):
    """The circle through the SAME door the search uses.

    ``build_search(...).evaluate_surface(...)`` and not ``compute_fos`` on a
    bare circle: a ``SlipCircle`` built from a centre and a radius arrives
    unresolved, and this circle cuts the ground more than twice, so the
    slicer would take the first mass from the left rather than the one the
    bank measured. Same door, same mass, same digits.
    """
    from ogr_slip2d.analysis_runner import build_search
    from ogr_slip2d.surface import SlipCircle

    p = _slope(tolerance, n, max_it)
    with _wall_inside_a_slice():
        return build_search(p, method_id).evaluate_surface(
            p, SlipCircle(*CIRCULO))


def _system(tolerance=TOL_FICHA):
    """The ``GLESystem`` the METHOD builds, captured off the class.

    Captured and not rebuilt: the system is a local of ``compute_fos`` and no
    public door returns it, while ``_inner_solve`` receives it as its fourth
    argument. The spy annotates and forwards the call untouched, so the
    engine's own answer cannot differ from the one the bank measured. Cached
    because building it slices the surface, and several classes below want
    the same one.
    """
    from ogr_slip2d.methods.spencer import Spencer
    from ogr_slip2d.analysis_runner import build_search
    from ogr_slip2d.surface import SlipCircle

    if tolerance in _CACHE:
        return _CACHE[tolerance]
    grab: list = []
    orig = Spencer._inner_solve

    def spy(self, slices, lam, system, _o=orig, _g=grab):
        if not _g:
            _g.append(system)
        return _o(self, slices, lam, system)

    Spencer._inner_solve = spy
    try:
        p = _slope(tolerance)
        with _wall_inside_a_slice():
            build_search(p, "spencer").evaluate_surface(
                p, SlipCircle(*CIRCULO))
    finally:
        Spencer._inner_solve = orig
    assert grab, "no inner solve happened: the fixture stopped exercising λ"
    _CACHE[tolerance] = grab[0]
    return grab[0]


def _moment(system, lam, f0=None):
    """The moment branch at one λ, from the engine's own solver."""
    from ogr_slip2d.interslice import solve_branch

    return solve_branch(system.rows, system.lambda_boundary(lam),
                        system._moment_fos, system.tolerance,
                        system.initial_fos if f0 is None else f0,
                        max_passes=system.max_passes)


@contextlib.contextmanager
def _pair_off(tighten=True, settle=True):
    """The acceptance of 0.1.178, in this process.

    The runner has no ``monkeypatch`` and does not run ``teardown_method``, so
    the restoring is written out (rule 5). A tree without the switches has
    nothing to turn off, and there the CONTROL cases still mean what they say
    while the discriminating ones fail — which is the point of them.

    v0.1.535 (D254) — and the retry of ``LAMBDA_UNCLOSED_REFINE`` goes off
    with them. This file is about the exit that answers ``lambda_not_closed``,
    and since 0.1.535 that exit re-solves the surface once with the branches
    converged a hundred times tighter. On this witness the retry CLOSES, at
    0.559400 — the side the header above measured every tight tolerance
    closing on ("the tight ones close near 0.5594"), which is the premature
    acceptance being undone exactly as the refutation predicts. Left on, the
    witness would stop producing the state every case here is about; that it
    closes, and where, is asserted in
    ``tests/test_lambda_unclosed_refine_v1535.py``.
    """
    import ogr_slip2d.interslice as interslice
    keep_t = getattr(interslice, "BRANCH_PAIR_TIGHTEN", None)
    keep_s = getattr(interslice, "BRANCH_PAIR_SETTLE", None)
    keep_r = getattr(interslice, "LAMBDA_UNCLOSED_REFINE", None)
    if keep_t is None or keep_s is None:
        yield
        return
    if tighten:
        interslice.BRANCH_PAIR_TIGHTEN = False
    if settle:
        interslice.BRANCH_PAIR_SETTLE = False
    if keep_r is not None:
        interslice.LAMBDA_UNCLOSED_REFINE = False
    try:
        yield
    finally:
        interslice.BRANCH_PAIR_TIGHTEN = keep_t
        interslice.BRANCH_PAIR_SETTLE = keep_s
        if keep_r is not None:
            interslice.LAMBDA_UNCLOSED_REFINE = keep_r


def _adjacent(lam, k=6):
    """``2k+1`` consecutive doubles centred on ``lam``."""
    out = [lam]
    x = lam
    for _ in range(k):
        x = math.nextafter(x, 1.0)
        out.append(x)
    x = lam
    for _ in range(k):
        x = math.nextafter(x, 0.0)
        out.insert(0, x)
    return out


def _trace(tolerance=TOL_FICHA, max_it=None):
    """``(result, every λ the engine actually solved, in order)``.

    The same capture ``_system`` uses, kept separate because this one wants
    the whole list and not the object. It is how the cost claim below is
    MEASURED rather than inferred from ``LEMResult.iterations``, which means
    two different things in this method — the grid samples plus the secant
    turns on this exit, and only the samples on the fallback one.
    """
    from ogr_slip2d.analysis_runner import build_search
    from ogr_slip2d.methods.spencer import Spencer
    from ogr_slip2d.surface import SlipCircle

    traza: list = []
    orig = Spencer._inner_solve

    def spy(self, slices, lam, system, _o=orig, _t=traza):
        ff, fm = _o(self, slices, lam, system)
        _t.append(float(lam))
        return ff, fm

    Spencer._inner_solve = spy
    try:
        p = _slope(tolerance, N_DOVELAS, max_it)
        with _wall_inside_a_slice():
            r = build_search(p, "spencer").evaluate_surface(
                p, SlipCircle(*CIRCULO))
    finally:
        Spencer._inner_solve = orig
    return r, traza


def _reason_constant():
    """``REASON_LAMBDA_NOT_CLOSED``, or ``None`` on a tree without it.

    Read with ``getattr`` and not imported at module level ON PURPOSE: an
    ImportError here would turn every case in this file into a collection
    error against the previous tree, and "18 errors" says nothing about which
    cases measure the change. This way the cases that need it fail on the
    value, one by one, and the header above can name them.
    """
    from ogr_slip2d.methods import base

    return getattr(base, "REASON_LAMBDA_NOT_CLOSED", None)


# ======================================================================
class TestTheMomentBranchHasOneFixedPoint:
    """The refutation. CONTROL: true on both trees, and meant to be.

    D146 says the branch is bistable. It is not, and the cheapest way to see
    it is to start the iteration from nine different places: a map with two
    attractors sends different starts to different limits, and this one does
    not. What the nine DO show is the residual gap of a slow contraction that
    ``test_branch_contraction_v1172`` already measures — a branch stopped on a
    step of ``tol`` sits within ``tol*r/(1-r)`` of its root — which is why
    they agree to 2.6e-4 and not to 1e-12.
    """

    @_no_tension_floor
    def test_nine_starts_reach_the_same_attractor(self):
        system = _system()
        vals = []
        for f0 in (0.3, 0.5, 0.5523, 0.5547, 0.5571, 0.6, 1.0, 1.5, 3.0):
            st = _moment(system, LAMBDA_SALTO, f0)
            assert st is not None, "the branch vanished from start F = %g" % f0
            assert st.converged, (
                "the branch from start F = %g did not converge, so this case "
                "is no longer measuring where it lands" % f0)
            assert not st.rescued, (
                "the branch from start F = %g needed the relaxation rescue; "
                "that is a different mechanism and would make the comparison "
                "below mean something else" % f0)
            vals.append(st.fos)
        spread = (max(vals) - min(vals)) / min(vals)
        assert spread < 1e-3, (
            "the nine starts no longer agree (relative spread %.3e): either "
            "the fixture stopped being the one that was measured, or there "
            "really are two attractors now" % spread)

    @_no_tension_floor
    def test_and_it_is_nowhere_near_the_second_value_the_ficha_reports(self):
        system = _system()
        vals = [_moment(system, LAMBDA_SALTO, f0).fos
                for f0 in (0.3, 0.5, 0.6, 1.0, 1.5, 3.0)]
        spread = max(vals) - min(vals)
        gap = abs(F_M_ATRACTOR - F_M_PREMATURO)
        assert gap > 10.0 * spread, (
            "the six starts scatter by %.3e while the ficha's two 'fixed "
            "points' are %.3e apart. They are no longer separable, so this "
            "case can no longer tell one attractor from two." % (spread, gap))
        for v in vals:
            assert abs(v - F_M_ATRACTOR) < abs(v - F_M_PREMATURO), (
                "a start landed closer to %.9f, the value the pre-D145 "
                "acceptance returned, than to the attractor %.9f"
                % (F_M_PREMATURO, F_M_ATRACTOR))


# ======================================================================
class TestTheJumpWasAPrematureAcceptance:
    """Whose defect it was. DISCRIMINATES against the 0.1.178 acceptance.

    Every case here is an A/B in one process against ``_pair_off()``. None of
    them discriminates against the tree of 0.1.179, because none of them is
    about this version's change: they are about WHY the ficha's symptom is
    gone, and the answer is D145.
    """

    @_no_tension_floor
    def test_the_shipped_acceptance_is_single_valued_across_adjacent_doubles(
            self):
        system = _system()
        seen = {round(_moment(system, lam).fos, 9)
                for lam in _adjacent(LAMBDA_SALTO)}
        assert len(seen) == 1, (
            "F_m takes %d values over thirteen ADJACENT doubles of λ: %s. "
            "The engine as shipped returns one." % (len(seen), sorted(seen)))

    @_no_tension_floor
    def test_the_old_acceptance_is_two_valued_and_the_extra_one_is_early(self):
        """The premature value exists only with D145 off, and it is early.

        v0.1.205 — HOW MANY of the thirteen adjacent doubles take each road
        is a one-bit phenomenon, and it depends on the platform: on Windows
        with Python 3.14 (where this was measured) they split between the
        premature value and the attractor; on GitHub's Linux with Python 3.12
        all thirteen take the premature one. This case asserted the split,
        so it failed there for a reason that is not a defect. What it keeps
        is what the refutation of D146 rests on, and holds on both: with the
        acceptance off the premature value appears, it is admitted on an
        EARLIER pass than the shipped acceptance admits the attractor, and
        nothing else appears.
        """
        system = _system()
        shipped = {(round(st.fos, 9), st.passes)
                   for st in (_moment(system, lam)
                              for lam in _adjacent(LAMBDA_SALTO))}
        with _pair_off():
            pairs = {(round(st.fos, 9), st.passes)
                     for st in (_moment(system, lam)
                                for lam in _adjacent(LAMBDA_SALTO))}
        stray = [v for v, _n in pairs
                 if abs(v - F_M_PREMATURO) >= 1e-6
                 and abs(v - F_M_ATRACTOR) >= 1e-6]
        assert not stray, (
            "with the D145 acceptance off, F_m takes values that are neither "
            "the attractor nor the premature one: %s" % sorted(pairs))
        early = [n for v, n in pairs if abs(v - F_M_PREMATURO) < 1e-6]
        assert early, (
            "with the D145 acceptance off, the premature %.9f never appears "
            "over thirteen adjacent doubles: %s. The fixture has stopped "
            "reproducing the ficha." % (F_M_PREMATURO, sorted(pairs)))
        shipped_pass = min(n for _v, n in shipped)
        assert max(early) < shipped_pass, (
            "the premature value is admitted on pass %d, not before the %d "
            "on which the shipped acceptance admits the attractor"
            % (max(early), shipped_pass))

    @_no_tension_floor
    def test_tightening_the_tolerance_undoes_it(self):
        """The tie-breaker, and the reason the word "bistable" does not fit.

        Asking for MORE precision cannot repair a genuine discontinuity of g:
        the jump would still be there, and a tighter tolerance would only make
        the secant refuse it sooner. It repairs a premature acceptance,
        because the step that sneaked under the loose tolerance does not
        sneak under the tight one.
        """
        with _pair_off():
            loose = _evaluate(TOL_FICHA)
            tight = _evaluate(1e-5)
        assert not loose.converged, (
            "with the D145 acceptance off, the λ search now closes at %g. "
            "The fixture has stopped reproducing the ficha." % TOL_FICHA)
        assert tight.converged, (
            "tightening the tolerance from %g to 1e-5 did not undo the "
            "failure, which is what a premature acceptance does and a "
            "discontinuity does not" % TOL_FICHA)
        # Against the tolerance as a literal and NOT against
        # ``details["lambda_tolerance"]``, which this version adds: a case
        # about whose defect this was has to mean the same on both trees.
        assert abs(tight.fos - loose.fos) > 1e-5


# ======================================================================
class TestTheExitSaysWhatDidNotClose:
    """DISCRIMINATES against the tree of 0.1.179. This is the change.

    The witness is built with ``_pair_off()``, and that is stated rather than
    disguised: on the engine as shipped no surface of the verification bank
    reaches this exit — 344 rows, and zero, at the bank's tolerance and at a
    forced 1e-8 alike. What the switch buys is a reachable instance of an exit
    the engine still has, not a defect that is still live.
    """

    def _failing(self):
        with _pair_off():
            return _evaluate(TOL_FICHA)

    @_no_tension_floor
    def test_the_reason_is_not_the_one_bishop_and_janbu_give(self):
        from ogr_slip2d.methods.base import REASON_NOT_CONVERGED

        r = self._failing()
        assert not r.converged, "the fixture stopped producing the failure"
        assert r.reason != REASON_NOT_CONVERGED, (
            "the λ search still answers with %r, which is what Bishop's and "
            "Janbu's factor-of-safety iteration answers with. A caller "
            "grouping by reason cannot tell the two loops apart."
            % REASON_NOT_CONVERGED)
        assert r.reason == _reason_constant(), (
            "expected the λ-closure reason, got %r" % (r.reason,))

    @_no_tension_floor
    def test_the_reason_is_declared(self):
        from ogr_slip2d.methods.base import ALL_REASONS

        reason = _reason_constant()
        assert reason is not None, (
            "there is no REASON_LAMBDA_NOT_CLOSED: a reason born as a loose "
            "string cannot be grouped, and grouping is the point (D56)")
        assert reason in ALL_REASONS, (
            "%r is not in ALL_REASONS, so test_no_number_v1152 will reject "
            "it the first time a run emits it" % reason)

    @_no_tension_floor
    def test_the_message_names_the_residual_the_width_and_the_iterations(self):
        r = self._failing()
        det = r.details or {}
        msg = r.error_message
        assert "λ" in msg, (
            "the message does not mention λ at all, which is the whole "
            "complaint of D146: %r" % msg)
        for numero, nombre in (
                ("%.3g" % det["lambda_residual"], "the residual"),
                ("%.3g" % det["lambda_bracket_width"], "the bracket width"),
                ("%d" % r.iterations, "the iteration count")):
            assert numero in msg, (
                "%s (%s) is not in the message, so a reader cannot tell a "
                "collapsed bracket from a slow one: %r"
                % (nombre, numero, msg))

    @_no_tension_floor
    def test_the_note_reaches_the_user(self):
        from ogr_slip2d.analysis_runner import lambda_fallback_notes

        r = self._failing()
        notes = lambda_fallback_notes(r)
        assert notes, (
            "this exit still narrates nothing. It is gated behind "
            "``lambda_search_fell_back``, which is False here because a "
            "bracket WAS found — and that was the second half of D146.")
        assert any("%.3g" % (r.details or {})["lambda_residual"] in n
                   for n in notes), (
            "the note does not carry the residual: %r" % (notes,))

    @_no_tension_floor
    def test_it_avoids_the_three_substrings_the_bank_reserves(self):
        """The verification bank reads warning text to decide whether D40 is
        still closed, and three substrings are spoken for. The ban is wider
        than it looks: "unstable" contains "stable" and "ahead" contains
        "head", so the test is on the raw text and on its lowercase form.
        """
        from ogr_slip2d.analysis_runner import lambda_fallback_notes

        r = self._failing()
        texto = " ".join(lambda_fallback_notes(r)) + " " + r.error_message
        for crudo in (texto, texto.lower()):
            assert "edge of the search grid" not in crudo
            assert "path_optimize" not in crudo
            assert not ("stable" in crudo and "head" in crudo), (
                "the text contains both reserved substrings: %r" % crudo)


# ======================================================================
class TestTheKeysTheBankWouldCount:
    """DISCRIMINATES. The contract ``_tools/cierre_lambda_d146.py`` reads.

    Same shape as ``test_fallback_origin_v1175.TestTheKeysTheBankCounts``:
    the keys are asserted BY NAME, because a census that looks for a key the
    engine renamed counts zero and reports a clean bill of health.
    """

    @_no_tension_floor
    def test_the_three_keys_are_there_when_it_does_not_close(self):
        with _pair_off():
            r = _evaluate(TOL_FICHA)
        det = r.details or {}
        for clave in ("lambda_residual", "lambda_tolerance",
                      "lambda_bracket_width"):
            assert clave in det, "missing details key %r" % clave
        assert det["lambda_residual"] > det["lambda_tolerance"], (
            "the residual (%r) is not above the tolerance (%r), so this exit "
            "is not the one being measured"
            % (det["lambda_residual"], det["lambda_tolerance"]))
        assert det["lambda_bracket_width"] < 1e-12, (
            "the bracket is %r wide, so it did not collapse and this witness "
            "is measuring the budget exit instead"
            % det["lambda_bracket_width"])
        assert det["lambda_search_fell_back"] is False, (
            "this is the bracketed exit, not the fallback: confusing them is "
            "what made the census of D120 count the wrong rows")

    @_no_tension_floor
    def test_the_residual_is_none_when_a_root_was_closed(self):
        """Deliberate, and the reason is a number.

        Below the tolerance the residual says nothing ``lambda_tolerance``
        does not already say, and writing one there would turn 229 archived
        nulls in the verification bank into values for no defect. So the key
        means the same thing on both exits of this method: present means the
        λ search did not close a root by refinement.
        """
        r = _evaluate(TOL_FICHA)
        assert r.converged, "the fixture stopped closing on the shipped tree"
        assert (r.details or {})["lambda_residual"] is None


# ======================================================================
class TestItVetoesExactlyAsBefore:
    """CONTROL. The change is what the result SAYS, never what it is worth."""

    @_no_tension_floor
    def test_the_factor_does_not_move(self):
        with _pair_off():
            r = _evaluate(TOL_FICHA)
        # 0.5559372612135651 until 0.1.544 (D469, see F_M_ATRACTOR)
        assert math.isclose(r.fos, 0.555828374949494, rel_tol=NO_MOVE,
                            abs_tol=0.0), (
            "the factor this exit hands back moved to %r. This version was "
            "supposed to change the reason and nothing else." % (r.fos,))

    @_no_tension_floor
    def test_it_is_still_invalid(self):
        with _pair_off():
            r = _evaluate(TOL_FICHA)
        assert r.error_message, (
            "the message went empty, which would make this surface VALID and "
            "let it compete for the search minimum — see the note on "
            "``error_message`` being a veto in ``Spencer.compute_fos``")
        assert not r.is_valid


# ======================================================================
class TestASolvedRootStillSaysNothing:
    """CONTROL. A surface whose λ closes must be untouched by all of this."""

    @_no_tension_floor
    def test_no_reason_no_message_no_note(self):
        from ogr_slip2d.analysis_runner import lambda_fallback_notes

        r = _evaluate(TOL_FICHA)
        assert r.converged
        assert r.reason == "", "a solved root grew a reason: %r" % (r.reason,)
        assert r.error_message == ""
        assert lambda_fallback_notes(r) == [], (
            "a solved root now warns about something: %r"
            % (lambda_fallback_notes(r),))

    @_no_tension_floor
    def test_the_factor_of_the_solved_root_does_not_move_either(self):
        r = _evaluate(TOL_FICHA)
        # 0.5592600533686025 until 0.1.544 (D469, see F_M_ATRACTOR)
        assert math.isclose(r.fos, 0.5592039886184872, rel_tol=NO_MOVE,
                            abs_tol=0.0), (
            "the factor on the closing path moved to %r" % (r.fos,))


# ======================================================================
class TestWhatThisDoesNotFix:
    """The half that was reported and NOT corrected (rule 6)."""

    @_no_tension_floor
    def test_the_bracket_floor_no_longer_re_solves_the_same_lambda(self):
        """D153, cut in v0.1.184, and measured from this side of it.

        This case used to pin the ABSENCE of the cut. What it pins now is what
        the cut moved -- and that is NOT the number the ficha published. D153
        said "17 calls, 30 %", measured with a RELATIVE WINDOW OF 1e-12 on
        lambda, which is four orders above the floor of the double (2**-52).
        Thirteen of those seventeen are DISTINCT doubles: lambda does move
        there, only very little. Counted on the calls that repeat a lambda
        EXACTLY, the engine made 4 before the cut and makes 1 after it.

        The one that survives is not this loop's. It is the final
        ``solve(lam_lo)`` of ``spencer.py``, which asks for a pair the loop
        already holds in ``ff_lo, fm_lo`` and never reads.

        v0.1.186 (D159) -- and D159 IS closed now, with this count still at 1,
        which is the whole of what the repair did and did not do. The repeat
        here is a CALL and not a solve: ``solve(lam_lo)`` still runs, still
        goes through ``_inner_solve`` and still hands ``branches`` a pair --
        it simply no longer re-solves the two branches, because
        ``GLESystem.states`` remembers them. So this trace is unchanged BY
        DESIGN, and asserting 1 keeps meaning what it meant: more than 1 would
        say the floor cut stopped firing, and 0 would say the CALL went, which
        is what would move the counters. The number that dropped is branch
        PAIRS, and it is pinned in
        ``tests/test_lambda_state_cache_v1186.py::test_the_final_lambda_is_solved_once``.
        """
        with _pair_off():
            r, traza = _trace(TOL_FICHA)
        assert not r.converged, "the fixture stopped producing the failure"
        ultimo = traza[-1]
        repetidas = sum(1 for lam in traza if lam == ultimo) - 1
        assert repetidas == 1, (
            "%d calls repeat the final lambda exactly, not 1. There were 4 "
            "before the cut of D153; 0 would mean the final CALL went too "
            "(D159 removed the re-solve and kept the call, on purpose), and "
            "more than 1 that the floor cut stopped firing."
            % repetidas)

    @_no_tension_floor
    def test_the_fichas_thirty_per_cent_was_never_the_floor(self):
        """Why the cut is worth 3 calls and not 17, said with the measure.

        The ficha's own script groups the tail of the trace with a relative
        window of 1e-12 and calls the result "a lambda that cannot move". Most
        of that tail is distinct doubles, so the sentence is false for them:
        what grinds there is the bracket halving against a discontinuous g,
        which is D145's subject and was closed in v0.1.179, not the floor of
        the double. Kept as its own case because a version that ships a cut
        has to say what the cut is NOT worth.
        """
        with _pair_off():
            _r, traza = _trace(TOL_FICHA)
        ultimo = traza[-1]
        cola = [lam for lam in traza
                if abs(lam - ultimo) <= 1e-12 * max(1.0, abs(ultimo))]
        assert len(set(cola)) > 10, (
            "only %d of the %d calls inside the ficha's 1e-12 window are "
            "distinct doubles. If that collapses to one, the window and the "
            "floor have become the same thing and this case is moot."
            % (len(set(cola)), len(cola)))

    @_no_tension_floor
    def test_the_exit_is_dormant_on_the_engine_as_shipped(self):
        """The ficha's own witness closes now, and the census found no other.

        344 rows of the verification bank, 236 archived criticals and 108
        published surfaces over 79 problems, and none reaches this exit — at
        the tolerance each problem declares or at a forced 1e-8. This case
        pins the one number of that census that lives inside the repository.
        """
        r = _evaluate(TOL_FICHA)
        assert r.converged and r.reason == "", (
            "the ficha's own configuration fails again on the shipped "
            "engine (reason %r). Either D145 regressed or something new "
            "reopened the jump." % (r.reason,))
