"""A circuit board made from the shared contract alone, for tests without KiCad's export.

This is its parts list; `blender/stand_in_export.py` writes the model that belongs to it.
Every part whose place the contract knows is a box of the largest allowed size. The real
parts, tracks and markings come only with the export of `hardware/pcb`, so nothing
published may be built from this board.
"""

from collections.abc import Iterator

from cad.harness.base.pcb import PcbPart, PcbSnapshot
from shared import dimensions as d
from shared.components import CAP_100N, HALL_SENSOR, TCA9554
from shared.electronics.base import ComponentReference
from shared.squares import BoardSquare


def stand_in_snapshot() -> PcbSnapshot:
    """The parts list that `hardware/pcb` writes beside its model, for the stand-in."""
    return PcbSnapshot(
        parts=(*_strip_parts(), *_square_parts(), *_expanders()),
        sensors={square.name: _sensor(square) for square in d.BOARD_SQUARES},
        leds={square.name: _led(square) for square in d.BOARD_SQUARES},
        host_header=ComponentReference.HOST_GPIO_HEADER.value,
    )


def _sensor(square: BoardSquare) -> str:
    return f"HALL_{square.name}"


def _led(square: BoardSquare) -> str:
    return f"LED_{square.name}"


def _strip_parts() -> Iterator[PcbPart]:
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


def _square_parts() -> Iterator[PcbPart]:
    """Sensor, its capacitor and LED of every square."""
    led_width, led_depth, led_height = d.LED_PACKAGE_MAX_SIZE_MM
    for square in d.BOARD_SQUARES:
        x, y = square.hall_position_mm
        yield PcbPart(
            _sensor(square),
            HALL_SENSOR.mpn,
            HALL_SENSOR.require_envelope_mm(),
            (x, y),
            0.0,
            bottom=False,
        )
        yield PcbPart(
            f"{_sensor(square)}_BYPASS",
            CAP_100N.mpn,
            CAP_100N.require_envelope_mm(),
            (x + d.HALL_BYPASS_OFFSET_MM[0], y + d.HALL_BYPASS_OFFSET_MM[1]),
            0.0,
            bottom=False,
        )
        yield PcbPart(
            _led(square),
            d.LED_PACKAGE_REFERENCE,
            (led_width, led_depth, led_height),
            square.led_position_mm,
            0.0,
            bottom=False,
        )


def _expanders() -> Iterator[PcbPart]:
    for bank, (x, y) in d.EXPANDER_POSITIONS_BY_BANK_MM.items():
        yield PcbPart(
            f"EXPANDER_{bank}",
            TCA9554.mpn,
            TCA9554.require_envelope_mm(),
            (x, y),
            0.0,
            bottom=False,
        )
