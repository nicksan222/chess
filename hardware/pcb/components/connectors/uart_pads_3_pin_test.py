"""The serial console pads: right order, holes for a pin header, nothing to buy."""

import unittest

from pcb.harness import Circuit, Net, PinRole
from shared.electronics.references import ComponentReference
from shared.electronics.small_connectors import UartPadPin as Pin

from .strip_fixture import BOARD, native_lands, strip_placement
from .uart_pads_3_pin import UART_PADS_DEFINITION, UartPads3Pin

J8 = ComponentReference.UART_PADS


class Nets(Net):
    GROUND = "GND"
    TRANSMIT = "UART_TX"
    RECEIVE = "UART_RX"


class UartPads3PinTest(unittest.TestCase):
    def test_the_pads_lie_in_the_data_sheets_order(self) -> None:
        circuit = Circuit(Nets, outline=BOARD)
        circuit.place(
            UartPads3Pin,
            reference=J8,
            placement=strip_placement(J8),
            purpose="serial console",
            ground=Nets.GROUND,
            pi_transmit=Nets.TRANSMIT,
            pi_receive=Nets.RECEIVE,
        )
        lands = native_lands(circuit, J8)
        self.assertEqual(
            {number: (land.place, land.net) for number, land in lands.items()},
            {
                "1": ((70.0, -167.0), "GND"),
                "2": ((72.54, -167.0), "UART_TX"),
                "3": ((75.08, -167.0), "UART_RX"),
            },
        )
        for land in lands.values():
            self.assertEqual((land.size, land.hole_mm), ((1.8, 1.8), (1.0, 1.0)))

    def test_the_holes_take_a_square_header_pin(self) -> None:
        pattern = UART_PADS_DEFINITION.land_pattern
        assert pattern is not None
        diagonal_mm = 0.64 * 2**0.5
        for pad in pattern.pads:
            self.assertGreater(pad.drill_mm, diagonal_mm)

    def test_the_pads_are_copper_of_the_board_and_marked(self) -> None:
        definition = UART_PADS_DEFINITION
        self.assertTrue(definition.bare_copper)
        self.assertEqual(definition.pin_roles, dict.fromkeys(Pin, PinRole.PASSIVE))
        marks = definition.markings
        assert marks.pin_one is not None and marks.reference_at is not None
        self.assertLess(marks.pin_one.x_mm, -2.54 - 1.8 / 2)
