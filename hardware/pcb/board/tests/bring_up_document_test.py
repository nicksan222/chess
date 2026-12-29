"""The figures of docs/bring-up.md that come from a calculation must be those of today.

These are the reading that shows the thickness of the inner copper, and the table of the narrow
places. A page with an old figure would call a wrong board normal.
"""

from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.copper_checks import CELL_MM
from pcb.board.nets import BoardNet
from pcb.board.piece_field import (
    MagnetType,
    SeatedPieces,
    empty_square_fields,
    occupied_square_fields,
)
from pcb.board.power.supply import (
    FIVE_VOLT_PLANE_OHMS,
    HIGHEST_AT_PLUG,
    LOWEST_BEHIND_CABLE,
    PI_LIMITED_AMPS,
    RIPPLE_VOLTS,
    dark_led_volts,
    rail_voltages,
)
from pcb.board.stackup import COPPER_MM, SIGNALS
from pcb.board.tests.document_tables import Cells, table
from pcb.board.tests.power_figures import EFUSE_LIMIT
from pcb.harness import Endpoint
from pcb.harness.checks.pcbnew.ampacity import RailModel
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import (
    LED_FRAME_AMPS_MAX,
    SUPPLY_MIN_VOLTS,
    SUPPLY_RECOMMENDED_MAX_VOLTS,
)
from shared.tests.test_spi_clocks import TRANSFERS

from .clock_edges_test import DISPLAY_CLOCK_HZ
from .piece_field_test import SURELY_RELEASES, SURELY_SWITCHES

PAGE = (Path(__file__).resolve().parents[4] / "docs/bring-up.md").read_text()
COPPER_STEP = "### With a load of 1.9 A"
NARROW_PLACES = "## Narrow places"
# Pins 2 and 4 of the header bring +5V to the Pi, and to the load of the bench step.
PI_PINS = tuple(Endpoint(Ref.HOST_GPIO_HEADER, pin) for pin in ("2", "4"))
TEST_PAD = Endpoint("TP18", "1")


def loss_millivolts(
    routed_file: Path,
    amps: float,
    at: tuple[Endpoint, ...],
    celsius: float = 60.0,
    inner_copper: float = 1.0,
) -> float:
    """What +5V loses between the eFuse and a pin while the Pi's two pins carry a current.

    ``inner_copper`` is the share of its thickness that the copper inside the board has.
    """
    efuse = next(
        pin
        for pin in Board().net_members(BoardNet.FIVE_VOLTS)
        if pin.reference == Ref.INPUT_EFUSE
    )
    copper = {
        layer: thickness if layer in SIGNALS else thickness * inner_copper
        for layer, thickness in COPPER_MM.items()
    }
    return RailModel(copper, celsius, CELL_MM).drop_mv(
        pcbnew.LoadBoard(str(routed_file)),
        BoardNet.FIVE_VOLTS,
        efuse,
        dict.fromkeys(PI_PINS, amps / len(PI_PINS)),
        at,
    )


def reading(routed_file: Path, celsius: float, inner_copper: float = 1.0) -> float:
    """What a meter shows between TP18 and pin 2 at 1.9 A, in millivolts."""
    to_pin, to_pad = (
        loss_millivolts(routed_file, 1.9, (end,), celsius, inner_copper)
        for end in (PI_PINS[0], TEST_PAD)
    )
    return to_pin - to_pad


@pytest.fixture(scope="module")
def calculated(routed_file: Path) -> dict[str, Cells]:
    cold, warm = (reading(routed_file, celsius) for celsius in (25, 60))
    thin = reading(routed_file, 25, inner_copper=0.5)
    noted = 12
    assert warm < noted < thin

    led_volts = rail_voltages(
        LOWEST_BEHIND_CABLE, PI_LIMITED_AMPS, LED_FRAME_AMPS_MAX
    ).farthest_led
    dark_volts = dark_led_volts(HIGHEST_AT_PLUG)
    most_amps = EFUSE_LIMIT.maximum
    loss = loss_millivolts(routed_file, most_amps, PI_PINS)
    counted = 1000 * FIVE_VOLT_PLANE_OHMS * most_amps

    board, magnet, seated = Board(), MagnetType.approved(), SeatedPieces.approved()
    under_piece = min(occupied_square_fields(board, magnet, seated).values())
    empty = max(empty_square_fields(board, magnet, seated).values())
    return {
        COPPER_STEP: {
            "TP18 and pin 2 of J1 | What it shows": [
                "2",
                f"{cold:.1f} mV",
                "25",
                f"{warm:.1f} mV",
                "60",
                f"{noted} mV",
                f"{int(thin)} mV",
            ],
        },
        NARROW_PLACES: {
            "Voltage at the farthest LED, with the weakest allowed supply and the loss of "
            "its cable | How little": [
                f"{led_volts:.3f} V",
                f"{1000 * (led_volts - SUPPLY_MIN_VOLTS):.1f} mV",
                f"{SUPPLY_MIN_VOLTS} V",
            ],
            "A supply at the top of its tolerance | How little": [
                f"{dark_volts:.2f} V",
                f"{dark_volts + RIPPLE_VOLTS / 2:.2f} V",
                f"{SUPPLY_RECOMMENDED_MAX_VOLTS} V",
            ],
            "Loss in the copper from the eFuse to the Pi | How little": [
                f"{loss:.1f} mV",
                f"{most_amps:.2f} A",
                f"{counted:.1f} mV",
            ],
            "Magnet of a piece, all tolerances against it | How little": [
                f"{under_piece:.2f} mT",
                f"{SURELY_SWITCHES} mT",
            ],
            "Magnets around an empty square, all 31 other pieces | How little": [
                f"{empty:.2f} mT",
                f"{SURELY_RELEASES} mT",
            ],
            f"Picture transfer at {DISPLAY_CLOCK_HZ / 1e6:g} MHz | How little": [
                f"{1000 / TRANSFERS[0].cycle_ns_min:.2f} MHz",
            ],
        },
    }


def wrong_figures(page: str, calculated: dict[str, Cells]) -> list[str]:
    """One line for each calculated cell that the page does not have like this."""
    return [
        f"{heading}, {cell}: the page has {shown.get(cell)}, "
        f"the calculation gives {expected}"
        for heading, cells in calculated.items()
        for shown in (table(page, heading),)
        for cell, expected in cells.items()
        if shown.get(cell) != expected
    ]


def test_every_calculated_figure_on_the_page_is_that_of_today(
    calculated: dict[str, Cells],
) -> None:
    assert wrong_figures(PAGE, calculated) == []
    assert f"The picture is sent at {DISPLAY_CLOCK_HZ / 1e6:g} MHz" in PAGE


@pytest.mark.parametrize(
    ("right", "old", "named"),
    [
        ("8.5 mV", "17.1 mV", "TP18 and pin 2"),
        ("4.506 V", "4.502 V", "farthest LED"),
        ("19.7 mV", "33.8 mV", "from the eFuse to the Pi"),
        ("4.88 mT", "4.91 mT", "Magnet of a piece"),
        ("transfer at 12.5 MHz", "transfer at 13.9 MHz", "Picture transfer"),
    ],
)
def test_an_old_figure_is_named(
    calculated: dict[str, Cells], right: str, old: str, named: str
) -> None:
    assert right in PAGE
    [problem] = wrong_figures(PAGE.replace(right, old), calculated)
    assert named in problem
