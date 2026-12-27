"""Tool-independent board coordinates, nets, buses, and host pin assignments.

Schematic and PCB implementations consume this contract instead of owning
parallel naming and mapping decisions.

Role: the naming authority for electrical nets and the Pi GPIO assignments, plus the
square -> (Hall bank, expander channel) mapping. The PCB assemblies, schematic
generator and tests import these names; the firmware's hand-maintained pin
declarations (`apps/firmware/src/hardware/pins.rs`) must be kept in step with the GPIO
numbers here (`tests/test_firmware_pins.py` compares them net by net).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from .dimensions import HALL_BANKS
from .electronics.raspberry_pi_header import (
    RaspberryPiHeaderComponent,
    RaspberryPiHeaderPin,
)
from .hall_banks import HallBank, SquarePosition

# --- Supply nets ------------------------------------------------------------
THREE_VOLT_NET = "+3V3"  # From the Pi: screen, sensors and expanders.
FIVE_VOLT_NET = "+5V"  # Behind the eFuse: the Pi and the LED switch.
GROUND_NET = "GND"


class HostSignal(StrEnum):
    """Every signal between the Pi and the board; the value is the net at the Pi's pin.

    The two SPI outputs of the screen and of the LEDs pass a series resistor next to the
    Pi: `behind_series_resistor` names the net on its far side.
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
# Every GPIO used by the board.
ASSIGNED_GPIO = tuple(HOST_GPIO.values())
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
        (THREE_VOLT_NET, RaspberryPiHeaderComponent.three_volt_pins()),
        (FIVE_VOLT_NET, RaspberryPiHeaderComponent.five_volt_pins()),
        (GROUND_NET, RaspberryPiHeaderComponent.ground_pins()),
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

# --- Sensor bus -------------------------------------------------------------
# Eight compact Hall banks have the bus to themselves. Acquisition is polled.
# One expander per bank, so the count follows the bank layout rather than a literal.
EXPANDER_COUNT = len(HALL_BANKS)
SDA_NET = HostSignal.I2C_SDA.value
SCL_NET = HostSignal.I2C_SCL.value

# --- LED chain --------------------------------------------------------------
# The Pi drives 3.3 V SPI into a buffer; the chain itself runs at 5 V from LED_5V, which
# the LED switch derives from +5V when the Pi drives LED_EN high. The names follow the
# signal: LED_DATA (Pi), LED_DATA_R (behind its resistor), LED_DATA_BUF (buffer output),
# LED_DATA_5V (first LED).
LED_SUPPLY_NET = "LED_5V"
LED_ENABLE_NET = HostSignal.LED_EN.value
LED_DATA_BUFFER_NET = "LED_DATA_BUF"
LED_CLOCK_BUFFER_NET = "LED_CLK_BUF"
LED_DATA_NET = "LED_DATA_5V"
LED_CLOCK_NET = "LED_CLK_5V"

# Signals with a series resistor at the Pi: 56 ohm for the screen, 33 ohm for the LEDs.
SERIES_TERMINATED_SIGNALS = (
    HostSignal.LCD_SCLK,
    HostSignal.LCD_MOSI,
    HostSignal.LED_CLK,
    HostSignal.LED_DATA,
)


def behind_series_resistor(signal: HostSignal) -> str:
    """Net on the far side of a signal's series resistor at the Pi."""
    if signal not in SERIES_TERMINATED_SIGNALS:
        raise ValueError(f"{signal} has no series resistor")
    return f"{signal}_R"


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
