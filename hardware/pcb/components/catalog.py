"""Every part and every group of bare pads that may be placed on the board.

This is a list of concrete declarations, not a factory or discovery mechanism.
Import the class directly from its component file when placing a part. What is bought
besides the board stands in ``shared.components.OFF_BOARD_COMPONENTS``.
"""

from pcb.components.capacitors.capacitor_1_nanofarad import CAP_1N_DEFINITION
from pcb.components.capacitors.capacitor_3_3_nanofarad import CAP_3N3_DEFINITION
from pcb.components.capacitors.capacitor_4_7_microfarad import CAP_4U7_DEFINITION
from pcb.components.capacitors.capacitor_10_microfarad import CAP_10U_DEFINITION
from pcb.components.capacitors.capacitor_10_nanofarad import CAP_10N_DEFINITION
from pcb.components.capacitors.capacitor_100_nanofarad import CAP_100N_DEFINITION
from pcb.components.capacitors.polarized_capacitor_470_microfarad import (
    CAP_470U_DEFINITION,
)
from pcb.components.connectors.copper_test_pad import COPPER_TEST_PAD_DEFINITION
from pcb.components.connectors.display_header_14_pin import DISPLAY_HEADER_DEFINITION
from pcb.components.connectors.host_gpio_socket_40_pin import PI_SOCKET_DEFINITION
from pcb.components.connectors.rocker_header_2_pin import ROCKER_HEADER_DEFINITION
from pcb.components.connectors.uart_pads_3_pin import UART_PADS_DEFINITION
from pcb.components.connectors.usb_c_receptacle_16_pin import (
    USB_C_RECEPTACLE_DEFINITION,
)
from pcb.components.fuses.screen_fuse import SCREEN_FUSE_DEFINITION
from pcb.components.gpio_expanders.gpio_expander_8_bit import TCA9554_DEFINITION
from pcb.components.hall_sensors.hall_sensor import HALL_SENSOR_DEFINITION
from pcb.components.leds.clocked_rgb_led import SK9822_DEFINITION
from pcb.components.level_shifters.logic_level_shifter_4_channel import (
    AHCT125_DEFINITION,
)
from pcb.components.power.dual_comparator import DUAL_COMPARATOR_DEFINITION
from pcb.components.power.input_transistor import INPUT_TRANSISTOR_DEFINITION
from pcb.components.power.led_current_switch import LED_CURRENT_SWITCH_DEFINITION
from pcb.components.power.pnp_transistor import PNP_TRANSISTOR_DEFINITION
from pcb.components.power.shunt_reference import SHUNT_REFERENCE_DEFINITION
from pcb.components.power.signal_diode import SIGNAL_DIODE_DEFINITION
from pcb.components.resistors.precision_resistor_5_1_kilohm import (
    RES_5K1_PRECISION_DEFINITION,
)
from pcb.components.resistors.precision_resistor_18_kilohm import (
    RES_18K_PRECISION_DEFINITION,
)
from pcb.components.resistors.resistor_1_kilohm import RES_1K_DEFINITION
from pcb.components.resistors.resistor_1_kilohm_1206 import RES_1K_1206_DEFINITION
from pcb.components.resistors.resistor_1_ohm_1206 import RES_1R_1206_DEFINITION
from pcb.components.resistors.resistor_5_1_kilohm import RES_5K1_DEFINITION
from pcb.components.resistors.resistor_10_kilohm import RES_10K_DEFINITION
from pcb.components.resistors.resistor_24_kilohm import RES_24K_DEFINITION
from pcb.components.resistors.resistor_27_kilohm import RES_27K_DEFINITION
from pcb.components.resistors.resistor_33_ohm import RES_33_DEFINITION
from pcb.components.resistors.resistor_43_kilohm import RES_43K_DEFINITION
from pcb.components.resistors.resistor_47_kilohm import RES_47K_DEFINITION
from pcb.components.resistors.resistor_56_ohm import RES_56_DEFINITION
from pcb.components.resistors.resistor_100_kilohm import RES_100K_DEFINITION
from pcb.components.resistors.resistor_220_ohm import RES_220_1206_DEFINITION
from pcb.components.resistors.resistor_330_ohm import RES_330_DEFINITION
from pcb.components.resistors.resistor_470_kilohm import RES_470K_DEFINITION
from pcb.components.transistors.touch_bus_mosfet import TOUCH_BUS_MOSFET_DEFINITION
from pcb.components.tvs_diodes.touch_esd_array import TOUCH_ESD_ARRAY_DEFINITION
from pcb.components.tvs_diodes.unidirectional_tvs_20_volt import TVS_20V_DEFINITION

PCB_DEFINITIONS = (
    AHCT125_DEFINITION,
    CAP_100N_DEFINITION,
    CAP_10U_DEFINITION,
    CAP_4U7_DEFINITION,
    CAP_470U_DEFINITION,
    HALL_SENSOR_DEFINITION,
    TCA9554_DEFINITION,
    USB_C_RECEPTACLE_DEFINITION,
    DISPLAY_HEADER_DEFINITION,
    PI_SOCKET_DEFINITION,
    ROCKER_HEADER_DEFINITION,
    UART_PADS_DEFINITION,
    COPPER_TEST_PAD_DEFINITION,
    RES_1K_DEFINITION,
    RES_10K_DEFINITION,
    RES_100K_DEFINITION,
    LED_CURRENT_SWITCH_DEFINITION,
    SK9822_DEFINITION,
    TVS_20V_DEFINITION,
    TOUCH_ESD_ARRAY_DEFINITION,
    TOUCH_BUS_MOSFET_DEFINITION,
    SCREEN_FUSE_DEFINITION,
    INPUT_TRANSISTOR_DEFINITION,
    PNP_TRANSISTOR_DEFINITION,
    DUAL_COMPARATOR_DEFINITION,
    SHUNT_REFERENCE_DEFINITION,
    SIGNAL_DIODE_DEFINITION,
    RES_33_DEFINITION,
    RES_56_DEFINITION,
    RES_220_1206_DEFINITION,
    RES_330_DEFINITION,
    RES_1K_1206_DEFINITION,
    RES_1R_1206_DEFINITION,
    RES_5K1_DEFINITION,
    RES_5K1_PRECISION_DEFINITION,
    RES_18K_PRECISION_DEFINITION,
    RES_24K_DEFINITION,
    RES_27K_DEFINITION,
    RES_43K_DEFINITION,
    RES_47K_DEFINITION,
    RES_470K_DEFINITION,
    CAP_10N_DEFINITION,
    CAP_1N_DEFINITION,
    CAP_3N3_DEFINITION,
)
