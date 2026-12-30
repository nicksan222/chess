"""The pages that somebody follows with a probe name the nets and values that the board has."""

import re
from pathlib import Path

from pcb.board.board import Board
from pcb.board.tests.printed_names_test import PROMISED_NETS
from pcb.board.tests.reading import OPEN, nets_of, placed_parts
from shared.components.screen_fuse import SCREEN_FUSE_OHMS
from shared.electronics.raspberry_pi_header import RaspberryPiHeaderPin

DOCS = Path(__file__).resolve().parents[4] / "docs"
HOST = (DOCS / "host.md").read_text(encoding="utf-8")
BRING_UP = (DOCS / "bring-up.md").read_text(encoding="utf-8")
ASSEMBLY = (DOCS / "assembly.md").read_text(encoding="utf-8")
BOARD = Board()
SOCKET = nets_of(BOARD, "J1")
TEST_PADS = {
    part.reference: nets_of(BOARD, part.reference)["1"]
    for part in placed_parts(BOARD)
    if part.reference.startswith("TP")
}


def printed(cell: str) -> list[str]:
    """The names between backticks in a cell of a table."""
    return [name[1] for name in re.finditer(r"`([^`]+)`", cell)]


def header_pins(page: str) -> dict[str, str]:
    """Net by pin. Pins that share one net stand in one row."""
    table = page.partition("\n## Header pins\n")[2].partition("\nA name that ends")[0]
    nets: dict[str, str] = {}
    for row in re.finditer(
        r"^\| (\d[\d, ]*) \|[^|]*\| ([^|]+) \|", table, re.MULTILINE
    ):
        pins = row[1].split(", ")
        names = printed(row[2]) or [OPEN]
        nets.update(
            zip(pins, names * len(pins) if len(names) == 1 else names, strict=True)
        )
    return nets


def gpio_numbers(page: str) -> dict[str, str]:
    """GPIO number by pin, from the same table."""
    table = page.partition("\n## Header pins\n")[2]
    rows = re.finditer(r"^\| (\d[\d, ]*) \| (\d[\d, ]*) \|", table, re.MULTILINE)
    return {
        pin: gpio
        for row in rows
        for pin, gpio in zip(row[1].split(", "), row[2].split(", "), strict=True)
    }


def pads_on_the_page(page: str) -> dict[str, str]:
    """Net by pad, from the table "Test pads"."""
    table = page.partition("\n## Test pads\n")[2].partition("\nThe console holes")[0]
    return {
        pad: PROMISED_NETS[name]
        for row in re.finditer(r"^\| (TP[^|]+) \| ([^|]+) \|", table, re.MULTILINE)
        for pad, name in zip(row[1].split(", "), printed(row[2]), strict=True)
    }


def joined_ends(page: str) -> list[set[str]]:
    """The nets at both ends of every row in step 2 that expects no resistance."""
    rows = re.finditer(
        r"^\| J1 pins? ([\d and]+) \| (TP\d+) \| Below 1 Ω", page, re.MULTILINE
    )
    return [
        {TEST_PADS[row[2]], *(SOCKET[pin] for pin in row[1].split(" and "))}
        for row in rows
    ]


def test_the_header_table_is_that_of_the_board() -> None:
    assert header_pins(HOST) == SOCKET


def test_the_gpio_column_is_that_of_the_header() -> None:
    assert gpio_numbers(HOST) == {
        pin.value: str(pin.gpio) for pin in RaspberryPiHeaderPin if pin.gpio is not None
    }


def test_the_table_of_the_test_pads_is_that_of_the_board() -> None:
    assert pads_on_the_page(BRING_UP) == TEST_PADS


def test_every_named_pad_on_the_page_carries_that_net() -> None:
    named = list(re.finditer(r"(TP\d+) `([^`]+)`", BRING_UP))
    assert named
    for pad, name in (match.groups() for match in named):
        assert PROMISED_NETS[name] == TEST_PADS[pad], f"{pad} `{name}`"


def test_step_2_measures_between_points_of_one_net() -> None:
    assert joined_ends(BRING_UP) == [{"+3V3"}, {"+5V"}, {"GND"}]
    # The other end of the series resistor behind the console hole RX.
    assert "| J8 `RX` | J1 pin 10 | 1 kΩ | " in BRING_UP
    assert SOCKET["10"] == "UART_RX"


def test_the_pages_accept_every_fuse_that_the_screen_may_have() -> None:
    reading = "0.3 to 3.5 Ω"
    assert f"| TP10 `+5V` | J5 pin 1 | {reading}, " in BRING_UP
    assert f"first one, reads {reading} to TP10" in BRING_UP
    assert f"The one of `VCC`, the first, reads {reading}\n   to TP10" in ASSEMBLY
    least, most = (float(value) for value in reading.removesuffix(" Ω").split(" to "))
    # Two contacts and a wire of the ribbon add at most 0.2 ohm (assumed).
    assert least < SCREEN_FUSE_OHMS[0]
    assert SCREEN_FUSE_OHMS[1] + 0.2 <= most
