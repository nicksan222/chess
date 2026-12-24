"""The chessboard declared using concrete components and the circuit harness.

`Board()` declares all 327 PCB components and their complete connections.
Coordinates use the physical PCB centre; shared playing-area coordinates are
translated by `_placement`. `generate.py` exports its KiCad project, connection
schematics, PCB, BOM, netlist and review reports. This definition owns physical
features and design rules; `wiring.py` declares routing intent for the harness.
Board tests model sensing and button behavior; full electrical and physical
release validation remain pending.
"""

from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise

from pcb.board.nets import UNUSED, BoardNet, led_link, led_link_source, square_net
from pcb.components.capacitors.capacitor_1_microfarad import Capacitor1Microfarad
from pcb.components.capacitors.capacitor_1_nanofarad import Capacitor1Nanofarad
from pcb.components.capacitors.capacitor_10_microfarad import Capacitor10Microfarad
from pcb.components.capacitors.capacitor_10_nanofarad import Capacitor10Nanofarad
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.components.capacitors.polarized_capacitor_560_microfarad import (
    PolarizedCapacitor560Microfarad,
)
from pcb.components.connectors.host_gpio_socket_40_pin import HostGpioSocket40Pin
from pcb.components.connectors.oled_connector_4_pin import OledConnector4Pin
from pcb.components.connectors.power_connector_4_pin import PowerConnector4Pin
from pcb.components.connectors.test_point import TestPoint
from pcb.components.gpio_expanders.gpio_expander_8_bit import GpioExpander8Bit
from pcb.components.hall_sensors.hall_sensor import HallSensor
from pcb.components.leds.clocked_rgb_led import ClockedRgbLed
from pcb.components.level_shifters.logic_level_shifter_4_channel import (
    LogicLevelShifter4Channel,
)
from pcb.components.logic_gates.led_enable_logic_gate import LedEnableLogicGate
from pcb.components.mosfets.led_power_mosfet import LedPowerMosfet
from pcb.components.mosfets.led_switch_driver_mosfet import LedSwitchDriverMosfet
from pcb.components.power.electronic_fuse import ElectronicFuse
from pcb.components.power.fuse_2_ampere import Fuse2Ampere
from pcb.components.resistors.precision_resistor_169_kilohm import (
    PrecisionResistor169Kilohm,
)
from pcb.components.resistors.precision_resistor_604_kilohm import (
    PrecisionResistor604Kilohm,
)
from pcb.components.resistors.resistor_1_65_kilohm import Resistor1Point65Kilohm
from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
from pcb.components.resistors.resistor_10_kilohm import Resistor10Kilohm
from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
from pcb.components.resistors.resistor_100_kilohm import Resistor100Kilohm
from pcb.components.resistors.resistor_261_kilohm import Resistor261Kilohm
from pcb.components.switches.tactile_button import TactileButton
from pcb.components.tvs_diodes.bidirectional_tvs_12_volt import BidirectionalTvs12Volt
from pcb.harness import (
    BoardOutline,
    Circuit,
    CopperLayer,
    Net,
    NetRoute,
    NoConnect,
    Placement,
    Point,
)
from pcb.harness.base.component import RegisteredComponent
from pcb.harness.base.geometry import Side
from pcb.harness.base.pcbnew.design_rules import DesignRules
from pcb.harness.base.pcbnew.layout import BoardLayout, Label, Line, MountingHole, Plane
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings
from shared import dimensions, wiring
from shared.electronics import Tca9554Pin
from shared.electronics.raspberry_pi_header import RaspberryPiHeaderPin
from shared.panel_buttons import PANEL_BUTTONS
from shared.squares import BoardSquare

CHAIN = tuple(square.position for square in dimensions.BOARD_SQUARES.led_chain)

# The data and clock nets of each LED link, in serpentine chain order.
LED_LINKS = tuple(led_link(source, receiver) for source, receiver in pairwise(CHAIN))

LED_TURN_TERMINATIONS = {"A2": "R10", "A4": "R11", "A6": "R12"}

BANK_REFERENCES = (
    ("A1-D2", "U1", "C3"),
    ("E1-H2", "U2", "C4"),
    ("A3-D4", "U3", "C5"),
    ("E3-H4", "U4", "C6"),
    ("A5-D6", "U70", "C136"),
    ("E5-H6", "U71", "C137"),
    ("A7-D8", "U72", "C138"),
    ("E7-H8", "U73", "C139"),
)


