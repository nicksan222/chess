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
    CAP_10N,
    CAP_470U,
    COMPONENTS,
    DISPLAY_CABLE,
    PI_SOCKET,
    RES_1K,
    RES_10K,
    ROCKER_HEADER,
    TOUCHSCREEN,
    USB_C_RECEPTACLE,
    ComponentSpec,
)
from shared.kit import ALTERNATIVES, OFF_BOARD_QUANTITIES
from shared.sourcing import Lifecycle

from .bom import (
    BOM_COLUMNS,
    NOTES,
    bought_parts,
    buying_notes,
    loose_part_rows,
    shop_codes,
    write_bom,
)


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


class ShopCodesTest(unittest.TestCase):
    def test_every_board_part_names_a_shop_with_its_code(self) -> None:
        self.assertEqual(
            shop_codes(RES_10K), ("LCSC C98220", "DigiKey 311-10.0KHRCT-ND")
        )
        for spec in BOARD_COMPONENTS:
            with self.subTest(part=spec.key):
                self.assertTrue(shop_codes(spec))


class BuyingNotesTest(unittest.TestCase):
    def test_warning_about_a_shop_reaches_the_buyer(self) -> None:
        """A reason behind a colon stays in the contract, but this one costs a wrong part."""
        self.assertEqual(
            list(buying_notes(CAP_10N))[-1],
            "Never 0603B103K500NT from DigiKey, which is another maker's part.",
        )


class LoosePartsTest(unittest.TestCase):
    def setUp(self) -> None:
        rows = [
            dict(zip(BOM_COLUMNS, map(str, row), strict=True))
            for row in loose_part_rows()
        ]
        self.rows = {row["*Designator"]: row for row in rows}
        self.assertEqual(len(self.rows), len(rows), "a part is listed twice")

    def test_list_is_the_kit(self) -> None:
        """An alternative stays off it, or both of the two would be bought."""
        self.assertEqual(set(self.rows), set(OFF_BOARD_QUANTITIES))
        self.assertFalse(set(ALTERNATIVES) & set(self.rows))

    def test_every_row_says_what_how_many_and_where(self) -> None:
        for key, quantity in OFF_BOARD_QUANTITIES.items():
            spec, row = COMPONENTS[key], self.rows[key]
            notes = row["Your Instructions / Notes"]
            with self.subTest(part=key):
                self.assertEqual(row["*Mfg Part #"], spec.mpn)
                self.assertEqual(row["*Qty"], str(quantity))
                self.assertEqual(row["Type"], "Loose")
                self.assertEqual(
                    f"Sold as: {spec.purchase_unit}." in notes,
                    spec.purchase_unit != "each",
                )
                for source in spec.sourcing.sources:
                    self.assertIn(f"{source.distributor} {source.order_code}", notes)

    def test_standard_hardware_may_come_from_any_shop(self) -> None:
        for key, row in self.rows.items():
            sourcing = COMPONENTS[key].sourcing
            if sourcing.lifecycle is Lifecycle.STANDARD and not sourcing.sources:
                with self.subTest(part=key):
                    self.assertIn("Any shop.", row["Your Instructions / Notes"])

    def test_what_must_not_be_bought_is_no_substitute(self) -> None:
        """The screen that needs other drivers, and the cable that only fits that one."""
        for part, trap in ((TOUCHSCREEN, "DFR0669"), (DISPLAY_CABLE, "C5371216")):
            notes = self.rows[part.key]["Your Instructions / Notes"]
            allowed, _, refused = notes.partition("Never ")
            with self.subTest(part=part.key):
                self.assertNotIn(trap, allowed)
                self.assertIn(trap, refused)

    def test_notes_belong_to_parts_of_the_kit(self) -> None:
        self.assertLessEqual(set(NOTES), set(OFF_BOARD_QUANTITIES))
        for key, note in NOTES.items():
            self.assertIn(note, self.rows[key]["Your Instructions / Notes"])

    def test_no_part_of_the_circuit_board_is_listed(self) -> None:
        self.assertFalse({spec.key for spec in BOARD_COMPONENTS} & set(self.rows))


if __name__ == "__main__":
    unittest.main()
