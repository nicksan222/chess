"""Values of the approved resistors and capacitors, read from the shared contract.

The contract places one approved part at every reference of the strip, and the part's
description carries its value. Reading it there leaves one place to change a value. The
1206 resistors are there for their power, so their descriptions carry that too.
"""

from __future__ import annotations

import re

from shared.dimensions import STRIP_PLACEMENTS
from shared.electronics.references import ComponentReference

from .spread import Spread

OHMS = {"ohm": 1.0, "kohm": 1e3}
FARADS = {"nF": 1e-9, "uF": 1e-6}
# Assumed: the resistors of the over-voltage window get no warmer than the 60 C that the other
# calculations count with. Their sheet counts the drift from 25 C.
TEMPERATURE_CHANGE_K = 35.0
# Tolerance letters in the approved part numbers: K for all ceramics, M for the bulk can.
CERAMIC_TOLERANCE = 0.10
ELECTROLYTIC_TOLERANCE = 0.20

_RESISTOR = re.compile(r"([\d.]+) (k?ohm) ([\d.]+) %(?: (\d+) ppm)? .*resistor")
_RATED_RESISTOR = re.compile(r".* ([\d.]+) W .*resistor")
_CAPACITOR = re.compile(r"([\d.]+) ([nu]F) \d+ V .*(MLCC|electrolytic)")


def resistance(reference: ComponentReference) -> Spread:
    """Resistance in ohm, with its tolerance and, where stated, its thermal drift."""
    value, unit, percent, drift_ppm = _read(_RESISTOR, reference)
    drift = float(drift_ppm or 0) * 1e-6 * TEMPERATURE_CHANGE_K
    return Spread.within(float(value) * OHMS[unit], float(percent) / 100 + drift)


def rated_watts(reference: ComponentReference) -> float:
    """What a 1206 resistor may turn into heat all the time, up to 70 C."""
    (watts,) = _read(_RATED_RESISTOR, reference)
    return float(watts)


def capacitance(reference: ComponentReference) -> Spread:
    """Capacitance in farad. Ceramics lose some of it under voltage; that is left out."""
    value, unit, kind = _read(_CAPACITOR, reference)
    tolerance = CERAMIC_TOLERANCE if kind == "MLCC" else ELECTROLYTIC_TOLERANCE
    return Spread.within(float(value) * FARADS[unit], tolerance)


def _read(pattern: re.Pattern[str], reference: ComponentReference) -> tuple[str, ...]:
    part = STRIP_PLACEMENTS[reference].part
    match = pattern.fullmatch(part.description) if part else None
    if match is None:
        described = part.description if part else "copper only"
        raise ValueError(f"{reference.name} has no such value: {described}")
    return match.groups()
