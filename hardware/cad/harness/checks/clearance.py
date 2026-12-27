"""Does the exported circuit board fit the case, the plate, the screen and every Pi?

Role: the shared collision model judges the places in the contract; this check judges the
places that the board really has. The connectors and power parts go through that same model.
Parts whose place only `hardware/pcb` decides, such as the capacitor beside each LED, are
measured here against whatever does not sit on the board.

This is arithmetic on declared sizes, not a measurement of real parts.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import replace
from math import dist

from cad.harness.base.pcb import PcbPart, PcbSnapshot
from shared import dimensions as d
from shared.dimensions import layout_model
from shared.dimensions.layout_bodies import (
    CONTRACT,
    Body,
    BodyKind,
    Layout,
    fixed_bodies,
    on_board_face,
    pi_bodies,
)
from shared.dimensions.shapes import gap, margin_inside
from shared.electronics.base import ComponentReference

# Room around a part that the shared model does not know, on every side.
_AIR_MM = 0.5
# Coordinates come from a file with rounded decimals.
_ROUNDING_MM = 0.001


def violations(board: PcbSnapshot) -> tuple[str, ...]:
    """Every reason why this board does not fit, for any supported Pi."""
    parts = {part.reference: part for part in board.parts}
    found = [
        *_strip_faults(parts),
        *_square_faults("sensor", board.sensors, parts),
        *_square_faults("LED", board.leds, parts),
    ]
    layout = _as_built(parts)
    strip = {reference.value for reference in d.STRIP_PLACEMENTS}
    others = [part for part in board.parts if part.reference not in strip]
    neighbours = [body for body in fixed_bodies(layout) if not _on_the_board(body)]
    for part in others:
        found += _beside(part, neighbours)
        found += _between_floor_and_plate(part)
    for model in d.PI_MODELS:
        found += layout_model.violations(model, layout)
        for part in others:
            found += _beside(part, pi_bodies(model))
    # Most distances do not depend on the Pi.
    return tuple(dict.fromkeys(found))


def _strip_faults(parts: Mapping[str, PcbPart]) -> Iterator[str]:
    """Parts of the control strip that are missing or larger than agreed."""
    for reference, placement in d.STRIP_PLACEMENTS.items():
        if placement.part is None:
            continue
        part = parts.get(reference.value)
        if part is None:
            yield f"{reference.value} is not on the board"
        elif any(
            size > limit + _ROUNDING_MM
            for size, limit in zip(
                part.body_mm, placement.part.require_envelope_mm(), strict=True
            )
        ):
            yield f"{reference.value} is larger than its contract allows"


def _square_faults(
    name: str, group: Mapping[str, str], parts: Mapping[str, PcbPart]
) -> Iterator[str]:
    """Sensors and LEDs that are not under the middle or the window of their square."""
    for square in d.BOARD_SQUARES:
        place = square.hall_position_mm if name == "sensor" else square.led_position_mm
        reference = group.get(square.name)
        if reference is None:
            yield f"{name} of {square.name}: not on the board"
            continue
        distance = dist(parts[reference].position_mm, place)
        if distance > _ROUNDING_MM:
            yield f"{name} of {square.name}: {distance:.2f} mm from its place"


def _as_built(parts: Mapping[str, PcbPart]) -> Layout:
    """The contract with the strip parts where the board has them."""

    def placed(reference: ComponentReference) -> d.BoardPlacement:
        placement = d.STRIP_PLACEMENTS[reference]
        part = parts.get(reference.value)
        if placement.part is None or part is None:
            return placement
        return replace(
            placement,
            centre_mm=part.position_mm,
            rotation_degrees=part.rotation_degrees,
            bottom=part.bottom,
        )

    return replace(
        CONTRACT, placements={reference: placed(reference) for reference in d.STRIP_PLACEMENTS}
    )


def _on_the_board(body: Body) -> bool:
    return body.kind in (BodyKind.BOARD_PART, BodyKind.SENSOR_CELL)


def _outline(part: PcbPart) -> d.Rect:
    """The rectangle a part covers, turned as it lies on the board."""
    width, depth, _ = part.body_mm
    if part.rotation_degrees % 180.0 == 90.0:
        width, depth = depth, width
    return d.Rect.centred(part.position_mm, (width, depth))


def _beside(part: PcbPart, neighbours: Iterator[Body] | tuple[Body, ...] | list[Body]) -> Iterator[str]:
    """Bodies that a part comes too close to, seen from above and in height."""
    low, high = on_board_face(part.body_mm[2], bottom=part.bottom)
    for body in neighbours:
        apart = max(body.z_mm[0] - high, low - body.z_mm[1])
        distance = gap(_outline(part), body.shape)
        if apart < _AIR_MM and distance < _AIR_MM:
            yield f"{part.reference} to {body.name}: {distance:.2f} mm"


def _between_floor_and_plate(part: PcbPart) -> Iterator[str]:
    """What the case and the plate leave above and below the board."""
    low, high = on_board_face(part.body_mm[2], bottom=part.bottom)
    room = {f"{part.reference} under the plate": d.TILE_PLATE_UNDERSIDE_Z_MM - high}
    if part.bottom:
        room = {
            f"{part.reference} above the floor": low - d.CASE_FLOOR_MM,
            f"{part.reference} to the case ledge": margin_inside(
                _outline(part), d.CASE_CAVITY_OUTLINE_MM
            ),
        }
    for subject, distance in room.items():
        if distance < _AIR_MM:
            yield f"{subject}: {distance:.2f} mm"
