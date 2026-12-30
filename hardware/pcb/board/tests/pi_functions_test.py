"""Each function of the Raspberry Pi ends at the chip pin that needs it, across every part.

The walk starts at a header pin and goes through series resistors, through the LED buffer and
the MOSFETs of the touch bus, over the ribbon and through the buffer of the screen module. It
says nothing about levels, and what lies in the module is read from its schematic, not from a
sample.
"""

import pytest

from pcb.board.board import Board
from pcb.board.signals.levels.raspberry_pi import PI_LINES
from pcb.board.tests.faults import miswired
from pcb.board.tests.reading import OPEN, nets_of, placed_parts
from pcb.harness.components.resistor import Resistor

BOARD = Board()

# Header pin, GPIO, its function and the end of the line. The first three are from "GPIO on
# Raspberry Pi" and BCM2835 peripherals, table 6-31. "line" is a plain input or output. U6 is
# the first LED: pin 1 takes the data and pin 2 the clock (SK9822-001 B/1, page 4).
FUNCTIONS = """
 3  GPIO2   I2C1_SDA   expander.SDA
 5  GPIO3   I2C1_SCL   expander.SCL
 7  GPIO4   line       touch.INT
 8  GPIO14  TXD0       console.TX
10  GPIO15  RXD0       console.RX
11  GPIO17  line       touch.RST
13  GPIO27  line       panel.RST
16  GPIO23  line       touch.SDA
18  GPIO24  line       touch.SCL
19  GPIO10  SPI0_MOSI  panel.SDA
21  GPIO9   SPI0_MISO  panel.SDO
22  GPIO25  line       panel.RS
23  GPIO11  SPI0_SCLK  panel.SCL
24  GPIO8   SPI0_CE0   panel.CS
33  GPIO13  PWM1       backlight
36  GPIO16  line       led_switch.FAULT
37  GPIO26  line       led_switch.EN
38  GPIO20  SPI1_MOSI  U6.1
40  GPIO21  SPI1_SCLK  U6.2
"""
ROWS = [row.split() for row in FUNCTIONS.strip().splitlines()]
ENDS = {header_pin: end for header_pin, _, _, end in ROWS}

# What a pin of the board leads to, by product and pin number. Others keep their own name.
CHIP_PINS = {
    "TCA9554": {"14": "expander.SCL", "15": "expander.SDA"},  # TI SCPS233E, page 4.
    "LED_CURRENT_SWITCH": {"3": "led_switch.EN", "4": "led_switch.FAULT"},  # SLVS841G.
    "UART_PADS": {"2": "console.TX", "3": "console.RX"},  # `docs/host.md`.
    # MSP3526, schematic of 2023-03-27: header P2, then buffer U2 or a transistor, then the
    # flat cables of the panel and of the touch controller.
    "DISPLAY_CONNECTOR": {
        "3": "panel.CS",
        "4": "panel.RST",
        "5": "panel.RS",
        "6": "panel.SDA",
        "7": "panel.SCL",
        "8": "backlight",
        "9": "panel.SDO",
        "10": "touch.SCL",
        "11": "touch.RST",
        "12": "touch.SDA",
        "13": "touch.INT",
    },
}
# The two used channels of the buffer, input to output: TI SCLS264R, table 4-1.
BUFFER = {"2": "3", "5": "6"}
# From the source of a level shifter to its drain: onsemi BSS138LT1/D, page 1.
LEVEL_SHIFTER = {"2": "3"}
PASSING = ("AHCT125", "TOUCH_BUS_MOSFET")
# These parts sit beside a line. It does not pass or end at them.
BESIDE = ("CAP_", "COPPER_TEST_PAD", "TOUCH_ESD_ARRAY", "PI_SOCKET")
RAILS = {"VBUS", "+5V", "LED_5V", "SCREEN_5V", "+3V3", "GND"}


def ends_of(header_pin: str) -> set[str]:
    """Every chip pin that the line of a header pin leads to."""
    parts = {part.reference: part for part in placed_parts(BOARD)}
    wiring = {reference: nets_of(BOARD, reference) for reference in parts}
    ends: set[str] = set()
    ahead, seen = [wiring["J1"][header_pin]], {OPEN, *RAILS}
    while ahead:
        net = ahead.pop()
        if net in seen:
            continue
        seen.add(net)
        for reference, nets in wiring.items():
            product = parts[reference].definition.product.key
            for pin in (pin for pin, joined in nets.items() if joined == net):
                if isinstance(parts[reference], Resistor):
                    ahead += nets.values()
                elif product == "AHCT125" and pin in BUFFER:
                    ahead.append(nets[BUFFER[pin]])
                elif product == "TOUCH_BUS_MOSFET" and pin in LEVEL_SHIFTER:
                    ahead.append(nets[LEVEL_SHIFTER[pin]])
                elif product not in PASSING and not product.startswith(BESIDE):
                    end = CHIP_PINS.get(product, {}).get(pin)
                    ends.add(end or f"{reference}.{pin}")
    return ends


@pytest.mark.parametrize("header_pin", ENDS)
def test_each_function_ends_at_its_chip_pin(header_pin: str) -> None:
    assert ends_of(header_pin) == {ENDS[header_pin]}


def test_the_table_has_every_line_of_the_pi() -> None:
    assert {gpio: header_pin for header_pin, gpio, _, _ in ROWS} == {
        f"GPIO{gpio}": line.header_pin for gpio, line in PI_LINES.items()
    }


NOTHING: set[str] = set()


@pytest.mark.parametrize(
    ("fault", "header_pin", "ends"),
    [
        (
            {"U1.14": "I2C_SDA", "U1.15": "I2C_SCL"},
            "3",
            {"expander.SDA", "expander.SCL"},
        ),
        ({"J5.10": "TOUCH_SDA_5V", "J5.12": "TOUCH_SCL_5V"}, "16", {"touch.SCL"}),
        ({"Q10.3": "TOUCH_SCL_5V", "Q11.3": "TOUCH_SDA_5V"}, "18", {"touch.SDA"}),
        ({"Q10.3": "open"}, "16", NOTHING),
        ({"J5.13": "TOUCH_SDA_5V", "J5.12": "TOUCH_INT_N_CABLE"}, "7", {"touch.SDA"}),
        (
            {"J5.4": "TOUCH_RST_N_CABLE", "J5.11": "LCD_RST_N_CABLE"},
            "13",
            {"touch.RST"},
        ),
        ({"J5.7": "LCD_MOSI_CABLE", "J5.6": "LCD_SCLK_CABLE"}, "23", {"panel.SDA"}),
        ({"U5.3": "LED_CLK_BUF", "U5.6": "LED_DATA_BUF"}, "38", {"U6.2"}),
        ({"J1.38": "LED_CLK", "J1.40": "LED_DATA"}, "40", {"U6.1"}),
        ({"J8.2": "UART_RX", "J8.3": "UART_TX"}, "8", {"console.RX"}),
        ({"R27.2": "open"}, "19", NOTHING),
        ({"R36.2": "open"}, "19", NOTHING),
        ({"R13.2": "LED_FAULT_N"}, "37", {"led_switch.FAULT"}),
        ({"HS1.2": "LCD_DC"}, "22", {"panel.RS", "HS1.2"}),
    ],
    ids=str,
)
def test_a_line_that_ends_elsewhere_is_noticed(
    fault: dict[str, str], header_pin: str, ends: set[str]
) -> None:
    with miswired(BOARD, fault):
        assert ends_of(header_pin) == ends
