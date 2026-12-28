"""The software bus of the touch controller must keep the times that its chip asks for.

The times are those between the Pi's own changes of the two lines. The kernel first waits
until the clock line reads high. How much later the chip sees that edge is not calculated:
it has to fit into the 1.3 us that are spare.
"""

import unittest

from shared.tests.boot_settings import IMAGE, SECTIONS, boot_lines, lines_read_by
from shared.wiring import TOUCH_BUS

# `i2c-gpio,delay-us` in the overlay i2c-gpio, rpi-6.18.y, for a line without the parameter.
DELAY_OF_THE_OVERLAY_US = 2
DELAY_SETTING = "i2c_gpio_delay_us="

# FT6336U data sheet V1.1, page 4, table 2-2. It allows 400 kHz too, which these times leave
# no room for: around a repeated start the clock stays high for 8.7 us.
CLOCK_KHZ_MIN = 10.0
# The copper of the board is checked for this clock, at which a line may take 1000 ns to
# rise: `TOUCH_BUS_RISE_NS` in pcb/board/copper_checks.py. A faster bus allows only 300 ns.
CLOCK_KHZ_MAX = 100.0

# The same table, in microseconds.
SHORTEST_US = {
    "hold of a start": 4.0,
    "setup of a repeated start": 4.7,
    "setup of a stop": 4.0,
    "pause between two transfers": 4.7,
    "setup of a data bit": 0.25,
}


def driver_times_us(delay_us: int) -> dict[str, float]:
    """What drivers/i2c/algos/i2c-algo-bit.c waits for: one delay, or half of it for data."""
    return {
        "hold of a start": delay_us,
        "setup of a repeated start": delay_us,
        "setup of a stop": delay_us,
        "pause between two transfers": delay_us,
        "setup of a data bit": (delay_us + 1) // 2,
    }


def fastest_clock_khz(delay_us: int) -> float:
    """The clock is high for one delay and low for two halves of one."""
    return 1000 / (2 * delay_us)


def touch_bus_delay_us(model: str, image: str) -> int:
    """The delay that one Pi reads for the bus of its touch controller."""
    start = f"dtoverlay=i2c-gpio,bus={TOUCH_BUS},"
    (line,) = (
        line
        for line in lines_read_by(model, boot_lines(image))
        if line.startswith(start)
    )
    for setting in line.split(","):
        if setting.startswith(DELAY_SETTING):
            return int(setting.removeprefix(DELAY_SETTING))
    return DELAY_OF_THE_OVERLAY_US


def broken_limits(delay_us: int) -> list[str]:
    """The limits of the touch chip that a delay does not keep."""
    broken = [
        f"{name} is {time_us} us, the chip asks for {SHORTEST_US[name]} us"
        for name, time_us in driver_times_us(delay_us).items()
        if time_us < SHORTEST_US[name]
    ]
    clock_khz = fastest_clock_khz(delay_us)
    if not CLOCK_KHZ_MIN <= clock_khz <= CLOCK_KHZ_MAX:
        broken.append(f"the clock is {clock_khz:.0f} kHz")
    return broken


class TouchBusTimingTest(unittest.TestCase):
    def test_the_touch_bus_of_every_pi_keeps_the_times_of_the_chip(self) -> None:
        for model in SECTIONS:
            with self.subTest(model=model):
                delay_us = touch_bus_delay_us(model, IMAGE.read_text())
                self.assertEqual(broken_limits(delay_us), [])

    def test_the_overlay_alone_is_too_fast(self) -> None:
        image = IMAGE.read_text()
        line = f",{DELAY_SETTING}6"
        self.assertIn(line, image)
        delay_us = touch_bus_delay_us("Raspberry Pi 3 Model B", image.replace(line, ""))
        self.assertEqual(
            broken_limits(delay_us),
            [
                "hold of a start is 2 us, the chip asks for 4.0 us",
                "setup of a repeated start is 2 us, the chip asks for 4.7 us",
                "setup of a stop is 2 us, the chip asks for 4.0 us",
                "pause between two transfers is 2 us, the chip asks for 4.7 us",
                "the clock is 250 kHz",
            ],
        )

    def test_a_delay_of_4_us_is_too_short(self) -> None:
        self.assertEqual(len(broken_limits(4)), 3)

    def test_a_clock_below_the_range_of_the_chip_is_noticed(self) -> None:
        self.assertEqual(broken_limits(51), ["the clock is 10 kHz"])


if __name__ == "__main__":
    unittest.main()
