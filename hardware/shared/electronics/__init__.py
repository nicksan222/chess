"""Pins and references of the electronic parts, independent of KiCad and CAD."""

from .ahct125 import Ahct125Pin
from .display_connector import DisplayConnectorPin
from .dual_comparator import DualComparatorPin
from .hall_sensor import HallSensorPin
from .input_transistor import InputTransistorPin
from .led_current_switch import LedCurrentSwitchPin
from .pnp_transistor import PnpTransistorPin
from .raspberry_pi_header import RaspberryPiHeaderPin
from .references import RETIRED_REFERENCES, ComponentReference
from .shunt_reference import ShuntReferencePin
from .signal_diode import SignalDiodePin
from .sk9822 import Sk9822Pin
from .small_connectors import RockerHeaderPin, UartPadPin
from .tca9554 import Tca9554Pin
from .touch_bus_mosfet import TouchBusMosfetPin
from .touch_esd_array import TouchEsdArrayPin
from .tvs_diode import TvsDiodePin
from .usb_c_receptacle import UsbCReceptaclePin

__all__ = (
    "RETIRED_REFERENCES",
    "Ahct125Pin",
    "ComponentReference",
    "DisplayConnectorPin",
    "DualComparatorPin",
    "HallSensorPin",
    "InputTransistorPin",
    "LedCurrentSwitchPin",
    "PnpTransistorPin",
    "RaspberryPiHeaderPin",
    "RockerHeaderPin",
    "ShuntReferencePin",
    "SignalDiodePin",
    "Sk9822Pin",
    "Tca9554Pin",
    "TouchBusMosfetPin",
    "TouchEsdArrayPin",
    "TvsDiodePin",
    "UartPadPin",
    "UsbCReceptaclePin",
)
