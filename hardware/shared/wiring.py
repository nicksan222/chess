"""Tool-independent board coordinates, nets, buses, and host pin assignments.

Schematic and PCB implementations consume this contract instead of owning
parallel naming and mapping decisions.

Role: the naming authority for electrical nets and the Pi GPIO assignments, plus the
square -> (Hall bank, expander channel) mapping. The PCB assemblies, schematic
generator and tests import these names; the firmware's hand-maintained pin
declarations (`apps/firmware/src/hardware/pins.rs`) must be kept in step with the GPIO
numbers and directions here (`tests/test_firmware_pins.py` compares them net by net).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from .dimensions import HALL_BANKS
from .electronics.raspberry_pi_header import (
    FIVE_VOLT_PINS,
    GROUND_PINS,
    THREE_VOLT_PINS,
    RaspberryPiHeaderPin,
)
from .hall_banks import HallBank, SquarePosition

# --- Supply nets ------------------------------------------------------------
THREE_VOLT_NET = "+3V3"  # From the Pi: sensors and expanders.
FIVE_VOLT_NET = "+5V"  # Behind the input switch: the Pi, the LED switch and the screen.
SCREEN_SUPPLY_NET = "SCREEN_5V"  # From +5V through the resettable fuse to the screen.
GROUND_NET = "GND"


class HostSignal(StrEnum):
    """Every signal between the Pi and the board; the value is the net at the Pi's pin.

    The two SPI outputs of the screen and of the LEDs pass a series resistor next to the
    Pi, and the console input passes one at its pad: `behind_series_resistor` names the
    net on the far side. At the ribbon of the screen every line passes another resistor, and
    the touch bus a level shifter: see `behind_cable_resistor` and `on_the_screen_side`.
    """

    I2C_SDA = "I2C_SDA"  # Sensors only.
    I2C_SCL = "I2C_SCL"
    TOUCH_SDA = "TOUCH_SDA"
    TOUCH_SCL = "TOUCH_SCL"
    TOUCH_INT_N = "TOUCH_INT_N"
    TOUCH_RST_N = "TOUCH_RST_N"
    LCD_MOSI = "LCD_MOSI"
    LCD_MISO = "LCD_MISO"
    LCD_SCLK = "LCD_SCLK"
    LCD_CS_N = "LCD_CS_N"
    LCD_DC = "LCD_DC"
    LCD_RST_N = "LCD_RST_N"
    LCD_BL_PWM = "LCD_BL_PWM"
    LED_DATA = "LED_DATA"
    LED_CLK = "LED_CLK"
    LED_EN = "LED_EN"
    LED_FAULT_N = "LED_FAULT_N"
    UART_TX = "UART_TX"
    UART_RX = "UART_RX"


# BCM GPIO number of every signal. The buses sit where the Pi's kernel drivers put them:
# I2C1 on 2/3, SPI0 on 8-11, SPI1 on 18-21, PWM on 13, the console on 14/15. The touch bus
# is a software I2C bus on 23/24, so a stuck touch chip cannot block the sensors.
HOST_GPIO: Mapping[HostSignal, int] = MappingProxyType(
    {
        HostSignal.I2C_SDA: 2,
        HostSignal.I2C_SCL: 3,
        HostSignal.TOUCH_SDA: 23,
        HostSignal.TOUCH_SCL: 24,
        HostSignal.TOUCH_INT_N: 4,
        HostSignal.TOUCH_RST_N: 17,
        HostSignal.LCD_MOSI: 10,
        HostSignal.LCD_MISO: 9,
        HostSignal.LCD_SCLK: 11,
        HostSignal.LCD_CS_N: 8,
        HostSignal.LCD_DC: 25,
        HostSignal.LCD_RST_N: 27,
        HostSignal.LCD_BL_PWM: 13,
        HostSignal.LED_DATA: 20,
        HostSignal.LED_CLK: 21,
        HostSignal.LED_EN: 26,
        HostSignal.LED_FAULT_N: 16,
        HostSignal.UART_TX: 14,
        HostSignal.UART_RX: 15,
    }
)


class Direction(StrEnum):
    """What the Pi does with a line. The values are the names in the firmware's `pins.rs`."""

    INPUT = "Input"
    OUTPUT = "Output"
    OPEN_DRAIN = "InputOutput"


