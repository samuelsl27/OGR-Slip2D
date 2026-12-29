# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.160, widened in v0.1.628 (D535) — No commercial product name anywhere in
the repository.

WHAT INVARIANT THIS PROTECTS. ``AGENTS.md`` allows reading the commercial
documentation in ``docs/reference/`` to learn WHAT a function does and how the
interface should behave, but forbids any reference to those products or their
trademarks, and copying their text; formulas are cited by their original
scientific source. The rule is not cosmetic. This project is published under
AGPL, and the provenance of a formula is the difference between a citation a
reader can check — Bishop (1955), Spencer (1967), Greco (1996), Su (2009) —
and a name that only says which program happened to be on the author's screen.

WHAT IT READS. Every text file of the repository, its path included: code,
tests, documents, changelogs, specifications and validation cases. Until
v0.1.628 it read the ``.py`` of four folders, and let the validation tests name
the files of the bank their numbers came from. The names went on accumulating
where nobody looked: 219 files had one, changelogs the most, and three comments
of the engine named a second program the pattern did not know.

THE PROVENANCE OF A NUMBER IS STILL WRITTEN, with a neutral identifier: which
worked example and which run, or which manual and which problem ("manual 02,
problem 091"). The file behind each one is in a table next to the verification
bank, outside the repository. Without the identifier a validated factor of
safety would have nothing to be checked against, which is rule 1 turned off to
satisfy this one: ``TestTheProvenanceIsNeutralAndStillThere`` holds it.

WHY THE NAMES ARE ASSEMBLED FROM FRAGMENTS BELOW. Spelled out, this file would
be the only place in the tree still carrying them, and this test would have to
exempt ITSELF — the one exemption a guard like this cannot afford, because it
is the file most likely to grow the next one. So nothing is skipped.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent

# Split on purpose — see the docstring. The halves are meaningless apart, so
# this file does not match its own pattern and needs no exemption.
_NAME = "Sli" + "de"
_SISTERS = ("R" + "S2", "R" + "S3", "Pha" + "se2")
#: Written as a regular expression where the name is also spelt with a space
#: or a hyphen.
_BRANDS = ("Rocs" + "cience", "Geo[ -]?St" + "udio", "SLO" + "PE[/-]?W",
           "SE" + "EP[/-]?W", "SIG" + "MA[/-]W", "G" + "EO[ -]?5",
           "Flex[ -]?" + "PDE", "asl" + "ide", "Roc" + "Data", "RS" + "Data",
           "PLA" + "XIS", "UTE" + "XAS")
_EXTENSIONS = ("sl" + "im", "sl" + "md", "sl" + "i", "s" + "01")
#: Pages and pictures of the help system that the tree has cited. Not all of
#: them: a page whose name is two everyday words cannot be told from a title.
_HELP_FILES = ("Water_" + "Parameters", "Add_Material_" + "Boundary",
               "Define_Tension_" + "Crack", "Strenght_" + "Type",
               "Surface_" + "Options", "Path_" + "Search.htm",
               "Slope_" + "Search.htm", "Optimize_" + "Surfaces",
               "Groundwater_" + "Overview", "Groundwater_" + "Methods",
               "Transient_" + "Groundwater", "Probabilistic_" + "Analysis",
               "Statistical_" + "Distributions", "Advanced_Project_" +
               "Settings", "Summary_of_" + "Error_Codes",
               "eq_" + "undrained", "eq_" + "aniso", "fig_" + "gridsearch")

#: THE ONLY EXCEPTION, and a written decision (the owner's, 2026-12-29): a
#: program by S. Sharma whose reference manual (1996) is the source of the
#: algorithm of the Path Search, and the author of a published case. It is a
#: bibliographic citation, and without it that algorithm would have no source.
#: Another name here costs another decision, with its reason in the changelog.
_CITED = frozenset({"XST" + "ABL"})

_ALL_NAMES = _SISTERS + _BRANDS + tuple(_CITED)


def _pattern(names):
    """The product is also an everyday word ("the mass may slide"), so its bare
    name counts only with a capital; with a digit behind it counts always, and
    so do the names the validation tests had. The names that could be the tail
    of an identifier are looked for whole."""
    word = r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])"
    rest = "|".join(n for n in names if n not in _SISTERS)
    return re.compile("|".join(
        [r"(?<![A-Za-z0-9])%s(?: ?[0-9])?(?![A-Za-z0-9])" % _NAME,
         r"\b%s(?: ?[0-9])?\b" % _NAME.upper(),
         r"(?i:(?<![a-z])%s[23])" % _NAME,
         r"(?i:%s_?(?:validation|legend))" % _NAME]
        + [word % w for w in names if w in _SISTERS]
        + [r"(?i:(?<![a-z])(?:%s))" % rest]
        + [r"(?i:\.(?:%s)\b)" % "|".join(_EXTENSIONS)]
        + [re.escape(h) for h in _HELP_FILES]))


_FORBIDDEN = _pattern([n for n in _ALL_NAMES if n not in _CITED])

#: What any match has to contain, in lower case. Looking for these first takes
#: the reading of the whole repository from 4 s to two.
_SEEDS = tuple(s.lower() for s in (_NAME,) + _SISTERS + tuple(
    re.split(r"[\[ ]", b)[0] for b in _BRANDS) + _HELP_FILES
    + tuple("." + e for e in _EXTENSIONS))


def _names_a_product(text) -> bool:
    low = text.lower()
    return any(s in low for s in _SEEDS) and bool(_FORBIDDEN.search(text))


