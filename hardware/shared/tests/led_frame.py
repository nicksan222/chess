"""The LED frame that the tests of the firmware and those of the board have in common."""

from dataclasses import dataclass
from pathlib import Path

from shared.electronics.sk9822 import FRAME_COLOUR_ORDER

ROOT = Path(__file__).resolve().parents[3]
FRAME = ROOT / "apps/firmware/tests/led_frame.txt"


@dataclass(frozen=True, slots=True)
class Word:
    """Four bytes of the frame: `start`, `end`, or the colours for the named square."""

    name: str
    data: bytes


def read_frame(text: str) -> tuple[Word, ...]:
    """The words of the frame in the order in which they are sent."""
    lines = [line.split() for line in text.splitlines() if not line.startswith("#")]
    return tuple(Word(name, bytes.fromhex("".join(data))) for name, *data in lines)


def word_that_names(square: str) -> bytes:
    """The colours that stand for one square, as the head of the file explains them."""
    colours = {
        "red": 0x10 + "ABCDEFGH".index(square[0]) + 1,
        "green": 0x20 + int(square[1]),
        "blue": 0x30,
    }
    return bytes((0xE1, *(colours[colour] for colour in FRAME_COLOUR_ORDER)))
