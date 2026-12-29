"""The control strip: the placement table that the PCB code and the layout model share.

The expected values are written out on purpose. Moving a part is a change for the circuit
board, its tracks and the case, so it must be made knowingly and not by accident.
"""

import unittest
from collections import Counter
from types import MappingProxyType

from shared import dimensions
from shared.components.display_connector import (
    DISPLAY_CONTACT_COUNT,
    DISPLAY_CONTACT_PITCH_MM,
)
from shared.dimensions import STRIP_PLACEMENTS
from shared.electronics.display_connector import DisplayConnectorPin
from shared.electronics.references import RETIRED_REFERENCES, ComponentReference
from shared.wiring import HEADER_NETS

# Reference, part, X, Y, rotation, underside.
_PLACEMENTS = """
J1  PI_SOCKET          123.0   -232.0    270 bottom
J5  DISPLAY_CONNECTOR  54.5    -200.0    90  bottom
J6  USB_C_RECEPTACLE   -75.0   -236.625  0   bottom
J7  ROCKER_HEADER      -131.0  -215.0    0   bottom
J8  -                  72.54   -167.0    0   top
D1  TVS_20V            -75.0   -227.5    0   top
U74 EFUSE              -75.0   -220.0    0   top
C153 CAP_100N          -80.0   -221.0    270 top
C141 CAP_4U7           -82.5   -221.0    270 top
R33 RES_1R_1206        -82.5   -225.0    270 top
R20 RES_5K1            -66.0   -229.0    0   top
R21 RES_5K1            -84.0   -229.0    180 top
C2  CAP_10U            -70.0   -221.0    270 top
C147 CAP_10U           -67.5   -221.0    270 top
C148 CAP_10U           -65.0   -221.0    270 top
C1  CAP_470U           -88.0   -212.0    0   bottom
R4  RES_47K_PRECISION  -81.0   -216.0    270 top
R5  RES_13K_PRECISION  -78.6   -216.0    90  top
C144 CAP_1N            -76.2   -216.0    90  top
C143 CAP_1N            -73.8   -216.0    90  top
R3  RES_1K3            -71.4   -216.0    90  top
C142 CAP_10N           -69.0   -216.0    90  top
R6  RES_47K            -81.0   -212.5    270 top
R7  RES_24K            -78.6   -212.5    90  top
C154 CAP_100N          -76.2   -212.5    90  top
R24 RES_100K           -73.8   -212.5    270 top
R19 RES_220_1206       -124.0  -218.0    180 top
R8  RES_1K_1206        -124.0  -214.8    0   top
U76 LED_CURRENT_SWITCH -104.0  -172.0    0   top
C149 CAP_10U           -108.5  -172.0    270 top
C150 CAP_10U           -99.5   -172.0    270 top
R22 RES_43K            -104.0  -176.0    180 top
R13 RES_1K             -113.5  -169.5    0   top
R14 RES_47K            -113.5  -172.0    180 top
R23 RES_10K            -113.5  -174.5    0   top
C140 CAP_470U          -104.0  -182.0    0   bottom
U5  AHCT125            -127.0  -172.0    270 top
C7  CAP_100N           -120.5  -172.0    90  top
R37 RES_1K             -128.27 -166.6    270 top
R38 RES_1K             -124.46 -166.6    270 top
R18 RES_10K            -133.5  -167.5    0   top
R25 RES_56             -133.5  -170.5    180 top
R9  RES_56             -133.5  -173.5    180 top
R17 RES_10K            -133.5  -176.5    0   top
R28 RES_33             98.87   -236.35   270 top
R29 RES_33             101.41  -236.35   270 top
R26 RES_33             119.19  -226.0    90  top
R27 RES_33             124.27  -226.0    90  top
R35 RES_56             59.8    -203.25   180 top
R36 RES_33             59.8    -201.75   180 top
C151 CAP_10U           51.5    -209.5    270 top
C152 CAP_100N          49.0    -209.5    270 top
R30 RES_1K             53.0    -191.5    180 top
R31 RES_10K            53.0    -189.0    0   top
R32 RES_10K            53.0    -186.5    0   top
U77 TOUCH_ESD_ARRAY    53.0    -182.5    0   top
R34 RES_1K             75.83   -165.0    0   top
"""