def _files():
    """The files of the repository, those not committed yet included: git
    knows them, and leaves out what ``.gitignore`` does. A copy without git
    is read whole, but for its hidden and compiled folders."""
    if (_ROOT / ".git").exists():
        out = subprocess.run(
            ["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=_ROOT,
            capture_output=True, check=True).stdout.decode("utf-8")
        return [f for f in out.split("\0") if f and (_ROOT / f).is_file()]
    names = (p.relative_to(_ROOT) for p in _ROOT.rglob("*") if p.is_file())
    return [n.as_posix() for n in names if not any(
        part.startswith(".") or part == "__pycache__" for part in n.parts)]


def _text(path):
    """The text of a file, or None if it is not a text file."""
    data = path.read_bytes()
    if b"\0" in data:
        return None
    return data.decode("utf-8", errors="replace")


class TestNoVendorNames:
    def test_no_file_of_the_repository_names_a_product(self):
        hits = []
        for f in _files():
            if _names_a_product(f):
                hits.append("%s: its own path" % f)
            text = _text(_ROOT / f) or ""
            low = text.lower()
            if not any(s in low for s in _SEEDS):
                continue
            for n, line in enumerate(text.splitlines(), 1):
                if _names_a_product(line):
                    hits.append("%s:%d: %s" % (f, n, line.strip()[:90]))
        assert not hits, (
            "%d line(s) name a commercial product, one of its files or a page "
            "of its help. Cite the original scientific source, say \"the "
            "reference\", or give the manual and the problem:\n%s"
            % (len(hits), "\n".join(hits[:20])))

    def test_every_part_of_the_repository_is_read(self):
        """The guard has to be inside what it guards, and so do the folders it
        did not read until v0.1.628."""
        files = _files()
        assert "tests/" + Path(__file__).name in files
        for start in ("ogr_slip2d/", "ogr_gui/", "ogr_cli/", "ogr_api/",
                      "ogr_mcp/", "tests/", "docs/changelog/", "docs/audits/",
                      "spec/", "validacion/casos/", "README.md", "AGENTS.md"):
            read = [f for f in files if f.startswith(start)
                    and _text(_ROOT / f) is not None]
            assert read, start

    def test_the_only_exception_is_the_citation(self):
        """An exception must cost a decision."""
        assert _CITED == {"XST" + "ABL"}
        assert _pattern(_ALL_NAMES).search("the XST" + "ABL generator")
        assert not _names_a_product("the XST" + "ABL generator")


class TestThePatternItself:
    def test_it_catches_every_spelling_the_tree_actually_had(self):
        """Taken from the inventories of v0.1.159 and v0.1.626, not invented:
        each of these was a real line somewhere in the repository."""
        samples = ["(%s convention)" % _NAME, "per %s2 rules" % _NAME,
                   "the %s2/%s3 documentation" % (_NAME, _NAME),
                   "%s's rule" % _NAME, "%s-style default" % _NAME,
                   "| FoS | vs %s |" % _NAME, "%s 6.0" % _NAME,
                   "defined, %s will divide" % _NAME.upper(),
                   "per %s's %s.htm" % (_NAME, _HELP_FILES[0]),
                   "%s2d_Ej_1_General.%s" % (_NAME, _EXTENSIONS[3]),
                   "%s_GroundwaterVerification.pdf" % _NAME,
                   "02_%s2_Problema079/modelo_1_path.ogr" % _NAME,
                   "_tools/%s2_a_ogr.py" % _NAME.lower(),
                   "%s_Verification Manuals" % _SISTERS[0],
                   "the %s tree" % _SISTERS[0], "de %s y" % _SISTERS[1],
                   "tests/test_%s_validation_ej1.py" % _NAME.lower(),
                   "class Test%sValidationEj1:" % _NAME,
                   "03_%s_Problema004" % _SISTERS[0],
                   "02_%s_Problema001" % _NAME,
                   "A.%s" % _EXTENSIONS[3].upper(),
                   "%s4, same table" % _BRANDS[-1], "G" + "EO5", "G" + "EO 5",
                   "Geo St" + "udio", "SLO" + "PE-W"]
        samples += ["the " + re.sub(r"\[(.).*?\]\??", r"\1", b) + " manual"
                    for b in _BRANDS]
        samples += ["`.%s`" % e for e in _EXTENSIONS]
        samples += ["%s.htm" % h for h in _HELP_FILES]
        for s in samples:
            assert _names_a_product(s), s

    def test_it_leaves_the_everyday_word_alone(self):
        """The product is also a word of the trade."""
        word = _NAME.lower()
        for s in ("the mass may %s along the base" % word,
                  "landslides", "%s_sign" % word, "ENDPOINTS_%s_ON" % word.upper(),
                  "test_bishop_general_%s_sense" % word, "Q%sr" % _NAME,
                  "TestFreeEnds%sAlongTheGround" % _NAME,
                  "land%s2" % word, "canva%s" % word, "errors" + "Data",
                  "parameters" + "Data", "proc" + "Data"):
            assert not _names_a_product(s), s


class TestTheProvenanceIsNeutralAndStillThere:
    def test_the_validation_tests_say_where_their_numbers_come_from(self):
        """The other half of the same decision: if a later cleanup deletes the
        provenance, the numbers stop being checkable and rule 1 is what
        breaks, not this one."""
        for name, identifier in (
                ("test_reference_validation_ej1.py", "Ej_1, the general run"),
                ("test_reference_validation_ej2_v184.py",
                 "Ej_2, the general run"),
                ("test_reference_validation_ej2_piezo_v194.py",
                 "piezometric-line run of Ej_2"),
                ("test_grid_radius_rule_v188.py",
                 "00_2026_08_17_Test_Regla_radios"),
                ("test_support_failure_v1161.py",
                 "problem 091 of manual 02"),
                ("test_ordinary_side_water_v1584.py", "VM03, 04/2016")):
            text = (_ROOT / "tests" / name).read_text(encoding="utf-8")
            assert identifier in text, (name, identifier)
