"""The purchase lists name every part someone buys, and no copper that nobody does."""

import csv
import tempfile
import unittest
from dataclasses import replace
from enum import StrEnum
from pathlib import Path

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Net,
    Pad,
    PadKind,
    PadShape,
    Placement,
    Point,
    Product,
    Side,
)
from shared.components import (
    BOARD_COMPONENTS,
    CAP_470U,
    COMPONENTS,
    PI_SOCKET,
    POWER_SUPPLY,
    RES_1K,
    ROCKER_HEADER,
    USB_C_RECEPTACLE,
    ComponentSpec,
)
from shared.kit import ALTERNATIVES, OFF_BOARD_QUANTITIES
from shared.sourcing import Lifecycle

from .bom import NOTES, bought_parts, lcsc_code, shopping_list, write_bom


class Pin(StrEnum):
    A = "1"
    B = "2"


class Nets(Net):
    POWER = "+5V"
    GROUND = "GND"


def _hole(pin: Pin, x_mm: float, y_mm: float = 0) -> Pad[Pin]:
    return Pad(
        pin, Point(x_mm, y_mm), 1.6, 1.6, PadKind.THROUGH_HOLE, PadShape.CIRCLE, 0.9
    )


LANDS = (Pad(Pin.A, Point(-1, 0.5), 1, 1), Pad(Pin.B, Point(1, 0), 1, 1))
LEADS = (_hole(Pin.A, -1.25, 0.5), _hole(Pin.B, 1.25))
SLOTTED_LEG = Pad(
    Pin.B,
    Point(1.25, 0),
    1.6,
    1.9,
    PadKind.THROUGH_HOLE,
    PadShape.OVAL,
    slot_mm=(0.9, 1.2),
)
HYBRID = (LANDS[0], SLOTTED_LEG)


def definition(
    product: str | ComponentSpec,
    pads: tuple[Pad[Pin], ...] = LANDS,
    *,
    body_mm: tuple[float, float, float] = (4, 3, 1),
    edge_overhang_mm: float = 0.0,
    board_top_view: bool = False,
) -> ComponentDefinition[Pin]:
    """An approved part, or a named one that no list knows, with small pads."""
    identity = (
        (product.key, product.manufacturer, product.mpn, product.package)
        if isinstance(product, ComponentSpec)
        else (product, "Maker", product, "Package")
    )
    return ComponentDefinition(
        Product(*identity, body_mm, "drawing"),
        Pin,
        Courtyard(5, 4),
        land_pattern=LandPattern(Pin, pads, board_top_view=board_top_view),
        edge_overhang_mm=edge_overhang_mm,
    )


BARE_COPPER = definition("TEST_PAD", tuple(replace(pad, paste=False) for pad in LANDS))
USB_C_AT_THE_EDGE = definition(USB_C_RECEPTACLE, HYBRID, edge_overhang_mm=0.8)


def place(
    circuit: Circuit[Nets],
    reference: str,
    part: ComponentDefinition[Pin],
    placement: Placement,
) -> None:
    """Add one part between the two nets."""
    circuit.place(
        BoardComponent,
        reference=reference,
        definition=part,
        placement=placement,
        purpose="fixture",
        pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
    )


def order_board() -> Circuit[Nets]:
    """A 40 x 60 mm board with every kind of part the order files tell apart."""
    circuit = Circuit(Nets, outline=BoardOutline(40, 60))
    for reference, part, placement in (
        ("R1", definition(RES_1K), Placement(-10, 20, 90)),
        ("R2", definition(RES_1K), Placement(10, 20, 270)),
        ("R3", definition(RES_1K), Placement(0, 10, 30, Side.BOTTOM)),
        ("C1", definition(CAP_470U, LEADS), Placement(-10, 0, 90, Side.BOTTOM)),
        ("J1", definition(ROCKER_HEADER, LEADS), Placement(10, 0, 0, Side.BOTTOM)),
        ("J2", USB_C_AT_THE_EDGE, Placement(-5, -28.8, 0, Side.BOTTOM)),
        (
            "J3",
            definition(PI_SOCKET, LEADS, board_top_view=True),
            Placement(10, -15, 90, Side.BOTTOM),
        ),
        ("TP1", BARE_COPPER, Placement(0, -10)),
    ):
        place(circuit, reference, part, placement)
    return circuit


