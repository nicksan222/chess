"""Every electrical net of the board, by name.

Rails and control signals are written out. The nets that repeat across the squares
are generated from the shared square layout and LED chain, so a name always follows
the square it serves. Read a generated net through the functions below.
"""

from collections.abc import Iterator
from itertools import pairwise

from pcb.harness import Net, NoConnect
from shared import dimensions, wiring
from shared.hall_banks import SquarePosition

UNUSED = NoConnect("Unused by the chessboard")

_LED_CHAIN = dimensions.BOARD_SQUARES.led_chain

# Where the chain turns at the board's left edge, its data line runs on an inner layer
# and needs a series resistor at the source (see docs/hardware.md).
TERMINATED_TURNS = tuple(
    (source.position, receiver.position)
    for source, receiver in pairwise(_LED_CHAIN)
    if source.centre_mm[0] == receiver.centre_mm[0] < 0
)


def _source_label(data_label: str) -> str:
    return f"{data_label}_SRC"


def _generated_labels() -> Iterator[str]:
    """Sense nets file by file, then the nets of each LED link in chain order."""
    for position in sorted(square.position for square in _LED_CHAIN):
        yield wiring.sense_net(position.name)
    for source, receiver in pairwise(square.position for square in _LED_CHAIN):
        data, clock = wiring.led_link_nets(source, receiver)
        yield data
        yield clock
        if (source, receiver) in TERMINATED_TURNS:
            yield _source_label(data)


class BoardNet(Net):
    THREE_VOLTS_THREE = "+3V3"
    FIVE_VOLTS = "+5V"
    BTN_DOWN = "BTN_DOWN"
    BTN_F1 = "BTN_F1"
    BTN_F2 = "BTN_F2"
    BTN_F3 = "BTN_F3"
    BTN_F4 = "BTN_F4"
    BTN_F5 = "BTN_F5"
    BTN_LEFT = "BTN_LEFT"
    BTN_OK = "BTN_OK"
    BTN_PASS = "BTN_PASS"
    BTN_RESET = "BTN_RESET"
    BTN_RIGHT = "BTN_RIGHT"
    BTN_UP = "BTN_UP"
    DC_FUSED = "DC_FUSED"
    DC_IN = "DC_IN"
    EFUSE_DVDT = "EFUSE_DVDT"
    EFUSE_EN = "EFUSE_EN"
    EFUSE_ILM = "EFUSE_ILM"
    EFUSE_ITIMER = "EFUSE_ITIMER"
    EFUSE_OVLO = "EFUSE_OVLO"
    GROUND = "GND"
    I2C_SCL = "I2C_SCL"
    I2C_SDA = "I2C_SDA"
    LED_5V = "LED_5V"
    LED_CLK_5V = "LED_CLK_5V"
    LED_DATA_5V = "LED_DATA_5V"
    LED_DATA_BUF = "LED_DATA_BUF"
    LED_EN = "LED_EN"
    LED_EN_GATE = "LED_EN_GATE"
    LED_EN_N = "LED_EN_N"
    LED_OE_N = "LED_OE_N"
    LED_SW_GATE = "LED_SW_GATE"
    RUN = "RUN"
    SPI_CLK_3V3 = "SPI_CLK_3V3"
    SPI_DATA_3V3 = "SPI_DATA_3V3"

    # An enum accepts members only while its class body runs.
    vars().update({label: label for label in _generated_labels()})


def square_net(square: SquarePosition) -> BoardNet:
    """The Hall sensor output of one square."""
    return BoardNet(wiring.sense_net(square.name))


def led_link(
    source: SquarePosition, receiver: SquarePosition
) -> tuple[BoardNet, BoardNet]:
    """The data and clock nets that enter ``receiver`` from its chain neighbour."""
    data, clock = wiring.led_link_nets(source, receiver)
    return BoardNet(data), BoardNet(clock)


def led_link_source(source: SquarePosition, receiver: SquarePosition) -> BoardNet:
    """The short data net between an LED and the series resistor of its turn."""
    if (source, receiver) not in TERMINATED_TURNS:
        raise ValueError(f"no series resistor from {source.name} to {receiver.name}")
    data, _ = wiring.led_link_nets(source, receiver)
    return BoardNet(_source_label(data))
