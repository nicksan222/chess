"""The six supported Raspberry Pi models, and how a Pi hangs under the board.

Role: one place for the Pi. Every model plugs up into the same socket on the underside of
the circuit board, component side up, its long side along X and its card end towards +X.
Seen from the top of the board a Pi is its own drawing, turned by 180 degrees and never
mirrored. Drawing frame: origin at the lower left corner of the Pi, header along the top
edge, microSD at the left; heights from the Pi's top face, positive upwards.

Outlines and connector heights come from the official drawings (RP-008358 Zero 2 W,
RP-008330 3A+, RP-008335 3B, RP-008337 3B+, RP-008343 4B) and, for the Pi 5, from the
maker's drawing and STEP file. The drawings give no height for the underside and no card
position for the 3B and 4B: `UNVERIFIED_DIMENSIONS` says so.
"""

from __future__ import annotations

from dataclasses import dataclass

from shared.components.pi_socket import PI_SOCKET

from .shapes import Point, Rect, Span, turned
from .stack import PCB_UNDERSIDE_Z_MM

PI_BOARD_THICKNESS_MM = 1.4
# Mounting holes and the header row lie this far inside the edges of every model.
PI_EDGE_INSET_MM = 3.5
PI_MOUNTING_HOLE_SPAN_MM = 58.0
# The header is centred between the two holes beside it.
PI_HEADER_X_ON_PI_MM = PI_EDGE_INSET_MM + PI_MOUNTING_HOLE_SPAN_MM / 2.0


@dataclass(frozen=True, slots=True)
class PiBox:
    """The space one group of parts may fill, in the Pi's drawing frame."""

    name: str
    x_mm: Span
    y_mm: Span
    z_mm: Span


@dataclass(frozen=True, slots=True)
class PiModel:
    """Outline and obstructions of one supported Raspberry Pi."""

    name: str
    board_mm: tuple[float, float]
    # Deepest part or solder joint under the circuit board.
    underside_depth_mm: float
    parts: tuple[PiBox, ...]
    # The microSD card in its socket.
    card: PiBox

    @property
    def header_on_pi_mm(self) -> Point:
        """Centre of the 40-pin header."""
        return (PI_HEADER_X_ON_PI_MM, self.board_mm[1] - PI_EDGE_INSET_MM)

    @property
    def mounting_holes_mm(self) -> tuple[Point, ...]:
        """The four M2.5 holes."""
        width = PI_EDGE_INSET_MM + PI_MOUNTING_HOLE_SPAN_MM
        depth = self.board_mm[1] - PI_EDGE_INSET_MM
        return tuple(
            (x, y) for y in (PI_EDGE_INSET_MM, depth) for x in (PI_EDGE_INSET_MM, width)
        )

    @property
    def board_box(self) -> PiBox:
        """The circuit board with everything soldered under it."""
        width, depth = self.board_mm
        bottom = -PI_BOARD_THICKNESS_MM - self.underside_depth_mm
        return PiBox("board and underside", (0.0, width), (0.0, depth), (bottom, 0.0))


_FULL_DEPTH_MM = 56.0
_UNDERSIDE_DEPTH_MM = 2.0
_EDGE_CONNECTORS = PiBox("edge connectors", (3.0, 60.0), (-2.5, 14.0), (0.0, 6.5))
_PROCESSOR_AREA = PiBox("processor area", (3.0, 65.0), (14.0, 50.0), (0.0, 3.0))
_POE_PINS = PiBox("PoE pins", (58.9, 64.1), (43.9, 49.1), (0.0, 8.6))
# On the underside, centred on the board edge, 3 mm past it.
_CARD_UNDER_THE_BOARD = PiBox("card", (-3.0, 12.0), (22.5, 33.5), (-3.2, -1.4))


def _sockets(x1: float, y_mm: Span) -> PiBox:
    """The stacked USB and Ethernet sockets, which reach up through the board."""
    return PiBox("USB and Ethernet sockets", (65.6, x1), y_mm, (0.0, 16.0))


