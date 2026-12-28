"""The surge clamp must face the right way: turned around it would short the input."""

import math
import unittest

from pcb.components.drawn_land import DrawnLand
from pcb.components.fan_out import fan_out
from pcb.components.native_part import native_pads, reference_obstacles
from pcb.components.tvs_diodes.unidirectional_tvs_20_volt import (
    TVS_20V_DEFINITION,
    UnidirectionalTvs20Volt,
)
from pcb.harness import BoardOutline, Circuit, Net, PadShape, PinRole, Placement
from shared.electronics.tvs_diode import TvsDiodePin

# Littelfuse SMBJ sheet JC.07/04/25 v4, p5, "Solder Pads": K at most 2.74, J and L at
# least 2.16, I at least 2.26. The board's MDD sheet has the same case, but no land.
SMB_LAND = DrawnLand(
    gap=(0, 2.74),
    pad_length=(2.16, math.inf),
    pad_width=(2.26, math.inf),
    overall=(0, math.inf),
)
# MDD SMBJ sheet, p1: the terminals span 4.90 to 5.60 and are 1.80 to 2.20 wide.
LARGEST_SPAN_MM, WIDEST_TERMINAL_MM = 5.6, 2.2


class Nets(Net):
    VBUS = "VBUS"
    GROUND = "GND"


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BoardOutline(30, 30))
    circuit.place(
        UnidirectionalTvs20Volt,
        reference="D1",
        placement=Placement(0, 0),
        purpose="component contract check",
        cathode=Nets.VBUS,
        anode=Nets.GROUND,
    )
    return circuit


class UnidirectionalTvs20VoltTest(unittest.TestCase):
    def test_the_native_land_is_the_drawn_one(self) -> None:
        pads = native_pads(board())
        self.assertEqual(SMB_LAND.misfits(pads), [])
        self.assertEqual(
            [(pads[pin].net, pads[pin].shape) for pin in ("1", "2")],
            [("VBUS", PadShape.RECTANGLE), ("GND", PadShape.RECTANGLE)],
        )
        # Solder needs room to climb the outer end of the longest part.
        outer_mm = pads["2"].x_mm + pads["2"].width_mm / 2
        self.assertGreaterEqual(outer_mm - LARGEST_SPAN_MM / 2, 0.35)
        self.assertGreater(pads["1"].height_mm, WIDEST_TERMINAL_MM)

    def test_it_is_the_one_way_part_with_its_cathode_first(self) -> None:
        definition = TVS_20V_DEFINITION
        self.assertEqual(definition.product.part_number, "SMBJ20A")
        self.assertEqual(TvsDiodePin.CATHODE, "1")
        self.assertEqual(set(definition.pin_roles.values()), {PinRole.PASSIVE})

    def test_the_dot_marks_the_cathode_beside_the_largest_body(self) -> None:
        marks = TVS_20V_DEFINITION.markings
        assert marks.pin_one is not None
        # The MDD body is at most 4.70 x 3.95 mm; the dot is 0.5 mm wide.
        self.assertLess(marks.pin_one.x_mm + 0.25, -4.7 / 2)
        self.assertIsNone(marks.polarity)
        self.assertEqual(reference_obstacles(board()), [])

    def test_the_ground_pad_sheds_the_surge_through_several_vias(self) -> None:
        routing = TVS_20V_DEFINITION.routing
        self.assertEqual((routing.power_width_mm, routing.power_via_count), (1.0, 3))
        circuit = board()
        self.assertEqual(fan_out(circuit, power=(Nets.VBUS, Nets.GROUND)), {})
        self.assertEqual(len(circuit.vias()), 6)