# Both ends pull an I2C line low. The touch chip, the screen's data output, the LED switch and
# the console adapter drive the four inputs of the Pi.
HOST_DIRECTIONS: Mapping[HostSignal, Direction] = MappingProxyType(
    {
        HostSignal.I2C_SDA: Direction.OPEN_DRAIN,
        HostSignal.I2C_SCL: Direction.OPEN_DRAIN,
        HostSignal.TOUCH_SDA: Direction.OPEN_DRAIN,
        HostSignal.TOUCH_SCL: Direction.OPEN_DRAIN,
        HostSignal.TOUCH_INT_N: Direction.INPUT,
        HostSignal.TOUCH_RST_N: Direction.OUTPUT,
        HostSignal.LCD_MOSI: Direction.OUTPUT,
        HostSignal.LCD_MISO: Direction.INPUT,
        HostSignal.LCD_SCLK: Direction.OUTPUT,
        HostSignal.LCD_CS_N: Direction.OUTPUT,
        HostSignal.LCD_DC: Direction.OUTPUT,
        HostSignal.LCD_RST_N: Direction.OUTPUT,
        HostSignal.LCD_BL_PWM: Direction.OUTPUT,
        HostSignal.LED_DATA: Direction.OUTPUT,
        HostSignal.LED_CLK: Direction.OUTPUT,
        HostSignal.LED_EN: Direction.OUTPUT,
        HostSignal.LED_FAULT_N: Direction.INPUT,
        HostSignal.UART_TX: Direction.OUTPUT,
        HostSignal.UART_RX: Direction.INPUT,
    }
)
# The Pi starts these two with a pull-down. The boot settings of the image pull them up, so
# that the bus rests high until its driver loads.
PULLED_UP_AT_BOOT = (HostSignal.TOUCH_SDA, HostSignal.TOUCH_SCL)
# The SPI1 driver claims these two as chip select and MISO, so nothing else may use them.
SPI1_CLAIMED_GPIO = (18, 19)
# The Pi reads an add-on board's EEPROM on these at boot; the board never connects them.
ID_EEPROM_GPIO = (0, 1)
# Linux bus numbers: /dev/i2c-1 and /dev/i2c-7. Bus 7, because the Pi 4 already uses 3 to 6.
SENSOR_BUS = 1
TOUCH_BUS = 7


def _header_net(pin: RaspberryPiHeaderPin) -> str | None:
    """Net of one header pin, or None for a pin the board leaves open."""
    for net, pins in (
        (THREE_VOLT_NET, THREE_VOLT_PINS),
        (FIVE_VOLT_NET, FIVE_VOLT_PINS),
        (GROUND_NET, GROUND_PINS),
    ):
        if pin in pins:
            return net
    return next(
        (signal.value for signal, gpio in HOST_GPIO.items() if gpio == pin.gpio), None
    )


# What each of the 40 pins connects to; None stays open.
HEADER_NETS: Mapping[RaspberryPiHeaderPin, str | None] = MappingProxyType(
    {pin: _header_net(pin) for pin in RaspberryPiHeaderPin}
)

# --- LED chain --------------------------------------------------------------
# The Pi drives 3.3 V SPI into a buffer; the chain itself runs at 5 V from LED_5V, which
# the LED switch derives from +5V when the Pi drives LED_EN high. The names follow the
# signal: LED_DATA (Pi), LED_DATA_R (behind its resistor), LED_DATA_IN (behind the next one,
# at the buffer input), LED_DATA_BUF (buffer output), LED_DATA_5V (first LED).
LED_SUPPLY_NET = "LED_5V"
LED_DATA_INPUT_NET = "LED_DATA_IN"
LED_CLOCK_INPUT_NET = "LED_CLK_IN"
LED_DATA_BUFFER_NET = "LED_DATA_BUF"
LED_CLOCK_BUFFER_NET = "LED_CLK_BUF"
LED_DATA_NET = "LED_DATA_5V"
LED_CLOCK_NET = "LED_CLK_5V"

