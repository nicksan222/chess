"""One LED of the chain: seen from the light side, data enters at the lower right."""

import unittest

from pcb.components.fan_out import fan_out
from pcb.components.leds.clocked_rgb_led import SK9822_DEFINITION, ClockedRgbLed
from pcb.components.native_part import NativePad, native_pads, reference_obstacles
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from shared.electronics.sk9822 import Sk9822Pin


class Nets(Net):
    SUPPLY = "LED_5V"
    GROUND = "GND"
    DATA_IN = "DATA_IN"
    CLOCK_IN = "CLOCK_IN"
    DATA_OUT = "DATA_OUT"
    CLOCK_OUT = "CLOCK_OUT"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(40, 40))
    circuit.place(
        ClockedRgbLed,
        reference="U69",
        placement=Placement(0, 0),
        purpose="component contract check",
        data_in=Nets.DATA_IN,
        clock_in=Nets.CLOCK_IN,
        ground=Nets.GROUND,
        five_volts=Nets.SUPPLY,
        clock_out=Nets.CLOCK_OUT,
        data_out=Nets.DATA_OUT,
    )
    return circuit


class ClockedRgbLedTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """Opsco SK9822-001 sheet, p5 "PCB recommended pad size" and p4 for the pin order.

        Six pads of 1.80 x 1.20: 3.40 free between the columns, 0.40 between the rows.
        """

        def drawn(x_mm: float, y_mm: float, net: str) -> NativePad:
            return NativePad(x_mm, y_mm, 1.8, 1.2, PadShape.RECTANGLE, net)

        pads = native_pads(board())
        self.assertEqual(
            pads,
            {
                "1": drawn(2.6, -1.6, "DATA_IN"),
                "2": drawn(2.6, 0, "CLOCK_IN"),
                "3": drawn(2.6, 1.6, "GND"),
                "4": drawn(-2.6, 1.6, "LED_5V"),
                "5": drawn(-2.6, 0, "CLOCK_OUT"),
                "6": drawn(-2.6, -1.6, "DATA_OUT"),
            },
        )
        self.assertAlmostEqual(pads["2"].x_mm - pads["5"].x_mm - 1.8, 3.4)
        self.assertAlmostEqual(pads["2"].y_mm - pads["1"].y_mm - 1.2, 0.4)

    def test_the_pin_roles_follow_the_chain(self) -> None:
        """Both inputs are on one side and both outputs on the other (sheet p4)."""
        self.assertEqual(SK9822_DEFINITION.product.part_number, "SK9822")
        self.assertEqual(
            SK9822_DEFINITION.pin_roles,
            {
                Sk9822Pin.DATA_IN: PinRole.INPUT,
                Sk9822Pin.CLOCK_IN: PinRole.INPUT,
                Sk9822Pin.GROUND: PinRole.POWER_INPUT,
                Sk9822Pin.FIVE_VOLTS: PinRole.POWER_INPUT,
                Sk9822Pin.CLOCK_OUT: PinRole.OUTPUT,
                Sk9822Pin.DATA_OUT: PinRole.OUTPUT,
            },
        )

    def test_the_marks_show_pin_one_and_the_name(self) -> None:
        marks = SK9822_DEFINITION.markings
        assert marks.pin_one is not None
        # Below pad 1 at the lower right, and below the 5.0 mm wide body.
        self.assertGreater(marks.pin_one.x_mm, 1.7)
        self.assertLess(marks.pin_one.y_mm + 0.25, -2.5)
        self.assertEqual(reference_obstacles(board()), [])

    def test_every_pin_can_leave_the_package(self) -> None:
        circuit = board()
        self.assertEqual(fan_out(circuit, power=(Nets.SUPPLY, Nets.GROUND)), {})
        self.assertEqual({via.net for via in circuit.vias()}, set(Nets))
