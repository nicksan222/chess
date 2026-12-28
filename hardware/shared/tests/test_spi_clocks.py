"""The SPI clocks that a Pi really makes must stay inside the limits of the screen and LEDs.

The Pi divides them from its core clock, which stands still only while the serial console
uses the small UART. Delays of the level shifter and the cable are not part of this.
"""

import re
import unittest
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from shared.dimensions.raspberry_pi import PI_MODELS
from shared.tests.boot_settings import IMAGE, ROOT, boot_lines, lines_read_by
from shared.tests.test_firmware_leds import firmware_constant

FIRMWARE = ROOT / "apps/firmware/src"
DISPLAY = FIRMWARE / "hardware/display/st7796.rs"
LEDS = FIRMWARE / "hardware/leds/chain.rs"
SPI = FIRMWARE / "hardware/linux_spi.rs"
DEVICES = FIRMWARE / "devices.rs"


@dataclass(frozen=True, slots=True)
class CoreClock:
    """The range in which a Pi moves its core clock, in megahertz."""

    slowest_mhz: int
    fastest_mhz: int


# Raspberry Pi documentation, "Mini UART and core frequency": the clock with `enable_uart=1`
# on every Pi whose console is the mini UART, as on these five.
HELD = CoreClock(250, 250)
# Same documentation, "Overclocking options", `core_freq_min` and `core_freq`.
UNHELD = {
    "Raspberry Pi 3 Model B": CoreClock(250, 400),
    "Raspberry Pi 3 Model B+": CoreClock(250, 400),
    "Raspberry Pi 3 Model A+": CoreClock(250, 400),
    "Raspberry Pi 4 Model B": CoreClock(200, 500),
    "Raspberry Pi Zero 2 W": CoreClock(250, 400),
}
# Settings that give the console another UART, or set the core clock themselves.
RELEASING = (
    "dtoverlay=disable-bt",
    "dtoverlay=miniuart-bt",
    "core_freq",
    "gpu_freq",
    "force_turbo",
)


@dataclass(frozen=True, slots=True)
class Transfer:
    """One use of a bus: the clock that the firmware asks for, and what the chip allows."""

    name: str
    source: Path
    constant: str
    cycle_ns_min: float
    # The shortest high and the shortest low part of a cycle, if the chip names one.
    half_ns_min: float = 0.0


TRANSFERS = (
    # ST7796S V1.0, page 54: TSCYCW, TSHW and TSLW, then TSCYCR, TSHR and TSLR. The level
    # shifter on the module needs less, 10.5 ns: TXS0108E, SCES642L, page 8.
    Transfer("screen write", DISPLAY, "WRITE_HERTZ", 66.0, 15.0),
    Transfer("screen read", DISPLAY, "READ_HERTZ", 150.0, 60.0),
    # The board is made for 10 MHz, `CLOCK_HZ_MAX` in electronics/sk9822.py. The LED itself
    # allows 30 MHz: SK9822-A-000 Rev B/0, page 3.
    Transfer("LEDs", LEDS, "SPI_HERTZ", 100.0),
)


def core_clock(model: str, lines: Sequence[str]) -> CoreClock:
    """How far the core clock of a Pi can move with these boot settings."""
    released = any(line.startswith(RELEASING) for line in lines)
    held = "enable_uart=1" in lines and not released
    return HELD if held else UNHELD[model]


