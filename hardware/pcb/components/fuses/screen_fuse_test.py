"""The resettable fuse: its land, and that it stands between the two supplies."""

import unittest

from pcb.components.drawn_land import DrawnLand
from pcb.components.fan_out import fan_out
from pcb.components.fuses.screen_fuse import SCREEN_FUSE_DEFINITION, ScreenFuse
from pcb.components.native_part import native_pads
from pcb.harness import BoardOutline, Circuit, Net, PinRole, Placement
from pcb.harness.components.resistor import ResistorPin

# Littelfuse 1206L sheet (2016-08-22), p4, "Pad layout": gap, length, width, overall length.
LITTELFUSE_1206 = DrawnLand((1.8, 1.8), (1.0, 1.0), (1.8, 1.8), (3.8, 3.8))


class Nets(Net):
    SUPPLY = "+5V"
    PROTECTED = "SCREEN_5V"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(20, 20))
    circuit.place(
        ScreenFuse,
        reference="F1",
        placement=Placement(0, 0),
        purpose="component contract check",
        supply=Nets.SUPPLY,
        protected=Nets.PROTECTED,
    )
    return circuit


class ScreenFuseTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        pads = native_pads(board())
        self.assertEqual(LITTELFUSE_1206.misfits(pads), [])
        self.assertEqual([pads[n].net for n in ("1", "2")], ["+5V", "SCREEN_5V"])

    def test_the_longest_part_rests_on_both_pads(self) -> None:
        """Sheet, p4: 3.00 to 3.40 long, up to 1.80 wide."""
        pads = native_pads(board())
        self.assertGreaterEqual(pads["2"].x_mm + pads["2"].width_mm / 2, 3.40 / 2)
        self.assertGreaterEqual(pads["2"].height_mm, 1.80)

    def test_product_and_roles(self) -> None:
        definition = SCREEN_FUSE_DEFINITION
        self.assertEqual(definition.product.part_number, "1206L020YR")
        self.assertEqual(
            definition.pin_roles, dict.fromkeys(ResistorPin, PinRole.PASSIVE)
        )

    def test_both_ends_can_leave_the_package(self) -> None:
        self.assertEqual(fan_out(board(), power=tuple(Nets)), {})
