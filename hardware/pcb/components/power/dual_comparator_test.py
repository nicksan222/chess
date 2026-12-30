"""The comparators of the input switch: their land and which input belongs to which output."""

import unittest

from pcb.components.fan_out import fan_out
from pcb.components.native_part import NativePad, native_pads, reference_obstacles
from pcb.components.power.dual_comparator import (
    DUAL_COMPARATOR_DEFINITION,
    DualComparator,
)
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from shared.electronics.dual_comparator import DualComparatorPin


class Nets(Net):
    OUT_1 = "OUT1"
    MINUS_1 = "IN1-"
    PLUS_1 = "IN1+"
    GROUND = "GND"
    PLUS_2 = "IN2+"
    MINUS_2 = "IN2-"
    OUT_2 = "OUT2"
    SUPPLY = "VCC"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        DualComparator,
        reference="U80",
        placement=Placement(0, 0),
        purpose="component contract check",
        output_1=Nets.OUT_1,
        minus_1=Nets.MINUS_1,
        plus_1=Nets.PLUS_1,
        ground=Nets.GROUND,
        plus_2=Nets.PLUS_2,
        minus_2=Nets.MINUS_2,
        output_2=Nets.OUT_2,
        supply=Nets.SUPPLY,
    )
    return circuit


class DualComparatorTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """TI SLCS005AH, D0008A land pattern example, 4214825/C, and table 4-1 of the pins.

        Eight pads of 1.55 x 0.60, rows 5.40 apart, pitch 1.27.
        """

        def drawn(x_mm: float, y_mm: float, net: str) -> NativePad:
            return NativePad(x_mm, y_mm, 1.55, 0.6, PadShape.RECTANGLE, net)

        self.assertEqual(
            native_pads(board()),
            {
                "1": drawn(-2.7, 1.905, "OUT1"),
                "2": drawn(-2.7, 0.635, "IN1-"),
                "3": drawn(-2.7, -0.635, "IN1+"),
                "4": drawn(-2.7, -1.905, "GND"),
                "5": drawn(2.7, -1.905, "IN2+"),
                "6": drawn(2.7, -0.635, "IN2-"),
                "7": drawn(2.7, 0.635, "OUT2"),
                "8": drawn(2.7, 1.905, "VCC"),
            },
        )

    def test_the_outputs_can_only_pull_down(self) -> None:
        roles = DUAL_COMPARATOR_DEFINITION.pin_roles
        self.assertEqual(
            {pin for pin, role in roles.items() if role is PinRole.OPEN_DRAIN},
            {DualComparatorPin.OUTPUT_1, DualComparatorPin.OUTPUT_2},
        )
        self.assertEqual(
            {pin for pin, role in roles.items() if role is PinRole.POWER_INPUT},
            {DualComparatorPin.SUPPLY, DualComparatorPin.GROUND},
        )

    def test_the_marks_show_pin_one_and_the_name(self) -> None:
        marks = DUAL_COMPARATOR_DEFINITION.markings
        assert marks.pin_one is not None
        self.assertGreater(marks.pin_one.y_mm - 0.25, 1.905 + 0.3)
        self.assertLess(marks.pin_one.x_mm, 0)
        self.assertEqual(reference_obstacles(board()), [])

    def test_every_pin_can_leave_the_package(self) -> None:
        circuit = board()
        self.assertEqual(fan_out(circuit, power=(Nets.SUPPLY, Nets.GROUND)), {})
        self.assertEqual({via.net for via in circuit.vias()}, set(Nets))
