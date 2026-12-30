"""The parts beside the circuit board: right size, right place, room to spare.

Each check returns the faults it finds. It wants none on the generated parts and is then
shown a moved, wrong or missing part, which it must report.
"""

from __future__ import annotations

import sys
import unittest
from collections import defaultdict
from collections.abc import Generator, Iterable, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from math import dist
from typing import TYPE_CHECKING, cast

from cad.components.electronics.fasteners import PlateFasteners
from cad.components.electronics.host_board import HostBoard
from cad.components.electronics.off_board import off_board_parts
from cad.components.printable.board_case import FOOT_MARK_DEPTH_MM
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.components import PI_SPACER_SCREW, TOUCHSCREEN
from shared.components.pcb_screw import (
    PCB_SCREW_LENGTH_MM,
    PCB_SCREW_THREAD_DIAMETER_MM,
)
from shared.components.pcb_washer import PCB_WASHER_THICKNESS_MM
from shared.components.pi_spacer_screw import PI_SPACER_SCREW_HEAD_HEIGHT_MM
from shared.components.plate_screw import (
    PLATE_SCREW_HEAD_HEIGHT_MM,
    PLATE_SCREW_LENGTH_MM,
)
from shared.components.rubber_foot import RUBBER_FOOT_HEIGHT_MM
from shared.components.touchscreen import (
    TOUCHSCREEN_CIRCUIT_BOARD,
    TOUCHSCREEN_PICTURE_SIZE_MM,
)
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
        objects = {part.reference: part.build(collection, collection) for part in parts}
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
_RIBBON = "Proxy_Display_Ribbon"
SCREEN_BODIES = {
    _SCREEN: "screen circuit board",
    f"{_SCREEN}_glass": "screen glass",
    f"{_SCREEN}_panel": "screen panel",
    f"{_SCREEN}_pin_header": "screen pin header",
    f"{_SCREEN}_touch_cable": "screen touch cable",
    f"{_SCREEN}_panel_cable": "screen panel cable",
    f"{_SCREEN}_backlight_cable": "screen backlight cable",
    f"{_SCREEN}_SD_card_socket": "screen SD card socket",
    f"{_SCREEN}_flat_cable_socket": "screen flat cable socket",
    f"{_SCREEN}_touch_cable_socket": "screen touch cable socket",
    f"{_SCREEN}_small_parts": "screen small parts",
    f"{_RIBBON}_Plug_At_Screen": "ribbon plug at the screen",
    f"{_RIBBON}_Plug_At_Board": "ribbon plug at J5",
}


def place_faults(objects: Built, wanted: Mapping[str, Box]) -> list[str]:
    return [
        name for name, box in wanted.items() if not fills(named(objects, name), box)
    ]


# --- Collisions ----------------------------------------------------------------------


def collisions(objects: Built) -> set[tuple[str, str]]:
    """Pairs of parts that share space without a declared joint."""
    from cad.harness.base.blender.fit import seated_fit

    return {
        (overlap.first.split(".")[0], overlap.second.split(".")[0])
        for overlap in seated_fit(every(objects)).collisions
    }


