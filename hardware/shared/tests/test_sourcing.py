"""Every approved part can be bought, and every claim about it says when it was read."""

import unittest
from datetime import date

from shared.components import APPROVED_COMPONENTS, BOARD_COMPONENTS, COMPONENTS
from shared.kit import OFF_BOARD_QUANTITIES
from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

_DAY = date(2026, 12, 24)
_SECOND_DAY = date(2026, 12, 27)
_THIRD_DAY = date(2026, 12, 28)
_NO_PAGE_SAYS_ACTIVE = {
    "SK9822",
    "DISPLAY_CONNECTOR",
    "PI_SOCKET",
    "TOUCHSCREEN",
    "DISPLAY_CABLE",
    "THREADED_INSERT",
    "PIECE_MAGNET",
}
# The magnet, the damping resistor R33 and the rocker load R8 have a date of their own.
_CHOSEN_LAST = {"PIECE_MAGNET", "RES_1K_1206", "RES_1R_1206"}
# The design asks for ten boards' worth of stock. No board part is used more often than
# the 100 nF capacitor, about 138 times.
_BOARDS = 10
_MOST_USED_ON_ONE_BOARD = 138


class CatalogueSourcingTest(unittest.TestCase):
    def test_every_part_has_two_shops_or_a_named_substitute(self) -> None:
        for spec in APPROVED_COMPONENTS:
            with self.subTest(part=spec.key):
                sourcing = spec.sourcing
                self.assertTrue(
                    len(sourcing.sources) >= 2
                    or sourcing.substitutes
                    or sourcing.lifecycle is Lifecycle.STANDARD
                )

    def test_every_stock_number_lasts_for_ten_boards(self) -> None:
        per_board = dict(OFF_BOARD_QUANTITIES) | {
            spec.key: _MOST_USED_ON_ONE_BOARD for spec in BOARD_COMPONENTS
        }
        for spec in APPROVED_COMPONENTS:
            for source in spec.sourcing.sources:
                if source.stock is not None:
                    with self.subTest(part=spec.key, shop=source.distributor):
                        # An alternative replaces one part of the kit.
                        needed = _BOARDS * per_board.get(spec.key, 1)
                        self.assertGreaterEqual(source.stock, needed)

    def test_order_codes_and_stock_match_what_was_read(self) -> None:
        # As read by hand on the pages of LCSC and JLCPCB, one line per part.
        expected = {
            "HALL_SENSOR": ("C140921", 139_686),
            "TCA9554": ("C477924", 4_063),
            "SK9822": ("C5378730", 21_235),
            "AHCT125": ("C155176", 6_976),
            "LED_CURRENT_SWITCH": ("C55266", 24_579),
            "RES_43K": ("C137719", 409_800),
            "EFUSE": ("C3662799", 13_751),
            "RES_1K3": ("C125319", 169_100),
            "RES_47K_PRECISION": ("C326725", 30_488),
            "RES_13K_PRECISION": ("C861121", 20_920),
            "RES_220_1206": ("C137353", 282_000),
            "RES_1K_1206": ("C859155", 30_950),
            "RES_1R_1206": ("C844653", 55_940),
            "RES_47K": ("C105579", 9_995_200),
            "RES_24K": ("C137760", 844_100),
            "USB_C_RECEPTACLE": ("C165948", 153_415),
            "RES_5K1": ("C105580", 4_257_600),
            "TVS_20V": ("C364296", 146_010),
            "CAP_4U7": ("C1779", 979_820),
            "CAP_470U": ("C109066", 88_719),
            "DISPLAY_CONNECTOR": ("C5213754", 14_820),
            "PI_SOCKET": ("C2977589", 23_970),
            "ROCKER_HEADER": ("C158012", 240_644),
            "CAP_100N": ("C14663", 4_000),
            "CAP_10N": ("C100042", 3_552_400),
            "CAP_1N": ("C100040", 747_900),
            "CAP_10U": ("C15850", 1_999_980),
            "RES_1K": ("C22548", 7_911_900),
            "RES_10K": ("C98220", 6_606_400),
            "RES_100K": ("C14675", 8_491_200),
            "RES_33": ("C108661", 2_102_800),
            "RES_56": ("C126360", 90_900),
            "TOUCH_ESD_ARRAY": ("C85364", 174_870),
            "DISPLAY_CABLE": ("C2857498", 2_130),
        }
        actual = {
            spec.key: (source.order_code, source.stock)
            for spec in APPROVED_COMPONENTS
            for source in spec.sourcing.sources
            if source.distributor is Distributor.LCSC
        }
        self.assertEqual(actual, expected)

    def test_the_other_shops_match_what_was_read(self) -> None:
        # Second sources, and where the loose parts were seen in stock. The order
        # codes come from the shops' own pages; None stands for stock without a number.
        expected = {
            ("HALL_SENSOR", "DigiKey"): ("296-47765-1-ND", 15_384),
            ("TCA9554", "DigiKey"): ("296-30135-1-ND", 10_051),
            ("AHCT125", "DigiKey"): ("296-4652-1-ND", 4_998),
            ("RES_1K3", "DigiKey"): ("311-1.30KHRCT-ND", 177_356),
            ("USB_C_RECEPTACLE", "HQonline"): ("CO0889048", 21_569),
            ("TVS_20V", "DigiKey"): ("3372-SMBJ20ATR-ND", 9_000),
            ("CAP_470U", "DigiKey"): ("1189-1859-ND", 19_539),
            ("ROCKER_HEADER", "DigiKey"): ("455-B2B-XH-A-ND", 149_127),
            ("RES_47K_PRECISION", "DigiKey"): ("YAG1667CT-ND", 8_599),
            ("CAP_100N", "DigiKey"): ("311-1344-1-ND", 9_470_714),
            ("CAP_10N", "DigiKey"): ("311-1085-1-ND", 3_020_652),
            ("CAP_1N", "DigiKey"): ("311-1080-1-ND", 506_623),
            ("CAP_10U", "DigiKey"): ("1276-CL21A106KAYNNNECT-ND", 61_786),
            ("RES_10K", "DigiKey"): ("311-10.0KHRCT-ND", 429_881),
            ("RES_24K", "DigiKey"): ("311-24.0KHRCT-ND", 285_489),
            ("RES_43K", "DigiKey"): ("311-43.0KHRCT-ND", 85_938),
            ("RES_56", "DigiKey"): ("311-56.0HRCT-ND", 96_013),
            ("RES_5K1", "DigiKey"): ("311-5.10KHRCT-ND", 1_104_801),
            ("RES_1K_1206", "DigiKey"): ("13-RC1206FR-7W1KLCT-ND", 24_634),
            ("RES_1R_1206", "DigiKey"): ("541-1.00UCT-ND", 90_235),
            ("RES_220_1206", "DigiKey"): ("311-220FRCT-ND", 140_865),
            ("TOUCH_ESD_ARRAY", "HQonline"): ("PD0000348", 45_480),
            ("RASPBERRY_PI", "DigiKey"): ("2648-SC0022-ND", 9_004),
            ("RASPBERRY_PI", "PiShop.us"): ("Pi3B", 533),
            ("POWER_SUPPLY", "PiShop.us"): ("1663", 1_710),
            ("POWER_SUPPLY", "Adafruit"): ("4298", None),
            ("POWER_SUPPLY_27W", "DigiKey"): ("2648-SC1158-ND", 7_683),
            ("POWER_SUPPLY_27W", "PiShop.us"): ("1795-1", 1_867),
            ("TOUCHSCREEN", "PiShop.us"): ("1850-1", 40),
            ("TOUCHSCREEN", "Waveshare"): ("29318", None),
            ("TOUCHSCREEN", "Little Bird Electronics"): ("WS-29318", 24),
            ("POWER_SWITCH", "DigiKey"): ("EG5617-ND", 32_080),
            ("ROCKER_LEAD", "Adafruit"): ("3835", None),
            ("ROCKER_LEAD", "Little Bird Electronics"): ("AF-3835", 96),
            ("THREADED_INSERT", "3DJake"): ("RUT-GE-M3x57-001", 402),
            ("THREADED_INSERT", "ruthex"): ("GE-M3x57-001", None),
            ("PI_SPACER", "DigiKey"): ("R25-1001102-ND", 4_249),
            ("RUBBER_FOOT", "DigiKey"): ("SJ5003-0-ND", 139_440),
            ("PIECE_MAGNET", "supermagnete"): ("S-06-01-N", 115_060),
        }
        actual = {
            (spec.key, source.distributor.value): (source.order_code, source.stock)
            for spec in APPROVED_COMPONENTS
            for source in spec.sourcing.sources
            if source.distributor is not Distributor.LCSC
        }
        self.assertEqual(actual, expected)

    def test_a_record_is_as_old_as_the_oldest_page_in_it(self) -> None:
        # These parts were read again after the first day.
        read_again = _NO_PAGE_SAYS_ACTIVE | {
            "EFUSE",
            "RES_43K",
            "RES_1K3",
            "RES_13K_PRECISION",
            "RES_220_1206",
            "RES_47K",
            "RES_24K",
            "RES_5K1",
            "RES_1K",
            "RES_10K",
            "RES_100K",
            "RES_33",
            "RES_56",
            "USB_C_RECEPTACLE",
            "TVS_20V",
            "CAP_4U7",
            "CAP_100N",
            "CAP_10N",
            "CAP_1N",
            "CAP_10U",
            "TOUCH_ESD_ARRAY",
            "POWER_SUPPLY",
            "ROCKER_LEAD",
        }
        days = (
            dict.fromkeys(COMPONENTS, _DAY)
            | dict.fromkeys(read_again, _SECOND_DAY)
            | dict.fromkeys(_CHOSEN_LAST, _THIRD_DAY)
        )
        self.assertEqual(
            {spec.key: spec.sourcing.checked for spec in APPROVED_COMPONENTS}, days
        )

    def test_every_board_part_was_compared_with_the_drawing_at_jlcpcb(self) -> None:
        """A turn of 0 is a reading like any other, so it is written down as well."""
        turned = {
            "HALL_SENSOR": 180,
            "LED_CURRENT_SWITCH": 180,
            "TOUCH_ESD_ARRAY": 180,
            "DISPLAY_CONNECTOR": 180,
            "ROCKER_HEADER": 180,
            "AHCT125": 270,
            "PI_SOCKET": 270,
        }
        read = {
            spec.key: source.library_turn
            for spec in BOARD_COMPONENTS
            for source in spec.sourcing.sources
            if source.distributor is Distributor.LCSC
        }
        self.assertEqual(
            read,
            {
                spec.key: LibraryTurn(
                    turned.get(spec.key, 0),
                    _THIRD_DAY if spec.key in _CHOSEN_LAST else _SECOND_DAY,
                )
                for spec in BOARD_COMPONENTS
            },
        )

    def test_a_part_is_active_only_where_a_page_says_so(self) -> None:
        self.assertEqual(
            {
                spec.key
                for spec in APPROVED_COMPONENTS
                if spec.sourcing.lifecycle is Lifecycle.NOT_STATED
            },
            _NO_PAGE_SAYS_ACTIVE,
        )

    def test_a_part_without_that_mark_names_a_substitute(self) -> None:
        for key in _NO_PAGE_SAYS_ACTIVE:
            with self.subTest(part=key):
                self.assertTrue(COMPONENTS[key].sourcing.substitutes)

    def test_parts_with_a_known_trap_say_so_in_their_substitutes(self) -> None:
        for key, warning in {
            "TCA9554": 'never an "A" version',
            "LED_CURRENT_SWITCH": "never TPS2552, TPS2553-1 or AP22653A",
            "EFUSE": "stays off after an overload",
            "USB_C_RECEPTACLE": "not the -060 version",
            "HALL_SENSOR": "only after a magnet test",
            "PIECE_MAGNET": "never F306DM",
            "RES_1K_1206": "it may carry only 0.25 W",
            "RES_1R_1206": "never an ordinary 1206",
            "TOUCHSCREEN": "do not buy it yet",
        }.items():
            with self.subTest(part=key):
                self.assertIn(warning, " ".join(COMPONENTS[key].sourcing.substitutes))


