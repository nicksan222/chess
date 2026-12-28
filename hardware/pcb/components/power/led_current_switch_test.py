"""The LED switch carries the LED current, so its copper is checked with its land."""

import unittest
from collections import Counter

from pcb.components.fan_out import fan_out
from pcb.components.native_part import NativePad, native_pads, reference_obstacles
from pcb.components.power.led_current_switch import (
    LED_CURRENT_SWITCH_DEFINITION,
    LedCurrentSwitch,
)
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from shared.electronics.led_current_switch import LedCurrentSwitchPin


class Nets(Net):
    FIVE_VOLTS = "+5V"
    LED_SUPPLY = "LED_5V"
    GROUND = "GND"
    ENABLE = "ENABLE"
    FAULT = "FAULT"
    LIMIT = "ILIM"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        LedCurrentSwitch,
        reference="U76",
        placement=Placement(0, 0),
        purpose="component contract check",
        input=Nets.FIVE_VOLTS,
        ground=Nets.GROUND,
        enable=Nets.ENABLE,
        fault_n=Nets.FAULT,
        current_limit=Nets.LIMIT,
        output=Nets.LED_SUPPLY,
    )
    return circuit


class LedCurrentSwitchTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """TI SLVS841 p37, DBV0006A land pattern example, 4214840/G.

        Six pads of 1.10 x 0.60 in two rows 2.60 apart, 0.95 from pin to pin.
        """

        def drawn(x_mm: float, y_mm: float, net: str) -> NativePad:
            return NativePad(x_mm, y_mm, 1.1, 0.6, PadShape.RECTANGLE, net)

        self.assertEqual(
            native_pads(board()),
            {
                "1": drawn(-1.3, 0.95, "+5V"),
                "2": drawn(-1.3, 0, "GND"),
                "3": drawn(-1.3, -0.95, "ENABLE"),
                "4": drawn(1.3, -0.95, "FAULT"),
                "5": drawn(1.3, 0, "ILIM"),
                "6": drawn(1.3, 0.95, "LED_5V"),
            },
        )

    def test_the_pin_roles_are_those_of_the_datasheet(self) -> None:
        """TI SLVS841, Table 5-1, column "Type"."""
        definition = LED_CURRENT_SWITCH_DEFINITION
        self.assertEqual(definition.product.part_number, "TPS2553DBVR")
        self.assertEqual(
            definition.pin_roles,
            {
                LedCurrentSwitchPin.INPUT: PinRole.POWER_INPUT,
                LedCurrentSwitchPin.GROUND: PinRole.POWER_INPUT,
                LedCurrentSwitchPin.ENABLE: PinRole.INPUT,
                LedCurrentSwitchPin.FAULT_N: PinRole.OPEN_DRAIN,
                LedCurrentSwitchPin.CURRENT_LIMIT: PinRole.OUTPUT,
                LedCurrentSwitchPin.OUTPUT: PinRole.POWER_OUTPUT,
            },
        )

    def test_the_marks_show_pin_one_and_the_name(self) -> None:
        marks = LED_CURRENT_SWITCH_DEFINITION.markings
        assert marks.pin_one is not None
        # Beyond the longest body, which reaches 1.525 up.
        self.assertGreater(marks.pin_one.y_mm - 0.25, 1.525)
        self.assertLess(marks.pin_one.x_mm, 0)
        self.assertEqual(reference_obstacles(board()), [])

    def test_the_supply_leaves_in_wide_copper(self) -> None:
        circuit = board()
        self.assertEqual(fan_out(circuit, power=(Nets.GROUND,)), {})
        widths = {trace.net: trace.width_mm for trace in circuit.traces()}
        self.assertEqual(
            {net: widths[net] for net in (Nets.FIVE_VOLTS, Nets.LED_SUPPLY)},
            {Nets.FIVE_VOLTS: 0.9, Nets.LED_SUPPLY: 0.9},
        )
        # The LED supply stays on top until it is past the other half of the plane.
        self.assertEqual(
            Counter(via.net for via in circuit.vias()),
            {Nets.FIVE_VOLTS: 1, Nets.GROUND: 1, Nets.ENABLE: 1, Nets.FAULT: 1},
        )

    def test_every_port_is_the_end_of_its_own_pin(self) -> None:
        routing = LED_CURRENT_SWITCH_DEFINITION.routing
        ends = {path.points[-1]: str(path.pin) for path in routing.paths}
        self.assertEqual(
            {name: ends[point] for name, point in routing.ports},
            {"input": "1", "output": "6", "current_limit": "5"},
        )
