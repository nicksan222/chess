"""The bytes of the firmware, clocked through the circuit, light every square as they should.

The frame enters at the pins of the Pi header, bit by bit, and passes the series resistors,
the buffer and 64 LEDs in logic levels. Edges, delays and the colours that an eye sees are
not shown here.
"""

from collections import defaultdict
from collections.abc import Callable, Sequence
from itertools import chain

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import OPEN, nets_of, placed_parts, rewire, square_under
from pcb.harness.components.resistor import Resistor
from shared.electronics.ahct125 import Ahct125Pin
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import Sk9822Pin as Pin
from shared.tests.led_frame import FRAME, Word, read_frame, word_that_names

# Pins of the 40-pin header behind GPIO 20 and 21: Raspberry Pi documentation, "GPIO".
HEADER, DATA_PIN, CLOCK_PIN = "J1", "38", "40"
# Output enable, input and output of each buffer: TI SCLS264R, page 3.
BUFFERS = (("1", "2", "3"), ("4", "5", "6"), ("10", "9", "8"), ("13", "12", "11"))
# A resistor in series with a signal has 1 kohm at most here. A pull resistor is no path.
SERIES_OHMS_MAX = 1000

WORDS = read_frame(FRAME.read_text())
START, *LEDS, END, _, _ = WORDS


class Led:
    """An SK9822, which takes the first word after 32 zeros and passes on what follows."""

    def __init__(self, square: str, nets: dict[str, str]) -> None:
        self.square = square
        self.data_in, self.clock_in = nets[Pin.DATA_IN], nets[Pin.CLOCK_IN]
        self.data_out, self.clock_out = nets[Pin.DATA_OUT], nets[Pin.CLOCK_OUT]
        self.shown = ""
        self._word = ""
        self._zeros = 0
        self._started = False

    def read(self, bit: str) -> str:
        """Take one bit at a rising clock and return the one for the next LED."""
        if self._zeros == 32:
            self.shown, self._word, self._started = self._word, "", True
        self._zeros = 0 if bit == "1" else self._zeros + 1
        if len(self._word) == 32:
            return bit
        if self._started and (self._word or bit == "1"):
            self._word += bit
        return "0"


class LedLines:
    """The nets between the header and the last LED, each high or low."""

    def __init__(self, board: Board) -> None:
        joined = _joined_nets(board)
        self._levels: defaultdict[str, str] = defaultdict(lambda: "0")
        self._buffered: defaultdict[str, list[str]] = defaultdict(list)
        self._clocked: defaultdict[str, list[Led]] = defaultdict(list)
        for part in placed_parts(board):
            nets = {
                pin: joined.get(net, net)
                for pin, net in nets_of(board, part.reference).items()
            }
            if part.definition.product.key == "AHCT125":
                for enable, source, output in BUFFERS:
                    if nets[enable] == BoardNet.GROUND.label:
                        self._buffered[nets[source]].append(nets[output])
            elif part.definition.product.key == "SK9822":
                led = Led(square_under(part.placement), nets)
                self._clocked[led.clock_in].append(led)
        header = nets_of(board, HEADER)
        self._data, self._clock = (
            joined.get(header[pin], header[pin]) for pin in (DATA_PIN, CLOCK_PIN)
        )

    def send(self, data: bytes) -> dict[str, str]:
        """Clock bytes in, highest bit first, and return the bits that each square shows."""
        for bit in "".join(f"{byte:08b}" for byte in data):
            self._drive(self._data, bit)
            self._drive(self._clock, "1")
            self._drive(self._clock, "0")
        leds = chain.from_iterable(self._clocked.values())
        return {led.square: led.shown for led in leds}

    def _drive(self, net: str, level: str) -> None:
        """Set a net and everything behind it, one part after the other."""
        changes = [(net, level)]
        for changed, new in changes:
            if changed == OPEN or self._levels[changed] == new:
                continue
            self._levels[changed] = new
            changes += [(output, new) for output in self._buffered[changed]]
            for led in self._clocked[changed]:
                # The clock goes out inverted, so the next LED reads half a clock later.
                changes.append((led.clock_out, "0" if new == "1" else "1"))
                if new == "1":
                    changes.append((led.data_out, led.read(self._levels[led.data_in])))


