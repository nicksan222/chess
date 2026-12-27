"""Tests for tool-independent component contracts.

Role: the approved-product catalogue is the one place that decides what may be bought, so
these tests check its invariants: unique canonical keys, a purchasing identity (maker,
MPN, package) on every part, and body envelopes that fail at definition time rather than
produce a wrong footprint later.
"""

import unittest
from datetime import date

from shared.components import (
    APPROVED_COMPONENTS,
    BOARD_COMPONENTS,
    COMPONENTS,
    PCB_SCREW,
    PCB_WASHER,
    PI_SPACER,
    PI_SPACER_SCREW,
    PIECE_MAGNET,
    PLATE_SCREW,
    POWER_SUPPLY,
    RUBBER_FOOT,
    SCREEN_SCREW,
    SCREEN_SHIM,
    SCREEN_WASHER,
    SK9822,
    THREADED_INSERT,
    TOUCHSCREEN,
    ComponentSpec,
    cap_470u,
    display_cable,
    display_connector,
    micro_sd,
    pcb_screw,
    pcb_washer,
    pi_spacer,
    plate_screw,
    power_supply,
    rocker_lead,
    rubber_foot,
    screen_screw,
    screen_washer,
    threaded_insert,
    touchscreen,
)
from shared.components.power_switch import (
    ROCKER_BODY_MM,
    ROCKER_CUTOUT_MM,
    ROCKER_FACE_MM,
    ROCKER_PANEL_RANGE_MM,
    ROCKER_TERMINAL_LENGTH_MM,
    ROCKER_TERMINAL_PITCH_MM,
    ROCKER_TERMINAL_THICKNESS_MM,
    ROCKER_TERMINAL_WIDTH_MM,
)
from shared.sourcing import Lifecycle, Sourcing

_SOURCING = Sourcing(date(2026, 12, 24), Lifecycle.STANDARD, ())

