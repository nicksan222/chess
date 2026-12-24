"""Schematic conversion must retain declared nets and explained unused pins."""

import json
import shutil
import subprocess
import tempfile
import unittest
from enum import StrEnum
from pathlib import Path
from typing import cast

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Net,
    NoConnect,
    Pad,
    PinRole,
    Placement,
    Point,
    Product,
)
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board
from pcb.harness.base.pcbnew.render.schematic import pin_types, write_schematic


class SchematicTest(unittest.TestCase):
    def test_writes_embedded_symbols_and_exact_declared_net_labels(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            paths = write_schematic(sample_board(), target, "tiny")
            self.assertTrue(paths.root.is_file())
            self.assertEqual(len(paths.sheets), 1)
            sheet = paths.sheets[0].read_text()
            self.assertIn("(lib_symbols", sheet)
            self.assertIn('(global_label "GND"', sheet)
            self.assertIn('(reference "U1")', sheet)

    def test_same_declaration_generates_identical_schematic_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, second = root / "first", root / "second"
            first.mkdir()
            second.mkdir()
            a = write_schematic(sample_board(), first, "tiny")
            b = write_schematic(sample_board(), second, "tiny")
            self.assertEqual(a.root.read_bytes(), b.root.read_bytes())
            self.assertEqual(a.sheets[0].read_bytes(), b.sheets[0].read_bytes())

    def test_unused_pin_gets_no_connect_marker_and_no_net_label(self) -> None:
        source = sample_board()
        part = cast(BoardComponent[Pin], source.components()[0])
        declaration = Circuit(Nets, outline=source.outline)
        declaration.place(
            BoardComponent,
            reference=part.reference,
            definition=part.definition,
            placement=part.placement,
            purpose=part.purpose,
            pins={Pin.A: Nets.POWER, Pin.B: NoConnect("unused fixture terminal")},
        )
        with tempfile.TemporaryDirectory() as directory:
            files = write_schematic(declaration, Path(directory), "tiny")
            content = files.sheets[0].read_text()
            self.assertEqual(content.count("(no_connect "), 1)
            self.assertNotIn('(global_label "GND"', content)
            self.assertTrue((Path(directory) / "board.kicad_sym").is_file())
            self.assertTrue((Path(directory) / "sym-lib-table").is_file())

    def test_only_the_first_land_of_a_pin_carries_its_role(self) -> None:
        """Two lands of one output are one contact, not two fighting drivers."""
        definition = ComponentDefinition(
            Product("DRIVER", "Maker", "Part", "Pkg", (1, 1, 1), "drawing"),
            Pin,
            Courtyard(6, 3),
            land_pattern=LandPattern(
                Pin,
                (
                    Pad(Pin.A, Point(-2, 0), 1, 1),
                    Pad(Pin.B, Point(0, 0), 1, 1),
                    Pad(Pin.B, Point(2, 0), 1, 1, number="tab"),
                ),
            ),
            pin_roles={Pin.A: PinRole.POWER_INPUT, Pin.B: PinRole.OUTPUT},
        )
        circuit = Circuit(Nets, outline=BoardOutline(20, 10))
        part = circuit.place(
            BoardComponent,
            reference="U1",
            definition=definition,
            placement=Placement(0, 0),
            purpose="fixture",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
        self.assertEqual(
            pin_types(cast(BoardComponent[StrEnum], part)),
            {"1": "power_in", "2": "output", "tab": "passive"},
        )

    def test_parts_without_roles_stay_unspecified(self) -> None:
        part = cast(BoardComponent[StrEnum], sample_board().components()[0])
        self.assertEqual(pin_types(part), {"1": "unspecified", "2": "unspecified"})

    def test_a_power_flag_adds_one_labelled_flag_on_its_own_sheet(self) -> None:
        circuit = sample_board()
        circuit.power_flags = (Nets.POWER,)
        with tempfile.TemporaryDirectory() as directory:
            files = write_schematic(circuit, Path(directory), "tiny")
            self.assertEqual(files.sheets[-1].name, "power-flags.kicad_sch")
            flags = files.sheets[-1].read_text()
            self.assertEqual(flags.count("(pin power_out "), 1)
            self.assertEqual(flags.count('(global_label "+3V3"'), 1)
            self.assertIn("power-flags.kicad_sch", files.root.read_text())
            self.assertEqual(set(files.symbol_paths), {"U1"})

    def test_impossible_power_flags_are_rejected(self) -> None:
        class OtherNet(Net):
            POWER = "+3V3"

        class SpareNets(Net):
            POWER = "+3V3"
            SPARE = "SPARE"

        spare = Circuit(SpareNets, outline=BoardOutline(20, 10))
        spare.power_flags = (SpareNets.SPARE,)
        foreign, repeated = sample_board(), sample_board()
        foreign.power_flags = cast(tuple[Nets, ...], (OtherNet.POWER,))
        repeated.power_flags = (Nets.POWER, Nets.POWER)
        for circuit, message in (
            (foreign, "net enum"),
            (repeated, "one power flag"),
            (spare, "without pins: SPARE"),
        ):
            with (
                self.subTest(message=message),
                tempfile.TemporaryDirectory() as directory,
                self.assertRaisesRegex(ValueError, message),
            ):
                write_schematic(cast(Circuit[Net], circuit), Path(directory), "tiny")

    @unittest.skipUnless(shutil.which("kicad-cli"), "KiCad required")
    def test_generated_footprint_id_agrees_with_schematic(self) -> None:
        from .project import write_schematic_project

        plain, flagged = sample_board(), sample_board()
        flagged.power_flags = (Nets.POWER, Nets.GROUND)
        for circuit in (plain, flagged):
            with (
                self.subTest(power_flags=circuit.power_flags),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = Path(directory)
                write_schematic_project(circuit, root, "fixture")
                subprocess.run(
                    (
                        "kicad-cli",
                        "pcb",
                        "drc",
                        "--schematic-parity",
                        "--format",
                        "json",
                        "-o",
                        str(root / "drc.json"),
                        str(root / "fixture.kicad_pcb"),
                    ),
                    capture_output=True,
                    check=True,
                    timeout=30,
                )
                report = cast(
                    dict[str, object], json.loads((root / "drc.json").read_text())
                )
                self.assertEqual(report["schematic_parity"], [])
