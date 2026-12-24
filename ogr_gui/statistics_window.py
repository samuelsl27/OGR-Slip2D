# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Statistics interpret window (Phase P5).

Presents the output of a probabilistic or sensitivity run:

* **Histogram** of the computed factors of safety, with the failure
  threshold marked, plus the headline numbers (mean, standard deviation,
  probability of failure, reliability index).
* **Convergence plot** of the mean factor of safety and the probability
  of failure against the number of samples — the reference's way of
  judging whether enough samples were used.
* **Scatter plot** of the factor of safety against any random variable,
  which shows at a glance which input drives the response.
* **Sensitivity plot** of factor of safety versus each variable, with the
  x-axis in percent of range so variables with different units share one
  set of axes.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import math

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)
from ogr_gui.core_messages import note_line, note_text  # noqa: E402
from ogr_gui.i18n import tr  # noqa: E402
from ogr_gui.themes import theme_color


def _layer_name(project, layer: dict) -> str:
    """A weak layer named the way the user knows it: by its material."""
    mid = layer.get("material_id")
    mat = None
    if project is not None and mid:
        try:
            mat = project.material_by_id(mid)
        except Exception:  # noqa: BLE001 - a name must not kill the window
            mat = None
    if mat is not None and getattr(mat, "name", ""):
        return "«%s»" % mat.name
    return tr("a layer with no material")


def _surface_body(sd: dict, project) -> str:
    """The description :func:`surface_text` puts after its label."""
    stype = sd.get("type", "circle")
    x0, x1 = sd.get("x_left"), sd.get("x_right")
    if (x0 is None or x1 is None) and stype == "polyline":
        vs = (sd.get("polyline") or {}).get("vertices") or []
        if vs:
            x0, x1 = vs[0][0], vs[-1][0]
    span = (tr(", from x = %.2f to %.2f") % (x0, x1)
            if x0 is not None and x1 is not None else "")
    if stype == "circle":
        return tr("circle of centre (%.2f, %.2f) and radius %.2f") % (
            sd["centre_x"], sd["centre_y"], sd["radius"]) + span
    if stype == "composite":
        return tr("composite surface clipped from the circle of centre "
                  "(%.2f, %.2f) and radius %.2f") % (
            sd["centre_x"], sd["centre_y"], sd["radius"]) + span
    if stype == "polyline":
        vs = (sd.get("polyline") or {}).get("vertices") or []
        return tr("polyline of %d vertices") % len(vs) + span
    if stype == "weak_layer":
        names = list(dict.fromkeys(
            _layer_name(project, wl) for wl in sd.get("weak_layers") or ()))
        base = _surface_body(sd.get("base") or {}, project)
        return (tr("along the weak layer %s") % ", ".join(names)
                + span + "; " + tr("its base: %s") % base)
    return ""


def surface_text(sd, project=None) -> str:
    """One line naming the surface a Global Minimum run sampled.

    v0.1.255 (D128). ``MethodProbabilisticResult.surface`` has been written
    since v0.1.35 and read by nobody but the tests: the window said what the
    samples gave and never what they were sampled on, and Bishop and Spencer
    can be sampled on different circles of the same model. A circle by its
    centre and radius, a composite by the circle it was clipped from, a
    polyline by its vertices, a weak-layer surface by the layers it runs
    along — named by their material, the name the user gave — and by the
    base it was clipped from; all with the extent of the mass. Not
    ``minimum_row_text``: that one numbers a row of a table. Empty when
    there is no surface to name.
    """
    if not isinstance(sd, dict):
        return ""
    body = _surface_body(sd, project)
    return tr("Sampled surface: %s") % body if body else ""


