"""Every figure in docs/power.md must be the one that the calculations give today.

The tables are compared by the names of their rows and columns, so a row that disappears, a new
row, and a number without a source are all noticed. Any other figure with a unit on the page
must be one from the tables, or a given value that is listed here.
"""

from functools import cache
from pathlib import Path

import pytest

from pcb.board.power.supply import HIGHEST_AT_PLUG, PI_WARNING_VOLTS, RIPPLE_VOLTS
from pcb.board.power.supply_faults import USB_CLIMBS
from pcb.board.power.wrong_supply import WRONG_SUPPLY_VOLTS
from pcb.board.tests.document_tables import Cells, table, values
from pcb.board.tests.power_figures import limits, moments, voltages
from shared.electronics.sk9822 import CHANNEL_AMPS_MAX

PAGE = (Path(__file__).resolve().parents[4] / "docs/power.md").read_text()
EFUSE_ROW = next(
    line for line in PAGE.splitlines() if line.startswith("| eFuse limit |")
)

# What the text may name although no table has it.
GIVEN = {
    "5 V",  # USB without a request for more
    "3.3 V",  # from the Pi's own regulator
    "15 W",
    "27 W",  # the two approved supplies
    f"{WRONG_SUPPLY_VOLTS:.0f} V",  # the highest wrong source
    f"{PI_WARNING_VOLTS:.2f} V",
    f"{HIGHEST_AT_PLUG.volts:.2f} V",
    f"{RIPPLE_VOLTS:.3f} V",
    f"{RIPPLE_VOLTS / 2:.3f} V",
    f"{1000 * CHANNEL_AMPS_MAX:.0f} mA",
    f"{max(USB_CLIMBS) / 1000:.0f} V",  # in a millisecond, the fastest climb of a USB supply
}


@cache
def calculated() -> dict[str, Cells]:
    return {
        "### Limits": limits(),
        "### Voltages": voltages(),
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
        ("2.26 / 2.57 / 2.82 A (", "2.26 / 2.57 / 2.80 A (", "eFuse limit"),
        ("5.445 to 5.660 V", "5.445 to 5.660 A", "Over-voltage trip"),
        ("4.542 / 4.506", "4.506 / 4.542", "4.743 V, cable loss on top | Pi held"),
        ("| 0.27 W in R8", "| Too much for R8", "rocker closed"),
        ("| 28 V, 3 A |", "| 28 V, 3 A, 7 times |", "Short on `+5V`"),
        ("about 5.435 V", "about 5.33 V", "5.33 V has no source"),
    ],
    ids=["changed", "unit", "swapped", "gone", "without a unit", "in the text"],
)
def test_a_wrong_figure_is_named(old: str, new: str, named: str) -> None:
    first, *_ = noticed(old, new)
    assert named in first


def test_a_row_that_is_gone_or_new_is_named() -> None:
    [gone] = noticed(f"{EFUSE_ROW}\n", "")
    assert "eFuse limit" in gone
    [new] = noticed(EFUSE_ROW, f"{EFUSE_ROW}\n| Fuse | 3 |")
    assert "Fuse | Value: the page has ['3']" in new


def test_a_table_that_is_gone_or_ambiguous_is_refused() -> None:
    with pytest.raises(ValueError, match="no table below"):
        wrong_figures(PAGE.replace("### Limits", "### Limit"))
    with pytest.raises(ValueError, match="same name"):
        wrong_figures(PAGE.replace(EFUSE_ROW, f"{EFUSE_ROW}\n{EFUSE_ROW}"))