# Signals with a series resistor. The fast ones have it at the Pi: 33 ohm for the LEDs and
# 56 ohm for the screen. The console input has 1 kohm at its pad, because a serial adapter
# keeps its output high while the Pi has no supply.
# LED_EN has one as well, but its far side is the board's own net LED_SWITCH_EN.
SIGNALS_WITH_SERIES_RESISTOR = (
    HostSignal.LCD_SCLK,
    HostSignal.LCD_MOSI,
    HostSignal.LED_CLK,
    HostSignal.LED_DATA,
    HostSignal.UART_RX,
)
# These have one where their track meets the ribbon of the screen. The lines that the Pi moves
# have 330 ohm there, which round the edges and limit what a ribbon plugged one pin off pushes
# into the Pi. The two outputs of the screen have 1 kohm, because the module may run while the
# Pi has no 3.3 V.
SIGNALS_WITH_CABLE_RESISTOR = (
    HostSignal.LCD_CS_N,
    HostSignal.LCD_RST_N,
    HostSignal.LCD_DC,
    HostSignal.LCD_MOSI,
    HostSignal.LCD_SCLK,
    HostSignal.LCD_BL_PWM,
    HostSignal.LCD_MISO,
    HostSignal.TOUCH_SDA,
    HostSignal.TOUCH_SCL,
    HostSignal.TOUCH_RST_N,
    HostSignal.TOUCH_INT_N,
)
# The screen module pulls these two up to its 5 V. Behind the resistor of each line, a MOSFET
# keeps that from the Pi.
SIGNALS_WITH_LEVEL_SHIFTER = (HostSignal.TOUCH_SDA, HostSignal.TOUCH_SCL)


def behind_series_resistor(signal: HostSignal) -> str:
    """Net on the far side of a signal's series resistor, seen from the Pi."""
    if signal not in SIGNALS_WITH_SERIES_RESISTOR:
        raise ValueError(f"{signal} has no net behind a series resistor")
    return f"{signal}_R"


def behind_cable_resistor(signal: HostSignal) -> str:
    """Net on the ribbon's side of a resistor at the ribbon.

    It ends at the ribbon, or for the touch bus at the level shifter in front of it.
    """
    if signal not in SIGNALS_WITH_CABLE_RESISTOR:
        raise ValueError(f"{signal} has no resistor at the ribbon")
    return f"{signal}_CABLE"


def on_the_screen_side(signal: HostSignal) -> str:
    """Net of a touch bus line on the 5 V side of its level shifter."""
    if signal not in SIGNALS_WITH_LEVEL_SHIFTER:
        raise ValueError(f"{signal} has no level shifter")
    return f"{signal}_5V"


def led_link_nets(left: SquarePosition, right: SquarePosition) -> tuple[str, str]:
    """Name the data and clock link between two LEDs, such as LED_DATA_H1_TO_H2.

    Each LED-to-LED hop needs its own pair of nets because the chain is
    daisy-chained: one LED's output is a different net from the next LED's input.
    """
    link = f"{left.name}_TO_{right.name}"
    return (f"LED_DATA_{link}", f"LED_CLOCK_{link}")


@dataclass(frozen=True, slots=True)
class ExpanderChannel:
    """The GPIO-expander bank and P0–P7 channel assigned to a square."""

    bank: HallBank
    pin_index: int


def parse_square(name: str) -> SquarePosition:
    """Convenience alias so net/mapping callers need not import hall_banks."""
    return SquarePosition.parse(name)


def sense_net(square_name: str) -> str:
    """Name of the net carrying one square's Hall output (e.g. SQ_E4).

    The same string is used by the schematic, routing and tests, so renaming it
    here renames the net everywhere.
    """
    return f"SQ_{square_name}"


def expander_of(position: SquarePosition) -> ExpanderChannel:
    """Bank and P0–P7 channel owning this square.

    Linear search is fine: 8 banks x 8 members, run only at build time.
    """
    for bank in HALL_BANKS:
        for pin_index, member in enumerate(bank.members):
            if member == position:
                return ExpanderChannel(bank, pin_index)
    raise ValueError(
        f"invalid square coordinates {(position.file_index, position.rank)}"
    )
