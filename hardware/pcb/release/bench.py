"""What only measurements on real parts can settle.

This module reads records and nothing here or elsewhere writes one: a person adds the
file after the measurement, as `docs/bring-up.md` describes. A test keeps it that way.

A record is `<name>.json` in `EVIDENCE`, an object with these fields:

- `date` as year-month-day, `measured_by`, `instrument`, and `specimen`: the lot or
  serial number measured;
- `board_revision`, for a check on the finished board;
- `readings`: a list of objects with `quantity`, `value` and `limit`, all as text;
- `passed`: true, once every reading is within its limit.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import cast

from .reading import read_object

EVIDENCE = Path(__file__).resolve().parents[1] / "board/evidence"


@dataclass(frozen=True)
class BenchCheck:
    """One question of the design, and the file name of its record."""

    name: str
    question: str


# The design asks for these before boards are ordered: loose parts are enough.
BEFORE_ORDER = (
    BenchCheck("leds-dark", "LEDs stay dark at power-up with no data"),
    BenchCheck(
        "screen",
        "Screen: which end is pin 1, which side the cable contacts face, which end is "
        "the top of the picture, the screw thread, and the current at 3.3 V",
    ),
    BenchCheck("pi-fit", "Raspberry Pi: card position and socket heights"),
    BenchCheck(
        "supply-voltage", "Supply voltage at the plug with no load and at 1.9 A"
    ),
    BenchCheck(
        "sensor-magnet", "One sensor with a real magnet and the steel screw beside it"
    ),
    BenchCheck(
        "printed-samples",
        "Printed samples: one insert, one plate corner with both colours, the switch "
        "and USB-C wall",
    ),
    BenchCheck(
        "wifi-copper",
        "Wi-Fi with a copper sheet 11 mm above the Pi, with and without a cut-out at "
        "the antenna",
    ),
)
# These need the assembled prototype.
ON_PROTOTYPE = (
    BenchCheck("heat", "Heat of the board and the Pi in the closed case"),
    BenchCheck("wifi-range", "Wi-Fi range in the closed case"),
    BenchCheck("processor-load", "Processor limits while a game is played"),
    BenchCheck("all-squares", "All 64 squares with real pieces"),
    BenchCheck("printed-fit", "Fit of the printed case, plate and hatch"),
)

_TEXT_FIELDS = ("measured_by", "instrument", "specimen")
_READING_FIELDS = ("quantity", "value", "limit")


def bench_findings(
    check: BenchCheck, evidence: Path, today: date, revision: str | None = None
) -> Iterator[str]:
    """What is missing from a record. ``revision`` is the board's, unless parts were loose.

    A result on one revision says nothing about the next one.
    """
    path = evidence / f"{check.name}.json"
    if not path.is_file():
        yield f"no record {path.name}"
        return
    record = read_object(path)
    for field in _TEXT_FIELDS:
        if not _is_text(record.get(field)):
            yield f"{path.name}: {field} is not filled in"
    yield from _date_findings(path.name, record.get("date"), today)
    if revision is not None and record.get("board_revision") != revision:
        yield f"{path.name}: not measured on revision {revision}"
    yield from _reading_findings(path.name, record.get("readings"))
    if record.get("passed") is not True:
        yield f"{path.name}: the check did not pass"


def _date_findings(name: str, written: object, today: date) -> Iterator[str]:
    try:
        measured = date.fromisoformat(written) if isinstance(written, str) else None
    except ValueError:
        measured = None
    if measured is None:
        yield (
            f"{name}: date is not filled in as year-month-day, "
            f"such as {date(2027, 1, 31)}"
        )
    elif measured > today:
        yield f"{name}: its date is to come"


def _reading_findings(name: str, readings: object) -> Iterator[str]:
    if not isinstance(readings, list) or not readings:
        yield f"{name}: it holds no readings"
        return
    for reading in cast(list[object], readings):
        values = cast(dict[str, object], reading) if isinstance(reading, dict) else {}
        if not all(_is_text(values.get(field)) for field in _READING_FIELDS):
            yield f"{name}: a reading lacks its {', '.join(_READING_FIELDS)}"


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def assumption_findings(assumptions: Mapping[str, str]) -> Iterator[str]:
    """Dimensions that no drawing or measurement has confirmed yet."""
    for name, reason in assumptions.items():
        yield f"{name}: {reason}"
