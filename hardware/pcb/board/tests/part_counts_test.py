"""How many of each part one board takes, line by line."""

from collections import Counter

from pcb.board.board import Board
from pcb.board.tests.reading import placed_parts

# The data sheet leaves "about 138" capacitors of 100 nF and the common resistors to be
# counted on the finished circuit. Their counts are sums over its sections 2 to 4.
QUANTITIES = {
    "HALL_SENSOR": 64,
    "TCA9554": 8,
    "SK9822": 64,
    "AHCT125": 1,
    "LED_CURRENT_SWITCH": 1,
    "RES_43K": 1,  # LED switch limit.
    "INPUT_TRANSISTOR": 1,
    "PNP_TRANSISTOR": 1,
    "DUAL_COMPARATOR": 1,
    "SHUNT_REFERENCE": 1,
    # In front of the comparators' supply, and from the over-voltage watch to the wait.
    "SIGNAL_DIODE": 2,
    "RES_18K_PRECISION": 1,
    "RES_5K1_PRECISION": 1,
    # In front of the rocker and of the comparators, and beside the wait capacitor.
    "RES_220_1206": 3,
    "RES_1K_1206": 1,
    "RES_1R_1206": 1,
    # Above the low-supply divider, at the wait, and below the LED switch's enable pin.
    "RES_47K": 3,
    "RES_27K": 1,
    "RES_470K": 1,
    "RES_24K": 1,  # In the ramp of +5V.
    "USB_C_RECEPTACLE": 1,
    "RES_5K1": 2 + 2,  # At the CC pins, and above the two reset lines of the screen.
    "TVS_20V": 1,
    # At the socket, behind the diode of the comparators, for the wait and at the rocker.
    "CAP_4U7": 4,
    "CAP_470U": 2,
    "DISPLAY_CONNECTOR": 1,
    "PI_SOCKET": 1,
    "ROCKER_HEADER": 1,
    # At every LED, sensor and expander; at the LED buffer and the display connector.
    "CAP_100N": 64 + 64 + 8 + 2,
    "CAP_10N": 2,  # In the ramp of +5V, and at the low-supply divider.
    "CAP_3N3": 2,  # At the gate of the input switch, and at the low-supply divider.
    "CAP_1N": 1 + 1,  # At the over-voltage divider, and on the backlight line.
    "CAP_10U": 6,
    "RES_33": 2,  # LED data and clock at the Pi.
    # Screen data and clock at the Pi, LED data and clock behind the buffer, three turns.
    "RES_56": 2 + 2 + 3,
    # At the ribbon, every line that the Pi moves: five of the display, the backlight, and
    # three of the touch panel.
    "RES_330": 5 + 1 + 3,
    # LED enable, backlight and console; the two inputs of the LED buffer; the two outputs of
    # the screen.
    "RES_1K": 3 + 2 + 2,
    # Below LED data and clock, above the LED fault line and the two touch lines; at the
    # input switch from the over-voltage watch and above the reference.
    "RES_10K": 2 + 1 + 2 + 2,
    "RES_100K": 2,  # Below the gate of the input switch, and at its clamp.
    "TOUCH_ESD_ARRAY": 1,
    "TOUCH_BUS_MOSFET": 2,
    "SCREEN_FUSE": 1,
}
BARE_COPPER = {"COPPER_TEST_PAD": 12, "UART_PADS": 1}


def test_the_board_takes_these_quantities() -> None:
    counts = Counter(part.definition.product.key for part in placed_parts(Board()))
    assert counts == Counter(QUANTITIES | BARE_COPPER)