class SourcingRulesTest(unittest.TestCase):
    def test_a_code_of_the_wrong_shop_is_refused(self) -> None:
        for distributor, code in (
            (Distributor.LCSC, "296-47765-1-ND"),
            (Distributor.LCSC, "C"),
            (Distributor.DIGIKEY, "C140921"),
            (Distributor.ADAFRUIT, ""),
            (Distributor.HQONLINE, "2500242159"),  # The number in the page's address.
            (Distributor.WAVESHARE, "WS-29318"),
            (Distributor.LITTLE_BIRD, "29318"),
            (Distributor.RUTHEX, "RUT-GE-M3x57-001"),
        ):
            with (
                self.subTest(code=code),
                self.assertRaisesRegex(ValueError, "is not an? .* order code"),
            ):
                Source(distributor, code, 1)

    def test_negative_stock_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "stock must not be negative"):
            Source(Distributor.LCSC, "C1", -1)

    def test_a_drawing_is_turned_by_quarters_only(self) -> None:
        for degrees in (45, 360, -90):
            with (
                self.subTest(degrees=degrees),
                self.assertRaisesRegex(ValueError, "0, 90, 180 or 270"),
            ):
                LibraryTurn(degrees, _DAY)

    def test_a_part_without_a_shop_must_be_standard_hardware(self) -> None:
        with self.assertRaisesRegex(ValueError, "needs a distributor"):
            Sourcing(_DAY, Lifecycle.ACTIVE, ())
        self.assertEqual(Sourcing(_DAY, Lifecycle.STANDARD, ()).sources, ())

    def test_one_shop_listed_twice_is_refused(self) -> None:
        source = Source(Distributor.LCSC, "C1", 1)
        with self.assertRaisesRegex(ValueError, "listed twice"):
            Sourcing(_DAY, Lifecycle.ACTIVE, (source, source))


if __name__ == "__main__":
    unittest.main()
