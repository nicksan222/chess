"""Bodies of the bought parts, at their contract places, stay clear of the printed case.

The bodies come from the shared collision model, which compares numbers. Here the same
bodies meet the real mesh. They are the largest sizes the makers allow; this is no proof
that a print fits.
"""

from __future__ import annotations

import sys
import unittest
from typing import TYPE_CHECKING, ClassVar

from cad.components.printable.board_case import BoardCase
from shared import dimensions as shared
from shared.components.pcb_screw import (
    PCB_SCREW_LENGTH_MM,
    PCB_SCREW_THREAD_DIAMETER_MM,
)
from shared.components.pcb_washer import PCB_WASHER_THICKNESS_MM
from shared.components.plate_screw import PLATE_SCREW_LENGTH_MM
from shared.components.power_switch import ROCKER_BODY_MM
from shared.components.touchscreen import TOUCHSCREEN_CIRCUIT_BOARD
from shared.dimensions import Circle, Rect, Shape
from shared.dimensions.layout_bodies import (
    CONTRACT,
    Body,
    BodyKind,
    fixed_bodies,
    pi_bodies,
)
from shared.dimensions.shapes import Span, outline

if TYPE_CHECKING:
    from cad.board.tests.blender.part_probe import PartProbe

# A shape seen from above and its height range.
Space = tuple[Shape, Span]

# Every free body keeps at least this much air on all sides.
AIR_MM = 0.5
# The rocker sits in a snap fit, with less play than the free parts: 0.3 mm on its left and
# right and 0.05 mm above and below.
ROCKER_AIR_MM = (0.29, 0.04)
# Lifts a resting part off its seat, which it touches on purpose.
SEATED_MM = 0.01
# The module's own circuit board, which lies on the four posts.
SCREEN_BOARD = f"screen {TOUCHSCREEN_CIRCUIT_BOARD.name}"
# The board maker's tolerance on the outline.
BOARD_TOLERANCE_MM = 0.1


def grown(shape: Shape, margin: float) -> Shape:
    """A shape with air around it."""
    if isinstance(shape, Rect):
        return shape.grown(margin)
    return Circle(shape.x, shape.y, shape.radius + margin)


def circuit_board() -> dict[str, Space]:
    """Our circuit board as four strips around the opening that the screen posts fill."""
    margin = BOARD_TOLERANCE_MM + AIR_MM
    outer = shared.PCB_OUTLINE_MM.grown(margin)
    opening = shared.PCB_SCREEN_OPENING_MM.grown(-margin)
    strips = {
        "behind": Rect(outer.x0, outer.x1, opening.y1, outer.y1),
        "in front of": Rect(outer.x0, outer.x1, outer.y0, opening.y0),
        "left of": Rect(outer.x0, opening.x0, opening.y0, opening.y1),
        "right of": Rect(opening.x1, outer.x1, opening.y0, opening.y1),
    }
    z_mm = (shared.PCB_UNDERSIDE_Z_MM + SEATED_MM, shared.PCB_TOP_Z_MM)
    return {f"PCB {place} the screen": (strip, z_mm) for place, strip in strips.items()}


def seated_parts() -> dict[str, Space]:
    """Parts that rest on the case: free at the sides, touching underneath."""
    low, high = shared.screen_on_board_z(TOUCHSCREEN_CIRCUIT_BOARD)
    return {
        SCREEN_BOARD: (
            shared.screen_on_board_rect(TOUCHSCREEN_CIRCUIT_BOARD).grown(AIR_MM),
            (low + SEATED_MM, high + AIR_MM),
        ),
        **circuit_board(),
        "plate": (
            shared.TILE_PLATE_OUTLINE_MM.grown(AIR_MM),
            (shared.TILE_PLATE_UNDERSIDE_Z_MM + SEATED_MM, shared.CASE_HEIGHT_MM),
        ),
        "hatch cover": (
            shared.CASE_HATCH_COVER_MM,
            (-shared.CASE_HATCH_COVER_THICKNESS_MM, -SEATED_MM),
        ),
    }


def rocker_body() -> Space:
    """The switch body, from the outer face of the wall through its aperture."""
    width, height, depth = ROCKER_BODY_MM
    centre_z = shared.CASE_ROCKER_APERTURE_CENTER_Z_MM
    front = shared.CASE_OUTLINE_MM.y0
    half_width = width / 2.0 + ROCKER_AIR_MM[0]
    half_height = height / 2.0 + ROCKER_AIR_MM[1]
    centre_x = shared.CASE_ROCKER_APERTURE_CENTER_X_MM
    return (
        Rect(centre_x - half_width, centre_x + half_width, front, front + depth),
        (centre_z - half_height, centre_z + half_height),
    )


