"""Pads without a part are board copper: nobody buys them and no machine places them."""

import csv
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import cast

from pcb.harness import BoardComponent, Circuit, Placement

from ..outline import BoardOutline
from .feature_board_test import CONNECTOR, TEST_PAD, Nets, Pin

PADS = replace(TEST_PAD, bare_copper=True)


def board() -> Circuit[Nets]:
    """One connector that is bought, and one pair of test pads that is not."""
    circuit = Circuit(Nets, outline=BoardOutline(40, 40))
    for reference, definition, x_mm in (("J1", CONNECTOR, 10), ("TP1", PADS, -10)):
        circuit.place(
            BoardComponent,
            reference=reference,
            definition=definition,
            placement=Placement(x_mm, 0),
            purpose="bought or bare",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
    return circuit


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


class BareCopperTest(unittest.TestCase):
    def test_a_part_is_bought_unless_it_says_otherwise(self) -> None:
        self.assertFalse(CONNECTOR.bare_copper)

    def test_pads_that_take_solder_paste_wait_for_a_part(self) -> None:
        """Marked by mistake, a real part would be missing from the order."""
        with self.assertRaisesRegex(ValueError, "without solder paste"):
            replace(CONNECTOR, bare_copper=True)
        with self.assertRaisesRegex(ValueError, "without solder paste"):
            replace(PADS, land_pattern=None)


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and shutil.which("kicad-cli"), "KiCad required"
)
class NativeBareCopperTest(unittest.TestCase):
    def test_kicad_neither_buys_nor_places_it(self) -> None:
        import pcbnew

        from .project import write_schematic_project

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_schematic_project(board(), root, "fixture")
            path = root / "fixture.kicad_pcb"
            native = pcbnew.LoadBoard(str(path))
            for reference, bare in (("J1", False), ("TP1", True)):
                footprint = native.FindFootprintByReference(reference)
                assert footprint is not None
                with self.subTest(reference=reference):
                    self.assertEqual(footprint.IsExcludedFromBOM(), bare)
                    self.assertEqual(footprint.IsExcludedFromPosFiles(), bare)
            for command in (
                ("export", "pos", "--format", "csv", "--units", "mm"),
                ("drc", "--format", "json", "--schematic-parity"),
            ):
                output = root / f"{command[0]}.out"
                subprocess.run(
                    ("kicad-cli", "pcb", *command, "-o", str(output), str(path)),
                    capture_output=True,
                    check=True,
                    timeout=60,
                )
            self.assertEqual([row["Ref"] for row in rows(root / "export.out")], ["J1"])
            report = cast(dict[str, object], json.loads((root / "drc.out").read_text()))
            # The schematic must say the same, or KiCad reports a difference.
            self.assertEqual(report["schematic_parity"], [])