def shortest_cycle_ns(core: CoreClock, asked_hz: int) -> float:
    """The clock cycle if the divider was chosen while the core clock was slowest.

    The kernel divides by an even number and rounds it up: drivers/spi/spi-bcm2835.c, which
    reads the core clock once at its start, and spi-bcm2835aux.c.
    """
    divider = 2 * -(-core.slowest_mhz * 1_000_000 // (2 * asked_hz))
    return divider * 1000 / core.fastest_mhz


def broken_limits(transfer: Transfer, core: CoreClock, source: str) -> list[str]:
    """The limits of a chip that one kind of transfer does not keep."""
    cycle_ns = shortest_cycle_ns(core, firmware_constant(source, transfer.constant))
    broken: list[str] = []
    if cycle_ns < transfer.cycle_ns_min:
        broken.append(f"a cycle takes {cycle_ns:.1f} ns, not {transfer.cycle_ns_min}")
    # Assumed, as no manual says it: an even divider makes both parts of a cycle equal.
    if cycle_ns / 2 < transfer.half_ns_min:
        broken.append(f"half of it {cycle_ns / 2:.1f} ns, not {transfer.half_ns_min}")
    return broken


def spi_settings(source: str) -> list[dict[str, str]]:
    """What the firmware sets on an SPI device: when it opens it, then for another clock."""
    calls = re.finditer(r"SpidevOptions::new\(\)(.*?)\.build\(\)", source, re.DOTALL)
    return [
        {found[1]: found[2] for found in re.finditer(r"\.(\w+)\((.*?)\)", call[1])}
        for call in calls
    ]


def opened_devices(source: str) -> set[tuple[str, str]]:
    """Every SPI device that the firmware opens, with the clock it asks for."""
    return {
        (opened[1], opened[2])
        for opened in re.finditer(r"LinuxSpi::open\((\w+), (\w+)\)", source)
    }


class SpiClocksTest(unittest.TestCase):
    def test_every_supported_pi_has_its_core_clock_here(self) -> None:
        self.assertEqual(set(UNHELD), {model.name for model in PI_MODELS})

    def test_the_serial_console_holds_the_core_clock_of_every_pi(self) -> None:
        for model in UNHELD:
            lines = lines_read_by(model, boot_lines(IMAGE.read_text()))
            self.assertEqual(core_clock(model, lines), HELD, model)

    def test_every_transfer_keeps_the_limits_of_its_chip(self) -> None:
        for transfer in TRANSFERS:
            with self.subTest(transfer=transfer.name):
                source = transfer.source.read_text()
                self.assertEqual(broken_limits(transfer, HELD, source), [])

    def test_the_screen_gets_the_cycles_that_were_calculated_by_hand(self) -> None:
        # 250 MHz / 18 and 250 MHz / 64.
        self.assertAlmostEqual(shortest_cycle_ns(HELD, 15_000_000), 72.0)
        self.assertAlmostEqual(shortest_cycle_ns(HELD, 4_000_000), 256.0)

    def test_without_the_console_no_pi_keeps_the_write_cycle(self) -> None:
        image = IMAGE.read_text()
        write = TRANSFERS[0]
        for right, wrong in (
            ('ENABLE_UART = "1"', 'ENABLE_UART = "0"'),
            ("arm_64bit=1", "dtoverlay=disable-bt"),
            ("arm_64bit=1", "core_freq=400"),
        ):
            self.assertIn(right, image)
            changed = boot_lines(image.replace(right, wrong))
            for model in UNHELD:
                with self.subTest(wrong=wrong, model=model):
                    core = core_clock(model, lines_read_by(model, changed))
                    self.assertTrue(
                        broken_limits(write, core, write.source.read_text())
                    )

    def test_a_faster_clock_is_noticed(self) -> None:
        write, read, leds = TRANSFERS
        for transfer, asked in (
            (write, "WRITE_HERTZ: u32 = 20_000_000"),
            (write, "WRITE_HERTZ: u32 = 30_000_000"),
            (read, "READ_HERTZ: u32 = 8_000_000"),
            (read, "READ_HERTZ: u32 = 15_000_000"),
            (leds, "SPI_HERTZ: u32 = 12_000_000"),
        ):
            with self.subTest(asked=asked):
                self.assertTrue(broken_limits(transfer, HELD, f"const {asked};"))

    def test_the_firmware_sends_bits_as_both_chips_read_them(self) -> None:
        # The highest bit comes first and counts at the rising edge of a clock that rests
        # low: ST7796S V1.0, pages 85 and 86. SK9822-A-000 Rev B/0, page 7, names the order
        # of the bits but no edge. The APA102, which it copies, was measured to read at the
        # rising one: cpldcpu.com, "Understanding the APA102 Superled", 2014.
        self.assertEqual(
            spi_settings(SPI.read_text()),
            [
                {
                    "bits_per_word": "8",
                    "max_speed_hz": "hertz",
                    "lsb_first": "false",
                    "mode": "SpiModeFlags::SPI_MODE_0",
                },
                {"max_speed_hz": "hertz"},
            ],
        )

    def test_each_device_is_opened_with_the_clock_of_its_own_chip(self) -> None:
        self.assertEqual(
            opened_devices(DEVICES.read_text()),
            {("DISPLAY_SPI", "WRITE_HERTZ"), ("LED_SPI", "SPI_HERTZ")},
        )


if __name__ == "__main__":
    unittest.main()
