# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The processors setting says what it does: it shares out a Grid Search, and
nothing else (D137, v0.1.540).

WHAT INVARIANT THIS PROTECTS.

``parallel_search`` and ``parallel_cpu_percent`` are read by ONE function,
``_worker_count``, and that function has one caller, ``GridSearch``. The
other seven searches ``build_search`` makes (Slope, Auto Refine in its two
families, Block, Path, Simulated Annealing, Particle Swarm) run in one
process: they draw their surfaces in sequence from one seeded generator, or
refine from the previous pass, and sharing that out without moving a number
has not been shown. Until v0.1.540 nothing said so -- both tooltips spoke of
«a search», and the label «On this computer: N of M» promised N processes
whatever the search was. A setting that does not do what it says is rule 7
in its mild form: no number moves, but the user believes the analysis
honours it. The owner's decision (2026-12-04) was to say it, not to
parallelise the others.

So three things are pinned:

1. the rule lives in one place, ``ogr_slip2d.search.workers_for_share``,
   ``_worker_count`` uses it, and the dialog asks it instead of keeping its
   own copy (it carried the 8 and the formula until now);
2. the set the text declares parallel, ``PARALLEL_SEARCH_METHODS``, is the
   set the engine runs in parallel: every call to ``_worker_count`` in the
   package sits inside ``GridSearch``, read from the source tree, so a new
   caller makes this fail until the declaration and the text follow it;
3. the dialog, built and never shown, gives 1 process and names the search
   when the project's search is not a Grid Search, and the engine's number
   when it is.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import ast
import os
from pathlib import Path

_PKG = Path(__file__).resolve().parent.parent / "ogr_slip2d"


def _with_cpus(n, fn):
    """Run ``fn`` with ``os.cpu_count`` returning ``n``, and put it back."""
    raw = os.cpu_count
    os.cpu_count = lambda: n
    try:
        return fn()
    finally:
        os.cpu_count = raw


class TestOneRule:

    def test_the_grid_rule_and_its_rounding(self):
        from ogr_slip2d.search import _MAX_WORKERS, workers_for_share
        assert workers_for_share(50, "grid", 32) == min(_MAX_WORKERS, 16)
        assert workers_for_share(100, "grid", 4) == 4
        assert workers_for_share(30, "grid", 4) == 1      # rounds DOWN
        assert workers_for_share(1, "grid", 32) == 1      # never below one
        assert workers_for_share(500, "grid", 4) == 4     # clamped to 100 %
        assert workers_for_share("x", "grid", 32) == min(_MAX_WORKERS, 16)

    def test_every_other_search_gets_one_process(self):
        from ogr_core.project.settings import SearchMethod
        from ogr_slip2d.search import (PARALLEL_SEARCH_METHODS,
                                       workers_for_share)
        values = {m.value for m in SearchMethod}
        assert PARALLEL_SEARCH_METHODS == {"grid"}
        assert PARALLEL_SEARCH_METHODS <= values
        for m in values - PARALLEL_SEARCH_METHODS:
            assert workers_for_share(100, m, 32) == 1, m

    def test_worker_count_is_the_same_rule(self):
        """``_worker_count`` past its two early exits is the grid rule."""
        from types import SimpleNamespace
        from ogr_slip2d.search import _worker_count, workers_for_share
        for pct in (1, 25, 50, 100):
            adv = SimpleNamespace(parallel_search=True,
                                  parallel_cpu_percent=pct)
            stub = SimpleNamespace(settings=SimpleNamespace(advanced=adv))
            got = _with_cpus(32, lambda: _worker_count(stub, 10 ** 9))
            assert got == workers_for_share(pct, "grid", 32), pct


class TestTheDeclarationIsTheEngine:

    def test_only_the_grid_search_asks_for_workers(self):
        callers = []
        for f in sorted(_PKG.rglob("*.py")):
            tree = ast.parse(f.read_text(encoding="utf-8"))
            stack = []

            def walk(node):
                is_cls = isinstance(node, ast.ClassDef)
                if is_cls:
                    stack.append(node.name)
                if (isinstance(node, ast.Call)
                        and getattr(node.func, "id", None) == "_worker_count"):
                    callers.append((f.name, stack[-1] if stack else None))
                for child in ast.iter_child_nodes(node):
                    walk(child)
                if is_cls:
                    stack.pop()

            walk(tree)
        assert callers, "nobody calls _worker_count: the setting does nothing"
        assert {c for _, c in callers} == {"GridSearch"}, callers


class TestTheDialogSaysIt:

    @staticmethod
    def _page(method, checked=True, pct=50):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from ogr_core.project import Project
        from ogr_gui.dialogs.project_settings_dialog import (
            ProjectSettingsDialog,
        )
        p = Project("d137")
        p.settings.search.search_method = method
        p.settings.advanced.parallel_search = checked
        p.settings.advanced.parallel_cpu_percent = pct
        dlg = ProjectSettingsDialog(p.settings, None)
        page = next(pg for pg in dlg.pages if hasattr(pg, "lbl_cpu"))
        page._refresh()
        return dlg, page

    def test_a_grid_search_gets_the_engine_number(self):
        from ogr_slip2d.search import workers_for_share

        def go():
            dlg, page = self._page("grid", pct=50)
            text = page.lbl_cpu.text()
            dlg.deleteLater()
            return text
        text = _with_cpus(32, go)
        n = workers_for_share(50, "grid", 32)
        assert text == "On this computer: %d of 32" % n, text

    def test_any_other_search_gets_one_and_its_name(self):
        from ogr_core.project.settings import SearchMethod
        from ogr_gui.labels import search_method_label
        for m in SearchMethod:
            if m.value == "grid":
                continue

            def go():
                dlg, page = self._page(m.value, pct=100)
                text = page.lbl_cpu.text()
                dlg.deleteLater()
                return text
            text = _with_cpus(32, go)
            assert text.startswith("On this computer: 1 of 32"), (m, text)
            assert search_method_label(m.value) in text, (m, text)

    def test_unticked_is_one_without_the_note(self):
        def go():
            dlg, page = self._page("path", checked=False)
            text = page.lbl_cpu.text()
            dlg.deleteLater()
            return text
        assert _with_cpus(32, go) == "On this computer: 1 of 32"

    def test_the_tooltips_name_the_grid_search(self):
        dlg, page = self._page("grid")
        try:
            assert "Grid Search" in page.chk_parallel.toolTip()
            assert "Grid Search" in page.sp_cpu_pct.toolTip()
            assert "other searches" in page.sp_cpu_pct.toolTip()
        finally:
            dlg.deleteLater()
