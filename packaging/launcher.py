# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""Entry script of the frozen OGR Slip2D (spec 011): ``ogr_gui/__main__.py``
uses relative imports, so it cannot be the script itself.

A frozen program has no ``python -m``. The one place that starts the
program's own interpreter with it is the background job of the operations
layer (``ogr_api.jobs``: ``<executable> -m ogr_api.jobs.worker <folder>``);
here that call runs the worker module, as the interpreter would.
"""
import sys

if sys.argv[1:3] == ["-m", "ogr_api.jobs.worker"]:
    import runpy

    sys.argv = [sys.argv[0], *sys.argv[3:]]
    runpy.run_module("ogr_api.jobs.worker", run_name="__main__", alter_sys=True)
    raise SystemExit(0)

from ogr_gui.__main__ import main  # noqa: E402

raise SystemExit(main())