class BoughtPartsTest(unittest.TestCase):
    def test_bare_copper_is_not_bought(self) -> None:
        references = [part.reference for part in bought_parts(order_board())]
        self.assertEqual(references, ["C1", "J1", "J2", "J3", "R1", "R2", "R3"])

    def test_part_that_is_neither_approved_nor_bare_copper_is_an_error(self) -> None:
        """A forgotten approval must not quietly drop a part from the order."""
        circuit = order_board()
        place(circuit, "U9", definition("NEW_CHIP"), Placement(0, 0))
        with self.assertRaisesRegex(ValueError, "U9.*NEW_CHIP.*approved"):
            bought_parts(circuit)

    def test_one_pasted_land_makes_a_part_of_copper(self) -> None:
        circuit = order_board()
        lands = (replace(LANDS[0], paste=False), LANDS[1])
        place(circuit, "U9", definition("NEW_CHIP", lands), Placement(0, 0))
        with self.assertRaisesRegex(ValueError, "U9"):
            bought_parts(circuit)

    def test_bom_has_one_row_per_bought_part(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bom.csv"
            write_bom(order_board(), path)
            with path.open(newline="") as file:
                rows = {row["Reference"]: row for row in csv.DictReader(file)}
        self.assertEqual(set(rows), {"R1", "R2", "R3", "C1", "J1", "J2", "J3"})
        self.assertEqual(rows["R1"]["Product"], RES_1K.key)
        self.assertEqual(rows["R1"]["Part number"], RES_1K.mpn)


class LcscCodeTest(unittest.TestCase):
    def test_every_board_part_has_the_code_its_contract_names(self) -> None:
        self.assertEqual(lcsc_code(RES_1K), "C22548")
        for spec in BOARD_COMPONENTS:
            with self.subTest(part=spec.key):
                self.assertRegex(lcsc_code(spec), r"^C\d+$")

    def test_part_without_a_code_is_an_error(self) -> None:
        with self.assertRaisesRegex(ValueError, "POWER_SUPPLY.*LCSC"):
            lcsc_code(POWER_SUPPLY)


class ShoppingListTest(unittest.TestCase):
    def setUp(self) -> None:
        rows = [
            [cell.strip() for cell in line.strip("|").split("|")]
            for line in shopping_list().splitlines()
            if line.startswith("| `")
        ]
        self.rows = {row[0].strip("`"): row for row in rows}
        self.assertEqual(len(self.rows), len(rows), "a part is listed twice")

    def test_list_is_the_kit_and_its_alternatives(self) -> None:
        self.assertEqual(set(self.rows), set(OFF_BOARD_QUANTITIES) | set(ALTERNATIVES))

    def test_what_is_not_bought_from_this_list_is_named_with_its_guide(self) -> None:
        introduction = shopping_list().partition("| Name |")[0]
        for missing in (
            "three printed parts",
            "glue",
            "tools",
            "docs/fabrication.md",
            "docs/assembly.md",
        ):
            with self.subTest(missing):
                self.assertIn(missing, introduction)

    def test_every_row_says_how_many_where_and_what_instead(self) -> None:
        for key, quantity in OFF_BOARD_QUANTITIES.items():
            spec = COMPONENTS[key]
            _, product, per_board, sold_as, shops, substitutes, _ = self.rows[key]
            with self.subTest(part=key):
                self.assertIn(spec.mpn, product)
                self.assertEqual(per_board, str(quantity))
                self.assertEqual(sold_as, spec.purchase_unit)
                for source in spec.sourcing.sources:
                    self.assertIn(f"{source.distributor} {source.order_code}", shops)
                for substitute in spec.sourcing.substitutes:
                    self.assertIn(substitute, substitutes)

    def test_standard_hardware_may_come_from_any_shop(self) -> None:
        for key, row in self.rows.items():
            sourcing = COMPONENTS[key].sourcing
            if sourcing.lifecycle is Lifecycle.STANDARD and not sourcing.sources:
                with self.subTest(part=key):
                    self.assertEqual(row[4], "any shop")

    def test_alternative_says_what_it_replaces(self) -> None:
        """Both supplies on one list would otherwise be bought together."""
        for key, replaced in ALTERNATIVES.items():
            with self.subTest(part=key):
                self.assertEqual(self.rows[key][2], self.rows[replaced][2])
                self.assertIn(f"Buy instead of `{replaced}`", self.rows[key][-1])

    def test_notes_belong_to_parts_of_the_kit(self) -> None:
        self.assertLessEqual(set(NOTES), set(OFF_BOARD_QUANTITIES))
        for key, note in NOTES.items():
            self.assertIn(note, self.rows[key][-1])

    def test_no_part_of_the_circuit_board_is_listed(self) -> None:
        self.assertFalse({spec.key for spec in BOARD_COMPONENTS} & set(self.rows))


if __name__ == "__main__":
    unittest.main()
