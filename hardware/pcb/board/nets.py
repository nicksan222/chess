"""Every electrical net of the board, by name.

Nets that other domains also name take their name from `shared.wiring`; the setting pins
of the power parts are named here, because only the board knows them. The nets that repeat
across the squares are generated from the shared square layout and LED chain, so a name
always follows the square it serves. Read a generated net through the functions below.
"""

from collections.abc import Iterator
from itertools import pairwise

from pcb.harness import Net, NoConnect
from shared import dimensions, wiring
from shared.hall_banks import SquarePosition
from shared.wiring import HostSignal

UNUSED = NoConnect("Unused by the chessboard")

_LED_CHAIN = dimensions.BOARD_SQUARES.led_chain

# Where the chain turns at the board's left edge, its data line runs in the outer lane, round
# its clock line. A series resistor at the source keeps that longer way from ringing.
TERMINATED_TURNS = tuple(
    (source.position, receiver.position)
    for source, receiver in pairwise(_LED_CHAIN)
    if source.centre_mm[0] == receiver.centre_mm[0] < 0
)


def _source_label(data_label: str) -> str:
    return f"{data_label}_SRC"


def _generated_labels() -> Iterator[str]:
    """Sense nets file by file, then the nets of each LED link in chain order."""
    for position in sorted(square.position for square in _LED_CHAIN):
        yield wiring.sense_net(position.name)
    for source, receiver in pairwise(square.position for square in _LED_CHAIN):
        data, clock = wiring.led_link_nets(source, receiver)
        yield data
        yield clock
        if (source, receiver) in TERMINATED_TURNS:
            yield _source_label(data)


