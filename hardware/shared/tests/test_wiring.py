"""Tests for shared board wiring and coordinate mappings."""

import unittest

from shared import dimensions, wiring
from shared.electronics import RaspberryPiHeaderComponent, RaspberryPiHeaderPin
from shared.hall_banks import FILES, SquarePosition
from shared.wiring import HostSignal

# Data sheet section 2, pin by pin: GPIO number and net. A missing net stays open.
_HEADER_TABLE: dict[int, tuple[int | None, str | None]] = {
    1: (None, "+3V3"),
    2: (None, "+5V"),
    3: (2, "I2C_SDA"),
    4: (None, "+5V"),
    5: (3, "I2C_SCL"),
    6: (None, "GND"),
    7: (4, "TOUCH_INT_N"),
    8: (14, "UART_TX"),
    9: (None, "GND"),
    10: (15, "UART_RX"),
    11: (17, "TOUCH_RST_N"),
    12: (18, None),
    13: (27, "LCD_RST_N"),
    14: (None, "GND"),
    15: (22, None),
    16: (23, "TOUCH_SDA"),
    17: (None, "+3V3"),
    18: (24, "TOUCH_SCL"),
    19: (10, "LCD_MOSI"),
    20: (None, "GND"),
    21: (9, "LCD_MISO"),
    22: (25, "LCD_DC"),
    23: (11, "LCD_SCLK"),
    24: (8, "LCD_CS_N"),
    25: (None, "GND"),
    26: (7, None),
    27: (0, None),
    28: (1, None),
    29: (5, None),
    30: (None, "GND"),
    31: (6, None),
    32: (12, None),
    33: (13, "LCD_BL_PWM"),
    34: (None, "GND"),
    35: (19, None),
    36: (16, "LED_FAULT_N"),
    37: (26, "LED_EN"),
    38: (20, "LED_DATA"),
    39: (None, "GND"),
    40: (21, "LED_CLK"),
}


class HeaderTest(unittest.TestCase):
    def test_header_pins_match_the_data_sheet_table(self) -> None:
        self.assertEqual(
            {
                int(pin.value): (pin.gpio, wiring.HEADER_NETS[pin])
                for pin in RaspberryPiHeaderPin
            },
            _HEADER_TABLE,
        )

    def test_every_signal_reaches_exactly_one_header_pin(self) -> None:
        nets = list(wiring.HEADER_NETS.values())
        self.assertEqual(set(wiring.HOST_GPIO), set(HostSignal))
        for signal in HostSignal:
            with self.subTest(signal=signal):
                self.assertEqual(nets.count(signal.value), 1)

    def test_assigned_gpio_are_unique_and_leave_the_reserved_ones_alone(self) -> None:
        self.assertEqual(len(set(wiring.ASSIGNED_GPIO)), len(wiring.ASSIGNED_GPIO))
        reserved = {*wiring.SPI1_CLAIMED_GPIO, *wiring.ID_EEPROM_GPIO}
        self.assertFalse(reserved & set(wiring.ASSIGNED_GPIO))

    def test_touch_has_a_bus_of_its_own(self) -> None:
        self.assertEqual((wiring.SENSOR_BUS, wiring.TOUCH_BUS), (1, 7))

    def test_a_pin_name_that_carries_a_signal_agrees_with_its_net(self) -> None:
        for pin, net in wiring.HEADER_NETS.items():
            if pin.gpio is not None and net is not None:
                with self.subTest(pin=pin.name):
                    self.assertEqual(pin.name, f"{net}_GPIO{pin.gpio}")

    def test_only_series_terminated_signals_have_a_far_side_net(self) -> None:
        self.assertEqual(
            wiring.behind_series_resistor(HostSignal.LCD_SCLK), "LCD_SCLK_R"
        )
        with self.assertRaisesRegex(ValueError, "LCD_DC has no series resistor"):
            wiring.behind_series_resistor(HostSignal.LCD_DC)

    def test_legend_names_every_connected_pin_once(self) -> None:
        self.assertEqual(
            RaspberryPiHeaderComponent.silkscreen_pinout_lines(),
            (
                "J1 PI: 3 SDA  5 SCL  7 T-INT  8 TX  10 RX  11 T-RST",
                "13 LCD-RST  16 T-SDA  18 T-SCL  19 MOSI  21 MISO  22 DC  23 SCLK  24 CS",
                "33 BL  36 LED-FLT  37 LED-EN  38 LED-DATA  40 LED-CLK",
                "1/17 3V3 | 2/4 5V | 6/9/14/20/25/30/34/39 GND",
            ),
        )


