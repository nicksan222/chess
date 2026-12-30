"""Screen and touch panel reach the Pi on the pins that `docs/host.md` lists."""

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import nets_of, pins_on

BOARD = Board()

# The ribbon by pin, 1 to 14. Pin 14 selects the module's card slot, which pulls itself up.
RIBBON = """
SCREEN_5V GND LCD_CS_N_CABLE LCD_RST_N_CABLE LCD_DC_CABLE LCD_MOSI_CABLE LCD_SCLK_CABLE
LCD_BL_PWM_CABLE LCD_MISO_CABLE TOUCH_SCL_5V TOUCH_RST_N_CABLE TOUCH_SDA_5V
TOUCH_INT_N_CABLE open
"""

NODES = {
    BoardNet.SCREEN_5V: "F1.2 C151.1 C152.1 J5.1",
    # Two resistors in the lines whose edges matter: at the Pi and at the ribbon.
    BoardNet.LCD_SCLK: "J1.23 R26.1",
    BoardNet.LCD_SCLK_R: "R26.2 R35.1",
    BoardNet.LCD_SCLK_CABLE: "R35.2 J5.7",
    BoardNet.LCD_MOSI: "J1.19 R27.1",
    BoardNet.LCD_MOSI_R: "R27.2 R36.1",
    BoardNet.LCD_MOSI_CABLE: "R36.2 J5.6",
    BoardNet.LCD_MISO: "J1.21 R62.2",
    BoardNet.LCD_MISO_CABLE: "R62.1 J5.9",
    BoardNet.LCD_DC: "J1.22 R65.1",
    BoardNet.LCD_DC_CABLE: "R65.2 J5.5",
    BoardNet.LCD_CS_N: "J1.24 R64.1",
    BoardNet.LCD_CS_N_CABLE: "R64.2 J5.3",
    BoardNet.LCD_RST_N: "J1.13 R60.2 R66.1",
    BoardNet.LCD_RST_N_CABLE: "R66.2 J5.4",
    BoardNet.LCD_BL_PWM: "J1.33 R30.1 R68.1",
    BoardNet.LCD_BL_PWM_CABLE: "R68.2 C170.1 J5.8",
    BoardNet.TOUCH_RST_N: "J1.11 R61.2 R67.1",
    BoardNet.TOUCH_RST_N_CABLE: "R67.2 U77.4 J5.11",
    # The source of each MOSFET faces the Pi, its drain the 5 V of the screen.
    BoardNet.TOUCH_SDA: "J1.16 R31.2 R70.1",
    BoardNet.TOUCH_SDA_CABLE: "R70.2 Q10.2",
    BoardNet.TOUCH_SDA_5V: "Q10.3 U77.1 J5.12",
    BoardNet.TOUCH_SCL: "J1.18 R32.2 R69.1",
    BoardNet.TOUCH_SCL_CABLE: "R69.2 Q11.2",
    BoardNet.TOUCH_SCL_5V: "Q11.3 U77.3 J5.10",
    # The Pi pulls this one up itself.
    BoardNet.TOUCH_INT_N: "J1.7 R63.2",
    BoardNet.TOUCH_INT_N_CABLE: "R63.1 U77.6 J5.13",
}


def test_every_wire_of_the_ribbon_has_its_net() -> None:
    assert nets_of(BOARD, "J5") == {
        str(number): net for number, net in enumerate(RIBBON.split(), start=1)
    }


@pytest.mark.parametrize("net", NODES)
def test_each_node_joins_exactly_these_pins(net: BoardNet) -> None:
    assert pins_on(BOARD, net) == set(NODES[net].split())


@pytest.mark.parametrize(
    ("reference", "nets"),
    [
        ("F1", ("+5V", "SCREEN_5V")),
        ("C151", ("SCREEN_5V", "GND")),
        ("C152", ("SCREEN_5V", "GND")),
        ("C170", ("LCD_BL_PWM_CABLE", "GND")),
        ("R30", ("LCD_BL_PWM", "GND")),
        ("R31", ("+3V3", "TOUCH_SDA")),
        ("R32", ("+3V3", "TOUCH_SCL")),
        ("R60", ("+3V3", "LCD_RST_N")),
        ("R61", ("+3V3", "TOUCH_RST_N")),
    ],
)
def test_supply_parts_and_pull_resistors(reference: str, nets: tuple[str, str]) -> None:
    assert tuple(nets_of(BOARD, reference).values()) == nets


@pytest.mark.parametrize("reference", ["Q10", "Q11"])
def test_the_level_shifters_close_at_the_voltage_of_the_pi(reference: str) -> None:
    assert nets_of(BOARD, reference)["1"] == "+3V3"


def test_the_touch_lines_are_clamped_to_ground_alone() -> None:
    """The pin for a supply would hold the bus, which rests at 5 V, at the voltage there."""
    clamp = nets_of(BOARD, "U77")
    assert (clamp["2"], clamp["5"]) == ("GND", "open")
