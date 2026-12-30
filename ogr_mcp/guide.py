# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What a language model has to know to build a slope model correctly.

English on purpose: its reader is a model, not the interface's user (the
spec 008 decision, stated so it is not read as a breach of rule 2).

Two texts. ``INSTRUCTIONS`` is short and travels with every connection as
the server's ``instructions``; ``GUIDE`` is the full version, served as the
resource ``ogr://guide``. Many clients never read resources, so every rule
that changes a NUMBER is in the short one too, and repeated in the tool
descriptions where it bites.

Author: Samuel Sáez López
"""

SOURCE_URL = "https://github.com/samuelsl27/OGR-Slip2D"

INSTRUCTIONS = """\
OGR Slip2D: 2-D slope stability by limit equilibrium (10 methods, 7 searches).
Units are SI everywhere: m, kN, kPa, kN/m3, degrees. x to the right, y up.
Workflow: project_new -> model_define (geometry + materials + water in one
call) -> project_validate -> analysis_configure -> analysis_run ->
results_get / model_render. Pass the project_id you get back; it may be
omitted while only one model is open.
Rules that change the number:
- A region nobody assigned takes the FIRST material of the list.
- A water table or piezometric line does nothing until materials point at it
  (model_define water_table.materials, or boundary_add assign_to).
- search grid nx, ny are INTERVALS: points = nx + 1; radius_increment 10
  means 11 radii per centre.
- analysis_run may return state 'running' with a job_id: poll job_get.
- A result marked stale was computed on a model that has changed since.
- A finite-element groundwater field (groundwater_run) reaches only the
  materials with pore_pressure 'fem'.
catalog('strength_models') lists every material model and its parameters.
If the OGR Slip2D program is open, calls work on ITS window: the user sees
every edit and can undo it (server_info says where the next call goes).
Full guide: resource ogr://guide.
"""

GUIDE = """\
# OGR Slip2D — modelling guide for agents

## Units and axes
SI everywhere: lengths in m, forces in kN/m (per metre out of plane),
stresses in kPa, unit weights in kN/m3, angles in degrees. x grows to the
right, y grows upwards. The unit system in settings only changes what the
interface DISPLAYS; every value you send or receive here is SI.

## Geometry
* The External boundary is one closed polygon: the whole soil/rock mass.
  Give its vertices in order; orientation is fixed for you.
* Material boundaries are open polylines that split the mass into regions.
  Run them from edge to edge of the External boundary. A CLOSED material
  boundary inside the mass is a lens: a region of its own, and a hole of
  the region around it (closed=true; each point once).
* Regions are computed, not drawn. Assign a material to a region by giving
  ONE POINT INSIDE IT (materials[].at in model_define, or material_assign).
* A region nobody assigned takes the FIRST material of the list. This is
  the program's convention and it is silent: check project_summary, whose
  regions[].how says 'assigned', 'inherited' or 'default_first_material'.
* At most one water table, one tension crack and one external boundary;
  a drawdown line only with the rapid drawdown option on; a Block Search
  object only with the Block Search.
* A Block Search object has a KIND (boundary_add block_object): a window
  or a line gives every trial surface one vertex, a point is a vertex
  every surface passes through, and a polyline gives two points AND the
  stretch of polyline between them — the one to put along a weak layer.
  Two open points without a kind are a line, not a polyline. Nothing may
  overlap the x-range of a polyline, and a polyline must advance in x.
* Several weak layers at once: one polyline per layer, each with its own
  block_object group_id, and the setting search.block_multiple_groups on.
  Then each Group ID is searched on its own, Number of Surfaces is split
  between the groups, and polylines of different groups may overlap in x.
* With NO Block Search object drawn the search samples a region the
  program chooses (search.block_num_groups vertical bands): the reference
  requires at least one object, so draw one.

## Water
* A water table (phreatic surface) or a piezometric line produces pore
  pressure ONLY in the materials that point at it. model_define's
  water_table {"points": [...], "materials": "all" | [names]} does both.
* Pointing a material at a water table sets its pore-pressure model to
  'water_table'; at a piezometric line, to 'piezometric'.
* Give water surfaces left to right, as functions of x.

