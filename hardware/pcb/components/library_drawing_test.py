"""Our land patterns number their pads like the drawings of another library.

LCSC shows a drawing for every order code, made by people who never saw ours. The test
takes two pads from each drawing. After some quarter turn, and never as a mirror image, they
must lie on our pads with the same numbers. A wrong pin 1 or a land pattern drawn from the
wrong face does not pass.

How far a library turns its drawing says nothing about the board, so any quarter will do.
For a part with two pads that proves only the pitch. Its polarity rests on the data sheet
and on the test of the part itself.
"""

import math
import re
import unittest
from collections.abc import Iterator, Mapping
from enum import StrEnum
from typing import cast

from pcb.components.catalog import PCB_DEFINITIONS
from pcb.harness import LandPattern
from shared.components import BOARD_COMPONENTS, ComponentSpec
from shared.dimensions.shapes import turned
from shared.sourcing import Distributor

# X and Y of a pad by the number that the same pad has on this board.
type Drawing = Mapping[str, tuple[float, float]]

# Two pads of the drawing by order code, in millimetres from its origin, the middle of its
# pads, with Y upwards. LCSC's drawings are EasyEDA's: ``packageDetail`` in the answer of
# https://easyeda.com/api/products/<LCSC code>/components, which counts from ``head.x`` and
# ``head.y`` in steps of 0.254 mm with Y downwards. The two pads never lie opposite each
# other, except on parts with one row of pins: the opposite corners of a square chip would
# fit its mirror image as well.
DRAWINGS: Mapping[str, Drawing] = {
    # The approved parts, read on 27 December 2026, and the LED on 30 December.
    "C2829089": {"1": (-2.400, 1.600), "3": (-2.400, -1.600)},  # SK9822
    "C140921": {"1": (1.140, -0.950), "3": (-1.140, 0.000)},  # HALL_SENSOR
    "C477924": {"1": (-3.000, 2.275), "8": (-3.000, -2.275)},  # TCA9554
    "C155176": {"1": (-3.810, -2.619), "7": (3.810, -2.619)},  # AHCT125
    "C55266": {"1": (1.350, -0.950), "3": (1.350, 0.950)},  # LED_CURRENT_SWITCH
    # TVS_20V: 1 is the cathode.
    "C364296": {"1": (-2.361, 0.000), "2": (2.361, 0.000)},
    "C85364": {"1": (1.350, -0.950), "3": (1.350, 0.950)},  # TOUCH_ESD_ARRAY
    "C165948": {"A1": (-3.200, 2.474), "B1": (3.200, 2.474)},  # USB_C_RECEPTACLE
    # The rows change names: the drawing counts them on the socket, the board on the Pi.
    "C2977589": {"2": (-24.130, -1.270), "40": (24.130, -1.270)},  # PI_SOCKET
    "C158012": {"1": (1.250, 0.000), "2": (-1.250, 0.000)},  # ROCKER_HEADER
    # CAP_470U: 1 is the plus leg.
    "C109066": {"1": (-1.750, 0.000), "2": (1.750, 0.000)},
    # The substitutes that the parts' files name, read on 28 and 30 December 2026.
    "C5378730": {"1": (2.450, -1.600), "3": (2.450, 1.600)},  # SK9822
    "C150116": {"1": (1.092, -0.950), "3": (-1.092, 0.000)},  # HALL_SENSOR
    "C17246618": {"1": (1.120, -0.950), "3": (-1.120, 0.000)},  # HALL_SENSOR
    "C2152988": {"1": (-0.950, -1.207), "3": (-0.015, 1.207)},  # HALL_SENSOR
    "C17230": {"1": (-2.275, -2.866), "8": (2.275, -2.866)},  # TCA9554
    "C780882": {"1": (-2.275, -2.866), "8": (2.275, -2.866)},  # TCA9554
    "C842299": {"1": (-3.810, -2.734), "7": (3.810, -2.734)},  # AHCT125
    "C151922": {"1": (-2.361, 0.000), "2": (2.361, 0.000)},  # TVS_20V
    "C7420376": {"1": (-0.950, -1.200), "3": (0.950, -1.200)},  # TOUCH_ESD_ARRAY
    "C2988369": {"A1": (-3.200, 2.400), "B1": (3.200, 2.400)},  # USB_C_RECEPTACLE
    "C319148": {"A1": (-3.200, 2.461), "B1": (3.200, 2.461)},  # USB_C_RECEPTACLE
    # This drawing has a pad for each of the two contacts, 0.3 mm apart, that share a land.
    "C3020560": {"A1": (-3.350, 2.372), "B1": (3.050, 2.372)},  # USB_C_RECEPTACLE
    "C7429632": {"1": (-1.250, 0.000), "2": (1.250, 0.000)},  # ROCKER_HEADER
    "C5359631": {"1": (-1.250, 0.000), "2": (1.250, 0.000)},  # ROCKER_HEADER
    "C7499354": {"2": (-24.130, -1.270), "40": (24.130, -1.270)},  # PI_SOCKET
    "C3322233": {"2": (-24.130, -1.270), "40": (24.130, -1.270)},  # PI_SOCKET
    # The parts of the screen and their substitutes, read on 30 December 2026.
    "C82045": {"1": (1.235, -0.950), "3": (-1.235, 0.000)},  # TOUCH_BUS_MOSFET
    "C52895": {"1": (1.235, -0.950), "3": (-1.235, 0.000)},  # TOUCH_BUS_MOSFET
    "C7420339": {"1": (1.000, -0.950), "3": (-1.000, 0.000)},  # TOUCH_BUS_MOSFET
    "C41413623": {"1": (-16.510, 0.000), "14": (16.510, 0.000)},  # DISPLAY_CONNECTOR
    "C2905430": {"1": (-16.510, 0.000), "14": (16.510, 0.000)},  # DISPLAY_CONNECTOR
    # The parts of the input switch and their substitutes, read on 30 December 2026.
    "C508210": {"1": (-1.905, -2.699), "4": (1.905, -2.699)},  # INPUT_TRANSISTOR
    "C53444": {"1": (1.000, -0.950), "3": (-1.000, 0.000)},  # PNP_TRANSISTOR
    "C75549": {"1": (1.150, -0.950), "3": (-1.150, 0.000)},  # PNP_TRANSISTOR
    "C82762": {"1": (1.235, -0.950), "3": (-1.235, 0.000)},  # PNP_TRANSISTOR
    "C2865059": {"1": (-1.905, -2.600), "4": (1.905, -2.600)},  # DUAL_COMPARATOR
    "C136033": {"1": (-1.905, -2.600), "4": (1.905, -2.600)},  # DUAL_COMPARATOR
    "C7955": {"1": (-1.905, -2.705), "4": (1.905, -2.705)},  # DUAL_COMPARATOR
    "C32901": {"1": (-1.905, -2.705), "4": (1.905, -2.705)},  # DUAL_COMPARATOR
    "C91075": {"1": (1.000, -0.950), "3": (-1.000, 0.000)},  # SHUNT_REFERENCE
    "C189220": {"1": (1.000, -0.950), "3": (-1.000, 0.000)},  # SHUNT_REFERENCE
    "C2156583": {"1": (1.000, -0.950), "3": (-1.000, 0.000)},  # SHUNT_REFERENCE
    # SIGNAL_DIODE: 1 is the cathode.
    "C83528": {"1": (-1.700, 0.000), "2": (1.700, 0.000)},
    "C117823": {"1": (-1.635, 0.000), "2": (1.635, 0.000)},
    "C81598": {"1": (-1.735, 0.000), "2": (1.735, 0.000)},
}
ONE_ROW_OF_PINS = {
    *("TVS_20V", "SIGNAL_DIODE", "ROCKER_HEADER", "CAP_470U", "DISPLAY_CONNECTOR"),
}
# Resistors, ceramic capacitors and the fuse in these packages work both ways round.
BOTH_WAYS_ROUND = {
    *(("RES", "0603"), ("RES", "1206"), ("CAP", "0603"), ("CAP", "0805")),
    ("SCREEN", "1206"),
}
# Chosen, no sheet gives it. The pads of the two drawings differ in length, so their middles
# lie up to 0.2 mm apart. The closest pins of all these parts have 0.45 mm between them.
TOLERANCE_MM = 0.3
LAND_PATTERNS = {
    definition.product.key: cast(LandPattern[StrEnum], definition.land_pattern)
    for definition in PCB_DEFINITIONS
}


