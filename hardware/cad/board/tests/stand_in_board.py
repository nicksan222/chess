"""A circuit board made from the shared contract alone, for tests without KiCad's export.

It has the outline, openings and holes of the board and a box of the largest allowed size
for every part whose place the contract knows. The real parts, tracks and markings come
only with the export of `hardware/pcb`, so nothing published may be built from this board.
"""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import fields
from typing import cast

from cad.harness.base.pcb import PcbPart, PcbSnapshot
from shared import dimensions as d
from shared.components import CAP_100N, HALL_SENSOR, TCA9554
from shared.electronics.base import ComponentReference


def stand_in_snapshot() -> PcbSnapshot:
    """The parts list that `hardware/pcb` writes beside its model, for the stand-in."""
    named: Mapping[str, object] = {
        "parts": tuple(_parts()),
        "sensors": {square.name: _sensor(square.name) for square in d.BOARD_SQUARES},
        "leds": {square.name: _led(square.name) for square in d.BOARD_SQUARES},
        "host_header": ComponentReference.HOST_GPIO_HEADER.value,
    }
    # The snapshot may group further parts, which no model here looks up.
    others = {f.name: {} for f in fields(PcbSnapshot) if f.name not in named}
    return cast(Callable[..., PcbSnapshot], PcbSnapshot)(**named, **others)


def _sensor(square: str) -> str:
    return f"HALL_{square}"


def _led(square: str) -> str:
    return f"LED_{square}"


def _parts() -> Iterator[PcbPart]:
    for reference, placement in d.STRIP_PLACEMENTS.items():
        if placement.part is not None:
            yield PcbPart(
                reference.value,
                placement.part.mpn,
                placement.part.require_envelope_mm(),
                placement.centre_mm,
                placement.rotation_degrees,
                placement.bottom,
            )
    for square in d.BOARD_SQUARES:
        x, y = square.hall_position_mm
        bypass = (x + d.HALL_BYPASS_OFFSET_MM[0], y + d.HALL_BYPASS_OFFSET_MM[1])
        for reference, value, size, place in (
            (
                _sensor(square.name),
                HALL_SENSOR.mpn,
                HALL_SENSOR.require_envelope_mm(),
                (x, y),
            ),
            (
                f"{_sensor(square.name)}_BYPASS",
                CAP_100N.mpn,
                CAP_100N.require_envelope_mm(),
                bypass,
            ),
            (
                _led(square.name),
                d.LED_PACKAGE_REFERENCE,
                d.LED_PACKAGE_MAX_SIZE_MM,
                square.led_position_mm,
            ),
        ):
            yield PcbPart(reference, value, size, place, 0.0, bottom=False)
    for bank, place in d.EXPANDER_POSITIONS_BY_BANK_MM.items():
        yield PcbPart(
            f"EXPANDER_{bank}",
            TCA9554.mpn,
            TCA9554.require_envelope_mm(),
            place,
            0.0,
            bottom=False,
        )
