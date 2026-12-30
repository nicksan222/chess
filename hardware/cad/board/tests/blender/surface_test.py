"""The generated plate against the contract: shape, skins, windows, colours and screws.

Each check returns the faults it finds. Its first test wants none on the real plate; the
others damage a copy and want the check to say so.
"""

from __future__ import annotations

import sys
import unittest
from collections import defaultdict
from collections.abc import Iterable, Iterator
from math import cos, dist, pi, sin, sqrt
from typing import TYPE_CHECKING, cast

from cad.board.tests.blender import plate_section
from cad.components.printable.plate_features.colour_change import (
    BODY_MATERIAL,
    SKIN_MATERIAL,
)
from shared import dimensions as d
from shared.components.led_diffuser import LED_DIFFUSER_SIDE_MM
from shared.components.pcb_screw import PCB_SCREW_THREAD_DIAMETER_MM
from shared.components.plate_screw import (
    PLATE_SCREW_HEAD_DIAMETER_MM,
    PLATE_SCREW_HEAD_HEIGHT_MM,
)
from shared.dimensions import Rect
from shared.dimensions.shapes import Point, Span

if TYPE_CHECKING:
    import bpy

    from cad.board.tests.blender.mesh_probe import MeshProbe

NEEDS_BLENDER = unittest.skipUnless(
    "bpy" in sys.modules, "Executed by the Blender generation worker"
)
UNDERSIDE, TOP = plate_section.UNDERSIDE, plate_section.TOP
COLOUR_CHANGE = plate_section.COLOUR_CHANGE
# Mesh coordinates are single precision; this is far above their rounding.
_ROUNDING_MM = 0.002


def seated_plate() -> bpy.types.Object:
    import bpy

    return bpy.data.objects["Printable_Tile_Plate"]


def around(centre: Point, side: float) -> Rect:
    return Rect.centred(centre, (side, side))


def same(found: tuple[Span, ...], wanted: tuple[Span, ...]) -> bool:
    return len(found) == len(wanted) and all(
        abs(a - b) < _ROUNDING_MM
        for spans in zip(found, wanted, strict=True)
        for a, b in zip(*spans, strict=True)
    )


# --- One closed body of the right size ---------------------------------------


def mesh_faults(plate: bpy.types.Object) -> list[str]:
    """What keeps a slicer from reading the mesh as one solid of the contract's size."""
    from cad.board.tests.blender.mesh_probe import MeshParts
    from cad.harness.base.blender.validation import world_aabb

    faults: list[str] = []
    outline = d.TILE_PLATE_OUTLINE_MM
    wanted = ((outline.x0, outline.x1), (outline.y0, outline.y1), (UNDERSIDE, TOP))
    for axis, found, limits in zip("XYZ", world_aabb(plate), wanted, strict=True):
        if any(abs(a - b) > 0.05 for a, b in zip(found, limits, strict=True)):
            faults.append(f"size: {axis} runs {found}, not {limits}")
    parts = MeshParts(plate)
    if any(not edge.is_manifold for edge in parts.edges):
        faults.append("closed: an edge has not exactly two faces")
    if min(edge.calc_length() for edge in parts.edges) < 0.001:
        faults.append("clean: two corners lie on top of each other")
    if (shells := parts.shells()) != 1:
        faults.append(f"shell: {shells} separate bodies")
    if parts.bm.calc_volume(signed=True) <= 0.0:
        faults.append("volume: the faces look inwards")
    parts.bm.free()
    return faults


