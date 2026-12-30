"""The control strip: the placement table that the PCB code and the layout model share.

The expected values are written out on purpose. Moving a part is a change for the circuit
board, its tracks and the case, so it must be made knowingly and not by accident.
"""

import unittest
from collections import Counter
from types import MappingProxyType

from shared import dimensions
from shared.components.display_connector import DISPLAY_CONNECTOR_HOLES_X_MM
from shared.dimensions import STRIP_PLACEMENTS
from shared.electronics.references import RETIRED_REFERENCES, ComponentReference
from shared.wiring import HEADER_NETS

# Reference, part, X, Y, rotation, underside.
_PLACEMENTS = """
J1  PI_SOCKET          123.0   -232.0    270 bottom
J5  DISPLAY_CONNECTOR  54.8    -200.0    0   bottom
J6  USB_C_RECEPTACLE   -75.0   -236.625  0   bottom
J7  ROCKER_HEADER      -131.0  -215.0    0   bottom
J8  -                  72.54   -167.0    0   top
D1  TVS_20V            -75.0   -227.5    0   top
C141 CAP_4U7           -82.5   -221.0    270 top
R33 RES_1R_1206        -82.5   -225.0    270 top
R20 RES_5K1            -66.0   -229.0    0   top
R21 RES_5K1            -84.0   -229.0    180 top
Q3  INPUT_TRANSISTOR   -76.5   -219.0    90  top
Q4  PNP_TRANSISTOR     -70.3   -221.6    90  top
R45 RES_100K           -67.6   -219.5    90  top
R46 RES_24K            -65.8   -219.5    90  top
C162 CAP_10N           -64.0   -219.5    90  top
C165 CAP_3N3           -67.0   -222.6    0   top
C2  CAP_10U            -79.0   -211.5    90  top
C147 CAP_10U           -76.5   -211.5    90  top
C148 CAP_10U           -74.0   -211.5    90  top
C1  CAP_470U           -88.0   -212.0    0   bottom
U80 DUAL_COMPARATOR    -93.5   -221.0    180 top
R4  RES_18K_PRECISION  -86.4   -221.6    180 top
R5  RES_5K1_PRECISION  -88.6   -219.3    90  top
C144 CAP_1N            -86.9   -219.3    90  top
R42 RES_100K           -85.9   -223.1    180 top
R40 RES_10K            -87.6   -224.5    0   top
R41 RES_47K            -87.6   -225.9    0   top
D3  SIGNAL_DIODE       -93.5   -225.9    180 top
R47 RES_220_1206       -93.5   -229.3    180 top
D2  SIGNAL_DIODE       -98.2   -226.1    270 top
C160 CAP_4U7           -100.7  -226.1    270 top
R43 RES_10K            -98.1   -221.5    90  top
U81 SHUNT_REFERENCE    -100.7  -218.9    180 top
C161 CAP_4U7           -103.2  -226.1    270 top
R44 RES_220_1206       -105.1  -222.3    180 top
C163 CAP_3N3           -98.5   -215.5    270 top
R6  RES_47K            -96.6   -215.5    270 top
R7  RES_27K            -94.7   -215.5    90  top
C154 CAP_10N           -92.8   -215.5    90  top
R48 RES_470K           -90.9   -215.5    270 top
R19 RES_220_1206       -124.0  -218.0    180 top
R8  RES_1K_1206        -124.0  -214.8    0   top
C164 CAP_4U7           -119.4  -216.0    90  top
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
R26 RES_56             119.19  -226.0    90  top
R27 RES_56             124.27  -226.0    90  top
F1  SCREEN_FUSE        57.0    -179.6    0   top
C151 CAP_10U           60.2    -184.2    270 top
C152 CAP_100N          53.6    -184.76   270 top
R64 RES_330            60.2    -188.57   180 top
R66 RES_330            60.2    -191.11   180 top
R60 RES_5K1            63.3    -191.11   180 top
R65 RES_330            60.2    -193.65   180 top
R36 RES_330            60.2    -196.19   180 top
R35 RES_330            60.2    -198.73   180 top
R68 RES_330            60.2    -201.27   180 top
R30 RES_1K             63.3    -201.27   0   top
C170 CAP_1N            53.6    -200.52   90  top
R62 RES_1K             60.2    -203.81   0   top
R69 RES_330            60.2    -206.35   180 top
R32 RES_10K            63.3    -206.35   180 top
Q11 TOUCH_BUS_MOSFET   53.6    -207.35   90  top
R67 RES_330            60.2    -208.89   180 top
R61 RES_5K1            63.3    -208.89   180 top
R70 RES_330            60.2    -211.43   180 top
R31 RES_10K            63.3    -211.43   180 top
Q10 TOUCH_BUS_MOSFET   53.6    -212.43   90  top
R63 RES_1K             60.2    -213.97   0   top
U77 TOUCH_ESD_ARRAY    53.6    -216.5    0   top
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
            "CAP_4U7": 4,
            "CAP_470U": 2,
            "CAP_100N": 2,
            "CAP_10N": 2,
            "CAP_3N3": 2,
            "CAP_1N": 2,
            "RES_5K1": 4,
            "RES_33": 2,
            "RES_56": 4,
            "RES_330": 9,
            "RES_1K": 7,
            "RES_10K": 7,
            "RES_47K": 3,
            "RES_100K": 2,
            "RES_220_1206": 3,
            "SIGNAL_DIODE": 2,
            "TOUCH_BUS_MOSFET": 2,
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

    def test_every_line_of_the_ribbon_meets_its_part_in_the_row_of_its_pin(
        self,
    ) -> None:
        """Whatever lies between them and the ribbon, sends a part of each edge back."""
        connector = STRIP_PLACEMENTS[ComponentReference.DISPLAY_CONNECTOR]
        holes_x = connector.x_mm - DISPLAY_CONNECTOR_HOLES_X_MM
        for reference, pin in (
            (ComponentReference.DISPLAY_SELECT_SERIES, 3),
            (ComponentReference.DISPLAY_RESET_SERIES, 4),
            (ComponentReference.DISPLAY_COMMAND_SERIES, 5),
            (ComponentReference.DISPLAY_DATA_CABLE_SERIES, 6),
            (ComponentReference.DISPLAY_CLOCK_CABLE_SERIES, 7),
            (ComponentReference.BACKLIGHT_SERIES, 8),
            (ComponentReference.DISPLAY_ANSWER_SERIES, 9),
            (ComponentReference.TOUCH_RESET_SERIES, 11),
            (ComponentReference.TOUCH_INTERRUPT_SERIES, 13),
        ):
            placed = STRIP_PLACEMENTS[reference]
            with self.subTest(reference=reference.value):
                self.assertAlmostEqual(placed.x_mm - holes_x, 3.5)
                self.assertAlmostEqual(placed.y_mm, connector.y_mm + (7.5 - pin) * 2.54)

    def test_the_pins_of_the_header_face_those_of_the_module(self) -> None:
        """A straight ribbon joins pin 1 to pin 1 only if both stand in the same row."""
        connector = STRIP_PLACEMENTS[ComponentReference.DISPLAY_CONNECTOR]
        for pin in range(1, 15):
            _, module_y = dimensions.screen_on_board_xy((2.0, 44.26 - (pin - 1) * 2.54))
            with self.subTest(pin=pin):
                self.assertAlmostEqual(
                    connector.y_mm + (7.5 - pin) * 2.54, module_y, delta=0.01
                )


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
