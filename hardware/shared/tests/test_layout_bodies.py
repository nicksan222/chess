"""The solids of the collision model, written out once more in board coordinates.

A part that is modelled too small or in the wrong place would let a real collision pass,
and no check of the model would notice. The numbers below repeat the data sheet, the
makers' drawings and the official Raspberry Pi drawings, worked out apart from the code.
"""

import unittest
from collections.abc import Iterable
from dataclasses import replace

from shared.dimensions import PI_MODELS, BoardPlacement
from shared.dimensions.layout_bodies import (
    CONTRACT,
    Body,
    BodyKind,
    fixed_bodies,
    pi_bodies,
)
from shared.dimensions.shapes import gap
from shared.electronics.references import ComponentReference

# Name | left, right | front, rear | bottom, top: the extent of each kind of body. For a
# round one these are the ends of its diameters.
_FIXED = """
boss (-120, -120)              | -123.8   -116.2   | -123.8   -116.2   | 3.0    21.45
board screw (-120, -120)       | -125.2   -114.8   | -125.2   -114.8   | 23.0   26.8
screen post (46.000, -224.750) | 42.0     50.0     | -228.75  -220.75  | 3.0    23.9
screen post base (46.000, -224.750) | 40.7 51.3    | -230.05  -219.45  | 3.0    20.4
screen glass                   | -42.5    42.46    | -227.75  -172.25  | 29.0   29.8
screen panel                   | -42.5    42.46    | -227.75  -172.25  | 25.5   29.0
screen circuit board           | -49.0    49.0     | -227.75  -172.25  | 23.9   25.5
screen pin header              | -48.27   -45.73   | -217.78  -182.22  | 21.36  23.9
screen header joints           | -48.1    -45.9    | -217.6   -182.4   | 25.5   28.08
screen touch cable             | -43.98   -42.5    | -217.17  -213.33  | 25.5   28.5
screen panel cable             | -43.3    -42.5    | -214.75  -186.75  | 25.5   28.17
screen backlight cable         | -43.5    -42.5    | -220.95  -217.95  | 25.5   28.17
screen SD card socket          | -5.1     9.6      | -189.65  -174.65  | 22.05  23.9
screen flat cable socket       | 36.9     42.2     | -205.65  -194.45  | 21.9   23.9
screen touch cable socket      | -10.0    -4.0     | -217.65  -210.45  | 21.7   23.9
screen small parts             | -39.0    -9.0     | -220.25  -174.65  | 21.7   23.9
screen screw (46, -224.75)     | 43.15    48.85    | -227.6   -221.9   | 25.5   27.15
ribbon plug at the screen      | -48.27   -45.73   | -217.78  -182.22  | 7.36   21.36
ribbon plug at J5              | 38.3     52.3     | -217.78  -182.22  | 18.91  21.45
ribbon slack                   | -48.3    38.3     | -217.8   -182.2   | 3.8    21.0
rocker                         | -119.45  -100.55  | -251.4   -234.4   | 4.5    17.5
rocker lead                    | -119.45  -100.55  | -234.4   -202.5   | 4.5    17.5
USB-C plug                     | -81.0    -69.0    | -259.3   -240.3   | 16.32  23.32
J1 PI_SOCKET                   | 97.35    148.65   | -234.55  -229.45  | 12.75  21.45
J1 PI_SOCKET tails             | 97.85    148.15   | -234.3   -229.7   | 23.0   24.6
J5 DISPLAY_CONNECTOR           | 52.05    57.55    | -218.0   -182.0   | 18.85  21.45
J5 DISPLAY_CONNECTOR tails     | 55.85    57.55    | -217.36  -182.64  | 23.0   24.65
J6 USB_C_RECEPTACLE            | -79.47   -70.53   | -240.3   -232.95  | 18.14  21.45
J6 USB_C_RECEPTACLE tails      | -80.3    -69.7    | -238.6   -232.3   | 23.0   24.0
J7 ROCKER_HEADER               | -134.7   -127.3   | -217.875 -212.125 | 11.65  21.45
J7 ROCKER_HEADER tails         | -133.5   -128.5   | -216.25  -213.75  | 23.0   24.6
D1 TVS_20V                     | -77.8    -72.2    | -229.475 -225.525 | 23.0   25.45
Q3 INPUT_TRANSISTOR            | -78.975  -74.025  | -222.05  -215.95  | 23.0   24.7
Q4 PNP_TRANSISTOR              | -71.82   -68.78   | -222.92  -220.28  | 23.0   24.11
U80 DUAL_COMPARATOR            | -96.6    -90.4    | -223.5   -218.5   | 23.0   24.75
U81 SHUNT_REFERENCE            | -102.02  -99.38   | -220.42  -217.38  | 23.0   24.12
D2 SIGNAL_DIODE                | -99.05   -97.35   | -228.025 -224.175 | 23.0   24.35
D3 SIGNAL_DIODE                | -95.425  -91.575  | -226.75  -225.05  | 23.0   24.35
C163 CAP_3N3                   | -98.975  -98.025  | -216.375 -214.625 | 23.0   23.95
C141 CAP_4U7                   | -83.2    -81.8    | -222.075 -219.925 | 23.0   24.4
R33 RES_1R_1206                | -83.375  -81.625  | -226.65  -223.35  | 23.0   23.65
C2 CAP_10U                     | -79.725  -78.275  | -212.6   -210.4   | 23.0   24.45
C1 CAP_470U                    | -92.25   -83.75   | -216.25  -207.75  | 8.45   21.45
C1 CAP_470U tails              | -90.65   -85.35   | -212.9   -211.1   | 23.0   24.6
R20 RES_5K1                    | -66.85   -65.15   | -229.45  -228.55  | 23.0   23.55
R19 RES_220_1206               | -125.625 -122.375 | -218.85  -217.15  | 23.0   23.65
R8 RES_1K_1206                 | -125.625 -122.375 | -215.65  -213.95  | 23.0   23.65
U76 LED_CURRENT_SWITCH         | -105.5   -102.5   | -173.525 -170.475 | 23.0   24.45
U5 AHCT125                     | -131.375 -122.625 | -175.1   -168.9   | 23.0   24.75
U77 TOUCH_ESD_ARRAY            | 52.1     55.1     | -218.025 -214.975 | 23.0   24.45
Q11 TOUCH_BUS_MOSFET           | 52.08    55.12    | -208.67  -206.03  | 23.0   24.15
F1 SCREEN_FUSE                 | 55.2     58.8     | -180.55  -178.65  | 23.0   24.0
R34 RES_1K                     | 74.98    76.68    | -165.45  -164.55  | 23.0   23.55
UART pad 1 on top              | 69.1     70.9     | -167.9   -166.1   | 23.0   23.05
UART pad 3 below               | 74.18    75.98    | -167.9   -166.1   | 21.4   21.45
alignment mark 1 below         | -156.0   -154.0   | -234.0   -232.0   | 21.4   21.45
test pad 6 on top              | -127.75  -126.25  | -228.75  -227.25  | 23.0   23.05
test pad 9 on top              | -91.75   -90.25   | -180.75  -179.25  | 23.0   23.05
test pad 11 on top             | -62.75   -61.25   | -216.75  -215.25  | 23.0   23.05
test pad 12 on top             | 79.25    80.75    | -167.75  -166.25  | 23.0   23.05
Hall sensor H8                 | 138.68   141.32   | -141.52  -138.48  | 23.0   24.12
Hall bypass H8                 | 139.125  140.875  | -142.875 -141.925 | 23.0   23.95
LED H8                         | 150.25   155.75   | -129.55  -124.45  | 23.0   24.7
expander H1-G4                 | -83.3    -76.7    | -120.55  -115.45  | 23.0   24.2
"""