@NEEDS_BLENDER
class PlateBodyTest(unittest.TestCase):
    def test_the_plate_is_one_closed_body_of_the_contracts_size(self) -> None:
        self.assertEqual(mesh_faults(seated_plate()), [])
        self.assertEqual(tuple(d.TILE_PLATE_SIZE_MM), (339.6, 419.6, 3.0))

    def test_an_open_loose_or_inverted_mesh_is_noticed(self) -> None:
        import bmesh

        from cad.board.tests.blender.mesh_probe import MeshParts, altered

        def lose_a_face(parts: MeshParts) -> None:
            parts.bm.faces.remove(parts.faces[0])

        def leave_a_crumb(parts: MeshParts) -> None:
            bmesh.ops.create_cube(parts.bm, size=1.0)

        def turn_inside_out(parts: MeshParts) -> None:
            bmesh.ops.reverse_faces(parts.bm, faces=parts.faces)

        def split_a_corner(parts: MeshParts) -> None:
            corner = parts.corners[0]
            edges = cast(Iterable[bmesh.types.BMEdge], corner.link_edges)
            bmesh.utils.edge_split(next(iter(edges)), corner, 1e-6)

        for fault, damage in (
            ("closed", lose_a_face),
            ("shell", leave_a_crumb),
            ("volume", turn_inside_out),
            ("clean", split_a_corner),
        ):
            with self.subTest(fault=fault), altered(seated_plate()) as copy:
                parts = MeshParts(copy)
                damage(parts)
                parts.save()
                self.assertIn(fault, "".join(mesh_faults(copy)))

    def test_a_wrong_size_or_place_is_noticed(self) -> None:
        import bpy

        from cad.board.tests.blender.mesh_probe import altered

        with altered(seated_plate()) as copy:
            copy.scale.x = 1.0005
            bpy.context.view_layer.update()
            self.assertIn("size: X", "".join(mesh_faults(copy)))
        with altered(seated_plate()) as copy:
            copy.location.z += 0.1
            bpy.context.view_layer.update()
            self.assertIn("size: Z", "".join(mesh_faults(copy)))


# --- Material under every place ----------------------------------------------


def section_faults(probe: MeshProbe) -> list[tuple[Point, str]]:
    """Places where the plate is not as thick or not as high as the contract says."""
    return [
        (place, f"{probe.section(*place)}, not {wanted}")
        for place, wanted in plate_section.samples()
        if not same(probe.section(*place), wanted)
    ]


def thinnest_mm(probe: MeshProbe, places: Iterable[Point]) -> float:
    return min(high - low for place in places for low, high in probe.section(*place))


