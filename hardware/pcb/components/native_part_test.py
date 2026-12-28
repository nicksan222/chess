"""The reading aids themselves must see where a pad is and what hides a reference."""

import unittest
from dataclasses import replace
from enum import StrEnum

from pcb.components.native_part import (
    NativePad,
    native_pads,
    reference_obstacles,
)
from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Net,
    PackageMarkings,
    Pad,
    PadKind,
    PadShape,
    Placement,
    Point,
    Product,
    Side,
)


class Nets(Net):
    A = "A"
    B = "B"


class Pin(StrEnum):
    A = "1"
    B = "2"


DEFINITION = ComponentDefinition(
    product=Product(
        "PART", "Maker", "PART-1", "case", (2, 3, 1), "https://example.com"
    ),
    pin_type=Pin,
    courtyard=Courtyard(8, 6),
    land_pattern=LandPattern(
        Pin,
        (
            Pad(Pin.A, Point(-1.5, 0.5), 1.2, 0.8),
            Pad(
                Pin.B,
                Point(1.5, 0),
                1.6,
                1.6,
                kind=PadKind.THROUGH_HOLE,
                shape=PadShape.CIRCLE,
                drill_mm=0.9,
            ),
        ),
    ),
    markings=PackageMarkings(reference_at=Point(0, 2.3)),
)


def board(
    definition: ComponentDefinition[Pin] = DEFINITION,
    side: Side = Side.TOP,
    rotation_degrees: float = 0,
) -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(40, 30))
    circuit.place(
        BoardComponent[Pin],
        reference="U99",
        definition=definition,
        placement=Placement(5, 5, rotation_degrees, side),
        purpose="reading aid check",
        pins={Pin.A: Nets.A, Pin.B: Nets.B},
    )
    return circuit


class NativePadsTest(unittest.TestCase):
    def test_pads_read_as_in_the_drawing(self) -> None:
        self.assertEqual(
            native_pads(board()),
            {
                "1": NativePad(-1.5, 0.5, 1.2, 0.8, PadShape.RECTANGLE, "A"),
                "2": NativePad(1.5, 0, 1.6, 1.6, PadShape.CIRCLE, "B", drill_mm=0.9),
            },
        )

    def test_a_part_below_the_board_is_seen_mirrored(self) -> None:
        pads = native_pads(board(side=Side.BOTTOM))
        self.assertEqual((pads["1"].x_mm, pads["1"].y_mm), (1.5, 0.5))


class ReferenceObstaclesTest(unittest.TestCase):
    def test_a_reference_beside_the_body_is_free(self) -> None:
        self.assertEqual(reference_obstacles(board()), [])

    def test_a_reference_under_the_body_is_reported(self) -> None:
        """The body ends at 1.5; text 1.0 mm high reaches 0.5 below its middle."""
        for y_mm, expected in ((1.9, ["body"]), (2.2, [])):
            with self.subTest(y_mm=y_mm):
                marks = PackageMarkings(reference_at=Point(0, y_mm))
                self.assertEqual(
                    reference_obstacles(board(replace(DEFINITION, markings=marks))),
                    expected,
                )

    def test_a_reference_across_another_mark_is_reported(self) -> None:
        for marks in (
            PackageMarkings(reference_at=Point(0, 2.3), pin_one=Point(0.5, 2.3)),
            PackageMarkings(reference_at=Point(0, 2.3), polarity=Point(1, 2.6)),
        ):
            with self.subTest(marks=marks):
                found = reference_obstacles(board(replace(DEFINITION, markings=marks)))
                self.assertEqual(set(found), {"mark"})

    def test_a_reference_that_is_not_printed_is_reported(self) -> None:
        self.assertEqual(
            reference_obstacles(board(replace(DEFINITION, markings=PackageMarkings()))),
            ["not printed"],
        )