def _placement(
    x_mm: float, y_mm: float, rotation: float = 0, side: Side = Side.TOP
) -> Placement:
    """Translate the shared playing-area origin into the PCB's centre origin."""
    height = dimensions.PCB_SIZE_MM[1]
    return Placement(
        x_mm, y_mm + (height - dimensions.PLAYING_SPAN_MM) / 2, rotation, side
    )


# Header pins the chessboard uses; every other pin is explicitly unused.
HOST_HEADER_CONNECTIONS: dict[RaspberryPiHeaderPin, BoardNet] = {
    RaspberryPiHeaderPin.THREE_VOLTS_THREE: BoardNet.THREE_VOLTS_THREE,
    RaspberryPiHeaderPin.FIVE_VOLTS: BoardNet.FIVE_VOLTS,
    RaspberryPiHeaderPin.I2C_SDA: BoardNet.I2C_SDA,
    RaspberryPiHeaderPin.FIVE_VOLTS_ALT: BoardNet.FIVE_VOLTS,
    RaspberryPiHeaderPin.I2C_SCL: BoardNet.I2C_SCL,
    RaspberryPiHeaderPin.GROUND_6: BoardNet.GROUND,
    RaspberryPiHeaderPin.GROUND_9: BoardNet.GROUND,
    RaspberryPiHeaderPin.BUTTON_RESET_GPIO17: BoardNet.BTN_RESET,
    RaspberryPiHeaderPin.GROUND_14: BoardNet.GROUND,
    RaspberryPiHeaderPin.BUTTON_F3_GPIO22: BoardNet.BTN_F3,
    RaspberryPiHeaderPin.BUTTON_F4_GPIO23: BoardNet.BTN_F4,
    RaspberryPiHeaderPin.THREE_VOLTS_THREE_ALT: BoardNet.THREE_VOLTS_THREE,
    RaspberryPiHeaderPin.BUTTON_F5_GPIO24: BoardNet.BTN_F5,
    RaspberryPiHeaderPin.SPI_DATA_GPIO10: BoardNet.SPI_DATA_3V3,
    RaspberryPiHeaderPin.GROUND_20: BoardNet.GROUND,
    RaspberryPiHeaderPin.SPI_CLOCK_GPIO11: BoardNet.SPI_CLK_3V3,
    RaspberryPiHeaderPin.GROUND_25: BoardNet.GROUND,
    RaspberryPiHeaderPin.BUTTON_UP_GPIO5: BoardNet.BTN_UP,
    RaspberryPiHeaderPin.GROUND_30: BoardNet.GROUND,
    RaspberryPiHeaderPin.BUTTON_DOWN_GPIO6: BoardNet.BTN_DOWN,
    RaspberryPiHeaderPin.BUTTON_LEFT_GPIO12: BoardNet.BTN_LEFT,
    RaspberryPiHeaderPin.BUTTON_RIGHT_GPIO13: BoardNet.BTN_RIGHT,
    RaspberryPiHeaderPin.GROUND_34: BoardNet.GROUND,
    RaspberryPiHeaderPin.BUTTON_PASS_GPIO19: BoardNet.BTN_PASS,
    RaspberryPiHeaderPin.BUTTON_OK_GPIO16: BoardNet.BTN_OK,
    RaspberryPiHeaderPin.LED_EN_GPIO26: BoardNet.LED_EN,
    RaspberryPiHeaderPin.BUTTON_F1_GPIO20: BoardNet.BTN_F1,
    RaspberryPiHeaderPin.GROUND_39: BoardNet.GROUND,
    RaspberryPiHeaderPin.BUTTON_F2_GPIO21: BoardNet.BTN_F2,
}


def _strip_placement(reference: str) -> Placement:
    placement = dimensions.PCB_STRIP_PLACEMENTS[reference]
    return _placement(
        *placement.centre_mm,
        placement.rotation_degrees,
        Side.BOTTOM if placement.bottom else Side.TOP,
    )


def _place_strip[Part: RegisteredComponent](
    circuit: "Board",
    constructor: Callable[..., Part],
    reference: str,
    **connections: object,
) -> Part:
    """Place a part from the shared strip table, deriving placement from its reference."""
    return circuit.place(
        constructor,
        reference=reference,
        placement=_strip_placement(reference),
        **connections,
    )


