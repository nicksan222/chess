"""Control strip: where every part of it sits, and the areas that stay free.

Role: the hand-made layout of the 80 mm strip in front of the playing area. The PCB code
places footprints from `STRIP_PLACEMENTS`, the layout model checks the same table against
the case, the screen and the five Pi models, and the table is written out in the tests:
moving a part here moves it for everyone. Board millimetres, Y up, seen from the top of
the board. Openings for the screen and the Pi are in `screen.py` and `raspberry_pi.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType

from shared.components import (
    AHCT125,
    CAP_1N,
    CAP_4U7,
    CAP_10N,
    CAP_10U,
    CAP_100N,
    CAP_470U,
    DISPLAY_CONNECTOR,
    EFUSE,
    LED_CURRENT_SWITCH,
    PI_SOCKET,
    RES_1K,
    RES_1K3,
    RES_1K_1206,
    RES_1R_1206,
    RES_5K1,
    RES_10K,
    RES_13K_PRECISION,
    RES_24K,
    RES_33,
    RES_43K,
    RES_47K,
    RES_47K_PRECISION,
    RES_56,
    RES_100K,
    RES_220_1206,
    ROCKER_HEADER,
    TOUCH_ESD_ARRAY,
    TVS_20V,
    USB_C_RECEPTACLE,
    ComponentSpec,
)
from shared.components.usb_c_receptacle import USB_C_EDGE_OVERHANG_MM
from shared.electronics.references import ComponentReference

from .board import PCB_OUTLINE_MM
from .raspberry_pi import PI_HEADER_CENTER_MM
from .screen import SCREEN_CENTER_MM
from .shapes import Point, Rect


@dataclass(frozen=True, slots=True)
class BoardPlacement:
    """Part, centre, rotation and side of one strip component.

    Rotation is counterclockwise as seen on the side the part is mounted on, as in the PCB
    code. The Pi socket is the exception: its land pattern is drawn from the top.
    """

    # None for a reference that is copper only and not bought.
    part: ComponentSpec | None
    centre_mm: Point
    rotation_degrees: float = 0.0
    bottom: bool = False

    @property
    def x_mm(self) -> float:
        return self.centre_mm[0]

    @property
    def y_mm(self) -> float:
        return self.centre_mm[1]


_Ref = ComponentReference

USB_C_CENTER_X_MM = -75.0
# The socket's front stands past the board edge, into the opening of the case.
_USB_C_CENTER_Y_MM = (
    PCB_OUTLINE_MM.y0
    - USB_C_EDGE_OVERHANG_MM
    + USB_C_RECEPTACLE.require_envelope_mm()[1] / 2.0
)
# Three plated holes for a serial console: ground, transmit, receive.
UART_PAD_PITCH_MM = 2.54
UART_PAD_DIAMETER_MM = 1.8

STRIP_PLACEMENTS = MappingProxyType(
    {
        # Connectors. J5 opens towards the screen with contact 1 at the front (-Y); a cable
        # that arrives the other way round still connects, with the pin order reversed.
        _Ref.HOST_GPIO_HEADER: BoardPlacement(
            PI_SOCKET, PI_HEADER_CENTER_MM, 270.0, bottom=True
        ),
        _Ref.DISPLAY_CONNECTOR: BoardPlacement(
            DISPLAY_CONNECTOR, (54.5, SCREEN_CENTER_MM[1]), 90.0, bottom=True
        ),
        _Ref.POWER_INPUT: BoardPlacement(
            USB_C_RECEPTACLE, (USB_C_CENTER_X_MM, _USB_C_CENTER_Y_MM), bottom=True
        ),
        _Ref.ROCKER_HEADER: BoardPlacement(
            ROCKER_HEADER, (-131.0, -215.0), bottom=True
        ),
        _Ref.UART_PADS: BoardPlacement(None, (72.54, -167.0)),
        # USB-C input. The clamp sits between the socket and the eFuse. On the underside
        # the socket's CC1 contact is the one towards +X.
        _Ref.INPUT_TVS: BoardPlacement(TVS_20V, (-75.0, -227.5)),
        _Ref.INPUT_EFUSE: BoardPlacement(EFUSE, (-75.0, -220.0)),
        # The small capacitor stands next to the eFuse. The large one, to its left, reaches
        # ground through the resistor in front of it.
        _Ref.INPUT_BYPASS: BoardPlacement(CAP_100N, (-80.0, -221.0), 270.0),
        _Ref.INPUT_CAPACITOR: BoardPlacement(CAP_4U7, (-82.5, -221.0), 270.0),
        _Ref.INPUT_DAMPING: BoardPlacement(RES_1R_1206, (-82.5, -225.0), 270.0),
        _Ref.CC1_PULL_DOWN: BoardPlacement(RES_5K1, (-66.0, -229.0)),
        _Ref.CC2_PULL_DOWN: BoardPlacement(RES_5K1, (-84.0, -229.0), 180.0),
        _Ref.EFUSE_OUTPUT_1: BoardPlacement(CAP_10U, (-70.0, -221.0), 270.0),
        _Ref.EFUSE_OUTPUT_2: BoardPlacement(CAP_10U, (-67.5, -221.0), 270.0),
        _Ref.EFUSE_OUTPUT_3: BoardPlacement(CAP_10U, (-65.0, -221.0), 270.0),
        _Ref.FIVE_VOLT_BULK: BoardPlacement(CAP_470U, (-88.0, -212.0), bottom=True),
        # eFuse settings, in two rows above it. Each part stands on the side of its pin,
        # so the current limit, timer and slew rate get short tracks, as TI asks.
        _Ref.EFUSE_OVERVOLTAGE_TOP: BoardPlacement(
            RES_47K_PRECISION, (-81.0, -216.0), 270.0
        ),
        _Ref.EFUSE_OVERVOLTAGE_BOTTOM: BoardPlacement(
            RES_13K_PRECISION, (-78.6, -216.0), 90.0
        ),
        _Ref.EFUSE_OVERVOLTAGE_FILTER: BoardPlacement(CAP_1N, (-76.2, -216.0), 90.0),
        _Ref.EFUSE_OVERLOAD_TIMER: BoardPlacement(CAP_1N, (-73.8, -216.0), 90.0),
        _Ref.EFUSE_CURRENT_LIMIT: BoardPlacement(RES_1K3, (-71.4, -216.0), 90.0),
        _Ref.EFUSE_SLEW_RATE: BoardPlacement(CAP_10N, (-69.0, -216.0), 90.0),
        _Ref.EFUSE_ENABLE_TOP: BoardPlacement(RES_47K, (-81.0, -212.5), 270.0),
        _Ref.EFUSE_ENABLE_BOTTOM: BoardPlacement(RES_24K, (-78.6, -212.5), 90.0),
        _Ref.EFUSE_ENABLE_FILTER: BoardPlacement(CAP_100N, (-76.2, -212.5), 90.0),
        _Ref.EFUSE_FAULT_PULL_UP: BoardPlacement(RES_100K, (-73.8, -212.5), 270.0),
        # Power rocker: beside its header.
        _Ref.ROCKER_SERIES: BoardPlacement(RES_220_1206, (-124.0, -218.0), 180.0),
        _Ref.ROCKER_LOAD: BoardPlacement(RES_1K_1206, (-124.0, -214.8)),
        # LED supply switch, next to the LED side of the split supply plane.
        _Ref.LED_SWITCH: BoardPlacement(LED_CURRENT_SWITCH, (-104.0, -172.0)),
        _Ref.LED_SWITCH_INPUT: BoardPlacement(CAP_10U, (-108.5, -172.0), 270.0),
        _Ref.LED_SWITCH_OUTPUT: BoardPlacement(CAP_10U, (-99.5, -172.0), 270.0),
        _Ref.LED_SWITCH_LIMIT: BoardPlacement(RES_43K, (-104.0, -176.0), 180.0),
        _Ref.LED_ENABLE_SERIES: BoardPlacement(RES_1K, (-113.5, -169.5)),
        _Ref.LED_ENABLE_PULL_DOWN: BoardPlacement(RES_47K, (-113.5, -172.0), 180.0),
        _Ref.LED_FAULT_PULL_UP: BoardPlacement(RES_10K, (-113.5, -174.5)),
        _Ref.LED_BULK: BoardPlacement(CAP_470U, (-104.0, -182.0), bottom=True),
        # LED data and clock: the buffer drives the first LED through 56 ohms. The clock is
        # behind the data, the order in which the lines arrive there, so they never cross.
        _Ref.LED_LEVEL_SHIFTER: BoardPlacement(AHCT125, (-127.0, -172.0), 270.0),
        _Ref.LED_LEVEL_SHIFTER_BYPASS: BoardPlacement(CAP_100N, (-120.5, -172.0), 90.0),
        # These two stand straight behind the inputs of the buffer.
        _Ref.LED_CLOCK_BUFFER_SERIES: BoardPlacement(RES_1K, (-128.27, -166.6), 270.0),
        _Ref.LED_DATA_BUFFER_SERIES: BoardPlacement(RES_1K, (-124.46, -166.6), 270.0),
        _Ref.LED_CLOCK_PULL_DOWN: BoardPlacement(RES_10K, (-133.5, -167.5)),
        _Ref.LED_CLOCK_TERMINATION: BoardPlacement(RES_56, (-133.5, -170.5), 180.0),
        _Ref.LED_DATA_TERMINATION: BoardPlacement(RES_56, (-133.5, -173.5), 180.0),
        _Ref.LED_DATA_PULL_DOWN: BoardPlacement(RES_10K, (-133.5, -176.5)),
        # Series resistors stand at the Pi pins that drive the four fast lines.
        _Ref.LED_CLOCK_HOST_SERIES: BoardPlacement(RES_33, (98.87, -236.35), 270.0),
        _Ref.LED_DATA_HOST_SERIES: BoardPlacement(RES_33, (101.41, -236.35), 270.0),
        _Ref.DISPLAY_CLOCK_SERIES: BoardPlacement(RES_33, (119.19, -226.0), 90.0),
        _Ref.DISPLAY_DATA_SERIES: BoardPlacement(RES_33, (124.27, -226.0), 90.0),
        # The second resistors of clock and data stand right behind their cable contacts, on
        # the other side of the board. Only their two vias fit in between.
        _Ref.DISPLAY_CLOCK_CABLE_SERIES: BoardPlacement(RES_56, (59.8, -203.25), 180.0),
        _Ref.DISPLAY_DATA_CABLE_SERIES: BoardPlacement(RES_33, (59.8, -201.75), 180.0),
        # Screen and touch, beside the display connector.
        _Ref.DISPLAY_SUPPLY: BoardPlacement(CAP_10U, (51.5, -209.5), 270.0),
        _Ref.DISPLAY_BYPASS: BoardPlacement(CAP_100N, (49.0, -209.5), 270.0),
        _Ref.BACKLIGHT_PULL_DOWN: BoardPlacement(RES_1K, (53.0, -191.5), 180.0),
        _Ref.TOUCH_SDA_PULL_UP: BoardPlacement(RES_10K, (53.0, -189.0)),
        _Ref.TOUCH_SCL_PULL_UP: BoardPlacement(RES_10K, (53.0, -186.5)),
        _Ref.TOUCH_ESD: BoardPlacement(TOUCH_ESD_ARRAY, (53.0, -182.5)),
        # Serial console: one end of the resistor stands straight behind the receive pad.
        _Ref.CONSOLE_RECEIVE_SERIES: BoardPlacement(RES_1K, (75.83, -165.0)),
    }
)

# --- Copper-only features ---------------------------------------------------
# Alignment marks for the assembly line, on both sides of the board.
FIDUCIAL_DIAMETER_MM = 1.0
FIDUCIAL_MASK_OPENING_MM = 2.0
FIDUCIAL_POSITIONS_MM = ((-155.0, -233.0), (155.0, -170.0), (-155.0, 155.0))
# Places kept free on the top side for bare test pads, which carry no part.
TEST_PAD_DIAMETER_MM = 1.5
TEST_PAD_POSITIONS_MM = (
    *((-152.0 + 5.0 * index, -228.0) for index in range(6)),
    (-91.0, -172.0),
    (-91.0, -176.0),
    (-91.0, -180.0),
    (-62.0, -212.0),
    (-62.0, -216.0),
    (80.0, -167.0),
)
# No copper on any layer here: the antennas of the full-size models and of the Zero 2 W
# lie under these two areas.
ANTENNA_KEEPOUTS_MM = (
    Rect(143.0, 160.0, -229.0, -212.0),
    Rect(116.0, 139.0, -214.0, -203.0),
)
