# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
A one-off XY chart in its own NON-modal window.

v0.1.308 (D311) — moved out of ``InterpretWindow._plot_xy`` so that every
window that plots "these numbers" draws them the same way. *Interpret
Groundwater* drew its factor of safety against time in a dialog of its own
opened with ``exec()``: modal, so the chart could not be compared with the
model beside it, and a path a test reaches blocked for ever without a
screen.

Author: Samuel Sáez López
"""
from __future__ import annotations


def show_xy_chart(parent, title, series, xlabel, ylabel, marker="o",
                  yscale="linear", mark=None):
    """Plot ``series`` — ``[(label, xs, ys)]`` — in a non-modal window
    owned by ``parent``; returns the window, or None without matplotlib.

    ``yscale`` is matplotlib's (v0.1.269: the convergence chart spans ten
    decades, and plotting log10 of the values instead would turn a zero
    change into -inf). ``mark`` — ``(x, y, label)`` — is a point singled out,
    with a line down each axis (v0.1.625). The window is kept on
    ``parent._chart_windows`` so Qt does not collect it as soon as this
    returns.
    """
    try:
        import matplotlib
        matplotlib.use("QtAgg", force=False)
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        from matplotlib.figure import Figure
    except ImportError:
        return None
    from PySide6.QtWidgets import QDialog, QVBoxLayout
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.resize(680, 460)
    lay = QVBoxLayout(dlg)
    fig = Figure(figsize=(6.4, 4.2), tight_layout=True)
    ax = fig.add_subplot(111)
    for label, xs, ys in series:
        ax.plot(xs, ys, marker=marker, label=label)
    if mark is not None:
        x, y, label = mark
        ax.axvline(x, color="0.6", lw=0.8, ls="--")
        ax.axhline(y, color="0.6", lw=0.8, ls="--")
        ax.plot([x], [y], marker="o", ls="none", color="#c0392b", ms=7,
                label=label, zorder=5)
    if yscale != "linear":
        ax.set_yscale(yscale)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(True, alpha=0.3)
    if len(series) > 1 or series and series[0][0]:
        ax.legend(fontsize=8)
    lay.addWidget(FigureCanvasQTAgg(fig))
    # NON-modal on purpose: a chart that blocks the application cannot be
    # compared against the model beside it, and two charts cannot be held
    # open at once.
    return keep_chart(parent, dlg)


def show_value_chart(parent, title, rows, xlabel):
    """One value for each name, ``[(name, value or None, text)]``, in the
    order given and on one axis; returns the window, or None without
    matplotlib (v0.1.625, spec 012 RF-8).

    Dots and not bars: the factors of the methods of a run differ by a few
    hundredths, which bars from zero do not show, and bars from anywhere
    else exaggerate. A name without a value keeps its line and says why.
    """
    try:
        import matplotlib
        matplotlib.use("QtAgg", force=False)
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        from matplotlib.figure import Figure
    except ImportError:
        return None
    from PySide6.QtWidgets import QDialog, QVBoxLayout
    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.resize(680, max(300, 120 + 34 * len(rows)))
    lay = QVBoxLayout(dlg)
    fig = Figure(figsize=(6.4, 4.2), tight_layout=True)
    ax = fig.add_subplot(111)
    known = [(k, value) for k, (_n, value, _t) in enumerate(rows)
             if value is not None]
    ax.plot([v for _k, v in known], [k for k, _v in known], marker="o",
            ls="none", ms=8)
    for k, (_name, value, text) in enumerate(rows):
        if value is None:
            ax.text(0.5, k, text, transform=ax.get_yaxis_transform(),
                    ha="center", va="center", color="0.4")
        else:
            ax.annotate(text, (value, k), xytext=(0, 8),
                        textcoords="offset points", ha="center", fontsize=8)
    ax.set_yticks(range(len(rows)), [name for name, _v, _t in rows])
    ax.set_ylim(len(rows) - 0.4, -0.6)          # the first one on top
    ax.margins(x=0.12)
    ax.set_xlabel(xlabel)
    ax.grid(True, alpha=0.3)
    lay.addWidget(FigureCanvasQTAgg(fig))
    return keep_chart(parent, dlg)


def keep_chart(owner, dlg):
    """Show ``dlg`` non-modal and keep it on ``owner._chart_windows``, so Qt
    does not collect it as soon as the caller returns; returns it.

    v0.1.435 (D413) -- the one way every informative chart is opened: seven
    were modal (``exec()``), against AGENTS.md, and a path a test reaches
    blocked without a screen. The charts the user closed are let go first
    (``setParent(None)``, the rule of v0.1.277, not ``deleteLater``): the main
    window lives for the whole session, and each chart holds its figure.
    """
    import shiboken6
    kept = getattr(owner, "_chart_windows", None)
    if kept is None:
        kept = owner._chart_windows = []
    for old in list(kept):
        try:
            closed = not shiboken6.isValid(old) or old.isHidden()
        except RuntimeError:
            closed = True
        if closed:
            kept.remove(old)
            try:
                if shiboken6.isValid(old):
                    old.setParent(None)
            except RuntimeError:
                pass
    dlg.show()
    kept.append(dlg)
    return dlg
