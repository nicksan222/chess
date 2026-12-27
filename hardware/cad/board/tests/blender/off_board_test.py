"""The parts beside the circuit board: right size, right place, room to spare.

Each check returns the faults it finds. It wants none on the generated parts and is then
shown a moved, wrong or missing part, which it must report.
"""

from __future__ import annotations

import sys
import unittest
from collections.abc import Generator, Iterable, Mapping
from contextlib import contextmanager
from math import dist
from typing import TYPE_CHECKING, cast

from cad.components.electronics.fasteners import (
    BoardFasteners,
    HatchFasteners,
    PlateFasteners,
)
from cad.components.electronics.host_board import HostBoard
from cad.components.electronics.off_board import off_board_parts
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.dimensions.layout_bodies import CONTRACT, Body, fixed_bodies, pi_bodies
from shared.dimensions.shapes import Point, Span
from shared.kit import OFF_BOARD_QUANTITIES

if TYPE_CHECKING:
    import bpy

    Built = Mapping[str, tuple[bpy.types.Object, ...]]

Box = tuple[Span, Span, Span]
NEEDS_BLENDER = unittest.skipUnless(
    "bpy" in sys.modules, "Executed by the Blender generation worker"
)
# Mesh coordinates are single precision; this is far above their rounding.
_ROUNDING_MM = 0.002


@contextmanager
def built(parts: Iterable[Component]) -> Generator[Built]:
    """The parts of some components by reference, gone again afterwards."""
    import bpy

    collection = bpy.data.collections.new("Off board under test")
    bpy.context.scene.collection.children.link(collection)
    try:
        objects = {
            part.reference: part.build(collection, collection, {}) for part in parts
        }
        bpy.context.view_layer.update()
        yield objects
    finally:
        for leftover in list(collection.objects):
            bpy.data.objects.remove(leftover, do_unlink=True)
        bpy.data.collections.remove(collection)


def every(objects: Built) -> list[bpy.types.Object]:
    return [part for group in objects.values() for part in group]


def base_name(part: bpy.types.Object) -> str:
    """The given name; Blender adds a number where the assembly already has the part."""
    return part.name.split(".")[0]


def named(objects: Built, name: str) -> bpy.types.Object:
    return next(part for part in every(objects) if base_name(part) == name)


def box_of(part: bpy.types.Object) -> Box:
    from cad.harness.base.blender.validation import world_aabb

    x, y, z = world_aabb(part)
    return (x, y, z)


def moved(part: bpy.types.Object, by: tuple[float, float, float]) -> None:
    import bpy
    from mathutils import Vector

    part.location = part.location + Vector(by)
    bpy.context.view_layer.update()


# --- Solids ----------------------------------------------------------------------


def solid_faults(objects: Built) -> list[str]:
    """Drawn parts that are open or inside out, which would pass any collision check."""
    from cad.board.tests.blender.mesh_probe import MeshParts

    faults: list[str] = []
    for part in every(objects):
        parts = MeshParts(part)
        if any(not edge.is_manifold for edge in parts.edges):
            faults.append(f"{base_name(part)}: open")
        elif parts.bm.calc_volume(signed=True) <= 0.0:
            faults.append(f"{base_name(part)}: inside out")
        parts.bm.free()
    return faults


# --- Place and size ----------------------------------------------------------------


def body_box(body: Body) -> Box:
    outline = body.outline
    return ((outline.x0, outline.x1), (outline.y0, outline.y1), body.z_mm)


def contract_box(name: str, model: d.PiModel = d.PI_REFERENCE_MODEL) -> Box:
    """The space of one body of the collision model."""
    bodies = (*fixed_bodies(CONTRACT), *pi_bodies(model))
    return body_box(next(body for body in bodies if body.name == name))


def fills(part: bpy.types.Object, wanted: Box) -> bool:
    """Whether a part reaches every side of a box and goes no further."""
    return all(
        abs(a - b) < _ROUNDING_MM
        for found, limits in zip(box_of(part), wanted, strict=True)
        for a, b in zip(found, limits, strict=True)
    )


# Drawn object to the body of the shared collision model that it must fill.
_SCREEN = "Proxy_Display_Module"
SCREEN_BODIES = {
    _SCREEN: "screen circuit board and LCD",
    f"{_SCREEN}_Glass": "screen glass",
    f"{_SCREEN}_18_pin_slot": "screen 18-pin slot",
    f"{_SCREEN}_GH1_25_connector": "screen GH1.25 connector",
    f"{_SCREEN}_SD_card_socket": "screen SD card socket",
    f"{_SCREEN}_30_pin_connector": "screen 30-pin connector",
    f"{_SCREEN}_touch_connector": "screen touch connector",
}