class BoardNet(Net):
    # Supplies, in the order in which the current passes them
    VBUS = "VBUS"
    FIVE_VOLTS = wiring.FIVE_VOLT_NET
    LED_5V = wiring.LED_SUPPLY_NET
    SCREEN_5V = wiring.SCREEN_SUPPLY_NET
    THREE_VOLTS_THREE = wiring.THREE_VOLT_NET
    GROUND = wiring.GROUND_NET

    # USB-C socket
    USB_CC1 = "USB_CC1"
    USB_CC2 = "USB_CC2"
    # Between the input capacitor and its resistor
    INPUT_DAMPING = "INPUT_DAMPING"

    # Rocker: its supply behind the 220 ohm resistor, and the contact it switches
    ROCKER_SUPPLY = "ROCKER_SUPPLY"
    ROCKER_ON = "ROCKER_ON"

    # Input switch: the gate of the transistor, the far end of its ramp resistor, and the
    # base of the PNP transistor that turns it off
    SWITCH_GATE = "SWITCH_GATE"
    SWITCH_RAMP = "SWITCH_RAMP"
    SWITCH_BASE = "SWITCH_BASE"
    # What decides: the supply of the comparators, in front of its diode and behind it, the
    # reference, one sense line and one output for each comparator, and the wait capacitor
    COMPARATOR_FEED = "COMPARATOR_FEED"
    COMPARATOR_SUPPLY = "COMPARATOR_SUPPLY"
    REFERENCE = "REFERENCE"
    OVERVOLTAGE_SENSE = "OVERVOLTAGE_SENSE"
    OVERVOLTAGE_N = "OVERVOLTAGE_N"
    LOW_SUPPLY_SENSE = "LOW_SUPPLY_SENSE"
    SUPPLY_GOOD = "SUPPLY_GOOD"
    SWITCH_WAIT = "SWITCH_WAIT"

    # Setting pins of the LED switch; the first lies behind the resistor in LED_EN
    LED_SWITCH_EN = "LED_SWITCH_EN"
    LED_SWITCH_ILIM = "LED_SWITCH_ILIM"

    # Sensor bus
    I2C_SDA = HostSignal.I2C_SDA.value
    I2C_SCL = HostSignal.I2C_SCL.value

    # Screen and touch panel. Behind the resistors at the ribbon the names end in _CABLE,
    # and on the module's side of the two level shifters in _5V.
    LCD_MOSI = HostSignal.LCD_MOSI.value
    LCD_MOSI_R = wiring.behind_series_resistor(HostSignal.LCD_MOSI)
    LCD_MOSI_CABLE = wiring.behind_cable_resistor(HostSignal.LCD_MOSI)
    LCD_MISO = HostSignal.LCD_MISO.value
    LCD_MISO_CABLE = wiring.behind_cable_resistor(HostSignal.LCD_MISO)
    LCD_SCLK = HostSignal.LCD_SCLK.value
    LCD_SCLK_R = wiring.behind_series_resistor(HostSignal.LCD_SCLK)
    LCD_SCLK_CABLE = wiring.behind_cable_resistor(HostSignal.LCD_SCLK)
    LCD_CS_N = HostSignal.LCD_CS_N.value
    LCD_CS_N_CABLE = wiring.behind_cable_resistor(HostSignal.LCD_CS_N)
    LCD_DC = HostSignal.LCD_DC.value
    LCD_DC_CABLE = wiring.behind_cable_resistor(HostSignal.LCD_DC)
    LCD_RST_N = HostSignal.LCD_RST_N.value
    LCD_RST_N_CABLE = wiring.behind_cable_resistor(HostSignal.LCD_RST_N)
    LCD_BL_PWM = HostSignal.LCD_BL_PWM.value
    LCD_BL_PWM_CABLE = wiring.behind_cable_resistor(HostSignal.LCD_BL_PWM)
    TOUCH_SDA = HostSignal.TOUCH_SDA.value
    TOUCH_SDA_CABLE = wiring.behind_cable_resistor(HostSignal.TOUCH_SDA)
    TOUCH_SDA_5V = wiring.on_the_screen_side(HostSignal.TOUCH_SDA)
    TOUCH_SCL = HostSignal.TOUCH_SCL.value
    TOUCH_SCL_CABLE = wiring.behind_cable_resistor(HostSignal.TOUCH_SCL)
    TOUCH_SCL_5V = wiring.on_the_screen_side(HostSignal.TOUCH_SCL)
    TOUCH_INT_N = HostSignal.TOUCH_INT_N.value
    TOUCH_INT_N_CABLE = wiring.behind_cable_resistor(HostSignal.TOUCH_INT_N)
    TOUCH_RST_N = HostSignal.TOUCH_RST_N.value
    TOUCH_RST_N_CABLE = wiring.behind_cable_resistor(HostSignal.TOUCH_RST_N)

    # LED control, then data and clock from the Pi through the buffer to the first LED
    LED_EN = HostSignal.LED_EN.value
    LED_FAULT_N = HostSignal.LED_FAULT_N.value
    LED_DATA = HostSignal.LED_DATA.value
    LED_DATA_R = wiring.behind_series_resistor(HostSignal.LED_DATA)
    LED_DATA_IN = wiring.LED_DATA_INPUT_NET
    LED_DATA_BUF = wiring.LED_DATA_BUFFER_NET
    LED_DATA_5V = wiring.LED_DATA_NET
    LED_CLK = HostSignal.LED_CLK.value
    LED_CLK_R = wiring.behind_series_resistor(HostSignal.LED_CLK)
    LED_CLK_IN = wiring.LED_CLOCK_INPUT_NET
    LED_CLK_BUF = wiring.LED_CLOCK_BUFFER_NET
    LED_CLK_5V = wiring.LED_CLOCK_NET

    # Serial console
    UART_TX = HostSignal.UART_TX.value
    UART_RX = HostSignal.UART_RX.value
    UART_RX_R = wiring.behind_series_resistor(HostSignal.UART_RX)

    # An enum accepts members only while its class body runs.
    vars().update({label: label for label in _generated_labels()})


def square_net(square: SquarePosition) -> BoardNet:
    """The Hall sensor output of one square."""
    return BoardNet(wiring.sense_net(square.name))


def led_link(
    source: SquarePosition, receiver: SquarePosition
) -> tuple[BoardNet, BoardNet]:
    """The data and clock nets that enter ``receiver`` from its chain neighbour."""
    data, clock = wiring.led_link_nets(source, receiver)
    return BoardNet(data), BoardNet(clock)


def led_link_source(source: SquarePosition, receiver: SquarePosition) -> BoardNet:
    """The short data net between an LED and the series resistor of its turn."""
    if (source, receiver) not in TERMINATED_TURNS:
        raise ValueError(f"no series resistor from {source.name} to {receiver.name}")
    data, _ = wiring.led_link_nets(source, receiver)
    return BoardNet(_source_label(data))
