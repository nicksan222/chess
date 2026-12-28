"""A circuit board made from the shared contract alone, for tests without KiCad's export.

This is its parts list; `blender/stand_in_export.py` writes the model that belongs to it.
Every part whose place the contract knows is a box of the largest allowed size. The real
parts, tracks and markings come only with the export of `hardware/pcb`, so nothing
published may be built from this board.
"""

from collections.abc import Iterator
from math import cos, radians, sin

from cad.harness.base.pcb import PcbPart, PcbSnapshot
from shared import dimensions as d
from shared.components import CAP_100N, HALL_SENSOR, SK9822, TCA9554
from shared.dimensions.layout_bodies import CONTRACT, fixed_bodies, on_board_face
from shared.dimensions.shapes import Rect
from shared.electronics.references import ComponentReference
from shared.squares import BoardSquare

# Soldered pins that stand out of the other face, by the part they belong to.
_TAILS = {
    body.name.split()[0]: body
    for body in fixed_bodies(CONTRACT)
    if body.name.endswith("tails")
}


def stand_in_snapshot() -> PcbSnapshot:
    """The parts list that `hardware/pcb` writes beside its model, for the stand-in."""
    return PcbSnapshot(
        parts=(*_strip_parts(), *_square_parts(), *_expanders()),
        sensors={square.name: _sensor(square) for square in d.BOARD_SQUARES},
        leds={square.name: _led(square) for square in d.BOARD_SQUARES},
        host_header=ComponentReference.HOST_GPIO_HEADER.value,
    )


def stand_in_part(reference: str, placement: d.BoardPlacement) -> PcbPart:
    """A part drawn as a box of its size, with the pins that the contract knows."""
    if placement.part is None:
        raise ValueError(f"{reference} is copper only and has no body")
    body_mm = placement.part.require_envelope_mm()
    width, depth, height = body_mm
    angle = radians(placement.rotation_degrees)
    along, across = abs(cos(angle)), abs(sin(angle))
    size = (width * along + depth * across, width * across + depth * along)
    body = Rect.centred(placement.centre_mm, size)
    drawn = [(body, on_board_face(height, bottom=placement.bottom))]
    if tails := _TAILS.get(reference):
        drawn.append((tails.outline, tails.z_mm))
    underside = d.PCB_UNDERSIDE_Z_MM
    return PcbPart(
        reference,
        placement.part.mpn,
        body_mm,
        placement.centre_mm,
        placement.rotation_degrees,
        placement.bottom,
        (
            (min(at.x0 for at, _ in drawn), max(at.x1 for at, _ in drawn)),
            (min(at.y0 for at, _ in drawn), max(at.y1 for at, _ in drawn)),
            (
                min(low for _, (low, _) in drawn) - underside,
                max(high for _, (_, high) in drawn) - underside,
            ),
        ),
    )


def _sensor(square: BoardSquare) -> str:
    return f"HALL_{square.name}"


def _led(square: BoardSquare) -> str:
    return f"LED_{square.name}"


def _strip_parts() -> Iterator[PcbPart]:
    for reference, placement in d.STRIP_PLACEMENTS.items():
        if placement.part is not None:
            yield stand_in_part(reference.value, placement)


def _square_parts() -> Iterator[PcbPart]:
    """Sensor, its capacitor and LED of every square."""
    for square in d.BOARD_SQUARES:
        x, y = square.hall_position_mm
        bypass = (x + d.HALL_BYPASS_OFFSET_MM[0], y + d.HALL_BYPASS_OFFSET_MM[1])
        for reference, part, place in (
            (_sensor(square), HALL_SENSOR, (x, y)),
            (f"{_sensor(square)}_BYPASS", CAP_100N, bypass),
            (_led(square), SK9822, square.led_position_mm),
        ):
            yield stand_in_part(reference, d.BoardPlacement(part, place))


def _expanders() -> Iterator[PcbPart]:
    for bank, (x, y) in d.EXPANDER_POSITIONS_BY_BANK_MM.items():
        yield stand_in_part(f"EXPANDER_{bank}", d.BoardPlacement(TCA9554, (x, y)))
