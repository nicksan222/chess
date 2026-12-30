"""The level check must notice a wrong wire, a wrong resistor and a part without a table.

Every fault is put into the real board, and the finding must name the pin that suffers.
"""

from collections.abc import Iterator

import pytest

from pcb.board.board import Board
from pcb.board.signals.levels import lines
from pcb.board.signals.levels.chips import CHIPS
from pcb.board.signals.levels.lines import Wiring
from pcb.board.signals.levels.power_states import POWER_STATES, WITH_ADAPTER
from pcb.board.signals.levels.raspberry_pi import BCM2837, PROCESSORS
from pcb.board.signals.levels.readings import readings, rival_outputs
from pcb.board.tests.faults import miswired, with_resistance

BOARD = Board()


def findings() -> Iterator[str]:
    """What the check says about the board as it is, in all power states."""
    wiring = Wiring(BOARD)
    for state in POWER_STATES:
        for processor in PROCESSORS:
            yield from rival_outputs(wiring, state, processor)
            for reading in readings(wiring, state, processor):
                if reading.worst.margin < 0:
                    yield str(reading)


def is_found(finding: str) -> bool:
    return any(found.startswith(finding) for found in findings())


@pytest.mark.parametrize(
    ("fault", "finding"),
    [
        # A pull-up to 5 V reaches the pins of the Pi.
        ({"R23.1": "+5V"}, "J1.36 survives"),
        ({"R31.1": "+5V"}, "J1.16 survives"),
        ({"R32.1": "LED_5V"}, "J1.18 survives"),
        ({"R60.1": "+5V"}, "J1.13 survives"),
        # The 5 V of the touch bus reach the Pi past the level shifter, or through it.
        ({"J5.12": "TOUCH_SDA_CABLE"}, "J1.16 survives"),
        ({"Q11.1": "+5V"}, "J1.18 survives"),
        ({"Q10.2": "TOUCH_SDA_5V", "Q10.3": "TOUCH_SDA_CABLE"}, "J1.16 survives"),
        # GPIO 8 is pulled up in reset, so the LEDs would come on with the Pi.
        ({"J1.37": "LCD_CS_N", "J1.24": "LED_EN"}, "U76.3 reads low"),
        ({"R14.2": "open"}, "U76.3 reads low"),
        ({"R30.2": "open"}, "J5.8 reads low"),
        # The Pi pulls the resets of the screen down until the firmware runs.
        ({"R61.1": "open"}, "J5.11 reads high"),
        # The buffer must not drive LEDs without a supply, and must reach their 3.4 V.
        ({"U5.14": "+5V"}, "U6.1 survives"),
        ({"U5.14": "+3V3"}, "U6.1 reads high"),
        ({"U1.16": "LED_5V"}, "U1.4 reads high"),
        # Two outputs on one line, or a line that lost its output.
        ({"HS1.2": "SQ_H2"}, "HS1.2 and HS2.2 drive SQ_H2"),
        ({"HS2.2": "open"}, "U1.5 reads"),
        ({"U7.1": "LED_DATA_H2_TO_H3", "U7.6": "LED_DATA_H1_TO_H2"}, "U6.6 and U7.6"),
        ({"U5.2": "LED_DATA_BUF", "U5.3": "LED_DATA_IN"}, "J1.38 and U5.3"),
        ({"J5.5": "LCD_MISO_CABLE", "J5.9": "LCD_DC_CABLE"}, "J1.22 and J5.9"),
        ({"J5.6": "LCD_MISO_CABLE", "J5.9": "LCD_MOSI_CABLE"}, "J1.19 and J5.9"),
        ({"J1.19": "LCD_MISO", "J1.21": "LCD_MOSI"}, "J1.19 and J5.9"),
        ({"J8.2": "UART_RX", "J8.3": "UART_TX"}, "J1.8 and J8.3"),
        # A serial adapter past its resistor, on a board that is switched off.
        ({"J8.3": "UART_RX"}, "J1.10 absorbs"),
        ({"U76.3": "LED_FAULT_N", "U76.4": "LED_SWITCH_EN"}, "J1.37 and U76.4"),
        ({"R9.2": "LED_CLK_5V"}, "U6.1 reads high"),
        ({"J1.40": "open"}, "U5.5 reads high"),
        ({"R38.2": "open"}, "U5.2 reads high"),
    ],
    ids=str,
)
def test_a_wrong_wire_is_noticed(fault: dict[str, str], finding: str) -> None:
    with miswired(BOARD, fault):
        assert is_found(finding)


