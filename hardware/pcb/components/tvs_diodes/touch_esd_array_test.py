"""The touch protection must connect each line where the maker's drawing has it."""

import unittest

from pcb.components.fan_out import fan_out
from pcb.components.native_part import NativePad, native_pads, reference_obstacles
from pcb.components.tvs_diodes.touch_esd_array import (
    TOUCH_ESD_ARRAY_DEFINITION,
    TouchEsdArray,
)
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from shared.electronics.touch_esd_array import TouchEsdArrayPin


class Nets(Net):
    SUPPLY = "3V3"
    GROUND = "GND"
    RESET = "RESET"
    CLOCK = "SCL"
    DATA = "SDA"
    TOUCHED = "INT"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        TouchEsdArray,
        reference="U77",
        placement=Placement(0, 0),
        purpose="component contract check",
        line_1=Nets.RESET,
        line_2=Nets.CLOCK,
        line_3=Nets.DATA,
        line_4=Nets.TOUCHED,
        ground=Nets.GROUND,
        supply=Nets.SUPPLY,
    )
    return circuit


class TouchEsdArrayTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """R+O SRV05-4 Rev 2.2, p3 "Suggested Pad Layout", with pin 1 at the upper left.

        J 0.60 and K 0.90 at least; X 0.95, Y 2.30, M 1.40, N 0.35 and L 2.50 at most.
        """
        pads = native_pads(board())

        def drawn(x_mm: float, y_mm: float, net: str) -> NativePad:
            return NativePad(x_mm, y_mm, 0.9, 0.6, PadShape.RECTANGLE, net)

        self.assertEqual(
            pads,
            {
                "1": drawn(-1.15, 0.95, "RESET"),
                "2": drawn(-1.15, 0, "GND"),
                "3": drawn(-1.15, -0.95, "SCL"),
                "4": drawn(1.15, -0.95, "SDA"),
                "5": drawn(1.15, 0, "3V3"),
                "6": drawn(1.15, 0.95, "INT"),
            },
        )
        self.assertAlmostEqual(pads["6"].x_mm - pads["1"].x_mm, 2.3)
        self.assertAlmostEqual(pads["6"].x_mm - pads["1"].x_mm - 0.9, 1.4)
        self.assertAlmostEqual(pads["1"].y_mm - pads["2"].y_mm - 0.6, 0.35)
        self.assertAlmostEqual(pads["1"].y_mm - pads["3"].y_mm + 0.6, 2.5)

    def test_every_lead_of_the_approved_part_rests_on_its_pad(self) -> None:
        """ProTek 05150.R16, p6: leads at most 0.40 wide (D), 2.60 to 3.00 over their
        tips (K), with a foot of at most 0.60 (M), on the same pitch as the pads.
        """
        pad = native_pads(board())["6"]
        inner, outer = pad.x_mm - pad.width_mm / 2, pad.x_mm + pad.width_mm / 2
        self.assertLessEqual(round(inner, 4), round(2.6 / 2 - 0.6, 4))
        self.assertGreaterEqual(round(outer, 4), 3.0 / 2)
        self.assertGreaterEqual(pad.height_mm, 0.4)

    def test_product_and_roles(self) -> None:
        definition = TOUCH_ESD_ARRAY_DEFINITION
        self.assertEqual(definition.product.part_number, "SRV05-4-P-T7")
        # Diodes only: nothing in it drives a net or needs a driven supply.
        self.assertEqual(
            definition.pin_roles, dict.fromkeys(TouchEsdArrayPin, PinRole.PASSIVE)
        )

    def test_the_dot_marks_pin_one_and_the_reference_is_readable(self) -> None:
        marks = TOUCH_ESD_ARRAY_DEFINITION.markings
        assert marks.pin_one is not None
        self.assertLess(marks.pin_one.x_mm, 0)
        self.assertGreater(marks.pin_one.y_mm, 0.95)
        self.assertEqual(reference_obstacles(board()), [])

    def test_every_pin_can_leave_the_package(self) -> None:
        circuit = board()
        self.assertEqual(fan_out(circuit, power=(Nets.SUPPLY, Nets.GROUND)), {})
        self.assertEqual({via.net for via in circuit.vias()}, set(Nets))
