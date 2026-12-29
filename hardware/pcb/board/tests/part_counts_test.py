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
    "EFUSE": 1,
    "RES_1K3": 1,  # eFuse limit.
    "RES_47K_PRECISION": 1,
    "RES_13K_PRECISION": 1,
    "RES_220_1206": 1,
    "RES_1K_1206": 1,
    "RES_1R_1206": 1,
    "RES_47K": 2,  # Above the eFuse's enable pin, below the LED switch's.
    "RES_24K": 1,
    "USB_C_RECEPTACLE": 1,
    "RES_5K1": 2,
    "TVS_20V": 1,
    "CAP_4U7": 1,
    "CAP_470U": 2,
    "DISPLAY_CONNECTOR": 1,
    "PI_SOCKET": 1,
    "ROCKER_HEADER": 1,
    # At every LED, sensor and expander; at the LED buffer, the display connector, the
    # eFuse's input and its enable pin.
    "CAP_100N": 64 + 64 + 8 + 4,
    "CAP_10N": 1,
    "CAP_1N": 2,  # The timer and the over-voltage filter of the eFuse.
    "CAP_10U": 6,
    # LED data and clock at the Pi, screen data and clock at the Pi, screen data at the cable.
    "RES_33": 2 + 2 + 1,
    # Screen clock at the cable, LED data and clock behind the buffer, three turns.
    "RES_56": 1 + 2 + 3,
    "RES_1K": 3
    + 2,  # LED enable, backlight and console; the two inputs of the LED buffer.
    # Below LED data and clock, above the LED fault line and the two touch lines.
    "RES_10K": 2 + 1 + 2,
    "RES_100K": 1,  # Above the eFuse's fault pin.
    "TOUCH_ESD_ARRAY": 1,
}
BARE_COPPER = {"COPPER_TEST_PAD": 12, "UART_PADS": 1}


def test_the_board_takes_these_quantities() -> None:
    counts = Counter(part.definition.product.key for part in placed_parts(Board()))
    assert counts == Counter(QUANTITIES | BARE_COPPER)
