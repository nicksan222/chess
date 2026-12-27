"""JLCPCB puts pin 1 of every part on the pad of pin 1.

JLCPCB places its own drawing of a part (see ``LibraryTurn``). The test takes pad 1 from
that drawing, puts it where the row of `positions.csv` says, and looks for the pad of
pin 1 that KiCad saved there. A part stands turned if they do not meet.
"""

import importlib.util
import math
import unittest
from enum import StrEnum
from typing import cast

from pcb.components.catalog import PCB_DEFINITIONS
from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    Net,
    Placement,
    Point,
    Side,
)
from pcb.harness.base.pcbnew.render.assembly_test import (
    as_jlcpcb_places,
    placed_by_kicad,
)
from shared.components import BOARD_COMPONENTS

# Pad 1 in JLCPCB's drawing, in millimetres from its origin with Y upwards, and the
# number of the same pad here. Read on 27 December 2026 where ``LibraryTurn`` says.
PAD_ONE = {
    "SK9822": (Point(2.450, -1.600), "1"),
    "HALL_SENSOR": (Point(1.140, -0.950), "1"),
    "TCA9554": (Point(-3.000, 2.275), "1"),
    "AHCT125": (Point(-3.810, -2.619), "1"),
    "LED_CURRENT_SWITCH": (Point(1.350, -0.950), "1"),
    "EFUSE": (Point(-0.915, 0.900), "1"),
    "TVS_20V": (Point(-2.361, 0.000), "1"),  # The cathode.
    "TOUCH_ESD_ARRAY": (Point(1.350, -0.950), "1"),
    "USB_C_RECEPTACLE": (Point(-3.200, 2.474), "A1"),
    "DISPLAY_CONNECTOR": (Point(4.250, -1.250), "1"),
    # The rows change names: JLCPCB counts them on the socket, the board on the Pi.
    "PI_SOCKET": (Point(-24.130, -1.270), "2"),
    "ROCKER_HEADER": (Point(1.250, 0.000), "1"),
    "CAP_470U": (Point(-1.750, 0.000), "1"),  # The plus leg.
}
# The land pattern of the Pi socket is right for the underside only.
PLACES = tuple(
    (key, side)
    for key in PAD_ONE
    for side in Side
    if (key, side) != ("PI_SOCKET", Side.TOP)
)
# The two drawings give pads of different length, so their middles differ a little.
TOLERANCE_MM = 0.3


class Nets(Net):
    ANY = "ANY"


class LibraryDrawingTest(unittest.TestCase):
    def test_only_chips_that_work_both_ways_round_are_left_out(self) -> None:
        left_out = {
            spec.package.split()[0]
            for spec in BOARD_COMPONENTS
            if spec.key not in PAD_ONE
        }
        self.assertEqual(left_out, {"0603", "0805", "1206"})

    @unittest.skipUnless(
        importlib.util.find_spec("pcbnew"), "KiCad Python module required"
    )
    def test_pin_one_lands_on_its_pad_on_both_faces(self) -> None:
        rows, copper = placed_by_kicad(_board())
        for key, side in PLACES:
            pad, number = PAD_ONE[key]
            reference = _reference(key, side)
            placed = as_jlcpcb_places(rows[reference], pad)
            with self.subTest(part=key, side=side):
                self.assertLess(
                    math.dist(placed, copper[reference, number]), TOLERANCE_MM
                )


def _reference(key: str, side: Side) -> str:
    return f"{key}_{side}"


def _board() -> Circuit[Nets]:
    """The parts in one row, all turned by a quarter.

    A quarter turn runs the other way when it is counted from the wrong face.
    """
    definitions = {
        definition.product.key: cast(ComponentDefinition[StrEnum], definition)
        for definition in PCB_DEFINITIONS
    }
    width_mm = 60.0 * len(PLACES)
    circuit = Circuit(Nets, outline=BoardOutline(width_mm, 30))
    for index, (key, side) in enumerate(PLACES):
        circuit.place(
            BoardComponent,
            reference=_reference(key, side),
            definition=definitions[key],
            placement=Placement(60 * (index + 0.5) - width_mm / 2, 0, 90, side),
            purpose="placement check",
            pins=dict.fromkeys(definitions[key].pin_type, Nets.ANY),
        )
    return circuit


if __name__ == "__main__":
    unittest.main()
