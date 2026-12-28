"""Pins and references of the electronic parts, independent of KiCad and CAD."""

from .ahct125 import Ahct125Pin
from .display_connector import DisplayConnectorPin
from .efuse import EfusePin
from .hall_sensor import HallSensorPin
from .led_current_switch import LedCurrentSwitchPin
from .raspberry_pi_header import RaspberryPiHeaderPin
from .references import RETIRED_REFERENCES, ComponentReference
from .sk9822 import Sk9822Pin
from .small_connectors import RockerHeaderPin, UartPadPin
from .tca9554 import Tca9554Pin
from .touch_esd_array import TouchEsdArrayPin
from .tvs_diode import TvsDiodePin
from .usb_c_receptacle import UsbCReceptaclePin

__all__ = (
    "RETIRED_REFERENCES",
    "Ahct125Pin",
    "ComponentReference",
    "DisplayConnectorPin",
    "EfusePin",
    "HallSensorPin",
    "LedCurrentSwitchPin",
    "RaspberryPiHeaderPin",
    "RockerHeaderPin",
    "Sk9822Pin",
    "Tca9554Pin",
    "TouchEsdArrayPin",
    "TvsDiodePin",
    "UartPadPin",
    "UsbCReceptaclePin",
)
