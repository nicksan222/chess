"""Every figure in docs/power.md must be the one that the calculations give today.

The tables are compared by the names of their rows and columns, so a row that disappears, a new
row, and a number without a source are all noticed. Any other figure with a unit on the page
must be one from the tables, or a given value that is listed here.
"""

from functools import cache
from pathlib import Path

import pytest

from pcb.board.power.input_switch import LOWEST_THRESHOLD_VOLTS, REFERENCE_VOLTS
from pcb.board.power.supply import HIGHEST_AT_PLUG, PI_WARNING_VOLTS, RIPPLE_VOLTS
from pcb.board.power.supply_faults import (
    JUMP_VOLTS_PER_SECOND,
    PI_5_RIDES_THROUGH_VOLTS,
    RATED_27W,
    RIDES_THROUGH_VOLTS,
    USB_CLIMBS,
)
from pcb.board.power.usb_inrush import WRONG_SUPPLY_VOLTS
from pcb.board.tests.document_tables import Cells, table, values
from pcb.board.tests.power_figures import limits, moments, raspberry_pi_5, voltages
from shared.electronics.sk9822 import CHANNEL_AMPS_MAX

PAGE = (Path(__file__).resolve().parents[4] / "docs/power.md").read_text()
# From the 5 V that a USB supply starts with to the highest voltage of a wrong one.
JUMP_SECONDS = (WRONG_SUPPLY_VOLTS - 5) / JUMP_VOLTS_PER_SECOND
LIMIT_ROW = next(
    line for line in PAGE.splitlines() if line.startswith("| LED switch limit |")
)

# What the text may name although no table has it.
GIVEN = {
    "5 V",  # USB without a request for more
    "3.3 V",  # from the Pi's own regulator
    "15 W",
    "27 W",  # the two approved supplies
    f"{WRONG_SUPPLY_VOLTS:.0f} V",  # the highest wrong source
    f"{PI_WARNING_VOLTS:.2f} V",
    f"{HIGHEST_AT_PLUG.ripple_crest.volts:.3f} V",
    f"{RIPPLE_VOLTS:.3f} V",
    f"{RIPPLE_VOLTS / 2:.3f} V",
    f"{1000 * CHANNEL_AMPS_MAX:.0f} mA",
    f"{max(USB_CLIMBS) / 1000:.0f} V",  # in a millisecond, the fastest climb of a USB supply
    f"{1e6 * JUMP_SECONDS:.0f} µs",
    # The supplies up to which a load may vanish at once.
    f"{RIDES_THROUGH_VOLTS} V",
    f"{PI_5_RIDES_THROUGH_VOLTS} V",
    f"{RATED_27W.amps:.0f} A",  # the most that a normal supply gives into an overload
    f"{REFERENCE_VOLTS.typical:.2f} V",
    f"{LOWEST_THRESHOLD_VOLTS} V",  # of a transistor that may be fitted
    "10 °C",  # below zero, for the cold capacitor
}


@cache
def calculated() -> dict[str, Cells]:
    return {
        "### Limits": limits(),
        "### Voltages": voltages(),
        "### Raspberry Pi 5": raspberry_pi_5(),
        "### Highest and lowest moments": moments(),
    }


def wrong_figures(page: str) -> list[str]:
    """One line for each cell that differs, and for each other figure without a source."""
    problems: list[str] = []
    sourced = set(GIVEN)
    for heading, expected in calculated().items():
        shown = table(page, heading)
        problems += [
            f"{heading}, {cell}: the page has {shown.get(cell)}, "
            f"the calculation gives {expected.get(cell)}"
            for cell in dict.fromkeys([*expected, *shown])
            if shown.get(cell) != expected.get(cell)
        ]
        for cell, figures in expected.items():
            sourced |= values(f"{cell} {' '.join(figures)}")
    return problems + [
        f"{value} has no source" for value in sorted(values(page) - sourced)
    ]


def test_every_figure_on_the_page_is_the_calculated_one() -> None:
    assert wrong_figures(PAGE) == []


def noticed(old: str, new: str) -> list[str]:
    """The wrong figures that come from replacing a text on the page."""
    assert old in PAGE
    before = wrong_figures(PAGE)
    return [
        line for line in wrong_figures(PAGE.replace(old, new)) if line not in before
    ]


@pytest.mark.parametrize(
    ("old", "new", "named"),
    [
        ("0.547 / 0.607 / 0.676 A", "0.547 / 0.607 / 0.667 A", "LED switch limit"),
        ("5.527 to 5.706 V", "5.527 to 5.706 A", "Over-voltage trip"),
        ("4.565 / 4.529", "4.529 / 4.565", "4.743 V, cable loss on top | Pi held"),
        ("| 0.27 W in R8", "| Too much for R8", "rocker closed"),
        ("typical parts 87 °C", "typical parts 87 °C, 7 times", "that stays"),
        ("about 5.446 V", "about 5.33 V", "5.33 V has no source"),
    ],
    ids=["changed", "unit", "swapped", "gone", "without a unit", "in the text"],
)
def test_a_wrong_figure_is_named(old: str, new: str, named: str) -> None:
    first, *_ = noticed(old, new)
    assert named in first


def test_a_row_that_is_gone_or_new_is_named() -> None:
    [gone] = noticed(f"{LIMIT_ROW}\n", "")
    assert "LED switch limit" in gone
    [new] = noticed(LIMIT_ROW, f"{LIMIT_ROW}\n| Fuse | 3 |")
    assert "Fuse | Value: the page has ['3']" in new


def test_a_table_that_is_gone_or_ambiguous_is_refused() -> None:
    with pytest.raises(ValueError, match="no table below"):
        wrong_figures(PAGE.replace("### Limits", "### Limit"))
    with pytest.raises(ValueError, match="same name"):
        wrong_figures(PAGE.replace(LIMIT_ROW, f"{LIMIT_ROW}\n{LIMIT_ROW}"))
