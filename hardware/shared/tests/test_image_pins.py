"""The boot settings must give every pin of the header the function that the board wires.

What each setting takes and what each pin can do is written out by hand, from the kernel's
overlays and from the manuals of the processors. That the Pi obeys is not shown here.
"""

import unittest
from collections.abc import Mapping, Sequence

from shared.dimensions.raspberry_pi import PI_MODELS
from shared.tests.boot_settings import IMAGE, boot_lines, lines_read_by
from shared.tests.test_firmware_leds import firmware_constant
from shared.tests.test_firmware_pins import DEVICES
from shared.wiring import (
    HEADER_NETS,
    HOST_GPIO,
    PULLED_UP_AT_BOOT,
    SPI1_CLAIMED_GPIO,
    HostSignal,
)

# The manual that describes the pins of each Pi. The BCM2837 of the 3 series and the Zero 2 W
# has the pins of the BCM2835. The header of the Pi 5 hangs on a chip of its own, the RP1.
MANUALS = {
    "Raspberry Pi 3 Model B": "BCM2835",
    "Raspberry Pi 3 Model B+": "BCM2835",
    "Raspberry Pi 3 Model A+": "BCM2835",
    "Raspberry Pi 4 Model B": "BCM2711",
    "Raspberry Pi Zero 2 W": "BCM2835",
    "Raspberry Pi 5": "RP1",
}

# What a pin does in each alternate function: BCM2835 ARM Peripherals (2012-02-06), table
# 6-31, page 102, and BCM2711 ARM Peripherals, section 5.3, printed pages 77 and 78. The RP1
# numbers its functions in another way (RP1 Peripherals, table 4, page 15), but the kernel
# takes the old numbers and translates them: drivers/pinctrl/pinctrl-rp1.c of rpi-6.18.y,
# `legacy_fsel_map`. SPI0_SIO[0] and [1] of that manual are MOSI and MISO.
FUNCTIONS = """
GPIO  function  BCM2835    BCM2711    RP1
2     ALT0      SDA1       SDA1       I2C1_SDA
3     ALT0      SCL1       SCL1       I2C1_SCL
9     ALT0      SPI0_MISO  SPI0_MISO  SPI0_MISO
10    ALT0      SPI0_MOSI  SPI0_MOSI  SPI0_MOSI
11    ALT0      SPI0_SCLK  SPI0_SCLK  SPI0_SCLK
12    ALT0      PWM0       PWM0_0     PWM0_0
13    ALT0      PWM1       PWM0_1     PWM0_1
14    ALT0      TXD0       TXD0       UART0_TX
14    ALT5      TXD1       TXD1       none
15    ALT0      RXD0       RXD0       UART0_RX
15    ALT5      RXD1       RXD1       none
18    ALT5      PWM0       PWM0_0     PWM0_2
19    ALT4      SPI1_MISO  SPI1_MISO  SPI1_MISO
19    ALT5      PWM1       PWM0_1     PWM0_3
20    ALT4      SPI1_MOSI  SPI1_MOSI  SPI1_MOSI
21    ALT4      SPI1_SCLK  SPI1_SCLK  SPI1_SCLK
"""

# Who has to drive or read each signal at the Pi. Boot settings must leave the lines alone
# that the firmware opens itself.
SIGNALS = """
signal       BCM2835       BCM2711       RP1
I2C_SDA      SDA1          SDA1          I2C1_SDA
I2C_SCL      SCL1          SCL1          I2C1_SCL
TOUCH_SDA    i2c-gpio-sda  i2c-gpio-sda  i2c-gpio-sda
TOUCH_SCL    i2c-gpio-scl  i2c-gpio-scl  i2c-gpio-scl
TOUCH_INT_N  firmware      firmware      firmware
TOUCH_RST_N  firmware      firmware      firmware
LCD_MOSI     SPI0_MOSI     SPI0_MOSI     SPI0_MOSI
LCD_MISO     SPI0_MISO     SPI0_MISO     SPI0_MISO
LCD_SCLK     SPI0_SCLK     SPI0_SCLK     SPI0_SCLK
LCD_CS_N     spi0-select   spi0-select   spi0-select
LCD_DC       firmware      firmware      firmware
LCD_RST_N    firmware      firmware      firmware
LCD_BL_PWM   PWM1          PWM0_1        PWM0_1
LED_DATA     SPI1_MOSI     SPI1_MOSI     SPI1_MOSI
LED_CLK      SPI1_SCLK     SPI1_SCLK     SPI1_SCLK
LED_EN       firmware      firmware      firmware
LED_FAULT_N  firmware      firmware      firmware
UART_TX      TXD1          TXD1          UART0_TX
UART_RX      RXD1          RXD1          UART0_RX
"""
# The bus of the LEDs takes these too. The board leaves both pins open.
UNUSED = {18: "spi1-select", 19: "SPI1_MISO"}