def place_faults(objects: Built, wanted: Mapping[str, Box]) -> list[str]:
    return [
        name for name, box in wanted.items() if not fills(named(objects, name), box)
    ]


# --- Collisions ----------------------------------------------------------------------


def collisions(objects: Built) -> set[tuple[str, str]]:
    """Pairs of parts that share space without a declared joint."""
    from cad.harness.base.blender.render import (
        FIT_NOISE_TOLERANCE_MM3,
        fit_pair_exempt,
    )
    from cad.harness.base.blender.validation import (
        aabb_overlap_pairs,
        overlap_volume_mm3,
    )

    solids = [part for part in every(objects) if part.get("fit_check", True)]
    return {
        (base_name(first), base_name(second))
        for first, second in aabb_overlap_pairs(solids)
        if not fit_pair_exempt(first, second)
        and overlap_volume_mm3(first, second) > FIT_NOISE_TOLERANCE_MM3
    }


def plate_collisions(parts: Iterable[bpy.types.Object]) -> set[str]:
    """Those parts that share space with the printed plate."""
    import bpy

    from cad.harness.base.blender.render import FIT_NOISE_TOLERANCE_MM3
    from cad.harness.base.blender.validation import overlap_volume_mm3

    plate = bpy.data.objects["Printable_Tile_Plate"]
    return {
        base_name(part)
        for part in parts
        if part.get("fit_check", True)
        and overlap_volume_mm3(plate, part) > FIT_NOISE_TOLERANCE_MM3
    }


@NEEDS_BLENDER
class OffBoardAssemblyTest(unittest.TestCase):
    def test_each_component_makes_exactly_the_objects_it_names(self) -> None:
        for part in off_board_parts():
            with self.subTest(part=part.reference), built([part]) as objects:
                names = tuple(base_name(o) for o in objects[part.reference])
                self.assertEqual(names, part.object_names)
                for drawn in objects[part.reference]:
                    self.assertEqual(drawn["physical_reference"], part.reference)

    def test_every_part_is_a_closed_solid(self) -> None:
        import bmesh

        from cad.board.tests.blender.mesh_probe import MeshParts

        with built(off_board_parts()) as objects:
            self.assertEqual(solid_faults(objects), [])
            parts = MeshParts(named(objects, _SCREEN))
            parts.bm.faces.remove(parts.faces[0])
            parts.save()
            parts = MeshParts(named(objects, f"{_SCREEN}_Glass"))
            bmesh.ops.reverse_faces(parts.bm, faces=parts.faces)
            parts.save()
            self.assertEqual(
                set(solid_faults(objects)),
                {f"{_SCREEN}: open", f"{_SCREEN}_Glass: inside out"},
            )

    def test_there_are_as_many_loose_parts_as_the_kit_buys(self) -> None:
        kinds = {
            "PCB_SCREW": ("Board_Screw",),
            "PCB_WASHER": ("Board_Washer",),
            "PLATE_SCREW": ("Plate_Screw", "Hatch_Screw"),
            "THREADED_INSERT": ("Board_Insert", "Plate_Insert", "Hatch_Insert"),
            "SCREEN_SCREW": ("Screen_Screw",),
            "SCREEN_WASHER": ("Screen_Washer",),
            "PI_SPACER": ("Pi_Spacer",),
            "PI_SPACER_SCREW": ("Pi_Upper_Screw", "Pi_Lower_Screw"),
            "RUBBER_FOOT": ("Rubber_Foot",),
            "LED_DIFFUSER": ("LED_Diffuser",),
        }
        names = [name for part in off_board_parts() for name in part.object_names]
        for key, prefixes in kinds.items():
            with self.subTest(part=key):
                drawn = [n for n in names if n.rpartition("_")[0] in prefixes]
                self.assertEqual(len(drawn), OFF_BOARD_QUANTITIES[key])

    def test_no_part_shares_space_with_another_or_with_the_plate(self) -> None:
        with built(off_board_parts()) as objects:
            self.assertEqual(collisions(objects), set())
            self.assertEqual(plate_collisions(every(objects)), set())

    def test_a_part_out_of_place_is_noticed(self) -> None:
        with built(off_board_parts()) as objects:
            cable = named(objects, "Proxy_Display_Cable")
            film = named(objects, "LED_Diffuser_A1")
            glass = named(objects, f"{_SCREEN}_Glass")
            screw = named(objects, "Plate_Screw_1")
            # Into a screw of the screen, into a pocket wall, over the edge, across the slot.
            moved(cable, (0.0, -20.0, 0.0))
            moved(film, (0.0, 0.3, 0.0))
            moved(glass, (0.7, 0.0, 0.0))
            moved(screw, (1.0, 0.0, 0.0))
            self.assertIn(
                ("Proxy_Display_Cable", "Screen_Screw_4"),
                {tuple(sorted(pair)) for pair in collisions(objects)},
            )
            self.assertEqual(
                plate_collisions([cable, film, glass, screw]),
                {"LED_Diffuser_A1", f"{_SCREEN}_Glass", "Plate_Screw_1"},
            )