def is_polar(spec: ComponentSpec) -> bool:
    kind, package = spec.key.split("_")[0], spec.package.split()[0]
    return (kind, package) not in BOTH_WAYS_ROUND


POLAR_PARTS = tuple(spec for spec in BOARD_COMPONENTS if is_polar(spec))


def order_codes(spec: ComponentSpec) -> Iterator[str]:
    """LCSC's codes of a part and of its named substitutes, which share its pads."""
    for source in spec.sourcing.sources:
        if source.distributor is Distributor.LCSC:
            yield source.order_code
    for text in spec.sourcing.substitutes:
        yield from re.findall(r"\bC\d{4,}\b", text)


def fitting_turns(drawing: Drawing, pattern: LandPattern[StrEnum]) -> list[int]:
    """The quarter turns that put every pad of a drawing on our pad of the same number."""
    ours = _pads_from_the_middle(pattern)
    return [
        degrees
        for degrees in (0, 90, 180, 270)
        if all(
            math.dist(turned(pad, degrees), ours[number]) <= TOLERANCE_MM
            for number, pad in drawing.items()
        )
    ]


def _pads_from_the_middle(
    pattern: LandPattern[StrEnum],
) -> dict[str, tuple[float, float]]:
    """Our pads as seen from above the part, which is how a library draws them."""
    # Lands that are drawn as seen from above the board show an underside part from behind.
    across = -1 if pattern.board_top_view else 1
    return {
        pad.physical_number: (
            across * (pad.center.x_mm - pattern.middle.x_mm),
            pad.center.y_mm - pattern.middle.y_mm,
        )
        for pad in pattern.pads
    }


