# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The views of Interpret kept for the PDF report (spec 012, RF-6).

*Print Preview > Add to Report* keeps the picture of the view, as it is
then, with a caption; *Generate Report* offers them and prints the ticked
ones in a section of their own. They live as long as the model is open in
the main window and are not saved with it.

Author: Samuel Sáez López
"""
from __future__ import annotations

import weakref
from dataclasses import dataclass, field


@dataclass(eq=False)
class ReportView:
    """A picture and its caption. It is of ONE run, and a model computed
    again leaves it behind: it holds that run weakly, since a search is
    tens of megabytes."""

    caption: str
    png: bytes
    run: object = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self._run = weakref.ref(self.run) if self.run is not None else None
        self.run = None

    def is_of(self, results) -> bool:
        """Whether the run it shows is one of ``results`` (by method)."""
        run = self._run() if self._run is not None else None
        return run is not None and any(r is run
                                       for r in (results or {}).values())
