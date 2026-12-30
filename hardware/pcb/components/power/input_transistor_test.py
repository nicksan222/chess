"""The input switch carries the whole current of the board: its land and its pins."""

import unittest

from pcb.components.fan_out import fan_out
from pcb.components.native_part import NativePad, native_pads, reference_obstacles
from pcb.components.power.input_transistor import (
    DRAINS,
    INPUT_TRANSISTOR_DEFINITION,
    SOURCES,
    InputTransistor,
)
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement

# Vishay 71192, "SOIC (narrow): 8-lead", for the substitute. The approved part has 4.95 mm.
LONGEST_BODY_MM = 5.0
# Where a lead touches the board, from the middle of the package: the least and the most that the
# tolerances allow, and the widest lead.
LEADS_MM = {
    # Diodes DS35416 Rev. 12-2, page 6: E, L and b.
    "DMP4015SSS-13": (5.90 / 2 - 0.82, 6.10 / 2, 0.50),
    # Vishay 71192: H, L and B.
    "SQ4401CEY-T1_GE3": (5.80 / 2 - 0.93, 6.20 / 2, 0.51),
}


class Nets(Net):
    VBUS = "VBUS"
    GATE = "GATE"
    FIVE_VOLTS = "+5V"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        InputTransistor,
        reference="Q3",
        placement=Placement(0, 0),
        purpose="component contract check",
        source=Nets.VBUS,
        gate=Nets.GATE,
        drain=Nets.FIVE_VOLTS,
    )
    return circuit


class InputTransistorTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        """AOS PO-00004 version L: eight pads of 2.20 x 0.80, rows 5.74 apart, pitch 1.27.

        Diodes DS35416, page 1, top view: sources 1 to 3, gate 4, drains 5 to 8.
        """

        def drawn(x_mm: float, y_mm: float, net: str) -> NativePad:
            return NativePad(x_mm, y_mm, 2.2, 0.8, PadShape.RECTANGLE, net)

        self.assertEqual(
            native_pads(board()),
            {
                "1": drawn(-2.87, 1.905, "VBUS"),
                "2": drawn(-2.87, 0.635, "VBUS"),
                "3": drawn(-2.87, -0.635, "VBUS"),
                "4": drawn(-2.87, -1.905, "GATE"),
                "5": drawn(2.87, -1.905, "+5V"),
                "6": drawn(2.87, -0.635, "+5V"),
                "7": drawn(2.87, 0.635, "+5V"),
                "8": drawn(2.87, 1.905, "+5V"),
            },
        )

    def test_the_leads_of_both_transistors_lie_on_the_land(self) -> None:
        pad = native_pads(board())["5"]
        for part, (inner_mm, outer_mm, width_mm) in LEADS_MM.items():
            with self.subTest(part=part):
                self.assertLess(pad.x_mm - pad.width_mm / 2, inner_mm)
                self.assertGreater(pad.x_mm + pad.width_mm / 2, outer_mm)
                self.assertGreater(pad.height_mm, width_mm)

    def test_the_copper_areas_join_the_pads_that_carry_the_current_and_the_heat(
        self,
    ) -> None:
        land_pattern = INPUT_TRANSISTOR_DEFINITION.land_pattern
        assert land_pattern is not None
        spoked = [
            pad.pin.name for pad in land_pattern.pads if not pad.solid_zone_connection
        ]
        self.assertEqual(spoked, ["GATE"])

    def test_a_board_without_a_supply_at_the_sources_can_be_found(self) -> None:
        roles = INPUT_TRANSISTOR_DEFINITION.pin_roles
        self.assertEqual({roles[pin] for pin in SOURCES}, {PinRole.POWER_INPUT})
        # KiCad takes two outputs on one net for a short.
        outputs = [pin for pin in DRAINS if roles[pin] is PinRole.POWER_OUTPUT]
        self.assertEqual(len(outputs), 1)

    def test_the_marks_show_pin_one_and_the_name(self) -> None:
        marks = INPUT_TRANSISTOR_DEFINITION.markings
        assert marks.pin_one is not None
        assert marks.reference_at is not None
        self.assertGreater(marks.pin_one.y_mm - 0.25, 1.905 + 0.4)
        self.assertLess(marks.pin_one.x_mm, 0)
        self.assertGreater(marks.reference_at.y_mm, LONGEST_BODY_MM / 2)
        self.assertEqual(reference_obstacles(board()), [])

    def test_every_pin_can_leave_the_package(self) -> None:
        circuit = board()
        self.assertEqual(fan_out(circuit, power=(Nets.VBUS, Nets.FIVE_VOLTS)), {})
        self.assertEqual({via.net for via in circuit.vias()}, set(Nets))
