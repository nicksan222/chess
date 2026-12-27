"""Every hole of the Pi's socket must lie over the Pi's own pin of that number."""

import unittest
from dataclasses import replace

from pcb.harness import Circuit, Net, PadShape, PinRole, Placement
from shared.dimensions import pi_header_pin_xy
from shared.dimensions.track_plan import PI_HEADER_PAD_DIAMETER_MM
from shared.electronics.base import ComponentReference
from shared.electronics.raspberry_pi_header import RaspberryPiHeaderPin as Pin

from .host_gpio_socket_40_pin import PI_SOCKET_DEFINITION, HostGpioSocket40Pin
from .strip_fixture import BOARD, NativeLand, native_lands, strip_placement

J1 = ComponentReference.HOST_GPIO_HEADER


class Nets(Net):
    """One net per pin: two swapped keywords cannot hide behind equal names."""

    _ignore_ = "pin"
    pin: Pin
    for pin in Pin:
        vars()[pin.name] = pin.name


def lands_at(placement: Placement) -> dict[str, NativeLand]:
    circuit = Circuit(Nets, outline=BOARD)
    circuit.place(
        HostGpioSocket40Pin,
        reference=J1,
        placement=placement,
        purpose="host",
        **{pin.name.lower(): Nets[pin.name] for pin in Pin},
    )
    return native_lands(circuit, J1)


class HostGpioSocket40PinTest(unittest.TestCase):
    def test_every_hole_lies_over_the_pis_own_pin(self) -> None:
        lands = lands_at(strip_placement(J1))
        self.assertEqual(set(lands), {str(pin) for pin in Pin})
        for pin in Pin:
            with self.subTest(pin=pin.name):
                x_mm, y_mm = pi_header_pin_xy(int(pin))
                self.assertAlmostEqual(lands[str(pin)].x_mm, x_mm, places=4)
                self.assertAlmostEqual(lands[str(pin)].y_mm, y_mm, places=4)
                self.assertEqual(lands[str(pin)].net, pin.name)

    def test_the_corners_match_the_data_sheet(self) -> None:
        """Written out, because the loop above trusts the shared formula."""
        lands = lands_at(strip_placement(J1))
        self.assertEqual(lands["1"].place, (147.13, -230.73))
        self.assertEqual(lands["2"].place, (147.13, -233.27))
        self.assertEqual(lands["39"].place, (98.87, -230.73))
        self.assertEqual(lands["40"].place, (98.87, -233.27))

    def test_a_socket_turned_round_meets_other_pins(self) -> None:
        """Half a turn would put 5 V on ground, so the position check must see it."""
        place = strip_placement(J1)
        turned = lands_at(replace(place, rotation_degrees=place.rotation_degrees + 180))
        self.assertEqual(turned["40"].place, (147.13, -230.73))
        self.assertNotEqual(turned["1"].place, pi_header_pin_xy(1))

    def test_holes_match_the_makers_drawing(self) -> None:
        """ZHOURI 2.54-2*N, sheet 1: 2.54 mm both ways, holes of 1.02 mm."""
        lands = lands_at(strip_placement(J1))
        for land in lands.values():
            self.assertEqual(land.hole_mm, (1.02, 1.02))
            self.assertEqual(land.size, (PI_HEADER_PAD_DIAMETER_MM,) * 2)
            # The body is below, the solder joint on top.
            self.assertTrue(land.on_top and land.on_bottom)
        self.assertAlmostEqual(lands["1"].x_mm - lands["3"].x_mm, 2.54)
        self.assertAlmostEqual(lands["1"].y_mm - lands["2"].y_mm, 2.54)
        self.assertEqual(PI_SOCKET_DEFINITION.product.body_mm, (5.08, 51.05, 8.5))

    def test_contacts_are_passive_and_pin_1_is_marked(self) -> None:
        definition = PI_SOCKET_DEFINITION
        self.assertEqual(definition.pin_roles, dict.fromkeys(Pin, PinRole.PASSIVE))
        pattern, marks = definition.land_pattern, definition.markings
        assert pattern is not None
        square = {pad.pin for pad in pattern.pads if pad.shape is PadShape.RECTANGLE}
        self.assertEqual(square, {Pin.THREE_VOLTS_THREE})
        first = next(pad for pad in pattern.pads if pad.pin in square)
        assert marks.pin_one is not None and marks.reference_at is not None
        self.assertEqual(marks.pin_one.y_mm, first.center.y_mm)
        self.assertLess(marks.pin_one.x_mm, first.center.x_mm)
