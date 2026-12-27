"""A slot under a clock must be found; a hole that the ground flows round must not."""

import importlib.util
import unittest
from dataclasses import replace
from enum import StrEnum

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    CopperLayer,
    Courtyard,
    LandPattern,
    Net,
    Pad,
    PadKind,
    Placement,
    Point,
    Product,
    Trace,
    Via,
)
from pcb.harness.base.pcbnew.layout import BoardLayout, Plane

from .planes_test import saved_board


class Rail(Net):
    CLOCK = "CLOCK"
    GROUND = "GND"
    SUPPLY = "+3V3"


class Pin(StrEnum):
    CLOCK = "1"
    GROUND = "2"
    SUPPLY = "3"


HEADER = ComponentDefinition(
    Product("HEADER", "Maker", "HEADER", "Header", (2, 10, 2), "drawing"),
    Pin,
    Courtyard(4, 13),
    land_pattern=LandPattern(
        Pin,
        tuple(
            Pad(pin, Point(0, y), 1.4, 1.4, kind=PadKind.THROUGH_HOLE, drill_mm=0.8)
            for pin, y in ((Pin.CLOCK, 0), (Pin.GROUND, 5), (Pin.SUPPLY, -5))
        ),
    ),
)
GROUND_PLANE = Plane(Rail.GROUND, CopperLayer.INNER_1)
SUPPLY_PLANE = Plane(Rail.SUPPLY, CopperLayer.INNER_2)


def clock(
    start: float, end: float, layer: CopperLayer = CopperLayer.TOP
) -> Trace[Rail]:
    return Trace(Rail.CLOCK, Point(start, 0), Point(end, 0), layer, 0.2)


