"""Typed Raspberry Pi 40-pin header.

Role: the pinout as an enum (pin number -> function), shared by the PCB assembly and the
pin-type and firmware-parity tests. A name ends in the BCM GPIO number where there is one;
`shared/wiring.py` maps the same pins to nets.
"""

import re
from enum import StrEnum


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


# Both 3.3 V outputs of the Pi.
THREE_VOLT_PINS = (
    RaspberryPiHeaderPin.THREE_VOLTS_THREE,
    RaspberryPiHeaderPin.THREE_VOLTS_THREE_ALT,
)
# Both 5 V inputs of the Pi; they share its supply current.
FIVE_VOLT_PINS = (RaspberryPiHeaderPin.FIVE_VOLTS, RaspberryPiHeaderPin.FIVE_VOLTS_ALT)
GROUND_PINS = tuple(
    pin for pin in RaspberryPiHeaderPin if pin.name.startswith("GROUND_")
)