class Board(Circuit[BoardNet]):
    """The composed board: real component instances and their one pin map."""

    design_rules = DesignRules(
        RoutingSettings(
            track_width_mm=0.31,
            clearance_mm=0.30,
            via_diameter_mm=0.9,
            via_drill_mm=0.4,
            edge_clearance_mm=0.5,
        )
    )
    fabrication_pending = (
        "Declare symbol electrical pin roles for meaningful electrical ERC.",
        "Reassess manufacturing constraints and stackup for physical release.",
        "Extend electrical simulations beyond the modeled sensing and button paths.",
        "Review the engineering assumptions in docs/pcb-assumptions.md.",
    )

    input_bulk_capacitor: PolarizedCapacitor560Microfarad
    host_bulk_capacitor: PolarizedCapacitor560Microfarad
    input_fuse: Fuse2Ampere
    power_connector: PowerConnector4Pin
    host_header: HostGpioSocket40Pin
    input_bypass: Capacitor1Microfarad
    slew_capacitor: Capacitor10Nanofarad
    timer_capacitor: Capacitor1Nanofarad
    overvoltage_filter: Capacitor10Nanofarad
    input_tvs: BidirectionalTvs12Volt
    current_limit_resistor: Resistor1Point65Kilohm
    overvoltage_top: PrecisionResistor604Kilohm
    overvoltage_bottom: PrecisionResistor169Kilohm
    enable_top: PrecisionResistor604Kilohm
    enable_bottom: Resistor261Kilohm
    switch_wetting_load: Resistor1Kilohm
    electronic_fuse: ElectronicFuse
    led_data_termination: Resistor56Ohm
    led_buffer: LogicLevelShifter4Channel
    led_power_switch: LedPowerMosfet

    def __init__(self) -> None:
        width, height, _ = dimensions.PCB_SIZE_MM
        super().__init__(BoardNet, outline=BoardOutline(width, height))
        self.buttons: dict[str, TactileButton] = {}
        self.sensors: dict[str, HallSensor] = {}
        self.leds: dict[str, ClockedRgbLed] = {}
        self.led_turn_terminations: dict[str, Resistor56Ohm] = {}
        self.sensor_bypasses: dict[str, Capacitor100Nanofarad] = {}
        self.led_bypasses: dict[str, Capacitor100Nanofarad] = {}
        self.sensor_banks: dict[str, GpioExpander8Bit] = {}
        self.bank_bypasses: dict[str, Capacitor100Nanofarad] = {}
        _add_power(self)
        _add_controls(self)
        _add_led_switch(self)
        _add_squares(self)
        _add_sensor_banks(self)
        minimum_clearance, minimum_width = self.design_rules.minimums(self)
        self.layout = _layout(
            BoardNet.GROUND,
            BoardNet.FIVE_VOLTS,
            BoardNet.THREE_VOLTS_THREE,
            BoardNet.LED_5V,
            _LayoutLimits(
                edge_clearance_mm=self.design_rules.routing.edge_clearance_mm,
                minimum_clearance_mm=minimum_clearance,
                minimum_track_width_mm=minimum_width,
            ),
        )
        self.validate()
        from pcb.board.wiring import wiring as define_wiring

        self.wiring: tuple[NetRoute, ...] = define_wiring(self)

    def route(self) -> None:
        """Lay out copper from the components' declared pin maps."""
        from pcb.board.wiring import routing_plan
        from pcb.harness.base.pcbnew.routing.run import route

        route(self, routing_plan(self), self.design_rules.routing)

    def sensor(self, square: str) -> HallSensor:
        """Return the individual Hall sensor placed on this square."""
        try:
            return self.sensors[square]
        except KeyError as error:
            raise ValueError(f"unknown square: {square}") from error

    def sense_input(self, square: str) -> tuple[GpioExpander8Bit, Tca9554Pin]:
        assignment = wiring.expander_of(wiring.parse_square(square))
        return self.sensor_banks[assignment.bank.label], Tca9554Pin[
            f"P{assignment.pin_index}"
        ]

    @property
    def sensing_components(
        self,
    ) -> tuple[HallSensor | GpioExpander8Bit | Capacitor100Nanofarad, ...]:
        """Actual Hall sensors, input banks and their supply bypass capacitors."""
        return (
            *self.sensors.values(),
            *self.sensor_bypasses.values(),
            *self.sensor_banks.values(),
            *self.bank_bypasses.values(),
        )


