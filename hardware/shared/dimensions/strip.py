"""Control strip: where every part of it sits, and the areas that stay free.

Role: the hand-made layout of the 80 mm strip in front of the playing area. The PCB code
places footprints from `STRIP_PLACEMENTS`, the layout model checks the same table against
the case, the screen and the six Pi models, and the table is written out in the tests:
moving a part here moves it for everyone. Board millimetres, Y up, seen from the top of
the board. Openings for the screen and the Pi are in `screen.py` and `raspberry_pi.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType

from shared.components import (
    AHCT125,
    CAP_1N,
    CAP_3N3,
    CAP_4U7,
    CAP_10N,
    CAP_10U,
    CAP_100N,
    CAP_470U,
    DISPLAY_CONNECTOR,
    DUAL_COMPARATOR,
    INPUT_TRANSISTOR,
    LED_CURRENT_SWITCH,
    PI_SOCKET,
    PNP_TRANSISTOR,
    RES_1K,
    RES_1K_1206,
    RES_1R_1206,
    RES_5K1,
    RES_5K1_PRECISION,
    RES_10K,
    RES_18K_PRECISION,
    RES_24K,
    RES_27K,
    RES_33,
    RES_43K,
    RES_47K,
    RES_56,
    RES_100K,
    RES_220_1206,
    RES_330,
    RES_470K,
    ROCKER_HEADER,
    SCREEN_FUSE,
    SHUNT_REFERENCE,
    SIGNAL_DIODE,
    TOUCH_BUS_MOSFET,
    TOUCH_ESD_ARRAY,
    TVS_20V,
    USB_C_RECEPTACLE,
    ComponentSpec,
)
from shared.components.display_connector import DISPLAY_CONNECTOR_HOLES_X_MM
from shared.components.touchscreen import (
    TOUCHSCREEN_FIRST_PIN_MM,
    TOUCHSCREEN_PIN_PITCH_MM,
)
from shared.components.usb_c_receptacle import USB_C_EDGE_OVERHANG_MM
from shared.electronics.display_connector import DisplayConnectorPin
from shared.electronics.references import ComponentReference

from .board import PCB_OUTLINE_MM
from .raspberry_pi import PI_HEADER_CENTER_MM
from .screen import SCREEN_CENTER_MM, screen_on_board_xy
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
# The holes of J5. They stand so far from the opening that the plastic of the deepest header
# still lies 1 mm inside the board, and its free ends reach out over the opening.
DISPLAY_CONNECTOR_HOLES_ON_BOARD_X_MM = 56.7


def display_pin_y(pin: DisplayConnectorPin) -> float:
    """Board Y of one pin of J5, which stands level with the same pin of the screen."""
    x_mm, y_mm = TOUCHSCREEN_FIRST_PIN_MM
    row = y_mm - (int(pin.value) - 1) * TOUCHSCREEN_PIN_PITCH_MM
    return round(screen_on_board_xy((x_mm, row))[1], 3)


# Beside J5 every part stands in the row of its pin: next to the holes the resistor in the line,
# and behind it a pull-up or pull-down. The parts of the touch bus stand on the other side.
_BEFORE_J5_X_MM, _AT_RIBBON_X_MM, _BEHIND_X_MM = 53.6, 60.2, 63.3
# From the middle of a turned MOSFET of the touch bus to its drain.
_SHIFTER_DRAIN_MM = 1.0


def _beside_j5(
    part: ComponentSpec, pin: DisplayConnectorPin, x_mm: float, degrees: float = 0.0
) -> BoardPlacement:
    return BoardPlacement(part, (x_mm, display_pin_y(pin)), degrees)


def _shifter_y(pin: DisplayConnectorPin) -> float:
    """The drain of the MOSFET in a line of the touch bus lies level with its pin of J5."""
    return round(display_pin_y(pin) - _SHIFTER_DRAIN_MM, 3)


_Pin = DisplayConnectorPin

STRIP_PLACEMENTS: MappingProxyType[_Ref, BoardPlacement] = MappingProxyType(
    {
        # Connectors. The pins of J5 point at the screen, with pin 1 at the rear (+Y).
        _Ref.HOST_GPIO_HEADER: BoardPlacement(
            PI_SOCKET, PI_HEADER_CENTER_MM, 270.0, bottom=True
        ),
        _Ref.DISPLAY_CONNECTOR: BoardPlacement(
            DISPLAY_CONNECTOR,
            (
                DISPLAY_CONNECTOR_HOLES_ON_BOARD_X_MM + DISPLAY_CONNECTOR_HOLES_X_MM,
                SCREEN_CENTER_MM[1],
            ),
            bottom=True,
        ),
        _Ref.POWER_INPUT: BoardPlacement(
            USB_C_RECEPTACLE, (USB_C_CENTER_X_MM, _USB_C_CENTER_Y_MM), bottom=True
        ),
        _Ref.ROCKER_HEADER: BoardPlacement(
            ROCKER_HEADER, (-131.0, -215.0), bottom=True
        ),
        _Ref.UART_PADS: BoardPlacement(None, (72.54, -167.0)),
        # USB-C input. The clamp sits between the socket and the input switch. On the
        # underside the socket's CC1 contact is the one towards +X.
        _Ref.INPUT_TVS: BoardPlacement(TVS_20V, (-75.0, -227.5)),
        # It reaches ground through the resistor in front of it.
        _Ref.INPUT_CAPACITOR: BoardPlacement(CAP_4U7, (-82.5, -221.0), 270.0),
        _Ref.INPUT_DAMPING: BoardPlacement(RES_1R_1206, (-82.5, -225.0), 270.0),
        _Ref.CC1_PULL_DOWN: BoardPlacement(RES_5K1, (-66.0, -229.0)),
        _Ref.CC2_PULL_DOWN: BoardPlacement(RES_5K1, (-84.0, -229.0), 180.0),
        # The input switch: its sources look at the clamp, its drains at the capacitors
        # behind it. What pulls its gate stands beside the gate, on the right.
        _Ref.INPUT_SWITCH: BoardPlacement(INPUT_TRANSISTOR, (-76.5, -219.0), 90.0),
        _Ref.GATE_CLAMP: BoardPlacement(PNP_TRANSISTOR, (-70.3, -221.6), 90.0),
        _Ref.GATE_PULL_DOWN: BoardPlacement(RES_100K, (-67.6, -219.5), 90.0),
        _Ref.RAMP_SERIES: BoardPlacement(RES_24K, (-65.8, -219.5), 90.0),
        _Ref.RAMP_CAPACITOR: BoardPlacement(CAP_10N, (-64.0, -219.5), 90.0),
        _Ref.GATE_HOLD: BoardPlacement(CAP_3N3, (-67.0, -222.6)),
        _Ref.FIVE_VOLT_CERAMIC_1: BoardPlacement(CAP_10U, (-79.0, -211.5), 90.0),
        _Ref.FIVE_VOLT_CERAMIC_2: BoardPlacement(CAP_10U, (-76.5, -211.5), 90.0),
        _Ref.FIVE_VOLT_CERAMIC_3: BoardPlacement(CAP_10U, (-74.0, -211.5), 90.0),
        _Ref.FIVE_VOLT_BULK: BoardPlacement(CAP_470U, (-88.0, -212.0), bottom=True),
        # Left of the input: the comparators, turned so that their supply sense looks at
        # the input and their rocker sense at the rocker. In front of them stand the
        # parts of the outputs, of the supply and of the wait, behind them the divider of
        # the rocker, on the right that of the over-voltage.
        _Ref.INPUT_COMPARATOR: BoardPlacement(DUAL_COMPARATOR, (-93.5, -221.0), 180.0),
        _Ref.OVERVOLTAGE_TOP: BoardPlacement(RES_18K_PRECISION, (-86.4, -221.6), 180.0),
        _Ref.OVERVOLTAGE_BOTTOM: BoardPlacement(
            RES_5K1_PRECISION, (-88.6, -219.3), 90.0
        ),
        _Ref.OVERVOLTAGE_FILTER: BoardPlacement(CAP_1N, (-86.9, -219.3), 90.0),
        _Ref.CLAMP_RELEASE: BoardPlacement(RES_100K, (-85.9, -223.1), 180.0),
        _Ref.OVERVOLTAGE_DRIVE: BoardPlacement(RES_10K, (-87.6, -224.5)),
        _Ref.WAIT_DRIVE: BoardPlacement(RES_47K, (-87.6, -225.9)),
        _Ref.OVERVOLTAGE_WAIT_DIODE: BoardPlacement(
            SIGNAL_DIODE, (-93.5, -225.9), 180.0
        ),
        _Ref.COMPARATOR_FEED: BoardPlacement(RES_220_1206, (-93.5, -229.3), 180.0),
        _Ref.COMPARATOR_DIODE: BoardPlacement(SIGNAL_DIODE, (-98.2, -226.1), 270.0),
        _Ref.COMPARATOR_SUPPLY: BoardPlacement(CAP_4U7, (-100.7, -226.1), 270.0),
        _Ref.REFERENCE_FEED: BoardPlacement(RES_10K, (-98.1, -221.5), 90.0),
        _Ref.INPUT_REFERENCE: BoardPlacement(SHUNT_REFERENCE, (-100.7, -218.9), 180.0),
        _Ref.WAIT_CAPACITOR: BoardPlacement(CAP_4U7, (-103.2, -226.1), 270.0),
        _Ref.WAIT_DISCHARGE: BoardPlacement(RES_220_1206, (-105.1, -222.3), 180.0),
        _Ref.LOW_SUPPLY_HOLD: BoardPlacement(CAP_3N3, (-98.5, -215.5), 270.0),
        _Ref.LOW_SUPPLY_TOP: BoardPlacement(RES_47K, (-96.6, -215.5), 270.0),
        _Ref.LOW_SUPPLY_BOTTOM: BoardPlacement(RES_27K, (-94.7, -215.5), 90.0),
        _Ref.LOW_SUPPLY_FILTER: BoardPlacement(CAP_10N, (-92.8, -215.5), 90.0),
        _Ref.LOW_SUPPLY_OUTPUT_SHARE: BoardPlacement(RES_470K, (-90.9, -215.5), 270.0),
        # Power rocker: beside its header.
        _Ref.ROCKER_SERIES: BoardPlacement(RES_220_1206, (-124.0, -218.0), 180.0),
        _Ref.ROCKER_LOAD: BoardPlacement(RES_1K_1206, (-124.0, -214.8)),
        _Ref.ROCKER_FILTER: BoardPlacement(CAP_4U7, (-119.4, -216.0), 90.0),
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
        _Ref.DISPLAY_CLOCK_SERIES: BoardPlacement(RES_56, (119.19, -226.0), 90.0),
        _Ref.DISPLAY_DATA_SERIES: BoardPlacement(RES_56, (124.27, -226.0), 90.0),
        # Supply of the screen: from the fuse past the large capacitor to pin 1. The small one
        # stands between pins 1 and 2.
        _Ref.DISPLAY_FUSE: BoardPlacement(SCREEN_FUSE, (57.0, -179.6)),
        _Ref.DISPLAY_SUPPLY: BoardPlacement(CAP_10U, (60.2, -184.2), 270.0),
        _Ref.DISPLAY_BYPASS: BoardPlacement(
            CAP_100N, (_BEFORE_J5_X_MM, -184.76), 270.0
        ),
        # Lines of the screen, each resistor in the row of its pin.
        _Ref.DISPLAY_SELECT_SERIES: _beside_j5(
            RES_330, _Pin.DISPLAY_SELECT_N, _AT_RIBBON_X_MM, 180.0
        ),
        _Ref.DISPLAY_RESET_SERIES: _beside_j5(
            RES_330, _Pin.DISPLAY_RESET_N, _AT_RIBBON_X_MM, 180.0
        ),
        _Ref.DISPLAY_RESET_PULL_UP: _beside_j5(
            RES_5K1, _Pin.DISPLAY_RESET_N, _BEHIND_X_MM, 180.0
        ),
        _Ref.DISPLAY_COMMAND_SERIES: _beside_j5(
            RES_330, _Pin.DATA_OR_COMMAND, _AT_RIBBON_X_MM, 180.0
        ),
        _Ref.DISPLAY_DATA_CABLE_SERIES: _beside_j5(
            RES_330, _Pin.DATA_TO_DISPLAY, _AT_RIBBON_X_MM, 180.0
        ),
        _Ref.DISPLAY_CLOCK_CABLE_SERIES: _beside_j5(
            RES_330, _Pin.CLOCK, _AT_RIBBON_X_MM, 180.0
        ),
        _Ref.BACKLIGHT_SERIES: _beside_j5(
            RES_330, _Pin.BACKLIGHT, _AT_RIBBON_X_MM, 180.0
        ),
        _Ref.BACKLIGHT_PULL_DOWN: _beside_j5(RES_1K, _Pin.BACKLIGHT, _BEHIND_X_MM),
        # On the other side of J5, with one end level with its pin.
        _Ref.BACKLIGHT_FILTER: BoardPlacement(
            CAP_1N,
            (_BEFORE_J5_X_MM, round(display_pin_y(_Pin.BACKLIGHT) + 0.75, 3)),
            90.0,
        ),
        _Ref.DISPLAY_ANSWER_SERIES: _beside_j5(
            RES_1K, _Pin.DATA_FROM_DISPLAY, _AT_RIBBON_X_MM
        ),
        # Touch lines. The two MOSFETs of the bus and the ESD array stand on the other side of
        # J5, between its pins and the opening.
        _Ref.TOUCH_SCL_SERIES: _beside_j5(
            RES_330, _Pin.TOUCH_CLOCK, _AT_RIBBON_X_MM, 180.0
        ),
        _Ref.TOUCH_SCL_PULL_UP: _beside_j5(
            RES_10K, _Pin.TOUCH_CLOCK, _BEHIND_X_MM, 180.0
        ),
        _Ref.TOUCH_SCL_SHIFTER: BoardPlacement(
            TOUCH_BUS_MOSFET, (_BEFORE_J5_X_MM, _shifter_y(_Pin.TOUCH_CLOCK)), 90.0
        ),
        _Ref.TOUCH_RESET_SERIES: _beside_j5(
            RES_330, _Pin.TOUCH_RESET_N, _AT_RIBBON_X_MM, 180.0
        ),
        _Ref.TOUCH_RESET_PULL_UP: _beside_j5(
            RES_5K1, _Pin.TOUCH_RESET_N, _BEHIND_X_MM, 180.0
        ),
        _Ref.TOUCH_SDA_SERIES: _beside_j5(
            RES_330, _Pin.TOUCH_DATA, _AT_RIBBON_X_MM, 180.0
        ),
        _Ref.TOUCH_SDA_PULL_UP: _beside_j5(
            RES_10K, _Pin.TOUCH_DATA, _BEHIND_X_MM, 180.0
        ),
        _Ref.TOUCH_SDA_SHIFTER: BoardPlacement(
            TOUCH_BUS_MOSFET, (_BEFORE_J5_X_MM, _shifter_y(_Pin.TOUCH_DATA)), 90.0
        ),
        _Ref.TOUCH_INTERRUPT_SERIES: _beside_j5(
            RES_1K, _Pin.TOUCH_INTERRUPT_N, _AT_RIBBON_X_MM
        ),
        _Ref.TOUCH_ESD: BoardPlacement(TOUCH_ESD_ARRAY, (_BEFORE_J5_X_MM, -216.5)),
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
