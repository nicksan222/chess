"""Approved physical products shared by PCB, CAD, and purchasing."""

from .ahct125 import AHCT125
from .cap_1n import CAP_1N
from .cap_3n3 import CAP_3N3
from .cap_4u7 import CAP_4U7
from .cap_10n import CAP_10N
from .cap_10u import CAP_10U
from .cap_100n import CAP_100N
from .cap_470u import CAP_470U
from .display_connector import DISPLAY_CONNECTOR
from .display_ribbon import DISPLAY_RIBBON
from .dual_comparator import DUAL_COMPARATOR
from .hall_sensor import HALL_SENSOR
from .input_transistor import INPUT_TRANSISTOR
from .led_current_switch import LED_CURRENT_SWITCH
from .led_diffuser import LED_DIFFUSER
from .micro_sd import MICRO_SD
from .pcb_screw import PCB_SCREW
from .pcb_washer import PCB_WASHER
from .pi_socket import PI_SOCKET
from .pi_spacer import PI_SPACER
from .pi_spacer_screw import PI_SPACER_SCREW
from .piece_magnet import PIECE_MAGNET
from .plate_screw import PLATE_SCREW
from .pnp_transistor import PNP_TRANSISTOR
from .power_supply import POWER_SUPPLY
from .power_supply_27w import POWER_SUPPLY_27W
from .power_switch import POWER_SWITCH
from .raspberry_pi import RASPBERRY_PI
from .res_1k import RES_1K
from .res_1k_1206 import RES_1K_1206
from .res_1r_1206 import RES_1R_1206
from .res_5k1 import RES_5K1
from .res_5k1_precision import RES_5K1_PRECISION
from .res_10k import RES_10K
from .res_18k_precision import RES_18K_PRECISION
from .res_24k import RES_24K
from .res_27k import RES_27K
from .res_33 import RES_33
from .res_43k import RES_43K
from .res_47k import RES_47K
from .res_56 import RES_56
from .res_100k import RES_100K
from .res_220_1206 import RES_220_1206
from .res_330 import RES_330
from .res_470k import RES_470K
from .rocker_header import ROCKER_HEADER
from .rocker_lead import ROCKER_LEAD
from .rubber_foot import RUBBER_FOOT
from .screen_fuse import SCREEN_FUSE
from .shunt_reference import SHUNT_REFERENCE
from .signal_diode import SIGNAL_DIODE
from .sk9822 import SK9822
from .spec import ComponentSpec, HardToSwap, part
from .tca9554 import TCA9554
from .threaded_insert import THREADED_INSERT
from .touch_bus_mosfet import TOUCH_BUS_MOSFET
from .touch_esd_array import TOUCH_ESD_ARRAY
from .touchscreen import TOUCHSCREEN
from .tvs_20v import TVS_20V
from .usb_c_receptacle import USB_C_RECEPTACLE

# Placed on the circuit board, so they need a footprint and a reference.
BOARD_COMPONENTS = (
    SK9822,
    HALL_SENSOR,
    TCA9554,
    AHCT125,
    LED_CURRENT_SWITCH,
    INPUT_TRANSISTOR,
    PNP_TRANSISTOR,
    DUAL_COMPARATOR,
    SHUNT_REFERENCE,
    SIGNAL_DIODE,
    TVS_20V,
    TOUCH_ESD_ARRAY,
    TOUCH_BUS_MOSFET,
    SCREEN_FUSE,
    USB_C_RECEPTACLE,
    DISPLAY_CONNECTOR,
    PI_SOCKET,
    ROCKER_HEADER,
    CAP_1N,
    CAP_3N3,
    CAP_10N,
    CAP_100N,
    CAP_4U7,
    CAP_10U,
    CAP_470U,
    RES_33,
    RES_56,
    RES_330,
    RES_1R_1206,
    RES_220_1206,
    RES_1K,
    RES_1K_1206,
    RES_5K1,
    RES_5K1_PRECISION,
    RES_10K,
    RES_18K_PRECISION,
    RES_24K,
    RES_27K,
    RES_43K,
    RES_47K,
    RES_100K,
    RES_470K,
)
# Bought for the kit; `shared/kit.py` says how many of each one board takes.
OFF_BOARD_COMPONENTS = (
    RASPBERRY_PI,
    MICRO_SD,
    POWER_SUPPLY,
    POWER_SUPPLY_27W,
    TOUCHSCREEN,
    DISPLAY_RIBBON,
    POWER_SWITCH,
    ROCKER_LEAD,
    PCB_SCREW,
    PCB_WASHER,
    PLATE_SCREW,
    THREADED_INSERT,
    PI_SPACER,
    PI_SPACER_SCREW,
    RUBBER_FOOT,
    LED_DIFFUSER,
    PIECE_MAGNET,
)
APPROVED_COMPONENTS = BOARD_COMPONENTS + OFF_BOARD_COMPONENTS

COMPONENTS = {spec.key: spec for spec in APPROVED_COMPONENTS}
if len(COMPONENTS) != len(APPROVED_COMPONENTS):
    raise ValueError("Approved component keys must be unique")

__all__ = (
    "AHCT125",
    "APPROVED_COMPONENTS",
    "BOARD_COMPONENTS",
    "CAP_1N",
    "CAP_3N3",
    "CAP_4U7",
    "CAP_10N",
    "CAP_10U",
    "CAP_100N",
    "CAP_470U",
    "COMPONENTS",
    "DISPLAY_CONNECTOR",
    "DISPLAY_RIBBON",
    "DUAL_COMPARATOR",
    "HALL_SENSOR",
    "INPUT_TRANSISTOR",
    "LED_CURRENT_SWITCH",
    "LED_DIFFUSER",
    "MICRO_SD",
    "OFF_BOARD_COMPONENTS",
    "PCB_SCREW",
    "PCB_WASHER",
    "PIECE_MAGNET",
    "PI_SOCKET",
    "PI_SPACER",
    "PI_SPACER_SCREW",
    "PLATE_SCREW",
    "PNP_TRANSISTOR",
    "POWER_SUPPLY",
    "POWER_SUPPLY_27W",
    "POWER_SWITCH",
    "RASPBERRY_PI",
    "RES_1K",
    "RES_1K_1206",
    "RES_1R_1206",
    "RES_5K1",
    "RES_5K1_PRECISION",
    "RES_10K",
    "RES_18K_PRECISION",
    "RES_24K",
    "RES_27K",
    "RES_33",
    "RES_43K",
    "RES_47K",
    "RES_56",
    "RES_100K",
    "RES_220_1206",
    "RES_330",
    "RES_470K",
    "ROCKER_HEADER",
    "ROCKER_LEAD",
    "RUBBER_FOOT",
    "SCREEN_FUSE",
    "SHUNT_REFERENCE",
    "SIGNAL_DIODE",
    "SK9822",
    "TCA9554",
    "THREADED_INSERT",
    "TOUCHSCREEN",
    "TOUCH_BUS_MOSFET",
    "TOUCH_ESD_ARRAY",
    "TVS_20V",
    "USB_C_RECEPTACLE",
    "ComponentSpec",
    "HardToSwap",
    "part",
)