# Codes of the pin functions: BCM2835 ARM Peripherals, page 92.
FUNCTION_CODES = {"2": "ALT5", "3": "ALT4", "4": "ALT0", "5": "ALT1", "6": "ALT2"}

# Settings that take no pin of the header. `spi=on` starts SPI0, whose pins the overlay
# `spi0-1cs` then sets, and `i2c_arm` is another name for `i2c1`.
WITHOUT_PINS = {
    "dtparam=spi=on",
    "dtparam=i2c_arm=on",
    "dtparam=strict_gpiod",
    "dtparam=audio=off",
    "force_eeprom_read=0",
    "arm_64bit=1",
    "arm_freq=800",
    "arm_freq=1000",
    "arm_freq=1500",
}

# Pull resistors of the processor at reset, in the two older manuals: GPIO 0 to 8 up, 9 to 27
# down. The manual of the RP1 names no level, but the maker's documentation gives every model
# the pulls of the BCM2835 ("GPIO on Raspberry Pi", electrical specifications). Until the
# firmware runs they must agree with the idle level of these signals.
PULLED_UP_AT_RESET = range(9)
IDLE_HIGH = {
    HostSignal.LED_EN: False,
    HostSignal.LCD_BL_PWM: False,
    HostSignal.TOUCH_INT_N: True,
}


def table(text: str) -> dict[str, dict[str, str]]:
    """The rows of a table by their first column, or by the first two for a function."""
    heads, *rows = (line.split() for line in text.strip().splitlines())
    keys = heads.index("BCM2835")
    return {
        " ".join(row[:keys]): dict(zip(heads[keys:], row[keys:], strict=True))
        for row in rows
    }


def overlay_pins(overlay: str) -> dict[int, str]:
    """The pins an overlay takes: arch/arm/boot/dts/overlays of rpi-6.18.y, December 2026."""
    name, *settings = overlay.split(",")
    given = {
        key: value for key, _, value in (setting.partition("=") for setting in settings)
    }
    match name:
        case "spi0-1cs":
            select = int(given.pop("cs0_pin", "8"))
            pins = {select: "spi0-select", 9: "ALT0", 10: "ALT0", 11: "ALT0"}
        case "spi1-1cs":
            select = int(given.pop("cs0_pin", "18"))
            pins = {select: "spi1-select", 19: "ALT4", 20: "ALT4", 21: "ALT4"}
        case "pwm":
            pins = {int(given.pop("pin", "18")): FUNCTION_CODES[given.pop("func", "2")]}
        case "i2c-gpio":
            given.pop("bus", None)
            given.pop("i2c_gpio_delay_us", None)
            data = int(given.pop("i2c_gpio_sda", "23"))
            clock = int(given.pop("i2c_gpio_scl", "24"))
            pins = {data: "i2c-gpio-sda", clock: "i2c-gpio-scl"}
        case "":
            pins = {}
        case _:
            raise ValueError(f"nobody wrote down the pins of the overlay {name}")
    if given:
        raise ValueError(f"nobody wrote down what {', '.join(given)} does to {name}")
    return pins


