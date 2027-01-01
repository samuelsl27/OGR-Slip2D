<!-- SPDX-License-Identifier: AGPL-3.0-or-later -->

<div align="center">

# OGR Slip2D

### part of the **OpenGeoRock** suite

**Open-source geotechnical software, built in the open.**

Slope stability by limit equilibrium, finite-element groundwater and
probabilistic analysis — in Python, readable, tested and free.

[![release](https://img.shields.io/badge/release-0.1.549-blue)](#download-and-install)
[![tests](https://img.shields.io/badge/tests-7934%20passing-brightgreen)](#tests)
[![licence](https://img.shields.io/badge/licence-AGPL--3.0--or--later-blue)](LICENSE)
[![platforms](https://img.shields.io/badge/Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-installers-informational)](#download-and-install)

**English** · [Español](README.es.md)

[opengeorock.org](https://opengeorock.org) ·
[Download](#download-and-install) ·
[Validation](#validation) ·
[Contributing](CONTRIBUTING.md) ·
[Licence](#licence)

<img src="docs/images/hero-analysis.png" alt="Grid search over a slope: the colour of each centre is its lowest factor of safety, the critical circle in red among the candidate circles in green" width="820">

</div>

---

## Why it exists

Almost every program a geotechnical engineer depends on is closed, expensive
and opaque — a black box at the centre of decisions about dams, slopes,
tunnels and foundations. When a factor of safety comes out at 1.32, there is
no way to read *why*.

OpenGeoRock rebuilds those tools in the open: a computation core in plain
Python, a desktop interface, and a test suite anyone can inspect. **Every
method is checked against a published case**, and the whole program is
measured against public verification banks, with every disagreement written
down. Results can be checked instead of believed.

---

## Download and install

Installers for the three systems are on the
[releases page](https://github.com/samuelsl27/OGR-Slip2D/releases). Each one
has a wizard, puts OGR Slip2D in the system's menu with its icon, and opens
`.ogr` projects with a double click. Nothing to unzip, no Python needed.

| System | File | How |
|---|---|---|
| Windows 10/11 (x64) | `OGR-Slip2D-0.1.549-windows-x64-setup.exe` | Wizard in English or Spanish (Windows' language). "Only for me" needs no administrator rights. |
| Windows, deployment | `OGR-Slip2D-0.1.549-windows-x64.msi` | `msiexec /i … /qn` for all users; add `MSIINSTALLPERUSER=1` for the current one. Use the `.exe` or the `.msi`, not both. |
| macOS 14.4+ (Apple Silicon) | `OGR-Slip2D-0.1.549-macos-arm64.pkg` | The macOS Installer; the app goes to Applications. |
| Debian, Ubuntu (x86_64) | `ogr-slip2d_0.1.549_amd64.deb` | `sudo apt install ./ogr-slip2d_0.1.549_amd64.deb` |
| Fedora, RHEL, openSUSE (x86_64) | `ogr-slip2d-0.1.549-1.x86_64.rpm` | `sudo dnf install ./ogr-slip2d-0.1.549-1.x86_64.rpm` |

**The installers are not signed.** The first time, Windows SmartScreen may say
"Windows protected your PC" (choose *More info* → *Run anyway*), and macOS may
refuse the package (System Settings → Privacy & Security → *Open Anyway*).

Uninstalling keeps your projects and settings: Windows from *Settings → Apps*,
Linux with `apt remove ogr-slip2d` or `dnf remove ogr-slip2d`, and macOS with
`sudo "/Applications/OGR Slip2D.app/Contents/Resources/uninstall.sh"` (macOS
has no uninstaller of its own).

Each installed copy can check itself: `ogr-slip2d --self-test report.json`
(on Windows, `"OGR Slip2D.exe" --self-test report.json`) solves ACADS problem
1(a) without a window and compares it with the published mean of 33 programs.

The installers carry the program and its window. The **MCP server** for AI
agents and the **command line** are installed from the source code (below).

---

## What OGR Slip2D does

![The modelling window: geometry, search grid coloured by factor of safety, the critical circle and the results table](docs/images/01-modeler.png)

### Limit equilibrium

**Ten methods**: Ordinary/Fellenius, Bishop simplified, Janbu simplified and
corrected, Spencer, GLE/Morgenstern-Price, Lowe-Karafiath, Corps of Engineers
#1 and #2, and Sarma with non-vertical slices.

**Seven searches** — grid, slope, auto-refine, block, path, simulated
annealing and particle swarm — over **circular and non-circular** surfaces,
with composite surfaces, slope limits, random-walk optimisation and
**focused search** by window, line, point or tangent, which filters circles
*before* evaluating them.

**23 strength models**: Mohr-Coulomb, undrained (constant, by depth from a
layer or a datum, by distance to the slope), Hoek-Brown and generalised
Hoek-Brown, power curve, hyperbolic, Barton-Bandis, vertical stress ratio,
drained-undrained, SHANSEP, linear and generalised anisotropic, Snowden,
shear-normal, step, discrete and c-φ functions, infinite strength and no
strength.

**Nine support types** (end-anchored and grouted tiebacks, soil nails,
geosynthetics, piles and micropiles, helical anchors, retaining walls by
earth-pressure force, user-defined), distributed and line loads, pseudo-static
seismic loading and seismic records, tension cracks, and **Eurocode 7** partial
factors (DA1-C1, DA1-C2, DA2, DA3).

<img src="docs/images/03-materials.png" alt="Material dialog: unit weight, strength type and water parameters" width="620">

### Finite-element groundwater

- **T3 meshing** over the material regions, conforming across interfaces.
- **Saturated steady state** with an anisotropic conductivity tensor per
  material; **unsaturated flow** with six permeability functions (simple,
  Brooks-Corey, Fredlund-Xing, Gardner, van Genuchten, user-defined).
- **Phreatic surface and seepage faces** by nodal switching.
- **Transient analysis** in stages (mixed form of the Richards equation) with
  a **factor of safety per stage**: a rapid drawdown becomes a stability
  history.
- Pressures interpolated at the slice bases, with suction through the
  extended Mohr-Coulomb envelope.

### Probabilistic and sensitivity analysis

Seven distributions with relative truncation, Monte Carlo and Latin hypercube
sampling, cohesion–friction correlation, Global Minimum and Overall Slope
analyses, probability of failure, reliability index, convergence plots and
sensitivity sweeps ranked by influence.

### Interpreting results

![The interpretation window: legend of factors of safety, the critical surface, the summary, the surfaces ranked by factor of safety and the slice data](docs/images/02-interpret.png)

Contours of the search, the surfaces ranked by factor of safety, slice data,
free-body and force diagrams, queries along lines, graphs, PDF reports and
DXF export.

### And also

Back analysis of support forces, a Hoek-Brown parameter calculator, **DXF**
import and export with geometry cleanup, an annotation layer, undo and redo,
an embedded Python terminal, and a **Spanish / English**
interface.

### Driven by an AI agent (MCP)

An **MCP server** lets an AI agent build a model, analyse it, read the
results and see a picture of them: one tool per operation, over stdio or
HTTP with a token. If the program is open, the agent works in *its* window
and every edit can be seen and undone. It has been used from Claude Code,
Claude Desktop, LM Studio and Open WebUI. Install it from the source code with the
`[mcp]` extra and run `ogr-slip2d-mcp`; setup for each client, security and
the tool list are in [docs/mcp/](docs/mcp/README.md) (in Spanish).

---

## Validation

### Each method against a published case

The suite checks numbers against **external references and analytic
identities**, never against snapshots of its own output — a snapshot locks in
whatever bug may be there.

| What | Reference | Result |
|---|---|---|
| The ten LEM methods | published factor of safety of each reference case | all within 0.7 % |
| Corps of Engineers #1 and #2 | USACE EM 1110-2-1902, App. G, slice by slice | −0.5 % |
| Grid and slope search | ACADS 1(a), mean of 33 programs (Giam & Donald 1989) | 0.987 vs 0.991 |
| Confined seepage | closed-form Darcy solution | 0.000 % |
| Layered media | harmonic and arithmetic averages | 0.000 % |
| Transient | erfc step response | 0.11 % |
| Transient at long time | must reproduce the steady state | 0.0000 m |
| Back analysis | active = passive at FS = 1 | exact identity |
| Hoek-Brown | GSI = 100, D = 0 → mb = mi, s = 1, a = 0.5 | exact |
| DXF round trip | same area, vertices on the originals | < 1e-6 |

### Against public verification banks

Version 0.1.548 was measured, row by row, against the verification manuals of
a commercial slope program (its published problems, each citing its original
source: Duncan & Wright, the EM 1110-2-1902, ACADS, Hoek & Bray…) and against
the slope engineering manuals of a second commercial program. Each problem has
its model rebuilt from the text, the figure checked, the calculation run, and
the verdict written down with its reason.

| Bank | Rows | OK | Review | Discrepancy | Not reproducible / not comparable | Other |
|---|---|---|---|---|---|---|
| Limit equilibrium (manual 02) | 566 | **318** | 57 | 29 | 91 | 41 inconclusive (random search), 13 mechanism not reproduced, 6 manual errata, 11 omitted or without data |
| Sarma (manual 03) | 13 | 1 | 3 | 7 | 2 | — |
| Probabilistic (manual 04) | 12 | 8 | — | — | 4 omitted (no such function yet) | — |
| Groundwater (manual 05) | 156 with a number | 117 | 26 | 13 | — | 210 rows with no published figure |
| Hand calculations (06, 07) | — | all OK | — | — | — | — |
| Second program's manuals | 36 | 12 | 11 | 7 | 3 | 3 inconclusive |

"Review" means within a few per cent but not explained to the last digit;
"discrepancy" means the difference is real and each one has an open ticket.
Against the previous full measurement (0.1.160), the limit-equilibrium bank
went from 258 to 318 OK and from 64 to 29 discrepancies.

### Where it is reliable, and where not yet

Reliable today for **circular and non-circular limit-equilibrium analysis of
soil and rock slopes** with the common methods (Bishop, Spencer,
Morgenstern-Price, Janbu), water by water table, piezometric lines, *ru* or
finite-element seepage, supports and loads: this is where the banks agree.

**Known limitations**: 48 tickets are open after the re-evaluation of December
2026, each with its evidence and a written plan to resolve it. In the engine:
the block search can miss a deep mechanism, some reinforced and anisotropic
models stay 1–3 % from the reference, and Corps of Engineers #2 differs by
1.7 % from it on the same surface. In the interface: undoing a dialog step can break the
undo of earlier steps, with a Spanish system a typed "1.2" is read as 12,
focus objects are not drawn, the image export comes out flipped and the print
preview is blank. As the licence says, **there is no warranty**: check the
results against an independent calculation before basing a design on them.
A project is signed by a person, not by a program.

---

## From the source code

Python **3.11 or newer** and **git**.

```bash
git clone https://github.com/samuelsl27/OGR-Slip2D.git
cd OGR-Slip2D
python -m venv .venv
.venv/bin/python -m pip install -e ".[mcp]"      # Windows: .venv\Scripts\python
.venv/bin/python -m ogr_gui                      # the window
.venv/bin/python -m ogr_cli --help               # the command line
.venv/bin/ogr-slip2d-mcp                         # the MCP server
```

The shared core, `ogr_core` (geometry, materials, the project model, DXF,
reports, and the finite-element mesh and seepage), is the `ogr-core` package
of [OGR-Core](https://github.com/samuelsl27/OGR-Core): `pyproject.toml` pins
it to a tag and the install brings it. So are the pieces of the interface the
suite shares, `ogr_ui`, the `ogr-gui` package of
[OGR-GUI](https://github.com/samuelsl27/OGR-GUI).

From Python:

```python
from ogr_core.project import Project
from ogr_slip2d import BishopSimplified, GridSearch

project = Project.load("my_slope.ogr")
result = GridSearch(method=BishopSimplified(), num_slices=25).run(project)
print(f"critical FoS = {result.critical.fos:.4f}")
```

`examples/api_acads.py` does a whole analysis through the operations layer,
as an AI agent does through the MCP server.

### Building the installers

`packaging/build.py` freezes the program with PyInstaller (the `build` extra),
checks the frozen executable with `--self-test` and builds the installers of
the system it runs on; `packaging/check_installers.py` installs, checks and
uninstalls them. The `release` workflow does it on Windows, macOS and Linux
when a version tag is pushed. Details in
[spec 011](spec/features/011-instaladores/spec.md) (in Spanish).

---

## Tests

```bash
QT_QPA_PLATFORM=offscreen python tests/_runner.py --jobs 4
```

The project uses its own runner (OGR-Core's `ogr_core.testing.runner`, set up
by `tests/_runner.py`): **pytest is not needed**, and the test modules cannot
be imported outside the runner. `QT_QPA_PLATFORM=offscreen` is needed because
the interface tests build real Qt widgets that never reach a screen.

```bash
python tests/_runner.py transient          # files whose name contains it
python tests/_runner.py -k erfc            # tests whose name contains it
python tests/_runner.py --fast --jobs 4    # everything but the slowest files
```

A filtered run says `FILTERED RUN` around its totals: it is not evidence for
a release. The runner also fails a file that leaves global state changed (the
language, an environment variable, a constant of the engine…), reported as
`✗ [LEAK]`. At 0.1.549: **7,934 tests**, about 111,000 lines of program and
206,000 of tests; the full suite took 10 minutes with `--jobs 4`
on the development PC (16 cores). The rules a change must meet are in
[`AGENTS.md`](AGENTS.md) and [`CONTRIBUTING.md`](CONTRIBUTING.md).

---

## Layout

| Package | Contents |
|---|---|
| `ogr_core` (dependency, in [OGR-Core](https://github.com/samuelsl27/OGR-Core)) | Geometry, materials, loads, supports, project model, hydraulics, statistics, DXF, reports; finite-element mesh and seepage in `ogr_core.fem` |
| `ogr_ui` (dependency, in [OGR-GUI](https://github.com/samuelsl27/OGR-GUI)) | The shared pieces of the interface: themes, icons, language, guards |
| `ogr_slip2d/` | Limit-equilibrium engine: methods, searches, slicer, focus, optimisation, back analysis |
| `ogr_gui/` | PySide6 interface: canvas, dialogs, interpretation window, translations, self-test |
| `ogr_api/` | Operations layer without Qt: validated edits, undo, background analyses, PNG render |
| `ogr_mcp/` | MCP server for AI agents (the `[mcp]` extra) |
| `ogr_cli/` | Command-line interface |
| `ogr_data/` | Placeholder for the shared materials database |
| `validacion/` | Validation cases: model, expected values and their source |
| `packaging/` | Installers: PyInstaller, Inno Setup, WiX, macOS `.pkg`, `.deb` and `.rpm` |
| `spec/` | Specifications (constitution and features) |
| `docs/` | Plans, audits, the MCP guides and the changelog |
| `tests/` | One file per area |

---

## Roadmap

OGR Slip2D is the first of five programs.

| # | Program | Scope | Status |
|---|---|---|---|
| 01 | **OGR Slip2D** | 2D stability, FE seepage, probabilistic analysis | **first release, 0.1.549** |
| 02 | OGR Data | Material properties: database, correlations, charts | in development |
| 03 | OGR FEM2D | 2D elastoplastic finite elements | in development |
| 04 | OGR Slip3D | 3D limit equilibrium | planned |
| 05 | OGR FEM3D | 3D finite elements with coupled flow | planned |

Next in Slip2D: closing the open tickets of the re-evaluation, a richer
interpretation window, and signed installers.

---

## Contributing

Any help is welcome: code, validation against real cases, bug reports, or
running the program on an actual project and reporting what broke. Read
[`CONTRIBUTING.md`](CONTRIBUTING.md) first: it explains the seven conditions
a change must meet and **why each one exists**. The first matters most:
numerical work is validated against something external, never against a
snapshot of the current output.

**The most valuable contribution is a validation case.** If you have a slope
whose factor of safety you know from a publication, another program or a hand
calculation, open an issue with the *Validation case* template.

If you develop with AI agents, [`AGENTS.md`](AGENTS.md) is the full contract:
stack, commands, the seven rules, the workflow and what not to do.
AI-assisted code is accepted **by the same standard as everything else**: if
you cannot explain why a line is there, do not submit it. Contributions are
accepted under the terms of [`CLA.md`](CLA.md).

---

## Licence

**GNU Affero General Public License v3.0 or later** (AGPL-3.0-or-later). The
The full text is in [`LICENSE`](LICENSE); the libraries bundled in the installers
and their licences are in
[`packaging/THIRD-PARTY-NOTICES.md`](packaging/THIRD-PARTY-NOTICES.md).

In practice:

- You may use OGR Suite freely, **including for professional engineering
  work**, and bill that work without paying or publishing anything. Running a
  program is not a restricted activity.
- If you **modify** it and let others use your version **remotely over a
  network** (a web service or SaaS), you must offer them the source of your
  version. Charging for that service is allowed; keeping it closed is not.
- **There is no warranty of any kind.** Results must be checked against
  independent calculations before anything is based on them. A project is
  signed by a person, not by a program.

Every file carries its SPDX identifier, and a test fails if any is missing.

> **Note on the licence change.** Until v0.1.42 the project was GPL-3.0. It
> moved to AGPL in v0.1.43 so that a modified version offered as a network
> service has to publish its source — something the GPL does not require,
> because serving a program is not distributing it. Earlier changelogs still
> say GPL-3.0 on purpose: they record what was true at the time.

---

## Team

**Samuel Sáez López** — author, copyright holder and maintainer. Mining
engineer and PhD candidate at the **Universidad Politécnica de Cartagena
(UPCT)**, in the *Technology and Modelling in Civil, Mining and Environmental
Engineering* programme.

**Prof. Emilio Trigueros Tornero** — academic supervisor of the doctoral
research at UPCT and collaborator in the scientific direction of the project.

Professional collaborator: **IMGA S.L.P.** — Ingeniería Minera, Geológica y
Ambiental.

Samuel Sáez López is the **author and copyright holder** of the source code;
Emilio Trigueros Tornero contributes **academic supervision and scientific
collaboration**.

---

## Citing

```bibtex
@software{ogr_slip2d,
  author  = {Sáez López, Samuel},
  title   = {{OGR Slip2D}: open-source slope stability, groundwater and
             probabilistic analysis ({OpenGeoRock} suite)},
  version = {0.1.549},
  year    = {2026},
  url     = {https://github.com/samuelsl27/OGR-Slip2D},
  note    = {AGPL-3.0-or-later}
}
```

---

<div align="center">

**[opengeorock.org](https://opengeorock.org)**

© 2026 Samuel Sáez López · AGPL-3.0-or-later

</div>
