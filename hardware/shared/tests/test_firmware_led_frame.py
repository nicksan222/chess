"""The firmware must send its LED frame in the order in which the board wires the chain.

A test of the firmware sends exactly the bytes of `led_frame.txt`, and a test of the board
clocks them through its circuit. Here they are compared with the shared contract, which
also runs for a change of the firmware alone.
"""

import re
import unittest

from shared.dimensions import BOARD_SQUARES
from shared.electronics.sk9822 import START_FRAME_BITS, end_frame_bits
from shared.tests.led_frame import FRAME, ROOT, Word, read_frame, word_that_names

FIRMWARE_CHAIN = ROOT / "apps/firmware/src/hardware/leds/frame.rs"


def firmware_chain(source: str) -> list[str]:
    """The squares in the order in which the firmware's own test expects them."""
    chain = re.search(r'const CHAIN: &str = "([^"]*)";', source)
    if chain is None:
        raise ValueError("the firmware does not write out its chain")
    return chain[1].replace("\\", " ").split()


def wrong_words(frame: tuple[Word, ...]) -> list[str]:
    """What the frame does not do as the chain of the board needs it."""
    chain = [square.name for square in BOARD_SQUARES.led_chain]
    zeros = bytes(4)
    expected = (
        *[Word("start", zeros)] * (START_FRAME_BITS // 32),
        *(Word(square, word_that_names(square)) for square in chain),
        *[Word("end", zeros)] * (end_frame_bits(len(chain)) // 32),
    )
    if len(frame) != len(expected):
        return [f"{len(frame)} words, not {len(expected)}"]
    return [
        f"word {place} is {sent.name} {sent.data.hex()}, not {word.name} {word.data.hex()}"
        for place, (sent, word) in enumerate(zip(frame, expected, strict=True))
        if sent != word
    ]


class FirmwareLedFrameTest(unittest.TestCase):
    def test_the_frame_fits_the_chain_of_the_board(self) -> None:
        self.assertEqual(wrong_words(read_frame(FRAME.read_text())), [])

    def test_the_firmware_expects_the_chain_of_the_board(self) -> None:
        source = FIRMWARE_CHAIN.read_text()
        chain = [square.name for square in BOARD_SQUARES.led_chain]
        self.assertEqual(firmware_chain(source), chain)
        turned = source.replace("H1 H2 H3 H4 H5 H6 H7 H8", "H8 H7 H6 H5 H4 H3 H2 H1")
        self.assertNotEqual(firmware_chain(turned), chain)

    def test_a_frame_for_another_chain_or_led_is_noticed(self) -> None:
        text = FRAME.read_text()
        start, *leds, end, _, _ = read_frame(text)
        rows = [leds[row : row + 8] for row in range(0, 64, 8)]
        without_turns = [
            word
            for row, words in enumerate(rows)
            for word in (words[::-1] if row % 2 else words)
        ]
        # The order of the SK9822-A, the sister of the approved LED.
        red_blue_green = [
            Word(led.name, bytes((led.data[0], led.data[3], *led.data[1:3])))
            for led in leds
        ]
        for fault, words, wrong in (
            ("without turns", without_turns, 32),
            ("red, blue, green", red_blue_green, 64),
        ):
            with self.subTest(fault=fault):
                frame = (start, *words, end, end, end)
                self.assertEqual(len(wrong_words(frame)), wrong)
        self.assertEqual(
            wrong_words((start, *leds, end)), ["66 words, not 68"], "a short end"
        )

    def test_a_firmware_without_a_written_chain_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "does not write out its chain"):
            firmware_chain("const CHAIN: &str = SQUARES;")


if __name__ == "__main__":
    unittest.main()
