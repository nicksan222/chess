"""Pictures arrive at the screen through its ribbon, whatever moves on the wires beside them.

The ribbon has no data sheet and a single ground wire, so `ribbon.py` lists what is assumed.
All of its corners are calculated here with every strength of an output from the strongest
Raspberry Pi to the weakest. These are calculated limits and no measurements.
"""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, replace
from functools import cache

import pytest

from pcb.board.signals.clock_edges import MODULE_INPUT, PI_OUTPUT
from pcb.board.signals.picture_transfer import (
    Arrival,
    Swing,
    arrival_seconds,
    noise_between_transfers,
    send,
)
from pcb.board.signals.ribbon import (
    RIBBONS,
    SCREEN_LINES,
    Corner,
    ScreenLine,
    corners,
    responses,
)
from shared.electronics.display_connector import DISPLAY_CLOCK_HZ_MAX
from shared.electronics.display_connector import DisplayConnectorPin as Pin
from shared.tests.test_firmware_leds import LEDS, firmware_constant

DISPLAY_DRIVER = (LEDS.parent / "display/st7796.rs").read_text()

# 74LVC245A, Nexperia Rev. 13, table 7 at 3.0 to 3.6 V: a delay is 1.5 to 6.3 ns. The 1.0 ns that
# the sheet gives as the difference between two gates only holds for edges of the same direction.
BUFFER_SKEW_SECONDS = 6.3e-9 - 1.5e-9
# ST7796S V1.0, page 54: the data is there this long before the clock rises and stays as long
# after it. The clock stays at each level, and the chip select comes this long before it.
SETUP_SECONDS = HOLD_SECONDS = 10e-9
PULSE_SECONDS = MODULE_INPUT.pulse_seconds
SELECT_SETUP_SECONDS = 15e-9
# A clock edge that steps back counts twice if the input sees it. The sheet of the buffer names
# Schmitt-trigger inputs without a number. Texas Instruments gives about 100 mV for the same
# family: SCBA010A, page 1-20. Half of it is allowed.
TURNS_BACK_VOLTS = 0.05

type Lines = Mapping[Pin, ScreenLine]


@dataclass(frozen=True)
class Outcome:
    corner: Corner
    arrival: Arrival
    # On the clock while no picture is sent, with one of the resting lines moving.
    clock_noise: Swing
    select_seconds: float


def outcomes(lines: Lines, among: Iterable[Corner], hertz: float) -> Iterator[Outcome]:
    for corner in among:
        answers = responses(corner, lines)
        yield Outcome(
            corner,
            send(answers, hertz),
            noise_between_transfers(answers, Pin.CLOCK),
            arrival_seconds(answers, Pin.DISPLAY_SELECT_N),
        )


def problems(outcome: Outcome, hertz: float) -> Iterator[str]:
    """Everything that the module does not get in one corner."""
    arrival = outcome.arrival
    lowest, highest = MODULE_INPUT.rating_volts
    rise = MODULE_INPUT.low_volts
    drop = PI_OUTPUT.volts - MODULE_INPUT.high_volts
    for name, seconds, least in (
        ("setup", arrival.setup_seconds, SETUP_SECONDS),
        ("hold", arrival.hold_seconds, HOLD_SECONDS),
        ("clock high", arrival.high_seconds, PULSE_SECONDS),
        ("clock low", arrival.low_seconds, PULSE_SECONDS),
    ):
        left = seconds - BUFFER_SKEW_SECONDS
        if left < least:
            yield f"{name} {1e9 * left:.1f} ns"
    if arrival.turns_back_volts > TURNS_BACK_VOLTS:
        yield f"clock turns back by {arrival.turns_back_volts:.2f} V"
    if not lowest < arrival.lowest_volts < arrival.highest_volts < highest:
        yield f"peaks {arrival.lowest_volts:.2f} and {arrival.highest_volts:.2f} V"
    for pin, swing in (*arrival.resting.items(), (Pin.CLOCK, outcome.clock_noise)):
        if swing.up > rise or swing.down > drop:
            yield f"noise on {pin.name} +{swing.up:.2f} -{swing.down:.2f} V"
    # Assumed: the Pi moves the chip select at least one clock period before the first clock.
    # The driver does so in a step of its own, which takes far longer.
    left = 1 / hertz - outcome.select_seconds - BUFFER_SKEW_SECONDS
    if left < SELECT_SETUP_SECONDS:
        yield f"chip select {1e9 * left:.1f} ns"


