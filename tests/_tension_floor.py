# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.566 (D536) — solve WITHOUT the floor of a base in tension, for the
tests whose fixtures were written before it existed.

The floor, ``tau = max(0, c + sigma' tan phi)``, came in 0.1.560-0.1.563 as
a module switch, ``ogr_slip2d.methods.base.ZERO_STRENGTH_IN_TENSION``, and
some twenty test files turned it off around their tests: they hold solver
machinery (branch rescue, stall, thrust bounds, the lambda edges, memos that
must give the floats of the code they replaced) to fixtures whose bases go
deep into tension, and the floor changes which pathology each fixture
shows, not what the machinery is for. Since 0.1.566 the rule is a project
setting (``settings.advanced.zero_strength_in_tension``, OGR-Core 0.2.27)
that travels with each method object, and those tests reach the solver by
every door there is: ``build_method`` from a project, a method class built
by hand (sometimes before the test runs), a ``GLESystem``, and
``solve_branch`` or ``x0_resisting_pass`` called bare.

:func:`floor_off` closes all of them for the duration of a block, as the
module switch did: the methods' ``zero_strength_in_tension`` and the
systems' ``floor`` read False, whatever was stored, and the two functions
default to False. Everything is put back on the way out (rule 5); a value
stored meanwhile is kept in the instance and reads normally afterwards.

What this does NOT do is test the setting: that it reaches the methods
from the project, and moves the number, is ``test_tension_setting_v1566``.

Not a test file: the runner collects ``test_*.py`` only.
"""
from __future__ import annotations

import contextlib
import functools


@contextlib.contextmanager
def floor_off():
    """Every limit-equilibrium solve inside the block runs without the
    floor of a base in tension."""
    from ogr_slip2d import interslice
    from ogr_slip2d.methods import base, bishop

    method_cls = base.LEMMethod
    name = "zero_strength_in_tension"

    def _store(self, value):
        self.__dict__[name] = value

    # GLESystem has __slots__: its ``floor`` is a member descriptor, which
    # the property below stands in front of and hands every write to.
    slot = interslice.GLESystem.__dict__["floor"]

    def _store_slot(self, value):
        slot.__set__(self, value)

    saved_kw = (interslice.solve_branch.__kwdefaults__["floor"],
                bishop.x0_resisting_pass.__kwdefaults__["floor"])
    had_attr = name in method_cls.__dict__
    method_cls.zero_strength_in_tension = property(lambda self: False,
                                                   _store)
    interslice.GLESystem.floor = property(lambda self: False, _store_slot)
    interslice.solve_branch.__kwdefaults__["floor"] = False
    bishop.x0_resisting_pass.__kwdefaults__["floor"] = False
    try:
        yield
    finally:
        interslice.solve_branch.__kwdefaults__["floor"] = saved_kw[0]
        bishop.x0_resisting_pass.__kwdefaults__["floor"] = saved_kw[1]
        interslice.GLESystem.floor = slot
        if not had_attr:
            delattr(method_cls, name)


def without_floor(test):
    """Decorator form of :func:`floor_off`, for a whole test."""

    @functools.wraps(test)
    def run(*args, **kwargs):
        with floor_off():
            return test(*args, **kwargs)
    return run
