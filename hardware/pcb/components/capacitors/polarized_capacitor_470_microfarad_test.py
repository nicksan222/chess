"""The bulk capacitor sits under the board, its positive lead where it belongs."""

import math
import unittest

from pcb.components.capacitors.polarized_capacitor_470_microfarad import (
    CAP_470U_DEFINITION,
    PolarizedCapacitor470Microfarad,
)
from pcb.components.native_part import NativePad, native_pads, reference_obstacles
from pcb.harness import (
    BoardOutline,
    Circuit,
    Net,
    PadShape,
    PinRole,
    Placement,
    Side,
)
from shared.components.cap_470u import CAP_470U_TAILS_MM


class Nets(Net):
    SUPPLY = "5V"
    GROUND = "GND"


# Rubycon ZLH sheet, p2: an 8 mm can has 0.6 mm leads, 3.5 mm apart.
LEAD_DIAMETER_MM = 0.6
LEAD_PITCH_MM = 3.5
LARGEST_CAN_DIAMETER_MM = 8.5


def board(side: Side = Side.TOP) -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        PolarizedCapacitor470Microfarad,
        reference="C140",
        placement=Placement(0, 0, side=side),
        purpose="component contract check",
        positive=Nets.SUPPLY,
        negative=Nets.GROUND,
    )
    return circuit


class PolarizedCapacitor470MicrofaradTest(unittest.TestCase):
    def test_the_holes_take_the_leads_of_the_drawing(self) -> None:
        pads = native_pads(board())
        self.assertEqual(
            pads,
            {
                "1": NativePad(-1.75, 0, 1.7, 1.7, PadShape.RECTANGLE, "5V", 0.9),
                "2": NativePad(1.75, 0, 1.7, 1.7, PadShape.CIRCLE, "GND", 0.9),
            },
        )
        self.assertEqual(pads["2"].x_mm - pads["1"].x_mm, LEAD_PITCH_MM)
        for pad in pads.values():
            # A plated hole may end 0.08 mm small and still has to pass the lead.
            self.assertGreaterEqual(pad.drill_mm - 0.08, LEAD_DIAMETER_MM + 0.2)
        joints_mm = max(pad.x_mm + pad.width_mm / 2 for pad in pads.values()) * 2 + 0.1
        self.assertAlmostEqual(joints_mm, CAP_470U_TAILS_MM[0])

    def test_under_the_board_the_positive_lead_is_seen_on_the_right(self) -> None:
        pads = native_pads(board(Side.BOTTOM))
        self.assertEqual((pads["1"].x_mm, pads["1"].net), (1.75, "5V"))
        self.assertEqual((pads["2"].x_mm, pads["2"].net), (-1.75, "GND"))

    def test_product_model_and_roles(self) -> None:
        definition = CAP_470U_DEFINITION
        self.assertEqual(definition.product.part_number, "16ZLH470MEFC8X11.5")
        self.assertEqual(set(definition.pin_roles.values()), {PinRole.PASSIVE})
        assert definition.model_3d is not None
        (can,) = definition.model_3d.solids
        self.assertEqual((can.shape, can.size_mm), ("cylinder", (8, 8, 11.5)))
        for size in (definition.courtyard.width_mm, definition.courtyard.height_mm):
            self.assertGreaterEqual(size, LARGEST_CAN_DIAMETER_MM)

    def test_the_value_drives_the_simulation(self) -> None:
        circuit = board()
        amperes = 2 * math.pi * 100 * 470e-6
        with circuit.check(
            "ripple", ground=Nets.GROUND, purpose="capacitor AC response"
        ) as check:
            check.ac_sweep(start_hz=10, stop_hz=100, points_per_decade=10)
            supply = check.dc_supply(
                "V1", Nets.SUPPLY, Nets.GROUND, volts=0, ac_volts=1
            )
            check.source_current(
                supply,
                between=(0.999 * amperes, 1.001 * amperes),
                because="1 V at 100 Hz drives this current through 470 uF",
            )
        self.assertAlmostEqual(
            circuit.run("ripple")["result_board_0"], amperes, places=4
        )

    def test_the_marks_stay_visible_beside_the_largest_can(self) -> None:
        marks = CAP_470U_DEFINITION.markings
        assert marks.polarity is not None
        assert marks.reference_at is not None
        half_plus_mm, half_text_mm = 0.5, 0.5
        reach = LARGEST_CAN_DIAMETER_MM / 2
        self.assertLessEqual(marks.polarity.x_mm + half_plus_mm, -reach)
        self.assertEqual(marks.polarity.y_mm, 0)
        self.assertGreaterEqual(marks.reference_at.y_mm - half_text_mm, reach)
        self.assertEqual(reference_obstacles(board()), [])
