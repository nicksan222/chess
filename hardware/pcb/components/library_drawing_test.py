"""JLCPCB puts the pins of every polar part on their own pads.

JLCPCB places its own drawing of a part (see ``LibraryTurn``). The test takes two pads
from that drawing, puts them where the row of `positions.csv` says, and looks for the pads
of the same pins that KiCad saved there. A part stands turned or mirrored if they do not
meet. A drawing that JLCPCB changes later shows only in its placement preview.
"""

import importlib.util
import math
import re
import unittest
from collections.abc import Iterator, Mapping
from dataclasses import replace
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
from pcb.harness.base.pcbnew.render.bom import lcsc_code, lcsc_source
from shared.components import BOARD_COMPONENTS, TCA9554, ComponentSpec
from shared.dimensions.shapes import turned

# X and Y of a pad by the number that the same pad has on this board.
type Drawing = Mapping[str, tuple[float, float]]
# The rows of `positions.csv` by part, and KiCad's pads by part and number.
type PlacedParts = tuple[
    Mapping[str, dict[str, str]], Mapping[tuple[str, str], tuple[float, float]]
]

# Two pads of JLCPCB's drawing by order code, in millimetres from its origin with Y
# upwards. They never lie opposite each other, except on parts with one row of pins: the
# opposite corners of a square chip would fit its mirror image as well.
DRAWINGS: Mapping[str, Drawing] = {
    # The approved parts, read on 27 December 2026 where ``LibraryTurn`` says.
    "C5378730": {"1": (2.450, -1.600), "3": (2.450, 1.600)},  # SK9822
    "C140921": {"1": (1.140, -0.950), "3": (-1.140, 0.000)},  # HALL_SENSOR
    "C477924": {"1": (-3.000, 2.275), "8": (-3.000, -2.275)},  # TCA9554
    "C155176": {"1": (-3.810, -2.619), "7": (3.810, -2.619)},  # AHCT125
    "C55266": {"1": (1.350, -0.950), "3": (1.350, 0.950)},  # LED_CURRENT_SWITCH
    "C3662799": {"1": (-0.915, 0.900), "4": (-0.905, -0.900)},  # EFUSE
    # TVS_20V: 1 is the cathode.
    "C364296": {"1": (-2.361, 0.000), "2": (2.361, 0.000)},
    "C85364": {"1": (1.350, -0.950), "3": (1.350, 0.950)},  # TOUCH_ESD_ARRAY
    "C165948": {"A1": (-3.200, 2.474), "B1": (3.200, 2.474)},  # USB_C_RECEPTACLE
    "C5213754": {"1": (4.250, -1.250), "18": (-4.250, -1.250)},  # DISPLAY_CONNECTOR
    # The rows change names: JLCPCB counts them on the socket, the board on the Pi.
    "C2977589": {"2": (-24.130, -1.270), "40": (24.130, -1.270)},  # PI_SOCKET
    "C158012": {"1": (1.250, 0.000), "2": (-1.250, 0.000)},  # ROCKER_HEADER
    # CAP_470U: 1 is the plus leg.
    "C109066": {"1": (-1.750, 0.000), "2": (1.750, 0.000)},
    # The substitutes that the parts' files name, read on 28 December 2026.
    "C150116": {"1": (1.092, -0.950), "3": (-1.092, 0.000)},  # HALL_SENSOR
    "C17230": {"1": (-2.275, -2.866), "8": (2.275, -2.866)},  # TCA9554
    "C842299": {"1": (-3.810, -2.734), "7": (3.810, -2.734)},  # AHCT125
    "C2864845": {"1": (-0.915, 0.900), "4": (-0.905, -0.900)},  # EFUSE
    "C151922": {"1": (-2.361, 0.000), "2": (2.361, 0.000)},  # TVS_20V
    "C7420376": {"1": (-0.950, -1.200), "3": (0.950, -1.200)},  # TOUCH_ESD_ARRAY
    "C7499354": {"2": (-24.130, -1.270), "40": (24.130, -1.270)},  # PI_SOCKET
    "C3322233": {"2": (-24.130, -1.270), "40": (24.130, -1.270)},  # PI_SOCKET
}
ONE_ROW_OF_PINS = {"TVS_20V", "ROCKER_HEADER", "CAP_470U"}
# Resistors and ceramic capacitors in these packages work both ways round.
BOTH_WAYS_ROUND = {("RES", "0603"), ("RES", "1206"), ("CAP", "0603"), ("CAP", "0805")}
# Chosen, no sheet gives it. The pads of the two drawings differ in length, so their middles
# lie up to 0.2 mm apart. The closest pins of all these parts have 0.45 mm between them.
TOLERANCE_MM = 0.3


class Nets(Net):
    ANY = "ANY"