class LibraryDrawingTest(unittest.TestCase):
    def test_the_drawing_of_every_polar_part_and_substitute_was_read(self) -> None:
        codes = {code for spec in POLAR_PARTS for code in order_codes(spec)}
        self.assertEqual(codes, DRAWINGS.keys())

    def test_one_quarter_turn_puts_both_pads_on_ours(self) -> None:
        for spec in POLAR_PARTS:
            for code in order_codes(spec):
                with self.subTest(part=spec.key, code=code):
                    turns = fitting_turns(DRAWINGS[code], LAND_PATTERNS[spec.key])
                    self.assertEqual(len(turns), 1)

    def test_a_mirrored_drawing_never_fits(self) -> None:
        for spec in POLAR_PARTS:
            if spec.key in ONE_ROW_OF_PINS:
                continue
            for code in order_codes(spec):
                mirrored = {
                    number: (-x_mm, y_mm)
                    for number, (x_mm, y_mm) in DRAWINGS[code].items()
                }
                with self.subTest(part=spec.key, code=code):
                    self.assertEqual(
                        fitting_turns(mirrored, LAND_PATTERNS[spec.key]), []
                    )

    def test_exchanged_pads_do_not_pass_for_the_right_ones(self) -> None:
        """Pads 1 and 2 of a chip lie beside each other, and the drawing tells which."""
        drawing = DRAWINGS["C477924"]
        shifted = {"2": drawing["1"], "8": drawing["8"]}
        self.assertEqual(fitting_turns(shifted, LAND_PATTERNS["TCA9554"]), [])


if __name__ == "__main__":
    unittest.main()