class StripPlacementTest(unittest.TestCase):
    def test_every_part_lies_where_the_data_sheet_puts_it(self) -> None:
        expected = [line.split() for line in _PLACEMENTS.strip().splitlines()]
        self.assertEqual(
            [reference.value for reference in STRIP_PLACEMENTS],
            [row[0] for row in expected],
        )
        for (reference, placed), row in zip(
            STRIP_PLACEMENTS.items(), expected, strict=True
        ):
            with self.subTest(reference=reference.value):
                self.assertEqual(placed.part.key if placed.part else "-", row[1])
                self.assertAlmostEqual(placed.x_mm, float(row[2]))
                self.assertAlmostEqual(placed.y_mm, float(row[3]))
                self.assertEqual(placed.rotation_degrees, float(row[4]))
                self.assertEqual(placed.bottom, row[5] == "bottom")

    def test_every_named_reference_is_placed_and_no_retired_one(self) -> None:
        self.assertEqual(set(STRIP_PLACEMENTS), set(ComponentReference))
        self.assertFalse(RETIRED_REFERENCES & {ref.value for ref in STRIP_PLACEMENTS})

    def test_quantities_follow_the_parts_table(self) -> None:
        """The approved number of each part in the strip."""
        counts = Counter(
            placed.part.key for placed in STRIP_PLACEMENTS.values() if placed.part
        )
        for key, quantity in {
            "CAP_10U": 6,
            "CAP_10N": 1,
            "CAP_1N": 2,
            "CAP_4U7": 1,
            "CAP_470U": 2,
            "RES_5K1": 2,
            "RES_33": 5,
            "RES_56": 3,
            "RES_1K": 5,
        }.items():
            with self.subTest(part=key):
                self.assertEqual(counts[key], quantity)

    def test_the_table_is_immutable(self) -> None:
        # Consumers import the table; an accidental change in place would reach them all.
        self.assertIs(type(STRIP_PLACEMENTS), MappingProxyType)

    def test_the_socket_front_stands_past_the_board_edge(self) -> None:
        placed = STRIP_PLACEMENTS[ComponentReference.POWER_INPUT]
        assert placed.part is not None
        front = placed.y_mm - placed.part.require_envelope_mm()[1] / 2.0
        self.assertAlmostEqual(dimensions.PCB_OUTLINE_MM.y0 - front, 0.3)

    def test_series_resistors_stand_at_the_pins_that_drive_them(self) -> None:
        """Each one is in line with its header pin, so the first track is straight."""
        for reference, net in (
            (ComponentReference.DISPLAY_CLOCK_SERIES, "LCD_SCLK"),
            (ComponentReference.DISPLAY_DATA_SERIES, "LCD_MOSI"),
            (ComponentReference.LED_CLOCK_HOST_SERIES, "LED_CLK"),
            (ComponentReference.LED_DATA_HOST_SERIES, "LED_DATA"),
        ):
            pin = next(pin for pin, name in HEADER_NETS.items() if name == net)
            with self.subTest(net=net):
                self.assertAlmostEqual(
                    STRIP_PLACEMENTS[reference].x_mm,
                    dimensions.pi_header_pin_xy(int(pin.value))[0],
                )

    def test_the_second_resistors_stand_beside_their_cable_contacts(self) -> None:
        """Whatever lies between them and the cable, sends a part of each edge back."""
        connector = STRIP_PLACEMENTS[ComponentReference.DISPLAY_CONNECTOR]
        for reference, pin in (
            (ComponentReference.DISPLAY_CLOCK_CABLE_SERIES, DisplayConnectorPin.CLOCK),
            (
                ComponentReference.DISPLAY_DATA_CABLE_SERIES,
                DisplayConnectorPin.DATA_TO_DISPLAY,
            ),
        ):
            placed = STRIP_PLACEMENTS[reference]
            from_middle = int(pin.value) - (DISPLAY_CONTACT_COUNT + 1) / 2
            contact_y = connector.y_mm + from_middle * DISPLAY_CONTACT_PITCH_MM
            with self.subTest(reference=reference.value):
                self.assertAlmostEqual(placed.x_mm - connector.x_mm, 5.3)
                self.assertLessEqual(abs(placed.y_mm - contact_y), 0.5)


class BareCopperTest(unittest.TestCase):
    def test_alignment_marks_and_console_pads(self) -> None:
        self.assertEqual(
            dimensions.FIDUCIAL_POSITIONS_MM,
            ((-155.0, -233.0), (155.0, -170.0), (-155.0, 155.0)),
        )
        self.assertEqual(
            dimensions.TEST_PAD_POSITIONS_MM,
            (
                (-152.0, -228.0),
                (-147.0, -228.0),
                (-142.0, -228.0),
                (-137.0, -228.0),
                (-132.0, -228.0),
                (-127.0, -228.0),
                (-91.0, -172.0),
                (-91.0, -176.0),
                (-91.0, -180.0),
                (-62.0, -212.0),
                (-62.0, -216.0),
                (80.0, -167.0),
            ),
        )
        self.assertEqual(dimensions.FIDUCIAL_DIAMETER_MM, 1.0)
        self.assertEqual(dimensions.FIDUCIAL_MASK_OPENING_MM, 2.0)
        pads = STRIP_PLACEMENTS[ComponentReference.UART_PADS]
        self.assertAlmostEqual(pads.x_mm - dimensions.UART_PAD_PITCH_MM, 70.0)
        self.assertAlmostEqual(pads.x_mm + dimensions.UART_PAD_PITCH_MM, 75.08)


if __name__ == "__main__":
    unittest.main()
