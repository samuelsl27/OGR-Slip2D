# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""Reusable GUI widgets (docks, side panels)."""
from .results_dock import ResultsDock
from .terminal import TerminalDock, TerminalWidget

__all__ = ["ResultsDock", "TerminalDock", "TerminalWidget"]

# v0.1.4
from .assign_materials_panel import AssignMaterialsPanel

__all__.append("AssignMaterialsPanel")