def plate_collisions(parts: Iterable[bpy.types.Object]) -> set[str]:
    """Those parts that share space with the printed plate."""
    import bpy

    from cad.harness.base.blender.fit import seated_fit

    plate = bpy.data.objects["Printable_Tile_Plate"]
    return {
        name.split(".")[0]
        for overlap in seated_fit((plate, *parts)).collisions
        for name in (overlap.first, overlap.second)
        if plate.name in {overlap.first, overlap.second} and name != plate.name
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
            parts = MeshParts(named(objects, f"{_SCREEN}_glass"))
            bmesh.ops.reverse_faces(parts.bm, faces=parts.faces)
            parts.save()
            self.assertEqual(
                set(solid_faults(objects)),
                {f"{_SCREEN}: open", f"{_SCREEN}_glass: inside out"},
            )

    def test_there_are_as_many_loose_parts_as_the_kit_buys(self) -> None:
        kinds = {
            "PCB_SCREW": ("Board_Screw",),
            "PCB_WASHER": ("Board_Washer",),
            "PLATE_SCREW": ("Plate_Screw", "Hatch_Screw", "Screen_Screw"),
            "THREADED_INSERT": (
                "Board_Insert",
                "Screen_Insert",
                "Plate_Insert",
                "Hatch_Insert",
            ),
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
            wires = named(objects, _RIBBON)
            film = named(objects, "LED_Diffuser_A1")
            glass = named(objects, f"{_SCREEN}_glass")
            cable = named(objects, f"{_SCREEN}_panel_cable")
            screw = named(objects, "Plate_Screw_1")
            insert = named(objects, "Plate_Insert_2")
            # Against the back of the screen, up to the roof of its hollow, into a pocket
            # wall, over the edge, across the slot, out of its hole.
            moved(wires, (0.0, 0.0, 1.5))
            moved(cable, (0.0, 0.0, 0.25))
            moved(film, (0.0, 0.3, 0.0))
            moved(glass, (0.7, 0.0, 0.0))
            moved(screw, (1.0, 0.0, 0.0))
            moved(insert, (0.0, 0.0, 0.5))
            self.assertIn(
                (f"{_SCREEN}_small_parts", _RIBBON),
                {tuple(sorted(pair)) for pair in collisions(objects)},
            )
            self.assertEqual(
                plate_collisions([wires, cable, film, glass, screw, insert]),
                {
                    f"{_SCREEN}_panel_cable",
                    "LED_Diffuser_A1",
                    f"{_SCREEN}_glass",
                    "Plate_Screw_1",
                    "Plate_Insert_2",
                },
            )


@NEEDS_BLENDER
class ScreenModuleTest(unittest.TestCase):
    def test_every_part_and_both_plugs_fill_their_place_in_the_contract(self) -> None:
        wanted = {name: contract_box(body) for name, body in SCREEN_BODIES.items()}
        with built(off_board_parts()) as objects:
            self.assertEqual(place_faults(objects, wanted), [])
            moved(named(objects, f"{_SCREEN}_pin_header"), (0.0, 0.01, 0.0))
            self.assertEqual(place_faults(objects, wanted), [f"{_SCREEN}_pin_header"])

    def test_nothing_of_the_module_is_left_out_of_the_drawing(self) -> None:
        """A part that is only in the contract would be missing in the pictures."""
        drawn = {*SCREEN_BODIES.values(), "screen header joints", "ribbon slack"}
        wanted = {
            body.name
            for body in fixed_bodies(CONTRACT)
            if body.name.startswith(("screen ", "ribbon "))
            and not body.name.startswith(("screen screw", "screen post"))
        }
        self.assertEqual(drawn, wanted)

    def test_the_pins_reach_from_their_joints_into_the_plug(self) -> None:
        """Pin 1 is the one at the rear edge, and the module ends with the pins."""
        joints = contract_box("screen header joints")
        plug = contract_box("ribbon plug at the screen")
        lowest = d.SCREEN_GLASS_FRONT_Z_MM - TOUCHSCREEN.require_body_mm()[2]
        with built(off_board_parts()) as objects:
            pins = [
                box_of(named(objects, f"{_SCREEN}_pin_{number}"))
                for number in range(1, 15)
            ]
        for axis in (0, 1):
            self.assertAlmostEqual(
                min(pin[axis][0] for pin in pins), joints[axis][0], delta=0.02
            )
            self.assertAlmostEqual(
                max(pin[axis][1] for pin in pins), joints[axis][1], delta=0.02
            )
        self.assertAlmostEqual(_middle(pins[0])[1], -183.49, places=3)
        self.assertAlmostEqual(_middle(pins[-1])[1], -216.51, places=3)
        for pin in pins:
            self.assertAlmostEqual(pin[2][0], lowest, places=3)
            self.assertAlmostEqual(pin[2][1], joints[2][1], places=3)
        # The rest of the pin is inside the plug, and does not reach its other end.
        self.assertGreater(plug[2][1] - lowest, 5.0)
        self.assertGreater(lowest - plug[2][0], 5.0)

    def test_a_screw_passes_every_hole_of_the_module_and_ends_in_its_post(self) -> None:
        from cad.board.tests.blender.mesh_probe import MeshProbe

        thread = PCB_SCREW_THREAD_DIAMETER_MM / 2.0
        with built(off_board_parts()) as objects:
            probe = MeshProbe(named(objects, _SCREEN))
            for index, (x, y) in enumerate(d.SCREEN_POST_POSITIONS_MM, 1):
                with self.subTest(post=(x, y)):
                    self.assertEqual(
                        _middle(box_of(named(objects, f"Screen_Screw_{index}"))), (x, y)
                    )
                    for dx, dy in (
                        (0.0, 0.0),
                        (thread, 0.0),
                        (-thread, 0.0),
                        (0.0, thread),
                        (0.0, -thread),
                    ):
                        self.assertEqual(probe.section(x + dx, y + dy), ())
                    insert = box_of(named(objects, f"Screen_Insert_{index}"))
                    self.assertAlmostEqual(
                        insert[2][1], d.SCREEN_POST_TOP_Z_MM, places=3
                    )


@NEEDS_BLENDER
class RibbonTest(unittest.TestCase):
    def test_the_wires_join_both_plugs_inside_their_reserve(self) -> None:
        with built(off_board_parts()) as objects:
            wires = box_of(named(objects, _RIBBON))
            at_screen = box_of(named(objects, f"{_RIBBON}_Plug_At_Screen"))
            at_board = box_of(named(objects, f"{_RIBBON}_Plug_At_Board"))
        for (low, high), (first, last) in zip(
            wires, contract_box("ribbon slack"), strict=True
        ):
            self.assertGreaterEqual(low, first - _ROUNDING_MM)
            self.assertLessEqual(high, last + _ROUNDING_MM)
        self.assertAlmostEqual(wires[0][1], at_board[0][0], places=3)
        self.assertLess(wires[0][0], _middle(at_screen)[0])
        # As wide as the row of pins, and no wider than the plugs.
        for plug in (at_screen, at_board):
            self.assertGreater(wires[1][0], plug[1][0])
            self.assertLess(wires[1][1], plug[1][1])
        self.assertGreater(wires[1][1] - wires[1][0], 13 * 2.54)


# --- Picture on the glass ----------------------------------------------------------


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
    cx, cy = d.SCREEN_PICTURE_CENTRE_MM
    half_length, half_width = (side / 2.0 for side in TOUCHSCREEN_PICTURE_SIZE_MM)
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
            glass = named(objects, f"{_SCREEN}_glass")
            self.assertEqual(picture_faults(glass), [])
            # In the middle of the module, where the picture of this screen is not.
            moved(
                glass, (d.SCREEN_CENTER_MM[0] - d.SCREEN_PICTURE_CENTRE_MM[0], 0.0, 0.0)
            )
            self.assertEqual(len(picture_faults(glass)), 4)

    def test_the_picture_lies_inside_the_glass(self) -> None:
        """Nearer to the end without pins, where the glass has the smaller black edge."""
        glass, (cx, cy) = d.SCREEN_GLASS_MM, d.SCREEN_PICTURE_CENTRE_MM
        picture = d.Rect.centred((cx, cy), TOUCHSCREEN_PICTURE_SIZE_MM)
        self.assertAlmostEqual(picture.x0 - glass.x0, 8.41)
        self.assertAlmostEqual(glass.x1 - picture.x1, 3.11)
        self.assertAlmostEqual(picture.y0 - glass.y0, glass.y1 - picture.y1)

    def test_a_mirrored_picture_is_noticed(self) -> None:
        import bpy

        from cad.harness.base.blender import modeling

        with built(off_board_parts()) as objects:
            glass = named(objects, f"{_SCREEN}_glass")
            layer = modeling.require_object_data(glass, bpy.types.Mesh).uv_layers.active
            for entry in layer.data:
                entry.uv[0] = 1.0 - entry.uv[0]
            self.assertEqual(len(picture_faults(glass)), 4)

    def test_the_picture_is_a_firmware_screenshot_kept_in_the_file(self) -> None:
        """A packed picture is still there when the file is opened elsewhere."""
        import bpy

        from cad.harness.base.blender import modeling

        with built(off_board_parts()) as objects:
            glass = named(objects, f"{_SCREEN}_glass")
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
    def test_the_kit_holds_a_pi_4b(self) -> None:
        self.assertEqual(HostBoard().model.name, "Raspberry Pi 4 Model B")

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


@dataclass(frozen=True, slots=True)
class Joint:
    """One kind of screw, what its head bears on and the thread that it goes into."""

    screw: str
    nut: str
    bearing_z: float
    length_mm: float
    # The least thread that holds: one diameter of the screw in brass.
    least_mm: float
    from_below: bool = False


_M3_THREAD_MM, _M2_5_THREAD_MM = PCB_SCREW_THREAD_DIAMETER_MM, 2.5
_PI_SCREW_MM = PI_SPACER_SCREW.require_body_mm()[2] - PI_SPACER_SCREW_HEAD_HEIGHT_MM
JOINTS = (
    Joint(
        "Board_Screw",
        "Board_Insert",
        d.PCB_TOP_Z_MM + PCB_WASHER_THICKNESS_MM,
        PCB_SCREW_LENGTH_MM,
        _M3_THREAD_MM,
    ),
    Joint(
        "Plate_Screw",
        "Plate_Insert",
        d.TILE_PLATE_UNDERSIDE_Z_MM + d.TILE_PLATE_SCREW_SEAT_MM,
        PLATE_SCREW_LENGTH_MM,
        _M3_THREAD_MM,
    ),
    Joint(
        "Hatch_Screw",
        "Hatch_Insert",
        -d.CASE_HATCH_COVER_THICKNESS_MM,
        PLATE_SCREW_LENGTH_MM,
        _M3_THREAD_MM,
        from_below=True,
    ),
    Joint(
        "Screen_Screw",
        "Screen_Insert",
        d.screen_on_board_z(TOUCHSCREEN_CIRCUIT_BOARD)[1],
        PLATE_SCREW_LENGTH_MM,
        _M3_THREAD_MM,
    ),
    Joint("Pi_Upper_Screw", "Pi_Spacer", d.PCB_TOP_Z_MM, _PI_SCREW_MM, _M2_5_THREAD_MM),
    Joint(
        "Pi_Lower_Screw",
        "Pi_Spacer",
        d.PI_TOP_FACE_Z_MM - d.PI_BOARD_THICKNESS_MM,
        _PI_SCREW_MM,
        _M2_5_THREAD_MM,
        from_below=True,
    ),
)


def numbered(objects: Built, kind: str) -> list[bpy.types.Object]:
    """All parts of one kind, such as `Pi_Spacer_1` and the ones after it."""
    return [p for p in every(objects) if base_name(p).rpartition("_")[0] == kind]


def screw_faults(objects: Built) -> list[str]:
    """Screws that do not bear on what they hold or do not sit well in their thread."""
    faults: list[str] = []
    in_nut: dict[str, list[Span]] = defaultdict(list)
    for joint in JOINTS:
        for part in numbered(objects, joint.screw):
            name = base_name(part)
            nut = f"{joint.nut}_{name.rpartition('_')[2]}"
            screw, thread = box_of(part), box_of(named(objects, nut))
            low, high = screw[2]
            tip = high if joint.from_below else low
            if abs(abs(joint.bearing_z - tip) - joint.length_mm) > _ROUNDING_MM:
                faults.append(f"{name}: the head does not bear")
            if dist(_middle(screw), _middle(thread)) > _ROUNDING_MM:
                faults.append(f"{name}: beside its thread")
            shank = sorted((joint.bearing_z, tip))
            held = (max(shank[0], thread[2][0]), min(shank[1], thread[2][1]))
            if held[1] - held[0] < joint.least_mm:
                faults.append(f"{name}: {held[1] - held[0]:.1f} mm of thread")
            in_nut[nut].append(held)
            # An insert is open below and its hole is deeper; the case is checked for that.
            if (
                not joint.nut.endswith("Insert")
                and not thread[2][0] < tip < thread[2][1]
            ):
                faults.append(f"{name}: comes out of {nut}")
    for nut, spans in in_nut.items():
        if len(spans) > 1 and max(s[0] for s in spans) < min(s[1] for s in spans):
            faults.append(f"{nut}: its screws meet")
    return faults


def _middle(box: Box) -> Point:
    return (sum(box[0]) / 2.0, sum(box[1]) / 2.0)


@NEEDS_BLENDER
class FastenerTest(unittest.TestCase):
    def test_every_screw_bears_and_holds(self) -> None:
        with built(off_board_parts()) as objects:
            for joint in JOINTS:
                self.assertGreaterEqual(len(numbered(objects, joint.screw)), 2)
            self.assertEqual(screw_faults(objects), [])
            for name, by in (
                ("Board_Screw_3", (0.0, 0.0, 0.2)),
                ("Hatch_Insert_1", (0.0, 0.0, 5.0)),
                ("Plate_Insert_2", (0.0, 0.5, 0.0)),
                ("Screen_Insert_4", (0.0, 0.0, -4.0)),
                ("Pi_Spacer_1", (0.0, 0.0, -2.15)),
            ):
                moved(named(objects, name), by)
            self.assertEqual(
                screw_faults(objects),
                [
                    "Board_Screw_3: the head does not bear",
                    "Plate_Screw_2: beside its thread",
                    "Hatch_Screw_1: 1.0 mm of thread",
                    "Screen_Screw_4: 2.4 mm of thread",
                    "Pi_Upper_Screw_1: 2.3 mm of thread",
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
        # The heads under the hatch cover hang lowest. The feet stick in their marks.
        hanging = d.CASE_HATCH_COVER_THICKNESS_MM + PLATE_SCREW_HEAD_HEIGHT_MM
        room = RUBBER_FOOT_HEIGHT_MM - FOOT_MARK_DEPTH_MM - hanging
        self.assertAlmostEqual(min(others) - feet.pop(), room, places=3)
        self.assertGreater(room, 0.9)


if __name__ == "__main__":
    unittest.main()