def _add_power(circuit: Board) -> None:
    """Each concrete constructor owns its mapping from these signals to pads."""
    circuit.input_bulk_capacitor = _place_strip(
        circuit,
        PolarizedCapacitor560Microfarad,
        "C1",
        purpose="LED rail bulk capacitor",
        positive=BoardNet.FIVE_VOLTS,
        negative=BoardNet.GROUND,
    )
    circuit.host_bulk_capacitor = _place_strip(
        circuit,
        PolarizedCapacitor560Microfarad,
        "C140",
        purpose="LED rail bulk capacitor",
        positive=BoardNet.FIVE_VOLTS,
        negative=BoardNet.GROUND,
    )
    circuit.input_bypass = _place_strip(
        circuit,
        Capacitor1Microfarad,
        "C141",
        purpose="eFuse input bypass",
        terminal_a=BoardNet.DC_FUSED,
        terminal_b=BoardNet.GROUND,
    )
    circuit.slew_capacitor = _place_strip(
        circuit,
        Capacitor10Nanofarad,
        "C142",
        purpose="eFuse dVdt",
        terminal_a=BoardNet.EFUSE_DVDT,
        terminal_b=BoardNet.GROUND,
    )
    circuit.timer_capacitor = _place_strip(
        circuit,
        Capacitor1Nanofarad,
        "C143",
        purpose="eFuse ITIMER",
        terminal_a=BoardNet.EFUSE_ITIMER,
        terminal_b=BoardNet.GROUND,
    )
    circuit.overvoltage_filter = _place_strip(
        circuit,
        Capacitor10Nanofarad,
        "C144",
        purpose="OVLO spike filter",
        terminal_a=BoardNet.EFUSE_OVLO,
        terminal_b=BoardNet.GROUND,
    )
    _place_strip(
        circuit,
        Capacitor10Microfarad,
        "C2",
        purpose="Rail decoupling capacitor",
        terminal_a=BoardNet.FIVE_VOLTS,
        terminal_b=BoardNet.GROUND,
    )
    circuit.input_tvs = _place_strip(
        circuit,
        BidirectionalTvs12Volt,
        "D1",
        purpose="Bidirectional transient suppressor on the eFuse input",
        protected_input=BoardNet.DC_FUSED,
        ground=BoardNet.GROUND,
    )
    circuit.input_fuse = _place_strip(
        circuit,
        Fuse2Ampere,
        "F1",
        purpose="Input over-current protection on the jack tip",
        unfused_input=BoardNet.DC_IN,
        fused_output=BoardNet.DC_FUSED,
    )
    circuit.power_connector = _place_strip(
        circuit,
        PowerConnector4Pin,
        "J4",
        purpose="Power entry: jack and rocker harness",
        dc_input=BoardNet.DC_IN,
        ground=BoardNet.GROUND,
        fused_to_switch=BoardNet.DC_FUSED,
        run=BoardNet.RUN,
    )
    circuit.current_limit_resistor = _place_strip(
        circuit,
        Resistor1Point65Kilohm,
        "R3",
        purpose="eFuse current limit (ILM)",
        terminal_a=BoardNet.EFUSE_ILM,
        terminal_b=BoardNet.GROUND,
    )
    circuit.overvoltage_top = _place_strip(
        circuit,
        PrecisionResistor604Kilohm,
        "R4",
        purpose="OVLO divider, top",
        terminal_a=BoardNet.EFUSE_OVLO,
        terminal_b=BoardNet.DC_FUSED,
    )
    circuit.overvoltage_bottom = _place_strip(
        circuit,
        PrecisionResistor169Kilohm,
        "R5",
        purpose="OVLO divider, bottom",
        terminal_a=BoardNet.EFUSE_OVLO,
        terminal_b=BoardNet.GROUND,
    )
    circuit.enable_top = _place_strip(
        circuit,
        PrecisionResistor604Kilohm,
        "R6",
        purpose="EN divider from RUN, top",
        terminal_a=BoardNet.RUN,
        terminal_b=BoardNet.EFUSE_EN,
    )
    circuit.enable_bottom = _place_strip(
        circuit,
        Resistor261Kilohm,
        "R7",
        purpose="EN divider, bottom",
        terminal_a=BoardNet.EFUSE_EN,
        terminal_b=BoardNet.GROUND,
    )
    circuit.switch_wetting_load = _place_strip(
        circuit,
        Resistor1Kilohm,
        "R8",
        purpose="Rocker contact wetting load",
        terminal_a=BoardNet.RUN,
        terminal_b=BoardNet.GROUND,
    )
    _place_strip(
        circuit,
        TestPoint,
        "TP1",
        purpose="5 V test point",
        probe=BoardNet.FIVE_VOLTS,
    )
    _place_strip(
        circuit,
        TestPoint,
        "TP2",
        purpose="Ground test point",
        probe=BoardNet.GROUND,
    )
    _place_strip(
        circuit,
        TestPoint,
        "TP5",
        purpose="3.3 V test point",
        probe=BoardNet.THREE_VOLTS_THREE,
    )
    circuit.electronic_fuse = _place_strip(
        circuit,
        ElectronicFuse,
        "U74",
        purpose="Input eFuse: inrush, OVLO, reverse blocking, circuit breaker",
        enable_uvlo=BoardNet.EFUSE_EN,
        overvoltage_lockout=BoardNet.EFUSE_OVLO,
        power_good=UNUSED,
        power_good_threshold=BoardNet.EFUSE_OVLO,
        input=BoardNet.DC_FUSED,
        output=BoardNet.FIVE_VOLTS,
        slew_rate=BoardNet.EFUSE_DVDT,
        ground=BoardNet.GROUND,
        current_limit=BoardNet.EFUSE_ILM,
        overcurrent_timer=BoardNet.EFUSE_ITIMER,
    )


