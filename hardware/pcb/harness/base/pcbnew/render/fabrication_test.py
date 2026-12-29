"""The archive holds exactly what the board maker needs, and a true order note."""

import importlib.util
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from zipfile import ZipFile

from pcb.harness import BoardOutline, Circuit, Cutout, Placement, Side
from pcb.harness.base.pcbnew.layout import BoardLayout, MountingHole
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.render.bom_test import (
    LANDS,
    USB_C_AT_THE_EDGE,
    Nets,
    definition,
    order_board,
    place,
)
from pcb.harness.base.pcbnew.stackup import BoardIdentity
from pcb.harness.base.pcbnew.stackup_test import six_layers
from shared.components import DISPLAY_CONNECTOR

from .fabrication import (
    NOT_DECLARED,
    ORDER_NOTE,
    FabricationPackage,
    fabrication_files,
    fabrication_layers,
    order_note,
    package_fabrication,
    write_fabrication,
)

STACK = "6 layers, 1.6 mm, number 1 (0.21 mm outside)"
PACKAGE = FabricationPackage("sample", (), STACK)


def _six_layer_board() -> Circuit[Nets]:
    """The board of the purchase tests with everything an order needs declared."""
    circuit = order_board()
    circuit.layout = BoardLayout(
        copper_layers=6,
        holes=(MountingHole("H1", Point(0, 25), 4.2),),
        stackup=replace(six_layers(), mask_color="Green"),
        identity=BoardIdentity("SAMPLE", "B", "2026-12-24"),
    )
    return circuit


class PackageTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "cam"
        self.root.mkdir()
        self.archive = Path(temporary.name) / "output.zip"
        for name in fabrication_files("sample", 6):
            content = "M48\nM30\n" if name.endswith(".drl") else "%FSLAX46Y46*%\nM02*\n"
            (self.root / name).write_text(content)

    def _package(self) -> None:
        package_fabrication(self.root, "sample", fabrication_layers(6), self.archive)

    def test_archive_holds_the_needed_files_and_nothing_else(self) -> None:
        (self.root / "sample-job.gbrjob").write_text("{}")
        (self.root / "drill-report.txt").write_text("report")
        self._package()
        with ZipFile(self.archive) as output:
            self.assertEqual(
                sorted(output.namelist()), sorted(fabrication_files("sample", 6))
            )

    def test_each_missing_file_prevents_an_archive(self) -> None:
        for name in fabrication_files("sample", 6):
            path = self.root / name
            content = path.read_text()
            path.unlink()
            with self.subTest(name), self.assertRaisesRegex(ValueError, "missing"):
                self._package()
            self.assertFalse(self.archive.exists())
            path.write_text(content)

    def test_truncated_gerber_and_drill_files_prevent_an_archive(self) -> None:
        for name, content in (
            ("sample-In4_Cu.gbr", "%FSLAX46Y46*%\n"),
            ("sample-NPTH.drl", "M48\n"),
        ):
            (self.root / name).write_text(content)
            with self.subTest(name), self.assertRaisesRegex(ValueError, "invalid"):
                self._package()
            self.assertFalse(self.archive.exists())
            (self.root / name).write_text("%FS\nM02*" if "Cu" in name else "M48\nM30")

    def test_slot_written_as_routing_moves_prevents_an_archive(self) -> None:
        """A reader that does not know these moves leaves the hole out, silently."""
        path = self.root / "sample-PTH.drl"
        for move in ("G00X1.0Y-2.0", "M15"):
            path.write_text(f"M48\n{move}\nM30\n")
            with self.subTest(move), self.assertRaisesRegex(ValueError, "PTH.*slot"):
                self._package()
            self.assertFalse(self.archive.exists())


