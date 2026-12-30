"""Every approved part can be bought, and every claim about it says when it was read."""

import unittest
from datetime import date

from shared.components import APPROVED_COMPONENTS, BOARD_COMPONENTS, COMPONENTS
from shared.kit import OFF_BOARD_QUANTITIES
from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

_DAY = date(2026, 12, 24)
_SECOND_DAY = date(2026, 12, 27)
_THIRD_DAY = date(2026, 12, 28)
_FOURTH_DAY = date(2026, 12, 30)
_NO_PAGE_SAYS_ACTIVE = {
    "SK9822",
    "PI_SOCKET",
    "TOUCHSCREEN",
    "THREADED_INSERT",
    "PIECE_MAGNET",
    "RES_18K_PRECISION",
    "RES_5K1_PRECISION",
}
# The magnet, the damping resistor R33 and the rocker load R8 have a date of their own.
_CHOSEN_LAST = {"PIECE_MAGNET", "RES_1K_1206", "RES_1R_1206"}
# Read on the last day.
_READ_LAST = {
    "SK9822",
    "RASPBERRY_PI",
    "POWER_SUPPLY",
    "POWER_SUPPLY_27W",
    "MICRO_SD",
    "TOUCHSCREEN",
    "DISPLAY_RIBBON",
    "DISPLAY_CONNECTOR",
    "SCREEN_FUSE",
    "TOUCH_BUS_MOSFET",
    "RES_330",
}
# The input switch is the youngest circuit. These parts are used nowhere else.
_INPUT_SWITCH = {
    "INPUT_TRANSISTOR",
    "PNP_TRANSISTOR",
    "DUAL_COMPARATOR",
    "SHUNT_REFERENCE",
    "SIGNAL_DIODE",
    "RES_18K_PRECISION",
    "RES_5K1_PRECISION",
    "RES_27K",
    "RES_470K",
    "CAP_3N3",
}
# The design asks for five boards' worth of stock, the smallest batch that PCBWay's pages
# promise. No board part is used more often than the 100 nF capacitor, 140 times. A connector
# is there once.
_BOARDS = 5
_MOST_USED_ON_ONE_BOARD = 140
_ONCE_ON_A_BOARD = {"DISPLAY_CONNECTOR": 1}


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

    def test_every_stock_number_lasts_for_five_boards(self) -> None:
        per_board = (
            dict(OFF_BOARD_QUANTITIES)
            | {spec.key: _MOST_USED_ON_ONE_BOARD for spec in BOARD_COMPONENTS}
            | _ONCE_ON_A_BOARD
        )
        for spec in APPROVED_COMPONENTS:
            for source in spec.sourcing.sources:
                if source.stock is not None:
                    with self.subTest(part=spec.key, shop=source.distributor):
                        # An alternative replaces one part of the kit.
                        needed = _BOARDS * per_board.get(spec.key, 1)
                        self.assertGreaterEqual(source.stock, needed)

    def test_order_codes_and_stock_match_what_was_read(self) -> None:
        # As read by hand on the pages of LCSC, one line per part.
        expected = {
            "HALL_SENSOR": ("C140921", 139_686),
            "TCA9554": ("C477924", 4_063),
            "SK9822": ("C2829089", 168_040),
            "AHCT125": ("C155176", 6_976),
            "LED_CURRENT_SWITCH": ("C55266", 24_579),
            "RES_43K": ("C137719", 409_800),
            "INPUT_TRANSISTOR": ("C508210", 6_115),
            "PNP_TRANSISTOR": ("C53444", 292_050),
            "DUAL_COMPARATOR": ("C2865059", 20_920),
            "SHUNT_REFERENCE": ("C91075", 4_400),
            "SIGNAL_DIODE": ("C83528", 79_140),
            "RES_18K_PRECISION": ("C309650", 32_820),
            "RES_5K1_PRECISION": ("C122969", 158_080),
            "RES_27K": ("C114614", 442_600),
            "RES_470K": ("C114622", 396_500),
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
            "PI_SOCKET": ("C2977589", 23_970),
            "ROCKER_HEADER": ("C158012", 240_644),
            "CAP_100N": ("C14663", 4_000),
            "CAP_10N": ("C100042", 3_552_400),
            "CAP_1N": ("C100040", 747_900),
            "CAP_3N3": ("C107088", 142_600),
            "CAP_10U": ("C15850", 1_999_980),
            "RES_1K": ("C22548", 7_911_900),
            "RES_10K": ("C98220", 6_606_400),
            "RES_100K": ("C14675", 8_491_200),
            "RES_33": ("C108661", 2_102_800),
            "RES_56": ("C126360", 90_900),
            "TOUCH_ESD_ARRAY": ("C85364", 174_870),
            "TOUCH_BUS_MOSFET": ("C82045", 214_140),
            "SCREEN_FUSE": ("C207035", 17_410),
            "RES_330": ("C105881", 6_770_500),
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
            ("INPUT_TRANSISTOR", "DigiKey"): ("DMP4015SSS-13DICT-ND", 41_749),
            ("PNP_TRANSISTOR", "DigiKey"): ("MMBT3906LT1GOSCT-ND", 1_375_640),
            ("DUAL_COMPARATOR", "DigiKey"): ("296-LM393BIDRCT-ND", 46_697),
            ("RES_27K", "DigiKey"): ("311-27.0KHRCT-ND", 314_123),
            ("RES_470K", "DigiKey"): ("311-470KHRCT-ND", 38_169),
            ("USB_C_RECEPTACLE", "HQonline"): ("CO0889048", 21_569),
            ("CAP_470U", "DigiKey"): ("1189-1859-ND", 19_539),
            ("ROCKER_HEADER", "DigiKey"): ("455-B2B-XH-A-ND", 149_127),
            ("CAP_100N", "DigiKey"): ("311-1344-1-ND", 9_470_714),
            ("CAP_10N", "DigiKey"): ("311-1085-1-ND", 3_020_652),
            ("CAP_1N", "DigiKey"): ("311-1080-1-ND", 506_623),
            ("CAP_3N3", "DigiKey"): ("311-1082-1-ND", 171_265),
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
            ("RASPBERRY_PI", "DigiKey"): ("2648-SC0193(13)-ND", 7_472),
            ("MICRO_SD", "DigiKey"): ("2648-SC1629-ND", 5_603),
            ("POWER_SUPPLY", "DigiKey"): ("2648-SC0445-ND", 6_391),
            ("POWER_SUPPLY", "PiShop.us"): ("1660", 826),
            ("POWER_SUPPLY_27W", "DigiKey"): ("2648-SC1158-ND", 7_548),
            ("POWER_SUPPLY_27W", "PiShop.us"): ("1795-1", 1_516),
            ("TOUCHSCREEN", "ProtoSupplies"): ("DSP-22", 31),
            ("TOUCHSCREEN", "Elecrow"): ("DLS30035B", None),
            ("DISPLAY_CONNECTOR", "DigiKey"): ("612-TSW-114-08-T-S-RA-ND", 326),
            ("TOUCH_BUS_MOSFET", "DigiKey"): ("BSS138LT1GOSCT-ND", 697_034),
            ("SCREEN_FUSE", "DigiKey"): ("F2109CT-ND", 63_868),
            ("RES_330", "DigiKey"): ("311-330HRCT-ND", 1_077_931),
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

    def test_no_soldered_part_has_the_order_code_of_a_whole_reel(self) -> None:
        """A few boards need a few pieces. DigiKey marks its reels TR-ND or -2-ND."""
        reels = {
            (spec.key, source.order_code)
            for spec in BOARD_COMPONENTS
            for source in spec.sourcing.sources
            if source.distributor is Distributor.DIGIKEY
            and source.order_code.endswith(("TR-ND", "-2-ND"))
        }
        self.assertEqual(reels, set())

    def test_a_record_is_as_old_as_the_oldest_page_in_it(self) -> None:
        # These parts were read again after the first day.
        read_again = _NO_PAGE_SAYS_ACTIVE | {
            "RES_43K",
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
            "ROCKER_LEAD",
        }
        days = (
            dict.fromkeys(COMPONENTS, _DAY)
            | dict.fromkeys(read_again, _SECOND_DAY)
            | dict.fromkeys(_CHOSEN_LAST, _THIRD_DAY)
            | dict.fromkeys(_READ_LAST, _FOURTH_DAY)
            | dict.fromkeys(_INPUT_SWITCH, _FOURTH_DAY)
        )
        self.assertEqual(
            {spec.key: spec.sourcing.checked for spec in APPROVED_COMPONENTS}, days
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
            "INPUT_TRANSISTOR": "never a part whose gate stands less than 20 V",
            "SHUNT_REFERENCE": "never a TL431",
            "USB_C_RECEPTACLE": "not the -060 version",
            "HALL_SENSOR": "only after a magnet test",
            "AHCT125": "never a 74HCT125",
            "PI_SOCKET": "never one with tin contacts",
            "ROCKER_HEADER": "never a 2.0 mm PH header",
            "CAP_470U": "never a general-purpose type",
            "SK9822": "never APA102C without a new calculation",
            "PIECE_MAGNET": "never F306DM",
            "RES_1K_1206": "it may carry only 0.25 W",
            "RES_1R_1206": "the pulse of a live plug may break it",
            "TOUCHSCREEN": "never MSP3525",
            "DISPLAY_RIBBON": "never 14 single wires",
            "TOUCH_BUS_MOSFET": "never 2N7002",
            "RASPBERRY_PI": "Raspberry Pi 5 (untried on this board",
            "POWER_SUPPLY": "lets more current through before it stops an overload",
        }.items():
            with self.subTest(part=key):
                self.assertIn(warning, " ".join(COMPONENTS[key].sourcing.substitutes))

    def test_the_kit_does_not_tie_a_buyer_to_one_version(self) -> None:
        """Memory size, plug and card come in many numbers, and nearly all of them will do."""
        for key, words in {
            "RASPBERRY_PI": "any memory size, any revision",
            "MICRO_SD": "32 GB or more",
        }.items():
            with self.subTest(part=key):
                self.assertIn(words, COMPONENTS[key].description)
        plugs = " ".join(COMPONENTS["POWER_SUPPLY"].sourcing.substitutes)
        self.assertIn("another mains plug", plugs)


class SourcingRulesTest(unittest.TestCase):
    def test_a_code_of_the_wrong_shop_is_refused(self) -> None:
        for distributor, code in (
            (Distributor.LCSC, "296-47765-1-ND"),
            (Distributor.LCSC, "C"),
            (Distributor.DIGIKEY, "C140921"),
            (Distributor.ADAFRUIT, ""),
            (Distributor.HQONLINE, "2500242159"),  # The number in the page's address.
            (Distributor.PROTOSUPPLIES, "22"),
            (Distributor.ELECROW, "30035"),
            (Distributor.LITTLE_BIRD, "3835"),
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