def _add_controls(circuit: Board) -> None:
    """Each concrete constructor owns its mapping from these signals to pads."""
    _place_strip(
        circuit,
        Capacitor100Nanofarad,
        "C7",
        purpose="Buffer decoupling capacitor",
        terminal_a=BoardNet.FIVE_VOLTS,
        terminal_b=BoardNet.GROUND,
    )
    circuit.host_header = circuit.place(
        HostGpioSocket40Pin,
        reference="J1",
        placement=_placement(
            *dimensions.PI_HEADER_CENTER_MM,
            (dimensions.PI_ROTATION_DEG + 90) % 360,
            Side.BOTTOM,
        ),
        purpose="Raspberry Pi Zero 2 W GPIO socket",
        **{
            pin.name.lower(): HOST_HEADER_CONNECTIONS.get(pin, UNUSED)
            for pin in RaspberryPiHeaderPin
        },
    )
    _place_strip(
        circuit,
        OledConnector4Pin,
        "J2",
        purpose="OLED harness header (module wired by its pad labels)",
        ground=BoardNet.GROUND,
        three_volts_three=BoardNet.THREE_VOLTS_THREE,
        i2c_clock=BoardNet.I2C_SCL,
        i2c_data=BoardNet.I2C_SDA,
        mounting_tab_a=BoardNet.GROUND,
        mounting_tab_b=BoardNet.GROUND,
    )
    _place_strip(
        circuit,
        Resistor10Kilohm,
        "R17",
        purpose="LED_DATA_5V pull-down while the buffer is Hi-Z",
        terminal_a=BoardNet.LED_DATA_5V,
        terminal_b=BoardNet.GROUND,
    )
    _place_strip(
        circuit,
        Resistor10Kilohm,
        "R18",
        purpose="LED_CLK_5V pull-down while the buffer is Hi-Z",
        terminal_a=BoardNet.LED_CLK_5V,
        terminal_b=BoardNet.GROUND,
    )
    circuit.led_data_termination = _place_strip(
        circuit,
        Resistor56Ohm,
        "R9",
        purpose="LED data source termination",
        terminal_a=BoardNet.LED_DATA_5V,
        terminal_b=BoardNet.LED_DATA_BUF,
    )
    _place_strip(
        circuit,
        TestPoint,
        "TP3",
        purpose="Buffered LED data test point",
        probe=BoardNet.LED_DATA_5V,
    )
    _place_strip(
        circuit,
        TestPoint,
        "TP4",
        purpose="Buffered LED clock test point",
        probe=BoardNet.LED_CLK_5V,
    )
    _place_strip(
        circuit,
        TestPoint,
        "TP6",
        purpose="I2C clock test point",
        probe=BoardNet.I2C_SCL,
    )
    _place_strip(
        circuit,
        TestPoint,
        "TP7",
        purpose="I2C data test point",
        probe=BoardNet.I2C_SDA,
    )
    circuit.led_buffer = _place_strip(
        circuit,
        LogicLevelShifter4Channel,
        "U5",
        purpose="Quad 5 V buffer accepts 3.3 V SPI clock and data",
        buffer_1_output_enable=BoardNet.LED_OE_N,
        buffer_1_input=BoardNet.SPI_DATA_3V3,
        buffer_1_output=BoardNet.LED_DATA_BUF,
        buffer_2_output_enable=BoardNet.LED_OE_N,
        buffer_2_input=BoardNet.SPI_CLK_3V3,
        buffer_2_output=BoardNet.LED_CLK_5V,
        ground=BoardNet.GROUND,
        buffer_3_output=UNUSED,
        buffer_3_input=BoardNet.GROUND,
        buffer_3_output_enable=BoardNet.FIVE_VOLTS,
        buffer_4_output=UNUSED,
        buffer_4_input=BoardNet.GROUND,
        buffer_4_output_enable=BoardNet.FIVE_VOLTS,
        supply=BoardNet.FIVE_VOLTS,
    )
    for button in PANEL_BUTTONS:
        circuit.buttons[button.name] = circuit.place(
            TactileButton,
            reference=button.switch_reference,
            placement=_placement(*button.position_mm),
            purpose="Momentary panel button, 8.0 mm round stem",
            signal=BoardNet(button.net_name),
            ground=BoardNet.GROUND,
        )


