"""Explicit coverage of every approved PCB and off-board assembly component.

This is a list of concrete declarations, not a factory or discovery mechanism.
Import the class directly from its component file when placing a part.
"""

from pcb.components.capacitors.capacitor_1_nanofarad import CAP_1N_DEFINITION
from pcb.components.capacitors.capacitor_4_7_microfarad import CAP_4U7_DEFINITION
from pcb.components.capacitors.capacitor_10_microfarad import CAP_10U_DEFINITION
from pcb.components.capacitors.capacitor_10_nanofarad import CAP_10N_DEFINITION
from pcb.components.capacitors.capacitor_100_nanofarad import CAP_100N_DEFINITION
from pcb.components.capacitors.polarized_capacitor_470_microfarad import (
    CAP_470U_DEFINITION,
)
from pcb.components.connectors.host_gpio_socket_40_pin import PI_ZERO_HEADER_DEFINITION
from pcb.components.connectors.oled_connector_4_pin import OLED_HEADER_DEFINITION
from pcb.components.connectors.power_connector_4_pin import POWER_HEADER_DEFINITION
from pcb.components.connectors.test_point import TEST_POINT_DEFINITION
from pcb.components.gpio_expanders.gpio_expander_8_bit import TCA9554_DEFINITION
from pcb.components.hall_sensors.hall_sensor import HALL_SENSOR_DEFINITION
from pcb.components.leds.clocked_rgb_led import SK9822_DEFINITION
from pcb.components.level_shifters.logic_level_shifter_4_channel import (
    AHCT125_DEFINITION,
)
from pcb.components.power.electronic_fuse import EFUSE_DEFINITION
from pcb.components.power.led_current_switch import LED_CURRENT_SWITCH_DEFINITION
from pcb.components.resistors.precision_resistor_13_kilohm import (
    RES_13K_PRECISION_DEFINITION,
)
from pcb.components.resistors.precision_resistor_47_kilohm import (
    RES_47K_PRECISION_DEFINITION,
)
from pcb.components.resistors.resistor_1_3_kilohm import RES_1K3_DEFINITION
from pcb.components.resistors.resistor_1_kilohm import RES_1K_DEFINITION
from pcb.components.resistors.resistor_1_kilohm_1206 import RES_1K_1206_DEFINITION
from pcb.components.resistors.resistor_5_1_kilohm import RES_5K1_DEFINITION
from pcb.components.resistors.resistor_10_kilohm import RES_10K_DEFINITION
from pcb.components.resistors.resistor_24_kilohm import RES_24K_DEFINITION
from pcb.components.resistors.resistor_33_ohm import RES_33_DEFINITION
from pcb.components.resistors.resistor_43_kilohm import RES_43K_DEFINITION
from pcb.components.resistors.resistor_47_kilohm import RES_47K_DEFINITION
from pcb.components.resistors.resistor_56_ohm import RES_56_DEFINITION
from pcb.components.resistors.resistor_100_kilohm import RES_100K_DEFINITION
from pcb.components.resistors.resistor_220_ohm import RES_220_0805_DEFINITION
from pcb.components.switches.tactile_button import BUTTON_DEFINITION
from pcb.components.tvs_diodes.touch_esd_array import TOUCH_ESD_ARRAY_DEFINITION
from pcb.components.tvs_diodes.unidirectional_tvs_20_volt import TVS_20V_DEFINITION
from shared.components import (
    BARREL_JACK,
    MICRO_SD,
    OLED_HARNESS_CONTACT,
    OLED_HARNESS_HOUSING,
    OLED_MODULE,
    PI_MALE_HEADER,
    PI_ZERO_2_W,
    POWER_HARNESS_CONTACT,
    POWER_HARNESS_HOUSING,
    POWER_SUPPLY,
    POWER_SWITCH,
    ROCKER_RECEPTACLE,
)

PCB_DEFINITIONS = (
    AHCT125_DEFINITION,
    BUTTON_DEFINITION,
    CAP_100N_DEFINITION,
    CAP_10U_DEFINITION,
    CAP_4U7_DEFINITION,
    CAP_470U_DEFINITION,
    HALL_SENSOR_DEFINITION,
    TCA9554_DEFINITION,
    OLED_HEADER_DEFINITION,
    PI_ZERO_HEADER_DEFINITION,
    POWER_HEADER_DEFINITION,
    RES_1K_DEFINITION,
    RES_10K_DEFINITION,
    RES_100K_DEFINITION,
    LED_CURRENT_SWITCH_DEFINITION,
    SK9822_DEFINITION,
    TEST_POINT_DEFINITION,
    TVS_20V_DEFINITION,
    TOUCH_ESD_ARRAY_DEFINITION,
    EFUSE_DEFINITION,
    RES_33_DEFINITION,
    RES_56_DEFINITION,
    RES_220_0805_DEFINITION,
    RES_1K_1206_DEFINITION,
    RES_1K3_DEFINITION,
    RES_5K1_DEFINITION,
    RES_13K_PRECISION_DEFINITION,
    RES_24K_DEFINITION,
    RES_43K_DEFINITION,
    RES_47K_DEFINITION,
    RES_47K_PRECISION_DEFINITION,
    CAP_10N_DEFINITION,
    CAP_1N_DEFINITION,
)

ASSEMBLY_PRODUCTS = (
    PI_ZERO_2_W,
    OLED_MODULE,
    POWER_SUPPLY,
    MICRO_SD,
    BARREL_JACK,
    POWER_SWITCH,
    PI_MALE_HEADER,
    POWER_HARNESS_HOUSING,
    POWER_HARNESS_CONTACT,
    ROCKER_RECEPTACLE,
    OLED_HARNESS_HOUSING,
    OLED_HARNESS_CONTACT,
)
