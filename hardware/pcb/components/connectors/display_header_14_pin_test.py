"""The ribbon of the screen must meet the right pins of the header on the underside."""

import unittest

from pcb.harness import Circuit, Net, NoConnect, PadShape, PinRole
from shared.components import DISPLAY_CONNECTOR
from shared.components.display_connector import (
    DISPLAY_CONNECTOR_HOLES_X_MM,
    DISPLAY_CONNECTOR_TAILS_MM,
)
from shared.components.touchscreen import (
    TOUCHSCREEN_FIRST_PIN_MM,
    TOUCHSCREEN_PIN_PITCH_MM,
)
from shared.dimensions import PCB_SCREEN_OPENING_MM, screen_on_board_xy
from shared.electronics.display_connector import DisplayConnectorPin as Pin
from shared.electronics.references import ComponentReference

from .display_header_14_pin import (
    DISPLAY_HEADER_DEFINITION,
    PLASTIC_FROM_HOLES_MM,
    PLASTIC_MM,
    DisplayHeader14Pin,
)
from .strip_fixture import (
    BOARD,
    courtyard_margin_mm,
    native_lands,
    pin_one_mark,
    strip_placement,
)

J5 = ComponentReference.DISPLAY_CONNECTOR


class Nets(Net):
    """Named like the signals that the maker of the module prints beside its pins."""

    VCC = "VCC"
    GND = "GND"
    LCD_CS = "LCD_CS"
    LCD_RST = "LCD_RST"
    LCD_RS = "LCD_RS"
    SDI = "SDI"
    SCK = "SCK"
    LED = "LED"
    SDO = "SDO"
    CTP_SCL = "CTP_SCL"
    CTP_RST = "CTP_RST"
    CTP_SDA = "CTP_SDA"
    CTP_INT = "CTP_INT"


# LCDWIKI MSP3526, drawing of 2023-04-15: the pins of the module from 1 to 14.
MODULE_PINS = [*(net.label for net in Nets), ""]


def board() -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=BOARD)
    circuit.place(
        DisplayHeader14Pin,
        reference=J5,
        placement=strip_placement(J5),
        purpose="ribbon of the screen",
        five_volts=Nets.VCC,
        ground=Nets.GND,
        display_select_n=Nets.LCD_CS,
        display_reset_n=Nets.LCD_RST,
        data_or_command=Nets.LCD_RS,
        data_to_display=Nets.SDI,
        clock=Nets.SCK,
        backlight=Nets.LED,
        data_from_display=Nets.SDO,
        touch_clock=Nets.CTP_SCL,
        touch_reset_n=Nets.CTP_RST,
        touch_data=Nets.CTP_SDA,
        touch_interrupt_n=Nets.CTP_INT,
    )
    return circuit


class DisplayHeader14PinTest(unittest.TestCase):
    def test_every_pin_lies_level_with_the_same_pin_of_the_module(self) -> None:
        """So the ribbon runs straight across the opening, without a turn or a twist."""
        lands = native_lands(board(), J5)
        x_mm, first_y_mm = TOUCHSCREEN_FIRST_PIN_MM
        for index, net in enumerate(MODULE_PINS):
            land = lands[str(index + 1)]
            module = screen_on_board_xy(
                (x_mm, first_y_mm - index * TOUCHSCREEN_PIN_PITCH_MM)
            )
            with self.subTest(pin=index + 1):
                self.assertEqual(land.net, net)
                self.assertAlmostEqual(land.y_mm, module[1], places=3)
                self.assertAlmostEqual(land.x_mm, 56.7)

    def test_the_free_ends_point_over_the_opening(self) -> None:
        """The part hangs below the board, and its plastic keeps inside the edge."""
        place = strip_placement(J5)
        self.assertEqual(place.side.name, "BOTTOM")
        lands = native_lands(board(), J5)
        plastic_front = lands["1"].x_mm - PLASTIC_FROM_HOLES_MM - PLASTIC_MM
        self.assertGreater(plastic_front, PCB_SCREEN_OPENING_MM.x1 + 1.0)
        # Three quarters of the free ends stand over the opening, where the plug comes on.
        self.assertLess(plastic_front - 5.84, PCB_SCREEN_OPENING_MM.x1 - 4.0)

    def test_the_holes_are_those_of_the_catalogues(self) -> None:
        """Samtec F-226 asks for 1.02 +-0.03 mm; a square pin of 0.64 mm is 0.91 across."""
        for land in native_lands(board(), J5).values():
            self.assertEqual(land.hole_mm, (1.1, 1.1))
            self.assertEqual(land.size, (1.7, 1.7))
            self.assertTrue(land.on_top and land.on_bottom)
        tails_x_mm, tails_y_mm, _ = DISPLAY_CONNECTOR_TAILS_MM
        self.assertEqual((tails_x_mm, tails_y_mm), (1.7, round(13 * 2.54 + 1.7, 2)))

    def test_pin_1_is_square_marked_and_carries_the_supply(self) -> None:
        pattern = DISPLAY_HEADER_DEFINITION.land_pattern
        assert pattern is not None
        square = [pad.pin for pad in pattern.pads if pad.shape is PadShape.RECTANGLE]
        self.assertEqual(square, [Pin.FIVE_VOLTS])
        dot_x_mm, dot_y_mm = pin_one_mark(board(), J5)
        lands = native_lands(board(), J5)
        self.assertAlmostEqual(dot_x_mm, lands["1"].x_mm)
        self.assertGreater(dot_y_mm, lands["1"].y_mm + 0.85)

    def test_only_the_card_select_stays_open(self) -> None:
        (header,) = board().components()
        unused = {
            endpoint.pin
            for endpoint, connection in header.pin_connections()
            if isinstance(connection, NoConnect)
        }
        self.assertEqual(unused, {Pin.CARD_SELECT_N})
        self.assertEqual(
            DISPLAY_HEADER_DEFINITION.pin_roles, dict.fromkeys(Pin, PinRole.PASSIVE)
        )

    def test_the_courtyard_holds_the_largest_substitute(self) -> None:
        envelope = DISPLAY_CONNECTOR.require_envelope_mm()
        self.assertGreaterEqual(
            courtyard_margin_mm(DISPLAY_HEADER_DEFINITION, envelope), 0.25
        )

    def test_the_model_has_its_plastic_and_free_ends_where_samtec_draws_them(
        self,
    ) -> None:
        """Catalogue page F-226, -08 with -RA: B 5.84, D 1.52 mm; the plastic is 2.54."""
        model = DISPLAY_HEADER_DEFINITION.model_3d
        assert model is not None
        plastic, *ends = model.solids
        near = plastic.center_mm[0] - plastic.size_mm[0] / 2
        self.assertAlmostEqual(near - DISPLAY_CONNECTOR_HOLES_X_MM, 1.52)
        self.assertEqual(len(ends), len(Pin))
        for end in ends:
            tip = end.center_mm[0] + end.size_mm[0] / 2
            self.assertAlmostEqual(
                tip - DISPLAY_CONNECTOR_HOLES_X_MM, 1.52 + 2.54 + 5.84
            )
