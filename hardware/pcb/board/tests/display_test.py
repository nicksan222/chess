"""Screen and touch panel reach the Pi on the pins that `docs/host.md` lists."""

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import nets_of, pins_on

BOARD = Board()

# The cable by contact, 1 to 18. Contact 10 selects the module's card slot, which pulls
# itself up; 11 and 16 to 18 have no use in the module.
CABLE = """
+3V3 LCD_BL_PWM GND LCD_SCLK_CABLE LCD_MOSI_CABLE LCD_MISO LCD_DC LCD_RST_N LCD_CS_N
open open TOUCH_RST_N TOUCH_SCL TOUCH_SDA TOUCH_INT_N open open open
"""

NODES = {
    # Two resistors in each of the lines whose edges matter: at the Pi and at the cable.
    BoardNet.LCD_SCLK: "J1.23 R26.1",
    BoardNet.LCD_SCLK_R: "R26.2 R35.1",
    BoardNet.LCD_SCLK_CABLE: "R35.2 J5.4",
    BoardNet.LCD_MOSI: "J1.19 R27.1",
    BoardNet.LCD_MOSI_R: "R27.2 R36.1",
    BoardNet.LCD_MOSI_CABLE: "R36.2 J5.5",
    BoardNet.LCD_MISO: "J1.21 J5.6",
    BoardNet.LCD_DC: "J1.22 J5.7",
    BoardNet.LCD_CS_N: "J1.24 J5.9",
    # No pull-down on either reset: against the module's 4.7 kohm it gives 2.24 V.
    BoardNet.LCD_RST_N: "J1.13 J5.8",
    BoardNet.TOUCH_RST_N: "J1.11 J5.12 U77.1",
    BoardNet.LCD_BL_PWM: "J1.33 J5.2 R30.1",
    BoardNet.TOUCH_SDA: "J1.16 J5.14 R31.2 U77.3",
    BoardNet.TOUCH_SCL: "J1.18 J5.13 R32.2 U77.4",
    # The Pi pulls this one up itself.
    BoardNet.TOUCH_INT_N: "J1.7 J5.15 U77.6",
}


def test_every_cable_contact_has_its_net() -> None:
    contacts = nets_of(BOARD, "J5")
    assert contacts == {
        str(number): net for number, net in enumerate(CABLE.split(), start=1)
    }


@pytest.mark.parametrize("net", NODES)
def test_each_node_joins_exactly_these_pins(net: BoardNet) -> None:
    assert pins_on(BOARD, net) == set(NODES[net].split())


@pytest.mark.parametrize(
    ("reference", "nets"),
    [
        ("C151", ("+3V3", "GND")),
        ("C152", ("+3V3", "GND")),
        ("R30", ("LCD_BL_PWM", "GND")),
        ("R31", ("+3V3", "TOUCH_SDA")),
        ("R32", ("+3V3", "TOUCH_SCL")),
    ],
)
def test_supply_capacitors_and_pull_resistors(
    reference: str, nets: tuple[str, str]
) -> None:
    assert tuple(nets_of(BOARD, reference).values()) == nets


def test_the_touch_lines_are_clamped_between_ground_and_their_supply() -> None:
    clamp = nets_of(BOARD, "U77")
    assert (clamp["2"], clamp["5"]) == ("GND", "+3V3")
