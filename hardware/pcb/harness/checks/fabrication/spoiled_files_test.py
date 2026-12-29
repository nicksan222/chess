"""Change the files of the sample board as a mistake would, and compare them again."""

import importlib.util
import re
import shutil
import tempfile
import unittest
from collections.abc import Callable, Mapping
from functools import cache
from pathlib import Path

from pcb.harness import Circuit
from pcb.harness.base.pcbnew.render.bom_test import Nets
from pcb.harness.base.pcbnew.render.fabrication import ORDER_NOTE

from .comparison import Comparison, compare
from .sample_files_test import (
    FACTS,
    NAME,
    Files,
    export_sample,
    sample_board,
    write_sample,
)

TOP, GROUND, POWER, BOTTOM = (
    f"{NAME}-{layer}_Cu.gbr" for layer in ("F", "In1", "In2", "B")
)
MASK, BOTTOM_MASK = f"{NAME}-F_Mask.gbr", f"{NAME}-B_Mask.gbr"
PASTE = f"{NAME}-F_Paste.gbr"
LEGEND, BOTTOM_LEGEND = f"{NAME}-F_Silkscreen.gbr", f"{NAME}-B_Silkscreen.gbr"
EDGE = f"{NAME}-Edge_Cuts.gbr"
PLATED, BARE = f"{NAME}-PTH.drl", f"{NAME}-NPTH.drl"
POSITIONS, PARTS = "positions.csv", "assembly-bom.csv"
NOTE = ORDER_NOTE

type Edit = Callable[[Files], None]
# What is wrong, the change that makes it so, and what the comparison must say.
type Faults = Mapping[str, tuple[Edit, str]]


def replaced(member: str, pattern: str, new: str) -> Edit:
    """Change every place in a file that matches. There must be one."""

    def edit(files: Files) -> None:
        files[member], count = re.subn(pattern, new, files[member], flags=re.DOTALL)
        if not count:
            raise AssertionError(f"{member} has no {pattern!r}")

    return edit


def both(first: Edit, second: Edit) -> Edit:
    """Make two changes that belong together."""

    def edit(files: Files) -> None:
        first(files)
        second(files)

    return edit


def exchanged(one: str, other: str) -> Edit:
    """Exchange what two files hold, but not what they say about themselves."""

    def purpose(content: str) -> str:
        found = re.search(r"TF\.FileFunction,[^*\n]*", content)
        assert found is not None
        return found[0]

    def edit(files: Files) -> None:
        first, second = files[one], files[other]
        files[one] = second.replace(purpose(second), purpose(first))
        files[other] = first.replace(purpose(first), purpose(second))

    return edit


@cache
def _good_files() -> Files:
    with tempfile.TemporaryDirectory() as directory:
        return export_sample(Path(directory))


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and shutil.which("kicad-cli"),
    "KiCad Python and CLI required",
)
class SpoiledFiles(unittest.TestCase):
    """A base for tests that spoil the files."""

    def spoiled(self, *edits: Edit, circuit: Circuit[Nets] | None = None) -> Comparison:
        files = dict(_good_files())
        for edit in edits:
            edit(files)
        with tempfile.TemporaryDirectory() as directory:
            write_sample(files, Path(directory))
            return compare(circuit or sample_board(), FACTS, Path(directory), NAME)

    def assert_all_noticed(self, faults: Faults) -> None:
        """Spoil the files with one fault after the other, and look for its message."""
        for name, (edit, message) in faults.items():
            with self.subTest(name):
                findings = self.spoiled(edit).findings
                self.assertTrue(
                    any(re.search(message, finding) for finding in findings),
                    f"nothing says {message!r} in {findings}",
                )