PI_3B = PiModel(
    "Raspberry Pi 3 Model B",
    (85.0, _FULL_DEPTH_MM),
    _UNDERSIDE_DEPTH_MM,
    (_EDGE_CONNECTORS, _PROCESSOR_AREA, _sockets(87.1, (1.6, 54.0))),
    _CARD_UNDER_THE_BOARD,
)
PI_3B_PLUS = PiModel(
    "Raspberry Pi 3 Model B+",
    (85.0, _FULL_DEPTH_MM),
    _UNDERSIDE_DEPTH_MM,
    (_EDGE_CONNECTORS, _PROCESSOR_AREA, _sockets(87.1, (2.4, 54.0)), _POE_PINS),
    _CARD_UNDER_THE_BOARD,
)
PI_4B = PiModel(
    "Raspberry Pi 4 Model B",
    (85.0, _FULL_DEPTH_MM),
    _UNDERSIDE_DEPTH_MM,
    (_EDGE_CONNECTORS, _PROCESSOR_AREA, _sockets(88.0, (1.6, 53.6)), _POE_PINS),
    _CARD_UNDER_THE_BOARD,
)
PI_3A_PLUS = PiModel(
    "Raspberry Pi 3 Model A+",
    (65.0, _FULL_DEPTH_MM),
    _UNDERSIDE_DEPTH_MM,
    (
        _EDGE_CONNECTORS,
        _PROCESSOR_AREA,
        PiBox("USB socket", (52.0, 67.6), (24.0, 39.0), (0.0, 7.0)),
    ),
    _CARD_UNDER_THE_BOARD,
)
PI_ZERO_2W = PiModel(
    "Raspberry Pi Zero 2 W",
    (65.0, 30.0),
    1.0,
    (PiBox("connectors and processor", (3.0, 62.0), (-1.0, 24.5), (0.0, 3.5)),),
    PiBox("card", (-2.5, 12.0), (11.35, 22.35), (0.0, 1.6)),
)
# The network socket sits at the lower corner here, and the plug of a fan beside the
# header. Without a cooler: the maker's own one is too tall for the space under the board.
PI_5 = PiModel(
    "Raspberry Pi 5",
    (85.0, _FULL_DEPTH_MM),
    _UNDERSIDE_DEPTH_MM,
    (
        PiBox("edge connectors", (3.0, 60.0), (-1.7, 17.0), (0.0, 4.4)),
        PiBox("processor area", (3.0, 65.0), (17.0, 50.0), (0.0, 4.4)),
        PiBox("USB and Ethernet sockets", (66.45, 88.05), (2.28, 54.25), (0.0, 16.2)),
        PiBox("fan plug", (65.3, 68.2), (49.0, 55.0), (0.0, 4.4)),
        PiBox("PoE pins", (58.9, 64.1), (6.9, 12.1), (0.0, 8.6)),
    ),
    _CARD_UNDER_THE_BOARD,
)
PI_MODELS = (PI_3B, PI_3B_PLUS, PI_4B, PI_3A_PLUS, PI_ZERO_2W, PI_5)
# The model in the kit and in the renders.
PI_REFERENCE_MODEL = PI_4B

PI_HEADER_ON_PI_MM = PI_REFERENCE_MODEL.header_on_pi_mm
PI_HEADER_PITCH_MM = 2.54
PI_HEADER_PIN_COUNT = 40

# --- Placement --------------------------------------------------------------
# The header centre is the one anchor, the same for every model.
PI_HEADER_CENTER_MM = (123.0, -232.0)
PI_ROTATION_DEG = 180.0
# Distance between the two boards: the socket on ours plus the pin strip's own insulator
# on the Pi. The 11 mm spacers fit it.
PI_HEADER_BODY_MM = PI_SOCKET.require_body_mm()
PI_HEADER_HEIGHT_MM = PI_HEADER_BODY_MM[2]
PI_MALE_HEADER_INSULATOR_MM = 2.54
PI_BOARD_TO_BOARD_MM = PI_HEADER_HEIGHT_MM + PI_MALE_HEADER_INSULATOR_MM
PI_TOP_FACE_Z_MM = PCB_UNDERSIDE_Z_MM - PI_BOARD_TO_BOARD_MM

# Opening in the circuit board for the 16 mm tall sockets of the full-size models.
PCB_PI_OPENING_MM = Rect(66.0, 91.0, -235.0, -180.0)
PI_SPACER_HOLE_DIAMETER_MM = 2.7


def pi_on_board_xy(point_on_pi: Point, model: PiModel = PI_REFERENCE_MODEL) -> Point:
    """Board XY, seen from the PCB top, of a point in a Pi's drawing frame."""
    header_x, header_y = model.header_on_pi_mm
    dx, dy = turned(
        (point_on_pi[0] - header_x, point_on_pi[1] - header_y), PI_ROTATION_DEG
    )
    return (PI_HEADER_CENTER_MM[0] + dx, PI_HEADER_CENTER_MM[1] + dy)


def pi_on_board_rect(box: PiBox, model: PiModel) -> Rect:
    """Board outline, seen from the PCB top, of one box of a Pi."""
    x0, y0 = pi_on_board_xy((box.x_mm[0], box.y_mm[0]), model)
    x1, y1 = pi_on_board_xy((box.x_mm[1], box.y_mm[1]), model)
    return Rect(min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1))


def pi_on_board_z(box: PiBox) -> Span:
    """Lower and upper height, from the outside of the case floor, of one box of a Pi."""
    return (PI_TOP_FACE_Z_MM + box.z_mm[0], PI_TOP_FACE_Z_MM + box.z_mm[1])


def pi_header_pin_xy(pin: int) -> Point:
    """Board XY, seen from the PCB top, of Pi GPIO header pin 1..40.

    Pin 1 is the square pad at the microSD end of the inner row; odd pins run
    along the inner row and even pins along the outer row, at the board edge.
    """
    if not 1 <= pin <= PI_HEADER_PIN_COUNT:
        raise ValueError(f"Pi header pin {pin} is outside 1..{PI_HEADER_PIN_COUNT}")
    column = (pin - 1) // 2
    half_rows = PI_HEADER_PITCH_MM / 2.0
    return pi_on_board_xy(
        (
            PI_HEADER_ON_PI_MM[0] + (column - 9.5) * PI_HEADER_PITCH_MM,
            PI_HEADER_ON_PI_MM[1] + (half_rows if pin % 2 == 0 else -half_rows),
        )
    )


def pi_spacer_positions(model: PiModel) -> tuple[Point, ...]:
    """Board XY of the four spacers of one model."""
    return tuple(pi_on_board_xy(hole, model) for hole in model.mounting_holes_mm)


# Six holes serve all models: the front pair is shared, the rear pair depends on depth.
PI_SPACER_POSITIONS_MM = tuple(
    sorted({point for model in PI_MODELS for point in pi_spacer_positions(model)})
)
