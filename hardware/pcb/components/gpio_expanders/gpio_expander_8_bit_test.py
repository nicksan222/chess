"""The expander's pads are so close that its land and its fan-out need their own gap."""

import unittest

from pcb.components.fan_out import fan_out
from pcb.components.gpio_expanders.gpio_expander_8_bit import (
    TCA9554_DEFINITION,
    GpioExpander8Bit,
    escape_area,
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
    Side,
)


class Nets(Net):
    SUPPLY = "3V3"
    GROUND = "GND"
    CLOCK = "SCL"
    DATA = "SDA"
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"
    P5 = "P5"
    P6 = "P6"
    P7 = "P7"


RAILS = (Nets.SUPPLY, Nets.GROUND)
MIDDLE = Placement(0, 0)


def board(placement: Placement = MIDDLE) -> Circuit[Nets]:
    """An expander wired as on the chessboard: interrupt open, address 0x25."""
    circuit = Circuit(Nets, outline=BoardOutline(40, 40))
    circuit.place(
        GpioExpander8Bit,
        reference="U70",
        placement=placement,
        purpose="component contract check",
        address_0=Nets.SUPPLY,
        address_1=Nets.GROUND,
        address_2=Nets.SUPPLY,
        p0=Nets.P0,
        p1=Nets.P1,
        p2=Nets.P2,
        p3=Nets.P3,
        p4=Nets.P4,
        p5=Nets.P5,
        p6=Nets.P6,
        p7=Nets.P7,
        ground=Nets.GROUND,
        supply=Nets.SUPPLY,
        i2c_clock=Nets.CLOCK,
        i2c_data=Nets.DATA,
        interrupt=NoConnect("the banks are polled"),
    )
    return circuit


class GpioExpander8BitTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """TI SCPS233E p43, PW0016A land pattern example, 4220204/B.

        Sixteen pads of 1.50 x 0.45 in two rows 5.80 apart, 0.65 from pin to pin.
        """
        pads = native_pads(board())
        self.assertEqual(set(pads), {str(number) for number in range(1, 17)})
        for number in range(1, 9):
            y_mm = round(2.275 - 0.65 * (number - 1), 4)
            for pad, x_mm in ((pads[str(number)], -2.9), (pads[str(17 - number)], 2.9)):
                with self.subTest(pad=pad):
                    self.assertEqual(
                        pad,
                        NativePad(x_mm, y_mm, 1.5, 0.45, PadShape.RECTANGLE, pad.net),
                    )
        self.assertAlmostEqual(pads["1"].y_mm - pads["2"].y_mm - 0.45, 0.2)

    def test_each_pin_has_its_function(self) -> None:
        """TI SCPS233E p4, "Pin Functions"."""
        in_order = (
            *("3V3", "GND", "3V3", "P0", "P1", "P2", "P3", "GND"),
            *("P4", "P5", "P6", "P7", "", "SCL", "SDA", "3V3"),
        )
        nets = {number: pad.net for number, pad in native_pads(board()).items()}
        self.assertEqual(
            nets, {str(number): net for number, net in enumerate(in_order, start=1)}
        )

        definition = TCA9554_DEFINITION
        self.assertEqual(definition.product.part_number, "TCA9554PWR")
        roles = {str(pin): role for pin, role in definition.pin_roles.items()}
        self.assertEqual(
            {number for number, role in roles.items() if role == PinRole.BIDIRECTIONAL},
            {"4", "5", "6", "7", "9", "10", "11", "12", "15"},
        )
        self.assertEqual(
            {number for number, role in roles.items() if role == PinRole.INPUT},
            {"1", "2", "3", "14"},
        )
        self.assertEqual(roles["13"], PinRole.OPEN_DRAIN)
        self.assertEqual({roles["8"], roles["16"]}, {PinRole.POWER_INPUT})

    def test_the_input_model_is_the_datasheets(self) -> None:
        """TI SCPS233E: 100 kohm pull-up in section 8.3, 1 uA leakage in section 6.5."""
        model = TCA9554_DEFINITION.spice_model
        assert model is not None
        self.assertEqual(model.key, "input_pullup_bank")
        # The simulator expects the supply, the ground and then the channels in order.
        self.assertEqual(
            [str(pin) for pin in model.terminals],
            ["16", "8", "4", "5", "6", "7", "9", "10", "11", "12"],
        )
        self.assertEqual(
            {parameter.name: parameter.value for parameter in model.parameters},
            {"pullup_resistance": 100e3, "input_leakage": 1e-6},
        )

    def test_the_marks_show_pin_one_and_the_name(self) -> None:
        marks = TCA9554_DEFINITION.markings
        assert marks.pin_one is not None
        # Beside pad 1, whose upper edge is at 2.5, and outside the 4.5 mm wide body.
        self.assertGreater(marks.pin_one.y_mm - 0.25, 2.5)
        self.assertLess(marks.pin_one.x_mm + 0.25, -2.25)
        self.assertEqual(reference_obstacles(board()), [])

    def test_every_pin_escapes_inside_its_rule_area(self) -> None:
        for side in Side:
            placement = Placement(3, -2, side=side)
            circuit = board(placement)
            area = escape_area("Expander U70", placement)
            with self.subTest(side=side):
                self.assertEqual(fan_out(circuit, power=RAILS, areas=(area,)), {})
                self.assertEqual({trace.width_mm for trace in circuit.traces()}, {0.2})
                vias = tuple(circuit.vias())
                # Every pin but the open interrupt has its own.
                self.assertEqual(len(vias), 15)
                self.assertEqual(
                    {(via.diameter_mm, via.drill_mm) for via in vias}, {(0.6, 0.3)}
                )

    def test_the_boards_own_vias_do_not_fit(self) -> None:
        """Without its rule area the fan-out is refused and not drawn too close."""
        with self.assertRaisesRegex(ValueError, "copper conflict: .*of U70/"):
            fan_out(board(), power=RAILS)

    def test_an_area_for_a_turned_expander_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "unturned"):
            escape_area("Expander U70", Placement(0, 0, 90))
