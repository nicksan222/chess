"""The figures of docs/bring-up.md that come from a calculation must be those of today.

These are the resistances of a board without power, the voltages at which it switches on and off,
the loss in the input switch, the reading that shows the thickness of the inner copper, the currents
of the LEDs, and the table of the narrow places. A page with an old figure would call a wrong board
normal, or a good one wrong.
"""

import math
import re
from collections.abc import Iterable, Iterator
from itertools import permutations
from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.copper_checks import CELL_MM
from pcb.board.layout import OUTLINE
from pcb.board.nets import BoardNet
from pcb.board.piece_field import (
    MagnetType,
    SeatedPieces,
    empty_square_fields,
    occupied_square_fields,
)
from pcb.board.power.input_switch import (
    JUNCTION_C_MAX,
    ON_RESISTANCE_OHMS_MAX,
    approved_overvoltage_window,
)
from pcb.board.power.led_supply import led_frame_amps
from pcb.board.power.node_voltages import Link, node_volts, resistor_links
from pcb.board.power.rocker import RockerNetwork, rocker_thresholds
from pcb.board.power.supply import (
    FIVE_VOLT_PLANE_OHMS,
    HIGHEST_AT_PLUG,
    INPUT_COPPER_OHMS,
    LOWEST_BEHIND_CABLE,
    PATH_AMPS,
    PI_LIMITED_AMPS,
    RIPPLE_VOLTS,
    dark_led_volts,
    rail_voltages,
)
from pcb.board.power.supply_faults import (
    HIGHEST_15W,
    HIGHEST_27W,
    PI_5_RIDES_THROUGH_VOLTS,
    PI_VOLTS_ABSOLUTE_MAX,
    USB_CLIMBS,
    WORN_AND_COLD_BULK,
    highest_runaway_volts,
)
from pcb.board.power.switch_state import CLOSED_ROCKER
from pcb.board.stackup import COPPER_MM, SIGNALS
from pcb.board.tests.board_states import joined_pins
from pcb.board.tests.document_tables import Cells, table
from pcb.board.tests.reading import placed_parts
from pcb.board.tests.switch_heat_test import hottest_mix_c
from pcb.harness import Endpoint, Net
from pcb.harness.checks.pcbnew.ampacity import RailModel
from pcb.harness.components.capacitor import Capacitor
from shared.components.display_ribbon import (
    DISPLAY_RIBBON_HOUSING_DEEPEST_MM,
    DISPLAY_RIBBON_HOUSING_MM,
    DISPLAY_RIBBON_WIRE_DIAMETER_MM,
)
from shared.components.screen_fuse import SCREEN_FUSE_OHMS
from shared.components.touchscreen import (
    TOUCHSCREEN_GLASS,
    TOUCHSCREEN_GLASS_FRONT_Z_MM,
    TOUCHSCREEN_HOLES_MM,
)
from shared.dimensions import SCREEN_CABLE_RESERVE_Z_MM, layout_bodies
from shared.dimensions.layout_model import violations
from shared.dimensions.raspberry_pi import PI_4B
from shared.electronics.display_connector import DISPLAY_CLOCK_HZ_MAX
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import (
    LED_FRAME_AMPS_MAX,
    SUPPLY_MIN_VOLTS,
    SUPPLY_RECOMMENDED_MAX_VOLTS,
)
from shared.tests.test_spi_clocks import TRANSFERS

from .piece_field_test import SURELY_RELEASES, SURELY_SWITCHES

DOCS = Path(__file__).resolve().parents[4] / "docs"
PAGE = (DOCS / "bring-up.md").read_text()
WORDS = " ".join(PAGE.split())
# The page with the request, which is a quotation: every line of it begins with a mark.
ORDER = " ".join(
    (DOCS / "fabrication.md").read_text(encoding="utf-8").replace("\n>", " ").split()
)
RESISTANCES = "## Step 2: resistance, still without power"
FIRST_POWER = "## Step 3: first power, without Pi and screen"
LEDS = "## Step 7: LEDs"
SWITCH_DEAD = "## If the input switch does not work"
THRESHOLDS = "### Where the board switches on and off"
COPPER_STEP = "### With a load of 1.9 A"
NARROW_PLACES = "## Narrow places"
# Pins 2 and 4 of the header bring +5V to the Pi, and to the load of the bench step.
PI_PINS = tuple(Endpoint(Ref.HOST_GPIO_HEADER, pin) for pin in ("2", "4"))
TEST_PAD = Endpoint("TP18", "1")
# The most that a good board loses between TP13 and TP18 at 1.9 A, rounded up.
SWITCH_LOSS_VOLTS = 0.06