def pins_taken(lines: Sequence[str], manual: str = "BCM2835") -> dict[int, str]:
    """Function or driver of every pin that the boot settings take."""
    taken: dict[int, str] = {}
    for line in lines:
        if line.startswith("dtoverlay="):
            pins = overlay_pins(line.removeprefix("dtoverlay="))
        elif line == "dtparam=i2c1=on":
            pins = {2: "ALT0", 3: "ALT0"}
        elif line == "enable_uart=1":
            # The console of a Pi 5 goes to a socket of its own, and to the header only while
            # nothing is plugged in there (Raspberry Pi documentation, UART configuration).
            pins = {} if manual == "RP1" else {14: "ALT5", 15: "ALT5"}
        elif line == "dtparam=uart0_console":
            pins = {14: "ALT0", 15: "ALT0"}
        elif line in WITHOUT_PINS or line.startswith("gpio="):
            pins = {}
        else:
            raise ValueError(f"nobody wrote down which pins {line} takes")
        for gpio in pins.keys() & taken.keys():
            raise ValueError(f"{line} takes GPIO{gpio}, which already is {taken[gpio]}")
        taken |= pins
    return taken


def pulls(lines: Sequence[str]) -> dict[int, str]:
    """Pull resistors that the boot settings change. They may do nothing else to a pin."""
    changed: dict[int, str] = {}
    for line in lines:
        if not line.startswith("gpio="):
            continue
        _, pins, pull = line.split("=")
        if pull not in {"pu", "pd"}:
            raise ValueError(f"{line} does more than pull a pin up or down")
        changed |= {int(gpio): pull for gpio in pins.split(",")}
    return changed


def wrongly_pulled(gpio_of: Mapping[HostSignal, int]) -> set[HostSignal]:
    """The signals that the Pi pulls away from their idle level at reset."""
    return {
        signal
        for signal, high in IDLE_HIGH.items()
        if (gpio_of[signal] in PULLED_UP_AT_RESET) != high
    }


def wrong_pins(model: str, image: str) -> list[str]:
    """What the boot settings of one Pi do that the board does not expect."""
    manual = MANUALS[model]
    functions, signals = table(FUNCTIONS), table(SIGNALS)
    offered: dict[int, str] = {}
    lines = lines_read_by(model, boot_lines(image))
    for gpio, use in pins_taken(lines, manual).items():
        by_manual = functions.get(f"{gpio} {use}", {}).get(
            manual, "an unlisted function"
        )
        offered[gpio] = by_manual if use.startswith("ALT") else use
    wanted = UNUSED | {
        gpio: signals[signal][manual] for signal, gpio in HOST_GPIO.items()
    }
    return [
        f"GPIO{gpio} belongs to {taker}, the board wants {wish}"
        for gpio in sorted(offered.keys() | wanted.keys())
        if (taker := offered.get(gpio, "firmware"))
        != (wish := wanted.get(gpio, "nothing"))
    ]


