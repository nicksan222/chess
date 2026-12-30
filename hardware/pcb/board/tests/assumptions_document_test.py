"""The figures of the input switch in docs/pcb-assumptions.md must be those of today.

These rows say how much room the calculation leaves, and for which supplies. An old figure there
would hide that the room is gone. `power_document_test.py` checks docs/power.md.
"""

from dataclasses import replace
from functools import cache
from pathlib import Path

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.input_switch import (
    JUNCTION_C_MAX,
    REFERENCE_OHMS_MAX,
    REFERENCE_SHEET_AMPS,
    approved_overvoltage_window,
    comparator_supply_volts,
    reference_amps,
    reference_loss_volts,
)
from pcb.board.power.running_board import SUPPLY_CAPACITOR
from pcb.board.power.supply import HIGHEST_AT_PLUG
from pcb.board.power.supply_faults import (
    HIGHEST_15W,
    HIGHEST_27W,
    PI_VOLTS_ABSOLUTE_MAX,
    USB_CLIMBS,
    WORN_AND_COLD_BULK,
    highest_runaway_volts,
)
from pcb.board.tests.document_tables import figures
from pcb.board.tests.switch_heat_test import (
    REAL_CAPACITORS,
    REAL_TRANSISTORS,
    hottest_mix_c,
    real_transistor_c,
)
from shared.electronics.references import ComponentReference as Ref

PAGE = (Path(__file__).resolve().parents[4] / "docs/pcb-assumptions.md").read_text()
REFERENCE = "| A supply at the top of its tolerance does not switch the board off"
LASTING_SHORT = "| Q3 stands a short on `+5V` that stays"
RUNAWAY = "| During a short, and while a supply runs away"


def _celsius(value: float) -> str:
    return f"{value:.0f} °C"


def _lasting_short() -> list[str]:
    capacitor = SUPPLY_CAPACITOR
    small, resistive = (
        hottest_mix_c(replace(HIGHEST_27W, capacitor=other))
        for other in (
            replace(capacitor, farads=100e-6),
            replace(capacitor, ohms=0.1),
        )
    )
    least_room = min(
        part.junction_c_max
        - real_transistor_c(name, replace(HIGHEST_27W, capacitor=other))
        for name, part in REAL_TRANSISTORS.items()
        for other in REAL_CAPACITORS
    )
    return [
        *("15 W", f"{HIGHEST_15W.amps:.1f} A", "27 W", f"{HIGHEST_27W.amps:.1f} A"),
        *(f"{1e6 * capacitor.farads:.0f} µF", f"{1e3 * capacitor.ohms:.0f} mΩ"),
        *(_celsius(hottest_mix_c(supply)) for supply in (HIGHEST_15W, HIGHEST_27W)),
        _celsius(JUNCTION_C_MAX),
        *(
            _celsius(value)
            for name, part in REAL_TRANSISTORS.items()
            for value in (real_transistor_c(name, HIGHEST_27W), part.junction_c_max)
        ),
        *("300 to 3000 µF", "100 µF", _celsius(small), "100 mΩ", _celsius(resistive)),
        *("100 to 3000 µF", "100 mΩ", _celsius(least_room)),
    ]


def _reference_with_little_current() -> list[str]:
    amps = reference_amps(comparator_supply_volts(HIGHEST_AT_PLUG.volts))
    lost_volts = reference_loss_volts(HIGHEST_AT_PLUG.volts)
    divider = 1 + (
        resistance(Ref.OVERVOLTAGE_TOP).typical
        / resistance(Ref.OVERVOLTAGE_BOTTOM).typical
    )
    earliest = approved_overvoltage_window().minimum
    return [
        f"{1e3 * amps:.1f} mA",
        f"{1e3 * REFERENCE_SHEET_AMPS:.0f} mA",
        f"{REFERENCE_OHMS_MAX}",
        f"{1e3 * lost_volts:.0f} mV",
        f"{1e3 * lost_volts * divider:.0f} mV",
        f"{1e3 * (earliest - HIGHEST_AT_PLUG.ripple_crest.volts):.0f} mV",
        f"{earliest:.3f} V",
    ]


@cache
def calculated() -> dict[str, list[str]]:
    """The figures of each checked row, in their order, by how the row begins."""
    runaway_volts = highest_runaway_volts(WORN_AND_COLD_BULK, USB_CLIMBS)
    return {
        REFERENCE: _reference_with_little_current(),
        LASTING_SHORT: _lasting_short(),
        RUNAWAY: [
            f"{PI_VOLTS_ABSOLUTE_MAX - runaway_volts:.2f} V",
            f"{PI_VOLTS_ABSOLUTE_MAX} V",
        ],
    }


def wrong_figures(page: str) -> list[str]:
    """One line for each row that has other figures than the calculation."""
    problems: list[str] = []
    for start, expected in calculated().items():
        [row] = [line for line in page.splitlines() if line.startswith(start)]
        if (shown := figures(row)) != expected:
            problems.append(f"{start}: the page has {shown}, today {expected}")
    return problems


def test_every_figure_of_these_rows_is_the_calculated_one() -> None:
    assert wrong_figures(PAGE) == []


@pytest.mark.parametrize(
    ("right", "old", "named"),
    [
        ("comes to 123 °C", "comes to 126 °C", LASTING_SHORT),
        ("with 20 mΩ in series", "with 50 mΩ in series", LASTING_SHORT),
        ("leaves only 0.03 V", "leaves only 0.06 V", RUNAWAY),
        ("18 mV off the trip point", "8 mV off the trip point", REFERENCE),
    ],
)
def test_an_old_figure_is_named(right: str, old: str, named: str) -> None:
    assert right in PAGE
    [problem] = wrong_figures(PAGE.replace(right, old))
    assert problem.startswith(named)