def _add_led_switch(circuit: Board) -> None:
    """Each concrete constructor owns its mapping from these signals to pads."""
    _place_strip(
        circuit,
        Capacitor10Nanofarad,
        "C145",
        purpose="Q1 gate-to-drain ramp capacitor",
        terminal_a=BoardNet.LED_SW_GATE,
        terminal_b=BoardNet.LED_5V,
    )
    _place_strip(
        circuit,
        Capacitor100Nanofarad,
        "C146",
        purpose="U75 decoupling capacitor",
        terminal_a=BoardNet.FIVE_VOLTS,
        terminal_b=BoardNet.GROUND,
    )
    circuit.led_power_switch = _place_strip(
        circuit,
        LedPowerMosfet,
        "Q1",
        purpose="LED rail switch, +5V to LED_5V",
        source=BoardNet.FIVE_VOLTS,
        gate=BoardNet.LED_SW_GATE,
        drain=BoardNet.LED_5V,
    )
    _place_strip(
        circuit,
        LedSwitchDriverMosfet,
        "Q2",
        purpose="LED_EN inverter driving the LED switch gate and buffer enables",
        gate=BoardNet.LED_EN_GATE,
        source=BoardNet.GROUND,
        drain=BoardNet.LED_EN_N,
    )
    _place_strip(
        circuit,
        Resistor1Kilohm,
        "R13",
        purpose="LED_EN series to Q2 gate",
        terminal_a=BoardNet.LED_EN,
        terminal_b=BoardNet.LED_EN_GATE,
    )
    _place_strip(
        circuit,
        Resistor100Kilohm,
        "R14",
        purpose="Q2 gate pull-down (LED rail off)",
        terminal_a=BoardNet.LED_EN_GATE,
        terminal_b=BoardNet.GROUND,
    )
    _place_strip(
        circuit,
        Resistor10Kilohm,
        "R15",
        purpose="LED_EN_N pull-up",
        terminal_a=BoardNet.LED_EN_N,
        terminal_b=BoardNet.FIVE_VOLTS,
    )
    _place_strip(
        circuit,
        Resistor100Kilohm,
        "R16",
        purpose="Q1 gate drive (turn-on ramp)",
        terminal_a=BoardNet.LED_EN_N,
        terminal_b=BoardNet.LED_SW_GATE,
    )
    _place_strip(
        circuit,
        LedEnableLogicGate,
        "U75",
        purpose="LED_OE_N = Schmitt(Q1 gate) OR LED_EN_N: buffer on only once LED_5V is up",
        input_1=BoardNet.LED_EN_N,
        ground=BoardNet.GROUND,
        input_0=BoardNet.FIVE_VOLTS,
        output=BoardNet.LED_OE_N,
        supply=BoardNet.FIVE_VOLTS,
        input_2=BoardNet.LED_SW_GATE,
    )


# Reference numbering for the repeated per-square parts.
FIRST_LED_NUMBER = 6
FIRST_LED_BYPASS_NUMBER = 8
SENSOR_BYPASS_NUMBER_OFFSET = 71

# Placement offsets from the LED and Hall sensor centres, in millimetres.
LED_BYPASS_OFFSET_MM = 4
SENSOR_BYPASS_OFFSET_MM = 2.4
# The DATA_OUT land is 2.6 mm outward and 1.6 mm down; the termination centre is
# another 3.05 mm outward.
TURN_TERMINATION_OUTWARD_MM = 5.65
TURN_TERMINATION_DOWN_MM = 1.6


def _led_chain_links(
    square: BoardSquare,
) -> tuple[tuple[Net, Net], tuple[Net | NoConnect, Net | NoConnect]]:
    """Return one LED's (data, clock) inputs and outputs along the chain."""
    index = square.led_chain_index
    inputs = (
        (BoardNet.LED_DATA_5V, BoardNet.LED_CLK_5V)
        if index == 0
        else LED_LINKS[index - 1]
    )
    if index == len(LED_LINKS):
        return inputs, (
            NoConnect("Last LED has no downstream data receiver"),
            NoConnect("Last LED has no downstream clock receiver"),
        )
    data_out, clock_out = LED_LINKS[index]
    if square.name in LED_TURN_TERMINATIONS:
        data_out = led_link_source(CHAIN[index], CHAIN[index + 1])
    return inputs, (data_out, clock_out)