## Groundwater by finite elements
hydraulic_set (each material's permeability) -> mesh_generate ->
seepage_bc_set (a side, nodes, a polyline of the boundary, or a
reservoir) -> groundwater_run -> groundwater_results / model_render(field=
'pore_pressure'). Then material_set(pore_pressure='fem') makes the
stability analysis read the field.
* A new mesh drops the conditions and fields of the old one: they are
  keyed by node, so set the conditions after meshing.
* The default conditions prescribe no head (unknown on the ground, no flow
  elsewhere); a steady solve needs a total head, a pressure head or a zero
  pressure somewhere. groundwater_run refuses a model with none set.
* Units: heads in m, pore pressure in kPa; permeability, infiltration and
  nodal flow in ONE consistent unit (m/s). van Genuchten and Gardner take
  suction head (alpha in 1/m); Brooks-Corey, Fredlund-Xing, Simple and a
  user curve take matric suction in kPa.
* Transient: transient_set with stages (time, calculate_sf, their own
  conditions); groundwater_run then gives a factor of safety per flagged
  stage. A transient may be saved with no stages while it is prepared (the
  initial state first), but groundwater_run refuses it until it has one.
  Stages are read by number (0-based); stage="initial" reads the state the
  transient started from (t = 0) in groundwater_results and model_render.
  When a stage is flagged calculate_sf the initial state gets its factor of
  safety too (initial_state in view="stages").
* Rapid drawdown: turn it on in settings (groundwater.rapid_drawdown) with
  a drawdown line; drawdown_sweep_run searches at several reservoir levels,
  because the total drawdown is not always the worst.
* A water pressure grid (water_grid_set) is another source of pore
  pressure, read with a grid_* groundwater method.

## Statistics, back analysis, optimisation
* random_variable_list gives the keys; random_variable_set makes one input
  random (its mean is always the model's value). Turn the analysis on with
  settings_set statistics.probabilistic_analysis (or sensitivity_analysis)
  and statistics.num_samples, then statistics_run. results_query reads the
  histogram, the convergence and the samples.
* A hydraulic variable (ks and the other hydraulic_set parameters) reaches
  no factor of safety: no statistical run solves the seepage again for each
  sample. With only hydraulic variables the run refuses; mixed with others
  it warns and samples the rest.
* normal, lognormal, beta and gamma need a std_dev above zero, and
  lognormal, gamma and exponential a positive mean: kh and kv have a mean
  of 0, so give them a normal, uniform or triangular distribution.
  random_variable_set refuses the rest. A variable that is not random is
  left out of the run with a warning (stat.vars_not_random), and so is a
  correlation with it (stat.correlation_not_applied); distribution 'none'
  switches a variable off in the probabilistic runs without one. The
  sensitivity analysis reads only the range: it sweeps every variable with
  one, 'none' included, and names those without (stat.sens_no_range).
* back_analysis_run: the horizontal support force for a target factor of
  safety, over the admissible surfaces the run analyses (every valid one
  with advanced.critical_includes_inadmissible), the ones you defined by
  hand included. Two kinds are left out: the ones already at
  the target (surfaces_above_target) and the ones below it whose sliding
  mass the force does not touch (surfaces_untouched, and a note: the force
  does nothing for them). With Bishop, also the ones whose circle has its
  centre below the force (surfaces_above_centre, and a note): its moment
  turns the mass the way it slides, so no force into the slope helps. Give elevation a y ON the slope face: the
  default, 0, usually touches nothing, and then there is no force and
  notes.error says between which elevations the masses meet the ground.
  The force is horizontal on purpose and has no angle: an anchor or a
  wall at an angle is a support (support_set), which has one.
  optimize_run refines a NON-CIRCULAR critical surface into a new
  result, with the model's technique (search.optimize_technique:
  monte_carlo, the default random walk, or surface_altering, which moves
  the ends along the ground and keeps the surface convex). All three use
  the design factors and the seed of the model.
* results_query also asks an analysis result what the Interpret window
  asks: error codes (-120 tensile, -112 m-alpha, -111 not converged, -103
  circle leaving the External Boundary, -101 other), rejected surfaces,
  surfaces through a point, slices with the method's numbers. -103 and
  part of -101 are counted before slicing: filter with that code lists
  none of them. A listed surface the user drew has
  surface.user_defined true (also the critical one of analysis_run and
  of results_get). raw_data has every surface of the user, in its last
  rows; filter by factor has the ones no check rejected; the census of
  rejected surfaces and filter with a code are of the search alone.

## Materials
catalog('strength_models') lists the 23 strength models with their
parameters, units and defaults. The common ones:
* mohr_coulomb: cohesion (kPa), friction_angle (deg)
* undrained: cohesion (kPa) — phi = 0
* hoek_brown: sigci (kPa), mb, s, a
* generalized_anisotropic: rules, each a range of the slice base
  inclination (absolute, degrees from the horizontal, contiguous from -90
  to 90) that takes the strength of a MATERIAL of the model:
  {"angle_min": -90, "angle_max": 0, "material": "Clay"}. The analysis uses
  that material's strength as it is when it runs; a material a range takes
  is deleted only with reassign_to or force. use_parent_water (default
  true): the water of every base is this material's; false, a base whose
  range takes a material takes that material's water. The weight is always
  this material's, and the rapid drawdown always the range's material's.
  input_type "angle_or_surface" (the reference's other input): a base
  {"material": "Rock"} and joints [{"angle": 20, "A": 8, "B": 27,
  "material": "Bedding"}]; mapping "ab" (A and B as Anisotropic Linear),
  "cosine" (sin² of the offset) or "linear"; joint_selection "worst_case"
  or "closest"; use_base_if_weaker (default true). Water and drawdown are
  this material's. definition "surface": each joint names an anisotropic
  surface ("surface_id", the boundary id) instead of an angle, and takes
  its orientation at the point closest to the slice base; a surface a
  joint reads cannot be deleted.
* c_phi_function: rows [[normal stress, c, phi], ...]; c and phi are
  interpolated between rows.
* snowden_anisotropic_linear: bedding_angle, A1, B1 (the clockwise side of
  the bedding), A2, B2 (the counter-clockwise side), all in deg, and two
  functions, bedding and rock_mass, each {"model_id":
  "shear_normal_function", "points": [[s, tau], ...]} or {"model_id":
  "c_phi_function", "rows": [...]}; linear transition between them.
unit_weight is the bulk unit weight; sat_unit_weight is only used below the
water surface when use_sat_unit_weight is true.

## Search and methods
* surface_type 'circular' or 'non_circular'; each search method works with
  one or both (catalog('search_methods')).
* Grid search: grid bounds are the CENTRES of the trial circles, usually
  above and in front of the slope; 'auto' lets the program place them.
  nx, ny are INTERVALS (points = nx + 1); radius_increment 10 gives 11
  radii per centre. Total circles = (nx+1)(ny+1)(radius_increment+1).
* failure_direction: 'left_to_right' when the slope goes down to the right
  (crest on the left), 'right_to_left' otherwise. A wrong value produces a
  warning in project_validate.
* methods: bishop_simplified, janbu_simplified, janbu_corrected,
  janbu_generalized (line of thrust: advanced.janbu_gps_thrust_ratio),
  spencer, gle_morgenstern_price, ordinary_fellenius, lowe_karafiath,
  corps_engineers_1, corps_engineers_2, sarma (non-vertical slices: its own
  settings in the 'sarma' section; not computed under a rapid drawdown or
  the excess pore pressure of loading; no supports).
* With a design standard on, a factor is an OVER-DESIGN factor (must be
  above 1), not a factor of safety; a Ky or a Newmark displacement stays
  what it is, computed with the partial factors applied, and need not be
  above 1. Results say which in 'caption'.

## Running and reading results
* analysis_run runs every enabled method as a background job and waits up
  to wait_seconds. If it answers state 'running', call job_get with the
  job_id (and a wait) until 'done'; job_cancel stops it for real.
* When the project is saved, the run also rewrites the results file beside
  it (model.h5, the first method's) and answers its path in results_file.
* The answer carries a result_id: results_get(result_id, view=...) with
  'summary', 'critical' (with slices), 'top', 'minima' or 'warnings';
  model_render(result_id=...) draws the critical surfaces.
* surface_evaluate prices ONE surface you give (circle by centre and
  radius, three points, or a polyline whose x advances from one end to the
  other) without a search.
* Warnings are the program speaking: read them. A result is 'stale' when
  the model changed after it was computed.

## Undo and scripts
* Every edit is one undo step: project_history(action='undo').
* python_exec runs Python with `project` (the live model), `api` (every
  operation: api.material_set(...)), `np`, `ogr_core`, `ogr_slip2d` and
  `result(result_id)`. The whole script is one undo step, rolled back if it
  raises. Use it for what no tool covers yet.

## When OGR Slip2D is open, you work on its window
By default, if the program is open (its agent bridge starts with it), a
call goes to the WINDOW; if it is not, to models of this server's own.
server_info says which in 'attached_to_window' ('next_call_goes_to'), and
each model in 'open_models' says 'in_window'. If the window runs another
version than this server, server_info says so in 'warnings', and what to
restart. A project_id, job_id or
result_id of the server's own keeps going to it. On the window:
* The model IS the user's: they see every edit, and each edit is one step
  of the window's Edit > Undo (the user's steps are yours to undo too).
* project_new and project_open open in the window, and refuse while it has
  unsaved changes: save them (project_save) or ask the user. project_close
  does not close the window's model.
* While the window is computing, an edit answers E_BUSY: retry later.
* An analysis you run is shown in the window's results panel.
* model_render(source='window') is a capture of the real canvas.

## Files
Paths are absolute, or relative to the folder the server was started with
(--workdir). Nothing is overwritten unless overwrite=true.
"""
