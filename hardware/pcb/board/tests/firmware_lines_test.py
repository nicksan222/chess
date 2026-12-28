"""The firmware uses each line of the Pi in the way that the level tables assume.

Read from its source text: the level that an output starts with, and that the firmware pulls
its inputs up. That the Pi then does so can only be measured. The shared tests compare the
direction of every line and the pulls at boot.
"""

import re
from pathlib import Path

import pytest

from pcb.board.signals.levels.raspberry_pi import PULLED_UP_BY_FIRMWARE
from shared.wiring import HOST_GPIO

FIRMWARE = Path(__file__).resolve().parents[4] / "apps/firmware"
PINS = (FIRMWARE / "src/hardware/pins.rs").read_text()
DEVICES = (FIRMWARE / "src/devices.rs").read_text()
LINES = (FIRMWARE / "src/hardware/linux_gpio.rs").read_text()

# The lines that the firmware opens itself, in the order of the source. Kernel drivers own the
# others. Outputs start at the level that does nothing: a low reset would reset, and a high
# enable would light the LEDs.
OPENED = """
Output data_command High
Output reset        High
Input  interrupt    pulled up
Output reset        High
Output enable       Low
Input  fault        pulled up
"""


def opened(source: str) -> str:
    """The lines that are opened, laid out as in the table above."""
    calls = re.finditer(
        r"(?P<kind>Input|Output)Line::open"
        r"\(\w+, &pins\.(?P<name>\w+)(, PinState::(?P<level>\w+))?\)",
        source,
    )
    rows = [
        f"{call['kind']:6} {call['name']:12} {call['level'] or 'pulled up'}\n"
        for call in calls
    ]
    return "\n" + "".join(rows)


def test_every_opened_line_starts_at_its_safe_level() -> None:
    assert opened(DEVICES) == OPENED
    assert DEVICES.count("Line::open(") == len(OPENED.strip().splitlines())


def pulled_up_by_firmware(pins: str, lines: str) -> set[int]:
    """The inputs that no kernel driver owns, if the firmware pulls its inputs up."""
    if "with_bias(Bias::PullUp)" not in lines:
        return set()
    names = re.findall(r"Input  (\w+)", OPENED)
    declared = re.finditer(r"pub (?P<name>\w+): Pin<(?P<gpio>\d+), Input>", pins)
    return {int(line["gpio"]) for line in declared if line["name"] in names}


def test_the_firmware_pulls_its_own_inputs_up() -> None:
    expected = {HOST_GPIO[signal] for signal in PULLED_UP_BY_FIRMWARE}
    assert pulled_up_by_firmware(PINS, LINES) == expected
    without = LINES.replace("with_bias(Bias::PullUp)", "with_bias(Bias::Disabled)")
    assert not pulled_up_by_firmware(PINS, without)


@pytest.mark.parametrize(
    ("right", "wrong"),
    [
        ("&pins.enable, PinState::Low", "&pins.enable, PinState::High"),
        ("&pins.reset, PinState::High", "&pins.reset, PinState::Low"),
    ],
)
def test_a_wrong_start_is_noticed(right: str, wrong: str) -> None:
    assert right in DEVICES
    assert opened(DEVICES.replace(right, wrong)) != OPENED
