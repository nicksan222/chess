"""The LED limits written in the firmware must be the ones the board is built for.

The LED switch, the copper and the simulations of the supply are proved for the values in
`shared.electronics.sk9822`. A firmware that draws more, or waits less, breaks that proof.
"""

import re
import unittest
from pathlib import Path

from shared.electronics.sk9822 import (
    CHANNEL_AMPS_MAX,
    CLOCK_HZ_MAX,
    LED_ENABLE_BLANKING_S,
    LED_FAULT_MASK_S,
    LED_FRAME_AMPS_MAX,
    STATIC_AMPS,
)

# Data sheet, section 3: while the supply is weak, all LEDs at the lowest white.
WEAK_SUPPLY_FRAME_AMPS_MAX = 0.175

ROOT = Path(__file__).resolve().parents[3]
LEDS = ROOT / "apps/firmware/src/hardware/leds"


def firmware_constant(source: str, name: str) -> int:
    """A whole number, alone or inside `Duration::from_millis`."""
    match = re.search(
        rf"^(?:pub )?const {name}: \w+ = (?:Duration::from_millis\()?([\d_]+)\)?;$",
        source,
        re.MULTILINE,
    )
    if match is None:
        raise ValueError(f"{name} is missing")
    return int(match[1])


class FirmwareLedsTest(unittest.TestCase):
    def test_currents_and_times_are_those_of_the_board(self) -> None:
        current = (LEDS / "current.rs").read_text()
        chain = (LEDS / "chain.rs").read_text()
        for source, name, board in (
            (current, "MAX_FRAME_CURRENT_MA", LED_FRAME_AMPS_MAX),
            (current, "WEAK_SUPPLY_FRAME_CURRENT_MA", WEAK_SUPPLY_FRAME_AMPS_MAX),
            (current, "CHANNEL_MA", CHANNEL_AMPS_MAX),
            (current, "LED_STANDING_MA", STATIC_AMPS),
            (chain, "BLANKING_MS", LED_ENABLE_BLANKING_S),
            (chain, "FAULT_BLANKING", LED_FAULT_MASK_S),
        ):
            with self.subTest(constant=name):
                self.assertAlmostEqual(firmware_constant(source, name), board * 1000)

    def test_the_clock_is_not_faster_than_the_board_allows(self) -> None:
        chain = (LEDS / "chain.rs").read_text()
        self.assertLessEqual(firmware_constant(chain, "SPI_HERTZ"), CLOCK_HZ_MAX)

    def test_parser_reads_numbers_and_times(self) -> None:
        source = (
            "const LIMIT_MA: u32 = 398;\n"
            "pub const SPI_HERTZ: u32 = 2_000_000;\n"
            "const FAULT_BLANKING: Duration = Duration::from_millis(20);\n"
        )
        self.assertEqual(firmware_constant(source, "LIMIT_MA"), 398)
        self.assertEqual(firmware_constant(source, "SPI_HERTZ"), 2_000_000)
        self.assertEqual(firmware_constant(source, "FAULT_BLANKING"), 20)

    def test_a_constant_that_is_gone_or_calculated_is_refused(self) -> None:
        for source in ("", "const LIMIT_MA: u32 = OTHER_MA;\n"):
            with self.assertRaisesRegex(ValueError, "LIMIT_MA is missing"):
                firmware_constant(source, "LIMIT_MA")


if __name__ == "__main__":
    unittest.main()