@NEEDS_BLENDER
class ScreenModuleTest(unittest.TestCase):
    def test_glass_board_and_connectors_fill_their_place_in_the_contract(self) -> None:
        wanted = {name: contract_box(body) for name, body in SCREEN_BODIES.items()}
        with built(off_board_parts()) as objects:
            self.assertEqual(place_faults(objects, wanted), [])
            moved(named(objects, f"{_SCREEN}_18_pin_slot"), (0.0, 0.01, 0.0))
            self.assertEqual(place_faults(objects, wanted), [f"{_SCREEN}_18_pin_slot"])

    def test_the_standoffs_stand_on_the_shims(self) -> None:
        with built(off_board_parts()) as objects:
            for index, post in enumerate(d.SCREEN_POST_POSITIONS_MM, 1):
                standoff = named(objects, f"{_SCREEN}_Standoff_{index}")
                shims = named(objects, f"Screen_Shims_{index}")
                with self.subTest(post=post):
                    x, y, z = box_of(standoff)
                    self.assertAlmostEqual(sum(x) / 2.0, post[0], places=2)
                    self.assertAlmostEqual(sum(y) / 2.0, post[1], places=2)
                    self.assertAlmostEqual(z[1], d.SCREEN_MODULE_BACK_Z_MM, places=3)
                    self.assertAlmostEqual(z[0], box_of(shims)[2][1], places=3)
                    self.assertAlmostEqual(
                        box_of(shims)[2][0], d.SCREEN_POST_TOP_Z_MM, places=3
                    )


# --- Picture on the glass ----------------------------------------------------------

# Pixel size and pitch of the maker's drawing: the picture covers 73.44 x 48.96 mm.
_PIXEL_MM = 0.153


