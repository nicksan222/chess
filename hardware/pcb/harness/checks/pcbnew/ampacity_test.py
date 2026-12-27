"""Compare the rail model with shapes whose resistance is known on paper."""

import importlib.util
import math
import unittest
from collections.abc import Mapping
from dataclasses import replace
from enum import StrEnum
from typing import TYPE_CHECKING

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    CopperLayer,
    Courtyard,
    Endpoint,
    LandPattern,
    Net,
    Pad,
    PadKind,
    PadShape,
    Placement,
    Point,
    Product,
    Side,
    Trace,
    Via,
)
from pcb.harness.base.pcbnew.layout import BoardLayout, Plane

from .planes_test import saved_board

if TYPE_CHECKING:
    import pcbnew

MODULES = ("numpy", "pcbnew")


class Rail(Net):
    SUPPLY = "+5V"
    OTHER = "SIGNAL"


class Pin(StrEnum):
    ONLY = "1"


def contact(pad: Pad[Pin]) -> ComponentDefinition[Pin]:
    """A part that is nothing but one land."""
    width, height = pad.width_mm, pad.height_mm
    return ComponentDefinition(
        Product(
            "CONTACT", "Maker", "CONTACT", "Contact", (width, height, 1), "drawing"
        ),
        Pin,
        Courtyard(width + 1, height + 1),
        land_pattern=LandPattern(Pin, (pad,)),
    )


# As long as the strips below are wide, and twice that along them.
STRIP_END = contact(Pad(Pin.ONLY, Point(0, 0), 4, 2))
ROUND = contact(
    Pad(Pin.ONLY, Point(0, 0), 3, 3, shape=PadShape.CIRCLE, solid_zone_connection=True)
)
PLATED = contact(
    Pad(
        Pin.ONLY,
        Point(0, 0),
        2,
        2,
        kind=PadKind.THROUGH_HOLE,
        shape=PadShape.CIRCLE,
        drill_mm=1,
    )
)
OUTER_MM, INNER_MM = 0.035, 0.0152
STACK = {
    CopperLayer.TOP: OUTER_MM,
    CopperLayer.INNER_1: INNER_MM,
    CopperLayer.INNER_2: INNER_MM,
    CopperLayer.BOTTOM: OUTER_MM,
}
SOURCE, LOAD = Endpoint("J1", "1"), Endpoint("J2", "1")
# Ohm millimetres at 20 degrees Celsius.
COPPER = 1.7241e-5


def strip(
    start: tuple[float, float],
    end: tuple[float, float],
    width: float = 2,
    layer: CopperLayer = CopperLayer.TOP,
) -> Trace[Rail]:
    return Trace(Rail.SUPPLY, Point(*start), Point(*end), layer, width)


