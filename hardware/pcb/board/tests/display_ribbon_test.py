"""The ribbon joins every pin of the screen to the net that this pin needs.

The names at the screen come from the maker's schematic, the places of its pins from the
maker's drawing, and the board side from KiCad. The ribbon runs straight from one row of pins
to the other, so a wire keeps its place in the row.
"""

from collections.abc import Mapping
from dataclasses import replace

import pytest

from pcb.board.board import Board
from pcb.board.tests.reading import OPEN
from pcb.components.connectors.strip_fixture import NativeLand, native_lands
from shared.dimensions import screen_on_board_xy
from shared.electronics.references import ComponentReference as Ref

# MSP3526, schematic of 2023-03-27, header P2: pin and name. The same names are printed beside
# the pins on the back of the module. Behind them the net that this pin needs. The module pulls
# SD_CS up itself.
SCREEN = """
 1 VCC      SCREEN_5V
 2 GND      GND
 3 LCD_CS   LCD_CS_N_CABLE
 4 LCD_RST  LCD_RST_N_CABLE
 5 LCD_RS   LCD_DC_CABLE
 6 SDI      LCD_MOSI_CABLE
 7 SCK      LCD_SCLK_CABLE
 8 LED      LCD_BL_PWM_CABLE
 9 SDO      LCD_MISO_CABLE
10 CTP_SCL  TOUCH_SCL_5V
11 CTP_RST  TOUCH_RST_N_CABLE
12 CTP_SDA  TOUCH_SDA_5V
13 CTP_INT  TOUCH_INT_N_CABLE
14 SD_CS    open
"""
NEEDED = {
    int(pin): (name, net)
    for pin, name, net in map(str.split, SCREEN.strip().splitlines())
}
# The drawing, seen from the glass with the pins at the left end: pin 1 lies above the middle
# line by six and a half steps of 2.54 mm.
PIN_COLUMN_MM, FIRST_PIN_Y_MM, STEP_MM = 2.0, 44.26, 2.54
# Chosen, no sheet gives it: a quarter of the way to the next pin.
ALIGNED_MM = STEP_MM / 4

type Pins = Mapping[int, NativeLand]


@pytest.fixture(scope="module")
def pins() -> Pins:
    lands = native_lands(Board(), Ref.DISPLAY_CONNECTOR)
    return {int(number): land for number, land in lands.items()}


def nets_at_the_screen(pins: Pins, *, module_turned: bool = False) -> dict[int, str]:
    """The net that the ribbon brings to each pin of the screen."""
    nets: dict[int, str] = {}
    for number in NEEDED:
        place = 14 - number if module_turned else number - 1
        _, y_mm = screen_on_board_xy((PIN_COLUMN_MM, FIRST_PIN_Y_MM - place * STEP_MM))
        facing = [
            land.net or OPEN
            for land in pins.values()
            if abs(land.y_mm - y_mm) < ALIGNED_MM
        ]
        nets[number] = " and ".join(facing) or "no pin"
    return nets


def wrong_nets(nets: Mapping[int, str]) -> dict[int, str]:
    """The pins of the screen that get another net than they need."""
    return {
        pin: f"{name} gets {nets[pin]}, needs {needed}"
        for pin, (name, needed) in NEEDED.items()
        if nets[pin] != needed
    }


def test_every_pin_of_the_screen_gets_its_net(pins: Pins) -> None:
    assert not wrong_nets(nets_at_the_screen(pins))


def test_a_header_that_counts_from_the_other_end_is_found(pins: Pins) -> None:
    nets = nets_at_the_screen(pins, module_turned=True)
    assert wrong_nets(nets).keys() == NEEDED.keys()


def test_two_exchanged_lines_are_found(pins: Pins) -> None:
    exchanged = {
        **pins,
        6: replace(pins[6], net="LCD_DC_CABLE"),
        5: replace(pins[5], net="LCD_MOSI_CABLE"),
    }
    assert wrong_nets(nets_at_the_screen(exchanged)) == {
        5: "LCD_RS gets LCD_MOSI_CABLE, needs LCD_DC_CABLE",
        6: "SDI gets LCD_DC_CABLE, needs LCD_MOSI_CABLE",
    }


def test_a_header_that_is_one_pin_off_is_found(pins: Pins) -> None:
    """The ribbon would then lie askew, or its plug would leave a pin free."""
    lower = {
        number: replace(land, y_mm=land.y_mm - STEP_MM) for number, land in pins.items()
    }
    wrong = wrong_nets(nets_at_the_screen(lower))
    assert wrong[1] == "VCC gets no pin, needs SCREEN_5V"
    assert wrong[2] == "GND gets SCREEN_5V, needs GND"