def _joined_nets(board: Board) -> dict[str, str]:
    """Each net behind series resistors by the net in front of the first one.

    For logic both are one line.
    """
    joined: dict[str, str] = {}
    for part in placed_parts(board):
        if isinstance(part, Resistor) and part.resistance_ohms <= SERIES_OHMS_MAX:
            nets = nets_of(board, part.reference)
            if BoardNet.GROUND.label not in nets.values():
                joined[nets["2"]] = nets["1"]
    return {net: _first_net(net, joined) for net in joined}


def _first_net(net: str, joined: dict[str, str]) -> str:
    while net in joined:
        net = joined[net]
    return net


def wrong_squares(board: Board, data: bytes) -> list[str]:
    """Squares that do not show the colours which name them."""
    shown = LedLines(board).send(data)
    assert len(shown) == 64
    return sorted(
        square
        for square, bits in shown.items()
        if bits != "".join(f"{byte:08b}" for byte in word_that_names(square))
    )


def frame(words: Sequence[Word]) -> bytes:
    return b"".join(word.data for word in words)


def swap_the_inputs_of_an_led(board: Board) -> None:
    led = board.leds["D4"]
    nets = nets_of(board, led.reference)
    data, clock = BoardNet(nets[Pin.DATA_IN]), BoardNet(nets[Pin.CLOCK_IN])
    rewire(led, {Pin.DATA_IN: clock, Pin.CLOCK_IN: data})


def swap_the_outputs_of_the_buffer(board: Board) -> None:
    rewire(
        board.strip_parts[Ref.LED_LEVEL_SHIFTER],
        {
            Ahct125Pin.BUFFER_1_OUTPUT: BoardNet.LED_CLK_BUF,
            Ahct125Pin.BUFFER_2_OUTPUT: BoardNet.LED_DATA_BUF,
        },
    )


def switch_the_buffer_off(board: Board) -> None:
    rewire(
        board.strip_parts[Ref.LED_LEVEL_SHIFTER],
        {Ahct125Pin.BUFFER_2_OUTPUT_ENABLE: BoardNet.LED_5V},
    )


def test_every_square_shows_the_colours_that_name_it() -> None:
    assert wrong_squares(Board(), frame(WORDS)) == []


@pytest.mark.parametrize(
    ("miswire", "wrong"),
    [
        # D4 is the 36th LED: it and all behind it are lost.
        (swap_the_inputs_of_an_led, 29),
        (swap_the_outputs_of_the_buffer, 64),
        (switch_the_buffer_off, 64),
    ],
)
def test_a_wrong_wire_is_noticed(miswire: Callable[[Board], None], wrong: int) -> None:
    board = Board()
    miswire(board)
    assert len(wrong_squares(board, frame(WORDS))) == wrong


@pytest.mark.parametrize(
    ("words", "wrong"),
    [
        pytest.param([*LEDS, END, END, END], 64, id="no start frame"),
        # Every row backwards: a chain that starts at H8 and turns the wrong way.
        pytest.param(
            [
                START,
                *(
                    LEDS[row + 7 - place]
                    for row in range(0, 64, 8)
                    for place in range(8)
                ),
                *[END] * 3,
            ],
            64,
            id="every row backwards",
        ),
        # An LED shows its colours one clock after 32 zeros, so one word is not enough.
        pytest.param([START, *LEDS, END], 64, id="one end word"),
    ],
)
def test_a_wrong_frame_is_noticed(words: list[Word], wrong: int) -> None:
    assert len(wrong_squares(Board(), frame(words))) == wrong