class OrderNoteTest(unittest.TestCase):
    def test_note_states_every_setting_the_board_declares(self) -> None:
        note = order_note(_six_layer_board(), PACKAGE)
        for line in (
            "Identity: SAMPLE REV B 2026-12-24",
            "Size: 40 x 60 mm\n",
            "Thickness: 1.6 mm on the form (this stack is 1.57 mm finished)",
            "Layers: 6, top to bottom F.Cu, In1.Cu, In2.Cu, In3.Cu, In4.Cu, B.Cu",
            f"Layer stack: {STACK}",
            "Copper: 1 oz outside, 0.5 oz inside",
            "Surface finish: ENIG",
            "Solder mask: Green",
            "Print: white, both sides",
            "Order number: none on the board",
            "Paste layers: final. Cut the stencil 1:1, 0.1 mm thick.",
            "Edge rails: on the two 60 mm sides, left and right",
            "add the rails yourself, and remove them after assembly",
            "J2 (TYPE-C-31-M-12) reaches 0.3 mm past the lower side",
            "Assembly: both sides\n",
            "underside: C1 (16ZLH470MEFC8X11.5), J1 (B2B-XH-A(LF)(SN)), J3 (2.54-2*20)",
            "underside with legs in holes: J2 (TYPE-C-31-M-12)",
        ):
            with self.subTest(line):
                self.assertIn(line, note)
        self.assertNotIn(NOT_DECLARED, note)

    def test_note_names_the_openings_inside_the_board(self) -> None:
        self.assertNotIn("Openings", order_note(_six_layer_board(), PACKAGE))
        openings = (Cutout(Point(0, 0), 8, 8, 1), Cutout(Point(12, 0), 5, 8, 1))
        circuit = Circuit(Nets, outline=BoardOutline(40, 60, openings))
        place(circuit, "J2", USB_C_AT_THE_EDGE, Placement(-5, -28.8))
        self.assertIn(
            "\nOpenings: mill out the 2 inside the outline\n",
            order_note(circuit, FabricationPackage("sample", ())),
        )

    def test_note_explains_marks_that_look_like_names_of_parts(self) -> None:
        package = replace(PACKAGE, print_note="A1 to H8 are squares.")
        note = order_note(_six_layer_board(), package)
        self.assertIn("\nA1 to H8 are squares.\n", note)

    def test_note_lists_every_sheet_of_the_stack(self) -> None:
        """The maker compares them with its own table, where a name is easily misread."""
        note = order_note(_six_layer_board(), PACKAGE)
        self.assertIn(
            "- Mask: 0.01 mm, solder mask\n"
            "- F.Cu: 0.035 mm, copper\n"
            "- Prepreg 7628: 0.2104 mm, 7628, Dk 4.4\n"
            "- In1.Cu: 0.0152 mm, copper\n"
            "- Core: 0.4 mm, FR4, Dk 4.6\n",
            note,
        )
        self.assertEqual(note.count(" mm, copper"), 6)

    def test_note_asks_to_keep_narrow_strips_of_solder_mask(self) -> None:
        circuit = _six_layer_board()
        self.assertNotIn("keep the solder mask", order_note(circuit, PACKAGE))
        # The contacts of LANDS are 1 mm apart, so 0.45 mm on each side leaves 0.1 mm.
        lands = tuple(replace(pad, solder_mask_margin_mm=0.45) for pad in LANDS)
        place(circuit, "J5", definition(DISPLAY_CONNECTOR, lands), Placement(0, 0))
        self.assertIn(
            f"J5 ({DISPLAY_CONNECTOR.mpn}): keep the solder mask between the contacts. "
            "The strips are 0.10 mm wide.",
            order_note(circuit, PACKAGE),
        )

    def test_undeclared_settings_are_named_instead_of_left_out(self) -> None:
        """The release check refuses a note that still says so."""
        note = order_note(order_board(), FabricationPackage("sample", ()))
        for setting in (
            "Identity",
            "Layer stack",
            "Copper",
            "Surface finish",
            "Solder mask",
        ):
            with self.subTest(setting):
                self.assertIn(f"{setting}: {NOT_DECLARED}", note)

    def test_open_work_is_repeated_on_the_note(self) -> None:
        package = replace(PACKAGE, pending=("Measure the supply.",))
        self.assertIn(
            "Do not order yet:\n- Measure the supply.",
            order_note(_six_layer_board(), package),
        )
        self.assertNotIn("Do not order yet", order_note(_six_layer_board(), PACKAGE))

    def test_stack_name_for_another_board_is_rejected(self) -> None:
        for name in (
            "8 layers, 1.6 mm, number 1",
            "6 layers, 1.2 mm, number 1",
            "16 layers",
            "2 mm",
        ):
            package = replace(PACKAGE, stack_name=name)
            with self.subTest(name), self.assertRaisesRegex(ValueError, name):
                order_note(_six_layer_board(), package)

    def test_stack_may_have_any_name_that_fits_the_board(self) -> None:
        """A board of 1.55 mm is sold as one of 1.6 mm."""
        for name in ("Regular", "6 layers, 1.55 mm, 0.43 mm cores"):
            with self.subTest(name):
                note = order_note(_six_layer_board(), replace(PACKAGE, stack_name=name))
                self.assertIn(f"Layer stack: {name}\n", note)

    def test_rails_avoid_the_sides_that_a_part_overhangs(self) -> None:
        circuit = _six_layer_board()
        circuit.layout = replace(circuit.layout, holes=())
        place(circuit, "J9", USB_C_AT_THE_EDGE, Placement(18.8, 25, 90))
        with self.assertRaisesRegex(ValueError, "rails.*J2.*J9"):
            order_note(circuit, PACKAGE)

    def test_board_with_parts_on_one_side_says_which(self) -> None:
        for side, text in (
            (Side.TOP, "top side only"),
            (Side.BOTTOM, "underside only"),
        ):
            circuit = Circuit(Nets, outline=order_board().outline)
            place(circuit, "J2", USB_C_AT_THE_EDGE, Placement(0, 0, 0, side))
            with self.subTest(side):
                note = order_note(circuit, FabricationPackage("sample", ()))
                self.assertIn(f"Assembly: {text}\n", note)
                self.assertNotIn("reaches", note)
                self.assertIn("Through-hole parts on the underside: none", note)


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class NativeFabricationTest(unittest.TestCase):
    def test_native_exports_are_complete_and_packed_unchanged(self) -> None:
        circuit = _six_layer_board()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            board = root / "sample.kicad_pcb"
            circuit.write_board(board)

            def run(directory: Path, *arguments: str) -> None:
                subprocess.run(
                    arguments,
                    cwd=directory,
                    check=True,
                    capture_output=True,
                    timeout=60,
                )

            archive = write_fabrication(circuit, board, root, PACKAGE, run)
            with ZipFile(archive) as output:
                self.assertIsNone(output.testzip())
                self.assertEqual(
                    sorted(output.namelist()), sorted(fabrication_files("sample", 6))
                )
                for name in output.namelist():
                    with self.subTest(name):
                        self.assertEqual(
                            output.read(name),
                            (root / "fabrication" / name).read_bytes(),
                        )
                self.assertEqual(
                    output.read(ORDER_NOTE).decode(), order_note(circuit, PACKAGE)
                )
                # The one slot of the board: the leg of J2, from end to end.
                self.assertIn(
                    "X13.75Y-58.95G85X13.75Y-58.65",
                    output.read("sample-PTH.drl").decode().splitlines(),
                )


if __name__ == "__main__":
    unittest.main()