# Data sheet section 1, "On the board": the exact part numbers to be placed.
_BOARD_PART_NUMBERS = {
    "HALL_SENSOR": "DRV5032FADBZR",
    "TCA9554": "TCA9554PWR",
    "SK9822": "SK9822-A",
    "AHCT125": "SN74AHCT125DR",
    "LED_CURRENT_SWITCH": "TPS2553DBVR",
    "RES_43K": "0603WAF4302T5E",
    "EFUSE": "TPS259470ARPWR",
    "RES_1K3": "RC0603FR-071K3L",
    "RES_47K_PRECISION": "RT0603BRD0747KL",
    "RES_13K_PRECISION": "RT0603BRD0713KL",
    "RES_220_0805": "0805W8F2200T5E",
    "RES_1K_1206": "1206W4F1001T5E",
    "RES_47K": "0603WAF4702T5E",
    "RES_24K": "0603WAF2402T5E",
    "USB_C_RECEPTACLE": "TYPE-C-31-M-12",
    "RES_5K1": "0603WAF5101T5E",
    "TVS_20V": "SMBJ20A",
    "CAP_4U7": "CL21A475KAQNNNE",
    "CAP_470U": "16ZLH470MEFC8X11.5",
    "DISPLAY_CONNECTOR": "HC-FPC-05-09-18RLTAG",
    "PI_SOCKET": "2.54-2*20",
    "ROCKER_HEADER": "B2B-XH-A(LF)(SN)",
    "CAP_100N": "CC0603KRX7R9BB104",
    "CAP_10N": "0603B103K500NT",
    "CAP_1N": "CL10B102KB8NNNC",
    "CAP_10U": "CL21A106KAYNNNE",
    "RES_1K": "0603WAF1001T5E",
    "RES_10K": "0603WAF1002T5E",
    "RES_100K": "0603WAF1003T5E",
    "RES_33": "0603WAF330JT5E",
    "RES_56": "0603WAF560JT5E",
    "TOUCH_ESD_ARRAY": "SRV05-4",
}
# Key | body | largest outline on the board with its height: the nominal and the largest
# size in the maker's drawing. Outlines count the leads and are turned like the land
# pattern, so their first two numbers can be the other way round.
_CHIP_AND_CONNECTOR_SIZES = """
SK9822             | 5.4 5.0 1.6    | 5.5 5.1 1.7
HALL_SENSOR        | 2.92 1.3 1.12  | 2.64 3.04 1.12
TCA9554            | 5.0 4.4 1.2    | 6.6 5.1 1.2
AHCT125            | 8.7 6.2 1.75   | 6.2 8.75 1.75
LED_CURRENT_SWITCH | 2.9 1.6 1.45   | 3.0 3.05 1.45
EFUSE              | 2.0 2.0 1.0    | 2.1 2.1 1.0
TVS_20V            | 5.3 3.6 2.3    | 5.6 3.95 2.45
TOUCH_ESD_ARRAY    | 2.9 1.6 1.1    | 3.0 3.0 1.3
USB_C_RECEPTACLE   | 8.94 7.35 3.26 | 8.94 7.35 3.31
DISPLAY_CONNECTOR  | 11.0 3.5 1.0   | 11.15 5.0 1.65
PI_SOCKET          | 51.05 5.08 8.5 | 5.1 51.3 8.7
ROCKER_HEADER      | 7.4 5.75 9.8   | 7.4 5.75 9.8
CAP_1N             | 1.6 0.8 0.8    | 1.75 0.95 0.95
CAP_10N            | 1.6 0.8 0.8    | 1.75 0.95 0.95
CAP_100N           | 1.6 0.8 0.8    | 1.75 0.95 0.95
CAP_4U7            | 2.0 1.25 1.25  | 2.15 1.4 1.4
CAP_10U            | 2.0 1.25 1.25  | 2.2 1.45 1.45
CAP_470U           | 8.0 8.0 11.5   | 8.5 8.5 13.0
"""
_RESISTOR_SIZES = """
0603 (1608 metric) | 1.6 0.8 0.45   | 1.7 0.9 0.55
0805 (2012 metric) | 2.0 1.25 0.55  | 2.15 1.4 0.65
1206 (3216 metric) | 3.1 1.55 0.55  | 3.25 1.7 0.65
"""


def _sizes(table: str) -> dict[str, tuple[tuple[float, ...], ...]]:
    rows = (line.split("|") for line in table.strip().splitlines())
    return {
        name.strip(): tuple(tuple(map(float, cell.split())) for cell in cells)
        for name, *cells in rows
    }


def _component(**changes: tuple[float, float, float] | None) -> ComponentSpec:
    """Return a valid part with selected sizes changed."""
    return ComponentSpec(
        "X",
        "test",
        "pkg",
        "maker",
        "mpn",
        body_mm=changes.get("body_mm"),
        envelope_mm=changes.get("envelope_mm"),
        sourcing=_SOURCING,
    )


