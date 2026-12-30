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
    SCREEN_FUSE,
    SK9822,
    THREADED_INSERT,
    TOUCHSCREEN,
    ComponentSpec,
    cap_470u,
    display_connector,
    display_ribbon,
    pcb_screw,
    pcb_washer,
    pi_spacer,
    piece_magnet,
    plate_screw,
    power_supply,
    rubber_foot,
    screen_fuse,
    threaded_insert,
    touchscreen,
)
from shared.components.power_switch import (
    ROCKER_BODY_MM,
    ROCKER_CUTOUT_RANGE_MM,
    ROCKER_FACE_MM,
    ROCKER_PANEL_RANGE_MM,
    ROCKER_TERMINAL_LENGTH_MM,
    ROCKER_TERMINAL_PITCH_MM,
    ROCKER_TERMINAL_THICKNESS_MM,
    ROCKER_TERMINAL_WIDTH_MM,
)
from shared.sourcing import Lifecycle, Sourcing

_SOURCING = Sourcing(date(2026, 12, 24), Lifecycle.STANDARD, ())

# On the board: the exact part numbers to be placed.
_BOARD_PART_NUMBERS = {
    "HALL_SENSOR": "DRV5032FADBZR",
    "TCA9554": "TCA9554PWR",
    "SK9822": "SK9822",
    "AHCT125": "SN74AHCT125DR",
    "LED_CURRENT_SWITCH": "TPS2553DBVR",
    "RES_43K": "RC0603FR-0743KL",
    "INPUT_TRANSISTOR": "DMP4015SSS-13",
    "PNP_TRANSISTOR": "MMBT3906LT1G",
    "DUAL_COMPARATOR": "LM393BIDR",
    "SHUNT_REFERENCE": "TLV431BSN1T1G",
    "SIGNAL_DIODE": "1N4148W-7-F",
    "RES_18K_PRECISION": "RT0603BRD0718KL",
    "RES_5K1_PRECISION": "RT0603BRD075K1L",
    "RES_27K": "RC0603FR-0727KL",
    "RES_470K": "RC0603FR-07470KL",
    "RES_220_1206": "RC1206FR-07220RL",
    "RES_1K_1206": "RC1206FR-7W1KL",
    "RES_1R_1206": "CRCW12061R00FKEAHP",
    "RES_47K": "RC0603FR-0747KL",
    "RES_24K": "RC0603FR-0724KL",
    "USB_C_RECEPTACLE": "TYPE-C-31-M-12",
    "RES_5K1": "RC0603FR-075K1L",
    "TVS_20V": "SMBJ20A",
    "CAP_4U7": "CL21A475KAQNNNE",
    "CAP_470U": "16ZLH470MEFC8X11.5",
    "DISPLAY_CONNECTOR": "TSW-114-08-T-S-RA",
    "PI_SOCKET": "2.54-2*20",
    "ROCKER_HEADER": "B2B-XH-A(LF)(SN)",
    "CAP_100N": "CC0603KRX7R9BB104",
    "CAP_10N": "CC0603KRX7R9BB103",
    "CAP_1N": "CC0603KRX7R9BB102",
    "CAP_3N3": "CC0603KRX7R9BB332",
    "CAP_10U": "CL21A106KAYNNNE",
    "RES_1K": "RC0603FR-071KL",
    "RES_10K": "RC0603FR-0710KL",
    "RES_100K": "RC0603FR-07100KL",
    "RES_33": "RC0603FR-0733RL",
    "RES_56": "RC0603FR-0756RL",
    "RES_330": "RC0603FR-07330RL",
    "TOUCH_ESD_ARRAY": "SRV05-4-P-T7",
    "TOUCH_BUS_MOSFET": "BSS138LT1G",
    "SCREEN_FUSE": "1206L020YR",
}
# Key | body | largest outline on the board with its height: the nominal and the largest
# size in the maker's drawing. Outlines count the leads and are turned like the land
# pattern, so their first two numbers can be the other way round.
_PART_SIZES = """
SK9822             | 5.4 5.0 1.6    | 5.5 5.1 1.7
HALL_SENSOR        | 2.92 1.3 1.12  | 2.64 3.04 1.12
TCA9554            | 5.0 4.4 1.2    | 6.6 5.1 1.2
AHCT125            | 8.7 6.2 1.75   | 6.2 8.75 1.75
LED_CURRENT_SWITCH | 2.9 1.6 1.45   | 3.0 3.05 1.45
INPUT_TRANSISTOR   | 4.9 3.9 1.6    | 6.1 4.95 1.7
PNP_TRANSISTOR     | 2.9 1.3 1.0    | 2.64 3.04 1.11
DUAL_COMPARATOR    | 4.9 3.9 1.5    | 6.2 5.0 1.75
SHUNT_REFERENCE    | 2.9 1.3 1.0    | 2.64 3.04 1.12
SIGNAL_DIODE       | 3.65 1.55 1.05 | 3.85 1.7 1.35
TVS_20V            | 5.3 3.6 2.3    | 5.6 3.95 2.45
TOUCH_ESD_ARRAY    | 2.93 1.63 1.1  | 3.0 3.05 1.45
TOUCH_BUS_MOSFET   | 2.9 1.3 1.0    | 2.64 3.04 1.15
SCREEN_FUSE        | 3.2 1.65 0.75  | 3.6 1.9 1.0
USB_C_RECEPTACLE   | 8.94 7.35 3.26 | 8.94 7.35 3.31
DISPLAY_CONNECTOR  | 4.38 35.56 2.54 | 5.5 36.0 2.6
PI_SOCKET          | 51.05 5.08 8.5 | 5.1 51.3 8.7
ROCKER_HEADER      | 7.4 5.75 9.8   | 7.4 5.75 9.8
CAP_1N             | 1.6 0.8 0.8    | 1.75 0.95 0.95
CAP_3N3            | 1.6 0.8 0.8    | 1.75 0.95 0.95
CAP_10N            | 1.6 0.8 0.8    | 1.75 0.95 0.95
CAP_100N           | 1.6 0.8 0.8    | 1.75 0.95 0.95
CAP_4U7            | 2.0 1.25 1.25  | 2.15 1.4 1.4
CAP_10U            | 2.0 1.25 1.25  | 2.2 1.45 1.45
CAP_470U           | 8.0 8.0 11.5   | 8.5 8.5 13.0
RES_1R_1206        | 3.1 1.6 0.5    | 3.3 1.75 0.65
"""
# Every other resistor is a Yageo, with one size for each package.
_YAGEO_RESISTOR_SIZES = """
0603 (1608 metric) | 1.6 0.8 0.45   | 1.7 0.9 0.55
1206 (3216 metric) | 3.1 1.6 0.55   | 3.25 1.7 0.65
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
        parts = _sizes(_PART_SIZES)
        resistors = _sizes(_YAGEO_RESISTOR_SIZES)
        for spec in BOARD_COMPONENTS:
            table, name = (
                (resistors, spec.package)
                if spec.manufacturer == "Yageo" and spec.key.startswith("RES_")
                else (parts, spec.key)
            )
            with self.subTest(part=spec.key):
                self.assertEqual((spec.body_mm, spec.envelope_mm), table[name])

    def test_sizes_of_the_screws_and_spacers_match_their_standards(self) -> None:
        """Diameter, diameter and length over all; a screw is its head plus its thread."""
        for spec, diameter, lengths in (
            (PCB_SCREW, 5.5, (3.0, 8.0)),
            (PLATE_SCREW, 5.7, (1.65, 8.0)),
            (PI_SPACER_SCREW, 5.0, (2.1, 6.0)),
            (PCB_WASHER, 9.0, (0.8,)),
            (THREADED_INSERT, 4.6, (5.7,)),
            (PI_SPACER, 5.0, (11.0,)),
            (RUBBER_FOOT, 11.18, (5.0,)),
            (PIECE_MAGNET, 6.0, (1.0,)),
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
                PCB_WASHER,
                pcb_washer.PCB_WASHER_DIAMETER_MM,
                pcb_washer.PCB_WASHER_THICKNESS_MM,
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
        self.assertEqual(touchscreen.TOUCHSCREEN_PIN_COUNT, 14)
        self.assertEqual(touchscreen.TOUCHSCREEN_PIN_PITCH_MM, 2.54)
        self.assertEqual(display_connector.DISPLAY_CONNECTOR_HOLES_X_MM, -1.9)
        self.assertEqual(display_ribbon.DISPLAY_RIBBON_LENGTH_MM, 200.0)
        self.assertEqual(display_ribbon.DISPLAY_RIBBON_HOUSING_MM, (35.56, 2.54, 14.0))
        self.assertEqual(display_ribbon.DISPLAY_RIBBON_WIRE_DIAMETER_MM, 1.6)
        self.assertEqual(cap_470u.CAP_470U_LEAD_PITCH_MM, 3.5)
        self.assertEqual(power_supply.POWER_SUPPLY_OUTPUT_VOLTS, 5.1)
        self.assertEqual(power_supply.POWER_SUPPLY_RATED_AMPERES, 3.0)
        self.assertEqual(
            (
                touchscreen.TOUCHSCREEN_WIDTH_PIXELS,
                touchscreen.TOUCHSCREEN_HEIGHT_PIXELS,
            ),
            (320, 480),
        )

    def test_the_limits_of_the_screen_fuse_cover_every_named_one(self) -> None:
        """By sheet: least and most ohm, hold at 60 C, trip current, power while tripped."""
        sheets = {
            "Littelfuse 1206L020YR": (0.65, 2.60, 0.14, 0.42, 0.6),
            "Bourns MF-NSMF020X-2": (0.60, 3.30, 0.14, 0.40, 0.6),
            "TECHFUSE nSMD020-30V": (0.35, 2.70, 0.14, 0.46, 0.6),
            "FUZETEC FSMD020-1206-R": (0.60, 2.50, 0.14, 0.40, 0.4),
            "BHFUSE BSMD1206-020-30V": (0.35, 2.70, 0.14, 0.46, 0.6),
        }
        least, most, hold, trip, watts = zip(*sheets.values(), strict=True)
        self.assertEqual(screen_fuse.SCREEN_FUSE_OHMS, (min(least), max(most)))
        self.assertEqual(screen_fuse.SCREEN_FUSE_HOLD_AMPS, min(hold))
        self.assertEqual(screen_fuse.SCREEN_FUSE_TRIP_AMPS, max(trip))
        self.assertEqual(screen_fuse.SCREEN_FUSE_TRIPPED_WATTS, max(watts))
        *substitutes, anything_else = SCREEN_FUSE.sourcing.substitutes
        self.assertEqual(
            {f"{SCREEN_FUSE.manufacturer} {SCREEN_FUSE.mpn}"}
            | {text.partition(" (")[0] for text in substitutes},
            sheets.keys(),
        )
        for text in substitutes:
            least_ohms, most_ohms, *_ = sheets[text.partition(" (")[0]]
            self.assertIn(f"{least_ohms:.2f} to {most_ohms:.2f} ohm", text)
        self.assertIn(f"at most {max(trip)} A", anything_else)
        self.assertIn(f"{min(least):.2f} to {max(most):.2f} ohm", anything_else)

    def test_the_screen_module_is_as_large_as_its_boxes(self) -> None:
        """Drawing MSP3526 V1.0 (2023-04-15): 98.00 x 55.50 mm, and 5.90 + 8.38 mm high."""
        circuit_board = touchscreen.TOUCHSCREEN_CIRCUIT_BOARD
        self.assertEqual(TOUCHSCREEN.body_mm, (98.0, 55.5, 14.28))
        for size, (low, high) in zip(
            TOUCHSCREEN.require_body_mm(),
            (
                circuit_board.x_mm,
                circuit_board.y_mm,
                (touchscreen.TOUCHSCREEN_GLASS_FRONT_Z_MM, 8.38),
            ),
            strict=True,
        ):
            self.assertAlmostEqual(size, high - low)
        # Nothing on the back but the pins reaches further than the drawing's "Max2.20".
        rear = touchscreen.TOUCHSCREEN_REAR_PARTS
        self.assertEqual(max(box.z_mm[1] for box in rear), 2.2)

    def test_a_buyer_accepts_both_names_of_the_display_chip(self) -> None:
        """The drawing and the specification say ST7796U, the manual says ST7796S."""
        any_shop = next(
            text
            for text in TOUCHSCREEN.sourcing.substitutes
            if text.startswith("any MSP3526")
        )
        for text in (TOUCHSCREEN.description, any_shop):
            self.assertIn("ST7796S or ST7796U", text)

    def test_the_picture_lies_beside_the_middle_of_the_module(self) -> None:
        """Module drawing and sheet of the panel give the edge of the same lit area."""
        x_mm, y_mm = touchscreen.TOUCHSCREEN_PICTURE_CENTRE_MM
        width, height = touchscreen.TOUCHSCREEN_PICTURE_SIZE_MM
        far_edge_mm = x_mm + width / 2
        self.assertAlmostEqual(98.0 - far_edge_mm, 9.65)
        self.assertAlmostEqual(
            touchscreen.TOUCHSCREEN_PANEL.x_mm[1] - far_edge_mm, 3.11
        )
        self.assertAlmostEqual(y_mm - height / 2, 3.27)
        self.assertAlmostEqual(x_mm - 98.0 / 2, 2.63)

    def test_two_cables_of_the_panel_stand_out_beside_its_pins(self) -> None:
        """Panel sheet QD3525 A, page 4: its numbers, and the rest read off its drawing."""
        cable, backlight = touchscreen.TOUCHSCREEN_PANEL_CABLES
        panel = touchscreen.TOUCHSCREEN_PANEL
        # The panel itself begins behind 0.5 mm of tape.
        panel_front = panel.z_mm[0] + 0.5
        for box, y_mm, out_mm in (
            (cable, (13.0, 41.0), 0.80),
            (backlight, (6.8, 9.8), 1.0),
        ):
            with self.subTest(box.name):
                self.assertEqual(box.y_mm, y_mm)
                self.assertAlmostEqual(panel.x_mm[0] - box.x_mm[0], out_mm)
                self.assertEqual(box.x_mm[1], panel.x_mm[0])
                self.assertAlmostEqual(box.z_mm[0] - panel_front, 0.33)
                self.assertEqual(
                    box.z_mm[1], touchscreen.TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM
                )

    def test_the_header_lies_around_its_pins(self) -> None:
        """Drawing: pin 1 stands 11.24 mm from the upper long side and 2.00 from the end."""
        x_mm, first_y_mm = touchscreen.TOUCHSCREEN_FIRST_PIN_MM
        last_y_mm = first_y_mm - 13 * touchscreen.TOUCHSCREEN_PIN_PITCH_MM
        self.assertAlmostEqual(55.5 - first_y_mm, last_y_mm, delta=0.01)
        for box in (
            touchscreen.TOUCHSCREEN_HEADER,
            touchscreen.TOUCHSCREEN_HEADER_JOINTS,
        ):
            with self.subTest(box.name):
                self.assertAlmostEqual(sum(box.x_mm) / 2, x_mm)
                self.assertAlmostEqual(sum(box.y_mm) / 2, (first_y_mm + last_y_mm) / 2)

    def test_the_piece_magnet_covers_every_grade_that_may_be_bought(self) -> None:
        # Remanence in tesla at 20 °C: supermagnete's table of physical magnet data, then
        # Arnold Magnetic Technologies, catalogue 151021.
        grades = {
            "N42": (1.29, 1.32, 1.28, 1.35),
            "N45": (1.32, 1.37, 1.32, 1.38),
            "N48": (1.37, 1.42, 1.37, 1.43),
            "N50": (1.40, 1.46, 1.39, 1.46),
            "N52": (1.42, 1.47, 1.42, 1.48),
        }
        limits = [tesla for grade in grades.values() for tesla in grade]
        self.assertEqual(
            piece_magnet.PIECE_MAGNET_REMANENCE_TESLA, (min(limits), max(limits))
        )
        self.assertIn(PIECE_MAGNET.description.split()[-1], grades)
        self.assertIn("N42 to N52", PIECE_MAGNET.sourcing.substitutes[-1])
        self.assertEqual(piece_magnet.PIECE_MAGNET_TOLERANCE_MM, 0.1)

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
        # Opsco SK9822-001 Rev B/1, page 4: 5.4 over leads x 5.0 x 1.6 mm.
        self.assertEqual(SK9822.require_body_mm(), (5.4, 5.0, 1.6))
        with self.assertRaisesRegex(ValueError, "POWER_SUPPLY has no body dimensions"):
            POWER_SUPPLY.require_body_mm()
        with self.assertRaisesRegex(ValueError, "TOUCHSCREEN has no envelope"):
            TOUCHSCREEN.require_envelope_mm()

    def test_rocker_geometry_lives_beside_its_approved_product(self) -> None:
        # E-Switch 38-RA11131121 rev H: 18.90 wide, 12.90 high, 11.6 deep behind the frame.
        self.assertEqual(ROCKER_BODY_MM, (18.9, 12.9, 11.6))
        self.assertEqual(ROCKER_CUTOUT_RANGE_MM, ((19.4, 19.5), (12.9, 13.0)))
        self.assertEqual(ROCKER_PANEL_RANGE_MM, (1.25, 2.0))
        self.assertEqual(ROCKER_FACE_MM, (21.0, 6.0, 15.0))
        self.assertEqual(ROCKER_TERMINAL_LENGTH_MM, 7.0)
        self.assertEqual(ROCKER_TERMINAL_PITCH_MM, 7.0)
        self.assertEqual(ROCKER_TERMINAL_WIDTH_MM, 4.8)
        self.assertEqual(ROCKER_TERMINAL_THICKNESS_MM, 0.8)


if __name__ == "__main__":
    unittest.main()
