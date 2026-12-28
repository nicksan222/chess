"""Check component declarations become native footprints and graphics.

The tests inspect pad/graphic counts and the resulting side, rotation, and
edge containment. They cover the adapter's placement transforms and early
containment guard, not KiCad's full clearance or electrical rule checking.
"""

import importlib.util
import unittest
from dataclasses import replace
from itertools import product
from typing import cast

from pcb.harness import BoardComponent, Circuit, Courtyard, Placement
from pcb.harness.base.geometry import Side
from pcb.harness.base.pcbnew.land_pattern import LandPattern
from pcb.harness.base.pcbnew.markings import PackageMarkings
from pcb.harness.base.pcbnew.outline import BoardOutline
from pcb.harness.base.pcbnew.pad import Pad, PadKind, PadShape
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class RenderFootprintTest(unittest.TestCase):
    """Check native footprint geometry, placement, and face selection only."""

    def test_top_component_has_two_pads_and_four_courtyard_lines(self) -> None:
        """A two-pad pattern and courtyard produce the expected native objects."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board

        footprint = render_board(sample_board()).FindFootprintByReference("U1")
        self.assertIsNotNone(footprint)
        assert footprint is not None
        # The two pads come from the land pattern; four graphics outline the courtyard.
        self.assertEqual(str(footprint.GetFPID().GetLibItemName()), "TEST")
        self.assertEqual(footprint.GetAttributes(), pcbnew.FP_SMD)
        self.assertEqual(len(list(footprint.Pads())), 2)
        self.assertEqual(len(list(footprint.GraphicalItems())), 4)
        # A centred reference on silkscreen would print across these pads.
        # Keep it on fabrication artwork until text placement is modeled.
        self.assertEqual(footprint.Reference().GetLayer(), pcbnew.F_Fab)
        self.assertTrue(
            all(
                line.GetLayer() == pcbnew.F_CrtYd for line in footprint.GraphicalItems()
            )
        )

    def test_courtyard_outside_board_is_rejected(self) -> None:
        """Registration refuses a keep-clear rectangle crossing the edge."""

        board = sample_board()
        component = cast(BoardComponent[Pin], board.components()[0])
        # Placement is immutable, so make a fresh board with a part near its edge.

        near_edge = Circuit(board.net_type, outline=BoardOutline(20, 10))
        with self.assertRaisesRegex(ValueError, "courtyard"):
            near_edge.place(
                BoardComponent,
                reference="U1",
                definition=component.definition,
                placement=Placement(9, 0),
                purpose="too close",
                pins=component.pins,
            )
        self.assertEqual(near_edge.components(), ())

    def test_pegs_do_not_make_a_surface_part_a_through_hole_part(self) -> None:
        """The assembly house reads the mounting type to choose its process."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board

        template = cast(BoardComponent[Pin], sample_board().components()[0])
        pattern = template.definition.land_pattern
        assert pattern is not None
        leg = replace(
            pattern.pads[0],
            center=Point(0, 0),
            width_mm=0.9,
            height_mm=0.9,
            kind=PadKind.THROUGH_HOLE,
            shape=PadShape.CIRCLE,
            drill_mm=0.65,
            number="LEG",
        )
        peg = replace(leg, width_mm=0.65, height_mm=0.65, plated=False)
        surface, drilled = pcbnew.FP_SMD, pcbnew.FP_THROUGH_HOLE
        for name, hole, expected in (
            ("peg", peg, surface),
            ("leg", leg, surface | drilled),
        ):
            circuit = Circuit(Nets, outline=BoardOutline(40, 40))
            circuit.place(
                BoardComponent,
                reference="J1",
                definition=replace(
                    template.definition,
                    land_pattern=replace(pattern, pads=(*pattern.pads, hole)),
                ),
                placement=Placement(0, 0),
                purpose="mounting fixture",
                pins=template.pins,
            )
            footprint = render_board(circuit).FindFootprintByReference("J1")
            assert footprint is not None
            with self.subTest(name):
                self.assertEqual(footprint.GetAttributes(), expected)

    def test_bottom_side_flips_copper_layer(self) -> None:
        """Back-side placement mirrors the footprint and moves pads to back copper."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board

        board = sample_board()
        component = cast(BoardComponent[Pin], board.components()[0])
        bottom = Circuit(board.net_type, outline=BoardOutline(20, 10))
        bottom.place(
            BoardComponent,
            reference="U1",
            definition=component.definition,
            placement=Placement(0, 0, side=Side.BOTTOM),
            purpose="bottom",
            pins=component.pins,
        )
        footprint = render_board(bottom).FindFootprintByReference("U1")
        self.assertIsNotNone(footprint)
        assert footprint is not None
        # Both checks matter: the footprint is flipped and its copper pads move faces.
        self.assertTrue(footprint.IsFlipped())
        self.assertTrue(all(pad.IsOnLayer(pcbnew.B_Cu) for pad in footprint.Pads()))
        self.assertTrue(
            all(
                line.GetLayer() == pcbnew.B_CrtYd for line in footprint.GraphicalItems()
            )
        )
        positions = {pad.GetNumber(): pad.GetPosition().x for pad in footprint.Pads()}
        # From the board's top view, a bottom-mounted package is mirrored.
        self.assertEqual(positions, {"1": pcbnew.FromMM(11), "2": pcbnew.FromMM(9)})

    def test_bottom_rotation_is_measured_from_the_mounting_side(self) -> None:
        """A bottom-side 90° turn retains the expected mirrored pin geometry."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board

        source = sample_board()
        component = cast(BoardComponent[Pin], source.components()[0])
        board = Circuit(source.net_type, outline=BoardOutline(20, 10))
        board.place(
            BoardComponent,
            reference="U1",
            definition=component.definition,
            placement=Placement(0, 0, 90, Side.BOTTOM),
            purpose="rotated underside",
            pins=component.pins,
        )
        footprint = render_board(board).FindFootprintByReference("U1")
        self.assertIsNotNone(footprint)
        assert footprint is not None
        positions = {
            pad.GetNumber(): (pad.GetPosition().x, pad.GetPosition().y)
            for pad in footprint.Pads()
        }
        self.assertEqual(
            positions,
            {
                "1": (pcbnew.FromMM(10), pcbnew.FromMM(6)),
                "2": (pcbnew.FromMM(10), pcbnew.FromMM(4)),
            },
        )

    def test_rotation_moves_pads_and_courtyard_with_component(self) -> None:
        """A 90-degree placement rotates child pads around the footprint centre."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board

        component = cast(BoardComponent[Pin], sample_board().components()[0])
        board = Circuit(sample_board().net_type, outline=BoardOutline(20, 10))
        board.place(
            BoardComponent,
            reference="U1",
            definition=component.definition,
            placement=Placement(0, 0, 90),
            purpose="rotated",
            pins=component.pins,
        )
        footprint = render_board(board).FindFootprintByReference("U1")
        self.assertIsNotNone(footprint)
        assert footprint is not None
        positions = {
            pad.GetNumber(): (pad.GetPosition().x, pad.GetPosition().y)
            for pad in footprint.Pads()
        }
        self.assertEqual(
            positions,
            {
                "1": (pcbnew.FromMM(10), pcbnew.FromMM(6)),
                "2": (pcbnew.FromMM(10), pcbnew.FromMM(4)),
            },
        )

    def test_pads_and_marks_land_where_the_drawing_puts_them(self) -> None:
        """Every side, turn and drawing convention agrees with ``drawing_point``.

        The drawing has no symmetry, so a mirrored or turned mark cannot pass. A
        header drawn from the board's top view must not be mirrored on the back.
        """
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board
        from pcb.harness.base.pcbnew.render.units import native_point

        outline = BoardOutline(40, 40)
        dot, text = Point(-3, 1.2), Point(1, 2.4)
        surface = (Pad(Pin.A, Point(-1.5, 1), 1, 0.6), Pad(Pin.B, Point(2, -0.5), 1, 1))
        drilled = tuple(
            replace(
                pad, height_mm=pad.width_mm, kind=PadKind.THROUGH_HOLE, drill_mm=0.5
            )
            for pad in surface
        )
        template = cast(BoardComponent[Pin], sample_board().components()[0])
        for pads, side, rotation in product(
            (surface, drilled), Side, (0, 30, 90, 180, 270)
        ):
            definition = replace(
                template.definition,
                courtyard=Courtyard(8, 7),
                land_pattern=LandPattern(Pin, pads, board_top_view=pads is drilled),
                markings=PackageMarkings(
                    pin_one=dot, polarity=Point(3, 2), reference_at=text
                ),
            )
            circuit = Circuit(Nets, outline=outline)
            part = circuit.place(
                BoardComponent,
                reference="U1",
                definition=definition,
                placement=Placement(4, -3, rotation, side),
                purpose="orientation fixture",
                pins=template.pins,
            )
            footprint = render_board(circuit).FindFootprintByReference("U1")
            assert footprint is not None
            native = {pad.GetNumber(): pad.GetPosition() for pad in footprint.Pads()}
            native["dot"] = next(
                shape.GetCenter()
                for shape in footprint.GraphicalItems()
                if shape.GetShape() == pcbnew.SHAPE_T_CIRCLE
            )
            native["text"] = footprint.Reference().GetPosition()
            expected = {"1": pads[0].center, "2": pads[1].center}
            expected |= {"dot": dot, "text": text}
            with self.subTest(top_view=pads is drilled, side=side, rotation=rotation):
                for name, point in expected.items():
                    at = native_point(part.drawing_point(point), outline)
                    # KiCad rounds each turned coordinate to a nanometre.
                    self.assertAlmostEqual(native[name].x, at.x, delta=2, msg=name)
                    self.assertAlmostEqual(native[name].y, at.y, delta=2, msg=name)
                silkscreen = pcbnew.F_SilkS if side is Side.TOP else pcbnew.B_SilkS
                self.assertEqual(footprint.Reference().GetLayer(), silkscreen)
                self.assertEqual(
                    footprint.Reference().IsMirrored(), side is Side.BOTTOM
                )
                self.assertEqual(
                    sum(
                        shape.GetLayer() == silkscreen
                        for shape in footprint.GraphicalItems()
                    ),
                    3,
                )
