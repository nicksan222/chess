"""Check physical board features before KiCad sees them."""

import unittest

from pcb.harness.base.geometry import Side
from pcb.harness.base.net import Net
from pcb.harness.base.pcbnew.layout import (
    BoardLayout,
    Fiducial,
    Keepout,
    MountingHole,
    Plane,
)
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.route import CopperLayer


class Nets(Net):
    GROUND = "GND"


class ClearAreaTest(unittest.TestCase):
    """Every no-copper area reaches the router, KiCad and the checks as one list."""

    def test_screw_fiducial_and_antenna_become_clear_areas(self) -> None:
        layout: BoardLayout[Nets] = BoardLayout(
            holes=(
                MountingHole("H1", Point(40, 40), 4.2, keepout_diameter_mm=11),
                MountingHole("H2", Point(80, 40), 2.7),
            ),
            keepouts=(Keepout("Antenna", (143, -229, 160, -212)),),
            fiducials=(Fiducial("FID1", Point(-155, 155), Side.BOTTOM),),
        )
        areas = {area.name: area for area in layout.clear_areas()}
        self.assertEqual(set(areas), {"Antenna", "H1 screw head", "FID1 aperture"})
        self.assertEqual(areas["H1 screw head"].layers, (CopperLayer.TOP,))
        self.assertAlmostEqual(
            areas["H1 screw head"].region.distance(Point(40, 46)), 0.5
        )
        self.assertEqual(areas["FID1 aperture"].layers, (CopperLayer.BOTTOM,))
        self.assertAlmostEqual(areas["FID1 aperture"].region.width_mm, 2)
        antenna = areas["Antenna"]
        self.assertAlmostEqual(antenna.region.distance(Point(142, -220)), 1)
        self.assertTrue(antenna.covers(CopperLayer.INNER_3))
        self.assertFalse(areas["H1 screw head"].covers(CopperLayer.INNER_3))

    def test_a_metal_spacer_keeps_both_faces_clear(self) -> None:
        faces = (CopperLayer.TOP, CopperLayer.BOTTOM)
        spacer = MountingHole("H1", Point(0, 0), 2.7, 6.4, keepout_layers=faces)
        layout: BoardLayout[Nets] = BoardLayout(holes=(spacer,))
        self.assertEqual([area.layers for area in layout.clear_areas()], [faces])

    def test_plain_layout_has_no_clear_areas(self) -> None:
        layout: BoardLayout[Nets] = BoardLayout(
            holes=(MountingHole("H1", Point(0, 0), 4),)
        )
        self.assertEqual(layout.clear_areas(), ())

    def test_two_areas_cannot_share_a_name(self) -> None:
        """The name is the area's identity in the saved board and in messages."""
        area = (0.0, 0.0, 1.0, 1.0)
        with self.assertRaisesRegex(ValueError, "unique names"):
            BoardLayout[Nets](keepouts=(Keepout("A", area), Keepout("A", area)))


class DeclarationTest(unittest.TestCase):
    def test_screw_head_circle_must_be_larger_than_its_hole(self) -> None:
        with self.assertRaisesRegex(ValueError, "H1.*larger"):
            MountingHole("H1", Point(0, 0), 4.2, keepout_diameter_mm=4.2)
        with self.assertRaisesRegex(ValueError, "needs a copper layer"):
            MountingHole("H1", Point(0, 0), 2.7, 6.4, keepout_layers=())

    def test_keepout_needs_a_name_and_an_ordered_area(self) -> None:
        with self.assertRaisesRegex(ValueError, "name"):
            Keepout(" ", (0, 0, 1, 1))
        for area in ((1, 0, 0, 1), (0, 1, 1, 0), (0, 0, float("nan"), 1)):
            with (
                self.subTest(area=area),
                self.assertRaisesRegex(ValueError, "left, bottom, right, top"),
            ):
                Keepout("Antenna", area)

    def test_fiducial_needs_mask_opening_around_its_copper(self) -> None:
        for copper, mask in ((1.0, 1.0), (0.0, 2.0), (1.0, float("inf"))):
            with (
                self.subTest(copper=copper, mask=mask),
                self.assertRaisesRegex(ValueError, "FID1"),
            ):
                Fiducial("FID1", Point(0, 0), Side.TOP, copper, mask)

    def test_plane_polygon_needs_three_different_corners(self) -> None:
        for polygon in (
            (Point(0, 0), Point(1, 0)),
            (Point(0, 0), Point(1, 0), Point(0, 0)),
        ):
            with (
                self.subTest(polygon=polygon),
                self.assertRaisesRegex(ValueError, "three different corners"),
            ):
                Plane(Nets.GROUND, CopperLayer.TOP, polygon=polygon)

    def test_plane_polygon_needs_an_area(self) -> None:
        """Three corners in a row would be saved as a plane without any copper."""
        flat = (Point(0.1, 0.1), Point(130.2, 130.2), Point(159.3, 159.3))
        with self.assertRaisesRegex(ValueError, "encloses no area"):
            Plane(Nets.GROUND, CopperLayer.TOP, polygon=flat)

    def test_plane_priority_cannot_be_negative(self) -> None:
        with self.assertRaisesRegex(ValueError, "priority"):
            Plane(Nets.GROUND, CopperLayer.TOP, priority=-1)
