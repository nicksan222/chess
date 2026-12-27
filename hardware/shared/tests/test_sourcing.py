"""Every approved part can be bought, and every claim about it says when it was read."""

import unittest
from datetime import date

from shared.components import APPROVED_COMPONENTS, BOARD_COMPONENTS, COMPONENTS
from shared.kit import OFF_BOARD_QUANTITIES
from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

_DAY = date(2026, 12, 24)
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

    def test_order_codes_and_stock_match_the_data_sheet(self) -> None:
        # Data sheet section 1, column "Stock at JLCPCB or LCSC", one line per part.
        expected = {
            "HALL_SENSOR": ("C140921", 139_686),
            "TCA9554": ("C477924", 4_063),
            "SK9822": ("C5378730", 22_887),
            "AHCT125": ("C155176", 6_976),
            "LED_CURRENT_SWITCH": ("C55266", 24_579),
            "RES_43K": ("C23172", 169_391),
            "EFUSE": ("C3662799", 5_824),
            "RES_1K3": ("C125319", 174_123),
            "RES_47K_PRECISION": ("C326725", 30_488),
            "RES_13K_PRECISION": ("C861121", 12_123),
            "RES_220_0805": ("C17557", 666_506),
            "RES_1K_1206": ("C4410", 1_389_481),
            "RES_47K": ("C25819", 3_928_686),
            "RES_24K": ("C23352", 529_134),
            "USB_C_RECEPTACLE": ("C165948", 167_562),
            "RES_5K1": ("C23186", 10_500_000),
            "TVS_20V": ("C364296", 148_566),
            "CAP_4U7": ("C1779", 1_084_029),
            "CAP_470U": ("C109066", 88_719),
            "DISPLAY_CONNECTOR": ("C5213754", 15_047),
            "PI_SOCKET": ("C2977589", 25_040),
            "ROCKER_HEADER": ("C158012", 240_644),
            "CAP_100N": ("C14663", 13_601_159),
            "CAP_10N": ("C57112", 2_779_419),
            "CAP_1N": ("C1588", 1_512_556),
            "CAP_10U": ("C15850", 7_082_322),
            "RES_1K": ("C21190", 23_300_000),
            "RES_10K": ("C25804", 34_700_000),
            "RES_100K": ("C25803", 13_900_000),
            "RES_33": ("C23140", 3_200_000),
            "RES_56": ("C25196", 380_856),
            "TOUCH_ESD_ARRAY": ("C7420376", 480_888),
            "DISPLAY_CABLE": ("C2857498", 2_140),
        }
        actual = {
            spec.key: (source.order_code, source.stock)
            for spec in APPROVED_COMPONENTS
            for source in spec.sourcing.sources
            if source.distributor is Distributor.LCSC
        }
        self.assertEqual(actual, expected)

    def test_the_other_shops_match_the_data_sheet(self) -> None:
        # Data sheet section 1: the columns "Second source" and "Seen in stock". The order
        # codes come from the shops' own pages; None stands for stock without a number.
        expected = {
            ("HALL_SENSOR", "DigiKey"): ("296-47765-1-ND", 15_384),
            ("TCA9554", "DigiKey"): ("296-30135-1-ND", 10_051),
            ("AHCT125", "DigiKey"): ("296-4652-1-ND", 4_998),
            ("CAP_470U", "DigiKey"): ("1189-1859-ND", 19_539),
            ("ROCKER_HEADER", "DigiKey"): ("455-B2B-XH-A-ND", 149_127),
            ("RES_47K_PRECISION", "DigiKey"): ("YAG1667CT-ND", 8_599),
            ("RASPBERRY_PI", "DigiKey"): ("2648-SC0022-ND", 9_004),
            ("RASPBERRY_PI", "PiShop.us"): ("Pi3B", 533),
            ("POWER_SUPPLY", "PiShop.us"): ("1663", 1_740),
            ("POWER_SUPPLY", "Adafruit"): ("4298", None),
            ("POWER_SUPPLY_27W", "DigiKey"): ("2648-SC1158-ND", 7_683),
            ("POWER_SUPPLY_27W", "PiShop.us"): ("1795-1", 1_867),
            ("TOUCHSCREEN", "PiShop.us"): ("1850-1", 40),
            ("TOUCHSCREEN", "PiShop.ca"): ("1850-1", 14),
            ("POWER_SWITCH", "DigiKey"): ("EG5617-ND", 32_080),
            ("ROCKER_LEAD", "Adafruit"): ("3835", None),
            ("THREADED_INSERT", "3DJake"): ("RUT-GE-M3x57-001", 415),
            ("PI_SPACER", "DigiKey"): ("R25-1001102-ND", 4_249),
            ("RUBBER_FOOT", "DigiKey"): ("SJ5003-0-ND", 139_440),
            ("PIECE_MAGNET", "supermagnete"): ("S-10-02-N", 507_170),
        }
        actual = {
            (spec.key, source.distributor.value): (source.order_code, source.stock)
            for spec in APPROVED_COMPONENTS
            for source in spec.sourcing.sources
            if source.distributor is not Distributor.LCSC
        }
        self.assertEqual(actual, expected)

    def test_every_page_was_read_on_the_day_of_the_data_sheet(self) -> None:
        self.assertEqual(
            {spec.sourcing.checked for spec in APPROVED_COMPONENTS}, {_DAY}
        )

    def test_parts_with_a_known_trap_say_so_in_their_substitutes(self) -> None:
        for key, warning in {
            "TCA9554": 'never an "A" version',
            "LED_CURRENT_SWITCH": "never TPS2552, TPS2553-1 or AP22653A",
            "EFUSE": "stays off after an overload",
            "USB_C_RECEPTACLE": "not the -060 version",
            "HALL_SENSOR": "only after a magnet test",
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