def _add_squares(board: Board) -> None:
    for square in dimensions.BOARD_SQUARES.led_chain:
        rotation = 0 if square.position.rank % 2 else 180
        direction = 1 if rotation == 0 else -1
        _place_led(board, square, rotation)
        _place_sensor(board, square)
        _place_bypasses(board, square, rotation, direction)
        _place_turn_termination(board, square, direction)


def _place_led(board: Board, square: BoardSquare, rotation: float) -> None:
    lx, ly = square.led_position_mm
    (data_in, clock_in), (data_out, clock_out) = _led_chain_links(square)
    board.leds[square.name] = board.place(
        ClockedRgbLed,
        reference=f"U{FIRST_LED_NUMBER + square.led_chain_index}",
        placement=_placement(lx, ly, rotation),
        purpose="Clocked 5050 RGB LED",
        data_in=data_in,
        clock_in=clock_in,
        ground=BoardNet.GROUND,
        five_volts=BoardNet.LED_5V,
        data_out=data_out,
        clock_out=clock_out,
    )


def _place_sensor(board: Board, square: BoardSquare) -> None:
    hx, hy = square.hall_position_mm
    board.sensors[square.name] = board.place(
        HallSensor,
        reference=f"HS{square.sensor_number}",
        placement=_placement(hx, hy),
        purpose="Omnipolar active-low Hall-effect square sensor",
        supply=BoardNet.THREE_VOLTS_THREE,
        active_low_output=square_net(square.position),
        ground=BoardNet.GROUND,
    )


def _place_bypasses(
    board: Board, square: BoardSquare, rotation: float, direction: int
) -> None:
    """Place the square's local LED then Hall-sensor decoupling capacitors."""
    lx, ly = square.led_position_mm
    hx, hy = square.hall_position_mm
    board.led_bypasses[square.name] = board.place(
        Capacitor100Nanofarad,
        reference=f"C{FIRST_LED_BYPASS_NUMBER + square.led_chain_index}",
        placement=_placement(lx, ly + direction * LED_BYPASS_OFFSET_MM, rotation),
        purpose="Local LED decoupling capacitor",
        terminal_a=BoardNet.LED_5V,
        terminal_b=BoardNet.GROUND,
    )
    board.sensor_bypasses[square.name] = board.place(
        Capacitor100Nanofarad,
        reference=f"C{SENSOR_BYPASS_NUMBER_OFFSET + square.sensor_number}",
        placement=_placement(hx, hy - SENSOR_BYPASS_OFFSET_MM),
        purpose="Local Hall-sensor decoupling capacitor",
        terminal_a=BoardNet.THREE_VOLTS_THREE,
        terminal_b=BoardNet.GROUND,
    )


def _place_turn_termination(board: Board, square: BoardSquare, direction: int) -> None:
    """Terminate the data line where the serpentine chain turns to the next rank."""
    reference = LED_TURN_TERMINATIONS.get(square.name)
    if reference is None:
        return
    lx, ly = square.led_position_mm
    link = CHAIN[square.led_chain_index], CHAIN[square.led_chain_index + 1]
    board.led_turn_terminations[square.name] = board.place(
        Resistor56Ohm,
        reference=reference,
        placement=_placement(
            lx - direction * TURN_TERMINATION_OUTWARD_MM,
            ly - direction * TURN_TERMINATION_DOWN_MM,
        ),
        purpose="LED rank-turn data source termination",
        terminal_a=led_link(*link)[0],
        terminal_b=led_link_source(*link),
    )


def _add_sensor_banks(board: Board) -> None:
    for label, reference, bypass_reference in BANK_REFERENCES:
        bank = next(bank for bank in dimensions.HALL_BANKS if bank.label == label)
        x, y = dimensions.EXPANDER_POSITIONS_BY_BANK_MM[label]
        channels = tuple(square_net(member) for member in bank.members)
        straps = tuple(
            BoardNet.THREE_VOLTS_THREE if high else BoardNet.GROUND
            for high in bank.straps
        )
        board.sensor_banks[label] = board.place(
            GpioExpander8Bit,
            reference=reference,
            placement=_placement(x, y),
            purpose="Polled 8-bit I2C GPIO expander",
            address_0=straps[0],
            address_1=straps[1],
            address_2=straps[2],
            p0=channels[0],
            p1=channels[1],
            p2=channels[2],
            p3=channels[3],
            p4=channels[4],
            p5=channels[5],
            p6=channels[6],
            p7=channels[7],
            ground=BoardNet.GROUND,
            supply=BoardNet.THREE_VOLTS_THREE,
            i2c_clock=BoardNet.I2C_SCL,
            i2c_data=BoardNet.I2C_SDA,
            interrupt=NoConnect("Hall banks are polled; interrupt is unused"),
        )
        board.bank_bypasses[label] = board.place(
            Capacitor100Nanofarad,
            reference=bypass_reference,
            placement=_placement(x + 3.5, y + 6.3, 180),
            purpose="Expander decoupling capacitor",
            terminal_a=BoardNet.THREE_VOLTS_THREE,
            terminal_b=BoardNet.GROUND,
        )