class ComponentsTest(unittest.TestCase):
    def test_component_keys_are_canonical(self) -> None:
        self.assertEqual(COMPONENTS[SK9822.key], SK9822)
        self.assertEqual(len(COMPONENTS), len(APPROVED_COMPONENTS))

    def test_every_approved_part_has_purchasing_identity(self) -> None:
        for key, spec in COMPONENTS.items():
            with self.subTest(part=key):
                self.assertTrue(spec.manufacturer)
                self.assertTrue(spec.mpn)
                self.assertTrue(spec.package)

    def test_board_parts_are_the_ones_in_the_data_sheet(self) -> None:
        self.assertEqual(
            {spec.key: spec.mpn for spec in BOARD_COMPONENTS}, _BOARD_PART_NUMBERS
        )

    def test_every_board_part_has_a_datasheet_and_an_envelope_over_its_body(
        self,
    ) -> None:
        for spec in BOARD_COMPONENTS:
            with self.subTest(part=spec.key):
                self.assertTrue(spec.datasheet.startswith("https://"))
                body = sorted(spec.require_body_mm()[:2])
                envelope = sorted(spec.require_envelope_mm()[:2])
                self.assertGreaterEqual(envelope[0], body[0])
                self.assertGreaterEqual(envelope[1], body[1])
                self.assertGreaterEqual(
                    spec.require_envelope_mm()[2], spec.require_body_mm()[2]
                )

    def test_sizes_of_the_board_parts_match_the_makers_drawings(self) -> None:
        chips = _sizes(_CHIP_AND_CONNECTOR_SIZES)
        resistors = _sizes(_RESISTOR_SIZES)
        for spec in BOARD_COMPONENTS:
            table, name = (
                (resistors, spec.package)
                if spec.key.startswith("RES_")
                else (chips, spec.key)
            )
            with self.subTest(part=spec.key):
                self.assertEqual((spec.body_mm, spec.envelope_mm), table[name])

    def test_sizes_of_the_screws_and_spacers_match_their_standards(self) -> None:
        """Diameter, diameter and length over all; a screw is its head plus its thread."""
        for spec, diameter, lengths in (
            (PCB_SCREW, 5.5, (3.0, 8.0)),
            (PLATE_SCREW, 5.7, (1.65, 8.0)),
            (SCREEN_SCREW, 4.5, (2.5, 20.0)),
            (PI_SPACER_SCREW, 5.0, (2.1, 6.0)),
            (PCB_WASHER, 9.0, (0.8,)),
            (SCREEN_WASHER, 6.0, (0.5,)),
            (SCREEN_SHIM, 6.0, (0.5,)),
            (THREADED_INSERT, 4.6, (5.7,)),
            (PI_SPACER, 5.0, (11.0,)),
            (RUBBER_FOOT, 11.18, (5.0,)),
            (PIECE_MAGNET, 10.0, (2.0,)),
        ):
            with self.subTest(part=spec.key):
                self.assertEqual(
                    spec.require_body_mm(), (diameter, diameter, sum(lengths))
                )

    def test_the_sizes_beside_a_part_agree_with_its_body(self) -> None:
        for spec, diameter, length in (
            (
                PCB_SCREW,
                None,
                pcb_screw.PCB_SCREW_HEAD_HEIGHT_MM + pcb_screw.PCB_SCREW_LENGTH_MM,
            ),
            (
                PLATE_SCREW,
                plate_screw.PLATE_SCREW_HEAD_DIAMETER_MM,
                plate_screw.PLATE_SCREW_HEAD_HEIGHT_MM
                + plate_screw.PLATE_SCREW_LENGTH_MM,
            ),
            (
                SCREEN_SCREW,
                None,
                screen_screw.SCREEN_SCREW_HEAD_HEIGHT_MM
                + screen_screw.SCREEN_SCREW_LENGTH_MM,
            ),
            (
                PCB_WASHER,
                pcb_washer.PCB_WASHER_DIAMETER_MM,
                pcb_washer.PCB_WASHER_THICKNESS_MM,
            ),
            (
                SCREEN_WASHER,
                screen_washer.SCREEN_WASHER_DIAMETER_MM,
                screen_washer.SCREEN_WASHER_THICKNESS_MM,
            ),
            (THREADED_INSERT, None, threaded_insert.INSERT_LENGTH_MM),
            (PI_SPACER, None, pi_spacer.PI_SPACER_LENGTH_MM),
            (
                RUBBER_FOOT,
                rubber_foot.RUBBER_FOOT_DIAMETER_MM,
                rubber_foot.RUBBER_FOOT_HEIGHT_MM,
            ),
        ):
            with self.subTest(part=spec.key):
                body = spec.require_body_mm()
                self.assertEqual(body[2], length)
                if diameter is not None:
                    self.assertEqual(body[0], diameter)

    def test_the_screen_link_and_supply_match_the_data_sheet(self) -> None:
        self.assertEqual(display_connector.DISPLAY_CONTACT_COUNT, 18)
        self.assertEqual(display_connector.DISPLAY_CONTACT_PITCH_MM, 0.5)
        self.assertEqual(display_cable.DISPLAY_CABLE_LENGTH_MM, 50.0)
        self.assertEqual(display_cable.DISPLAY_CABLE_WIDTH_MM, 9.5)
        self.assertEqual(cap_470u.CAP_470U_LEAD_PITCH_MM, 3.5)
        self.assertEqual(rocker_lead.ROCKER_LEAD_LENGTH_MM, 212.0)
        self.assertEqual(power_supply.POWER_SUPPLY_OUTPUT_VOLTS, 5.1)
        self.assertEqual(power_supply.POWER_SUPPLY_RATED_AMPERES, 3.0)
        self.assertEqual(micro_sd.MICRO_SD_CAPACITY_GIGABYTES, 32)
        self.assertEqual(
            (
                touchscreen.TOUCHSCREEN_WIDTH_PIXELS,
                touchscreen.TOUCHSCREEN_HEIGHT_PIXELS,
            ),
            (320, 480),
        )

    def test_the_screen_module_is_as_large_as_its_boxes(self) -> None:
        """Waveshare's STEP file: 92.45 x 61.01 x 10.55 mm over the glass and connectors."""
        glass = touchscreen.TOUCHSCREEN_GLASS
        back = max(box.z_mm[1] for box in touchscreen.TOUCHSCREEN_REAR_PARTS)
        self.assertEqual(TOUCHSCREEN.body_mm, (92.45, 61.01, 10.55))
        for size, (low, high) in zip(
            TOUCHSCREEN.require_body_mm(),
            (glass.x_mm, glass.y_mm, (glass.z_mm[0], back)),
            strict=True,
        ):
            self.assertAlmostEqual(size, high - low)

    def test_empty_identity_fields_are_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "mpn must not be empty"):
            ComponentSpec("X", "test", "pkg", "maker", "", sourcing=_SOURCING)

    def test_invalid_component_sizes_fail_at_definition_time(self) -> None:
        with self.assertRaisesRegex(ValueError, "body dimensions must be positive"):
            _component(body_mm=(1.0, 0.0, 1.0))
        with self.assertRaisesRegex(ValueError, "envelope dimensions must be positive"):
            _component(envelope_mm=(1.0, 1.0, -1.0))

    def test_required_dimensions_fail_clearly_when_absent(self) -> None:
        # The LED body size is a datasheet fact other domains depend on (courtyard, plate
        # pocket); pinned here so a catalogue edit is noticed.
        # Opsco SPC/SK9822-A Rev 01 p3 §4: 5.4 over leads x 5.0 x 1.6 mm.
        self.assertEqual(SK9822.require_body_mm(), (5.4, 5.0, 1.6))
        with self.assertRaisesRegex(ValueError, "POWER_SUPPLY has no body dimensions"):
            POWER_SUPPLY.require_body_mm()
        with self.assertRaisesRegex(ValueError, "TOUCHSCREEN has no envelope"):
            TOUCHSCREEN.require_envelope_mm()

    def test_rocker_geometry_lives_beside_its_approved_product(self) -> None:
        self.assertEqual(ROCKER_BODY_MM, (18.9, 11.6, 12.9))
        self.assertEqual(ROCKER_CUTOUT_MM, (19.4, 13.0))
        self.assertEqual(ROCKER_PANEL_RANGE_MM, (1.25, 2.0))
        self.assertEqual(ROCKER_FACE_MM, (21.0, 6.0, 15.0))
        self.assertEqual(ROCKER_TERMINAL_LENGTH_MM, 7.0)
        self.assertEqual(ROCKER_TERMINAL_PITCH_MM, 7.0)
        self.assertEqual(ROCKER_TERMINAL_WIDTH_MM, 4.8)
        self.assertEqual(ROCKER_TERMINAL_THICKNESS_MM, 0.8)


if __name__ == "__main__":
    unittest.main()