def slot(start: tuple[float, float], end: tuple[float, float]) -> Trace[Rail]:
    """A supply track in the ground plane; the fill keeps 0.5 mm away from it."""
    return Trace(Rail.SUPPLY, Point(*start), Point(*end), CopperLayer.INNER_1, 0.3)


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class ClockGroundTest(unittest.TestCase):
    def check(
        self,
        *copper: Trace[Rail] | Via[Rail],
        planes: tuple[Plane[Rail], ...] = (GROUND_PLANE, SUPPLY_PLANE),
        reach_mm: float = 2.0,
        slow: bool = False,
    ) -> None:
        """Two headers 40 mm apart on a four-layer board, joined by ``copper``."""
        from .clock_ground import check_clock_return, check_ground_beside

        circuit = Circuit(Rail, outline=BoardOutline(60, 30))
        circuit.layout = BoardLayout(copper_layers=4, planes=planes)
        for reference, x in (("J1", -20), ("J2", 20)):
            circuit.place(
                BoardComponent,
                reference=reference,
                definition=HEADER,
                placement=Placement(x, 0),
                purpose="clock end",
                pins={
                    Pin.CLOCK: Rail.CLOCK,
                    Pin.GROUND: Rail.GROUND,
                    Pin.SUPPLY: Rail.SUPPLY,
                },
            )
        for item in copper:
            if isinstance(item, Via):
                circuit.via(item)
            else:
                circuit.trace(item)
        check = check_ground_beside if slow else check_clock_return
        check(saved_board(circuit), (Rail.CLOCK,), Rail.GROUND, reach_mm)

    def test_a_whole_plane_beside_the_track_passes(self) -> None:
        self.check(clock(-20, 20))

    def test_a_long_slot_across_the_track_is_found(self) -> None:
        with self.assertRaisesRegex(
            ValueError, r"CLOCK on F.Cu at \(0.00, 0.00\): the ground under it is cut"
        ):
            self.check(clock(-20, 20), slot((0, -6), (0, 6)))

    def test_ground_that_flows_round_a_short_slot_passes(self) -> None:
        short = slot((0, -0.8), (0, 0.8))
        self.check(clock(-20, 20), short)
        with self.assertRaisesRegex(ValueError, "is cut"):
            self.check(clock(-20, 20), short, reach_mm=1.35)

    def test_other_ground_within_reach_does_not_count_as_a_cut(self) -> None:
        """The fenced ground begins 1.85 mm beside the track and is not under it."""
        # A ground pin stands inside; KiCad leaves a part without a pin bare.
        self.check(
            clock(-20, 20), slot((-28.5, 1.2), (-12, 1.2)), slot((-12, 1.2), (-12, 14))
        )

    def test_a_slot_along_the_track_is_found(self) -> None:
        with self.assertRaisesRegex(ValueError, r"11\.\d mm of track without ground"):
            self.check(clock(-20, 20), slot((-5, 0), (5, 0)))

    def test_every_part_of_a_track_is_measured_by_its_own_width(self) -> None:
        """The hole round a clock pin is 1.2 mm deep, however wide the track is."""
        route = (
            clock(-20, 5),
            Trace(Rail.CLOCK, Point(5, 0), Point(20, 0), CopperLayer.TOP, 0.8),
        )
        self.check(*route)
        for x in (-5, 10):
            with (
                self.subTest(x=x),
                self.assertRaisesRegex(ValueError, r": 3\.\d mm of track without"),
            ):
                self.check(*route, slot((x, 0), (x + 1.8, 0)))

    def test_only_a_layer_next_to_the_track_can_carry_its_return(self) -> None:
        """The bottom track is beside the supply plane, not beside ground."""
        with self.assertRaisesRegex(ValueError, "on B.Cu .* without ground"):
            self.check(clock(-20, 20, CopperLayer.BOTTOM))
        self.check(
            clock(-20, 20, CopperLayer.BOTTOM),
            planes=(Plane(Rail.GROUND, CopperLayer.INNER_2),),
        )

    def test_one_sound_neighbour_is_enough_inside_the_board(self) -> None:
        planes = (
            Plane(Rail.GROUND, CopperLayer.TOP),
            Plane(Rail.SUPPLY, CopperLayer.INNER_2),
        )
        track = clock(-20, 20, CopperLayer.INNER_1)
        self.check(track, planes=planes)
        cut = replace(slot((-5, 0), (5, 0)), layer=CopperLayer.TOP)
        # Of the two neighbours the message names the better one.
        with self.assertRaisesRegex(ValueError, r"11\.\d mm of track without ground"):
            self.check(track, cut, planes=planes)

    def test_a_layer_change_needs_a_ground_via_beside_it(self) -> None:
        planes = (GROUND_PLANE, Plane(Rail.GROUND, CopperLayer.INNER_2))
        route = (
            clock(-20, 0),
            Via(Rail.CLOCK, Point(0, 0), 0.6, 0.3),
            clock(0, 20, CopperLayer.BOTTOM),
        )
        for y, near in ((None, False), (2.1, False), (1.9, True)):
            ground = () if y is None else (Via(Rail.GROUND, Point(0, y), 0.6, 0.3),)
            with self.subTest(y=y):
                if near:
                    self.check(*route, *ground, planes=planes)
                    continue
                with self.assertRaisesRegex(
                    ValueError,
                    r"changes layer at \(0.00, 0.00\): no GND via within 2.0 mm",
                ):
                    self.check(*route, *ground, planes=planes)

    def test_a_slow_line_needs_unbroken_ground_but_no_ground_vias(self) -> None:
        change = (
            clock(-20, 0),
            Via(Rail.CLOCK, Point(0, 0), 0.6, 0.3),
            clock(0, 20, CopperLayer.BOTTOM),
        )
        planes = (GROUND_PLANE, replace(GROUND_PLANE, layer=CopperLayer.INNER_2))
        self.check(*change, planes=planes, slow=True)
        with self.assertRaisesRegex(ValueError, "changes layer"):
            self.check(*change, planes=planes)
        with self.assertRaisesRegex(ValueError, "no ground beside.*CLOCK on F.Cu"):
            self.check(*change, slot((-9, -8), (-9, 8)), planes=planes, slow=True)

    def test_a_via_whose_track_stays_on_one_layer_is_no_change(self) -> None:
        self.check(clock(-20, 0), Via(Rail.CLOCK, Point(0, 0), 0.6, 0.3), clock(0, 20))

    def test_a_clock_without_copper_does_not_pass(self) -> None:
        with self.assertRaisesRegex(ValueError, "CLOCK has no routed track"):
            self.check()


if __name__ == "__main__":
    unittest.main()