def _layout_point(x: float, y: float) -> Point:
    return Point(x, y + (dimensions.PCB_SIZE_MM[1] - dimensions.PLAYING_SPAN_MM) / 2)


@dataclass(frozen=True)
class _LayoutLimits:
    """The copper clearances and widths the board layout must declare."""

    edge_clearance_mm: float
    minimum_clearance_mm: float
    minimum_track_width_mm: float


def _layout[BoardNet: Net](
    ground: BoardNet,
    supply: BoardNet,
    logic_supply: BoardNet,
    led_supply: BoardNet,
    limits: _LayoutLimits,
) -> BoardLayout[BoardNet]:
    labels = [
        Label("CHESS BOARD", _layout_point(116, -165), 1.5),
        Label("J4: 1 DC-IN 2 GND 3 FUSED 4 RUN", _layout_point(-105, 125.9), 0.8),
        Label("U5 SPI 3V3 -> LED 5V", _layout_point(-60, -165), 0.8),
        Label("LED DATA + CLK IN", _layout_point(-127, -118), 0.8),
    ]
    for reference, text, dx, dy in (
        ("F1", "F1 2A FAST", 0, -3.4),
        ("D1", "D1 TVS", 0, 2.6),
        ("J2", "J2 OLED: 1 GND 2 3V3 3 SCL 4 SDA", 0, 4.1),
    ):
        x, y = dimensions.PCB_STRIP_PLACEMENTS[reference].centre_mm
        labels.append(Label(text, _layout_point(x + dx, y + dy), 0.8))
    for square in dimensions.BOARD_SQUARES:
        x, y = square.centre_mm
        labels.append(Label(square.name, _layout_point(x - 12, y)))
    for button in PANEL_BUTTONS:
        x, y = button.position_mm
        labels.append(
            Label(
                button.name,
                _layout_point(
                    x, y + (4.5 if y > dimensions.PANEL_ORIGIN_Y_MM else -4.5)
                ),
                0.9,
            )
        )
    half = dimensions.PLAYING_SPAN_MM / 2
    boundaries = tuple(
        -half + index * dimensions.SQUARE_SIZE_MM
        for index in range(1, dimensions.GRID_COUNT)
    )
    along = tuple(
        -half + index * 8 for index in range(1, round(dimensions.PLAYING_SPAN_MM / 8))
    )
    dots = {(boundary, offset) for boundary in boundaries for offset in along}
    dots.update((offset, boundary) for boundary in boundaries for offset in along)
    lines = tuple(
        Line(_layout_point(x - 0.01, y), _layout_point(x + 0.01, y), 0.6)
        for x, y in sorted(dots)
        if all(
            (x - hx) ** 2 + (y - hy) ** 2 >= 16
            for hx, hy in dimensions.PCB_SUPPORT_POSITIONS_MM
        )
    )
    return BoardLayout(
        copper_layers=8,
        thickness_mm=dimensions.PCB_THICKNESS_MM,
        edge_clearance_mm=limits.edge_clearance_mm,
        minimum_clearance_mm=limits.minimum_clearance_mm,
        minimum_track_width_mm=limits.minimum_track_width_mm,
        planes=(
            Plane(ground, CopperLayer.INNER_1),
            Plane(supply, CopperLayer.INNER_2),
            Plane(logic_supply, CopperLayer.INNER_3),
            Plane(led_supply, CopperLayer.INNER_6),
        ),
        holes=tuple(
            MountingHole(
                f"H{index}",
                _layout_point(x, y),
                dimensions.PCB_MOUNTING_HOLE_DIAMETER_MM,
            )
            for index, (x, y) in enumerate(dimensions.PCB_SUPPORT_POSITIONS_MM, 1)
        ),
        labels=tuple(labels),
        lines=lines,
    )
