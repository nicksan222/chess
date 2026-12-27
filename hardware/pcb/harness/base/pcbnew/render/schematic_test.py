"""Schematic conversion must retain declared nets and explained unused pins."""

import json
import re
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
    SchematicSheet,
)
from pcb.harness.base.pcbnew.layout import BoardLayout
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board
from pcb.harness.base.pcbnew.render.schematic import pin_types, write_schematic
from pcb.harness.base.pcbnew.stackup import BoardIdentity


def three_parts() -> Circuit[Nets]:
    """Three equal parts whose jobs differ."""
    definition = ComponentDefinition(
        Product(
            "TEST", "Maker", "PN-7", "Pkg", (1, 1, 1), "drawing", description="1 kohm"
        ),
        Pin,
        Courtyard(4, 3),
        land_pattern=LandPattern(
            Pin, (Pad(Pin.A, Point(-1, 0), 1, 1), Pad(Pin.B, Point(1, 0), 1, 1))
        ),
    )
    circuit = Circuit(Nets, outline=BoardOutline(40, 10))
    for number, purpose in enumerate(("sets a limit", "pulls up", "keeps off"), 1):
        circuit.place(
            BoardComponent,
            reference=f"R{number}",
            definition=definition,
            placement=Placement(10 * number - 20, 0),
            purpose=purpose,
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
    return circuit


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

    def test_every_part_shows_what_it_is_and_what_it_is_for(self) -> None:
        """A bare part number would send a repairer to a data sheet for each part."""
        with tempfile.TemporaryDirectory() as directory:
            files = write_schematic(three_parts(), Path(directory), "tiny")
            page = files.sheets[0].read_text()
        self.assertEqual(page.count('(text "1 kohm"'), 3)
        shown = re.search(r'\(property "Description" "pulls up"[^\n]*', page)
        assert shown is not None
        self.assertNotIn("hide", shown[0].split("(property", 2)[1])

    def test_a_page_holds_the_parts_of_one_subject(self) -> None:
        circuit = three_parts()
        circuit.sheets = (
            SchematicSheet("Enable and pull-up", ("R3", "R2")),
            SchematicSheet("Limit", ("R1",)),
        )
        with tempfile.TemporaryDirectory() as directory:
            files = write_schematic(circuit, Path(directory), "tiny")
            index = files.root.read_text()
            pages = [path.read_text() for path in files.sheets]
        placed = [re.findall(r'\(reference "(R\d)"\)', page) for page in pages]
        self.assertEqual(placed, [["R3", "R2"], ["R1"]])
        self.assertIn('(title "Enable and pull-up")', pages[0])
        self.assertIn('(property "Sheetname" "Enable and pull-up"', index)
        self.assertIn('(text "R3, R2"', index)

    def test_every_part_needs_exactly_one_page(self) -> None:
        for pages in (
            (("R1", "R2"),),
            (("R1", "R2"), ("R2", "R3")),
            (("R1", "R2", "R3", "R4"),),
        ):
            circuit = three_parts()
            circuit.sheets = tuple(
                SchematicSheet(f"Page {number}", references)
                for number, references in enumerate(pages)
            )
            with (
                self.subTest(pages=pages),
                tempfile.TemporaryDirectory() as directory,
                self.assertRaisesRegex(ValueError, "each part needs one page"),
            ):
                write_schematic(circuit, Path(directory), "tiny")

    def test_a_page_needs_a_title_of_its_own_and_parts(self) -> None:
        for title, references in ((" ", ("R1",)), ("Empty", ())):
            with self.subTest(title=title), self.assertRaises(ValueError):
                SchematicSheet(title, references)
        circuit = three_parts()
        circuit.sheets = (
            SchematicSheet("A", ("R1", "R2")),
            SchematicSheet("A", ("R3",)),
        )
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaisesRegex(ValueError, "titles"),
        ):
            write_schematic(circuit, Path(directory), "tiny")

    def test_every_page_names_the_revision_of_the_board(self) -> None:
        circuit = three_parts()
        circuit.layout = BoardLayout(identity=BoardIdentity("TINY", "B", "2026-01-02"))
        circuit.power_flags = (Nets.POWER,)
        with tempfile.TemporaryDirectory() as directory:
            files = write_schematic(circuit, Path(directory), "tiny")
            for path in (files.root, *files.sheets):
                with self.subTest(path=path.name):
                    text = path.read_text()
                    self.assertIn('(date "2026-01-02") (rev "B")', text)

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
        paged = three_parts()
        paged.sheets = (
            SchematicSheet("One: pull-ups", ("R3", "R2")),
            SchematicSheet("Another", ("R1",)),
        )
        for circuit in (plain, flagged, paged):
            with (
                self.subTest(flags=circuit.power_flags, pages=circuit.sheets),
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