@NEEDS_BLENDER
class PlateSectionTest(unittest.TestCase):
    def test_every_place_is_as_thick_and_as_high_as_the_contract(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe

        self.assertGreater(len(plate_section.samples()), 40_000)
        self.assertEqual(section_faults(MeshProbe(seated_plate())), [])

    def test_the_thinnest_skins_are_those_of_the_data_sheet(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe

        probe = MeshProbe(seated_plate())
        skins: dict[str, list[Point]] = {"squares": [], "grooves": [], "strip": []}
        over_the_screen: dict[float, list[Point]] = defaultdict(list)
        for place, _ in plate_section.samples():
            if depth := plate_section.screen_pocket_depth(place):
                over_the_screen[depth].append(place)
            elif plate_section.on_groove(*place):
                skins["grooves"].append(place)
            elif plate_section.square_at(*place) is not None:
                skins["squares"].append(place)
            else:
                skins["strip"].append(place)
        self.assertAlmostEqual(thinnest_mm(probe, skins["squares"]), 1.6, places=2)
        self.assertAlmostEqual(thinnest_mm(probe, skins["grooves"]), 2.0, places=2)
        # The heads of the plate screws.
        self.assertAlmostEqual(thinnest_mm(probe, skins["strip"]), 1.3, places=2)
        # Over the screw heads, the end with the pins and the touch cable of the screen.
        for depth, left in ((1.0, 2.0), (1.4, 1.6), (1.8, 1.2)):
            with self.subTest(depth=depth):
                places = over_the_screen.pop(depth)
                self.assertAlmostEqual(thinnest_mm(probe, places), left, places=2)
        self.assertEqual(over_the_screen, {})

    def test_damage_of_every_feature_is_found_where_it_is(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe, with_box

        dark, light = d.BOARD_SQUARES.by_name("E1"), d.BOARD_SQUARES.by_name("D1")
        slot = d.TILE_PLATE_SCREW_POSITIONS_MM[1]
        above, below = TOP + 0.5, UNDERSIDE - 0.5
        ring = (dark.centre_mm[0] + 8.0, dark.centre_mm[1])
        for feature, operation, rect, z_mm in (
            (
                "LED pocket too deep",
                "DIFFERENCE",
                around(dark.led_position_mm, 6.1),
                (below, 28.1),
            ),
            (
                "LED window closed",
                "UNION",
                around(light.led_position_mm, 4.8),
                (28.5, 29.0),
            ),
            ("dark square not cut", "UNION", around(dark.centre_mm, 8.0), (29.0, TOP)),
            ("piece seat too deep", "DIFFERENCE", around(ring, 1.8), (28.5, above)),
            ("groove too deep", "DIFFERENCE", around((0.0, 20.0), 0.9), (28.9, above)),
            (
                "hole under a light square",
                "DIFFERENCE",
                around(light.centre_mm, 3.0),
                (below, 27.1),
            ),
            (
                "Pi relief too shallow",
                "UNION",
                around((80.0, -200.0), 9.0),
                (27.9, 28.5),
            ),
            (
                "screen opening too small",
                "UNION",
                around((42.5, -200.0), 3.0),
                (27.0, TOP),
            ),
            (
                "pocket over a screw head too shallow",
                "UNION",
                around((46.0, -175.25), 3.0),
                (27.8, 28.5),
            ),
            (
                "pocket over the solder joints too shallow",
                "UNION",
                around((-47.0, -200.0), 3.0),
                (28.2, 28.8),
            ),
            (
                "rib left over the cable of the panel",
                "UNION",
                Rect(-44.8, -43.1, -214.75, -186.75),
                (27.0, 28.3),
            ),
            (
                "pocket over the touch cable too shallow",
                "UNION",
                around((-44.0, -215.25), 1.5),
                (28.6, 29.2),
            ),
            (
                "pocket over the touch cable too deep",
                "DIFFERENCE",
                around((-44.0, -215.25), 1.5),
                (28.5, 28.9),
            ),
            ("screw recess too deep", "DIFFERENCE", around(slot, 5.5), (28.2, above)),
        ):
            with (
                self.subTest(feature=feature),
                with_box(seated_plate(), operation, rect, z_mm) as copy,
            ):
                found = section_faults(MeshProbe(copy))
                self.assertGreater(len(found), 0)
                for (x, y), _ in found:
                    self.assertTrue(plate_section.in_rect((x, y), rect.grown(0.1)))


# --- LED windows ---------------------------------------------------------------


def window_faults(probe: MeshProbe) -> list[str]:
    """LEDs whose light is blocked, or whose film finds no roof to stick to."""
    emitter = d.LED_EMITTER_WINDOW_MM[0] / 2.0
    film = LED_DIFFUSER_SIDE_MM / 2.0 - 0.05
    roof = UNDERSIDE + d.TILE_PLATE_LED_POCKET_MM[2]
    start = d.PCB_TOP_Z_MM + d.LED_PACKAGE_MAX_SIZE_MM[2]
    faults: list[str] = []
    for square in d.BOARD_SQUARES:
        x, y = square.led_position_mm
        corners = [(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]
        for sx, sy in ((0, 0), *corners):
            if probe.crossings((x + sx * emitter, y + sy * emitter, start), (0, 0, 1)):
                faults.append(f"{square.name}: the light is blocked")
        for sx, sy in corners:
            sight = probe.crossings((x + sx * film, y + sy * film, start), (0, 0, 1))
            if not sight or abs(start + sight[0] - roof) > _ROUNDING_MM:
                faults.append(f"{square.name}: the film has no flat roof")
    return faults


@NEEDS_BLENDER
class LedWindowTest(unittest.TestCase):
    def test_every_led_shines_through_its_own_window(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe

        self.assertEqual(window_faults(MeshProbe(seated_plate())), [])

    def test_a_blocked_or_missing_window_is_noticed(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe, with_box

        led = d.BOARD_SQUARES.by_name("H8").led_position_mm
        for fault, operation, side, z_mm in (
            ("H8: the light is blocked", "UNION", 5.0, (29.0, 29.5)),
            ("H8: the film has no flat roof", "DIFFERENCE", 6.1, (27.5, 28.4)),
        ):
            with (
                self.subTest(fault=fault),
                with_box(seated_plate(), operation, around(led, side), z_mm) as copy,
            ):
                self.assertEqual(set(window_faults(MeshProbe(copy))), {fault})

    def test_windows_beside_their_leds_are_noticed(self) -> None:
        import bpy

        from cad.board.tests.blender.mesh_probe import MeshProbe, altered

        with altered(seated_plate()) as copy:
            copy.location.y += 0.5
            bpy.context.view_layer.update()
            blocked = {fault[:2] for fault in window_faults(MeshProbe(copy))}
            self.assertEqual(blocked, {square.name for square in d.BOARD_SQUARES})


# --- Colours ---------------------------------------------------------------------


def colour_faults(probe: MeshProbe) -> list[str]:
    """Squares that do not look like the squares of a chessboard, seen from above."""
    faults: list[str] = []
    for square in d.BOARD_SQUARES:
        height, material = probe.seen_from_above(*square.centre_mm)
        wanted = (
            (COLOUR_CHANGE, BODY_MATERIAL) if square.is_dark else (TOP, SKIN_MATERIAL)
        )
        if material != wanted[1] or abs(height - wanted[0]) > _ROUNDING_MM:
            faults.append(f"{square.name}: {material} at {height:g}")
    return faults


def misplaced_colour(probe: MeshProbe) -> list[int]:
    """Faces whose colour one filament change at one height could not print."""
    wrong: list[int] = []
    for face in probe.mesh.polygons:
        heights = [probe.corners[index].z for index in face.vertices]
        light = probe.mesh.materials[face.material_index].name == SKIN_MATERIAL
        if light and min(heights) < COLOUR_CHANGE - _ROUNDING_MM:
            wrong.append(face.index)
        if not light and max(heights) > COLOUR_CHANGE + _ROUNDING_MM:
            wrong.append(face.index)
    return wrong


@NEEDS_BLENDER
class ColourTest(unittest.TestCase):
    def test_every_square_has_its_chessboard_colour(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe

        self.assertEqual(colour_faults(MeshProbe(seated_plate())), [])

    def test_the_corner_at_each_players_right_hand_is_light(self) -> None:
        """Written out by place, so a turned chess orientation cannot hide."""
        from cad.board.tests.blender.mesh_probe import MeshProbe

        probe = MeshProbe(seated_plate())
        for corner, place, material in (
            ("A1, White's left hand", (-140.0, 140.0), BODY_MATERIAL),
            ("H1, White's right hand", (-140.0, -140.0), SKIN_MATERIAL),
            ("H8, Black's left hand", (140.0, -140.0), BODY_MATERIAL),
            ("A8, Black's right hand", (140.0, 140.0), SKIN_MATERIAL),
        ):
            with self.subTest(corner=corner):
                self.assertEqual(probe.seen_from_above(*place)[1], material)

    def test_one_filament_change_prints_both_colours(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe

        self.assertEqual(misplaced_colour(MeshProbe(seated_plate())), [])
        self.assertAlmostEqual(
            cast(float, seated_plate()["colour_change_above_bed_mm"]), 2.6
        )

    def test_a_filled_square_or_a_wrong_material_is_noticed(self) -> None:
        import bpy

        from cad.board.tests.blender.mesh_probe import MeshProbe, altered, with_box
        from cad.harness.base.blender import modeling

        a1 = d.BOARD_SQUARES.by_name("A1").centre_mm
        with with_box(seated_plate(), "UNION", around(a1, 9.0), (29.0, TOP)) as copy:
            probe = MeshProbe(copy)
            self.assertEqual([fault[:2] for fault in colour_faults(probe)], ["A1"])
            self.assertGreater(len(misplaced_colour(probe)), 0)
        with altered(seated_plate()) as copy:
            mesh = modeling.require_object_data(copy, bpy.types.Mesh)
            body, skin = mesh.materials
            mesh.materials[0], mesh.materials[1] = skin, body
            self.assertEqual(len(colour_faults(MeshProbe(copy))), 64)


# --- Screen opening -----------------------------------------------------------


def round_the_glass() -> Iterator[tuple[Point, Point]]:
    """Places on the edge of the glass, each with the way straight out from there."""
    (x, y), (width, depth) = d.SCREEN_GLASS_MM.centre_mm, d.SCREEN_GLASS_MM.size_mm
    for side in (-1.0, 1.0):
        for step in range(-10, 11):
            yield (x + side * width / 2.0, y + step * depth / 20.0), (side, 0.0)
            yield (x + step * width / 20.0, y + side * depth / 2.0), (0.0, side)
        for end in (-1.0, 1.0):
            corner = (x + side * width / 2.0, y + end * depth / 2.0)
            yield corner, (side / sqrt(2.0), end / sqrt(2.0))


def glass_gaps_mm(probe: MeshProbe) -> list[float]:
    """Gaps between the edge of the glass and the plate, all the way round.

    Zero where plate lies over the glass.
    """
    level = d.SCREEN_GLASS_FRONT_Z_MM - 0.5
    gaps: list[float] = []
    for (x, y), outwards in round_the_glass():
        covered = probe.section(x, y)
        crossings = probe.crossings((x, y, level), (*outwards, 0.0))
        gaps.append(0.0 if covered or not crossings else crossings[0])
    return gaps


@NEEDS_BLENDER
class ScreenOpeningTest(unittest.TestCase):
    def test_the_glass_lies_in_its_opening_with_an_even_gap(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe

        gaps = glass_gaps_mm(MeshProbe(seated_plate()))
        self.assertGreater(min(gaps), 0.58)
        # The rounded corners of the opening keep a little more from the square glass.
        self.assertLess(max(gaps), 0.65)

    def test_a_narrow_or_moved_opening_is_noticed(self) -> None:
        import bpy

        from cad.board.tests.blender.mesh_probe import MeshProbe, altered, with_box

        corner = around((42.5, -172.3), 2.0)
        with with_box(seated_plate(), "UNION", corner, (UNDERSIDE, TOP)) as copy:
            self.assertEqual(min(glass_gaps_mm(MeshProbe(copy))), 0.0)
        with altered(seated_plate()) as copy:
            copy.location.x += 0.3
            bpy.context.view_layer.update()
            self.assertLess(min(glass_gaps_mm(MeshProbe(copy))), 0.32)


# --- Screws -------------------------------------------------------------------


def slot_ends(screw: Point, size: tuple[float, ...]) -> tuple[Point, Point]:
    """Centres of the two round ends of a slot that points at the plate's middle."""
    reach = dist(screw, (0.0, d.TILE_PLATE_CENTER_Y_MM))
    step = (size[1] - size[0]) / 2.0 / reach
    dx, dy = -screw[0] * step, (d.TILE_PLATE_CENTER_Y_MM - screw[1]) * step
    return ((screw[0] - dx, screw[1] - dy), (screw[0] + dx, screw[1] + dy))


def around_a_circle(steps: int) -> list[Point]:
    return [
        (cos(2.0 * pi * step / steps), sin(2.0 * pi * step / steps))
        for step in range(steps)
    ]


def screw_faults(probe: MeshProbe) -> list[str]:
    """Screws that bind when the plate shrinks or grows, or that do not lie flat."""
    shank = PCB_SCREW_THREAD_DIAMETER_MM / 2.0
    head = PLATE_SCREW_HEAD_DIAMETER_MM / 2.0
    seat = (UNDERSIDE, UNDERSIDE + d.TILE_PLATE_SCREW_SEAT_MM)
    faults: list[str] = []
    for x, y in d.TILE_PLATE_SCREW_POSITIONS_MM:
        for cx, cy in slot_ends((x, y), d.TILE_PLATE_SCREW_SLOT_MM):
            for ux, uy in around_a_circle(24):
                if probe.section(cx + shank * ux, cy + shank * uy):
                    faults.append(f"({x:g}, {y:g}): the screw meets the plate")
                bearing = probe.section(cx + head * ux, cy + head * uy)
                if bearing and not same(bearing, (seat,)):
                    faults.append(f"({x:g}, {y:g}): the head does not lie flat")
    return faults


def thin_wall_faults(probe: MeshProbe) -> list[str]:
    """Walls around the screw recesses that a printer cannot make.

    Seen from the middle of a round end every ray meets the rim squarely, so the way
    through the wall is its thickness. A longer way to the rim leads through a mouth.
    """
    rim = d.TILE_PLATE_SCREW_RECESS_MM[0] / 2.0 + _ROUNDING_MM
    faults: list[str] = []
    for x, y in d.TILE_PLATE_SCREW_POSITIONS_MM:
        for cx, cy in slot_ends((x, y), d.TILE_PLATE_SCREW_RECESS_MM):
            for ux, uy in around_a_circle(180):
                walls = probe.crossings((cx, cy, TOP - 0.5), (ux, uy, 0.0))
                if len(walls) < 2 or walls[0] > rim:
                    continue
                if (wall := walls[1] - walls[0]) < d.FDM_MIN_FEATURE_MM - 0.01:
                    faults.append(f"({x:g}, {y:g}): {wall:.2f} mm of wall")
    return faults


@NEEDS_BLENDER
class PlateScrewTest(unittest.TestCase):
    def test_twelve_screws_move_along_their_slots_and_lie_flat(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe

        self.assertEqual(len(d.TILE_PLATE_SCREW_POSITIONS_MM), 12)
        self.assertEqual(screw_faults(MeshProbe(seated_plate())), [])
        self.assertLessEqual(
            UNDERSIDE + d.TILE_PLATE_SCREW_SEAT_MM + PLATE_SCREW_HEAD_HEIGHT_MM, TOP
        )

    def test_a_slot_the_wrong_way_round_or_a_dirty_seat_is_noticed(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe, with_box

        x, y = 164.4, -40.0
        for fault, operation, rect, z_mm in (
            ("meets", "UNION", around((x + 2.3, y), 1.0), (UNDERSIDE, 28.0)),
            ("flat", "UNION", around((x, y + 2.8), 0.8), (28.0, 28.5)),
            ("flat", "DIFFERENCE", around((x, y + 2.8), 0.8), (28.1, TOP + 0.5)),
        ):
            with (
                self.subTest(fault=fault, z_mm=z_mm),
                with_box(seated_plate(), operation, rect, z_mm) as copy,
            ):
                found = screw_faults(MeshProbe(copy))
                self.assertIn(fault, "".join(found))
                self.assertTrue(all(f.startswith("(164.4, -40)") for f in found))

    def test_no_wall_beside_a_recess_is_too_thin_to_print(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe, with_box

        self.assertEqual(thin_wall_faults(MeshProbe(seated_plate())), [])
        thin = Rect(160.6, 160.9, -44.0, -36.0)
        with with_box(seated_plate(), "UNION", thin, (28.5, TOP)) as copy:
            self.assertIn("0.30 mm", "".join(thin_wall_faults(MeshProbe(copy))))

    def test_the_heads_of_the_board_screws_carry_the_plate(self) -> None:
        """The plate is flat and closed over every support, 0.2 mm above the head."""
        from cad.board.tests.blender.mesh_probe import MeshProbe

        probe = MeshProbe(seated_plate())
        for x, y in d.PCB_SUPPORT_POSITIONS_MM:
            for dx, dy in (
                (0.0, 0.0),
                (2.7, 0.0),
                (0.0, 2.7),
                (-2.7, 0.0),
                (0.0, -2.7),
            ):
                with self.subTest(place=(x + dx, y + dy)):
                    self.assertEqual(len(section := probe.section(x + dx, y + dy)), 1)
                    self.assertAlmostEqual(section[0][0], UNDERSIDE, places=3)


if __name__ == "__main__":
    unittest.main()