def picture_place(glass: bpy.types.Object, x: float, y: float) -> tuple[float, float]:
    """Picture coordinates, from 0 at the lower left, of one place on the glass."""
    import bpy

    from cad.harness.base.blender import modeling

    mesh = modeling.require_object_data(glass, bpy.types.Mesh)
    front = max(mesh.polygons, key=lambda face: face.center.z)
    layer = mesh.uv_layers.active
    # The mapping is linear, so three corners of the face describe it.
    corners = [
        (
            glass.location + mesh.vertices[mesh.loops[index].vertex_index].co,
            layer.data[index].uv,
        )
        for index in front.loop_indices
    ]
    (p0, uv0), (p1, uv1), (p2, uv2) = (
        corners[0],
        corners[len(corners) // 3],
        corners[2 * len(corners) // 3],
    )
    ax, ay, bx, by = p1.x - p0.x, p1.y - p0.y, p2.x - p0.x, p2.y - p0.y
    area = ax * by - ay * bx
    a = ((x - p0.x) * by - (y - p0.y) * bx) / area
    b = (ax * (y - p0.y) - ay * (x - p0.x)) / area
    u, v = (
        uv0[axis] + a * (uv1[axis] - uv0[axis]) + b * (uv2[axis] - uv0[axis])
        for axis in (0, 1)
    )
    return (u, v)


def picture_faults(glass: bpy.types.Object) -> list[str]:
    """Corners of the picture that lie elsewhere on the glass.

    White sits at -X and looks towards +X, so the top of the menu lies at +X and its left
    side at +Y.
    """
    cx, cy = d.SCREEN_CENTER_MM
    half_length, half_width = 240 * _PIXEL_MM, 160 * _PIXEL_MM
    corners: dict[str, tuple[Point, Point]] = {
        "top left": ((cx + half_length, cy + half_width), (0.0, 1.0)),
        "top right": ((cx + half_length, cy - half_width), (1.0, 1.0)),
        "bottom left": ((cx - half_length, cy + half_width), (0.0, 0.0)),
        "bottom right": ((cx - half_length, cy - half_width), (1.0, 0.0)),
    }
    return [
        name
        for name, (place, wanted) in corners.items()
        if dist(picture_place(glass, *place), wanted) > 0.002
    ]


@NEEDS_BLENDER
class MenuPictureTest(unittest.TestCase):
    def test_white_reads_the_menu_the_right_way_up(self) -> None:
        with built(off_board_parts()) as objects:
            self.assertEqual(picture_faults(named(objects, f"{_SCREEN}_Glass")), [])

    def test_a_mirrored_picture_is_noticed(self) -> None:
        import bpy

        from cad.harness.base.blender import modeling

        with built(off_board_parts()) as objects:
            glass = named(objects, f"{_SCREEN}_Glass")
            layer = modeling.require_object_data(glass, bpy.types.Mesh).uv_layers.active
            for entry in layer.data:
                entry.uv[0] = 1.0 - entry.uv[0]
            self.assertEqual(len(picture_faults(glass)), 4)

    def test_the_picture_is_a_firmware_screenshot_kept_in_the_file(self) -> None:
        """A packed picture is still there when the file is opened elsewhere."""
        import bpy

        from cad.harness.base.blender import modeling

        with built(off_board_parts()) as objects:
            glass = named(objects, f"{_SCREEN}_Glass")
            mesh = modeling.require_object_data(glass, bpy.types.Mesh)
            nodes = mesh.materials[0].node_tree.nodes
            images = [
                node.image
                for node in nodes
                if isinstance(node, bpy.types.ShaderNodeTexImage)
            ]
            self.assertEqual(len(images), 1)
            image = images[0]
            assert image is not None
            self.assertIsNotNone(image.packed_file)
            self.assertEqual(image.filepath, "//main-menu.png")
            self.assertEqual(tuple(image.size), (320, 480))
            pixels = cast(Iterable[float], image.pixels)
            self.assertGreater(max(list(pixels)[:-1:4]), 0.2)


# --- Raspberry Pi ---------------------------------------------------------------


@NEEDS_BLENDER
class HostBoardTest(unittest.TestCase):
    def test_the_kit_holds_a_pi_3b(self) -> None:
        self.assertEqual(HostBoard().model.name, "Raspberry Pi 3 Model B")

    def test_every_supported_pi_fills_its_place_and_clears_the_other_parts(
        self,
    ) -> None:
        for model in d.PI_MODELS:
            with (
                self.subTest(model=model.name),
                built(off_board_parts(model)) as objects,
            ):
                pi = "Proxy_Host_Board"
                wanted = {
                    f"{pi}_{box.name.replace(' ', '_')}": (
                        *_span_pair(d.pi_on_board_rect(box, model)),
                        d.pi_on_board_z(box),
                    )
                    for box in (*model.parts, model.card)
                }
                self.assertEqual(place_faults(objects, wanted), [])
                board = box_of(named(objects, pi))
                self.assertAlmostEqual(board[2][1], d.PI_TOP_FACE_Z_MM, places=3)
                self.assertEqual(collisions(objects), set())
                self.assertEqual(plate_collisions(objects[pi]), set())

    def test_the_spacers_stand_on_the_mounting_holes(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe

        for model in (d.PI_3B, d.PI_ZERO_2W):
            with (
                self.subTest(model=model.name),
                built(off_board_parts(model)) as objects,
            ):
                probe = MeshProbe(named(objects, "Proxy_Host_Board"))
                for index, (x, y) in enumerate(d.pi_spacer_positions(model), 1):
                    self.assertEqual(probe.section(x, y), ())
                    spacer = box_of(named(objects, f"Pi_Spacer_{index}"))
                    self.assertAlmostEqual(sum(spacer[0]) / 2.0, x, places=2)
                    self.assertAlmostEqual(sum(spacer[1]) / 2.0, y, places=2)
                    self.assertAlmostEqual(spacer[2][1], d.PCB_UNDERSIDE_Z_MM, places=3)
                    self.assertLess(spacer[2][0] - d.PI_TOP_FACE_Z_MM, 0.1)


def _span_pair(rect: d.Rect) -> tuple[Span, Span]:
    return ((rect.x0, rect.x1), (rect.y0, rect.y1))


# --- Switch, plug and screws ----------------------------------------------------


@NEEDS_BLENDER
class FrontWallPartsTest(unittest.TestCase):
    def test_the_switch_sits_in_its_opening_with_the_paddle_outside(self) -> None:
        wall = d.CASE_OUTLINE_MM.y0
        with built(off_board_parts()) as objects:
            body = box_of(named(objects, "POWER_SWITCH_Body"))
            self.assertAlmostEqual(body[1][0], wall, places=3)
            for axis, limit in zip((0, 2), d.CASE_ROCKER_APERTURE_MM, strict=True):
                self.assertLess(body[axis][1] - body[axis][0], limit)
            for name in ("Bezel", "Paddle"):
                outside = box_of(named(objects, f"POWER_SWITCH_{name}"))
                self.assertLessEqual(outside[1][1], wall + _ROUNDING_MM)
            reserve = contract_box("rocker lead")
            self.assertTrue(fills(named(objects, "POWER_SWITCH_Lead_Reserve"), reserve))

    def test_the_plug_reaches_through_the_wall_to_the_socket(self) -> None:
        plug = contract_box("USB-C plug")
        with built(off_board_parts()) as objects:
            self.assertTrue(fills(named(objects, "Proxy_Power_Plug"), plug))
        x0, x1 = d.CASE_USB_OPENING_X_MM
        z0, z1 = d.CASE_USB_OPENING_Z_MM
        self.assertGreater(plug[0][0], x0)
        self.assertLess(plug[0][1], x1)
        self.assertGreater(plug[2][0], z0)
        self.assertLess(plug[2][1], z1)


def screw_stack_faults(objects: Built) -> list[str]:
    """Screws that do not bear on what they hold or do not reach into their insert."""
    faults: list[str] = []
    for kind, bearing, upwards in (
        ("Board", d.PCB_TOP_Z_MM + 0.8, True),
        ("Plate", d.TILE_PLATE_UNDERSIDE_Z_MM + d.TILE_PLATE_SCREW_SEAT_MM, True),
        ("Hatch", -d.CASE_HATCH_COVER_THICKNESS_MM, False),
    ):
        count = sum(part.name.startswith(f"{kind}_Screw_") for part in every(objects))
        for index in range(1, count + 1):
            low, high = box_of(named(objects, f"{kind}_Screw_{index}"))[2]
            insert = box_of(named(objects, f"{kind}_Insert_{index}"))[2]
            tip = low if upwards else high
            if abs(abs(bearing - tip) - 8.0) > _ROUNDING_MM:
                faults.append(f"{kind} {index}: the head does not bear")
            held = min(high, insert[1]) - max(low, insert[0])
            # M3 in brass wants at least its own diameter of thread.
            if held < 3.0:
                faults.append(f"{kind} {index}: {held:.1f} mm of thread")
    return faults


@NEEDS_BLENDER
class FastenerTest(unittest.TestCase):
    def test_every_screw_bears_and_holds(self) -> None:
        parts = (BoardFasteners(), PlateFasteners(), HatchFasteners())
        with built(parts) as objects:
            self.assertEqual(screw_stack_faults(objects), [])
            moved(named(objects, "Board_Screw_3"), (0.0, 0.0, 0.2))
            moved(named(objects, "Hatch_Insert_1"), (0.0, 0.0, 5.0))
            self.assertEqual(
                screw_stack_faults(objects),
                [
                    "Board 3: the head does not bear",
                    "Hatch 1: 1.0 mm of thread",
                ],
            )

    def test_plate_screws_end_below_the_surface(self) -> None:
        with built([PlateFasteners()]) as objects:
            tops = [
                box_of(part)[2][1]
                for part in every(objects)
                if part.name.startswith("Plate_Screw_")
            ]
        self.assertEqual(len(tops), 12)
        self.assertLess(max(tops), d.CASE_HEIGHT_MM)
        self.assertGreater(min(tops), d.CASE_HEIGHT_MM - 0.1)

    def test_the_board_stands_on_its_feet(self) -> None:
        with built(off_board_parts()) as objects:
            lowest = {base_name(part): box_of(part)[2][0] for part in every(objects)}
        feet = {z for name, z in lowest.items() if name.startswith("Rubber_Foot")}
        self.assertEqual(len(feet), 1)
        others = [z for n, z in lowest.items() if not n.startswith("Rubber_Foot")]
        self.assertLess(feet.pop(), min(others) - 1.0)


if __name__ == "__main__":
    unittest.main()
