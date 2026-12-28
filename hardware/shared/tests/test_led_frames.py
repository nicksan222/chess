"""LED frames on a model of the chain that takes them one bit at a time."""

import unittest

from shared.electronics import sk9822

_WORD_BITS = 32


def _bits(data: bytes) -> str:
    return "".join(f"{byte:08b}" for byte in data)


_DARK = _bits(sk9822.BLANK_LED_FRAME)


class _Led:
    """Keeps the first colours after a start frame and passes on what follows them."""

    def __init__(self, *, shows_at_once: bool) -> None:
        self.shown = _DARK
        self._shows_at_once = shows_at_once
        self._own = _DARK
        self._zeros = 0

    def clock(self, bit: str) -> str:
        """Take one bit and return the one for the next LED."""
        if self._zeros == _WORD_BITS:
            self.shown, self._own = self._own, ""
        self._zeros = 0 if bit == "1" else self._zeros + 1
        if len(self._own) == _WORD_BITS:
            return bit
        if self._own or bit == "1":
            self._own += bit
        if self._shows_at_once and len(self._own) == _WORD_BITS:
            self.shown = self._own
        return "0"


class _Chain:
    """LEDs in a row, each half a clock behind the one before it."""

    def __init__(self, leds: int, *, shows_at_once: bool = False) -> None:
        self._leds = [_Led(shows_at_once=shows_at_once) for _ in range(leds)]
        self._wires = ["0"] * (leds + 1)

    def send(self, data: bytes) -> None:
        for bit in _bits(data):
            self._wires[0] = bit
            # An LED passes a bit on at the end of its own clock. For every second LED
            # that is the middle of the clock on the first one's input.
            for first in (1, 0):
                for place in range(first, len(self._leds), 2):
                    self._wires[place + 1] = self._leds[place].clock(self._wires[place])

    def places_showing(self, colours: list[bytes]) -> list[int]:
        """Return the LEDs, counted from 1, that show their own entry of `colours`."""
        shown = enumerate(zip(self._leds, colours, strict=True), 1)
        return [place for place, (led, own) in shown if led.shown == _bits(own)]


def _colours(leds: int) -> list[bytes]:
    """Return another colour for every LED."""
    return [bytes((0xE3, place, 255 - place, 0x55)) for place in range(leds)]


def _frame(colours: list[bytes], end: bytes) -> bytes:
    return bytes(sk9822.START_FRAME_BITS // 8) + b"".join(colours) + end


class LedFrameTest(unittest.TestCase):
    def test_a_frame_sent_once_lights_every_led(self) -> None:
        for leds in (1, 2, 31, 32, 62, 63, 64, 65, 144):
            for shows_at_once in (False, True):
                with self.subTest(leds=leds, shows_at_once=shows_at_once):
                    chain = _Chain(leds, shows_at_once=shows_at_once)
                    colours = _colours(leds)
                    chain.send(_frame(colours, bytes(sk9822.end_frame_bits(leds) // 8)))
                    self.assertEqual(
                        chain.places_showing(colours), list(range(1, leds + 1))
                    )

    def test_the_end_frame_of_the_data_sheet_shows_each_frame_too_late(self) -> None:
        chain = _Chain(64)
        colours = _colours(64)
        frame = _frame(colours, b"\xff\xff\xff\xff")
        chain.send(frame)
        self.assertEqual(chain.places_showing(colours), [])
        chain.send(frame)
        self.assertEqual(len(chain.places_showing(colours)), 64)

    def test_the_last_led_needs_one_clock_after_its_zeros(self) -> None:
        zeros_and_delay = bytes((32 + 64 // 2) // 8)
        chain = _Chain(64)
        colours = _colours(64)
        chain.send(_frame(colours, zeros_and_delay))
        self.assertEqual(chain.places_showing(colours), list(range(1, 64)))

    def test_the_end_frame_consists_of_whole_words(self) -> None:
        for leds, bits in ((1, 64), (63, 64), (64, 96), (127, 96), (128, 128)):
            with self.subTest(leds=leds):
                self.assertEqual(sk9822.end_frame_bits(leds), bits)


if __name__ == "__main__":
    unittest.main()