def is_polar(spec: ComponentSpec) -> bool:
    kind, package = spec.key.split("_")[0], spec.package.split()[0]
    return (kind, package) not in BOTH_WAYS_ROUND


def pads_beside_their_copper(
    reference: str, drawing: Drawing, placed: PlacedParts
) -> dict[str, float]:
    """The pads of a drawing that miss the board's own, and by how many millimetres."""
    rows, copper = placed
    misses = {
        number: math.dist(
            as_jlcpcb_places(rows[reference], Point(*pad)), copper[reference, number]
        )
        for number, pad in drawing.items()
    }
    return {
        number: round(miss, 2) for number, miss in misses.items() if miss > TOLERANCE_MM
    }


POLAR_PARTS = tuple(spec for spec in BOARD_COMPONENTS if is_polar(spec))
# The land pattern of the Pi socket is right for the underside only.
PLACES = tuple(
    (spec, side)
    for spec in POLAR_PARTS
    for side in Side
    if (spec.key, side) != ("PI_SOCKET", Side.TOP)
)


class LibraryDrawingTest(unittest.TestCase):
    def test_the_drawing_of_every_polar_part_and_substitute_was_read(self) -> None:
        codes = {lcsc_code(spec) for spec in POLAR_PARTS} | {
            code for spec in POLAR_PARTS for code, _ in _substitutes(spec)
        }
        self.assertEqual(codes, DRAWINGS.keys())


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class PlacedDrawingTest(unittest.TestCase):
    placed: PlacedParts

    @classmethod
    def setUpClass(cls) -> None:
        cls.placed = placed_by_kicad(_board())

    def _misses(
        self, spec: ComponentSpec, side: Side, drawing: Drawing
    ) -> dict[str, float]:
        reference = _reference(spec, side)
        return pads_beside_their_copper(reference, drawing, self.placed)

    def test_both_pads_land_on_their_copper_on_both_faces(self) -> None:
        for spec, side in PLACES:
            with self.subTest(part=spec.key, side=side):
                self.assertEqual(
                    self._misses(spec, side, DRAWINGS[lcsc_code(spec)]), {}
                )

    def test_a_substitute_lands_there_with_the_turn_that_its_text_names(self) -> None:
        for spec, side in PLACES:
            for code, further in _substitutes(spec):
                with self.subTest(part=spec.key, code=code, side=side):
                    drawing = _turned(DRAWINGS[code], further)
                    self.assertEqual(self._misses(spec, side, drawing), {})

    def test_a_substitute_without_a_named_turn_is_found(self) -> None:
        silent = replace(TCA9554.sourcing, substitutes=("NXP PCA9554PW,118 (C17230)",))
        ((code, further),) = _substitutes(replace(TCA9554, sourcing=silent))
        drawing = _turned(DRAWINGS[code], further)
        self.assertTrue(self._misses(TCA9554, Side.TOP, drawing))

    def test_a_turned_or_mirrored_drawing_is_found(self) -> None:
        for spec, side in PLACES:
            drawing = DRAWINGS[lcsc_code(spec)]
            wrong = [_turned(drawing, degrees) for degrees in (90, 180, 270)]
            if spec.key not in ONE_ROW_OF_PINS:
                mirrored = {number: (-x, y) for number, (x, y) in drawing.items()}
                wrong += [_turned(mirrored, degrees) for degrees in (0, 90, 180, 270)]
            for number, fault in enumerate(wrong):
                with self.subTest(part=spec.key, side=side, fault=number):
                    self.assertTrue(self._misses(spec, side, fault))


def _substitutes(spec: ComponentSpec) -> Iterator[tuple[str, int]]:
    """Every order code among the substitutes, and how much further its text turns it.

    A text that names no turn says that the approved part's turn is right.
    """
    approved = lcsc_source(spec).library_turn
    assert approved is not None
    for text in spec.sourcing.substitutes:
        named = re.search(r"library turn (\d+)", text)
        further = int(named[1]) - approved.degrees if named else 0
        for code in re.finditer(r"\bC\d{4,}\b", text):
            yield code[0], further


def _turned(drawing: Drawing, degrees: int) -> Drawing:
    return {number: turned(pad, degrees) for number, pad in drawing.items()}


def _reference(spec: ComponentSpec, side: Side) -> str:
    return f"{spec.key}_{side}"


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
    for index, (spec, side) in enumerate(PLACES):
        definition = definitions[spec.key]
        circuit.place(
            BoardComponent,
            reference=_reference(spec, side),
            definition=definition,
            placement=Placement(60 * (index + 0.5) - width_mm / 2, 0, 90, side),
            purpose="placement check",
            pins=dict.fromkeys(definition.pin_type, Nets.ANY),
        )
    return circuit


if __name__ == "__main__":
    unittest.main()