def check(found: Iterable[Outcome], hertz: float) -> None:
    wrong = [
        f"{problem} at {outcome.corner}"
        for outcome in found
        for problem in problems(outcome, hertz)
    ]
    if wrong:
        raise ValueError("\n".join(wrong))


@cache
def on_the_board() -> tuple[Outcome, ...]:
    return tuple(outcomes(SCREEN_LINES, corners(), DISPLAY_CLOCK_HZ_MAX))


def changed(pins: Iterable[Pin], **values: float) -> Lines:
    """The lines of the board with other parts in some of them."""
    return {
        pin: replace(line, **values) if pin in pins else line
        for pin, line in SCREEN_LINES.items()
    }


# The strongest and fastest output with the lightest input, and the weakest with the heaviest.
STRONG = tuple(Corner(ribbon, 9.8, 1e-9, 1, 4e-12) for ribbon in RIBBONS)
WEAK = tuple(Corner(ribbon, 200.0, 3e-9, 0, 15e-12) for ribbon in RIBBONS)


def check_faulty(
    lines: Lines, among: Iterable[Corner], hertz: float = DISPLAY_CLOCK_HZ_MAX
) -> None:
    check(outcomes(lines, among, hertz), hertz)


def test_the_firmware_sends_pictures_at_a_clock_that_the_ribbon_passes() -> None:
    assert (
        firmware_constant(DISPLAY_DRIVER, "WRITE_HERTZ")
        <= DISPLAY_CLOCK_HZ_MAX
        < 1 / 66e-9  # ST7796S V1.0, page 54.
    )


def test_a_picture_arrives_through_any_ribbon_from_any_pi() -> None:
    check(on_the_board(), DISPLAY_CLOCK_HZ_MAX)


def test_every_limit_of_what_is_not_known_is_calculated() -> None:
    """Eight ribbons and five outputs; two limits for the edge, the tracks and the input."""
    assert len(on_the_board()) == 8 * 5 * 2**3
    assert {*STRONG, *WEAK} <= {outcome.corner for outcome in on_the_board()}


FAST_LINES = (Pin.CLOCK, Pin.DATA_TO_DISPLAY)


@pytest.mark.parametrize(
    ("lines", "among", "finding"),
    [
        # Without resistors at the ribbon the neighbours reach the other level.
        (
            changed(SCREEN_LINES, at_ribbon_ohms=0.1),
            STRONG,
            "noise on TOUCH_RESET_N",
        ),
        # With 33 ohm at the Pi, as the LEDs have, a change of the data turns the clock around.
        (changed(FAST_LINES, at_pi_ohms=33.0), STRONG, "clock turns back by 0.08 V"),
        # Two resistors of 330 ohm in a row are too slow for a weak Pi, and so is a kilohm.
        (changed(FAST_LINES, at_pi_ohms=330.0), WEAK, "clock low"),
        (changed((Pin.CLOCK,), at_ribbon_ohms=1000.0), WEAK, "clock low"),
        (changed((Pin.DATA_TO_DISPLAY,), at_ribbon_ohms=1000.0), WEAK, "setup"),
        # The backlight switches while a picture is sent.
        (changed((Pin.BACKLIGHT,), board_farads=1.2e-12), STRONG, "hold"),
        # The touch bus falls from 5 V, and nothing but its resistors slows it down.
        (
            changed((Pin.TOUCH_CLOCK, Pin.TOUCH_DATA), at_ribbon_ohms=0.1),
            STRONG,
            "noise on TOUCH_RESET_N",
        ),
    ],
    ids=[
        "no resistors at the ribbon",
        "33 ohm at the Pi",
        "330 ohm at the Pi",
        "1 kohm in the clock",
        "1 kohm in the data",
        "no capacitor at the backlight",
        "no resistors in the touch bus",
    ],
)
def test_a_wrong_part_at_the_ribbon_is_noticed(
    lines: Lines, among: tuple[Corner, ...], finding: str
) -> None:
    with pytest.raises(ValueError, match=finding):
        check_faulty(lines, among)


def test_a_clock_that_the_screen_alone_would_take_is_too_fast_for_the_ribbon() -> None:
    with pytest.raises(ValueError, match="clock low"):
        check_faulty(SCREEN_LINES, WEAK, 1 / 80e-9)
