# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What Interpret keeps for the PDF report: views (spec 012, RF-6) and, since
v0.1.635 (D533), surfaces whose slices the report prints.

*Print Preview > Add to Report* keeps the picture of the view, as it is
then, with a caption; *Generate Report* offers them and prints the ticked
ones in a section of their own. They live as long as the model is open in
the main window and are not saved with it. *Data > Add Slice Table to
Report* keeps the surface chosen in the same way.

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


@dataclass(eq=False)
class ReportSurface:
    """An evaluated surface and what the report calls it
    (``ogr_api.report_surfaces.SurfaceName``)."""

    name: object
    evaluation: object = field(repr=False)

    def is_of(self, results) -> bool:
        """Whether it is a surface of ``results``, whichever object holds
        them: Optimize Surfaces publishes a new one with the same
        surfaces."""
        from ogr_api.report_surfaces import has
        return has(results, self.evaluation)

    def caption(self, results) -> str:
        """Its caption beside ``results``, in the language of now."""
        from .core_messages import note_text
        from .labels import method_name
        return self.name.text(note_text, method_name,
                              earlier=not self.is_of(results))
