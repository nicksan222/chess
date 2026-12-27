"""The LED buffer: fourteen pins in the order of the drawing, each able to leave."""

import unittest

from pcb.components.fan_out import fan_out
from pcb.components.level_shifters.logic_level_shifter_4_channel import (
    AHCT125_DEFINITION,
    LogicLevelShifter4Channel,
)
from pcb.components.native_part import NativePad, native_pads, reference_obstacles
from pcb.harness import (
    BoardOutline,
    Circuit,
    Net,
    NoConnect,
    PadShape,
    PinRole,
    Placement,
)


class Nets(Net):
    SUPPLY = "LED_5V"
    GROUND = "GND"
    DATA_IN = "DATA_IN"
    DATA_OUT = "DATA_OUT"
    CLOCK_IN = "CLOCK_IN"
    CLOCK_OUT = "CLOCK_OUT"


def board() -> Circuit[Nets]:
    """The buffer as the board uses it: two channels on, two tied off."""
    circuit = Circuit(Nets, outline=BoardOutline(40, 40))
    circuit.place(
        LogicLevelShifter4Channel,
        reference="U5",
        placement=Placement(0, 0),
        purpose="component contract check",
        buffer_1_output_enable=Nets.GROUND,
        buffer_1_input=Nets.DATA_IN,
        buffer_1_output=Nets.DATA_OUT,
        buffer_2_output_enable=Nets.GROUND,
        buffer_2_input=Nets.CLOCK_IN,
        buffer_2_output=Nets.CLOCK_OUT,
        ground=Nets.GROUND,
        buffer_3_output=NoConnect("channel 3 is off"),
        buffer_3_input=Nets.GROUND,
        buffer_3_output_enable=Nets.SUPPLY,
        buffer_4_output=NoConnect("channel 4 is off"),
        buffer_4_input=Nets.GROUND,
        buffer_4_output_enable=Nets.SUPPLY,
        supply=Nets.SUPPLY,
    )
    return circuit


class LogicLevelShifter4ChannelTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """TI SCLS264 p21, D0014A land pattern example, 4220718/A.

        Fourteen pads of 1.55 x 0.60 in two rows 5.40 apart, 1.27 from pin to pin.
        """
        pads = native_pads(board())
        self.assertEqual(set(pads), {str(number) for number in range(1, 15)})
        for number in range(1, 8):
            y_mm = round(3.81 - 1.27 * (number - 1), 4)
            for pad, x_mm in ((pads[str(number)], -2.7), (pads[str(15 - number)], 2.7)):
                with self.subTest(pad=pad):
                    self.assertEqual(
                        pad,
                        NativePad(x_mm, y_mm, 1.55, 0.6, PadShape.RECTANGLE, pad.net),
                    )

    def test_each_pin_has_its_function(self) -> None:
        """TI SCLS264, "Pin Functions", and the tri-state outputs of the logic table."""
        in_order = (
            *("GND", "DATA_IN", "DATA_OUT", "GND", "CLOCK_IN", "CLOCK_OUT", "GND"),
            *("", "GND", "LED_5V", "", "GND", "LED_5V", "LED_5V"),
        )
        nets = {number: pad.net for number, pad in native_pads(board()).items()}
        self.assertEqual(
            nets, {str(number): net for number, net in enumerate(in_order, start=1)}
        )
        self.assertEqual(AHCT125_DEFINITION.product.part_number, "SN74AHCT125DR")
        roles = AHCT125_DEFINITION.pin_roles
        for role, numbers in (
            (PinRole.POWER_INPUT, {"7", "14"}),
            (PinRole.TRI_STATE, {"3", "6", "8", "11"}),
            (PinRole.INPUT, {"1", "2", "4", "5", "9", "10", "12", "13"}),
        ):
            with self.subTest(role=role):
                self.assertEqual(
                    {str(pin) for pin, found in roles.items() if found == role}, numbers
                )

    def test_the_marks_show_pin_one_and_the_name(self) -> None:
        marks = AHCT125_DEFINITION.markings
        assert marks.pin_one is not None
        # Above pad 1 at the upper left and beside the 4.0 mm wide body.
        self.assertGreater(marks.pin_one.y_mm - 0.25, 3.81 + 0.3)
        self.assertLess(marks.pin_one.x_mm + 0.25, -2.0)
        self.assertEqual(reference_obstacles(board()), [])

    def test_every_pin_can_leave_the_package(self) -> None:
        circuit = board()
        self.assertEqual(fan_out(circuit, power=(Nets.SUPPLY, Nets.GROUND)), {})
        # Two outputs stay open.
        self.assertEqual(len(circuit.vias()), 12)
