# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""The reason a method has no line of thrust is that method's (v0.1.606, D509).

Invariant: the grey entry of the Query menu and the message of the overlay
say the same reason, and it is true of the method on screen. With Sarma's
method the entry said the line is only for the methods that resolve the
interslice forces, which Sarma's does; the true reason (it balances forces,
not moments) was only said by the overlay, which a grey entry does not let
anyone turn on.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import test_interpret_query_v182 as Q  # noqa: E402
import test_sarma_interpret_v1467 as I  # noqa: E402


class TestTheReasonIsTheMethods:

    def test_sarma_says_its_own_reason_on_the_grey_entry(self):
        # its own run, not that file's memo of it
        p, surface = I._p4(True)
        r, _out = I.T66._door(p, surface)
        w = I._window(r, p)
        try:
            tip = w._act_thrust.toolTip()
            assert w._act_thrust.isEnabled() is False
            assert "moments" in tip and "Sarma" in tip, tip
            assert "only defined for methods" not in tip, tip
            # and the overlay, asked directly, says the same sentence
            w._thrust_visible = True
            w._redraw_thrust_line()
            assert w.statusBar().currentMessage() == tip
        finally:
            w.close()

    def test_bishop_keeps_the_reason_of_the_assumed_forces(self):
        _p, _r, w = Q._interpret(("bishop_simplified",))
        try:
            tip = w._act_thrust.toolTip()
            assert "resolve the interslice forces" in tip, tip
            assert "moments" not in tip, tip
            # the list names every family that has the line: generalized
            # Janbu has had it since v0.1.586
            assert "janbu_generalized" in w._THRUST_METHODS
            assert "generalized Janbu" in tip, tip
        finally:
            w.close()

    def test_spencer_has_the_line_and_no_reason(self):
        _p, _r, w = Q._interpret(("spencer",))
        try:
            assert w._act_thrust.isEnabled() is True
            # Qt answers an empty tip with the text of the entry
            assert "interslice" not in w._act_thrust.toolTip()
        finally:
            w.close()
