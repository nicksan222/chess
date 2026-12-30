"""What takes up space in the assembled board, as flat shapes with heights.

Role: the input of `layout_model.py`. `Layout` gathers the contract values that can make
two parts collide, so a test can change one of them; `fixed_bodies` and `pi_bodies` turn
them into rectangles and circles with a height range. Bought parts use the largest size
their maker allows.

The bypass capacitors of the LEDs and expanders and the resistors in the LED chain are
missing: `hardware/pcb` decides their places, so this model cannot judge them.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum, auto

from shared.components import CAP_100N, HALL_SENSOR, TCA9554, ComponentSpec
from shared.components.cap_470u import CAP_470U_TAILS_MM
from shared.components.display_connector import (
    DISPLAY_CONNECTOR_HOLES_X_MM,
    DISPLAY_CONNECTOR_TAILS_MM,
)
from shared.components.display_ribbon import DISPLAY_RIBBON_HOUSING_MM
from shared.components.pcb_screw import PCB_SCREW_HEAD_HEIGHT_MM
from shared.components.pcb_washer import PCB_WASHER_THICKNESS_MM
from shared.components.pi_socket import PI_SOCKET_TAILS_MM
from shared.components.pi_spacer import PI_SPACER_OUTER_DIAMETER_MM
from shared.components.pi_spacer_screw import (
    PI_SPACER_SCREW_HEAD_DIAMETER_MM,
    PI_SPACER_SCREW_HEAD_HEIGHT_MM,
)
from shared.components.plate_screw import (
    PLATE_SCREW_HEAD_DIAMETER_MM,
    PLATE_SCREW_HEAD_HEIGHT_MM,
)
from shared.components.power_supply import USB_C_PLUG_BODY_MM
from shared.components.power_switch import ROCKER_BODY_MM
from shared.components.rocker_header import ROCKER_HEADER_TAILS_MM
from shared.components.touchscreen import (
    TOUCHSCREEN_CIRCUIT_BOARD,
    TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM,
    TOUCHSCREEN_GLASS,
    TOUCHSCREEN_HEADER,
    TOUCHSCREEN_HEADER_JOINTS,
    TOUCHSCREEN_HOLES_MM,
    TOUCHSCREEN_PANEL,
    TOUCHSCREEN_PANEL_CABLES,
    TOUCHSCREEN_REAR_PARTS,
    TOUCHSCREEN_TOUCH_FLEX,
)
from shared.components.usb_c_receptacle import USB_C_TAILS_MM, USB_C_TAILS_OFFSET_MM
from shared.electronics.references import ComponentReference

from .board import (
    BOARD_SQUARES,
    EXPANDER_POSITIONS_BY_BANK_MM,
    HALL_BYPASS_OFFSET_MM,
    LED_PACKAGE_MAX_SIZE_MM,
    PCB_OUTLINE_MM,
)
from .case import (
    CASE_CARD_LEDGE_CUT_MM,
    CASE_CARD_POCKET_Z_MM,
    CASE_CAVITY_OUTLINE_MM,
    CASE_FINGER_NOTCHES_MM,
    CASE_FOOT_POSITIONS_MM,
    CASE_HATCH_COVER_MM,
    CASE_HATCH_OPENING_MM,
    CASE_HATCH_SCREW_POSITIONS_MM,
    CASE_OUTLET_SLOT_Z_MM,
    CASE_OUTLET_SLOTS_X_MM,
    CASE_OUTLINE_MM,
    CASE_ROCKER_APERTURE_CENTER_X_MM,
    CASE_ROCKER_APERTURE_CENTER_Z_MM,
    CASE_ROCKER_APERTURE_MM,
    CASE_ROCKER_BAY_DEPTH_MM,
    CASE_ROCKER_BODY_DEPTH_MM,
    CASE_ROCKER_PANEL_THICKNESS_MM,
    CASE_ROCKER_POCKET_Z_MM,
    CASE_USB_OPENING_X_MM,
    CASE_USB_OPENING_Z_MM,
    CASE_VENTS_MM,
    PCB_POCKET_OUTLINE_MM,
    PCB_SUPPORT_BOSS_DIAMETER_MM,
    PCB_SUPPORT_POSITIONS_MM,
    PCB_WASHER_REACH_MM,
)
from .raspberry_pi import (
    PCB_PI_OPENING_MM,
    PI_TOP_FACE_Z_MM,
    PiModel,
    pi_on_board_rect,
    pi_on_board_z,
    pi_spacer_positions,
)
from .screen import (
    PCB_SCREEN_OPENING_MM,
    SCREEN_CABLE_RESERVE_MM,
    SCREEN_CABLE_RESERVE_Z_MM,
    SCREEN_MODULE_BACK_Z_MM,
    SCREEN_POST_BASE_DIAMETER_MM,
    SCREEN_POST_BASE_TOP_Z_MM,
    SCREEN_POST_DIAMETER_MM,
    SCREEN_POST_POSITIONS_MM,
    SCREEN_POST_TOP_Z_MM,
    screen_on_board_rect,
    screen_on_board_xy,
    screen_on_board_z,
)
from .shapes import Circle, Point, Rect, Shape, Span, outline, turned
from .stack import CASE_FLOOR_MM, PCB_TOP_Z_MM, PCB_UNDERSIDE_Z_MM
from .strip import (
    FIDUCIAL_MASK_OPENING_MM,
    FIDUCIAL_POSITIONS_MM,
    STRIP_PLACEMENTS,
    TEST_PAD_DIAMETER_MM,
    TEST_PAD_POSITIONS_MM,
    UART_PAD_DIAMETER_MM,
    UART_PAD_PITCH_MM,
    BoardPlacement,
)
from .tile_plate import (
    TILE_PLATE_OUTLINE_MM,
    TILE_PLATE_PI_RELIEF_DEPTH_MM,
    TILE_PLATE_PI_RELIEF_MM,
    TILE_PLATE_SCREEN_OPENING_MM,
    TILE_PLATE_SCREEN_POCKETS_MM,
    TILE_PLATE_SCREW_POSITIONS_MM,
)

# Bare copper has no height of its own; this much stands for its solder.
_PAD_HEIGHT_MM = 0.05


class BodyKind(Enum):
    """What a body is, which decides how far others must stay away."""

    BOARD_PART = auto()
    SENSOR_CELL = auto()
    SCREW_HEAD = auto()
    CASE = auto()
    SCREEN = auto()
    CABLE = auto()
    PI = auto()
    CARD = auto()
    SPACER = auto()
    ROCKER = auto()
    ROCKER_LEAD = auto()
    PLUG = auto()


class Joint(Enum):
    """Places where two bodies meet on purpose."""

    CASE = auto()  # Bosses and posts grow from the same floor.
    SCREEN = auto()  # One bought module.
    SCREEN_MOUNTING = auto()  # Its circuit board between the posts and the screw heads.
    RIBBON = auto()  # Ribbon on the module's pins and on those of our board.
    PI = auto()  # One bought computer.
    PI_HEADER = auto()  # Socket on the board, pins on the Pi.
    PI_MOUNTING = auto()  # Spacers on the Pi's own mounting holes.
    ROCKER = auto()  # Lead on the rocker's tabs.
    USB = auto()  # Plug in the socket.


@dataclass(frozen=True, slots=True)
class Body:
    """One solid: a name for the report, a flat shape and a height range."""

    name: str
    kind: BodyKind
    shape: Shape
    z_mm: Span
    joints: frozenset[Joint] = frozenset()

    @property
    def outline(self) -> Rect:
        """The rectangle around the shape."""
        return outline(self.shape)


@dataclass(frozen=True)
class Layout:
    """The contract values that decide whether everything fits."""

    # Circuit board
    board: Rect = PCB_OUTLINE_MM
    screen_opening: Rect = PCB_SCREEN_OPENING_MM
    pi_opening: Rect = PCB_PI_OPENING_MM
    placements: Mapping[ComponentReference, BoardPlacement] = field(
        default_factory=lambda: STRIP_PLACEMENTS
    )
    board_screws: tuple[Point, ...] = PCB_SUPPORT_POSITIONS_MM
    washer_reach_mm: float = PCB_WASHER_REACH_MM
    screw_head_height_mm: float = PCB_SCREW_HEAD_HEIGHT_MM
    # Plate
    plate: Rect = TILE_PLATE_OUTLINE_MM
    plate_screen_opening: Rect = TILE_PLATE_SCREEN_OPENING_MM
    plate_pockets: tuple[tuple[Shape, float], ...] = TILE_PLATE_SCREEN_POCKETS_MM
    plate_relief: Rect = TILE_PLATE_PI_RELIEF_MM
    plate_relief_depth_mm: float = TILE_PLATE_PI_RELIEF_DEPTH_MM
    plate_screws: tuple[Point, ...] = TILE_PLATE_SCREW_POSITIONS_MM
    # Case
    case: Rect = CASE_OUTLINE_MM
    board_pocket: Rect = PCB_POCKET_OUTLINE_MM
    cavity: Rect = CASE_CAVITY_OUTLINE_MM
    screen_posts: tuple[Point, ...] = SCREEN_POST_POSITIONS_MM
    cable_reserve: Rect = SCREEN_CABLE_RESERVE_MM
    rocker_x_mm: float = CASE_ROCKER_APERTURE_CENTER_X_MM
    rocker_pocket_z_mm: Span = CASE_ROCKER_POCKET_Z_MM
    usb_opening_x_mm: Span = CASE_USB_OPENING_X_MM
    usb_opening_z_mm: Span = CASE_USB_OPENING_Z_MM
    outlet_slots_x_mm: tuple[Span, ...] = CASE_OUTLET_SLOTS_X_MM
    outlet_slot_z_mm: Span = CASE_OUTLET_SLOT_Z_MM
    finger_notches: tuple[Rect, ...] = CASE_FINGER_NOTCHES_MM
    hatch_opening: Rect = CASE_HATCH_OPENING_MM
    hatch_cover: Rect = CASE_HATCH_COVER_MM
    hatch_screws: tuple[Point, ...] = CASE_HATCH_SCREW_POSITIONS_MM
    card_pocket_z_mm: Span = CASE_CARD_POCKET_Z_MM
    card_ledge_cut: Rect = CASE_CARD_LEDGE_CUT_MM
    vents: tuple[Rect, ...] = CASE_VENTS_MM
    feet: tuple[Point, ...] = CASE_FOOT_POSITIONS_MM


CONTRACT = Layout()


def on_board_face(height: float, *, bottom: bool) -> Span:
    """Height range of something that stands on one face of the circuit board."""
    if bottom:
        return (PCB_UNDERSIDE_Z_MM - height, PCB_UNDERSIDE_Z_MM)
    return (PCB_TOP_Z_MM, PCB_TOP_Z_MM + height)


def fixed_bodies(layout: Layout) -> tuple[Body, ...]:
    """Every body that is there whichever Pi is fitted."""
    return (
        *_supports(layout),
        *_screen(layout),
        *ribbon_plugs(layout),
        *_rocker_and_plug(layout),
        *_strip_parts(layout),
        *_strip_copper(layout),
        *_playing_area(),
    )


# The joints of the screen module beyond those among its own parts.
_SCREEN_JOINTS = {
    TOUCHSCREEN_CIRCUIT_BOARD.name: frozenset({Joint.SCREEN_MOUNTING}),
    TOUCHSCREEN_HEADER.name: frozenset({Joint.RIBBON}),
}
# The middle of what the makers of J5 draw: 4.04 to 4.65 mm.
_HOLES_TO_PLASTIC_FRONT_MM = 4.4


def _supports(layout: Layout) -> Iterator[Body]:
    joints = frozenset({Joint.CASE})
    boss_radius = PCB_SUPPORT_BOSS_DIAMETER_MM / 2.0
    head_height = PCB_WASHER_THICKNESS_MM + layout.screw_head_height_mm
    for x, y in layout.board_screws:
        yield Body(
            f"boss ({x:g}, {y:g})",
            BodyKind.CASE,
            Circle(x, y, boss_radius),
            (CASE_FLOOR_MM, PCB_UNDERSIDE_Z_MM),
            joints,
        )
        yield Body(
            f"board screw ({x:g}, {y:g})",
            BodyKind.SCREW_HEAD,
            Circle(x, y, layout.washer_reach_mm),
            on_board_face(head_height, bottom=False),
        )
    for x, y in layout.screen_posts:
        for part, diameter, top in (
            ("post", SCREEN_POST_DIAMETER_MM, SCREEN_POST_TOP_Z_MM),
            ("post base", SCREEN_POST_BASE_DIAMETER_MM, SCREEN_POST_BASE_TOP_Z_MM),
        ):
            yield Body(
                f"screen {part} ({x:.3f}, {y:.3f})",
                BodyKind.CASE,
                Circle(x, y, diameter / 2.0),
                (CASE_FLOOR_MM, top),
                joints | {Joint.SCREEN_MOUNTING},
            )


def _screen(layout: Layout) -> Iterator[Body]:
    module = frozenset({Joint.SCREEN})
    for box in (
        TOUCHSCREEN_GLASS,
        TOUCHSCREEN_PANEL,
        TOUCHSCREEN_CIRCUIT_BOARD,
        TOUCHSCREEN_HEADER,
        TOUCHSCREEN_HEADER_JOINTS,
        TOUCHSCREEN_TOUCH_FLEX,
        *TOUCHSCREEN_PANEL_CABLES,
        *TOUCHSCREEN_REAR_PARTS,
    ):
        yield Body(
            f"screen {box.name}",
            BodyKind.SCREEN,
            screen_on_board_rect(box),
            screen_on_board_z(box),
            module | _SCREEN_JOINTS.get(box.name, frozenset()),
        )
    front = SCREEN_MODULE_BACK_Z_MM - TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM
    for hole in TOUCHSCREEN_HOLES_MM:
        x, y = screen_on_board_xy(hole)
        yield Body(
            f"screen screw ({x:g}, {y:g})",
            BodyKind.SCREEN,
            Circle(x, y, PLATE_SCREW_HEAD_DIAMETER_MM / 2.0),
            (front, front + PLATE_SCREW_HEAD_HEIGHT_MM),
            module | {Joint.SCREEN_MOUNTING},
        )
    yield Body(
        "ribbon slack",
        BodyKind.CABLE,
        layout.cable_reserve,
        SCREEN_CABLE_RESERVE_Z_MM,
        frozenset({Joint.RIBBON}),
    )


def ribbon_plugs(layout: Layout) -> tuple[Body, Body]:
    """The two housings of the ribbon, each pushed home against the plastic of its pins."""
    length, thickness, depth = DISPLAY_RIBBON_HOUSING_MM
    joint = frozenset({Joint.RIBBON})
    header = screen_on_board_rect(TOUCHSCREEN_HEADER)
    header_end = screen_on_board_z(TOUCHSCREEN_HEADER)[0]
    connector = layout.placements[ComponentReference.DISPLAY_CONNECTOR]
    # The free ends of J5 point along +X in its land pattern, which the underside mirrors.
    front_x = connector.x_mm - (
        DISPLAY_CONNECTOR_HOLES_X_MM + _HOLES_TO_PLASTIC_FRONT_MM
    )
    return (
        Body(
            "ribbon plug at the screen",
            BodyKind.CABLE,
            Rect.centred(header.centre_mm, (thickness, length)),
            (header_end - depth, header_end),
            joint,
        ),
        Body(
            "ribbon plug at J5",
            BodyKind.CABLE,
            Rect(
                front_x - depth,
                front_x,
                connector.y_mm - length / 2.0,
                connector.y_mm + length / 2.0,
            ),
            (PCB_UNDERSIDE_Z_MM - thickness, PCB_UNDERSIDE_Z_MM),
            joint,
        ),
    )


def _rocker_and_plug(layout: Layout) -> Iterator[Body]:
    front = layout.case.y0
    half_width = ROCKER_BODY_MM[0] / 2.0
    half_height = CASE_ROCKER_APERTURE_MM[1] / 2.0
    left, right = layout.rocker_x_mm - half_width, layout.rocker_x_mm + half_width
    z_mm = (
        CASE_ROCKER_APERTURE_CENTER_Z_MM - half_height,
        CASE_ROCKER_APERTURE_CENTER_Z_MM + half_height,
    )
    joint = frozenset({Joint.ROCKER})
    panel_back = front + CASE_ROCKER_PANEL_THICKNESS_MM
    body_end = front + CASE_ROCKER_BODY_DEPTH_MM
    lead_end = front + CASE_ROCKER_BAY_DEPTH_MM
    yield Body(
        "rocker",
        BodyKind.ROCKER,
        Rect(left, right, panel_back, body_end),
        z_mm,
        joint,
    )
    yield Body(
        "rocker lead",
        BodyKind.ROCKER_LEAD,
        Rect(left, right, body_end, lead_end),
        z_mm,
        joint,
    )
    socket = layout.placements[ComponentReference.POWER_INPUT]
    socket_front = _part_outline(socket).y0
    socket_height = _spec(socket).require_body_mm()[2]
    width, height, length = USB_C_PLUG_BODY_MM
    centre_z = PCB_UNDERSIDE_Z_MM - socket_height / 2.0
    yield Body(
        "USB-C plug",
        BodyKind.PLUG,
        Rect(
            socket.x_mm - width / 2.0,
            socket.x_mm + width / 2.0,
            socket_front - length,
            socket_front,
        ),
        (centre_z - height / 2.0, centre_z + height / 2.0),
        frozenset({Joint.USB}),
    )


# Joints of the four connectors, and what stands out of the far face of the board: size
# along X, along Y and height, in the land pattern's own direction.
_PART_JOINTS = {
    ComponentReference.HOST_GPIO_HEADER: frozenset({Joint.PI_HEADER}),
    ComponentReference.DISPLAY_CONNECTOR: frozenset({Joint.RIBBON}),
    ComponentReference.POWER_INPUT: frozenset({Joint.USB}),
}
_TAILS_MM = {
    ComponentReference.HOST_GPIO_HEADER: PI_SOCKET_TAILS_MM,
    ComponentReference.ROCKER_HEADER: ROCKER_HEADER_TAILS_MM,
    ComponentReference.POWER_INPUT: USB_C_TAILS_MM,
    ComponentReference.DISPLAY_CONNECTOR: DISPLAY_CONNECTOR_TAILS_MM,
    ComponentReference.FIVE_VOLT_BULK: CAP_470U_TAILS_MM,
    ComponentReference.LED_BULK: CAP_470U_TAILS_MM,
}
# Where these tails are not in the middle: from the centre of the part, seen from below.
_TAILS_OFFSET_MM = {
    ComponentReference.POWER_INPUT: (0.0, USB_C_TAILS_OFFSET_MM),
    ComponentReference.DISPLAY_CONNECTOR: (DISPLAY_CONNECTOR_HOLES_X_MM, 0.0),
}
_ROUND_PARTS = frozenset(
    {ComponentReference.FIVE_VOLT_BULK, ComponentReference.LED_BULK}
)


def _strip_parts(layout: Layout) -> Iterator[Body]:
    for reference, placement in layout.placements.items():
        if placement.part is None:
            continue
        size = placement.part.require_envelope_mm()
        name = f"{reference.value} {placement.part.key}"
        joints = _PART_JOINTS.get(reference, frozenset())
        yield Body(
            name,
            BodyKind.BOARD_PART,
            Circle(placement.x_mm, placement.y_mm, size[0] / 2.0)
            if reference in _ROUND_PARTS
            else _part_outline(placement),
            on_board_face(size[2], bottom=placement.bottom),
            joints,
        )
        tails = _TAILS_MM.get(reference)
        if tails is not None:
            dx, dy = turned(
                _TAILS_OFFSET_MM.get(reference, (0.0, 0.0)), placement.rotation_degrees
            )
            x, y = placement.x_mm - dx, placement.y_mm + dy
            yield Body(
                f"{name} tails",
                BodyKind.BOARD_PART,
                Rect.centred((x, y), _turned_size(tails, placement.rotation_degrees)),
                on_board_face(tails[2], bottom=not placement.bottom),
                joints,
            )


def _strip_copper(layout: Layout) -> Iterator[Body]:
    uart = layout.placements[ComponentReference.UART_PADS]
    pads = [
        (f"UART pad {index + 1}", (x, uart.y_mm), UART_PAD_DIAMETER_MM, True)
        for index, x in enumerate(
            uart.x_mm + offset * UART_PAD_PITCH_MM for offset in (-1.0, 0.0, 1.0)
        )
    ]
    pads += [
        (f"alignment mark {index + 1}", point, FIDUCIAL_MASK_OPENING_MM, True)
        for index, point in enumerate(FIDUCIAL_POSITIONS_MM)
    ]
    pads += [
        (f"test pad {index + 1}", point, TEST_PAD_DIAMETER_MM, False)
        for index, point in enumerate(TEST_PAD_POSITIONS_MM)
    ]
    for name, (x, y), diameter, both_sides in pads:
        for bottom in (False, True) if both_sides else (False,):
            yield Body(
                f"{name} {'below' if bottom else 'on top'}",
                BodyKind.BOARD_PART,
                Circle(x, y, diameter / 2.0),
                on_board_face(_PAD_HEIGHT_MM, bottom=bottom),
            )


def _playing_area() -> Iterator[Body]:
    sensor = HALL_SENSOR.require_envelope_mm()
    bypass = CAP_100N.require_envelope_mm()
    expander = TCA9554.require_envelope_mm()
    for square in BOARD_SQUARES:
        x, y = square.hall_position_mm
        bypass_centre = (x + HALL_BYPASS_OFFSET_MM[0], y + HALL_BYPASS_OFFSET_MM[1])
        for name, kind, centre, size in (
            ("Hall sensor", BodyKind.SENSOR_CELL, (x, y), sensor),
            ("Hall bypass", BodyKind.SENSOR_CELL, bypass_centre, bypass),
            (
                "LED",
                BodyKind.BOARD_PART,
                square.led_position_mm,
                LED_PACKAGE_MAX_SIZE_MM,
            ),
        ):
            yield Body(
                f"{name} {square.name}",
                kind,
                Rect.centred(centre, (size[0], size[1])),
                on_board_face(size[2], bottom=False),
            )
    for label, (x, y) in EXPANDER_POSITIONS_BY_BANK_MM.items():
        yield Body(
            f"expander {label}",
            BodyKind.BOARD_PART,
            Rect.centred((x, y), (expander[0], expander[1])),
            on_board_face(expander[2], bottom=False),
        )


def pi_bodies(model: PiModel) -> tuple[Body, ...]:
    """One Pi with its card and spacers, as it hangs under the board."""
    joints = frozenset({Joint.PI, Joint.PI_HEADER, Joint.PI_MOUNTING})
    boxes = tuple(
        Body(
            f"{model.name} {box.name}",
            BodyKind.CARD if box is model.card else BodyKind.PI,
            pi_on_board_rect(box, model),
            pi_on_board_z(box),
            joints,
        )
        for box in (model.board_box, *model.parts, model.card)
    )
    spacers = tuple(
        body
        for x, y in pi_spacer_positions(model)
        for body in (
            Body(
                f"spacer ({x:g}, {y:g})",
                BodyKind.SPACER,
                Circle(x, y, PI_SPACER_OUTER_DIAMETER_MM / 2.0),
                (PI_TOP_FACE_Z_MM, PCB_UNDERSIDE_Z_MM),
                frozenset({Joint.PI_MOUNTING}),
            ),
            Body(
                f"spacer screw ({x:g}, {y:g})",
                BodyKind.SCREW_HEAD,
                Circle(x, y, PI_SPACER_SCREW_HEAD_DIAMETER_MM / 2.0),
                on_board_face(PI_SPACER_SCREW_HEAD_HEIGHT_MM, bottom=False),
            ),
        )
    )
    return boxes + spacers


def _spec(placement: BoardPlacement) -> ComponentSpec:
    if placement.part is None:
        raise ValueError(f"No part is placed at {placement.centre_mm}")
    return placement.part


def _part_outline(placement: BoardPlacement) -> Rect:
    """Largest outline of a placed part, turned as it lies on the board."""
    size = _spec(placement).require_envelope_mm()
    return Rect.centred(
        placement.centre_mm, _turned_size(size, placement.rotation_degrees)
    )


def _turned_size(
    size: tuple[float, float, float], degrees: float
) -> tuple[float, float]:
    """Width and depth of a box after a turn by a multiple of 90 degrees."""
    return (size[1], size[0]) if degrees % 180.0 == 90.0 else (size[0], size[1])
