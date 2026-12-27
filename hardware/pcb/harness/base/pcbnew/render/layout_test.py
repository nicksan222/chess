"""Check that a board feature that breaks a rule stops the board from being drawn."""

import importlib.util
import unittest
from dataclasses import replace

from pcb.harness import BoardComponent, Circuit, Courtyard, Placement
from pcb.harness.base.geometry import Side
from pcb.harness.base.pcbnew.layout import (
    BoardLayout,
    Fiducial,
    Keepout,
    MountingHole,
    Plane,
)
from pcb.harness.base.pcbnew.markings import PackageMarkings
from pcb.harness.base.pcbnew.outline import BoardOutline
from pcb.harness.base.pcbnew.pad import PadShape
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.render.feature_board_test import (
    CAPACITOR,
    LAYOUT,
    OUTLINE,
    Nets,
    Pin,
    feature_board,
)
from pcb.harness.base.pcbnew.route import CopperLayer, Trace, Via


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class RejectedFeatureTest(unittest.TestCase):
    def assert_rejected(self, message: str, circuit: Circuit[Nets]) -> None:
        from pcb.harness.base.pcbnew.render.board import render_board

        with self.assertRaisesRegex(ValueError, message):
            render_board(circuit)

    def test_track_within_half_a_millimetre_of_an_opening(self) -> None:
        """The opening ends at x -3, so copper may start at x -2.5."""
        circuit = feature_board()
        start, end = Point(-2.45, -2), Point(-2.45, 2)
        circuit.trace(Trace(Nets.GROUND, start, end, CopperLayer.TOP, 0.2))
        self.assert_rejected("track.*edge or opening", circuit)

    def test_via_in_a_keepout(self) -> None:
        circuit = feature_board()
        circuit.via(Via(Nets.GROUND, Point(-20, -15), 0.6, 0.3))
        self.assert_rejected("via.*Antenna", circuit)

    def test_part_over_an_opening(self) -> None:
        with self.assertRaisesRegex(ValueError, "courtyard exceeds"):
            feature_board().place(
                BoardComponent,
                reference="C2",
                definition=CAPACITOR,
                placement=Placement(-10, 7),
                purpose="hangs over the opening",
                pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
            )

    def test_land_under_a_screw_head(self) -> None:
        """The washer reaches x 18.5, the right land of the part x 19.2."""
        circuit = feature_board()
        circuit.place(
            BoardComponent,
            reference="C2",
            definition=CAPACITOR,
            placement=Placement(17.2, 15),
            purpose="reaches under the washer",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
        self.assert_rejected("C2/2.*H1 screw head", circuit)

    def test_drilled_land_where_only_an_inner_layer_is_closed(self) -> None:
        """A shell leg has copper on every layer it passes through."""
        quiet = Keepout("Quiet", (26, -6, 27, -4), (CopperLayer.INNER_3,))
        layout = replace(LAYOUT, keepouts=(quiet,))
        self.assert_rejected("J1/SH1.*Quiet", feature_board(layout))

    def test_far_island_of_a_custom_land_under_a_screw_head(self) -> None:
        """Copper drawn apart from its anchor still belongs to the land."""
        pattern = CAPACITOR.land_pattern
        assert pattern is not None
        anchor, other = pattern.pads
        island = (Point(4, -0.5), Point(5, -0.5), Point(5, 0.5), Point(4, 0.5))
        definition = replace(
            CAPACITOR,
            product=replace(CAPACITOR.product, key="ISLAND", part_number="ISLAND"),
            courtyard=Courtyard(9, 5),
            land_pattern=replace(
                pattern,
                pads=(replace(anchor, shape=PadShape.CUSTOM, polygon=island), other),
            ),
            markings=PackageMarkings(),
        )
        circuit = feature_board()
        circuit.place(
            BoardComponent,
            reference="C2",
            definition=definition,
            placement=Placement(16, 15.3),
            purpose="only its island reaches under the washer",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
        self.assert_rejected("C2/1.*H1 screw head", circuit)

    def test_planes_that_leave_the_board_or_collide(self) -> None:
        ground = Plane(Nets.GROUND, CopperLayer.INNER_3)
        outside = (Point(0, 0), Point(31, 0), Point(31, 10))
        crossed = (Point(0, 6), Point(9, 15), Point(9, 6), Point(0, 12))
        inside = (Point(0, 0), Point(9, 0), Point(9, 9))
        rival = replace(ground, net=Nets.POWER, polygon=inside)
        for message, planes in (
            ("GND plane.*leaves the board", (replace(ground, polygon=outside),)),
            ("GND plane.*crosses itself", (replace(ground, polygon=crossed),)),
            ("same priority", (ground, rival)),
            ("inset and clearance", (replace(ground, clearance_mm=0),)),
            ("real width", (replace(ground, minimum_width_mm=0),)),
            ("real width", (replace(ground, minimum_width_mm=float("inf")),)),
        ):
            with self.subTest(message):
                self.assert_rejected(
                    message, feature_board(replace(LAYOUT, planes=planes))
                )

    def test_keepouts_that_would_protect_nothing(self) -> None:
        """Data sheets measure from the playing area, 40 mm off the board centre."""
        for message, keepout in (
            ("Antenna.*leaves the board", Keepout("Antenna", (-30, -29, -18, -12))),
            ("Antenna.*leaves the board", Keepout("Antenna", (31, -9, 40, 9))),
            (
                "Quiet.*no inner_6",
                Keepout("Quiet", (0, 0, 5, 5), (CopperLayer.INNER_6,)),
            ),
        ):
            with self.subTest(keepout=keepout):
                self.assert_rejected(
                    message, feature_board(replace(LAYOUT, keepouts=(keepout,)))
                )

    def test_stack_that_disagrees_with_the_board(self) -> None:
        stackup = LAYOUT.stackup
        assert stackup is not None
        layers = list(stackup.layers)
        layers[2] = replace(layers[2], thickness_mm=layers[2].thickness_mm + 0.2)
        thick = replace(stackup, layers=tuple(layers))
        for message, layout in (
            ("adds up to 1.774 mm", replace(LAYOUT, stackup=thick)),
            ("copper layers", replace(LAYOUT, copper_layers=4, planes=())),
        ):
            with self.subTest(message):
                self.assert_rejected(message, feature_board(layout))

    def test_features_off_the_board(self) -> None:
        for message, layout in (
            (
                "inside the board",
                replace(LAYOUT, holes=(MountingHole("H3", Point(-10, 2), 2.7),)),
            ),
            (
                "inside the board",
                replace(LAYOUT, holes=(MountingHole("H3", Point(29, 0), 2.7),)),
            ),
            (
                "FID3.*inside the board",
                replace(
                    LAYOUT, fiducials=(Fiducial("FID3", Point(29.5, 0), Side.TOP),)
                ),
            ),
        ):
            with self.subTest(layout=layout):
                self.assert_rejected(message, feature_board(layout))

    def test_features_that_share_or_lack_a_reference(self) -> None:
        for layout in (
            replace(LAYOUT, holes=(MountingHole("", Point(24, 14), 2.7),)),
            replace(LAYOUT, holes=(MountingHole("C1", Point(24, 14), 2.7),)),
            replace(LAYOUT, fiducials=(Fiducial("H1", Point(-24, 5), Side.TOP),)),
        ):
            with self.subTest(layout=layout):
                self.assert_rejected("unique references", feature_board(layout))


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class PlainBoardTest(unittest.TestCase):
    def test_board_without_new_features_gets_no_new_items(self) -> None:
        """Rule areas, titles and a layer stack appear only when declared."""
        from pcb.harness.base.pcbnew.render.board import render_board

        plain: BoardLayout[Nets] = BoardLayout()
        board = render_board(feature_board(plain, BoardOutline(60, 40)))
        self.assertEqual(list(board.Zones()), [])
        self.assertEqual(len(list(board.GetDrawings())), 4)
        self.assertEqual(board.GetTitleBlock().GetTitle(), "")
        self.assertEqual(len(list(board.GetFootprints())), 4)

    def test_equal_planes_on_different_layers_do_not_compete(self) -> None:
        from pcb.harness.base.pcbnew.render.board import render_board

        planes = (
            Plane(Nets.GROUND, CopperLayer.INNER_1),
            Plane(Nets.POWER, CopperLayer.INNER_2),
        )
        board = render_board(feature_board(replace(LAYOUT, planes=planes)))
        filled = {zone.GetNetname() for zone in board.Zones() if zone.GetNetname()}
        self.assertEqual(filled, {"GND", "+5V"})

    def test_full_plane_keeps_its_inset_on_every_side(self) -> None:
        """The fill stops at the edge clearance anyway, which would hide a mistake."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board

        plane = Plane(Nets.GROUND, CopperLayer.TOP, inset_mm=1.25)
        (zone,) = render_board(
            feature_board(BoardLayout(planes=(plane,)), BoardOutline(60, 40))
        ).Zones()
        box = zone.Outline().BBox()
        self.assertEqual(
            (box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom()),
            tuple(pcbnew.FromMM(side) for side in (1.25, 1.25, 58.75, 38.75)),
        )

    def test_plane_keeps_the_least_width_that_was_declared(self) -> None:
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board

        plane = Plane(Nets.GROUND, CopperLayer.TOP, minimum_width_mm=0.2)
        (zone,) = render_board(feature_board(BoardLayout(planes=(plane,)))).Zones()
        self.assertEqual(zone.GetMinThickness(), pcbnew.FromMM(0.2))

    def test_keepout_limited_to_layers_covers_only_those(self) -> None:
        import pcbnew

        from pcb.harness.base.pcbnew.render.zones import render_rule_areas

        layout: BoardLayout[Nets] = BoardLayout(
            copper_layers=4,
            keepouts=(Keepout("Quiet", (0, 0, 5, 5), (CopperLayer.INNER_1,)),),
        )
        board = pcbnew.BOARD()
        board.SetCopperLayerCount(4)
        render_rule_areas(board, layout, OUTLINE)
        (area,) = board.Zones()
        self.assertEqual(list(area.GetLayerSet().CuStack()), [pcbnew.In1_Cu])


if __name__ == "__main__":
    unittest.main()