class WiringTest(unittest.TestCase):
    def test_files_match_board_width(self):
        self.assertEqual(len(FILES), dimensions.GRID_COUNT)

    def test_square_names_round_trip(self):
        for rank in range(dimensions.GRID_COUNT):
            for file_index in range(dimensions.GRID_COUNT):
                position = SquarePosition(file_index, rank)
                self.assertEqual(wiring.parse_square(position.name), position)

    def test_square_position_rejects_invalid_names_and_coordinates(self):
        for name in ("", "I1", "A0", "A9", "Afoo"):
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "invalid square"),
            ):
                wiring.parse_square(name)
        with self.assertRaisesRegex(ValueError, "invalid square coordinates"):
            SquarePosition(-1, 0)

    def test_compact_banks_cover_all_inputs_and_addresses(self):
        banks = dimensions.HALL_BANKS
        self.assertEqual(len(banks), 8)
        members = [member for bank in banks for member in bank.members]
        self.assertEqual(len(members), 64)
        self.assertEqual(len(set(members)), 64)
        self.assertEqual({bank.address for bank in banks}, set(range(0x20, 0x28)))
        for bank in banks:
            self.assertEqual(len(bank.members), 8)
            # Four squares wide along X, where the ranks run, and two deep along Y.
            self.assertEqual(len({position.rank for position in bank.members}), 4)
            self.assertEqual(len({position.file_index for position in bank.members}), 2)
            self.assertEqual(
                sum(int(high) << bit for bit, high in enumerate(bank.straps)),
                bank.index,
            )

    def test_each_expander_reads_its_published_squares_in_channel_order(self):
        # Data sheet section 6, word for word: P0 to P7 of each address.
        expected = {
            0x20: "H1 H2 G1 G2 H3 H4 G3 G4",
            0x21: "H5 H6 G5 G6 H7 H8 G7 G8",
            0x22: "F1 F2 E1 E2 F3 F4 E3 E4",
            0x23: "F5 F6 E5 E6 F7 F8 E7 E8",
            0x24: "D1 D2 C1 C2 D3 D4 C3 C4",
            0x25: "D5 D6 C5 C6 D7 D8 C7 C8",
            0x26: "B1 B2 A1 A2 B3 B4 A3 A4",
            0x27: "B5 B6 A5 A6 B7 B8 A7 A8",
        }
        actual = {
            bank.address: " ".join(member.name for member in bank.members)
            for bank in dimensions.HALL_BANKS
        }
        self.assertEqual(actual, expected)

    def test_banks_are_labelled_by_their_opposite_corners(self):
        self.assertEqual(
            [bank.label for bank in dimensions.HALL_BANKS],
            ["H1-G4", "H5-G8", "F1-E4", "F5-E8", "D1-C4", "D5-C8", "B1-A4", "B5-A8"],
        )

    def test_led_link_nets_identify_both_squares(self):
        left = SquarePosition.parse("H1")
        right = SquarePosition.parse("H2")
        self.assertEqual(
            wiring.led_link_nets(left, right),
            ("LED_DATA_H1_TO_H2", "LED_CLOCK_H1_TO_H2"),
        )

    def test_square_mappings_are_bijective(self):
        positions = [
            SquarePosition(file_index, rank)
            for rank in range(dimensions.GRID_COUNT)
            for file_index in range(dimensions.GRID_COUNT)
        ]
        self.assertEqual(
            len({wiring.expander_of(position) for position in positions}),
            len(positions),
        )

    def test_expander_assignment_has_named_fields(self):
        assignment = wiring.expander_of(wiring.parse_square("G3"))

        self.assertEqual(assignment.bank, dimensions.HALL_BANKS[0])
        self.assertEqual(assignment.pin_index, 6)


if __name__ == "__main__":
    unittest.main()