BOARD = Board()
RESISTORS = tuple(resistor_links(BOARD).values())
# Where step 2 gives a single value, it accepts this share more or less.
OHMS_ROOM, FARADS_ROOM = 0.10, 0.25
# How far a good board may read off. The resistors are 1 % parts, and a simple meter adds 2 %. The
# ceramic capacitors are 10 % parts and lose some more with age.
OHMS_ERROR, FARADS_ERROR = 0.03, 0.19
# The page calls less than this a short, and more than the other between two joined points a gap.
SHORT_OHMS, JOINED_OHMS = 100.0, 1.0
UNITS = {"Ω": 1.0, "kΩ": 1e3, "µF": 1e-6}
# The name of a part or a test pad, or a number of a pin.
PROBED = re.compile(r"\b[A-Z]+\d+|(?<= )\d+")


def loss_millivolts(
    routed_file: Path,
    amps: float,
    at: tuple[Endpoint, ...],
    celsius: float = 60.0,
    inner_copper: float = 1.0,
) -> float:
    """What +5V loses between the input switch and a pin while the Pi's two pins carry a current.

    ``inner_copper`` is the share of its thickness that the copper inside the board has.
    """
    switch = next(
        pin
        for pin in Board().net_members(BoardNet.FIVE_VOLTS)
        if pin.reference == Ref.INPUT_SWITCH
    )
    copper = {
        layer: thickness if layer in SIGNALS else thickness * inner_copper
        for layer, thickness in COPPER_MM.items()
    }
    return RailModel(copper, celsius, CELL_MM).drop_mv(
        pcbnew.LoadBoard(str(routed_file)),
        BoardNet.FIVE_VOLTS,
        switch,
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


def rocker_contact_volts() -> float:
    """The voltage at the closed power switch, with the 5.10 V of the bench supply."""
    supplies: dict[Net, float] = {
        BoardNet.GROUND: 0.0,
        BoardNet.VBUS: 5.10,
        BoardNet.FIVE_VOLTS: 5.10,
    }
    return node_volts([*RESISTORS, CLOSED_ROCKER], supplies)[BoardNet.ROCKER_ON]


def ohms_between(links: Iterable[Link], first: Net, second: Net) -> float:
    """What a meter reads through the resistors alone. The chips can only lower it."""
    if first == second:
        return 0.0
    links = tuple(links)
    volts = node_volts(links, {first: 1.0, second: 0.0})
    amps = sum(
        abs(volts[link.first] - volts[link.second]) / link.ohms
        for link in links
        if first in (link.first, link.second)
    )
    return 1 / amps if amps > 1e-9 else math.inf


def farads_between(first: Net, second: Net) -> float:
    """The capacitors between two nets, also those with a small resistor in series."""
    return sum(
        part.capacitance_farads
        for part in placed_parts(BOARD)
        if isinstance(part, Capacitor)
        for near, far in permutations(joined_pins(part).values())
        if near == first and ohms_between(RESISTORS, far, second) <= 1e3
    )


def step_2(page: str) -> Iterator[tuple[str, str, str]]:
    """Both points and the expected reading of every row."""
    text = page.partition(f"\n{RESISTANCES}\n")[2].partition("\n|---|---|---|---|\n")[2]
    for line in text.partition("\n\n")[0].splitlines():
        first, second, expected, _ = (cell.strip() for cell in line.split("|")[1:-1])
        yield first, second, expected


def probed(first: str, second: str) -> Iterator[tuple[Net, Net]]:
    """The nets that the probes touch in a row, pair by pair."""
    parts = {part.reference: joined_pins(part) for part in placed_parts(BOARD)}
    if first.startswith("One end of "):
        one_end, other_end = parts[first.removeprefix("One end of ")].values()
        yield one_end, other_end
        return
    red, black = (
        # A test pad has a single pin.
        [parts[reference][pin] for pin in pins or ["1"]]
        for point in (first, second)
        for reference, *pins in (
            [name[0] for name in PROBED.finditer(point.replace("`RX`", "pin 3"))],
        )
    )
    yield from zip(red, black * len(red) if len(black) == 1 else black, strict=True)


def accepted(text: str) -> tuple[float, float]:
    """The range of a cell in ohms or farads: "2 to 24 kΩ", "Above 1 kΩ" or a single value."""
    cell = re.search(r"([Aa]bove |Below )?(?:([\d.]+) to )?([\d.]+) (k?Ω|µF)", text)
    assert cell is not None, text
    limit, least, most, unit = cell.groups()
    value = float(most) * UNITS[unit]
    if limit:
        return (0.0, value) if limit == "Below " else (value, math.inf)
    if least:
        return float(least) * UNITS[unit], value
    room = FARADS_ROOM if unit == "µF" else OHMS_ROOM
    return (1 - room) * value, (1 + room) * value


def good_board(first: Net, second: Net, unit: str) -> tuple[float, float]:
    """The lowest and the highest reading of a good board, with a simple meter."""
    if unit == "F":
        farads = farads_between(first, second)
        return (1 - FARADS_ERROR) * farads, (1 + FARADS_ERROR) * farads
    readings = [
        ohms_between([*RESISTORS, fuse], first, second)
        for ohms in SCREEN_FUSE_OHMS
        for fuse in (Link(BoardNet.FIVE_VOLTS, BoardNet.SCREEN_5V, ohms),)
    ]
    return (1 - OHMS_ERROR) * min(readings), (1 + OHMS_ERROR) * max(readings)


def limits_and_readings(
    page: str,
) -> Iterator[tuple[str, tuple[float, float], tuple[float, float]]]:
    """Every pair of points of step 2: its row, what that accepts, and what a good board reads."""
    for first, second, expected in step_2(page):
        for ends in probed(first, second):
            reads = good_board(*ends, "F" if "µF" in expected else "Ω")
            yield f"{first} to {second}: {expected}", accepted(expected), reads


def good_boards_refused(page: str) -> list[str]:
    """The rows of step 2 that would stop a good board."""
    return [
        f"{row}, but a good board reads {lowest:.3g} to {highest:.3g}"
        for row, (least, most), (lowest, highest) in limits_and_readings(page)
        if lowest < least or highest > most
    ]


def bad_boards_passed(page: str) -> list[str]:
    """The rows of step 2 that would let a bridge, a gap or a wrong part pass.

    "Above" has no upper end, because the resistors alone give only the highest possible reading.
    """
    return [
        f"{row}, but a good board reads {lowest:.3g} to {highest:.3g}"
        for row, (least, most), (lowest, highest) in limits_and_readings(page)
        if least < min(lowest / 2, SHORT_OHMS)
        or (2 * highest or JOINED_OHMS) < most < math.inf
    ]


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
    loss = loss_millivolts(routed_file, PATH_AMPS, PI_PINS)
    counted = 1000 * FIVE_VOLT_PLANE_OHMS * PATH_AMPS
    rocker = rocker_thresholds(RockerNetwork.approved())
    trip = approved_overvoltage_window()
    behind_rocker = f"{rocker_contact_volts():.1f} V"
    runaway_volts = highest_runaway_volts(WORN_AND_COLD_BULK, USB_CLIMBS)

    board, magnet, seated = Board(), MagnetType.approved(), SeatedPieces.approved()
    under_piece = min(occupied_square_fields(board, magnet, seated).values())
    empty = max(empty_square_fields(board, magnet, seated).values())
    return {
        FIRST_POWER: {
            "Switch on, wait a second | TP12": [behind_rocker],
            "Switch on, wait a second | TP11": [behind_rocker],
        },
        SWITCH_DEAD: {"TP11 `ROCKER ON` | Expected": [behind_rocker]},
        LEDS: {
            f"`python3 leds.py {command}` | Current on top of step 5": [
                f"{math.ceil(100 * led_frame_amps(brightness)) / 100:.2f} A"
            ]
            for command, brightness in {
                "0 1 0 0 0": 0,
                "64 1 255 255 255": 1,
                "64 3 255 255 255": 3,
            }.items()
        },
        THRESHOLDS: {
            f"{turn} | Calculated": [f"{volts.minimum:.2f} to {volts.maximum:.2f} V"]
            for turn, volts in {
                "Down from 5.1 V": rocker.falling,
                "Up again": rocker.rising,
                "Further up, never above 5.75 V": trip,
            }.items()
        },
        COPPER_STEP: {
            "TP13 and TP18 | At most": [f"{SWITCH_LOSS_VOLTS} V"],
            "TP18 and pin 2 of J1 | What it shows": [
                "2",
                f"{cold:.1f} mV",
                "25 °C",
                f"{warm:.1f} mV",
                "60 °C",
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
            "Over-voltage trip | How little": [
                f"{HIGHEST_AT_PLUG.ripple_crest.volts:.3f} V",
                f"{trip.minimum:.3f} V",
                f"{PI_5_RIDES_THROUGH_VOLTS} V",
            ],
            "Supply that runs away | How little": [
                f"{runaway_volts:.2f} V",
                f"{PI_VOLTS_ABSOLUTE_MAX} V",
            ],
            "Short on `+5V` that stays | How little": [
                f"{hottest_mix_c(HIGHEST_15W):.0f} °C",
                "15 W",
                f"{hottest_mix_c(HIGHEST_27W):.0f} °C",
                "27 W",
                f"{JUNCTION_C_MAX:.0f} °C",
            ],
            "Loss in the copper from the input switch to the Pi | How little": [
                f"{loss:.1f} mV",
                f"{PATH_AMPS:.0f} A",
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
            f"Picture transfer at {DISPLAY_CLOCK_HZ_MAX / 1e6:g} MHz | How little": [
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
    assert f"The picture is sent at {DISPLAY_CLOCK_HZ_MAX / 1e6:g} MHz" in PAGE


def test_step_2_passes_a_good_board() -> None:
    assert good_boards_refused(PAGE) == []
    assert (
        f"a resistance may be {100 * OHMS_ROOM:.0f} % off and a capacitance "
        f"{100 * FARADS_ROOM:.0f} %"
    ) in WORDS


@pytest.mark.parametrize(
    ("right", "wrong", "named"),
    [
        ("| 2 to 25 kΩ |", "| 2 to 23 kΩ |", "TP13 `VBUS` to TP9"),
        ("| Climbs, ends above 1 kΩ |", "| Climbs, ends above 1000 kΩ |", "TP10"),
        ("| 386 Ω each |", "| 330 Ω each |", "J1 pins 19 and 23"),
        ("| About 48 kΩ |", "| About 60 kΩ |", "J1 pin 37"),
        ("0.3 to 3.5 Ω, after", "0.3 to 3.0 Ω, after", "J5 pin 1"),
        ("J5 pins 6 and 7", "J5 pins 7 and 6", "J1 pins 19 and 23"),
        ("Above 7.5 µF", "Above 9 µF", "set to capacitance"),
    ],
)
def test_a_row_that_stops_a_good_board_is_named(
    right: str, wrong: str, named: str
) -> None:
    assert right in PAGE
    [problem] = good_boards_refused(PAGE.replace(right, wrong))[:1]
    assert named in problem


def test_step_2_stops_a_bad_board() -> None:
    assert bad_boards_passed(PAGE) == []


@pytest.mark.parametrize(
    ("right", "wrong", "named"),
    [
        ("`+5V` | Above 1 kΩ", "`+5V` | Above 1 Ω", "TP8 `+3V3` to TP10"),
        ("| Climbs, ends above 1 kΩ |", "| Climbs, ends above 1 Ω |", "TP10 `+5V` to"),
        ("| 2 to 25 kΩ |", "| 0.01 to 25 kΩ |", "TP13 `VBUS` to TP9"),
        ("| 2 to 25 kΩ |", "| 2 to 250 kΩ |", "TP13 `VBUS` to TP9"),
        ("0.7 to 1.5 Ω, after", "0.7 to 150 Ω, after", "One end of R33"),
        ("0.3 to 3.5 Ω, after", "0 to 3.5 Ω, after", "J5 pin 1"),
        ("TP8 | Below 1 Ω", "TP8 | Below 100 Ω", "J1 pin 1 to TP8"),
        ("| Above 100 kΩ |", "| Above 10 Ω |", "J5 pins 12 and 10"),
    ],
)
def test_a_row_that_passes_a_bad_board_is_named(
    right: str, wrong: str, named: str
) -> None:
    assert right in PAGE
    [problem] = bad_boards_passed(PAGE.replace(right, wrong))[:1]
    assert named in problem


def test_a_missing_capacitor_at_the_input_is_noticed() -> None:
    [least] = [
        accepted(expected)[0]
        for first, _, expected in step_2(PAGE)
        if "µF" in expected and first.startswith("TP13")
    ]
    both = farads_between(BoardNet.VBUS, BoardNet.GROUND)
    assert (1 + FARADS_ERROR) * both / 2 < least
    # A meter with a higher voltage opens D2 and counts C160 as well. Then the reading passes
    # without the missing part, and only the look at the joints finds it.
    behind_d2 = farads_between(BoardNet.COMPARATOR_SUPPLY, BoardNet.GROUND)
    assert both / 2 + behind_d2 > least
    look = PAGE.partition("\n## Step 1: look\n")[2].partition("\n## ")[0]
    assert "R33 and C141 beside D1: both ends are soldered" in look
    assert "With more than about half a volt the meter also counts C160" in WORDS


def test_the_power_switch_reads_as_the_page_says() -> None:
    limits = re.search(
        r"the red probe on TP12 and the black one on TP11 you read below 1 Ω when it is on, "
        r"and between (\d+) and (\d+) kΩ when it is off",
        WORDS,
    )
    assert limits is not None
    least, most = (1e3 * float(limit) for limit in limits.groups())
    off = ohms_between(RESISTORS, BoardNet.ROCKER_SUPPLY, BoardNet.ROCKER_ON)
    assert (1 + OHMS_ERROR) * off < most < 1.1 * off
    # A meter that wakes the comparators reads less from VBUS to ground. The first row of the table
    # says how much less is still fine, and the resistors at both sides of the switch add to it.
    _, _, first_row = next(step_2(PAGE))
    awake = accepted(first_row)[0] + sum(
        ohms_between(RESISTORS, *ends)
        for ends in (
            (BoardNet.VBUS, BoardNet.ROCKER_SUPPLY),
            (BoardNet.ROCKER_ON, BoardNet.GROUND),
        )
    )
    assert 0.9 * awake < least < (1 - OHMS_ERROR) * awake


def test_the_resistor_of_the_bench_reads_as_the_page_says() -> None:
    limits = re.search(r"TP10 to TP9 reads between (\S+) and (\S+) kΩ", WORDS)
    assert limits is not None
    least, most = (1e3 * float(limit) for limit in limits.groups())
    lowest, highest = (
        ohms_between(
            [*RESISTORS, Link(BoardNet.FIVE_VOLTS, BoardNet.GROUND, ohms)],
            BoardNet.FIVE_VOLTS,
            BoardNet.GROUND,
        )
        for ohms in (950.0, 1050.0)  # A common 1 kohm resistor is a 5 % part.
    )
    assert 0.8 * lowest < least < (1 - OHMS_ERROR) * lowest
    assert (1 + OHMS_ERROR) * highest < most < 1.1 * highest


def test_the_drawing_shows_every_pin_where_the_board_has_it() -> None:
    drawing = (DOCS / "images/pins-from-above.svg").read_text(encoding="utf-8")
    # The part comes from the hidden name, and the pin from the number that a reader sees.
    shown = {
        f"{number[1]}-{number[4]}": (float(number[2]), float(number[3]))
        for number in re.finditer(
            r'id="(J\d)-\d+" x="(\S+)" y="(\S+)">(\d+)</text>', drawing
        )
    }
    # 8 units are 1 mm. A number stands 3.5 units lower than the middle of its pin.
    places = {
        f"{part.reference}-{pin}": (8 * (at.x_mm - 36), 8 * (-136 - at.y_mm) + 3.5)
        for part in placed_parts(BOARD)
        if part.reference in ("J1", "J5")
        for pin in part.pins
        for at in (part.pin_position(pin),)
    }
    assert shown.keys() == places.keys()
    for name, place in places.items():
        assert math.dist(shown[name], place) < 0.2, name

    # The two openings help to find the pins. The drawing cuts the one of the screen off.
    for name, opening in zip(
        ("screen-opening", "pi-opening"), OUTLINE.cutouts, strict=True
    ):
        rect = re.search(
            rf'id="{name}" x="(\S+)" y="(\S+)" width="(\S+)" height="(\S+)"', drawing
        )
        assert rect is not None
        left, top, width, height = map(float, rect.groups())
        right_and_front = (
            8 * (opening.center.x_mm + opening.width_mm / 2 - 36),
            8 * (-136 - opening.center.y_mm + opening.height_mm / 2),
        )
        assert math.dist((left + width, top + height), right_and_front) < 0.2, name


def test_the_deepest_ribbon_housing_leaves_the_wires_room(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Below the plug at the screen the wires turn aside before they meet the floor."""
    length, thickness, usual = DISPLAY_RIBBON_HOUSING_MM
    deepest = (length, thickness, DISPLAY_RIBBON_HOUSING_DEEPEST_MM)
    assert usual < deepest[2]
    monkeypatch.setattr(layout_bodies, "DISPLAY_RIBBON_HOUSING_MM", deepest)
    assert violations(PI_4B) == ()
    plug, _ = layout_bodies.ribbon_plugs(layout_bodies.CONTRACT)
    lowest_wire = SCREEN_CABLE_RESERVE_Z_MM[0] + DISPLAY_RIBBON_WIRE_DIAMETER_MM / 2
    assert plug.z_mm[0] - lowest_wire > DISPLAY_RIBBON_WIRE_DIAMETER_MM


def test_the_sample_is_compared_with_the_contract() -> None:
    left, right = sorted({x_mm for x_mm, _ in TOUCHSCREEN_HOLES_MM})
    lower, upper = sorted({y_mm for _, y_mm in TOUCHSCREEN_HOLES_MM})
    glass_left, glass_right = TOUCHSCREEN_GLASS.x_mm
    glass_lower, glass_upper = TOUCHSCREEN_GLASS.y_mm
    ends = {round(gap, 1) for gap in (glass_left - left, right - glass_right)}
    sides = {round(gap, 1) for gap in (lower - glass_lower, glass_upper - upper)}
    assert (ends, sides) == ({3.5}, {3.0})
    assert "glass: 3.5 mm at both short ends, 3.0 mm at both long sides" in ORDER

    holes = f"{right - left:.1f} x {upper - lower:.1f} mm"
    long_side, short_side = glass_right - glass_left, glass_upper - glass_lower
    glass = f"{long_side:.1f} x {short_side:.1f} mm"
    height = f"{-TOUCHSCREEN_GLASS_FRONT_Z_MM:.1f} mm"
    assert (
        f"The four holes: {holes} from middle to middle. The glass: {glass}. From the glass to "
        f"the back of the circuit board, without the parts on it: {height}. Each within 0.2 mm."
    ) in ORDER
    for size in (holes, height, f"{long_side:.2f} x {short_side:.1f} mm"):
        assert f'"limit": "{size}, 0.2 mm more or less"' in PAGE

    deepest = f"{DISPLAY_RIBBON_HOUSING_DEEPEST_MM:g} mm"
    assert f"Each of its two housings is at most {deepest} deep" in ORDER
    assert (
        f"housings of the ribbon are about {DISPLAY_RIBBON_HOUSING_MM[2]:.0f} mm deep, at "
        f"most {deepest}"
    ) in WORDS
    assert f'"limit": "at most {deepest}"' in PAGE


def test_nothing_that_depends_on_the_screen_is_made_before_its_sample() -> None:
    """The posts of the case and the opening of the plate are made for its sizes."""
    assert (
        "Before you make the circuit boards and print the case and the plate" in ORDER
    )
    assert "before it makes the boards and prints the case and the plate" in ORDER


def test_the_limit_for_the_input_switch_passes_every_good_one_and_no_worse() -> None:
    most = 1.9 * (ON_RESISTANCE_OHMS_MAX + INPUT_COPPER_OHMS)
    assert 0.9 * SWITCH_LOSS_VOLTS < most < SWITCH_LOSS_VOLTS


@pytest.mark.parametrize(
    ("right", "old", "named"),
    [
        ("3.73 to 3.96 V", "3.82 to 4.11 V", "Down from 5.1 V"),
        ("8.7 mV", "17.1 mV", "TP18 and pin 2"),
        ("4.529 V", "4.506 V", "farthest LED"),
        ("16.5 mV", "33.8 mV", "from the input switch to the Pi"),
        ("4.88 mT", "4.91 mT", "Magnet of a piece"),
        ("transfer at 9 MHz", "transfer at 12.5 MHz", "Picture transfer"),
    ],
)
def test_an_old_figure_is_named(
    calculated: dict[str, Cells], right: str, old: str, named: str
) -> None:
    assert right in PAGE
    [problem] = wrong_figures(PAGE.replace(right, old), calculated)
    assert named in problem
