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
    PLAYER_BRIGHTNESS_MAX,
    STATIC_AMPS,
    WEAK_SUPPLY_FRAME_AMPS_MAX,
)

FIRMWARE = Path(__file__).resolve().parents[3] / "apps/firmware/src"
LEDS = FIRMWARE / "hardware/leds"
PLAYER_BRIGHTNESS = FIRMWARE / "modules/device/brightness.rs"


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


def player_levels(source: str) -> list[int]:
    """The level of the LEDs behind each brightness that the menu offers."""
    chosen = source.partition("fn leds(self)")[2].partition("\n    }\n")[0]
    arms = [match[1] for match in re.finditer(r"\w+ => (.+),\n", chosen)]
    levels = [
        re.fullmatch(r"leds::Brightness::from_level\((\d+)\)", arm) for arm in arms
    ]
    numbers = [int(level[1]) for level in levels if level]
    if not arms or len(numbers) != len(arms):
        raise ValueError(f"not every LED level is a plain number: {arms}")
    return numbers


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

    def test_the_highest_brightness_is_the_one_that_the_board_is_built_for(
        self,
    ) -> None:
        levels = player_levels(PLAYER_BRIGHTNESS.read_text())
        self.assertEqual(max(levels), PLAYER_BRIGHTNESS_MAX)

    def test_a_level_that_is_not_a_plain_number_is_refused(self) -> None:
        source = PLAYER_BRIGHTNESS.read_text()
        for changed in ("", source.replace("leds::Brightness::from_level(3)", "MAX")):
            with self.assertRaisesRegex(ValueError, "not every LED level"):
                player_levels(changed)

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