@unittest.skipUnless(
    all(map(importlib.util.find_spec, MODULES)), "KiCad and NumPy modules required"
)
class RailDropTest(unittest.TestCase):
    @staticmethod
    def board(
        parts: Mapping[str, tuple[ComponentDefinition[Pin], Placement]],
        *copper: Trace[Rail] | Via[Rail],
        planes: tuple[Plane[Rail], ...] = (),
    ) -> "pcbnew.BOARD":
        circuit = Circuit(Rail, outline=BoardOutline(100, 24))
        circuit.layout = BoardLayout(copper_layers=4, planes=planes)
        for reference, (definition, placement) in parts.items():
            circuit.place(
                BoardComponent,
                reference=reference,
                definition=definition,
                placement=placement,
                purpose="end of the rail",
                pins={Pin.ONLY: Rail.SUPPLY},
            )
        for item in copper:
            if isinstance(item, Via):
                circuit.via(item)
            else:
                circuit.trace(item)
        return saved_board(circuit)

    def drop(
        self,
        parts: Mapping[str, tuple[ComponentDefinition[Pin], Placement]],
        *copper: Trace[Rail] | Via[Rail],
        planes: tuple[Plane[Rail], ...] = (),
        loads: Mapping[Endpoint, float] | None = None,
        stack: Mapping[CopperLayer, float] | None = None,
    ) -> float:
        """Millivolts at 20 degrees, by default for one ampere from J1 into J2."""
        from .ampacity import RailModel

        board = self.board(parts, *copper, planes=planes)
        model = RailModel(stack or STACK, temperature_c=20)
        return model.drop_mv(board, Rail.SUPPLY, SOURCE, loads or {LOAD: 1})

    @staticmethod
    def ends(
        start: Placement,
        end: Placement,
        definition: ComponentDefinition[Pin] = STRIP_END,
    ) -> dict[str, tuple[ComponentDefinition[Pin], Placement]]:
        return {"J1": (definition, start), "J2": (definition, end)}

    def test_a_strip_has_the_resistance_of_its_squares(self) -> None:
        """Between pads as wide as the strip, it is D / w less a third of a pad.

        The current leaves a pad evenly over its length L. Seen from the edge of the
        pad, the mean of its voltage lies L / 3 inside, at either end.
        """
        distance, width, pad = 40, 2, 4
        expected = 1000 * COPPER / OUTER_MM * (distance - pad / 3) / width
        for name, x, y in (("on the grid", 20, 0), ("off the grid", 20.11, 0.07)):
            start, end = Placement(x - 40, y), Placement(x, y)
            with self.subTest(name):
                drop = self.drop(self.ends(start, end), strip((x - 40, y), (x, y)))
                self.assertAlmostEqual(drop / expected, 1, delta=0.005)

    def test_the_direction_of_a_strip_does_not_matter(self) -> None:
        half = 8 * math.sqrt(2)
        for degrees in (0, 45):
            x, y = (half, 0) if degrees == 0 else (8, 8)
            ends = self.ends(Placement(-x, -y, degrees), Placement(x, y, degrees))
            expected = 1000 * COPPER / OUTER_MM * (2 * half - 4 / 3) / 2
            with self.subTest(degrees=degrees):
                drop = self.drop(ends, strip((-x, -y), (x, y)))
                self.assertAlmostEqual(drop / expected, 1, delta=0.005)

    def test_a_plane_between_two_round_contacts(self) -> None:
        """Two discs of radius a, D apart, in a long plane of width W.

        Mirror images of the discs keep the current inside the plane. Their sum is
        R = Rs (D / W + (ln(W / 2 pi a) + 1/4) / pi), the 1/4 being the mean of the
        voltage inside discs that take their current evenly.
        """
        distance, radius = 60, 1.5
        ends = self.ends(Placement(-30, 0), Placement(30, 0), ROUND)
        for layer, copper in ((CopperLayer.TOP, 0.035), (CopperLayer.TOP, 0.07)):
            plane = Plane(Rail.SUPPLY, layer)
            width = 24 - 2 * plane.inset_mm
            squares = (
                distance / width
                + (math.log(width / (2 * math.pi * radius)) + 1 / 4) / math.pi
            )
            with self.subTest(copper=copper):
                drop = self.drop(ends, planes=(plane,), stack={layer: copper})
                expected = 1000 * COPPER / copper * squares
                self.assertAlmostEqual(drop / expected, 1, delta=0.005)

    def test_vias_add_the_wall_of_their_holes(self) -> None:
        """Thick copper leaves almost nothing but the plated holes to measure."""
        ends = self.ends(Placement(-10, 0), Placement(10, 0, side=Side.BOTTOM))
        copper = (
            strip((-10, 0), (0, 0)),
            strip((0, 0), (10, 0), layer=CopperLayer.BOTTOM),
        )
        thick = dict.fromkeys(CopperLayer, 100.0)
        wall = math.pi * 0.018 * (0.3 - 0.018)
        for count in (1, 2):
            vias = (
                Via(Rail.SUPPLY, Point(0, 0.8 * index), 0.6, 0.3)
                for index in range(count)
            )
            with self.subTest(vias=count):
                drop = self.drop(ends, *copper, *vias, stack=thick)
                expected = 1000 * COPPER * 1.6 / wall / count
                self.assertAlmostEqual(drop / expected, 1, delta=0.005)

    def test_a_pin_reaches_an_inner_plane_through_its_hole(self) -> None:
        ends = self.ends(Placement(-30, 0), Placement(30, 0), PLATED)
        plane = Plane(Rail.SUPPLY, CopperLayer.INNER_2)
        thick = dict.fromkeys(CopperLayer, 100.0)
        drop = self.drop(ends, planes=(plane,), stack=thick)
        wall = math.pi * 0.018 * (1 - 0.018)
        # Two of the three gaps between four layers, at either end.
        expected = 1000 * COPPER * 2 * (1.6 * 2 / 3) / wall
        self.assertAlmostEqual(drop / expected, 1, delta=0.005)

    def test_a_neck_costs_voltage(self) -> None:
        ends = self.ends(Placement(-20, 0), Placement(20, 0))
        whole = self.drop(ends, strip((-20, 0), (20, 0)))
        necked = self.drop(
            ends,
            strip((-20, 0), (-5, 0)),
            strip((-5, 0), (5, 0), 0.5),
            strip((5, 0), (20, 0)),
        )
        # The round ends of the wide parts reach a millimetre into the neck. Current
        # uses them only in part, so the neck is worth 8 to 10 mm of length.
        per_mm = 1000 * COPPER / OUTER_MM * (1 / 0.5 - 1 / 2)
        self.assertGreater(necked - whole, 8 * per_mm)
        self.assertLess(necked - whole, 10 * per_mm)

    def test_loads_share_the_copper(self) -> None:
        """The far load also pays for the current of the near one."""
        parts = {
            "J1": (STRIP_END, Placement(-30, 0)),
            "J2": (STRIP_END, Placement(0, 0)),
            "J3": (STRIP_END, Placement(30, 0)),
        }
        far = Endpoint("J3", "1")
        copper = strip((-30, 0), (30, 0))
        one = self.drop(parts, copper, loads={far: 1})
        both = self.drop(parts, copper, loads={LOAD: 2, far: 1})
        # The near current leaves evenly along its pad of length L, which it crosses
        # at half its strength on average: D - L + L / 3 + L / 2.
        near = 1000 * COPPER / OUTER_MM * (30 - 4 / 6) / 2 * 2
        self.assertAlmostEqual((both - one) / near, 1, delta=0.005)

    def test_a_pin_that_draws_nothing_loses_what_others_draw_before_it(self) -> None:
        """The far current passes the middle of the strip, where nothing is drawn."""
        from .ampacity import RailModel

        far = Endpoint("J3", "1")
        board = self.board(
            {
                "J1": (STRIP_END, Placement(-30, 0)),
                "J2": (STRIP_END, Placement(0, 0)),
                "J3": (STRIP_END, Placement(30, 0)),
            },
            strip((-30, 0), (30, 0)),
        )
        model = RailModel(STACK, temperature_c=20)
        middle, end = (
            model.drop_mv(board, Rail.SUPPLY, SOURCE, {far: 1}, at)
            for at in ((LOAD,), ())
        )
        self.assertAlmostEqual(middle / end, 0.5, delta=0.02)

    def test_the_board_is_taken_to_be_warm(self) -> None:
        """Copper at 60 degrees resists 16 percent more than at 20."""
        from .ampacity import RailModel

        board = self.board(
            self.ends(Placement(-20, 0), Placement(20, 0)), strip((-20, 0), (20, 0))
        )
        cold = RailModel(STACK, temperature_c=20).drop_mv(
            board, Rail.SUPPLY, SOURCE, {LOAD: 1}
        )
        warm = RailModel(STACK).drop_mv(board, Rail.SUPPLY, SOURCE, {LOAD: 1})
        self.assertAlmostEqual(warm / cold, 1 + 40 * 0.00393, places=5)

    def test_a_finer_grid_changes_little(self) -> None:
        """A track narrower than a cell and across the grid is the hard case."""
        from .ampacity import RailModel

        board = self.board(
            self.ends(Placement(-20, 0), Placement(20, 0)),
            strip((-20, 0), (20, 5), 0.15),
            strip((20, 5), (20, 0), 0.15),
        )
        drops = [
            RailModel(STACK, pitch_mm=pitch).drop_mv(
                board, Rail.SUPPLY, SOURCE, {LOAD: 1}
            )
            for pitch in (0.25, 0.1)
        ]
        self.assertAlmostEqual(drops[0] / drops[1], 1, delta=0.005)

    def test_a_broken_rail_names_the_load_it_misses(self) -> None:
        ends = self.ends(Placement(-20, 0), Placement(20, 0))
        with self.assertRaisesRegex(ValueError, r"no \+5V copper joins J1/1 to J2/1"):
            self.drop(ends, strip((-20, 0), (-2, 0)), strip((2, 0), (20, 0)))
        below = strip((-20, 0), (20, 0), layer=CopperLayer.BOTTOM)
        with self.assertRaisesRegex(ValueError, "J2/1"):
            self.drop(ends, below)

    def test_inputs_must_describe_the_rail(self) -> None:
        ends = self.ends(Placement(-20, 0), Placement(20, 0))
        copper = strip((-20, 0), (20, 0))
        for loads in ({LOAD: 0.0}, {LOAD: math.inf}):
            with self.assertRaisesRegex(ValueError, "real current"):
                self.drop(ends, copper, loads=loads)
        with self.assertRaisesRegex(ValueError, r"J2/9 has no pad on \+5V"):
            self.drop(ends, copper, loads={replace(LOAD, pin="9"): 1})
        with self.assertRaisesRegex(ValueError, "uses top: give its copper"):
            self.drop(ends, copper, stack={CopperLayer.BOTTOM: 0.035})

    def test_a_model_needs_cells_of_some_size(self) -> None:
        from .ampacity import RailModel

        for pitch in (0, -0.1, math.nan):
            with self.subTest(pitch=pitch), self.assertRaises(ValueError):
                RailModel(STACK, pitch_mm=pitch)


if __name__ == "__main__":
    unittest.main()