class ImagePinsTest(unittest.TestCase):
    def test_every_pi_and_every_signal_is_listed(self) -> None:
        self.assertEqual(set(MANUALS), {model.name for model in PI_MODELS})
        self.assertEqual(set(table(SIGNALS)), set(HostSignal))

    def test_every_pin_has_the_function_that_the_board_wires(self) -> None:
        image = IMAGE.read_text()
        for model in MANUALS:
            with self.subTest(model=model):
                self.assertEqual(wrong_pins(model, image), [])

    def test_the_two_spare_pins_of_the_led_bus_are_open_on_the_board(self) -> None:
        self.assertEqual(set(SPI1_CLAIMED_GPIO), set(UNUSED))
        for pin, net in HEADER_NETS.items():
            if pin.gpio in UNUSED:
                self.assertIsNone(net, f"header pin {pin}")

    def test_the_firmware_dims_the_backlight_on_the_channel_of_its_pin(self) -> None:
        channel = firmware_constant(DEVICES.read_text(), "BACKLIGHT_PWM_CHANNEL")
        for name in table(SIGNALS)["LCD_BL_PWM"].values():
            self.assertTrue(name.endswith(str(channel)), f"{name}, channel {channel}")

    def test_only_the_touch_bus_gets_pull_ups_at_boot(self) -> None:
        for model in MANUALS:
            lines = lines_read_by(model, boot_lines(IMAGE.read_text()))
            self.assertEqual(
                pulls(lines),
                {HOST_GPIO[signal]: "pu" for signal in PULLED_UP_AT_BOOT},
            )

    def test_the_pi_itself_keeps_lights_off_and_touch_idle_at_reset(self) -> None:
        self.assertEqual(wrongly_pulled(HOST_GPIO), set())
        moved = {**HOST_GPIO, HostSignal.LED_EN: 5, HostSignal.TOUCH_INT_N: 12}
        self.assertEqual(
            wrongly_pulled(moved), {HostSignal.LED_EN, HostSignal.TOUCH_INT_N}
        )

    def test_a_setting_that_moves_a_pin_is_noticed(self) -> None:
        image = IMAGE.read_text()
        for right, wrong, complaint in (
            ("spi0-1cs", "spi0-1cs,cs0_pin=7", "GPIO7 belongs to spi0-select"),
            ("pin=13,func=4", "pin=12,func=4", "GPIO12 belongs to PWM0"),
            ("pin=13,func=4", "pin=13,func=2", "GPIO13 belongs to an unlisted"),
            ("sda=23,i2c_gpio_scl=24", "sda=24,i2c_gpio_scl=23", "GPIO23 belongs to"),
            ('ENABLE_I2C = "1"', 'UNSET = "1"', "the board wants SDA1"),
            ('ENABLE_UART = "1"', 'UNSET = "1"', "the board wants TXD1"),
            ("dtoverlay=spi1-1cs", "dtoverlay=", "the board wants SPI1_MOSI"),
        ):
            with self.subTest(wrong=wrong):
                self.assertIn(right, image)
                problems = wrong_pins(
                    "Raspberry Pi 3 Model B", image.replace(right, wrong)
                )
                self.assertIn(complaint, "\n".join(problems))

    def test_a_line_for_one_pi_alone_is_noticed_on_the_others(self) -> None:
        line = "dtoverlay=spi1-1cs"
        image = IMAGE.read_text().replace(line, f"[pi4]\\n{line}\\n[all]")
        self.assertEqual(wrong_pins("Raspberry Pi 4 Model B", image), [])
        for model in MANUALS.keys() - {"Raspberry Pi 4 Model B"}:
            self.assertEqual(len(wrong_pins(model, image)), 4, model)

    def test_only_the_pi_5_moves_its_console_to_the_header(self) -> None:
        image = IMAGE.read_text()
        line = "dtparam=uart0_console\\n"
        self.assertIn(line, image)
        self.assertEqual(
            wrong_pins("Raspberry Pi 5", image.replace(line, "")),
            [
                "GPIO14 belongs to firmware, the board wants UART0_TX",
                "GPIO15 belongs to firmware, the board wants UART0_RX",
            ],
        )
        with self.assertRaisesRegex(ValueError, "GPIO14, which already is ALT5"):
            wrong_pins("Raspberry Pi 4 Model B", image.replace("[pi5]", "[all]"))

    def test_a_setting_that_nobody_wrote_down_is_refused(self) -> None:
        for line, complaint in (
            ("dtoverlay=spi0-1cs,no_miso", "what no_miso does to spi0-1cs"),
            ("dtoverlay=disable-bt", "the pins of the overlay disable-bt"),
            ("dtparam=i2s=on", "which pins dtparam=i2s=on takes"),
        ):
            with self.assertRaisesRegex(ValueError, complaint):
                pins_taken((line,))

    def test_two_drivers_on_one_pin_are_refused(self) -> None:
        lines = ("dtoverlay=spi1-1cs", "dtoverlay=pwm,pin=18,func=2")
        with self.assertRaisesRegex(ValueError, "GPIO18, which already is spi1-select"):
            pins_taken(lines)

    def test_a_pin_driven_at_boot_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "more than pull a pin"):
            pulls(("gpio=26=op,dh",))


if __name__ == "__main__":
    unittest.main()
