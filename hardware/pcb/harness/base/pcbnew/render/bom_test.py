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
    DISPLAY_CONNECTOR,
    DISPLAY_RIBBON,
    PI_SOCKET,
    POWER_SUPPLY,
    RASPBERRY_PI,
    RES_1K,
    RES_10K,
    ROCKER_HEADER,
    SK9822,
    TOUCHSCREEN,
    USB_C_RECEPTACLE,
    ComponentSpec,
)
from shared.components.display_ribbon import (
    DISPLAY_RIBBON_HOUSING_DEEPEST_MM,
    DISPLAY_RIBBON_HOUSING_MM,
)
from shared.kit import ALTERNATIVES, OFF_BOARD_QUANTITIES
from shared.sourcing import Lifecycle

from .bom import (
    BOM_COLUMNS,
    NEEDS_NO_QUESTION,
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

    def test_what_is_untried_or_different_stands_before_the_colon(self) -> None:
        """The words behind a colon are cut off, and then a hope would look like an answer."""
        for spec, words in (
            (
                RASPBERRY_PI,
                "Raspberry Pi 5 (untried on this board, only with a stick-on",
            ),
            (RASPBERRY_PI, "not with the official Active Cooler"),
            (
                POWER_SUPPLY,
                "SC1158 (lets more current through before it stops an overload)",
            ),
            (POWER_SUPPLY, "Europe SC0444"),
            (SK9822, "HD107S 5050, only after a sample"),
            (DISPLAY_CONNECTOR, "free ends 5.8 to 6.3 mm long"),
        ):
            with self.subTest(part=spec.key, words=words):
                self.assertIn(words, " ".join(buying_notes(spec)))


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
        """The module without a touch panel, and wires that can be swapped one by one."""
        for part, trap in (
            (TOUCHSCREEN, "MSP3525"),
            (TOUCHSCREEN, "DLS30035B2"),
            (DISPLAY_RIBBON, "14 single wires"),
        ):
            notes = self.rows[part.key]["Your Instructions / Notes"]
            allowed, _, refused = notes.partition("Never ")
            with self.subTest(part=part.key, trap=trap):
                self.assertNotIn(trap, allowed)
                self.assertIn(trap, refused)

    def test_no_substitute_needs_a_question_and_none_at_once(self) -> None:
        for key, beginnings in NEEDS_NO_QUESTION.items():
            notes = self.rows[key]["Your Instructions / Notes"]
            accepted, _, asked = notes.partition("Substitutes, ask us first: ")
            _, _, accepted = accepted.partition("Needs no question: ")
            asked = asked.partition(". ")[0]
            for beginning in beginnings:
                texts = [
                    text.partition(":")[0]
                    for text in COMPONENTS[key].sourcing.substitutes
                    if text.startswith(beginning)
                ]
                with self.subTest(part=key, substitute=beginning):
                    # A name that the file no longer has would leave the substitute unmarked.
                    self.assertEqual(len(texts), 1)
                    self.assertIn(texts[0], accepted)
                    self.assertNotIn(texts[0], asked)

    def test_the_computer_is_the_one_of_the_request(self) -> None:
        """Other models fit the board too, so the row says which one is wanted."""
        notes = self.rows[RASPBERRY_PI.key]["Your Instructions / Notes"]
        self.assertIn("Needs no question: Raspberry Pi 4 Model B, any other", notes)
        self.assertTrue(
            notes.endswith(
                "We want the 4 Model B: please ask about another model only if nobody can "
                "deliver it."
            )
        )

    def test_the_ribbon_can_be_ordered_from_its_row(self) -> None:
        row = self.rows[DISPLAY_RIBBON.key]
        self.assertIn(
            f"about {DISPLAY_RIBBON_HOUSING_MM[2]:.0f} mm deep, "
            f"at most {DISPLAY_RIBBON_HOUSING_DEEPEST_MM:g} mm",
            row["Description / Value"],
        )
        notes = row["Your Instructions / Notes"]
        self.assertIn("Needs no question: Adafruit 4943.", notes)
        self.assertIn("for example from The Pi Hut (105619)", notes)
        # No page gives the depth of its housings, so nobody knows yet that it fits.
        self.assertIn("measure the first one", notes)
        self.assertIn("200 mm, only after its housings were measured.", notes)
        self.assertIn("have the ribbon made to this description", notes)

    def test_the_screen_stands_in_its_row_once(self) -> None:
        """Elecrow has two names for it: one in the shop and one in the specification."""
        notes = self.rows[TOUCHSCREEN.key]["Your Instructions / Notes"]
        _, _, substitutes = notes.partition("Substitutes, ask us first:")
        self.assertNotIn("DLS30035B1", substitutes.partition("Never")[0])
        self.assertIn("DLS30035B is called DLS30035B1", notes)

    def test_the_screen_and_its_ribbon_have_a_spare(self) -> None:
        """A wrong plug destroys the first, and only a sample of the second was measured."""
        for part in (TOUCHSCREEN, DISPLAY_RIBBON):
            notes = self.rows[part.key]["Your Instructions / Notes"]
            with self.subTest(part=part.key):
                self.assertIn("Buy one spare for the whole order.", notes)

    def test_notes_belong_to_parts_of_the_kit(self) -> None:
        self.assertLessEqual(set(NOTES), set(OFF_BOARD_QUANTITIES))
        for key, note in NOTES.items():
            self.assertIn(note, self.rows[key]["Your Instructions / Notes"])

    def test_no_part_of_the_circuit_board_is_listed(self) -> None:
        self.assertFalse({spec.key for spec in BOARD_COMPONENTS} & set(self.rows))


if __name__ == "__main__":
    unittest.main()
