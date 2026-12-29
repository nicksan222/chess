"""A straight cable joins every contact of the screen to the net that this contact needs.

The screen side comes from the maker's schematic and pictures, the board side from KiCad,
and the shared contract says where the screen lies. That the slot counts from the end where
the pictures print a 1 is an assumption: docs/bring-up.md has it measured on the real module
before that gets power.
"""

from collections.abc import Mapping
from dataclasses import replace

import pytest

from pcb.board.board import Board
from pcb.board.tests.reading import OPEN
from pcb.components.connectors.strip_fixture import NativeLand, native_lands
from shared.dimensions import screen_on_board_xy
from shared.electronics.references import ComponentReference as Ref

# Contact and name: Waveshare 29318, schematic "3.5inch Capacitive Touch LCD", connector
# L2, and the list beside the picture of the module's back. NC joins nothing there, and the
# module pulls SD_CS up itself. Behind them the net that this contact needs.
SCREEN = """
 1 VCC      +3V3
 2 LCD_BL   LCD_BL_PWM
 3 GND      GND
 4 SCLK     LCD_SCLK_CABLE
 5 MOSI     LCD_MOSI_CABLE
 6 MISO     LCD_MISO
 7 LCD_D/C  LCD_DC
 8 LCD_RST  LCD_RST_N
 9 LCD_CS   LCD_CS_N
10 SD_CS    open
11 NC       open
12 TP_RST   TOUCH_RST_N
13 TP_SCL   TOUCH_SCL
14 TP_SDA   TOUCH_SDA
15 TP_INT   TOUCH_INT_N
16 NC       open
17 NC       open
18 NC       open
"""
NEEDED = {
    int(contact): (name, net)
    for contact, name, net in map(str.split, SCREEN.strip().splitlines())
}
# The maker's STEP file puts the middle of L2 here. It shows the back of the module, X to
# the right and Y up, and the slot opens to the right.
SLOT_MIDDLE_MM = (75.30, 27.58)
# L2 is a "0.5-18pin" and J5 has the same pitch (HCTL HC-FPC-05-09, sheet 1).
PITCH_MM = 0.5
# Chosen, no sheet gives it: a quarter of the way to the next contact.
ALIGNED_MM = PITCH_MM / 4

type Contacts = Mapping[int, NativeLand]


@pytest.fixture(scope="module")
def contacts() -> Contacts:
    """The contacts of J5, without the two tabs that hold it."""
    lands = native_lands(Board(), Ref.DISPLAY_CONNECTOR)
    return {int(number): land for number, land in lands.items() if number.isdigit()}


def nets_at_the_screen(
    contacts: Contacts, *, counted_from_below: bool = False
) -> dict[int, str]:
    """The net that the cable brings to each contact of the screen.

    The slot and J5 open towards each other, so every wire keeps its Y. In the pictures of
    the back 1 is printed beside the upper end of the slot and 18 beside the lower one.
    """
    x_mm, middle_y_mm = SLOT_MIDDLE_MM
    first, step = (18, -1) if counted_from_below else (1, 1)
    nets: dict[int, str] = {}
    for place in range(18):
        _, y_mm = screen_on_board_xy((x_mm, middle_y_mm + (8.5 - place) * PITCH_MM))
        facing = [
            land.net or OPEN
            for land in contacts.values()
            if abs(land.y_mm - y_mm) < ALIGNED_MM
        ]
        nets[first + place * step] = " and ".join(facing) or "no contact"
    return nets


def wrong_nets(nets: Mapping[int, str]) -> dict[int, str]:
    """The contacts of the screen that get another net than they need."""
    return {
        contact: f"{name} gets {nets[contact]}, needs {needed}"
        for contact, (name, needed) in NEEDED.items()
        if nets[contact] != needed
    }


def test_every_contact_of_the_screen_gets_its_net(contacts: Contacts) -> None:
    assert not wrong_nets(nets_at_the_screen(contacts))


def test_a_slot_that_counts_from_the_other_end_is_found(contacts: Contacts) -> None:
    nets = nets_at_the_screen(contacts, counted_from_below=True)
    assert wrong_nets(nets).keys() == NEEDED.keys()


def with_net(contacts: Contacts, contact: int, net: str) -> Contacts:
    return {**contacts, contact: replace(contacts[contact], net=net)}


def test_two_exchanged_lines_are_found(contacts: Contacts) -> None:
    exchanged = with_net(with_net(contacts, 5, "LCD_DC"), 7, "LCD_MOSI_CABLE")
    assert wrong_nets(nets_at_the_screen(exchanged)) == {
        5: "MOSI gets LCD_DC, needs LCD_MOSI_CABLE",
        7: "LCD_D/C gets LCD_MOSI_CABLE, needs LCD_DC",
    }


def joined_supplies(nets: Mapping[int, str]) -> dict[int, str]:
    """Contacts where a supply or ground of one side meets anything on the other side."""
    return {
        contact: f"{name} meets {nets[contact]}"
        for contact, (name, _) in NEEDED.items()
        if (name in {"VCC", "GND"} and nets[contact] != OPEN)
        or (nets[contact] in {"+3V3", "GND"} and name != "NC")
    }


def test_a_screen_that_counts_the_other_way_gets_no_supply_and_no_ground(
    contacts: Contacts,
) -> None:
    """Should the assumption be wrong, the screen stays dark and no supply is shorted."""
    assert not joined_supplies(nets_at_the_screen(contacts, counted_from_below=True))


def test_a_grounded_spare_contact_is_found(contacts: Contacts) -> None:
    """A common habit. Here it would give the ground back to a screen that is reversed."""
    grounded = with_net(contacts, 16, "GND")
    nets = nets_at_the_screen(grounded, counted_from_below=True)
    assert joined_supplies(nets) == {3: "GND meets GND"}
