"""The MOSFET must have its source towards the Pi: the other way round its diode conducts."""

import unittest

from pcb.components.fan_out import fan_out
from pcb.components.native_part import NativePad, native_pads
from pcb.components.transistors.touch_bus_mosfet import (
    TOUCH_BUS_MOSFET_DEFINITION,
    TouchBusMosfet,
)
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from shared.electronics.touch_bus_mosfet import TouchBusMosfetPin


class Nets(Net):
    SUPPLY = "3V3"
    PI_SIDE = "SDA"
    SCREEN_SIDE = "SDA_5V"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        TouchBusMosfet,
        reference="Q10",
        placement=Placement(0, 0),
        purpose="component contract check",
        low_side_supply=Nets.SUPPLY,
        low_side=Nets.PI_SIDE,
        high_side=Nets.SCREEN_SIDE,
    )
    return circuit


class TouchBusMosfetTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """onsemi BSS138LT1/D Rev. 8, p5, "Soldering footprint" and style 21.

        Three pads of 0.9 x 0.8: two 1.90 apart, the third 2.0 beside their middle. Pin 1 is
        the gate, 2 the source and 3 the drain.
        """

        def drawn(x_mm: float, y_mm: float, net: str) -> NativePad:
            return NativePad(x_mm, y_mm, 0.9, 0.8, PadShape.RECTANGLE, net)

        self.assertEqual(
            native_pads(board()),
            {
                "1": drawn(-1.0, 0.95, "3V3"),
                "2": drawn(-1.0, -0.95, "SDA"),
                "3": drawn(1.0, 0, "SDA_5V"),
            },
        )

    def test_every_lead_rests_on_its_pad(self) -> None:
        """onsemi p5: 2.10 to 2.64 mm over the tips, leads at most 0.50 mm wide."""
        pad = native_pads(board())["3"]
        self.assertGreaterEqual(pad.x_mm + pad.width_mm / 2, 2.64 / 2)
        self.assertLess(pad.x_mm - pad.width_mm / 2, 2.10 / 2 - 0.35)
        self.assertGreaterEqual(pad.height_mm, 0.50)

    def test_product_roles_and_marks(self) -> None:
        definition = TOUCH_BUS_MOSFET_DEFINITION
        self.assertEqual(definition.product.part_number, "BSS138LT1G")
        self.assertEqual(
            definition.pin_roles, dict.fromkeys(TouchBusMosfetPin, PinRole.PASSIVE)
        )
        dot = definition.markings.pin_one
        assert dot is not None
        # Beyond the body, which reaches 1.52 up, on the side of the gate.
        self.assertGreater(dot.y_mm - 0.25, 1.52)
        self.assertLess(dot.x_mm, 0)
        self.assertIsNone(definition.markings.reference_at)

    def test_every_pin_can_leave_the_package(self) -> None:
        circuit = board()
        self.assertEqual(fan_out(circuit, power=(Nets.SUPPLY,)), {})
        self.assertEqual({via.net for via in circuit.vias()}, set(Nets))