class StatisticsWindow(QMainWindow):
    """Read-only viewer for probabilistic / sensitivity results."""

    def __init__(self, project, prob_result=None, sens_result=None,
                 parent=None, *, factor_report=None, fingerprint=None):
        super().__init__(parent)
        self.project = project
        # v0.1.434 (D412, review) -- what the notes are said against: the
        # window's ``notes_scope()``, which keeps the random variables of
        # the run, so a variable deleted since is named by its label
        scope = getattr(parent, "notes_scope", None)
        self._names = scope() if callable(scope) else project
        self.prob = prob_result
        self.sens = sens_result
        # v0.1.236 (D93) — the design-standard report of the run these
        # results come from, and what it makes of every sample. Asked of the
        # run, never of ``project.settings``: the settings may have changed
        # since (``reported_quantity``, v0.1.165).
        from .reported_quantity import sample_label, statistics_factor_lines
        self.factor_report = factor_report
        self.factored = bool(getattr(factor_report, "applied", False))
        self.quantity = sample_label(factor_report)
        self.setWindowTitle(tr("Statistics — OGR Slip2D"))
        self.resize(980, 620)

        central = QWidget()
        self.setCentralWidget(central)
        v = QVBoxLayout(central)

        # v0.1.608 (D517) — said while the model is not the one of this run,
        # which an edit makes true and undoing it makes false again
        from .widgets.stale_label import StaleStatisticsLabel
        self.stale_label = StaleStatisticsLabel(fingerprint)
        v.addWidget(self.stale_label)
        self.refresh_stale()

        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("Method:")))
        self.cbo_method = QComboBox()
        from ogr_gui.labels import method_name
        for mid in self._method_ids():
            # v0.1.321 (D300) — the combo showed the identifier
            # (``bishop_simplified``) in every language; the data keeps it.
            self.cbo_method.addItem(
                tr(mid) if mid == "(none)" else method_name(mid), mid)
        self.cbo_method.currentIndexChanged.connect(self._redraw)
        bar.addWidget(self.cbo_method)

        bar.addWidget(QLabel(tr("Plot:")))
        self.cbo_plot = QComboBox()
        if prob_result is not None and prob_result.ok:
            self.cbo_plot.addItem(
                tr("Histogram of the over-design factor") if self.factored
                else tr("Histogram of FoS"), "histogram")
            self.cbo_plot.addItem(tr("Convergence"), "convergence")
        if sens_result is not None and sens_result.ok:
            self.cbo_plot.addItem(tr("Sensitivity"), "sensitivity")
        self.cbo_plot.currentIndexChanged.connect(self._redraw)
        bar.addWidget(self.cbo_plot)
        bar.addStretch(1)
        v.addLayout(bar)

        # v0.1.236 (D93) — with a standard on, what every number below is.
        # Its own label, apart from the run notes underneath: those say what
        # the run could NOT do, this says what the values ARE. Hidden without
        # a standard, so such a window is the one it has always been.
        # v0.1.434 (review) -- each line through its code: the first one
        # came translated and the report's own notes in English
        self.lbl_factor_report = QLabel("\n".join(
            note_line(n, project=self._names)
            for n in statistics_factor_lines(factor_report)))
        self.lbl_factor_report.setWordWrap(True)
        self.lbl_factor_report.setVisible(self.factored)
        v.addWidget(self.lbl_factor_report)

        # v0.1.170 (D129) — a label of its OWN, above the plot and outside
        # everything ``_redraw`` rewrites. It cannot share ``self.status``
        # below: that one is reset on every redraw, so a run-wide sentence
        # written there would survive exactly until the user changed the
        # plot or the method. ``_redraw`` does not mention this widget in
        # any line, which is the only guarantee that does not erode.
        self.lbl_run_notes = QLabel("")
        self.lbl_run_notes.setWordWrap(True)
        self.lbl_run_notes.setStyleSheet(f"color: {theme_color('error')};")
        _lines = self._run_notes()
        if _lines:
            # v0.1.353 (D335) -- each line through its code
            self.lbl_run_notes.setText(
                tr("What this run could not do:") + "\n"
                + "\n".join(note_line(n, project=self._names)
                            for n in _lines))
        # Regla 7 in interface form: with nothing to say, the window of a
        # sound run is pixel for pixel the one it has always been.
        self.lbl_run_notes.setVisible(bool(_lines))
        v.addWidget(self.lbl_run_notes)

        # v0.1.255 (D128) — what the samples answered for: another sliding
        # mass of the deterministic circle (D89), another weak-layer case of
        # its mass (D85). Something the run DID, said apart from what it
        # could not do, under a title of its own and not in red. The engine
        # gives the split (``switch_lines``); nothing is parsed here.
        self.lbl_switch_notes = QLabel("")
        self.lbl_switch_notes.setWordWrap(True)
        self.lbl_switch_notes.setStyleSheet(f"color: {theme_color('caution')};")
        _switches = self._switch_notes()
        if _switches:
            self.lbl_switch_notes.setText(
                tr("Samples that answered for another mechanism:") + "\n"
                + "\n".join(note_line(n, project=self._names)
                            for n in _switches))
        self.lbl_switch_notes.setVisible(bool(_switches))
        v.addWidget(self.lbl_switch_notes)

        self.canvas = None
        self._holder = QVBoxLayout()
        v.addLayout(self._holder, 1)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        self._redraw()

    # ------------------------------------------------------------------
    def refresh_stale(self, model_now=None) -> None:
        """Compare the run's model with the one of now (v0.1.608, D517).
        ``model_now`` is its hash when the caller has it: the main window
        computes it once for everything it marks."""
        if self.stale_label.fingerprint is None:
            return
        if model_now is None:
            from ogr_api.snapshot import model_hash
            model_now = model_hash(self.project)
        self.stale_label.compare(model_now)

    def _run_notes(self) -> list:
        """The lines the engines left, in order and without repeats.

        Nothing is parsed: the window never asks what a line says or which
        method it is about. The two engines share ``_cannot_reevaluate``,
        so they can refuse the same method with the same sentence -- hence
        the de-duplication, with the order kept.

        The honest limit: ``_compute_statistics`` only keeps a result when
        it is ``ok``, so a run that failed ENTIRELY never reaches this
        window. This label is for the PARTIAL case, which is D129; the
        total one is carried by the status bar and the notes panel.
        """
        lines = []
        for res in (self.prob, self.sens):
            switches = set(getattr(res, "switch_lines", None) or ())
            lines += [ln for ln in getattr(res, "note_lines", None) or ()
                      if ln not in switches]
        return list(dict.fromkeys(lines))

    def _switch_notes(self) -> list:
        """The lines that say samples answered for another mechanism.

        v0.1.255 (D128). Asked of the engine (``switch_lines``), which knows
        which of its own sentences these are; the window never reads them.
        """
        lines = []
        for res in (self.prob, self.sens):
            lines += list(getattr(res, "switch_lines", None) or [])
        return list(dict.fromkeys(lines))

    def _method_note(self, mid) -> str:
        """What an engine said about THIS method, asked for BY NAME.

        Not "which keys of ``notes`` are neither error nor warning": that
        is dispatching on the shape of a dictionary, which is D59. The
        method id is already in hand, so the only question asked is
        whether the run left anything under it.
        """
        for res in (self.prob, self.sens):
            note = (getattr(res, "notes", None) or {}).get(mid)
            if note:
                # v0.1.353 (D335) -- in the reader's language; v0.1.434
                # (D412) -- a variable by its label, from the project
                return note_text(note, project=self._names)
        return ""

    def _with_reason(self, text: str, mid) -> str:
        """``text``, and the engine's reason behind it when there is one.

        The generic sentences below are true but useless on their own: in
        Overall Slope a method that lost every search KEEPS its entry, so
        it is selectable, and the window answered "No probabilistic result
        for this method" without ever saying why. ``notes[mid]`` is the
        bare fact precisely so it can be read here, where the combo is
        already showing the method's name.
        """
        note = self._method_note(mid)
        return text + "   |   " + note if note else text

    def _method_ids(self):
        ids = []
        if self.prob is not None and self.prob.ok:
            ids += list(self.prob.by_method)
        if self.sens is not None and self.sens.ok:
            ids += [m for m in self.sens.by_method if m not in ids]
        return ids or ["(none)"]

    def _figure(self):
        import matplotlib
        matplotlib.use("QtAgg", force=False)
        from matplotlib.figure import Figure
        return Figure(figsize=(9.0, 4.6), tight_layout=True)

    def _show(self, fig):
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
        if self.canvas is not None:
            self._holder.removeWidget(self.canvas)
            self.canvas.setParent(None)
        self.canvas = FigureCanvasQTAgg(fig)
        self._holder.addWidget(self.canvas)

    # ==================================================================
    def _redraw(self, *_args):
        try:
            self._figure()
        except ImportError:
            self.status.setText(tr("matplotlib is not installed."))
            return
        mid = self.cbo_method.currentData()
        kind = self.cbo_plot.currentData()
        if kind == "histogram":
            self._plot_histogram(mid)
        elif kind == "convergence":
            self._plot_convergence(mid)
        elif kind == "sensitivity":
            self._plot_sensitivity(mid)
        else:
            self.status.setText(tr("No results to display."))

    # ------------------------------------------------------------------
    def _stats_for(self, mid):
        if self.prob is None or not self.prob.ok:
            return None
        res = self.prob.by_method.get(mid)
        return None if res is None else res.statistics

    def _plot_histogram(self, mid):
        st = self._stats_for(mid)
        if st is None or not st.values:
            self.status.setText(self._with_reason(
                tr("No probabilistic result for this method."), mid))
            return
        fig = self._figure()
        ax = fig.add_subplot(111)
        hist = st.histogram(bins=25)
        widths = (hist[1][0] - hist[0][0]) if len(hist) > 1 else 0.05
        ax.bar([h[0] for h in hist], [h[1] for h in hist],
               width=widths * 0.9, color="#4c78a8", edgecolor="white")
        ax.axvline(1.0, color="crimson", lw=2.0,
                   label=(tr("failure threshold (over-design factor = 1)")
                          if self.factored
                          else tr("failure threshold (FS = 1)")))
        ax.axvline(st.mean, color="#333333", ls="--", lw=1.4,
                   label=tr('mean = {0:.4f}').format(st.mean))
        ax.set_xlabel(self.quantity)
        ax.set_ylabel(tr("Number of samples"))
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)
        self._show(fig)
        res = self.prob.by_method[mid]
        self.status.setText(
            tr('samples: {0}   |   mean: {1:.4f}   |   std dev: {2:.4f}   |   min: {3:.4f}   |   max: {4:.4f}\nprobability of failure: {5:.2f} %   |   reliability index: {6:.3f} (lognormal {7:.3f})   |   ').format(st.n, st.mean, st.std_dev, st.minimum, st.maximum, st.probability_of_failure() * 100, st.reliability_index(), st.lognormal_reliability_index())
            + (tr("deterministic over-design factor") if self.factored
               else tr("deterministic FoS"))
            + f": {res.deterministic_fos:.4f}"
            + self._surface_line(res))

    def _surface_line(self, res) -> str:
        """The sampled surface, on a line of its own, in Global Minimum.

        v0.1.255 (D128). Only there: in Overall Slope every sample searches
        anew and no single surface was sampled. No surface, no line.
        """
        from ogr_slip2d.probabilistic import ProbabilisticType
        if (getattr(self.prob, "analysis_type", None)
                != ProbabilisticType.GLOBAL_MINIMUM):
            return ""
        text = surface_text(getattr(res, "surface", None), self.project)
        return "\n" + text if text else ""

    # ------------------------------------------------------------------
    def _plot_convergence(self, mid):
        st = self._stats_for(mid)
        if st is None or not st.values:
            self.status.setText(self._with_reason(
                tr("No probabilistic result for this method."), mid))
            return
        conv = st.convergence(steps=60)
        fig = self._figure()
        ax = fig.add_subplot(111)
        ax.plot([c[0] for c in conv], [c[1] for c in conv],
                color="#4c78a8",
                label=(tr("mean over-design factor") if self.factored
                       else tr("mean FoS")))
        ax.set_xlabel(tr("Number of samples"))
        ax.set_ylabel(tr("Mean over-design factor") if self.factored
                      else tr("Mean factor of safety"))
        ax.grid(True, alpha=0.3)
        ax2 = ax.twinx()
        ax2.plot([c[0] for c in conv], [100.0 * c[2] for c in conv],
                 color="crimson", ls="--",
                 # v0.1.370 (D344) -- the legend and the right axis, which
                 # the budget of unwrapped strings never saw (matplotlib)
                 label=tr("probability of failure"))
        ax2.set_ylabel(tr("Probability of failure (%)"))
        lines = ax.get_lines() + ax2.get_lines()
        ax.legend(lines, [ln.get_label() for ln in lines], fontsize=8)
        self._show(fig)
        self.status.setText(
            tr("A flat tail means the sample count is sufficient; a curve "
            "still drifting means more samples are needed."))

    # ------------------------------------------------------------------
    def _plot_sensitivity(self, mid):
        if self.sens is None or not self.sens.ok:
            self.status.setText(tr("No sensitivity result."))
            return
        sweeps = self.sens.by_method.get(mid)
        if not sweeps:
            self.status.setText(self._with_reason(
                tr("No sensitivity result for this method."), mid))
            return
        fig = self._figure()
        ax = fig.add_subplot(111)
        # v0.1.164 (D91) — a variable whose target no longer matches the
        # model carries a note and NO points. Plotting it drew a flat line
        # at the deterministic factor, which reads as "this parameter does
        # not matter": the one thing the run cannot claim about a parameter
        # it never applied. It is named in the status line instead.
        refused = [vs for vs in sweeps.values() if vs.note]
        # v0.1.433 (D411) -- each variable as Define Random Variables names
        # it: the legend, the ranking and the lists printed the stored label
        # («Mat1 — friction_angle»)
        from ogr_gui.labels import variable_label

        def name(key, stored):
            return variable_label(self._names, key, stored)
        for vs in sweeps.values():
            if vs.note:
                continue
            ax.plot(vs.percent_of_range(), vs.fos, marker="",
                    label=name(vs.key, vs.label))
        ax.axhline(1.0, color="crimson", lw=1.6, ls="-",
                   label=(tr("over-design factor = 1") if self.factored
                          else "FS = 1"))
        ax.set_xlabel(tr("Percent of variable range (%)"))
        ax.set_ylabel(self.quantity)
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
        self._show(fig)
        rows = self.sens.ranking(mid)
        delta = tr("Δ over-design factor") if self.factored else tr("ΔFoS")
        txt = "   |   ".join(f"{name(key, lab)}: {delta} {span:.4f}"
                             for key, lab, span in rows[:5])
        # v0.1.423 (D372) — a hydraulic variable is refused too, and "no
        # longer in the model" would be false for it: each says its reason.
        from ogr_slip2d.stat_messages import VAR_HYDRAULIC
        hydraulic = [vs for vs in refused
                     if getattr(vs.note, "code", None) == VAR_HYDRAULIC]
        orphans = [vs for vs in refused if vs not in hydraulic]
        if orphans:
            txt += ("   |   " + tr("not swept, no longer in the model: ")
                    + ", ".join(name(vs.key, vs.label) for vs in orphans))
        if hydraulic:
            txt += ("   |   "
                    + tr("not swept, hydraulic (the seepage is not solved "
                         "again): ")
                    + ", ".join(name(vs.key, vs.label) for vs in hydraulic))
        self.status.setText(tr("Most influential first — ") + txt)

    # ==================================================================
    def scatter_data(self, mid, variable_key):
        """(variable value, factor of safety) pairs for a scatter plot.

        Exposed as a method so it can be tested without a display.
        v0.1.201 — paired by each factor's sample index
        (``sample_pairs``): a zip shifted every pair after the first
        sample that failed.
        """
        from ogr_slip2d.probabilistic import sample_pairs
        return [(v, f) for _i, v, f in sample_pairs(self.prob, mid,
                                                     variable_key)]