_FULL_SIZE_PARTS = """
edge connectors                | 95.5     152.5    | -193.5   -177.0   | 10.41  16.91
processor area                 | 90.5     152.5    | -229.5   -193.5   | 10.41  13.41
card                           | 143.5    158.5    | -213.0   -202.0   | 7.21   9.01
"""
_POE_PINS = """
PoE pins                       | 91.4     96.6     | -228.6   -223.4   | 10.41  19.01
"""
_PI = {
    "Raspberry Pi 3 Model B": _FULL_SIZE_PARTS
    + """
board and underside            | 70.5     155.5    | -235.5   -179.5   | 7.01   10.41
USB and Ethernet sockets       | 68.4     89.9     | -233.5   -181.1   | 10.41  26.41
""",
    "Raspberry Pi 3 Model B+": _FULL_SIZE_PARTS
    + _POE_PINS
    + """
board and underside            | 70.5     155.5    | -235.5   -179.5   | 7.01   10.41
USB and Ethernet sockets       | 68.4     89.9     | -233.5   -181.9   | 10.41  26.41
""",
    "Raspberry Pi 4 Model B": _FULL_SIZE_PARTS
    + _POE_PINS
    + """
board and underside            | 70.5     155.5    | -235.5   -179.5   | 7.01   10.41
USB and Ethernet sockets       | 67.5     89.9     | -233.1   -181.1   | 10.41  26.41
""",
    "Raspberry Pi 3 Model A+": _FULL_SIZE_PARTS
    + """
board and underside            | 90.5     155.5    | -235.5   -179.5   | 7.01   10.41
USB socket                     | 87.9     103.5    | -218.5   -203.5   | 10.41  17.41
""",
    "Raspberry Pi Zero 2 W": """
board and underside            | 90.5     155.5    | -235.5   -205.5   | 8.01   10.41
connectors and processor       | 93.5     152.5    | -230.0   -204.5   | 10.41  13.91
card                           | 143.5    158.0    | -227.85  -216.85  | 10.41  12.01
""",
    "Raspberry Pi 5": """
board and underside            | 70.5     155.5    | -235.5   -179.5   | 7.01   10.41
edge connectors                | 95.5     152.5    | -196.5   -177.8   | 10.41  14.81
processor area                 | 90.5     152.5    | -229.5   -196.5   | 10.41  14.81
USB and Ethernet sockets       | 67.45    89.05    | -233.75  -181.78  | 10.41  26.61
fan plug                       | 87.3     90.2     | -234.5   -228.5   | 10.41  14.81
PoE pins                       | 91.4     96.6     | -191.6   -186.4   | 10.41  19.01
card                           | 143.5    158.5    | -213.0   -202.0   | 7.21   9.01
""",
}
_SPACERS = """
spacer (94, -232)              | 91.11    96.89    | -234.89  -229.11  | 10.41  21.45
spacer screw (94, -232)        | 91.5     96.5     | -234.5   -229.5   | 23.0   25.1
"""
_ON_THE_RIBBON = {
    "screen pin header",
    "ribbon plug at the screen",
    "ribbon slack",
    "ribbon plug at J5",
    "J5 DISPLAY_CONNECTOR",
    "J5 DISPLAY_CONNECTOR tails",
}
# Bodies that meet on purpose, so their distance is not checked: name and partners.
_MATES = {
    "ribbon slack": _ON_THE_RIBBON - {"ribbon slack"},
    "J5 DISPLAY_CONNECTOR": _ON_THE_RIBBON - {"J5 DISPLAY_CONNECTOR"},
    "ribbon plug at J5": _ON_THE_RIBBON - {"ribbon plug at J5"},
    "rocker": {"rocker lead"},
    "USB-C plug": {"J6 USB_C_RECEPTACLE", "J6 USB_C_RECEPTACLE tails"},
    "J1 PI_SOCKET": {"J1 PI_SOCKET tails"},
    "J7 ROCKER_HEADER": set[str](),
    "board screw (110, -170)": set[str](),
    "LED H1": set[str](),
}


