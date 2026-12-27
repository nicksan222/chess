"""Typed Raspberry Pi 40-pin header and its human-readable board legend.

Role: the Pi header pinout as an enum (pin number -> function), shared by the PCB assembly,
the pin-type and firmware-parity tests and the silkscreen legend. A name ends in the BCM
GPIO number where there is one; `shared/wiring.py` maps the same pins to nets.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

from shared.components import PI_SOCKET
from shared.electronics.base import ElectronicComponent


class RaspberryPiHeaderPin(StrEnum):
    """All 40 Pi header pins by function (supply, ground, signal), numbered as on the Pi."""

    THREE_VOLTS_THREE = "1"
    FIVE_VOLTS = "2"
    I2C_SDA_GPIO2 = "3"
    FIVE_VOLTS_ALT = "4"
    I2C_SCL_GPIO3 = "5"
    GROUND_6 = "6"
    TOUCH_INT_N_GPIO4 = "7"
    UART_TX_GPIO14 = "8"
    GROUND_9 = "9"
    UART_RX_GPIO15 = "10"
    TOUCH_RST_N_GPIO17 = "11"
    SPI1_CE0_GPIO18 = "12"
    LCD_RST_N_GPIO27 = "13"
    GROUND_14 = "14"
    SPARE_GPIO22 = "15"
    TOUCH_SDA_GPIO23 = "16"
    THREE_VOLTS_THREE_ALT = "17"
    TOUCH_SCL_GPIO24 = "18"
    LCD_MOSI_GPIO10 = "19"
    GROUND_20 = "20"
    LCD_MISO_GPIO9 = "21"
    LCD_DC_GPIO25 = "22"
    LCD_SCLK_GPIO11 = "23"
    LCD_CS_N_GPIO8 = "24"
    GROUND_25 = "25"
    SPARE_GPIO7 = "26"
    ID_EEPROM_DATA_GPIO0 = "27"
    ID_EEPROM_CLOCK_GPIO1 = "28"
    SPARE_GPIO5 = "29"
    GROUND_30 = "30"
    SPARE_GPIO6 = "31"
    SPARE_GPIO12 = "32"
    LCD_BL_PWM_GPIO13 = "33"
    GROUND_34 = "34"
    SPI1_MISO_GPIO19 = "35"
    LED_FAULT_N_GPIO16 = "36"
    LED_EN_GPIO26 = "37"
    LED_DATA_GPIO20 = "38"
    GROUND_39 = "39"
    LED_CLK_GPIO21 = "40"

    @property
    def gpio(self) -> int | None:
        """BCM number of the pin, or None for a supply or ground pin."""
        match = re.search(r"_GPIO(\d+)$", self.name)
        return int(match[1]) if match else None


class HeaderLegend(StrEnum):
    """The short labels printed beside the Pi header on the board silkscreen."""

    SENSOR_SDA = "SDA"
    SENSOR_SCL = "SCL"
    TOUCH_INTERRUPT = "T-INT"
    TOUCH_RESET = "T-RST"
    TOUCH_SDA = "T-SDA"
    TOUCH_SCL = "T-SCL"
    DISPLAY_RESET = "LCD-RST"
    DISPLAY_DATA = "MOSI"
    DISPLAY_CLOCK = "SCLK"
    DISPLAY_RETURN = "MISO"
    DISPLAY_COMMAND = "DC"
    DISPLAY_SELECT = "CS"
    BACKLIGHT = "BL"
    LED_FAULT = "LED-FLT"
    LED_ENABLE = "LED-EN"
    LED_DATA = "LED-DATA"
    LED_CLOCK = "LED-CLK"
    CONSOLE_TX = "TX"
    CONSOLE_RX = "RX"


@dataclass(frozen=True)
class HeaderLegendEntry:
    """One checked physical pin-to-function label."""

    pin: RaspberryPiHeaderPin
    label: HeaderLegend

    def render(self) -> str:
        """The silkscreen text for one pin, "<pin number> <label>"."""
        return f"{self.pin.value} {self.label.value}"


_Pin = RaspberryPiHeaderPin
_Legend = HeaderLegend
_LEGEND_ROWS = (
    (
        HeaderLegendEntry(_Pin.I2C_SDA_GPIO2, _Legend.SENSOR_SDA),
        HeaderLegendEntry(_Pin.I2C_SCL_GPIO3, _Legend.SENSOR_SCL),
        HeaderLegendEntry(_Pin.TOUCH_INT_N_GPIO4, _Legend.TOUCH_INTERRUPT),
        HeaderLegendEntry(_Pin.UART_TX_GPIO14, _Legend.CONSOLE_TX),
        HeaderLegendEntry(_Pin.UART_RX_GPIO15, _Legend.CONSOLE_RX),
        HeaderLegendEntry(_Pin.TOUCH_RST_N_GPIO17, _Legend.TOUCH_RESET),
    ),
    (
        HeaderLegendEntry(_Pin.LCD_RST_N_GPIO27, _Legend.DISPLAY_RESET),
        HeaderLegendEntry(_Pin.TOUCH_SDA_GPIO23, _Legend.TOUCH_SDA),
        HeaderLegendEntry(_Pin.TOUCH_SCL_GPIO24, _Legend.TOUCH_SCL),
        HeaderLegendEntry(_Pin.LCD_MOSI_GPIO10, _Legend.DISPLAY_DATA),
        HeaderLegendEntry(_Pin.LCD_MISO_GPIO9, _Legend.DISPLAY_RETURN),
        HeaderLegendEntry(_Pin.LCD_DC_GPIO25, _Legend.DISPLAY_COMMAND),
        HeaderLegendEntry(_Pin.LCD_SCLK_GPIO11, _Legend.DISPLAY_CLOCK),
        HeaderLegendEntry(_Pin.LCD_CS_N_GPIO8, _Legend.DISPLAY_SELECT),
    ),
    (
        HeaderLegendEntry(_Pin.LCD_BL_PWM_GPIO13, _Legend.BACKLIGHT),
        HeaderLegendEntry(_Pin.LED_FAULT_N_GPIO16, _Legend.LED_FAULT),
        HeaderLegendEntry(_Pin.LED_EN_GPIO26, _Legend.LED_ENABLE),
        HeaderLegendEntry(_Pin.LED_DATA_GPIO20, _Legend.LED_DATA),
        HeaderLegendEntry(_Pin.LED_CLK_GPIO21, _Legend.LED_CLOCK),
    ),
)


class RaspberryPiHeaderComponent(ElectronicComponent[RaspberryPiHeaderPin]):
    """Header pinout plus the board-facing legend derived from those pins."""

    pin_type = RaspberryPiHeaderPin
    specs = (PI_SOCKET,)

    @staticmethod
    def three_volt_pins() -> tuple[RaspberryPiHeaderPin, ...]:
        """Both 3.3 V outputs of the Pi."""
        return (_Pin.THREE_VOLTS_THREE, _Pin.THREE_VOLTS_THREE_ALT)

    @staticmethod
    def five_volt_pins() -> tuple[RaspberryPiHeaderPin, ...]:
        """Both 5 V inputs of the Pi; they share its supply current."""
        return (_Pin.FIVE_VOLTS, _Pin.FIVE_VOLTS_ALT)

    @staticmethod
    def ground_pins() -> tuple[RaspberryPiHeaderPin, ...]:
        """All eight ground pins."""
        return tuple(pin for pin in _Pin if pin.name.startswith("GROUND_"))

    @classmethod
    def silkscreen_pinout_lines(cls) -> tuple[str, str, str, str]:
        """Render the compact four-line legend from typed pin roles."""
        first, second, third = (
            "  ".join(entry.render() for entry in row) for row in _LEGEND_ROWS
        )
        supplies = " | ".join(
            f"{'/'.join(pin.value for pin in pins)} {label}"
            for pins, label in (
                (cls.three_volt_pins(), "3V3"),
                (cls.five_volt_pins(), "5V"),
                (cls.ground_pins(), "GND"),
            )
        )
        return (f"J1 PI: {first}", second, third, supplies)