def free_bodies() -> dict[str, Space]:
    """The screen, and whatever reaches below the board top, for all six Pi models."""
    bodies: tuple[Body, ...] = (
        *fixed_bodies(CONTRACT),
        *(body for model in shared.PI_MODELS for body in pi_bodies(model)),
    )
    return {
        body.name: (
            grown(body.shape, AIR_MM),
            (body.z_mm[0] - AIR_MM, body.z_mm[1] + AIR_MM),
        )
        for body in bodies
        # The model's rocker fills the whole aperture; `rocker_body` has the real one.
        if body.kind not in (BodyKind.CASE, BodyKind.ROCKER)
        and body.name != SCREEN_BOARD
        and (body.kind is BodyKind.SCREEN or body.z_mm[0] < shared.PCB_TOP_Z_MM)
    }


def screws() -> dict[str, Space]:
    """Every screw shank."""
    board_seat = shared.PCB_TOP_Z_MM + PCB_WASHER_THICKNESS_MM
    plate_seat = shared.TILE_PLATE_UNDERSIDE_Z_MM + shared.TILE_PLATE_SCREW_SEAT_MM
    hatch_seat = -shared.CASE_HATCH_COVER_THICKNESS_MM
    screen_seat = shared.screen_on_board_z(TOUCHSCREEN_CIRCUIT_BOARD)[1]
    groups = (
        (
            "board",
            shared.PCB_SUPPORT_POSITIONS_MM,
            (board_seat - PCB_SCREW_LENGTH_MM, board_seat),
        ),
        (
            "plate",
            shared.TILE_PLATE_SCREW_POSITIONS_MM,
            (plate_seat - PLATE_SCREW_LENGTH_MM, plate_seat),
        ),
        (
            "hatch",
            shared.CASE_HATCH_SCREW_POSITIONS_MM,
            (hatch_seat, hatch_seat + PLATE_SCREW_LENGTH_MM),
        ),
        (
            "screen",
            shared.SCREEN_POST_POSITIONS_MM,
            (screen_seat - PLATE_SCREW_LENGTH_MM, screen_seat),
        ),
    )
    radius = PCB_SCREW_THREAD_DIAMETER_MM / 2.0
    return {
        f"{name} shank ({x:g}, {y:g})": (Circle(x, y, radius), z_mm)
        for name, points, z_mm in groups
        for x, y in points
    }


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class CaseFitTest(unittest.TestCase):
    case: ClassVar[PartProbe]

    @classmethod
    def setUpClass(cls) -> None:
        from cad.board.tests.blender.part_probe import PartProbe, printed_part

        cls.case = PartProbe(printed_part(BoardCase()))

    def _touching(self, probe: PartProbe, spaces: dict[str, Space]) -> list[str]:
        from cad.harness.base.blender.modeling import Prism

        return [
            name
            for name, (shape, z_mm) in spaces.items()
            if probe.touches(Prism(shape, z_mm))
        ]

    def test_every_bought_part_stays_clear_of_the_case(self) -> None:
        spaces = {
            **seated_parts(),
            "rocker body": rocker_body(),
            **free_bodies(),
            **screws(),
        }
        self.assertGreater(len(spaces), 100)
        self.assertEqual(self._touching(self.case, spaces), [])

    def test_a_lump_in_the_place_of_a_part_is_noticed(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        free = free_bodies()
        pi = shared.PI_REFERENCE_MODEL.name
        parts = {
            **seated_parts(),
            "rocker body": rocker_body(),
            **{
                name: free[name]
                for name in (
                    "USB-C plug",
                    "ribbon slack",
                    "ribbon plug at the screen",
                    "ribbon plug at J5",
                    "screen pin header",
                    f"{pi} board and underside",
                    f"{pi} card",
                )
            },
        }
        for name, (shape, (low, high)) in parts.items():
            column = Prism(
                Circle(*outline(shape).centre_mm, 0.5), (low - 1.0, high + 1.0)
            )
            with self.subTest(part=name), self.case.with_lump(column) as broken:
                self.assertEqual(
                    self._touching(broken, {name: (shape, (low, high))}), [name]
                )

    def test_a_body_buried_in_a_wall_is_noticed(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        x = (shared.CASE_OUTLINE_MM.x1 + shared.CASE_CAVITY_OUTLINE_MM.x1) / 2.0
        for z_mm, buried in (((8.0, 9.0), True), ((40.0, 41.0), False)):
            with self.subTest(z_mm=z_mm):
                body = Prism(Circle(x, 100.0, 1.0), z_mm)
                self.assertEqual(self.case.touches(body), buried)