def _rows(table: str) -> dict[str, tuple[float, ...]]:
    """Read a table into name and the six numbers beside it."""
    rows = [line.split("|") for line in table.strip().splitlines() if line.strip()]
    return {
        name.strip(): tuple(float(number) for number in " ".join(cells).split())
        for name, *cells in rows
    }


class BodyTest(unittest.TestCase):
    def assert_extents(
        self, bodies: Iterable[Body], expected: dict[str, tuple[float, ...]]
    ) -> None:
        by_name = {body.name: body for body in bodies}
        for name, extents in expected.items():
            with self.subTest(body=name):
                body = by_name[name]
                area = body.outline
                actual = (area.x0, area.x1, area.y0, area.y1, *body.z_mm)
                for measured, wanted in zip(actual, extents, strict=True):
                    self.assertAlmostEqual(measured, wanted, places=6)

    def test_everything_that_is_there_with_any_pi(self) -> None:
        self.assert_extents(fixed_bodies(CONTRACT), _rows(_FIXED))

    def test_each_pi_with_its_card_and_spacers(self) -> None:
        self.assertEqual({model.name for model in PI_MODELS}, set(_PI))
        for model in PI_MODELS:
            boxes = {
                f"{model.name} {name}": extents
                for name, extents in _rows(_PI[model.name]).items()
            }
            bodies = pi_bodies(model)
            self.assert_extents(bodies, boxes | _rows(_SPACERS))
            # Four spacers with a screw each, and nothing that the table does not name.
            self.assertEqual(len(bodies), len(boxes) + 8, model.name)

    def test_only_parts_that_mate_may_touch(self) -> None:
        bodies = tuple(fixed_bodies(CONTRACT))
        by_name = {body.name: body for body in bodies}
        for name, mates in _MATES.items():
            with self.subTest(body=name):
                body = by_name[name]
                touching = {
                    other.name
                    for other in bodies
                    if other is not body and other.joints & body.joints
                }
                self.assertEqual(touching, mates)

    def test_only_the_circuit_board_of_the_screen_rests_on_its_posts(self) -> None:
        """Whatever else of the module came near a post would lift it off."""
        bodies = tuple(fixed_bodies(CONTRACT))
        post = next(b for b in bodies if b.name.startswith("screen post ("))
        self.assertEqual(
            {
                body.name.partition(" (")[0]
                for body in bodies
                if body.kind is BodyKind.SCREEN and body.joints & post.joints
            },
            {"screen circuit board", "screen screw"},
        )

    def test_the_tall_parts_of_a_pi_clear_its_spacers_and_the_socket(self) -> None:
        """The model skips these pairs, because a Pi's flat boxes cover its own holes."""
        socket = next(b for b in fixed_bodies(CONTRACT) if b.name == "J1 PI_SOCKET")
        for model in PI_MODELS:
            bodies = pi_bodies(model)
            spacers = [body for body in bodies if body.kind is BodyKind.SPACER]
            for tall in bodies:
                if "socket" in tall.name or "PoE pins" in tall.name:
                    for near in (socket, *spacers):
                        with self.subTest(tall=tall.name, near=near.name):
                            self.assertGreaterEqual(gap(tall.shape, near.shape), 0.4)

    def test_a_connector_without_a_part_is_refused(self) -> None:
        reference = ComponentReference.POWER_INPUT
        empty = replace(
            CONTRACT,
            placements={
                **CONTRACT.placements,
                reference: BoardPlacement(None, (-75.0, -236.0), 0.0),
            },
        )
        with self.assertRaisesRegex(ValueError, "No part is placed at"):
            tuple(fixed_bodies(empty))


if __name__ == "__main__":
    unittest.main()