@pytest.mark.parametrize(
    ("reference", "ohms", "finding"),
    [
        ("R23", 470, "J1.36 reads low"),  # Too strong for the LED switch.
        ("R31", 470, "J1.16 reads low"),  # Too strong for the touch controller.
        ("R32", 470, "J5.10 reads low"),
        ("R69", 3.3e3, "J1.18 reads low"),
        ("R70", 3.3e3, "J5.12 reads low"),
        ("R60", 10e3, "J5.4 reads high"),  # Too weak for a Pi that pulls down in reset.
        ("R61", 10e3, "J5.11 reads high"),
        ("R13", 100e3, "U76.3 reads high"),
        ("R14", 100e3, "U76.3 reads low"),
        ("R14", 470, "U76.3 reads high"),
        ("R26", 100e3, "J5.7 reads low"),
        ("R27", 100e3, "J5.6 reads low"),
        ("R35", 100e3, "J5.7 reads low"),
        ("R36", 100e3, "J5.6 reads low"),
        ("R62", 330, "J1.21 absorbs"),  # A Pi without 3.3 V, and a screen that runs.
        ("R63", 330, "J1.7 absorbs"),
        ("R17", 100, "U6.1 reads high"),
        ("R25", 10e3, "U6.2 reads high"),
        ("R30", 100, "J1.33 carries"),
        ("R30", 2.2e3, "J5.8 reads low"),
        ("R34", 470, "J1.10 absorbs"),
        ("R34", 10e3, "J1.10 reads high"),
    ],
)
def test_a_wrong_resistor_is_noticed(reference: str, ohms: float, finding: str) -> None:
    with with_resistance(BOARD, reference, ohms):
        assert is_found(finding)


@pytest.mark.parametrize(
    ("fault", "unjudged"),
    [
        ({"U5.8": "LED_DATA_5V"}, {"U5.8"}),  # An output that the table calls unused.
        ({"J1.15": "LED_EN", "J1.37": "open"}, {"J1.15"}),
        ({"U76.3": "LOW_SUPPLY_SENSE"}, {"U76.3"}),  # A logic input on an analogue net.
        ({"R31.1": "ROCKER_ON"}, {"R31"}),
        ({"R23.1": "VBUS"}, {"R23"}),  # A pull-up to the plug, which may carry 20 V.
        ({"Q11.1": "LCD_CS_N"}, {"Q11"}),  # A level shifter that follows a signal.
        ({"J1.36": "open", "U76.4": "open"}, {"LED_FAULT_N"}),
    ],
    ids=str,
)
def test_a_connection_without_a_table_is_noticed(
    fault: dict[str, str], unjudged: set[str]
) -> None:
    with miswired(BOARD, fault):
        assert Wiring(BOARD).unjudged(WITH_ADAPTER, BCM2837) == unjudged


def test_a_chip_without_a_table_is_noticed(monkeypatch: pytest.MonkeyPatch) -> None:
    without_leds = {key: chip for key, chip in CHIPS.items() if key != "SK9822"}
    monkeypatch.setattr(lines, "CHIPS", without_leds)
    unjudged = Wiring(BOARD).unjudged(WITH_ADAPTER, BCM2837)
    assert {"U6.1", "U6.2", "LED_DATA_H1_TO_H2"} <= unjudged
